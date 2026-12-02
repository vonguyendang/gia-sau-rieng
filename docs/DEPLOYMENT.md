# ☁️ Hướng Dẫn Triển Khai Toàn Diện (Deployment Guide)

Dự án **Gia Sau Rieng Tracker** được thiết kế theo kiến trúc **Serverless 100% Miễn Phí**:

1. **GitHub Actions:** Tự động chạy script cào giá và commit dữ liệu định kỳ mỗi 3 tiếng.
2. **Cloudflare Pages:** Hosting website tĩnh toàn cầu tốc độ cao, tự động deploy mỗi khi có commit mới.

---

## 🤖 Phần 1: Cấu Hình GitHub Actions (Tự Động Hóa 24/7)

### Bước 1: Thêm `GEMINI_API_KEY` vào GitHub Secrets

1. Mở repository dự án trên GitHub: [https://github.com/vonguyendang/gia-sau-rieng](https://github.com/vonguyendang/gia-sau-rieng).
2. Vào tab **Settings** (ở thanh menu phía trên của repository).
3. Tại menu bên trái, tìm mục **Security** $\rightarrow$ chọn **Secrets and variables** $\rightarrow$ **Actions**.
4. Nhấn nút xanh **New repository secret**.
5. Nhập các thông tin sau:
   * **Name:** `GEMINI_API_KEY` *(bắt buộc viết hoa chính xác)*
   * **Secret:** Dán mã API Key bạn đã lấy từ Google AI Studio (`AIzaSy...`).
6. Nhấn **Add secret** để lưu.

> [!TIP]
> **(Tùy chọn nâng cao) Cấu hình xoay vòng nhiều API Key `GEMINI_API_KEYS`:**
> Nếu muốn nhân đôi/nhân ba hạn ngạch miễn phí để không bao giờ bị nghẽn (429 Rate Limit):
>
> - Tạo thêm secret mới tên là `GEMINI_API_KEYS`.
> - Nhập các key từ các tài khoản Google khác nhau, cách nhau bằng dấu phẩy: `AIzaSyKey1...,AIzaSyKey2...,AIzaSyKey3...`.
> - Hệ thống sẽ tự động chuyển sang key dự phòng nếu key hiện tại hết hạn ngạch.
>
> **(Tùy chọn chống chặn YouTube trên IP GitHub) Thêm `YOUTUBE_COOKIES`:**
> Nếu YouTube báo `Sign in to confirm you're not a bot` trên IP cloud của GitHub Actions:
>
> - Đăng nhập `youtube.com` bằng **1 tài khoản Gmail phụ**, cài extension *Get cookies.txt LOCALLY* và xuất file cookies.
> - Tạo secret **`YOUTUBE_COOKIES`** trên GitHub và dán toàn bộ nội dung file cookies vào. Hệ thống sẽ tự động nạp `--cookies` cho `yt-dlp`.

---

### Bước 2: Cấp Quyền Ghi Cho GitHub Actions Bot

GitHub Actions cần quyền ghi (`write permissions`) để tự động commit file dữ liệu `history.json` và `processed_videos.json` vào nhánh `main`.

1. Vẫn trong trang **Settings** của repository:
2. Tại menu bên trái, tìm mục **Code and automation** $\rightarrow$ chọn **Actions** $\rightarrow$ **General**.
3. Cuộn xuống phần **Workflow permissions** (ở gần cuối trang):
   * Chọn tùy chọn: **Read and write permissions**.
   * Đánh dấu tích vào ô: **Allow GitHub Actions to create and approve pull requests**.
4. Nhấn nút **Save**.

---

### Bước 3: Kiểm Tra Hoặc Kích Hoạt Thủ Công Workflow

* **Lịch chạy tự động:** Workflow `update_prices.yml` được cấu hình chạy tự động 3 lần/ngày đúng các khung giờ thương lái đăng giá:
  `cron: '30 4,6,11 * * *'` (tương ứng **11h30**, **13h30** và **18h30** giờ Việt Nam).
* **Kích hoạt thủ công ngay lập tức:**
  1. Vào tab **Actions** trên repository GitHub.
  2. Tại danh sách bên trái, chọn **Auto Fetch Durian Prices**.
  3. Nhấn vào menu xổ xuống **Run workflow** $\rightarrow$ Nhấn nút xanh **Run workflow**.
  4. Quá trình chạy sẽ mất khoảng 1 - 2 phút. Sau khi chạy xong với biểu tượng tick xanh, kiểm tra commit mới nhất trên nhánh `main` sẽ thấy dữ liệu giá đã được tự động cập nhật!

---

## ⚡ Phần 2: Triển Khai Website Lên Cloudflare Pages

Cloudflare Pages là giải pháp hosting web tĩnh hàng đầu thế giới với mạng lưới CDN hơn 300 thành phố, băng thông không giới hạn và hoàn toàn miễn phí.

### Bước 1: Kết Nối Repository Với Cloudflare

1. Đăng nhập vào trang quản trị **[Cloudflare Dashboard](https://dash.cloudflare.com/)**.
2. Tại menu bên trái, chọn **Workers & Pages** $\rightarrow$ chọn tab **Pages**.
3. Nhấn nút **Connect to Git** (hoặc **Create application** $\rightarrow$ **Pages** $\rightarrow$ **Connect to Git**).
4. Cấp quyền cho Cloudflare truy cập tài khoản GitHub của bạn và chọn repository `gia-sau-rieng`.
5. Nhấn **Begin setup**.

---

### Bước 2: Thiết Lập Cấu Hình Build (Build Settings)

Tại màn hình cấu hình, điền chính xác các thông số:

| Cấu Hình                       | Giá Trị Điền                   | Giải Thích                                             |
| :------------------------------- | :--------------------------------- | :------------------------------------------------------- |
| **Project name**           | `gia-sau-rieng` *(tùy chọn)* | Tên project trên Cloudflare                            |
| **Production branch**      | `main`                           | Nhánh chứa mã nguồn chính thức                     |
| **Framework preset**       | **None**                     | Website tĩnh thuần HTML/JS                             |
| **Build command**          | *(Để trống hoàn toàn)*      | Không cần lệnh build (không dùng Node.js)           |
| **Build output directory** | `public`                         | Thư mục chứa `index.html`, `app.js` và `data/` |
| **Root directory**         | `/` *(hoặc để trống)*      | Thư mục gốc                                           |

Nhấn **Save and Deploy**.

---

### Bước 3: Hoàn Tất & Kiểm Tra Tên Miền

* Sau khoảng 15 đến 30 giây, Cloudflare Pages sẽ báo deploy thành công kèm theo đường link truy cập dạng:
  👉 `https://gia-sau-rieng.pages.dev`
* **Cơ chế cập nhật tự động:**
  Mỗi khi GitHub Actions hoàn thành việc thu thập dữ liệu và commit file `history.json` mới lên nhánh `main`, Cloudflare Pages sẽ lập tức nhận webhook và tái triển khai trang web trong vòng chưa đầy 10 giây!

---

### Bước 4 (Tùy Chọn): Gắn Tên Miền Riêng (Custom Domain)

Nếu bạn sở hữu tên miền riêng (ví dụ: `giasaurieng.vn` hoặc `gia-sr.com`):

1. Trong dashboard của Cloudflare Pages, chọn project vừa tạo $\rightarrow$ tab **Custom domains**.
2. Nhấn **Set up a custom domain** và nhập tên miền của bạn.
3. Làm theo hướng dẫn trỏ bản ghi CNAME hoặc DNS. Cloudflare sẽ tự động kích hoạt chứng chỉ bảo mật **SSL / HTTPS miễn phí**.

---

## ⏱️ Phần 3: Cấu Hình Chạy Tự Động Chuẩn Từng Giây Qua Cron-job.org (Triệt Tiêu 100% Delay)

### Tại sao nên dùng Cron-job.org kết hợp GitHub Actions?

* Tính năng `schedule` mặc định của GitHub Actions thường xuyên bị trễ hàng đợi từ 30 phút đến vài tiếng (do hàng triệu workflow toàn cầu cùng tranh giành máy chủ ảo).
* Ngược lại, lệnh gọi API **`workflow_dispatch`** luôn được GitHub ưu tiên cấp máy chủ và chạy **ngay lập tức trong vòng 5 – 10 giây**.
* **[cron-job.org](https://cron-job.org/)** là dịch vụ hẹn giờ miễn phí, ổn định và chính xác đến từng giây. Dịch vụ này sẽ đóng vai trò người "bấm nút hộ bạn" đúng vào các khung giờ vàng trong ngày.

---

### Bước 1: Tạo GitHub Personal Access Token (PAT)

Bạn có thể tạo theo 1 trong 2 cách sau:

#### Cách 1: Fine-grained Token (Bảo mật tối đa — Khuyên dùng)

1. Mở trang tạo token: [https://github.com/settings/tokens?type=beta](https://github.com/settings/tokens?type=beta) (hoặc vào **Settings** $\rightarrow$ **Developer Settings** $\rightarrow$ **Personal access tokens** $\rightarrow$ **Fine-grained tokens** $\rightarrow$ **Generate new token**).
2. Điền các trường cơ bản:
   * **Token name:** `Cronjob Price Tracker`
   * **Expiration:** Chọn `90 days` hoặc thời hạn bạn muốn.
3. **Tại mục Repository access (Quyền truy cập kho chứa):**
   * Đánh dấu chọn: **`Only select repositories`**.
   * Bấm nút **Select repositories** ngay bên dưới $\rightarrow$ Tìm và tích chọn đúng repo **`gia-sau-rieng`** (hoặc `vonguyendang/gia-sau-rieng`).
4. **Tại mục Permissions (Phân quyền):**
   * Nhấn mở rộng mục **Repository permissions**.
   * Tìm và cấp quyền **Read and write** cho 2 mục sau:
     * ✅ **Actions:** Chọn **`Read and write`** *(Bắt buộc — để kích hoạt chạy workflow qua API)*.
     * ✅ **Workflows:** Chọn **`Read and write`** *(Bắt buộc — để tương tác với các file workflow)*.
5. Cuộn xuống cuối trang nhấn nút xanh **Generate token** và **Sao chép mã token** (có dạng `github_pat_...`).

#### Cách 2: Classic Token (Truyền thống, thiết lập nhanh)

1. Mở: [https://github.com/settings/tokens](https://github.com/settings/tokens) $\rightarrow$ **Generate new token (classic)**.
2. Note: `Cronjob Price Tracker` $\rightarrow$ Expiration: `No expiration`.
3. Tích chọn 2 ô: ✅ **`repo`** và ✅ **`workflow`**.
4. Nhấn **Generate token** $\rightarrow$ **Sao chép mã token** (dạng `ghp_...`).

---

### Bước 2: Tạo 2 Lịch Hẹn Riêng Biệt Trên Cron-job.org

Dự án có **2 workflow độc lập**, bạn sẽ thực hiện bấm **Create Cronjob** 2 lần trên [cron-job.org](https://cron-job.org/):

#### 1️⃣ Cronjob 1: Cập nhật giá sầu riêng mới nhất hàng ngày

* **Title:** `Cập nhật giá sầu riêng hàng ngày`
* **URL:**`https://api.github.com/repos/vonguyendang/gia-sau-rieng/actions/workflows/update_prices.yml/dispatches`
* **Execution schedule (Cấu hình 3 khung giờ trong ngày):**

  1. Tích chọn vào nút tròn **`Custom`** (nằm ở dòng cuối cùng trong mục Execution schedule).
  2. Tại ô **Crontab expression** ngay bên dưới, bạn điền chính xác biểu thức:

     ```
     35 11,13,18 * * *
     ```

     *(Ý nghĩa: Chạy vào phút thứ **35** của các giờ **11**, **13**, và **18** hàng ngày).*
  3. Quan sát cột bên phải mục **Next executions**, bạn sẽ thấy hệ thống tự động hiển thị danh sách các mốc chạy kế tiếp đúng chuẩn giờ Việt Nam:

     * `... 11:35 AM` (Trưa — giờ vựa chốt giá sáng)
     * `... 1:35 PM` (Đầu giờ chiều)
     * `... 6:35 PM` (Chiều tối — tổng kết thị trường cả ngày)
* **Timezone:** Kiểm tra đảm bảo đang là `Asia/Ho_Chi_Minh` hoặc `Asia/Bangkok` (GMT+7).
* **Cách 1: Sử dụng tính năng `<> IMPORT FROM CURL` (Nhanh và tránh lỗi định dạng nhất - Khuyên dùng):**

  1. Ở góc dưới bên trái màn hình, nhấn nút **`<> IMPORT FROM CURL`**.
  2. Dán đoạn lệnh sau vào (thay `MÃ_TOKEN_CỦA_BẠN` bằng token `github_pat_...` hoặc `ghp_...`):
     ```bash
     curl -X POST https://api.github.com/repos/vonguyendang/gia-sau-rieng/actions/workflows/update_prices.yml/dispatches \
       -H "Accept: application/vnd.github+json" \
       -H "Authorization: Bearer MÃ_TOKEN_CỦA_BẠN" \
       -H "X-GitHub-Api-Version: 2022-11-28" \
       -H "User-Agent: Durian-Tracker" \
       -H "Content-Type: application/json" \
       -d '{"ref":"main"}'
     ```
  3. Bấm **Import**, hệ thống sẽ tự động điền URL, Method POST, Headers và Body chuẩn 100%.
* **Cách 2: Cấu hình thủ công trong tab ADVANCED:**

  * **Headers:**
    * `Accept`: `application/vnd.github+json`
    * `Authorization`: `Bearer MÃ_TOKEN_CỦA_BẠN` *(lưu ý: có chữ Bearer và 1 khoảng trắng trước mã token)*
    * `User-Agent`: `Durian-Tracker`
    * `Content-Type`: `application/json`
    * `X-GitHub-Api-Version`: `2022-11-28`
  * **Request Body:**
    ```json
    {"ref":"main"}
    ```

    *(Lưu ý: Dấu ngoặc kép phải là chuẩn thẳng `"` ASCII, không dùng dấu ngoặc cong `“` `”` để tránh lỗi 400 Bad Request).*
* Bấm nút màu cam **CREATE** (góc dưới bên phải) để lưu.

---

#### 2️⃣ Cronjob 2: Cào lùi dữ liệu lịch sử tự động (Backfill)

* **Title:** `Cào lùi dữ liệu lịch sử (Backfill)`
* **URL:**`https://api.github.com/repos/vonguyendang/gia-sau-rieng/actions/workflows/backfill_history.yml/dispatches`
* **Execution schedule (Giờ chạy ban đêm):**

  * Cách 1: Tích chọn nút tròn **`Every day at`** $\rightarrow$ chọn giờ là **`2` : `15`**.
  * Cách 2: Tích chọn **`Custom`** $\rightarrow$ điền Crontab expression: `15 2 * * *`.
* **Timezone:** Chọn `Asia/Ho_Chi_Minh` (GMT+7).
* **Cách 1: Sử dụng tính năng `<> IMPORT FROM CURL` (Khuyên dùng):**

  1. Nhấn nút **`<> IMPORT FROM CURL`** (góc dưới bên trái).
  2. Dán đoạn lệnh sau:
     ```bash
     curl -X POST https://api.github.com/repos/vonguyendang/gia-sau-rieng/actions/workflows/backfill_history.yml/dispatches \
       -H "Accept: application/vnd.github+json" \
       -H "Authorization: Bearer MÃ_TOKEN_CỦA_BẠN" \
       -H "X-GitHub-Api-Version: 2022-11-28" \
       -H "User-Agent: Durian-Tracker" \
       -H "Content-Type: application/json" \
       -d '{"ref":"main","inputs":{"limit_per_channel":"6"}}'
     ```
  3. Bấm **Import**.
* **Cách 2: Cấu hình thủ công trong tab ADVANCED:**

  * **Headers:** Thêm 5 headers tương tự như Cronjob 1.
  * **Request Body:**
    ```json
    {"ref":"main","inputs":{"limit_per_channel":"6"}}
    ```
* Bấm nút màu cam **CREATE** để lưu.

---

#### 3️⃣ Cronjob 3: Tự động dọn dẹp lịch sử các workflow (Cleanup)

* **Title:** `Dọn dẹp lịch sử workflow runs`
* **URL:** `https://api.github.com/repos/vonguyendang/gia-sau-rieng/actions/workflows/cleanup_workflows.yml/dispatches`
* **Execution schedule (Chạy định kỳ dọn rác 1 lần/tuần hoặc mỗi ngày):**

  * Tích chọn nút tròn **`Custom`** $\rightarrow$ điền Crontab expression:
    ```text
    0 3 * * 0
    ```

    *(Ý nghĩa: Chạy vào lúc 03:00 sáng Chủ Nhật hàng tuần).*
* **Timezone:** Chọn `Asia/Ho_Chi_Minh` (GMT+7).
* **Cách 1: Sử dụng tính năng `<> IMPORT FROM CURL` (Khuyên dùng):**

  1. Nhấn nút **`<> IMPORT FROM CURL`** (góc dưới bên trái).
  2. Dán đoạn lệnh sau:
     ```bash
     curl -X POST https://api.github.com/repos/vonguyendang/gia-sau-rieng/actions/workflows/cleanup_workflows.yml/dispatches \
       -H "Accept: application/vnd.github+json" \
       -H "Authorization: Bearer MÃ_TOKEN_CỦA_BẠN" \
       -H "X-GitHub-Api-Version: 2022-11-28" \
       -H "User-Agent: Durian-Tracker" \
       -H "Content-Type: application/json" \
       -d '{"ref":"main","inputs":{"retain_days":"1","keep_minimum_runs":"2"}}'
     ```
  3. Bấm **Import**.
* **Cách 2: Cấu hình thủ công trong tab ADVANCED:**

  * **Headers:** Thêm 5 headers tương tự như Cronjob 1.
  * **Request Body:**
    ```json
    {"ref":"main","inputs":{"retain_days":"1","keep_minimum_runs":"2"}}
    ```
* Bấm nút màu cam **CREATE** để lưu.

---

### Bước 3: Kiểm Tra Thử Nghiệm Ngay Lập Tức

1. Trong danh sách Cronjob trên `cron-job.org`, bạn tìm từng cronjob vừa tạo và nhấn vào biểu tượng **Chạy thử (Run now / biểu tượng Play $\blacktriangleright$)**.
2. Kiểm tra cột kết quả thực thi:
   * Nếu hiện **Status: 204 No Content** (hoặc `204 OK`) màu xanh lá $\rightarrow$ **Cấu hình chuẩn xác 100%!**
3. Mở tab **Actions** trên GitHub: Bạn sẽ thấy ngay lập tức tiến trình tương ứng đang quay vòng vàng chạy tức thì mà không hề bị delay dù chỉ 1 giây!

---

## 📲 Phần 4: Giám Sát Workflow & Cấu Hình Bot Thông Báo Telegram (Tùy Chọn)

Để biết mỗi lần workflow chạy **có lấy được bản tin giá mới hay không** hoặc **có gặp lỗi API/YouTube hay không** mà không cần mở GitHub kiểm tra thủ công, bạn có thể theo dõi qua GitHub hoặc gắn Bot Telegram gửi báo cáo thẳng về điện thoại (miễn phí 100%).

### Cách kiểm tra nhanh trên GitHub (Không cần Bot)

| Nội dung cần kiểm tra                        | Cách xem nhanh                                                                                                                                                                                                                                                                                               |
| :---------------------------------------------- | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Có lấy được giá mới không?**    | Mở danh sách **Commits** của repo: nếu commit `chore(data)` có thay đổi file trong `public/data/sources/YYYY-MM-DD.json` $\rightarrow$ **có bản tin mới**. Nếu chỉ sửa `processed_videos.json` / `latest.json` $\rightarrow$ **chỉ quét, không có giá mới**. |
| **Có lỗi YouTube / Gemini API không?** | Vào tab **Actions** $\rightarrow$ bấm vào lần chạy gần nhất $\rightarrow$ mở log bước chạy Python và kiểm tra các dòng `[WARN]`, `[ERR]` hoặc dòng tổng kết `=== HOÀN TẤT. Thêm mới X bản ghi... ===`.                                                                |

---

### Bước 1: Tạo Bot Telegram & Lấy `TELEGRAM_BOT_TOKEN`

1. Mở ứng dụng **Telegram**, tìm kiếm tài khoản chính thức **`@BotFather`** (có dấu tích xanh).
2. Nhấn **Start** (hoặc gửi lệnh `/start`).
3. Gửi lệnh `/newbot` để tạo bot mới:
   * Nhập **Tên hiển thị** cho bot (ví dụ: `Báo Giá Sầu Riêng`).
   * Nhập **Username** cho bot, bắt buộc kết thúc bằng `bot` (ví dụ: `giasaurieng_notify_bot`).
4. `@BotFather` sẽ trả về đoạn mã **HTTP API Token** có dạng:
   ```text
   1234567890:AAHxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
   ```

   $\rightarrow$ Lưu lại chuỗi này làm **`TELEGRAM_BOT_TOKEN`**.
5. **Quan trọng:** Nhấn vào link bot bạn vừa tạo trong tin nhắn của `@BotFather` và bấm **Start** (hoặc nhắn `/start`) để kích hoạt cuộc hội thoại. *(Telegram chặn bot tự nhắn trước nếu bạn chưa bấm Start).*

---

### Bước 1.5: Cập nhật Hình ảnh & Thông tin Giới thiệu cho Bot (Khuyên dùng)

Để bot hiển thị chuyên nghiệp khi bấm xem hồ sơ hoặc chia sẻ vào nhóm/Supergroup, mở **`@BotFather`** $\rightarrow$ gửi `/mybots` $\rightarrow$ chọn bot vừa tạo $\rightarrow$ **Edit Bot** (hoặc gõ trực tiếp các lệnh sau):

#### 1. Bộ hình ảnh chuẩn dự án (tải về từ repo)

| Loại ảnh | Lệnh `@BotFather` | Kích thước chuẩn | Xem trước & Tải file |
| :--- | :--- | :---: | :--- |
| **Ảnh đại diện (Botpic)** | `/setuserpic` | `512 × 512 px` | ![Avatar Giá Sầu Riêng Bot](images/telegram-bot-avatar.png) <br> [`docs/images/telegram-bot-avatar.png`](images/telegram-bot-avatar.png) |
| **Ảnh banner giới thiệu (Description Picture)** | `/setdescriptionpic` | `640 × 360 px` | ![Banner Giá Sầu Riêng Bot](images/telegram-bot-description.png) <br> [`docs/images/telegram-bot-description.png`](images/telegram-bot-description.png) |

*(Lưu ý: Telegram yêu cầu đúng chuẩn **`640 × 360 px`** cho `/setdescriptionpic` — file trong repo đã được căn đúng kích thước này, khi gửi vào `@BotFather` nhớ bỏ chọn nén ảnh hoặc gửi dưới dạng Photo/File chuẩn).*

#### 2. Nội dung giới thiệu chuẩn (Copy & Dán vào `@BotFather`)

* **Tên hiển thị (`/setname`):**
  ```text
  Giá Sầu Riêng Bot
  ```
* **Giới thiệu ngắn ở trang hồ sơ (`/setabouttext` — tối đa 120 ký tự):**
  ```text
  Bot giám sát tự động & báo giá sầu riêng cắt xô tại vườn (6 giống) từ YouTube qua GitHub Actions + Gemini AI.
  ```
* **Mô tả chi tiết ở màn hình chào (`/setdescription` — tối đa 512 ký tự):**
  ```text
  🍈 GIÁ SẦU RIÊNG BOT — GIÁM SÁT & BÁO GIÁ TỰ ĐỘNG 24/7

  Bot tự động gửi báo cáo sau mỗi phiên chạy GitHub Actions:
  • Bảng giá cắt xô tại vườn đủ 6 giống: Ri6, Thái (Monthong), Musang King, Black Thorn, Chuồng Bò, Sáu Hữu (kèm tăng/giảm so với phiên trước).
  • Thống kê số kênh quét, bản tin mới thu thập, số video xử lý qua Text/Audio/Regex.
  • Cảnh báo tức thì khi hôm nay 0 tin, YouTube chặn hoặc Gemini API lỗi.
  • Báo cáo lịch sử backfill & dọn dẹp workflow.

  🌐 Website: https://giasr.dangvo.io.vn
  ```

---

### Bước 2: Lấy `TELEGRAM_CHAT_ID` (và `TELEGRAM_THREAD_ID` nếu gửi vào Topic)

* **Cách 1: Dành cho chat cá nhân (Nhanh nhất):**
  1. Đảm bảo bạn đã nhắn `/start` cho bot mới tạo ở Bước 1.
  2. Mở trình duyệt và truy cập địa chỉ sau (thay `<TOKEN>` bằng mã bot ở Bước 1):
     ```text
     https://api.telegram.org/bot<TOKEN>/getUpdates
     ```
  3. Tìm trường `"chat":{"id": 123456789, ...}` trong kết quả JSON trả về. Con số `123456789` chính là **`TELEGRAM_CHAT_ID`** của bạn.

* **Cách 2: Dành cho Nhóm thường hoặc Topic trong Supergroup (Khuyên dùng - 10 giây):**
  1. Thêm bot vào Supergroup và cấp quyền **Gửi tin nhắn** (nên cấp quyền **Admin** cho bot để tránh bị giới hạn quyền trong Topic).
  2. Mở đúng **Topic** muốn nhận thông báo, chuột phải (hoặc chạm giữ) vào **1 tin nhắn bất kỳ trong Topic đó** $\rightarrow$ **Copy Message Link**.
  3. Link sao chép được có dạng:
     ```text
     https://t.me/c/2147483647/15/89
     ```
     * **`TELEGRAM_CHAT_ID`:** Ghép `-100` vào trước cụm số đầu tiên $\rightarrow$ **`-1002147483647`**.
     * **`TELEGRAM_THREAD_ID`:** Chính là cụm số ở giữa (`message_thread_id`) $\rightarrow$ **`15`**.
     * *(Nếu là nhóm thường không bật Topic, hoặc muốn gửi vào topic mặc định **#General** với link dạng `.../c/2147483647/89`, bạn **không cần** tạo `TELEGRAM_THREAD_ID`).*

> [!TIP]
> Nếu dùng API `/getUpdates` để kiểm tra ID trong nhóm/topic: hãy tag `@ten_bot` khi nhắn thử trong topic (hoặc vào `@BotFather` $\rightarrow$ `/mybots` $\rightarrow$ **Bot Settings** $\rightarrow$ **Group Privacy** $\rightarrow$ **Turn off**), sau đó tìm `"chat":{"id": -100...}` và `"message_thread_id": 15`.

---

### Bước 3: Lưu Token, Chat ID & Thread ID vào GitHub Secrets

1. Truy cập repo trên GitHub $\rightarrow$ **Settings** $\rightarrow$ **Secrets and variables** $\rightarrow$ **Actions**.
2. Nhấn **New repository secret** và tạo các secrets sau:
   * **`TELEGRAM_BOT_TOKEN`** *(Bắt buộc)*: Mã token lấy từ `@BotFather`.
   * **`TELEGRAM_CHAT_ID`** *(Bắt buộc)*: ID chat cá nhân (`123456789`) hoặc ID nhóm/supergroup (`-100...`).
   * **`TELEGRAM_THREAD_ID`** *(Tùy chọn - chỉ thêm nếu muốn gửi vào 1 Topic cụ thể)*: ID số nguyên của Topic (ví dụ `15`).

*(Nếu chạy thử trên máy local, có thể khai báo thêm các biến này vào file `.env`).*

---

### Bước 4: Cơ chế Thông báo Tự động trong Workflow

Cả 3 workflow (`.github/workflows/update_prices.yml`, `.github/workflows/backfill_history.yml`, và `.github/workflows/cleanup_workflows.yml`) đều đã tích hợp sẵn bước báo cáo tổng kết với điều kiện `if: always()`:

* **Luôn xuất GitHub Step Summary:** Ngay cả khi chưa cấu hình Telegram, mỗi lần chạy xong đều tạo bảng thống kê chi tiết trực tiếp trong tab **Actions**.
* **Thông báo đầy đủ qua Telegram (qua [`scripts/notify_telegram.py`](../scripts/notify_telegram.py)):**
  * Trạng thái job, nguồn kích hoạt (`schedule`, `workflow_dispatch`), và trạng thái commit/push lên Cloudflare Pages.
  * Thống kê phạm vi quét (số kênh, video mới, phương thức lấy qua Text/Audio/Regex dự phòng, số tin mới thêm & tổng tin trong ngày).
  * Bảng giá ngày mới nhất **đủ 6 giống sầu riêng** (Ri6, Thái, Musang King, Black Thorn, Chuồng Bò, Sáu Hữu) kèm chênh lệch so với phiên trước.
  * Cảnh báo chủ động khi hôm nay vẫn `0 tin` sau 12h trưa, Circuit Breaker kích hoạt, danh sách video lỗi chờ quét lại và tóm tắt lỗi `[WARN]`/`[ERR]`.
  * Hỗ trợ gửi đúng vào **Topic** trong Supergroup qua `TELEGRAM_THREAD_ID`, không bao giờ làm gián đoạn pipeline nếu mạng Telegram lỗi.

#### Mẫu tin nhắn Bot gửi về Telegram sau mỗi phiên chạy

```text
✅ Cập nhật giá sầu riêng tự động (schedule · 11:36 01/12/2026)
• Trạng thái: Hoàn tất ổn định
• Quét: 7 kênh / 4 video → +3 bản tin (Hôm nay: 5 tin)
• Nguồn xử lý: Audio 1 | Regex dự phòng 0 | Bỏ qua 1
• Deploy: Đã commit & push (Cloudflare đang build)

🆕 Bản tin mới thêm:
  • giá sầu riêng trưa nay ngày 01/12/2026 (ID: abc123)
  • Giá sầu riêng hôm nay 1/12/2026 miền tây (ID: def456)

📊 Giá ngày 2026-12-01 (6 giống):
  • Ri6: 55k–58.5k (-0.8k)
  • Thái: 95k–100k (-5k)
  • Musang King: 110k (-5k)
  • Black Thorn: 130k (-5k)
  • Chuồng Bò: 48.5k (-4.5k)
  • Sáu Hữu: 60k (-5k)

🔗 Xem log chi tiết trên GitHub Actions
```

---

## 🖥️ Phần 5: Cấu Hình Hybrid Runner (Chạy Máy Nhà Khi Bật + Fallback Cloud Khi Tắt)

Kiến trúc **Hybrid Runner** đã tích hợp sẵn trong [`.github/workflows/update_prices.yml`](../.github/workflows/update_prices.yml) và [`.github/workflows/backfill_history.yml`](../.github/workflows/backfill_history.yml):

* **Khi máy tính ở nhà đang bật (Runner Online):** Nếu bước Cloud vẫn còn video bị YouTube chặn hoàn toàn, job `fetch-local-fallback` tự động chạy trên **`self-hosted`** bằng IP mạng VN.
* **Khi máy tính ở nhà đang tắt/ngủ (Runner Offline):** GitHub giữ `fetch-local-fallback` ở trạng thái `Queued` tới khi mở máy; nếu bị hủy/tắt máy giữa chừng (`cancelled`), job `notify-on-cancel` trên Cloud (`ubuntu-latest`) vẫn tự động bắn thông báo về Telegram.

### Bước 1: Cài đặt Self-hosted Runner trên máy Mac (Làm 1 lần)

1. Mở GitHub Repo $\rightarrow$ **Settings** $\rightarrow$ **Actions** $\rightarrow$ **Runners** $\rightarrow$ bấm nút xanh **New self-hosted runner**.
2. Chọn hệ điều hành **macOS** (Apple Silicon `ARM64` hoặc `x64` tùy máy).
3. Mở Terminal trên máy Mac, tạo thư mục riêng (ví dụ `~/actions-runner`) rồi copy và chạy lần lượt các lệnh tải & `./config.sh` mà GitHub hiển thị sẵn trên màn hình:
   ```bash
   mkdir -p ~/actions-runner && cd ~/actions-runner
   # Dán các lệnh curl / tar / ./config.sh từ GitHub vào đây
   ```
   *(Khi `./config.sh` hỏi Runner group / name / labels / work folder, cứ bấm **Enter** để chọn mặc định).*
4. Cài đặt runner chạy ngầm tự động mỗi khi bạn mở máy:
   ```bash
   ./svc.sh install
   ./svc.sh start
   ```
5. Kiểm tra trạng thái trên GitHub: Quay lại **Settings $\rightarrow$ Actions $\rightarrow$ Runners**, thấy trạng thái **Idle** (chấm xanh) là thành công.

*(Trên máy Mac cần có sẵn `python3` và `git` — nếu chạy trên Windows/Linux, làm tương tự theo hướng dẫn GitHub ở bước chọn OS).*

---

### Bước 2: Thêm secret `GH_PAT` để tự động kiểm tra trạng thái Runner

`GITHUB_TOKEN` mặc định không có quyền đọc danh sách Runners qua API (`/actions/runners`), nên cần thêm `GH_PAT` để job `select-runner` kiểm tra được máy nhà đang Online hay Offline:

1. Vào GitHub cá nhân $\rightarrow$ **Settings** (góc trên bên phải) $\rightarrow$ **Developer settings** $\rightarrow$ **Personal access tokens** $\rightarrow$ **Fine-grained tokens** $\rightarrow$ **Generate new token**.
2. Cấu hình token:
   * **Repository access:** Chọn *Only select repositories* $\rightarrow$ chọn `gia-sau-rieng`.
   * **Permissions $\rightarrow$ Repository permissions:** Chọn **Administration: Read-only** *(bắt buộc để đọc trạng thái Runners)* và **Actions: Read-only**.
3. Copy token vừa tạo, vào Repo $\rightarrow$ **Settings** $\rightarrow$ **Secrets and variables** $\rightarrow$ **Actions** $\rightarrow$ **New repository secret**:
   * **Name:** `GH_PAT`
   * **Secret:** Dán token vừa tạo.

> [!NOTE]
> Nếu chưa cấu hình `GH_PAT`, hệ thống vẫn chạy bình thường và mặc định chọn `ubuntu-latest` (không gây lỗi workflow).

---

### Kiểm tra nhanh & Xử lý sự cố

| Tình huống | Cách kiểm tra |
| :--- | :--- |
| **Xem phiên vừa rồi chạy ở đâu?** | Mở tab **Actions** $\rightarrow$ chọn run $\rightarrow$ bấm vào job `select-runner` $\rightarrow$ xem dòng `Selected runner: self-hosted` hoặc `ubuntu-latest`. |
| **Tạm dừng chạy trên máy nhà** | Chạy `./svc.sh stop` trong `~/actions-runner` (workflow tự chuyển về `ubuntu-latest`). |
| **Bật lại runner trên máy nhà** | Chạy `./svc.sh start` trong `~/actions-runner`. |
