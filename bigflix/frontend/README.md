# BigFlix frontend

Node 22, Next.js 15 App Router. Chạy trong thư mục này:

```sh
npm ci
node mock/server.mjs
# Terminal thứ hai
npm run dev
```

Mở http://localhost:3000, đăng ký rồi đăng nhập. Tìm Saw, Saw II, The Conjuring và bấm Xem. Đề xuất SSE đổi sang Horror, phim mới có viền teal và toast. Mock đọc trực tiếp `../../bigdata/data/processed/catalog.csv` từ frontend root; không ghi dữ liệu vào catalog. Tài khoản và sự kiện mock lưu trong RAM, mất khi dừng tiến trình.

Để thử dashboard: đặt `ADMIN_USERNAME` và `ADMIN_PASSWORD` bằng môi trường khi khởi chạy mock (không có mật khẩu mặc định), sau đó đăng nhập tài khoản đó. Mọi response mock có header `X-BigFlix-Mock: true`, FE hiển thị banner **mô phỏng**. Dashboard chỉ đọc `/api/ops/*`; không tự sinh chỉ số. Mock SSE events có sự kiện giả mỗi 5 giây. Không dùng mock ngoài phát triển local.

`NEXT_PUBLIC_API_BASE` mặc định `http://localhost:8000`. Đổi qua môi trường trước khi chạy dev hoặc build; khi build Docker truyền `--build-arg NEXT_PUBLIC_API_BASE=...`. CORS mock chỉ cho `http://localhost:3000`.

```sh
npm test
npx tsc --noEmit
npm run build
npm run test:mock
# Khi mock + dev đang chạy
node mock/smoke.mjs
```

Types trong `lib/types.ts` được viết theo hợp đồng cuối Task 1; Task 8 thay bằng types sinh từ backend. SSE truyền token bằng query theo hợp đồng, backoff 1–30 giây, đóng kết nối và timer khi unmount. REST 401 xoá token và chuyển về `/login`; 403 có thông báo quyền truy cập. Dashboard chặn hiển thị với user thường; backend vẫn phải thực thi admin guard.

Máy có ServBay shim gây lỗi Keychain có thể chạy bằng Node/npm độc lập:

```sh
export PATH=/usr/local/bin:/usr/bin:/bin:$PATH
npm --userconfig=/dev/null ci --cache .npm-cache
```

Dockerfile tạo standalone Next server, chạy bằng user `node`. Không thay đổi compose trong task này.

Dev dùng Watchpack polling để tránh giới hạn file watcher trên macOS.
