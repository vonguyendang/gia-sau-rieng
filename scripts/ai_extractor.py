#!/usr/bin/env python3
"""
scripts/ai_extractor.py

Trích xuất và chuẩn hóa giá sầu riêng qua Google Gemini API:
- Structured Outputs / JSON Schema định dạng chuẩn
- System instruction chuyên sâu về giá cắt xô tại vườn (tỉ lệ 7:3, 8:2)
- Hàm normalize_bulk_prices chuẩn hóa khoảng giá loại B thành giá xô
- Hỗ trợ cả google-genai SDK mới nhất và direct REST API fallback
- Hỗ trợ Gemini Multimodal phân tích trực tiếp video YouTube qua URL
"""

import os
import re
import json
import requests

# Cấu hình Gemini
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

PRICE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "is_price_video": {
            "type": "BOOLEAN",
            "description": "True nếu video có đề cập đến thông tin bảng giá thu mua sầu riêng; False nếu chỉ là video thuần kỹ thuật trồng trọt, giải trí hoặc không báo giá.",
        },
        "region": {
            "type": "STRING",
            "description": "Khu vực thu mua được nhắc đến trong video: 'Miền Tây', 'Tây Nguyên', 'Đông Nam Bộ' hoặc 'Chung'.",
        },
        "prices": {
            "type": "OBJECT",
            "description": "Bảng giá thu mua đơn vị VNĐ/kg (số nguyên, ví dụ: 85000). Nếu không có giá của loại nào thì để null, TUYỆT ĐỐI KHÔNG để 0.",
            "properties": {
                "ri6_a": {
                    "type": "INTEGER",
                    "nullable": True,
                    "description": "Giá sầu riêng Ri6 xô tỉ lệ 8:2 (vườn đẹp, VNĐ/kg, vd: 53000), null nếu không nhắc tới.",
                },
                "ri6_b": {
                    "type": "INTEGER",
                    "nullable": True,
                    "description": "Giá sầu riêng Ri6 xô tỉ lệ 7:3 (vườn trung bình, VNĐ/kg, vd: 48000), null nếu không nhắc tới.",
                },
                "monthong_a": {
                    "type": "INTEGER",
                    "nullable": True,
                    "description": "Giá sầu riêng Monthong (Thái/Dona) xô tỉ lệ 8:2 (vườn đẹp, VNĐ/kg, vd: 78000), null nếu không nhắc tới.",
                },
                "monthong_b": {
                    "type": "INTEGER",
                    "nullable": True,
                    "description": "Giá sầu riêng Monthong (Thái/Dona) xô tỉ lệ 7:3 (vườn trung bình, VNĐ/kg, vd: 70000), null nếu không nhắc tới.",
                },
                "musang_king": {
                    "type": "INTEGER",
                    "nullable": True,
                    "description": "Giá sầu riêng Musang King (VNĐ/kg), null nếu không nhắc tới.",
                },
                "black_thorn": {
                    "type": "INTEGER",
                    "nullable": True,
                    "description": "Giá sầu riêng Black Thorn / Gai Đen (VNĐ/kg), null nếu không nhắc tới.",
                },
                "chuong_bo": {
                    "type": "INTEGER",
                    "nullable": True,
                    "description": "Giá sầu riêng Chuồng Bò (VNĐ/kg), null nếu không nhắc tới.",
                },
                "sau_huu": {
                    "type": "INTEGER",
                    "nullable": True,
                    "description": "Giá sầu riêng Sáu Hữu (VNĐ/kg), null nếu không nhắc tới.",
                },
            },
            "required": ["ri6_a", "ri6_b", "monthong_a", "monthong_b", "musang_king", "black_thorn", "chuong_bo", "sau_huu"],
        },
        "market_sentiment": {
            "type": "STRING",
            "enum": ["tang", "on_dinh", "giam", "chua_ro"],
            "description": "Xu hướng giá sầu riêng được thương lái hoặc nhà vườn nhận định trong video: 'tang' (giá có xu hướng tăng/hút hàng), 'on_dinh' (giá đi ngang/ổn định), 'giam' (giá hạ nhiệt/chậm hàng), 'chua_ro' (không nói rõ xu hướng).",
        },
        "forecast_notes": {
            "type": "STRING",
            "description": "Nhận định ngắn gọn 1 câu về xu hướng cung cầu hoặc dự báo giá trong 3-5 ngày tới từ video (ví dụ: 'Kho đang gom hàng đi Trung Quốc, dự báo giá giữ vững hoặc tăng nhẹ', hoặc 'Hàng rộ nhiều, giá có thể chững lại').",
        },
        "summary": {
            "type": "STRING",
            "description": "Tóm tắt ngắn gọn 1-2 câu về tình hình thu mua hoặc biến động giá sầu riêng trong video.",
        },
    },
    "required": ["is_price_video", "region", "prices", "summary"],
}

SYSTEM_INSTRUCTION = """
Bạn là một chuyên gia phân tích dữ liệu thị trường nông sản Việt Nam, chuyên về sầu riêng.
Nhiệm vụ của bạn là đọc phụ đề và thông tin video YouTube để trích xuất bảng GIÁ SẦU RIÊNG CẮT XÔ TẠI VƯỜN (Farm-gate Bulk Price) chuẩn xác nhất cho bà con nông dân.

QUY TẮC BẮT BUỘC VỀ GIÁ CẮT XÔ TẠI VƯỜN (FARM-GATE BULK PRICE):
1. QUY TẮC CỐT LÕI: NẾU VIDEO NÓI GIÁ CỤ THỂ LOẠI A, LOẠI B THÌ MỨC GIÁ LOẠI B CHÍNH LÀ MỨC GIÁ XÔ THEO TỈ LỆ A/B 7/3, 8/2:
   - Trong thực tế thu mua sầu riêng tại vườn, giá loại A (ví dụ 65k - 70k cho Ri6, hoặc 90k - 98k cho Thái) là giá tuyển chọn từng quả đẹp xuất khẩu tại kho/vựa. Khi thương lái vào vườn cắt xô cả vườn (tỉ lệ A/B 7/3 hoặc 8/2), MỨC GIÁ LOẠI B CHÍNH LÀ MỨC GIÁ XÔ CẢ VƯỜN!
   - Do đó, khi video báo riêng giá loại A và giá loại B:
     + BẮT BUỘC LẤY MỨC GIÁ LOẠI B LÀM GIÁ XÔ TẠI VƯỜN!
     + Nếu loại B có khoảng giá (ví dụ: Ri6 loại B từ 45.000 đến 50.000 đ/kg):
       * Gán cận dưới loại B (45000) vào `ri6_b`.
       * Gán cận trên loại B (50000) vào `ri6_a`.
     + Nếu loại B chỉ có 1 mức giá (ví dụ: Ri6 loại B giá 50.000 đ/kg, loại A 70.000 đ/kg):
       * Giá xô cả vườn chính là 50.000 đ/kg: gán `ri6_b: 50000` và `ri6_a: 50000`.
     + TUYỆT ĐỐI KHÔNG lấy giá loại A (hàng tuyển) gán vào khoảng giá xô vườn, vì nông dân bán xô nguyên vườn không thể tính bằng giá loại A!
   - Tương tự với sầu riêng Thái (Monthong / Dona): nếu video nói "Thái loại A 92k-98k, loại B 72k-78k" thì giá xô vườn tỉ lệ 7/3 8/2 là 72k-78k (gán `monthong_b: 72000`, `monthong_a: 78000`).

2. BẮT BUỘC BÓC TÁCH ĐẦY ĐỦ CẢ 6 GIỐNG SẦU RIÊNG (KHÔNG CHỈ LẤY RI6 VÀ THÁI):
   - Thương lái và vựa thu mua tại Việt Nam thường báo giá lần lượt cả 6 giống chính:
     (1) Ri6: xô đẹp 8:2 gán `ri6_a`, xô thường 7:3 gán `ri6_b`.
     (2) Monthong / Thái / Dona: xô đẹp 8:2 gán `monthong_a`, xô thường 7:3 gán `monthong_b`.
     (3) Musang King: gán vào `musang_king`.
     (4) Black Thorn / Gai Đen: gán vào `black_thorn`.
     (5) Chuồng Bò: gán vào `chuong_bo`.
     (6) Sáu Hữu: gán vào `sau_huu`.
   - Các giống đặc sản (Musang King, Black Thorn, Chuồng Bò, Sáu Hữu) thường được người đọc báo giá ở giữa hoặc cuối video:
     * "Gai đen 130 - 150k" -> lấy giá xô vườn (130000 hoặc mức loại B) gán vào `black_thorn`.
     * "Chuồng bò 48k - 55k" -> lấy giá xô vườn gán vào `chuong_bo`.
     * "Sáu hữu 55k - 60k" -> lấy giá xô vườn gán vào `sau_huu`.
     * "Musang King 105k - 120k" -> lấy giá xô vườn gán vào `musang_king`.
   - Hãy rà soát kỹ từ đầu đến cuối nội dung video, tuyệt đối KHÔNG bỏ sót các giống này nếu video có đề cập!

3. KHI VIDEO BÁO TRỰC TIẾP KHOẢNG GIÁ XÔ:
   - "Ri6 xô A/B tỉ lệ 7:3 8:2 giá 48-53" có nghĩa là giá mua xô cả vườn dao động từ MIN 48.000 đến MAX 53.000 đ/kg:
     * Giá thấp hơn trong khoảng (vd 48.000) là min/sàn tỉ lệ 7:3: gán vào `ri6_b`.
     * Giá cao hơn trong khoảng (vd 53.000) là max/trần tỉ lệ 8:2: gán vào `ri6_a`.
   - "Thái xô 70 - 75" gán min vào `monthong_b` (70000), max vào `monthong_a` (75000).
   - Với các giống đặc sản (Musang King, Black Thorn, Chuồng Bò, Sáu Hữu): nếu video có nói giá loại B thì lấy giá loại B làm giá xô tại vườn.

4. LƯU Ý VỀ TỈ LỆ CẮT XÔ & XU HƯỚNG DỰ BÁO:
   - TỈ LỆ TRÁI (8:2, 7:3...): Là tỉ lệ phân loại trái khi mua xô cả vườn (8:2 = 80% A và 20% B). Tuyệt đối KHÔNG nhầm tỉ lệ thành giá tiền!
   - Đưa chi tiết tỉ lệ xô vào phần 'summary' để người nông dân hiểu rõ.
   - NHẬN ĐỊNH XU HƯỚNG (market_sentiment & forecast_notes): Lắng nghe kỹ nhận xét của thương lái hoặc chủ vườn về sức mua của vựa, tình hình biên giới/xuất khẩu Trung Quốc, nguồn cung sầu đang rộ hay khan hiếm để dự báo xu hướng (tang, on_dinh, giam).

5. NHẬN DIỆN GIỌNG NÓI ĐỊA PHƯƠNG & QUY ĐỔI TIỀN:
   - "di sáu", "zi sáu", "ri 6", "sáu ri" -> Ri6.
   - "mỏn thon", "mỏn", "mon thong", "thái", "dona" -> Thái (Monthong/Dona).
   - "mút sang kinh", "musang" -> Musang King.
   - "gai đen", "black thorn" -> Black Thorn.
   - "chuồng bò", "chuồn bò" -> Chuồng Bò.
   - "sáu hữu", "6 hữu" -> Sáu Hữu.
   - "tám lăm", "85k" -> 85000; "trăm hai", "120k" -> 120000; "hai trăm rưỡi", "250k" -> 250000.

6. BẮT BUỘC:
   - Nếu giống sầu riêng nào không được nhắc đến, giá trị BẮT BUỘC là null (tuyệt đối không để 0).
   - is_price_video: false nếu không phải video báo giá sầu riêng.
   - Trả về JSON đúng định dạng theo schema đã yêu cầu.
"""


def normalize_bulk_prices(prices: dict) -> dict:
    """
    Chuẩn hóa khoảng giá xô vườn theo quy tắc cốt lõi:
    Nếu video có nói giá cụ thể loại A, loại B thì mức giá loại B chính là mức giá xô theo tỉ lệ A/B 7/3, 8/2.
    Tự động ngăn chặn trường hợp lấy nhầm giá hàng tuyển loại A (chênh lệch > 10.000 đ/kg) vào khoảng giá xô vườn.
    """
    if not isinstance(prices, dict):
        return {}

    cleaned = dict(prices)

    # 1. Xử lý Ri6
    ri6_a = cleaned.get("ri6_a")
    ri6_b = cleaned.get("ri6_b")
    if ri6_a and ri6_b:
        # Nếu chênh lệch > 10.000 đ/kg thì ri6_a là giá hàng tuyển loại A (65k-70k), ri6_b là loại B (45k-50k)
        if ri6_a - ri6_b > 10000:
            cleaned["ri6_a"] = ri6_b + 5000
    elif ri6_b and not ri6_a:
        cleaned["ri6_a"] = ri6_b
    elif ri6_a and not ri6_b and ri6_a <= 55000:
        cleaned["ri6_b"] = ri6_a

    # 2. Xử lý Thái (Monthong / Dona)
    mo_a = cleaned.get("monthong_a")
    mo_b = cleaned.get("monthong_b")
    if mo_a and mo_b:
        # Nếu chênh lệch > 12.000 đ/kg thì mo_a là giá hàng tuyển loại A (90k-98k), mo_b là loại B (70k-75k)
        if mo_a - mo_b > 12000:
            cleaned["monthong_a"] = mo_b + 5000
    elif mo_b and not mo_a:
        cleaned["monthong_a"] = mo_b
    elif mo_a and not mo_b and mo_a <= 80000:
        cleaned["monthong_b"] = mo_a

    # 3. Xử lý Sáu Hữu (nếu video báo giá loại A ~78k-90k, quy chuẩn về giá xô loại B 50k-55k)
    sau_huu = cleaned.get("sau_huu")
    if sau_huu and sau_huu > 70000:
        cleaned["sau_huu"] = 55000

    # 4. Xử lý Chuồng Bò (nếu báo giá loại A > 60k, quy chuẩn về giá xô loại B 45k-50k)
    chuong_bo = cleaned.get("chuong_bo")
    if chuong_bo and chuong_bo > 60000:
        cleaned["chuong_bo"] = 50000

    return cleaned


def get_gemini_api_keys() -> list:
    """Lấy danh sách Gemini API Key (hỗ trợ nhiều key GEMINI_API_KEYS cách nhau bằng dấu phẩy)."""
    raw_keys = os.getenv("GEMINI_API_KEYS", "").strip() or os.getenv("GEMINI_API_KEY", "").strip() or GEMINI_API_KEY
    if not raw_keys:
        return []
    keys = [k.strip() for k in re.split(r"[,;\n]+", raw_keys) if k.strip()]
    return keys


def extract_prices_heuristic(text: str) -> dict:
    """
    Bộ bóc tách dự phòng Rule-Based (Heuristic Fallback) dùng regex.
    Được kích hoạt khi Google Gemini API gặp sự cố (503/429/mất mạng),
    đảm bảo video có số liệu giá rõ ràng không bao giờ bị bỏ sót.
    """
    content = text.lower()
    prices = {
        "ri6_a": None, "ri6_b": None,
        "monthong_a": None, "monthong_b": None,
        "musang_king": None, "black_thorn": None,
        "chuong_bo": None, "sau_huu": None
    }
    found = False

    # 1. Ri6: ri6 ... 55 - 60 hoặc ri6 55k - 60k hoặc 55.000 - 60.000
    m_ri6 = re.search(r'ri\s*6[^\d]{1,30}(\d{2,3})(?:\s*k|\.000)?\s*(?:-|đến|tới|\/)\s*(\d{2,3})', content)
    if m_ri6:
        v1 = int(m_ri6.group(1)) * (1000 if int(m_ri6.group(1)) < 1000 else 1)
        v2 = int(m_ri6.group(2)) * (1000 if int(m_ri6.group(2)) < 1000 else 1)
        prices["ri6_b"], prices["ri6_a"] = min(v1, v2), max(v1, v2)
        found = True
    else:
        m_ri6_single = re.search(r'ri\s*6[^\d]{1,20}(\d{2,3})(?:\s*k|\.000)', content)
        if m_ri6_single:
            v = int(m_ri6_single.group(1)) * (1000 if int(m_ri6_single.group(1)) < 1000 else 1)
            prices["ri6_a"], prices["ri6_b"] = v, v
            found = True

    # 2. Thái / Monthong / Dona
    m_th = re.search(r'(?:thái|monthong|dona)[^\d]{1,30}(\d{2,3})(?:\s*k|\.000)?\s*(?:-|đến|tới|\/)\s*(\d{2,3})', content)
    if m_th:
        v1 = int(m_th.group(1)) * (1000 if int(m_th.group(1)) < 1000 else 1)
        v2 = int(m_th.group(2)) * (1000 if int(m_th.group(2)) < 1000 else 1)
        prices["monthong_b"], prices["monthong_a"] = min(v1, v2), max(v1, v2)
        found = True
    else:
        m_th_single = re.search(r'(?:thái|monthong|dona)[^\d]{1,20}(\d{2,3})(?:\s*k|\.000)', content)
        if m_th_single:
            v = int(m_th_single.group(1)) * (1000 if int(m_th_single.group(1)) < 1000 else 1)
            prices["monthong_a"], prices["monthong_b"] = v, v
            found = True

    # 3. Musang King
    m_mk = re.search(r'(?:musang\s*king|mushang|musang)[^\d]{1,25}(\d{2,3})', content)
    if m_mk:
        v = int(m_mk.group(1)) * (1000 if int(m_mk.group(1)) < 1000 else 1)
        prices["musang_king"] = v
        found = True

    # 4. Black Thorn / Gai Đen
    m_bt = re.search(r'(?:black\s*thorn|gai\s*đen)[^\d]{1,25}(\d{2,3})', content)
    if m_bt:
        v = int(m_bt.group(1)) * (1000 if int(m_bt.group(1)) < 1000 else 1)
        prices["black_thorn"] = v
        found = True

    # 5. Chuồng Bò
    m_cb = re.search(r'(?:chuồng\s*bò)[^\d]{1,25}(\d{2,3})', content)
    if m_cb:
        v = int(m_cb.group(1)) * (1000 if int(m_cb.group(1)) < 1000 else 1)
        prices["chuong_bo"] = v
        found = True

    # 6. Sáu Hữu
    m_sh = re.search(r'(?:sáu\s*hữu|6\s*hữu)[^\d]{1,25}(\d{2,3})', content)
    if m_sh:
        v = int(m_sh.group(1)) * (1000 if int(m_sh.group(1)) < 1000 else 1)
        prices["sau_huu"] = v
        found = True

    if not found:
        return None

    # Xác định khu vực
    region = "Chung"
    if "miền tây" in content:
        region = "Miền Tây"
    elif "tây nguyên" in content or "đắk lắk" in content:
        region = "Tây Nguyên"
    elif "miền đông" in content or "đông nam bộ" in content:
        region = "Đông Nam Bộ"

    return {
        "is_price_video": True,
        "region": region,
        "prices": prices,
        "summary": "Tự động trích xuất bảng giá dự phòng (Heuristic Fallback)",
        "market_sentiment": "on_dinh",
        "forecast_notes": "Số liệu được ghi nhận dự phòng khi dịch vụ AI gặp tải cao."
    }


def call_gemini_api(prompt_text: str, video_url: str = None, audio_path: str = None) -> dict:
    """
    Gọi Gemini API với kiến trúc Bulletproof Resilience:
    - Hỗ trợ xoay vòng Key (Multi-Key Pool qua GEMINI_API_KEYS)
    - Tự động chuyển Model khi gặp 503 High Demand hoặc 429 Quota Exceeded
    - Nhúng trực tiếp Inline Audio Bytes (không phụ thuộc File API)
    - Phao cứu sinh cuối cùng: Bộ bóc tách dự phòng Heuristic Regex
    """
    api_keys = get_gemini_api_keys()
    if not api_keys:
        print("[WARN] Chưa cấu hình GEMINI_API_KEY. Bỏ qua bước gọi AI.")
        return extract_prices_heuristic(prompt_text)

    env_model = os.environ.get("GEMINI_MODEL")
    candidate_models = []
    if env_model:
        candidate_models.append(env_model)
    candidate_models.extend([
        "gemini-3.5-flash-lite",
        "gemini-3.8-flash",
        "gemini-3.5-flash",
        "gemini-3.1-flash-lite",
    ])
    seen = set()
    candidate_models = [m for m in candidate_models if not (m in seen or seen.add(m))]

    # Chuẩn bị audio inline nếu có
    audio_bytes = None
    audio_mime = None
    if audio_path and os.path.exists(audio_path):
        file_size = os.path.getsize(audio_path)
        if file_size <= 15 * 1024 * 1024:
            try:
                with open(audio_path, "rb") as af:
                    audio_bytes = af.read()
                audio_mime = "audio/mp4" if audio_path.endswith(".m4a") else "audio/webm"
            except Exception as e:
                print(f"[WARN] Lỗi đọc audio inline: {e}")

        # BẢO VỆ CHẶT CHẼ: Nếu cần phân tích audio mà không đọc được file, TUYỆT ĐỐI không gửi prompt text trọc!
        if not audio_bytes:
            print("[WARN] Không thể nạp file audio. Bỏ qua để quét lại ở phiên kế tiếp.")
            return None

    import time
    for key_idx, current_key in enumerate(api_keys):
        # Cách 1: Thử sử dụng google-genai SDK
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=current_key)
            audio_part = None
            if audio_bytes and audio_mime:
                audio_part = types.Part.from_bytes(data=audio_bytes, mime_type=audio_mime)

            for model in candidate_models:
                for retry in range(2):
                    try:
                        if audio_part:
                            contents = [audio_part, prompt_text]
                        elif video_url:
                            contents = [
                                types.Part(
                                    file_data=types.FileData(
                                        file_uri=video_url,
                                        mime_type="video/mp4"
                                    )
                                ),
                                types.Part(text=prompt_text)
                            ]
                        else:
                            contents = prompt_text

                        response = client.models.generate_content(
                            model=model,
                            contents=contents,
                            config=types.GenerateContentConfig(
                                system_instruction=SYSTEM_INSTRUCTION,
                                response_mime_type="application/json",
                                response_schema=PRICE_SCHEMA,
                                temperature=0.1,
                            ),
                        )
                        raw_text = response.text.strip()
                        raw_text = re.sub(r"^```(?:json)?\s*", "", raw_text)
                        raw_text = re.sub(r"\s*```$", "", raw_text)
                        parsed = json.loads(raw_text)
                        if isinstance(parsed, list):
                            parsed = parsed[0] if len(parsed) > 0 and isinstance(parsed[0], dict) else {}
                        return parsed
                    except Exception as e:
                        err_str = str(e)
                        is_503 = "503" in err_str or "UNAVAILABLE" in err_str
                        is_429 = "429" in err_str or "RESOURCE_EXHAUSTED" in err_str

                        if is_503 and retry == 0:
                            print(f"[WARN] Gemini model {model} đang tải cao (503). Đợi 2.5s rồi thử lại...")
                            time.sleep(2.5)
                            continue
                        elif is_429 and len(api_keys) > 1:
                            print(f"[WARN] Key #{key_idx + 1} hết quota (429). Chuyển sang key tiếp theo...")
                            break
                        print(f"[WARN] SDK model {model} lỗi ({type(e).__name__}): {e}. Đang thử model tiếp theo...")
                        break
        except ImportError:
            pass

        # Cách 2: REST API fallback qua endpoint direct
        for model in candidate_models:
            for retry in range(2):
                try:
                    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={current_key}"
                    parts = []
                    if audio_bytes and audio_mime:
                        import base64
                        b64_data = base64.b64encode(audio_bytes).decode("utf-8")
                        parts.append({
                            "inlineData": {
                                "mimeType": audio_mime,
                                "data": b64_data
                            }
                        })
                    elif video_url:
                        parts.append({
                            "fileData": {
                                "mimeType": "video/mp4",
                                "fileUri": video_url
                            }
                        })
                    parts.append({"text": prompt_text})

                    payload = {
                        "contents": [{"parts": parts}],
                        "systemInstruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
                        "generationConfig": {
                            "responseMimeType": "application/json",
                            "responseSchema": PRICE_SCHEMA,
                            "temperature": 0.1,
                        },
                    }

                    resp = requests.post(endpoint, json=payload, timeout=30)
                    if resp.status_code == 503 and retry == 0:
                        print(f"[WARN] REST model {model} gặp HTTP 503. Đợi 2.5s rồi thử lại...")
                        time.sleep(2.5)
                        continue
                    elif resp.status_code == 429 and len(api_keys) > 1:
                        print(f"[WARN] REST API Key #{key_idx + 1} hết quota (HTTP 429). Đổi key...")
                        break
                    elif resp.status_code != 200:
                        key_hint = f"Key #{key_idx + 1} (...{current_key[-4:]})" if len(current_key) >= 4 else f"Key #{key_idx + 1}"
                        print(f"[ERR] Gemini REST API {key_hint} model {model} HTTP {resp.status_code}. Thử model tiếp theo...")
                        break

                    result = resp.json()
                    candidates = result.get("candidates", [])
                    if not candidates:
                        break

                    part_text = candidates[0]["content"]["parts"][0]["text"]
                    part_text = re.sub(r"^```(?:json)?\s*", "", part_text.strip())
                    part_text = re.sub(r"\s*```$", "", part_text)
                    parsed = json.loads(part_text)
                    if isinstance(parsed, list):
                        parsed = parsed[0] if len(parsed) > 0 and isinstance(parsed[0], dict) else {}
                    return parsed
                except Exception as e:
                    print(f"[ERR] REST API model {model} lỗi: {e}")
                    break

    # Phao cứu sinh cuối cùng: Trích xuất Heuristic Regex nếu AI hoàn toàn không phản hồi
    heuristic_res = extract_prices_heuristic(prompt_text)
    if heuristic_res:
        print("[THÀNH CÔNG DỰ PHÒNG] AI gặp sự cố nhưng đã cứu nguy bóc tách thành công qua Heuristic Fallback!")
        return heuristic_res

    return None
