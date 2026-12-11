#!/usr/bin/env python3
"""
scripts/notify_telegram.py

Tổng hợp báo cáo vận hành toàn diện cho GitHub Step Summary & Telegram Bot:
- Thống kê phiên chạy: số kênh quét, video kiểm tra, phụ đề vs audio vs regex dự phòng, video lỗi/bỏ qua
- Bảng giá mới nhất đầy đủ 6 giống sầu riêng kèm biến động so với ngày liền trước
- Cảnh báo chủ động: 0 tin trong ngày, Circuit Breaker, YouTube block, Gemini 403/429/503, video fail
- Trạng thái đồng bộ Git & deploy Cloudflare Pages
- Hỗ trợ Telegram chat cá nhân, nhóm và Topic Supergroup (TELEGRAM_THREAD_ID)
"""

import html
import os
import re
import sys
from datetime import datetime
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from utils import LATEST_FILE, SOURCES_DIR, VN_TZ, load_json

VARIETY_SPECS = [
    ("Ri6", "ri6_b", "ri6_a"),
    ("Thái", "monthong_b", "monthong_a"),
    ("Musang King", "musang_king", None),
    ("Black Thorn", "black_thorn", None),
    ("Chuồng Bò", "chuong_bo", None),
    ("Sáu Hữu", "sau_huu", None),
]


def parse_run_log(log_path: str) -> dict:
    """Phân tích toàn bộ log phiên chạy để trích xuất telemetry, video thành công và mọi lỗi/cảnh báo."""
    info = {
        "added_count": None,
        "channels_scanned": 0,
        "videos_checked": 0,
        "extracted_success": 0,
        "audio_fallback": 0,
        "regex_rescued": 0,
        "non_price_skipped": 0,
        "added_titles": [],
        "failed_videos": [],
        "circuit_breakers": [],
        "errors": {},  # Chuyển sang dict để đếm: { "nội dung": count }
        "warnings": {},
    }
    if not log_path or not os.path.exists(log_path):
        return info

    try:
        with open(log_path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
    except Exception:
        return info

    current_video = None

    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue

        if line.startswith(">> Đang quét kênh:") or line.startswith(">> Đang lấy danh sách video cũ"):
            info["channels_scanned"] += 1
            continue

        m_vid = re.match(r"^\[\+\]\s+(?:Video mới phát hiện:\s*|Đang xử lý:\s*(?:\[([^\]]+)\]\s*)?)(.+)$", line)
        if m_vid:
            info["videos_checked"] += 1
            current_video = m_vid.group(2).strip()
            continue

        if "Tải luồng âm thanh nhẹ" in line:
            info["audio_fallback"] += 1
        elif "THÀNH CÔNG DỰ PHÒNG" in line:
            info["regex_rescued"] += 1
        elif "không phải video báo giá" in line or "không chứa thông tin" in line:
            info["non_price_skipped"] += 1
        elif "Trích xuất thành công" in line:
            info["extracted_success"] += 1
            if current_video:
                info["added_titles"].append(current_video[:70])

        m_added = re.search(r"thêm mới\s+(\d+)\s+bản ghi", line, re.IGNORECASE)
        if m_added:
            info["added_count"] = int(m_added.group(1))

        if "Tạm dừng quét kênh" in line:
            info["circuit_breakers"].append(line)

        m_fail = re.search(r"(?:Chưa thể phân tích video|Không thể phân tích video qua Gemini)\s*\(([^)]+)\)", line)
        if m_fail:
            reason = m_fail.group(1).strip()
            label = f"{current_video[:60]} ({reason})" if current_video else line[:100]
            info["failed_videos"].append(label)

        is_err = any(tag in line for tag in ("[ERR]", "[LỖI]"))
        is_warn = any(tag in line for tag in ("[WARN]", "[CẢNH BÁO]", "[DEBUG yt-dlp", "[DEBUG audio"))
        if is_err or is_warn:
            display_line = line.lstrip("-> ").strip()
            # Chuẩn hóa để gom nhóm các lỗi giống nhau (regex loại bỏ thời gian, số lần thử...)
            # Ví dụ: "Tự động chờ 10.0s... (lần 1/3)" -> "Tự động chờ ...s... (lần ...)"
            pattern = display_line
            pattern = re.sub(r"\d+\.\ds", "...s", pattern)
            pattern = re.sub(r"lần \d+/\d+", "lần ...", pattern)
            pattern = re.sub(r"ERROR: \[youtube\] [^:]+:", "ERROR: [youtube] ID:", pattern)
            
            key = pattern
            target = info["errors"] if is_err else info["warnings"]
            target[key] = target.get(key, 0) + 1

    return info


def _midpoint(avg: dict, low_key: str, high_key: str | None) -> float | None:
    """Tính giá đại diện (trung điểm hoặc giá đơn) để so sánh biến động giữa 2 ngày."""
    low = avg.get(low_key)
    high = avg.get(high_key) if high_key else None
    vals = [v for v in (low, high) if isinstance(v, (int, float)) and v > 0]
    return sum(vals) / len(vals) if vals else None


def format_vnd(val: float | int | None, compact: bool = False) -> str:
    """Định dạng VNĐ/kg (vd: 60.000đ hoặc 60k)."""
    if not isinstance(val, (int, float)) or val <= 0:
        return "—"
    if compact:
        k = val / 1000
        return f"{int(k)}k" if k.is_integer() else f"{k:.1f}k"
    return f"{int(val):,}".replace(",", ".") + "đ"


def _format_variety_line(name: str, avg: dict, prev_avg: dict, low_key: str, high_key: str | None) -> str:
    """Format 1 dòng giá kèm biến động (+/-) so với ngày trước cho 1 giống sầu riêng."""
    low = avg.get(low_key)
    high = avg.get(high_key) if high_key else None
    if high_key and low and high and low != high:
        price_str = f"{format_vnd(low, compact=True)}–{format_vnd(high, compact=True)}"
    elif high_key and (low or high):
        price_str = format_vnd(high or low, compact=True)
    else:
        price_str = format_vnd(low, compact=True)

    delta_str = ""
    cur_mid = _midpoint(avg, low_key, high_key)
    prev_mid = _midpoint(prev_avg, low_key, high_key) if prev_avg else None
    if cur_mid and prev_mid:
        diff = cur_mid - prev_mid
        if abs(diff) >= 500:
            sign = "+" if diff > 0 else "-"
            delta_str = f" ({sign}{format_vnd(abs(diff), compact=True)})"

    return f"{name}: {price_str}{delta_str}"


def collect_market_snapshot() -> dict:
    """Đọc dữ liệu thị trường mới nhất (đủ 6 giống) và thống kê số tin hôm nay."""
    latest = load_json(LATEST_FILE, {})
    now_vn = datetime.now(VN_TZ)
    today_key = now_vn.strftime("%Y-%m-%d")
    today_sources = load_json(SOURCES_DIR / f"{today_key}.json", [])
    available_days = latest.get("available_days", [])
    latest_day = latest.get("latest_day") or (available_days[0] if available_days else today_key)

    days_map = latest.get("days", {})
    avg = days_map.get(latest_day, {}).get("daily_average", {})
    prev_day = next((d for d in available_days if d < latest_day), None)
    prev_avg = days_map.get(prev_day, {}).get("daily_average", {}) if prev_day else {}

    variety_lines = [
        _format_variety_line(name, avg, prev_avg, low_k, high_k)
        for name, low_k, high_k in VARIETY_SPECS
    ]

    return {
        "now_vn_str": now_vn.strftime("%H:%M %d/%m/%Y"),
        "now_hour_vn": now_vn.hour,
        "today_key": today_key,
        "today_news_count": len(today_sources) if isinstance(today_sources, list) else 0,
        "latest_day": latest_day,
        "prev_day": prev_day,
        "variety_lines": variety_lines,
    }


def _describe_commit_status(commit_status: str, job_status: str) -> str:
    if job_status != "success" and commit_status != "pushed":
        return "Chưa đồng bộ do job lỗi"
    mapping = {
        "pushed": "Đã commit & push (Cloudflare đang build)",
        "no_changes": "Không có dữ liệu mới để commit",
    }
    return mapping.get(commit_status, "Đã kiểm tra")


def _collect_proactive_alerts(job_status: str, log_info: dict, snap: dict, is_update_job: bool) -> list[str]:
    """Tổng hợp các cảnh báo vận hành quan trọng để không bỏ sót lỗi ngầm."""
    alerts = []
    if job_status != "success":
        alerts.append(f"Workflow dừng với trạng thái: {job_status}")
    if log_info["circuit_breakers"]:
        alerts.append(f"Circuit Breaker kích hoạt trên {len(log_info['circuit_breakers'])} kênh")
    if log_info["failed_videos"]:
        alerts.append(f"{len(log_info['failed_videos'])} video lỗi (đang giữ để thử lại sau)")
    if is_update_job and snap["now_hour_vn"] >= 12 and snap["today_news_count"] == 0:
        alerts.append(f"Đã {snap['now_vn_str']} nhưng hôm nay vẫn 0 bản tin!")
    return alerts


def write_step_summary(
    workflow_name: str,
    trigger_event: str,
    job_status: str,
    commit_status: str,
    log_info: dict,
    snap: dict,
    alerts: list[str],
) -> None:
    """Ghi bảng tóm tắt đầy đủ vào $GITHUB_STEP_SUMMARY."""
    summary_path = os.getenv("GITHUB_STEP_SUMMARY", "").strip()
    if not summary_path:
        return

    added = log_info["added_count"]
    added_str = f"+{added} bản tin" if added is not None else "Không xác định"
    status_badge = "✅ Thành công" if (job_status == "success" and not alerts) else f"⚠️ {job_status}"
    if job_status != "success":
        status_badge = f"❌ Thất bại ({job_status})"

    lines = [
        f"## 🍈 Báo cáo: {workflow_name}",
        "",
        "| Hạng mục | Chi tiết |",
        "| :--- | :--- |",
        f"| **Trạng thái / Nguồn** | {status_badge} (`{trigger_event}` lúc {snap['now_vn_str']} ICT) |",
        f"| **Phạm vi quét** | {log_info['channels_scanned']} kênh · {log_info['videos_checked']} video mới |",
        f"| **Bản tin thêm mới** | **{added_str}** (Hôm nay `{snap['today_key']}`: **{snap['today_news_count']} tin**) |",
        f"| **Phương thức bóc tách** | Thành công: {log_info['extracted_success']} · Audio: {log_info['audio_fallback']} · Regex cứu nguy: {log_info['regex_rescued']} · Bỏ qua: {log_info['non_price_skipped']} |",
        f"| **Đồng bộ Git & Cloudflare** | {_describe_commit_status(commit_status, job_status)} |",
        f"| **Cảnh báo / Lỗi log** | {len(log_info['warnings'])} cảnh báo · {len(log_info['errors'])} lỗi |",
        "",
        f"### 📊 Giá thị trường ngày `{snap['latest_day']}` (6 giống)",
        "- " + " | ".join(snap["variety_lines"]),
    ]

    if log_info["added_titles"]:
        lines.extend(["", "### 🆕 Bản tin vừa thu thập trong phiên"])
        lines.extend(f"- {t}" for t in log_info["added_titles"][:8])

    if alerts or log_info["failed_videos"] or log_info["errors"] or log_info["warnings"]:
        lines.extend(["", "### 🚨 Cảnh báo & Lỗi chi tiết"])
        for a in alerts:
            lines.append(f"- **Cảnh báo:** {a}")
        for fv in log_info["failed_videos"][:8]:
            lines.append(f"- **Video lỗi:** `{fv}`")
        for msg, count in (list(log_info["errors"].items()) + list(log_info["warnings"].items()))[:10]:
            suffix = f" (x{count})" if count > 1 else ""
            lines.append(f"- `{msg}{suffix}`")

    try:
        with open(summary_path, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    except Exception as e:
        print(f"[WARN] Không thể ghi GITHUB_STEP_SUMMARY: {e}")


def build_telegram_html(
    workflow_name: str,
    trigger_event: str,
    job_status: str,
    commit_status: str,
    run_url: str,
    log_info: dict,
    snap: dict,
    alerts: list[str],
) -> str:
    """Tạo tin nhắn HTML chi tiết, dễ đọc trên điện thoại và giới hạn dưới 4096 ký tự."""
    if job_status != "success":
        icon, status_text = "❌", f"THẤT BẠI ({job_status})"
    elif log_info["errors"] or alerts:
        icon, status_text = "⚠️", "Hoàn tất kèm cảnh báo"
    else:
        icon, status_text = "✅", "Hoàn tất ổn định"

    added = log_info["added_count"]
    added_text = f"<b>+{added} bản tin</b>" if added is not None else "Chưa rõ"
    sync_text = _describe_commit_status(commit_status, job_status)

    lines = [
        f"{icon} <b>{html.escape(workflow_name)}</b> ({html.escape(trigger_event)} · {snap['now_vn_str']})",
        f"• Trạng thái: <b>{html.escape(status_text)}</b>",
        f"• Quét: <b>{log_info['channels_scanned']}</b> kênh / <b>{log_info['videos_checked']}</b> video → {added_text} (Hôm nay: <b>{snap['today_news_count']} tin</b>)",
        f"• Nguồn xử lý: Audio <b>{log_info['audio_fallback']}</b> | Regex dự phòng <b>{log_info['regex_rescued']}</b> | Bỏ qua <b>{log_info['non_price_skipped']}</b>",
        f"• Deploy: {html.escape(sync_text)}",
    ]

    if log_info["added_titles"]:
        lines.append("")
        lines.append("🆕 <b>Bản tin mới thêm:</b>")
        for t in log_info["added_titles"][:4]:
            lines.append(f"  • {html.escape(t)}")
        if len(log_info["added_titles"]) > 4:
            lines.append(f"  • <i>...và {len(log_info['added_titles']) - 4} tin khác</i>")

    lines.extend(["", f"📊 <b>Giá ngày {html.escape(snap['latest_day'])} (6 giống):</b>"])
    lines.extend(f"  • {html.escape(v)}" for v in snap["variety_lines"])

    if alerts or log_info["failed_videos"] or log_info["errors"] or log_info["warnings"]:
        lines.extend(["", f"🚨 <b>Cảnh báo & Lỗi ({len(log_info['errors'])} lỗi, {len(log_info['warnings'])} warn):</b>"])
        for a in alerts:
            lines.append(f"  • <b>{html.escape(a)}</b>")
        for fv in log_info["failed_videos"][:6]:
            lines.append(f"  • Fail: <code>{html.escape(fv)}</code>")
        if len(log_info["failed_videos"]) > 6:
            lines.append(f"  • <i>...và {len(log_info['failed_videos']) - 6} video lỗi khác</i>")

        # Hiển thị toàn bộ lỗi/cảnh báo kèm số lần trong khối <pre> để có nút Copy trên Telegram
        all_issues = list(log_info["errors"].items()) + list(log_info["warnings"].items())
        if all_issues:
            issue_lines = [
                f"{msg} (x{count})" if count > 1 else msg
                for msg, count in all_issues
            ]
            lines.append(f"<pre>{html.escape(chr(10).join(issue_lines))}</pre>")

    if run_url:
        lines.extend(["", f'🔗 <a href="{html.escape(run_url)}">Xem log chi tiết trên GitHub Actions</a>'])

    return "\n".join(lines)


def _split_telegram_html(html_text: str, limit: int = 3900) -> list[str]:
    """Chia tin nhắn HTML dài thành nhiều phần <= limit ký tự, giữ nguyên thẻ <pre> hợp lệ."""
    if len(html_text) <= limit:
        return [html_text]

    chunks: list[str] = []
    current: list[str] = []
    cur_len = 0
    in_pre = False

    for line in html_text.split("\n"):
        # Nếu 1 dòng đơn lẻ quá dài, cắt nhỏ theo limit
        if len(line) > limit - 20:
            line = line[: limit - 20]
        add_len = len(line) + (1 if current else 0)
        if cur_len + add_len > limit and current:
            chunk = "\n".join(current)
            if in_pre:
                chunk += "</pre>"
            chunks.append(chunk)
            current = ["<pre>" + line] if in_pre else [line]
            cur_len = len(current[0])
        else:
            current.append(line)
            cur_len += add_len

        # Cập nhật trạng thái thẻ <pre>
        opens = line.count("<pre>")
        closes = line.count("</pre>")
        if opens > closes:
            in_pre = True
        elif closes > opens:
            in_pre = False

    if current:
        chunk = "\n".join(current)
        if in_pre and not chunk.endswith("</pre>"):
            chunk += "</pre>"
        chunks.append(chunk)
    return chunks


def send_telegram_message(token: str, chat_id: str, thread_id: str, html_text: str) -> None:
    """Gửi tin nhắn tới Telegram Bot API (hỗ trợ message_thread_id cho Topic và tự chia nhỏ nếu > 4000 ký tự)."""
    endpoint = f"https://api.telegram.org/bot{token}/sendMessage"
    chunks = _split_telegram_html(html_text)
    for idx, chunk in enumerate(chunks, 1):
        payload = {
            "chat_id": chat_id,
            "text": chunk,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        if thread_id:
            payload["message_thread_id"] = int(thread_id) if thread_id.isdigit() else thread_id

        try:
            resp = requests.post(endpoint, json=payload, timeout=15)
            if resp.status_code == 200 and resp.json().get("ok"):
                print(f"[OK] Đã gửi thông báo kết quả về Telegram ({idx}/{len(chunks)}).")
            else:
                print(f"[WARN] Telegram API trả về HTTP {resp.status_code}: {resp.text[:200]}")
        except Exception as e:
            print(f"[WARN] Không thể gửi thông báo Telegram: {e}")


def main() -> None:
    workflow_name = os.getenv("WORKFLOW_NAME", "Gia Sau Rieng Workflow").strip()
    trigger_event = os.getenv("TRIGGER_EVENT", "manual").strip()
    job_status = os.getenv("JOB_STATUS", "success").strip()
    commit_status = os.getenv("COMMIT_STATUS", "").strip()
    run_url = os.getenv("RUN_URL", "").strip()
    log_file = os.getenv("LOG_FILE", "").strip()

    is_update_job = "cập nhật" in workflow_name.lower() or "update" in workflow_name.lower()
    log_info = parse_run_log(log_file)
    snap = collect_market_snapshot()
    alerts = _collect_proactive_alerts(job_status, log_info, snap, is_update_job)

    write_step_summary(workflow_name, trigger_event, job_status, commit_status, log_info, snap, alerts)

    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    thread_id = os.getenv("TELEGRAM_THREAD_ID", "").strip()

    if not token or not chat_id:
        print("[INFO] Chưa cấu hình TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID. Bỏ qua gửi Telegram.")
        return

    msg = build_telegram_html(
        workflow_name, trigger_event, job_status, commit_status, run_url, log_info, snap, alerts
    )
    send_telegram_message(token, chat_id, thread_id, msg)


if __name__ == "__main__":
    main()
