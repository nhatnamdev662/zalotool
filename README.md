# 🤖 ZaloTool — Zalo × Telegram Bot

Quản lý Zalo ngay trên Telegram. Gửi tin nhắn, xem bạn bè, nhóm — tất cả từ Telegram.

## ⚡ Cài đặt nhanh

### PC (Linux/Mac/Windows WSL)

```bash
git clone https://github.com/nhatnamdev662/zalotool.git
cd zalotool
bash setup.sh
```

Sau khi setup xong, mở terminal mới và gõ:
```bash
zalo
```

### Termux (Android)

Mở Termux và chạy:
```bash
git clone https://github.com/nhatnamdev662/zalotool.git
cd zalotool
bash setup.sh
```

Sau đó:
```bash
zalo
```

## 📋 Yêu cầu

- **Git**
- **Node.js** >= 18
- **Python 3** >= 3.8
- **Telegram Bot Token** (tạo từ [@BotFather](https://t.me/BotFather))

## 🎮 Cách dùng

Sau khi setup, gõ `zalo` để:

1. **Nhập cấu hình** (lần đầu)
2. **Chọn khởi động bot** hoặc **đổi cấu hình**
3. **Đăng nhập Zalo** bằng cách quét QR
4. **Sử dụng** các lệnh trên Telegram

### Lệnh Telegram — Cơ bản

| Lệnh | Mô tả |
|---|---|
| `/start` | Menu chính |
| `/login` | Đăng nhập Zalo (QR) |
| `/logout` | Đăng xuất |
| `/status` | Trạng thái kết nối |
| `/me` | Thông tin tài khoản |
| `/friends` | Danh sách bạn bè |
| `/groups` | Danh sách nhóm |
| `/send <id> <msg>` | Gửi tin nhắn |
| `/send_img <id> <url>` | Gửi ảnh |
| `/send_link <id> <url>` | Gửi link |
| `/send_to <id>` | Chọn đối tượng → nhắn tin tự gửi |

### Lệnh Telegram — Lịch gửi tin nhắn tự động

| Lệnh | Mô tả |
|---|---|
| `/sched_add` | Thêm lịch gửi mới (hướng dẫn từng bước) |
| `/sched_list` | Xem tất cả lịch đang có |
| `/sched_del <id>` | Xóa lịch |
| `/sched_toggle <id>` | Bật/tắt lịch |
| `/sched_test <id>` | Chạy thử ngay lập tức |
| `/cancel` | Hủy thao tác đang dở |

#### Ví dụ sử dụng lịch gửi

**Gửi mỗi 30 phút:**
```
/sched_add
→ Nhập Thread ID: 123456789
→ Nhập nội dung: Báo cáo tự động lúc {time}
→ Chọn: Mỗi X phút
→ Nhập: 30
```

**Gửi hàng ngày lúc 8h sáng:**
```
/sched_add
→ Thread ID: group_id
→ Nội dung: Chào buổi sáng! {time}
→ Chọn: Hàng ngày
→ Nhập giờ: 08:00
```

**Gửi hàng tuần thứ 2:**
```
/sched_add
→ Thread ID: group_id
→ Nội dung: Báo cáo tuần
→ Chọn: Hàng tuần
→ Nhập thứ: mon
→ Nhập giờ: 09:00
```

### Ctrl+C để tắt bot

Gõ lại `zalo` để khởi động lại.

## ⚠️ Cảnh báo

Sử dụng Zalo automation có thể khiến tài khoản bị khóa. Sử dụng trên tài khoản phụ hoặc tự chịu trách nhiệm.

## 📄 License

MIT
