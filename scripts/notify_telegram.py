#!/usr/bin/env python3
"""
scripts/notify_telegram.py

Tổng hợp kết quả chạy workflow (GitHub Step Summary + Telegram Bot API):
- Đọc log chạy script để thống kê số bản tin thêm mới và cảnh báo lỗi ([WARN]/[ERR])
- Đọc snapshot giá mới nhất và số bản tin trong ngày từ public/data/
- Xuất bảng tóm tắt ra $GITHUB_STEP_SUMMARY (luôn chạy trên GitHub Actions)
- Gửi thông báo qua Telegram (hỗ trợ cả Chat cá nhân, Nhóm và Topic qua TELEGRAM_THREAD_ID)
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


def parse_run_log(log_path: str) -> dict:
    """Phân tích file log để lấy số bản ghi mới, cảnh báo và lỗi phát sinh."""
    info = {
        "added_count": None,
        "warnings": [],
        "errors": [],
        "retries": 0,
    }
    if not log_path or not os.path.exists(log_path):
        return info

    try:
        with open(log_path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
    except Exception:
        return info

    seen_issues = set()
    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue

        m_added = re.search(r"thêm mới\s+(\d+)\s+bản ghi", line, re.IGNORECASE)
        if m_added:
            info["added_count"] = int(m_added.group(1))

        if "chưa có phụ đề" in line and "thử lại" in line:
            info["retries"] += 1

        if any(tag in line for tag in ("[ERR]", "[LỖI]")):
            short = line[:140]
            if short not in seen_issues:
                seen_issues.add(short)
                info["errors"].append(short)
        elif any(tag in line for tag in ("[WARN]", "[CẢNH BÁO]")):
            short = line[:140]
            if short not in seen_issues:
                seen_issues.add(short)
                info["warnings"].append(short)

    return info


def format_vnd(val) -> str:
    """Định dạng số nguyên VNĐ/kg ngắn gọn (vd: 60.000đ)."""
    if isinstance(val, (int, float)) and val > 0:
        return f"{int(val):,}".replace(",", ".") + "đ"
    return "—"


def collect_market_snapshot() -> dict:
    """Đọc dữ liệu thị trường ngày mới nhất và số tin hôm nay."""
    latest = load_json(LATEST_FILE, {})
    today_key = datetime.now(VN_TZ).strftime("%Y-%m-%d")
    today_sources = load_json(SOURCES_DIR / f"{today_key}.json", [])
    latest_day = latest.get("latest_day") or today_key
    day_obj = latest.get("days", {}).get(latest_day, {})
    avg = day_obj.get("daily_average", {})

    return {
        "today_key": today_key,
        "today_news_count": len(today_sources) if isinstance(today_sources, list) else 0,
        "latest_day": latest_day,
        "ri6_range": f"{format_vnd(avg.get('ri6_b'))} – {format_vnd(avg.get('ri6_a'))}",
        "thai_range": f"{format_vnd(avg.get('monthong_b'))} – {format_vnd(avg.get('monthong_a'))}",
    }


def write_step_summary(workflow_name: str, job_status: str, log_info: dict, snap: dict) -> None:
    """Ghi bảng tóm tắt Markdown vào $GITHUB_STEP_SUMMARY nếu chạy trên GitHub Actions."""
    summary_path = os.getenv("GITHUB_STEP_SUMMARY", "").strip()
    if not summary_path:
        return

    added = log_info["added_count"]
    added_str = f"{added} bản tin" if added is not None else "Không xác định"
    status_badge = "✅ Thành công" if job_status == "success" else f"❌ Thất bại ({job_status})"

    lines = [
        f"## 🍈 Báo cáo: {workflow_name}",
        "",
        "| Chỉ số | Giá trị |",
        "| :--- | :--- |",
        f"| **Trạng thái Job** | {status_badge} |",
        f"| **Bản tin mới thêm** | **{added_str}** |",
        f"| **Tổng tin ngày `{snap['today_key']}`** | {snap['today_news_count']} tin |",
        f"| **Ngày dữ liệu mới nhất** | `{snap['latest_day']}` |",
        f"| **Ri6 / Thái TB (`{snap['latest_day']}`)** | {snap['ri6_range']} / {snap['thai_range']} |",
        f"| **Cảnh báo / Lỗi log** | {len(log_info['warnings'])} cảnh báo, {len(log_info['errors'])} lỗi |",
    ]

    if log_info["errors"] or log_info["warnings"]:
        lines.extend(["", "### ⚠️ Chi tiết cảnh báo / lỗi nổi bật"])
        for msg in (log_info["errors"] + log_info["warnings"])[:8]:
            lines.append(f"- `{msg}`")

    try:
        with open(summary_path, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    except Exception as e:
        print(f"[WARN] Không thể ghi GITHUB_STEP_SUMMARY: {e}")


def build_telegram_html(
    workflow_name: str, job_status: str, run_url: str, log_info: dict, snap: dict
) -> str:
    """Tạo nội dung thông báo HTML an toàn cho Telegram."""
    if job_status != "success":
        header_icon, status_text = "❌", f"THẤT BẠI ({job_status})"
    elif log_info["errors"]:
        header_icon, status_text = "⚠️", f"Xong nhưng có {len(log_info['errors'])} lỗi"
    else:
        header_icon, status_text = "✅", "Hoàn tất ổn định"

    added = log_info["added_count"]
    added_text = f"<b>+{added} bản tin mới</b>" if added is not None else "Chưa rõ"

    parts = [
        f"{header_icon} <b>{html.escape(workflow_name)}</b>",
        f"• Trạng thái: <b>{html.escape(status_text)}</b>",
        f"• Kết quả phiên: {added_text} (Hôm nay {snap['today_key']}: <b>{snap['today_news_count']} tin</b>)",
        f"• Dữ liệu <code>{html.escape(snap['latest_day'])}</code>: Ri6 <b>{html.escape(snap['ri6_range'])}</b> | Thái <b>{html.escape(snap['thai_range'])}</b>",
    ]

    if log_info["warnings"] or log_info["errors"]:
        parts.append(
            f"• Log: {len(log_info['warnings'])} cảnh báo, {len(log_info['errors'])} lỗi"
        )
        top_issues = (log_info["errors"] + log_info["warnings"])[:2]
        for issue in top_issues:
            parts.append(f"  └ <code>{html.escape(issue)}</code>")

    if run_url:
        parts.append(f'🔗 <a href="{html.escape(run_url)}">Xem chi tiết GitHub Actions</a>')

    return "\n".join(parts)


def send_telegram_message(token: str, chat_id: str, thread_id: str, html_text: str) -> None:
    """Gửi tin nhắn tới Telegram Bot API (hỗ trợ message_thread_id cho Topic)."""
    endpoint = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": html_text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    if thread_id:
        payload["message_thread_id"] = int(thread_id) if thread_id.isdigit() else thread_id

    try:
        resp = requests.post(endpoint, json=payload, timeout=15)
        if resp.status_code == 200 and resp.json().get("ok"):
            print("[OK] Đã gửi thông báo kết quả về Telegram.")
        else:
            print(f"[WARN] Telegram API trả về HTTP {resp.status_code}: {resp.text[:200]}")
    except Exception as e:
        print(f"[WARN] Không thể gửi thông báo Telegram: {e}")


def main() -> None:
    workflow_name = os.getenv("WORKFLOW_NAME", "Gia Sau Rieng Workflow").strip()
    job_status = os.getenv("JOB_STATUS", "success").strip()
    run_url = os.getenv("RUN_URL", "").strip()
    log_file = os.getenv("LOG_FILE", "").strip()

    log_info = parse_run_log(log_file)
    snap = collect_market_snapshot()

    # 1. Luôn xuất bảng tổng kết lên GitHub Actions Summary
    write_step_summary(workflow_name, job_status, log_info, snap)

    # 2. Gửi Telegram nếu đã cấu hình đủ Token & Chat ID
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    thread_id = os.getenv("TELEGRAM_THREAD_ID", "").strip()

    if not token or not chat_id:
        print("[INFO] Chưa cấu hình TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID. Bỏ qua gửi Telegram.")
        return

    msg = build_telegram_html(workflow_name, job_status, run_url, log_info, snap)
    send_telegram_message(token, chat_id, thread_id, msg)


if __name__ == "__main__":
    main()
