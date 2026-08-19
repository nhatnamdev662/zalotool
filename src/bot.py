#!/usr/bin/env python3
"""
ZaloTool — Telegram Bot
Main bot logic for Zalo integration via Telegram.
"""
import asyncio
import base64
import logging
import html
import os
import sys

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
    ContextTypes,
)

# Add src to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from zalo_client import ZaloClient

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("zalo-bot")

zalo = ZaloClient()

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
ALLOWED_USERS = [
    int(uid.strip())
    for uid in os.environ.get("ALLOWED_USERS", "").split(",")
    if uid.strip().isdigit()
]


def is_allowed(user_id: int) -> bool:
    return not ALLOWED_USERS or user_id in ALLOWED_USERS


async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        return await update.message.reply_text("⛔ Không có quyền truy cập.")
    keyboard = [
        [InlineKeyboardButton("🔐 Đăng nhập Zalo", callback_data="zalo_login")],
        [
            InlineKeyboardButton("👤 Tài khoản", callback_data="zalo_me"),
            InlineKeyboardButton("📊 Trạng thái", callback_data="zalo_status"),
        ],
        [
            InlineKeyboardButton("👥 Bạn bè", callback_data="zalo_friends"),
            InlineKeyboardButton("📋 Nhóm", callback_data="zalo_groups"),
        ],
    ]
    await update.message.reply_text(
        "🤖 *ZaloTool — Zalo × Telegram*\n\n"
        "Thao tác Zalo ngay trên Telegram.\n"
        "Chọn lệnh bên dưới:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown",
    )


async def cmd_help(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        return
    await update.message.reply_text(
        "📋 *Lệnh:*\n\n"
        "/login - Đăng nhập Zalo (QR)\n"
        "/logout - Đăng xuất\n"
        "/status - Trạng thái\n"
        "/me - Thông tin tài khoản\n"
        "/friends - Danh sách bạn bè\n"
        "/groups - Danh sách nhóm\n"
        "/send_to `<id>` - Chọn người/nhóm gửi tin\n"
        "/send `<id>` `<msg>` - Gửi tin nhắn\n"
        "/send_img `<id>` `<url>` - Gửi ảnh\n"
        "/send_link `<id>` `<url>` - Gửi link\n"
        "/help - Trợ giúp\n\n"
        "💡 Dùng /send_to chọn đối tượng, rồi nhắn tin sẽ tự gửi.",
        parse_mode="Markdown",
    )


async def cmd_login(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        return
    status = await zalo.health()
    if status.get("authenticated"):
        return await update.message.reply_text("✅ Đã đăng nhập Zalo rồi!")
    await update.message.reply_text("🔄 Đang tạo mã QR, vui lòng đợi ...")
    try:
        result = await zalo.login_start()
    except Exception as e:
        return await update.message.reply_text(f"❌ Lỗi: {e}")
    if result.get("status") == "already_logged_in":
        return await update.message.reply_text("✅ Đã đăng nhập Zalo rồi!")
    if result.get("status") == "qr_ready":
        qr_data = result.get("qr", "")
        if qr_data.startswith("data:image"):
            qr_data = qr_data.split(",", 1)[1]
        try:
            qr_bytes = base64.b64decode(qr_data)
            await update.message.reply_photo(
                photo=qr_bytes,
                caption="📱 *Quét QR bằng Zalo trên điện thoại*\nMở Zalo → Menu → Quét mã QR\nQR hết hạn sau 60 giây.",
                parse_mode="Markdown",
            )
        except Exception:
            return await update.message.reply_text("❌ Không tạo được QR. Thử lại.")
        for _ in range(60):
            await asyncio.sleep(2)
            st = await zalo.login_status()
            if st.get("status") == "logged_in":
                return await update.message.reply_text("✅ Đăng nhập thành công!")
            if st.get("status") == "error":
                return await update.message.reply_text(f"❌ {st.get('error', 'Lỗi')}")
        await update.message.reply_text("⏰ QR hết hạn. Thử lại với /login")
    else:
        await update.message.reply_text(f"❌ {result.get('error', 'Lỗi')}")


async def cmd_logout(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        return
    result = await zalo.logout()
    msg = "✅ Đã đăng xuất" if result.get("status") == "logged_out" else f"❌ {result}"
    await update.message.reply_text(msg)


async def cmd_status(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        return
    status = await zalo.health()
    emoji = "🟢" if status.get("authenticated") else "🔴"
    await update.message.reply_text(
        f"{emoji} *Zalo Status*\n\n"
        f"Kết nối: {'✅ Đã đăng nhập' if status.get('authenticated') else '❌ Chưa đăng nhập'}\n"
        f"Profile: `{status.get('profile', 'default')}`",
        parse_mode="Markdown",
    )


async def cmd_me(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        return
    info = await zalo.me()
    if "error" in info:
        return await update.message.reply_text(f"❌ {info['error']}")
    await update.message.reply_text(
        f"👤 *Tài khoản Zalo*\n\n"
        f"ID: `{info.get('userId', 'N/A')}`\n"
        f"Tên: {html.escape(str(info.get('displayName', 'N/A')))}",
        parse_mode="Markdown",
    )


async def cmd_friends(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        return
    await update.message.reply_text("🔄 Đang tải ...")
    friends = await zalo.friends()
    if isinstance(friends, dict) and "error" in friends:
        return await update.message.reply_text(f"❌ {friends['error']}")
    if not friends:
        return await update.message.reply_text("📭 Không có bạn bè.")
    lines = [f"👥 *Bạn bè ({len(friends)})*\n"]
    for f in friends[:50]:
        name = f.get("displayName", "N/A")
        uid = f.get("userId", "N/A")
        lines.append(f"• {html.escape(str(name))} (`{uid}`)")
    if len(friends) > 50:
        lines.append(f"\n... và {len(friends) - 50} người nữa")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def cmd_groups(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        return
    await update.message.reply_text("🔄 Đang tải ...")
    groups = await zalo.groups()
    if isinstance(groups, dict) and "error" in groups:
        return await update.message.reply_text(f"❌ {groups['error']}")
    if not groups:
        return await update.message.reply_text("📭 Không có nhóm.")
    items = []
    if isinstance(groups, dict):
        for gid, gdata in groups.items():
            if isinstance(gdata, dict):
                items.append((gid, gdata.get("groupName", gdata.get("name", gid))))
            else:
                items.append((gid, str(gdata)))
    else:
        items = [(g.get("groupId", ""), g.get("groupName", "N/A")) for g in groups]
    lines = [f"📋 *Nhóm ({len(items)})*\n"]
    for gid, gname in items[:30]:
        lines.append(f"• {html.escape(str(gname))} (`{gid}`)")
    if len(items) > 30:
        lines.append(f"\n... và {len(items) - 30} nhóm nữa")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def cmd_send(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        return
    if not ctx.args or len(ctx.args) < 2:
        return await update.message.reply_text("Dùng: /send `<id>` `<tin nhắn>`", parse_mode="Markdown")
    thread_id = ctx.args[0]
    message = " ".join(ctx.args[1:])
    result = await zalo.send_message(thread_id, message)
    if result.get("success"):
        await update.message.reply_text(f"✅ Đã gửi đến `{thread_id}`", parse_mode="Markdown")
    else:
        await update.message.reply_text(f"❌ {result.get('error', 'Lỗi')}")


async def cmd_send_img(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        return
    if not ctx.args or len(ctx.args) < 2:
        return await update.message.reply_text("Dùng: /send_img `<id>` `<url>`", parse_mode="Markdown")
    result = await zalo.send_image(ctx.args[0], ctx.args[1])
    if result.get("success"):
        await update.message.reply_text(f"✅ Đã gửi ảnh", parse_mode="Markdown")
    else:
        await update.message.reply_text(f"❌ {result.get('error', 'Lỗi')}")


async def cmd_send_link(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        return
    if not ctx.args or len(ctx.args) < 2:
        return await update.message.reply_text("Dùng: /send_link `<id>` `<url>`", parse_mode="Markdown")
    result = await zalo.send_link(ctx.args[0], ctx.args[1])
    if result.get("success"):
        await update.message.reply_text(f"✅ Đã gửi link", parse_mode="Markdown")
    else:
        await update.message.reply_text(f"❌ {result.get('error', 'Lỗi')}")


pending_send_to = {}


async def cmd_send_to(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        return
    if not ctx.args:
        return await update.message.reply_text("Dùng: /send_to `<id>`\nSau đó nhắn tin sẽ được gửi đến đây.", parse_mode="Markdown")
    pending_send_to[update.effective_user.id] = ctx.args[0]
    await update.message.reply_text(f"📌 Chọn gửi đến `{ctx.args[0]}`\nNhắn tin bây giờ sẽ gửi qua Zalo.", parse_mode="Markdown")


async def handle_text_message(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        return
    user_id = update.effective_user.id
    text = update.message.text
    if user_id in pending_send_to:
        thread_id = pending_send_to[user_id]
        result = await zalo.send_message(thread_id, text)
        if result.get("success"):
            await update.message.reply_text(f"✅ Đã gửi đến Zalo `{thread_id}`", parse_mode="Markdown")
        else:
            await update.message.reply_text(f"❌ {result.get('error', 'Lỗi')}")
        return
    await update.message.reply_text(
        "💡 Dùng /send_to `<id>` để chọn đối tượng,\n"
        "rồi nhắn tin sẽ tự gửi.\n"
        "Hoặc /send `<id>` `<tin nhắn>`.",
        parse_mode="Markdown",
    )


async def callback_handler(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    handlers = {
        "zalo_login": cmd_login,
        "zalo_me": cmd_me,
        "zalo_status": cmd_status,
        "zalo_friends": cmd_friends,
        "zalo_groups": cmd_groups,
    }
    handler = handlers.get(query.data)
    if handler:
        await handler(update, ctx)


def main():
    if not TELEGRAM_BOT_TOKEN:
        print("❌ TELEGRAM_BOT_TOKEN không có. Chạy 'zalo' để cấu hình.")
        return

    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("login", cmd_login))
    app.add_handler(CommandHandler("logout", cmd_logout))
    app.add_handler(CommandHandler("status", cmd_status))
    app.add_handler(CommandHandler("me", cmd_me))
    app.add_handler(CommandHandler("friends", cmd_friends))
    app.add_handler(CommandHandler("groups", cmd_groups))
    app.add_handler(CommandHandler("send", cmd_send))
    app.add_handler(CommandHandler("send_img", cmd_send_img))
    app.add_handler(CommandHandler("send_link", cmd_send_link))
    app.add_handler(CommandHandler("send_to", cmd_send_to))
    app.add_handler(CallbackQueryHandler(callback_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_message))

    print("🤖 ZaloTool đang chạy ... (Ctrl+C để tắt)")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
