# Bảo mật & Build (`gia-sr`)

Tài liệu tóm tắt các lớp bảo mật đang áp dụng cho **gia-sr** trên Cloudflare Pages. Vì đây là ứng dụng tra cứu giá thị trường công khai (không có đăng nhập hay dữ liệu bí mật), hệ thống tập trung vào chống XSS, bảo vệ proxy API, toàn vẹn thư viện ngoài (SRI) và làm rối JS khi build.

## 1. HTTP Security Headers (`public/_headers`)
Cloudflare Pages tự động áp dụng các header trong `public/_headers`:
- **`Content-Security-Policy` (CSP):** Chỉ cho phép tải script/style/font từ `'self'` và các CDN đã khai báo (`cdn.tailwindcss.com`, `cdn.jsdelivr.net`, `cdnjs.cloudflare.com`, `fonts.googleapis.com`, `fonts.gstatic.com`, `static.cloudflareinsights.com`). Chặn `object-src 'none'`, `base-uri 'self'`, `frame-ancestors 'self'`.
- **`X-Content-Type-Options: nosniff`**, **`X-Frame-Options: SAMEORIGIN`**, **`Referrer-Policy: strict-origin-when-cross-origin`**, **`Permissions-Policy`**, **`Strict-Transport-Security` (HSTS)**.
- **`/data/*`:** `Cache-Control: public, max-age=300, must-revalidate` để dữ liệu giá mới cập nhật nhanh nhưng vẫn tận dụng cache ngắn hạn.

## 2. Khóa CORS cho Pages Function (`functions/api/tts.js`)
- Endpoint `/api/tts` giới hạn `Access-Control-Allow-Origin: https://giasr.dangvo.io.vn` nhằm tránh các trang web khác gọi ké proxy TTS làm cạn quota miễn phí của Cloudflare Pages Functions.

## 3. Subresource Integrity (SRI) trong `public/index.html`
- Các thư viện CDN (`font-awesome@6.5.1`, `chart.js@4.4.7`) được pin phiên bản cố định và gắn `integrity="sha384-..." crossorigin="anonymous"` để chống tấn công chuỗi cung ứng (supply-chain attack).
- Khi nâng cấp phiên bản CDN, cần tính lại hash SRI:
  ```bash
  curl -sL "<URL>" | openssl dgst -sha384 -binary | openssl base64 -A
  ```

## 4. Làm rối JS khi build (`scripts/build-dist.js`)
- **Trên Cloudflare Pages (*Settings → Build*):**
  - **Build command:** `node scripts/build-dist.js`
  - **Build output directory:** `public`
- Script chỉ làm rối `public/js/` và `public/app.js` (tắt `source-map`, bật `disable-console-output`, không dùng `self-defending` để tương thích CSP), giữ nguyên `public/sw.js` để tránh lỗi Service Worker.
- Chạy local để kiểm tra: `node scripts/build-dist.js` sẽ xuất bản build ra `dist/` (đã thêm vào `.gitignore`).

## 5. Hạn chế Inspect phổ thông (`public/index.html`)
- Chặn `contextmenu` (chuột phải) và các phím tắt mở DevTools/xem nguồn (`F12`, `Ctrl/Cmd+Shift+I/J/C`, `Ctrl/Cmd+U`) trong `<head>`.

