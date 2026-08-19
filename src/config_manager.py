#!/usr/bin/env python3
"""
ZaloTool — Config Manager & Launcher
Handles config setup, persistence, and bot startup.
"""
import json
import os
import sys
import signal
import subprocess
from pathlib import Path

CONFIG_DIR = Path.home() / ".zalotool"
CONFIG_FILE = CONFIG_DIR / "config.json"
SRC_DIR = Path(__file__).parent

# ─── Banner ───
BANNER = """
\033[36m╔═══════════════════════════════════════════╗
║           ZaloTool — v1.0.0                ║
║        Zalo × Telegram Bot                 ║
╚═══════════════════════════════════════════╝\033[0m
"""

# ─── Config schema with defaults ───
DEFAULT_CONFIG = {
    "telegram_bot_token": "",
    "allowed_users": "",
    "zalo_bridge_port": "3456",
    "dm_policy": "pairing",
}


def load_config():
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return None
    return None


def save_config(config):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)


def prompt(msg, default=None):
    suffix = f" [{default}]" if default else ""
    val = input(f"  {msg}{suffix}: ").strip()
    return val if val else (default or "")


def setup_config(existing=None):
    print("\n\033[33m── Cấu hình ZaloTool ──\033[0m\n")

    config = dict(existing) if existing else dict(DEFAULT_CONFIG)

    # Telegram Bot Token (required)
    print("  📌 Lấy Token từ @BotFather trên Telegram")
    token = prompt("Telegram Bot Token", config.get("telegram_bot_token"))
    if not token:
        print("\n  ❌ Token không được để trống!")
        sys.exit(1)
    config["telegram_bot_token"] = token

    # Allowed user IDs
    print("\n  📌 ID Telegram của bạn (nhắn @userinfobot để lấy)")
    print("  📌 Để trống = cho phép tất cả mọi người")
    users = prompt("Allowed User IDs (cách nhau bởi dấu phẩy)", config.get("allowed_users"))
    config["allowed_users"] = users

    # Bridge port
    port = prompt("Zalo Bridge Port", config.get("zalo_bridge_port"))
    config["zalo_bridge_port"] = port

    # DM Policy
    print("\n  📌 DM Policy: pairing | allowlist | open")
    policy = prompt("DM Policy", config.get("dm_policy"))
    config["dm_policy"] = policy

    save_config(config)
    print("\n  \033[32m✅ Đã lưu cấu hình!\033[0m")
    return config


def choose_action(config):
    print(f"\n\033[33m── ZaloTool Menu ──\033[0m\n")
    print(f"  📊 Trạng thái: {'🟢 Đã cấu hình' if config.get('telegram_bot_token') else '🔴 Chưa cấu hình'}")
    if config.get("telegram_bot_token"):
        masked = config["telegram_bot_token"][:10] + "..." + config["telegram_bot_token"][-5:]
        print(f"  🔑 Bot Token:   {masked}")
        print(f"  👥 Users:       {config.get('allowed_users') or '(tất cả)'}")
        print(f"  🔌 Bridge Port: {config.get('zalo_bridge_port')}")
    print()
    print("  1. 🚀 Khởi động Bot")
    print("  2. ⚙️  Đổi cấu hình")
    print("  3. 🚪 Thoát")
    print()

    choice = input("  Chọn [1/2/3]: ").strip()
    return choice


def start_bot(config):
    print("\n\033[36m🤖 Đang khởi động ZaloTool ...\033[0m\n")

    # Set environment variables
    env = os.environ.copy()
    env["TELEGRAM_BOT_TOKEN"] = config["telegram_bot_token"]
    if config.get("allowed_users"):
        env["ALLOWED_USERS"] = config["allowed_users"]
    env["ZALO_BRIDGE_PORT"] = config.get("zalo_bridge_port", "3456")
    env["ZALO_BRIDGE_URL"] = f"http://localhost:{config.get('zalo_bridge_port', '3456')}"

    # Start bridge server
    bridge_js = SRC_DIR / "zalo-bridge.js"
    print(f"  ▸ Starting Zalo Bridge on port {config.get('zalo_bridge_port', '3456')} ...")
    bridge_proc = subprocess.Popen(
        ["node", str(bridge_js)],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    # Wait for bridge to be ready
    import time
    time.sleep(2)

    if bridge_proc.poll() is not None:
        stderr = bridge_proc.stderr.read().decode()
        print(f"\n  ❌ Zalo Bridge failed to start!")
        if stderr:
            print(f"  {stderr.strip()}")
        return

    print(f"  ✅ Zalo Bridge running (PID: {bridge_proc.pid})")

    # Start bot
    bot_py = SRC_DIR / "bot.py"
    print(f"  ▸ Starting Telegram Bot ...\n")
    bot_proc = subprocess.Popen(
        [sys.executable, str(bot_py)],
        env=env,
    )

    def cleanup(sig=None, frame=None):
        print("\n\033[33m\n  🛑 Đang tắt bot ...\033[0m")
        try:
            bot_proc.terminate()
            bot_proc.wait(timeout=5)
        except Exception:
            bot_proc.kill()
        try:
            bridge_proc.terminate()
            bridge_proc.wait(timeout=5)
        except Exception:
            bridge_proc.kill()
        print("  ✅ Đã tắt. Gõ 'zalo' để chạy lại.\n")
        sys.exit(0)

    signal.signal(signal.SIGINT, cleanup)
    signal.signal(signal.SIGTERM, cleanup)

    try:
        bot_proc.wait()
    except KeyboardInterrupt:
        cleanup()
    finally:
        cleanup()


def main():
    os.chdir(CONFIG_DIR)
    print(BANNER)

    config = load_config()

    if config and config.get("telegram_bot_token"):
        # Config exists — ask what to do
        while True:
            action = choose_action(config)
            if action == "1":
                start_bot(config)
                break
            elif action == "2":
                config = setup_config(config)
            elif action == "3":
                print("\n  👋 Tạm biệt!\n")
                sys.exit(0)
            else:
                print("  ⚠️  Chọn 1, 2 hoặc 3")
    else:
        # No config — first time setup
        print("  👋 Chào mừng bạn đến với ZaloTool!")
        print("  📝 Bắt đầu cấu hình ...\n")
        config = setup_config()

        while True:
            action = choose_action(config)
            if action == "1":
                start_bot(config)
                break
            elif action == "2":
                config = setup_config(config)
            elif action == "3":
                print("\n  👋 Tạm biệt!\n")
                sys.exit(0)
            else:
                print("  ⚠️  Chọn 1, 2 hoặc 3")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n  👋 Tạm biệt!\n")
        sys.exit(0)
    except EOFError:
        print("\n\n  👋 Tạm biệt!\n")
        sys.exit(0)
