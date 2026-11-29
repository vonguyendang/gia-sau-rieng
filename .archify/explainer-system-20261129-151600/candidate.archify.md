# Kiến trúc & Luồng vận hành Hệ thống Giá Sầu Riêng {#gia-sr-architecture}

Hệ thống theo dõi giá sầu riêng hoạt động theo mô hình **Serverless 0-đ**: tự động cào tin YouTube, trích xuất bảng giá bằng Gemini AI, tổng hợp dữ liệu lịch sử và phân phối tức thì cho bà con nông dân qua Cloudflare Pages.

- **0-đ chi phí hạ tầng**: Tận dụng triệt để GitHub Actions, Cloudflare Pages CDN và Google Gemini Free Tier.
- **AI chuyên sâu giá xô**: Gemini trích xuất chính xác giá cắt xô tại vườn (7:3, 8:2) và nhận định xu hướng thị trường từ phụ đề.
- **Trải nghiệm tức thì (Offline-first)**: PWA Service Worker tải trang trong ~0.3s, hỗ trợ đọc báo giá giọng nói và tạo ảnh Zalo 100% trên thiết bị.
- **Dự báo động lượng 3-5 ngày**: Kết hợp hồi quy toán học 14 ngày với cảm quan thị trường thương lái hoàn toàn client-side.

@answer scope="Hệ thống Giá Sầu Riêng · Serverless 0-đ · PWA & AI"
@meta locale=vi

## Mô hình luồng dữ liệu toàn hệ thống {#data-pipeline}

@sequence id=system-flow title="Luồng cào giá tự động và phục vụ người dùng"
| actor cron | GitHub Actions | cloud |
| actor yt | YouTube | external |
| actor gemini | Gemini AI | backend |
| actor repo | GitHub Repo | database |
| actor cf | Cloudflare CDN | cloud |
| actor user | Người dùng PWA | frontend |
| cron | yt | Quét video 48h & tải phụ đề tiếng Việt |
| cron | gemini | Gửi prompt phân tích khoảng giá xô |
| gemini | cron | JSON: Giá xô, Vùng miền, Xu hướng | return |
| cron | repo | Tính trung bình ngày & lưu JSON |
| repo | cf | Kích hoạt deploy tự động (< 10s) |
| user | cf | Truy cập giasr.dangvo.io.vn |
| cf | user | Trả giao diện PWA & dữ liệu giá | return |

@steps id=pipeline-steps
| step1 | Quét & Lấy phụ đề | Lấy video 12 kênh nông sản uy tín, tải phụ đề tự động bằng youtube-transcript-api / yt-dlp. | system-flow | cron |
| step2 | Trích xuất AI | Gemini nhận diện giá cắt xô chuẩn (loại B làm xô), bóc tách xu hướng thị trường (tăng/giảm/ổn định). | system-flow | gemini |
| step3 | Đồng bộ 2 tầng | Chia nhỏ latest.json (30 ngày, ~40KB) và history.json (toàn bộ) để tối ưu thời gian tải mạng di động. | system-flow | repo |
| step4 | Trải nghiệm người dùng | PWA Service Worker v5 chạy offline, Web Speech API đọc giá, Canvas vẽ ảnh Zalo 1080x1080. | system-flow | user |

## Các thành phần cốt lõi của hệ thống {#components}

| Thành phần | Vai trò kỹ thuật | Công nghệ & Vị trí code | Chi phí |
| --- | --- | --- | --- |
| **Trình cào giá tự động** | Quét RSS, tải phụ đề, giãn cách an toàn tránh bị chặn IP | `scripts/youtube_crawler.py` | {good:0 VNĐ} (GitHub Actions) |
| **Bộ não AI Gemini** | Bóc tách khoảng giá xô 6 giống, chuẩn hóa giá loại A/B, đánh giá xu hướng | `scripts/ai_extractor.py` | {good:0 VNĐ} (Gemini API Free Tier) |
| **Tính toán & Phân vùng** | Tính trung bình ngày, nội suy giá Miền Tây, Miền Đông, Tây Nguyên | `scripts/price_calculator.py` | {good:0 VNĐ} (Python 3.12) |
| **Lưu trữ & Phân phối** | Lưu trữ tệp JSON lịch sử và CDN toàn cầu với SSL tự động | Cloudflare Pages (`giasr.dangvo.io.vn`) | {good:0 VNĐ} (Băng thông vô hạn) |
| **Giao diện Client PWA** | Bảng giá, biểu đồ Chart.js nét đứt dự báo, đọc giọng nói tiếng Việt, máy tính tiền | `public/index.html`, `public/js/` | {good:0 VNĐ} (HTML5/Tailwind/JS) |
| **Mô hình Dự báo 3-5 ngày** | Hồi quy động lượng giá kết hợp cảm quan thương lái chạy 100% trên máy người dùng | `public/js/forecast.js` | {good:0 VNĐ} (Client-side) |

## Điểm nổi bật & Tối ưu hiệu năng {#highlights}

@callout id=two-tier-cache level=note title="Kiến trúc tải trang siêu tốc 2 tầng (Two-tier Data Loading)"
Hệ thống không tải toàn bộ lịch sử 365 ngày ngay từ đầu. Khi mở web, ứng dụng chỉ tải `latest.json` (~48KB) giúp bảng giá hiển thị ngay lập tức trong 0.2s trên mạng 3G/4G. Chỉ khi người dùng chọn xem biểu đồ 6 tháng hoặc 1 năm, `history.json` mới được tải ngầm.
