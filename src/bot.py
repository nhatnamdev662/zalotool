#!/usr/bin/env python3
"""
ZaloTool — Telegram Bot
Main bot logic with auto-scheduler for Zalo.
"""
import asyncio
import base64
import logging
import html
import os
import sys
from datetime import datetime

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
    ContextTypes,
)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from zalo_client import ZaloClient
from scheduler import MessageScheduler

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("zalo-bot")

zalo = ZaloClient()
msg_scheduler = None  # Initialized on startup

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
ALLOWED_USERS = [
    int(uid.strip())
    for uid in os.environ.get("ALLOWED_USERS", "").split(",")
    if uid.strip().isdigit()
]


def is_allowed(user_id: int) -> bool:
    return not ALLOWED_USERS or user_id in ALLOWED_USERS


def is_admin(user_id: int) -> bool:
    if not ALLOWED_USERS:
        return True
    return user_id in ALLOWED_USERS


# ═══════════════════════════════════════════════
#  MENU & BASIC COMMANDS
# ═══════════════════════════════════════════════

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
        [InlineKeyboardButton("⏰ Lịch gửi tin", callback_data="zalo_schedules")],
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
        "📋 *Lệnh cơ bản:*\n\n"
        "/login - Đăng nhập Zalo (QR)\n"
        "/logout - Đăng xuất\n"
        "/status - Trạng thái\n"
        "/me - Thông tin tài khoản\n"
        "/friends - Bạn bè\n"
        "/groups - Danh sách nhóm\n"
        "/send `<id>` `<msg>` - Gửi tin nhắn\n"
        "/send_img `<id>` `<url>` - Gửi ảnh\n"
        "/send_link `<id>` `<url>` - Gửi link\n"
        "/send_to `<id>` - Chọn đối tượng nhắn tin\n\n"
        "⏰ *Lịch gửi tin nhắn tự động:*\n\n"
        "/sched_add - Thêm lịch gửi mới\n"
        "/sched_list - Xem danh sách lịch\n"
        "/sched_del `<id>` - Xóa lịch\n"
        "/sched_toggle `<id>` - Bật/tắt lịch\n"
        "/sched_test `<id>` - Chạy thử ngay\n\n"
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
                caption="📱 *Quét QR bằng Zalo trên điện thoại*\nQR hết hạn 60 giây.",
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
        await update.message.reply_text("⏰ QR hết hạn. /login lại")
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
    jobs = msg_scheduler.get_jobs() if msg_scheduler else {}
    active = sum(1 for j in jobs.values() if j.get("enabled", True))
    await update.message.reply_text(
        f"{emoji} *Zalo Status*\n\n"
        f"Kết nối: {'✅' if status.get('authenticated') else '❌'}\n"
        f"Profile: `{status.get('profile', 'default')}`\n"
        f"⏰ Lịch gửi: {active}/{len(jobs)} đang chạy",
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
        await update.message.reply_text("✅ Đã gửi ảnh", parse_mode="Markdown")
    else:
        await update.message.reply_text(f"❌ {result.get('error', 'Lỗi')}")


async def cmd_send_link(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        return
    if not ctx.args or len(ctx.args) < 2:
        return await update.message.reply_text("Dùng: /send_link `<id>` `<url>`", parse_mode="Markdown")
    result = await zalo.send_link(ctx.args[0], ctx.args[1])
    if result.get("success"):
        await update.message.reply_text("✅ Đã gửi link", parse_mode="Markdown")
    else:
        await update.message.reply_text(f"❌ {result.get('error', 'Lỗi')}")


pending_send_to = {}


async def cmd_send_to(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        return
    if not ctx.args:
        return await update.message.reply_text("Dùng: /send_to `<id>`\nSau đó nhắn tin sẽ gửi đến đây.", parse_mode="Markdown")
    pending_send_to[update.effective_user.id] = ctx.args[0]
    await update.message.reply_text(f"📌 Gửi đến `{ctx.args[0]}`\nNhắn tin sẽ gửi qua Zalo.", parse_mode="Markdown")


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
        "💡 Dùng /send_to `<id>` rồi nhắn tin sẽ tự gửi.\n"
        "Hoặc /send `<id>` `<msg>`.",
        parse_mode="Markdown",
    )


# ═══════════════════════════════════════════════
#  SCHEDULER COMMANDS
# ═══════════════════════════════════════════════

# States for conversation
sched_states = {}


async def cmd_sched_add(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        return
    user_id = update.effective_user.id
    sched_states[user_id] = {"step": "thread_id"}
    await update.message.reply_text(
        "⏰ *Thêm lịch gửi tin nhắn*\n\n"
        "📌 Bước 1/4: Nhập *Thread ID* (group ID) trên Zalo\n"
        "(Dùng /groups để xem danh sách nhóm)\n"
        "Nhập /cancel để hủy.",
        parse_mode="Markdown",
    )


async def cmd_sched_list(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        return
    text = msg_scheduler.format_jobs() if msg_scheduler else "❌ Scheduler chưa sẵn sàng."
    await update.message.reply_text(text, parse_mode="Markdown")


async def cmd_sched_del(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        return
    if not ctx.args:
        return await update.message.reply_text("Dùng: /sched_del `<job_id>`", parse_mode="Markdown")
    job_id = ctx.args[0]
    if msg_scheduler and msg_scheduler.remove_job(job_id):
        await update.message.reply_text(f"✅ Đã xóa lịch `{job_id}`", parse_mode="Markdown")
    else:
        await update.message.reply_text(f"❌ Không tìm thấy `{job_id}`", parse_mode="Markdown")


async def cmd_sched_toggle(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        return
    if not ctx.args:
        return await update.message.reply_text("Dùng: /sched_toggle `<job_id>`", parse_mode="Markdown")
    job_id = ctx.args[0]
    if msg_scheduler and msg_scheduler.toggle_job(job_id):
        job = msg_scheduler.get_job(job_id)
        status = "🟢 Bật" if job.get("enabled") else "🔴 Tắt"
        await update.message.reply_text(f"{status} lịch `{job_id}`", parse_mode="Markdown")
    else:
        await update.message.reply_text(f"❌ Không tìm thấy `{job_id}`", parse_mode="Markdown")


async def cmd_sched_test(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        return
    if not ctx.args:
        return await update.message.reply_text("Dùng: /sched_test `<job_id>`\nChạy thử ngay lập tức.", parse_mode="Markdown")
    job_id = ctx.args[0]
    job = msg_scheduler.get_job(job_id) if msg_scheduler else None
    if not job:
        return await update.message.reply_text(f"❌ Không tìm thấy `{job_id}`", parse_mode="Markdown")
    await update.message.reply_text(f"🚀 Đang chạy thử `{job_id}` ...")
    await msg_scheduler._send_message(job_id)
    job = msg_scheduler.get_job(job_id)
    status = job.get("last_status", "unknown") if job else "unknown"
    await update.message.reply_text(f"{'✅' if 'success' in str(status) else '❌'} Kết quả: {status}")


async def cmd_sched_cancel(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id in sched_states:
        del sched_states[user_id]
        await update.message.reply_text("❌ Đã hủy.")
    else:
        await update.message.reply_text("Không có thao tác nào đang chờ.")


# ═══════════════════════════════════════════════
#  SCHEDULER CONVERSATION HANDLER
# ═══════════════════════════════════════════════

async def handle_sched_conversation(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Handle multi-step scheduler conversation."""
    user_id = update.effective_user.id
    if user_id not in sched_states:
        return False

    state = sched_states[user_id]
    text = update.message.text.strip()

    if text == "/cancel":
        del sched_states[user_id]
        await update.message.reply_text("❌ Đã hủy.")
        return True

    step = state["step"]

    if step == "thread_id":
        state["thread_id"] = text
        state["step"] = "message"
        await update.message.reply_text(
            "📝 Bước 2/4: Nhập *nội dung tin nhắn* muốn gửi tự động\n"
            "(Có thể dùng {time} để chèn thời gian hiện tại)\n"
            "Nhập /cancel để hủy.",
            parse_mode="Markdown",
        )
        return True

    elif step == "message":
        state["message"] = text
        state["step"] = "type"
        keyboard = [
            [
                InlineKeyboardButton("🔄 Mỗi X phút", callback_data="sched_type_interval"),
                InlineKeyboardButton("📅 Hàng ngày", callback_data="sched_type_daily"),
            ],
            [
                InlineKeyboardButton("📆 Hàng tuần", callback_data="sched_type_weekly"),
            ],
        ]
        await update.message.reply_text(
            "⏰ Bước 3/4: Chọn *loại lịch*:",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="Markdown",
        )
        return True

    elif step == "time":
        state["time"] = text
        state["step"] = "confirm"
        # Auto-create
        _finalize_schedule(user_id)
        return True

    elif step == "every_minutes":
        try:
            mins = int(text)
            if mins < 1:
                raise ValueError
            state["every_minutes"] = mins
        except ValueError:
            await update.message.reply_text("⚠️ Nhập số phút (≥1). Thử lại:")
            return True
        state["step"] = "confirm"
        _finalize_schedule(user_id)
        return True

    elif step == "weekly_day":
        state["day"] = text
        state["step"] = "time"
        await update.message.reply_text(
            "🕐 Nhập *giờ gửi* (VD: 08:00, 14:30):\n"
            "Nhập /cancel để hủy.",
            parse_mode="Markdown",
        )
        return True

    elif step == "confirm":
        # This step shouldn't be reached via text
        pass

    return False


def _finalize_schedule(user_id):
    state = sched_states.get(user_id)
    if not state:
        return

    sched_type = state.get("sched_type", "interval")
    thread_id = state["thread_id"]
    message = state["message"]
    now = datetime.now().strftime("%H:%M")

    kwargs = {}

    if sched_type == "interval":
        kwargs["every_minutes"] = state.get("every_minutes", 60)
    elif sched_type == "daily":
        kwargs["time"] = state.get("time", now)
    elif sched_type == "weekly":
        kwargs["time"] = state.get("time", now)
        kwargs["day"] = state.get("day", "mon")

    # Handle {time} placeholder
    if "{time}" in message:
        message = message.replace("{time}", datetime.now().strftime("%H:%M %d/%m/%Y"))

    job_id = msg_scheduler.add_job(thread_id, message, sched_type, **kwargs)
    del sched_states[user_id]

    # Store result for async reply
    sched_states[f"_result_{user_id}"] = {
        "job_id": job_id,
        "thread_id": thread_id,
        "sched_type": sched_type,
        "message": message,
    }


async def handle_sched_result(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    result_key = f"_result_{user_id}"
    if result_key in sched_states:
        result = sched_states.pop(result_key)
        sched_type_labels = {
            "interval": f"Mỗi {result.get('every_minutes', 60)} phút",
            "daily": f"Hàng ngày lúc {result.get('time', '?')}",
            "weekly": f"Hàng tuần ({result.get('day', '?')}) lúc {result.get('time', '?')}",
        }
        await update.message.reply_text(
            f"✅ *Đã tạo lịch gửi tin!*\n\n"
            f"🆔 Job ID: `{result['job_id']}`\n"
            f"📌 Gửi đến: `{result['thread_id']}`\n"
            f"⏰ Loại: {sched_type_labels.get(result['sched_type'], result['sched_type'])}\n"
            f"💬 Nội dung: {result['message']}\n\n"
            f"Dùng /sched_test `{result['job_id']}` để chạy thử ngay.",
            parse_mode="Markdown",
        )


# Handle callback for schedule type selection
async def sched_type_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    if user_id not in sched_states or sched_states[user_id].get("step") != "type":
        return

    data = query.data
    sched_type = data.replace("sched_type_", "")
    sched_states[user_id]["sched_type"] = sched_type

    if sched_type == "interval":
        sched_states[user_id]["step"] = "every_minutes"
        await query.edit_message_text(
            "🔄 Nhập *số phút* muốn gửi lại (VD: 30, 60, 120):\n"
            "Nhập /cancel để hủy.",
            parse_mode="Markdown",
        )
    elif sched_type in ("daily", "weekly"):
        if sched_type == "weekly":
            sched_states[user_id]["step"] = "weekly_day"
            await query.edit_message_text(
                "📆 Nhập *thứ* muốn gửi (VD: mon, tue, wed, 2, 3...):\n"
                "Nhập /cancel để hủy.",
                parse_mode="Markdown",
            )
        else:
            sched_states[user_id]["step"] = "time"
            await query.edit_message_text(
                "🕐 Nhập *giờ gửi* (VD: 08:00, 14:30):\n"
                "Nhập /cancel để hủy.",
                parse_mode="Markdown",
            )


# ═══════════════════════════════════════════════
#  CALLBACK HANDLER
# ═══════════════════════════════════════════════

async def callback_handler(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data.startswith("sched_type_"):
        return await sched_type_callback(update, ctx)

    handlers = {
        "zalo_login": cmd_login,
        "zalo_me": cmd_me,
        "zalo_status": cmd_status,
        "zalo_friends": cmd_friends,
        "zalo_groups": cmd_groups,
        "zalo_schedules": cmd_sched_list,
    }
    handler = handlers.get(query.data)
    if handler:
        await handler(update, ctx)


# ═══════════════════════════════════════════════
#  MAIN
# ═══════════════════════════════════════════════

def main():
    global msg_scheduler

    if not TELEGRAM_BOT_TOKEN:
        print("❌ TELEGRAM_BOT_TOKEN không có. Chạy 'zalo' để cấu hình.")
        return

    # Initialize scheduler
    msg_scheduler = MessageScheduler(zalo)
    msg_scheduler.start()
    print("✅ Scheduler đã khởi động")

    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    # Basic commands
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

    # Scheduler commands
    app.add_handler(CommandHandler("sched_add", cmd_sched_add))
    app.add_handler(CommandHandler("sched_list", cmd_sched_list))
    app.add_handler(CommandHandler("sched_del", cmd_sched_del))
    app.add_handler(CommandHandler("sched_toggle", cmd_sched_toggle))
    app.add_handler(CommandHandler("sched_test", cmd_sched_test))
    app.add_handler(CommandHandler("cancel", cmd_sched_cancel))

    # Callbacks
    app.add_handler(CallbackQueryHandler(callback_handler))

    # Text message handler (scheduler conversation + general)
    async def combined_text_handler(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        if await handle_sched_conversation(update, ctx):
            await handle_sched_result(update, ctx)
            return
        await handle_text_message(update, ctx)

    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, combined_text_handler))

    print("🤖 ZaloTool đang chạy ... (Ctrl+C để tắt)")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n👋 Tạm biệt!")
        if msg_scheduler:
            msg_scheduler.stop()
    except EOFError:
        print("\n👋 Tạm biệt!")
