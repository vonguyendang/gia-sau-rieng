#!/usr/bin/env python3
"""
scripts/backfill_history.py

Script cào lùi lịch sử (Backfill) video thật từ YouTube:
1. Quét danh sách video trong quá khứ của các kênh trong channels.json
2. Lọc video báo giá sầu riêng
3. Lấy phụ đề tiếng Việt
4. Phân tích qua Gemini API (lấy giá xô tại vườn)
5. Cập nhật vào public/data/history.json
"""

import os
import sys
import json
import time
import re
import shutil
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "public" / "data"
CHANNELS_FILE = DATA_DIR / "channels.json"
PROCESSED_FILE = DATA_DIR / "processed_videos.json"
HISTORY_FILE = DATA_DIR / "history.json"
ENV_FILE = ROOT_DIR / ".env"

# Tự động nạp .env
if ENV_FILE.exists():
    try:
        with open(ENV_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    k, v = k.strip(), v.strip().strip('"').strip("'")
                    if k and not os.getenv(k):
                        os.environ[k] = v
    except Exception:
        pass

# Đảm bảo thư mục scripts nằm trong sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent))

# Import các hàm từ fetch_prices
from fetch_prices import (
    fetch_channel_videos,
    fetch_all_channel_videos,
    get_video_transcript,
    download_video_audio,
    call_gemini_api,
    calculate_daily_average,
    calculate_regional_data,
    normalize_bulk_prices,
    load_json,
    save_json,
    save_split_data,
    safe_sleep,
    is_durian_title,
    has_durian_content,
    extract_date_from_title,
    VN_TZ,
)
from utils import parse_title_date
from youtube_crawler import fetch_watch_upload_dt


def main():
    max_videos_per_channel = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    print(f"=== BẮT ĐẦU CÀO LÙI LỊCH SỬ THẬT TỪ YOUTUBE (Tối đa {max_videos_per_channel} video/kênh) ===")

    channels = load_json(CHANNELS_FILE, [])
    processed_videos = load_json(PROCESSED_FILE, {})
    history_data = load_json(HISTORY_FILE, {"last_updated": "", "days": {}})

    # Sắp xếp kênh ưu tiên lên đầu
    channels = sorted(channels, key=lambda c: (not c.get("is_primary", False), c.get("priority", 99)))

    total_backfilled = 0

    for ch in channels:
        if not ch.get("enabled", True):
            continue

        cid = ch.get("channel_id")
        handle = ch.get("handle", "")
        name = ch.get("name")
        region = ch.get("region", "Chung")

        now_vn = datetime.now(VN_TZ)

        def _is_candidate_durian(v):
            vid_id = v.get("video_id")
            if not vid_id or not is_durian_title(v.get("title", "")):
                return False
            if vid_id in processed_videos:
                pv = processed_videos[vid_id]
                if pv.get("has_transcript") is True or pv.get("transcript_retries", 0) >= 3:
                    return False
            td = parse_title_date(v.get("title", ""), now_vn)
            if td and (now_vn.date() - td).days > 366:
                return False
            return True

        print(f"\n>> Đang lấy danh sách video cũ trong 1 năm từ: {name} ({handle or cid})")
        videos = fetch_all_channel_videos(
            cid,
            handle,
            max_items=4500,
            stop_check=lambda vids: sum(1 for item in vids if _is_candidate_durian(item)) >= max_videos_per_channel,
        )
        print(f"   Tìm thấy {len(videos)} video trong phạm vi quét của kênh.")

        # Lọc nghiêm ngặt: TIÊU ĐỀ phải chứa 'sầu riêng' (không tính @handle) và nằm trong 366 ngày
        durian_videos = [
            v for v in videos
            if is_durian_title(v.get("title", ""))
            and not ((td := parse_title_date(v.get("title", ""), now_vn)) and (now_vn.date() - td).days > 366)
        ]
        print(f"   -> Có {len(durian_videos)} video sầu riêng trong vòng 1 năm.")

        # Lọc ra các video CHƯA TỪNG xử lý hoặc trước đó chưa kịp có phụ đề (thử lại tối đa 3 lần để không cạn kiệt quota AI)
        unprocessed_videos = [
            v for v in durian_videos
            if v["video_id"] not in processed_videos or (
                processed_videos[v["video_id"]].get("has_transcript") is not True
                and processed_videos[v["video_id"]].get("transcript_retries", 0) < 3
            )
        ]
        print(f"   -> Có {len(unprocessed_videos)} video sầu riêng chưa xử lý (sẽ xử lý tối đa {max_videos_per_channel} video đợt này).")

        if not unprocessed_videos:
            print("   -> Kênh này đã xử lý hết các video sầu riêng tìm thấy. Bỏ qua.")
            continue

        for v in unprocessed_videos[:max_videos_per_channel]:
            vid = v["video_id"]
            title = v["title"]
            pub_dt = v["published_dt"]

            print(f"\n   [+] Đang xử lý: [{vid}] {title}")
            transcript = get_video_transcript(vid)
            video_url = v.get("link") or f"https://www.youtube.com/watch?v={vid}"

            if not transcript:
                print(f"       -> Phụ đề text chưa sẵn sàng (YouTube rate-limit). Tải luồng âm thanh nhẹ để Gemini nghe trực tiếp...")
                audio_file = download_video_audio(vid)
                prompt = f"""
KÊNH: {name} (Khu vực mặc định: {region})
TIÊU ĐỀ VIDEO: {title}
Hãy nghe âm thanh và xem thông tin video để trích xuất bảng giá sầu riêng cắt xô tại vườn chuẩn xác nhất.
"""
                extracted = None
                if audio_file and os.path.exists(audio_file):
                    extracted = call_gemini_api(prompt, audio_path=audio_file)
                    try:
                        shutil.rmtree(os.path.dirname(audio_file), ignore_errors=True)
                    except Exception:
                        pass
                else:
                    print("       -> Không tải được audio qua yt-dlp. Chuyển sang gửi thẳng URL YouTube cho Gemini đọc...")
                    extracted = call_gemini_api(prompt, video_url=video_url)

                if not extracted:
                    prev_retries = processed_videos.get(vid, {}).get("transcript_retries", 0) + 1
                    print(f"       -> Không thể phân tích video qua Gemini (Lần {prev_retries}/3). Ghi nhận bỏ qua.")
                    processed_videos[vid] = {
                        "channel_id": cid,
                        "title": title,
                        "processed_at": datetime.now(VN_TZ).isoformat(),
                        "has_transcript": False if prev_retries < 3 else None,
                        "transcript_retries": prev_retries,
                        "is_price_video": False,
                    }
                    save_json(PROCESSED_FILE, processed_videos)
                    safe_sleep(3.0, 5.0, msg="chờ sau khi video không phân tích được")
                    continue
            else:
                # Kiểm tra an toàn phụ đề
                if not has_durian_content(title, transcript):
                    print("       -> Phụ đề không chứa thông tin về sầu riêng. Ghi nhận bỏ qua.")
                    processed_videos[vid] = {
                        "channel_id": cid,
                        "title": title,
                        "processed_at": datetime.now(VN_TZ).isoformat(),
                        "has_transcript": True,
                        "is_price_video": False,
                    }
                    save_json(PROCESSED_FILE, processed_videos)
                    safe_sleep(2.0, 4.0, msg="nghỉ ngắn")
                    continue

                print(f"       -> Lấy được phụ đề ({len(transcript)} ký tự). Đang gửi Gemini phân tích giá xô...")

                prompt = f"""
KÊNH: {name} (Khu vực mặc định: {region})
TIÊU ĐỀ VIDEO: {title}
NỘI DUNG PHỤ ĐỀ:
\"\"\"{transcript[:8000]}\"\"\"
"""
                extracted = call_gemini_api(prompt)

            if not extracted:
                print("       -> [LỖI] Gemini API không trả về kết quả.")
                safe_sleep(4.0, 7.0, msg="chờ sau lỗi AI")
                continue

            is_price_video = extracted.get("is_price_video", False)
            raw_prices = extracted.get("prices", {})
            prices = normalize_bulk_prices(raw_prices)
            summary = extracted.get("summary", "")
            reg = extracted.get("region") or region

            processed_videos[vid] = {
                "channel_id": cid,
                "title": title,
                "processed_at": datetime.now(VN_TZ).isoformat(),
                "has_transcript": True,
                "is_price_video": is_price_video,
                "prices": prices if is_price_video else None,
            }
            save_json(PROCESSED_FILE, processed_videos)

            if is_price_video:
                has_exact_pub = v.get("has_exact_pub_date", True)
                if has_exact_pub:
                    day_key = extract_date_from_title(title, pub_dt.astimezone(VN_TZ), strict_recency=True)
                    pub_iso = v["published_at"]
                else:
                    day_key = extract_date_from_title(title, now_vn, strict_recency=False)
                    need_upload_check = (not day_key) or (
                        (now_vn.date() - datetime.strptime(day_key, "%Y-%m-%d").date()).days <= 3
                    )
                    upload_dt = fetch_watch_upload_dt(vid) if need_upload_check else None
                    if upload_dt:
                        day_key = extract_date_from_title(title, upload_dt, strict_recency=True)
                    pub_iso = upload_dt.isoformat() if upload_dt else (f"{day_key}T12:00:00+07:00" if day_key else v["published_at"])

                if not day_key:
                    print("       -> [Bỏ qua] Video cũ không xác định được ngày đăng thực tế.")
                    continue

                day_age = (now_vn.date() - datetime.strptime(day_key, "%Y-%m-%d").date()).days
                if day_age > 366:
                    print(f"       -> [Bỏ qua] Bản tin ngày {day_key} đã quá giới hạn 1 năm ({day_age} ngày).")
                    continue

                print(f"       -> ✅ Trích xuất thành công ngày {day_key}: {prices}")

                if day_key not in history_data["days"]:
                    history_data["days"][day_key] = {
                        "daily_average": {},
                        "sources": [],
                    }

                source_item = {
                    "video_id": vid,
                    "title": title,
                    "channel_name": name,
                    "channel_id": cid,
                    "video_url": v["link"],
                    "published_at": pub_iso,
                    "region": reg,
                    "summary": summary,
                    "prices": prices,
                }

                sources = history_data["days"][day_key].setdefault("sources", [])
                if not any(s.get("video_id") == vid for s in sources):
                    sources.append(source_item)
                    total_backfilled += 1

                # Tính lại giá trung bình và giá phân bổ 3 khu vực
                daily_avg = calculate_daily_average(sources)
                history_data["days"][day_key]["daily_average"] = daily_avg
                history_data["days"][day_key]["by_region"] = calculate_regional_data(sources, daily_avg)
                history_data["last_updated"] = datetime.now(VN_TZ).isoformat()
                save_split_data(history_data)
            else:
                print("       -> Video không chứa thông tin báo giá sầu riêng.")

            # Nghỉ ngẫu nhiên an toàn giữa các video
            safe_sleep(3.5, 6.5, msg="giãn cách an toàn giữa các video cũ")

        # Nghỉ an toàn khi chuyển kênh
        safe_sleep(4.0, 8.0, msg="chuyển kênh tiếp theo")

    # Sắp xếp lại danh sách ngày theo thứ tự thời gian
    history_data["days"] = dict(sorted(history_data["days"].items()))
    save_split_data(history_data)

    print(f"\n=== HOÀN TẤT CÀO LÙI LỊCH SỬ. Đã thêm mới {total_backfilled} bản ghi giá thật vào history.json ===")


if __name__ == "__main__":
    main()

