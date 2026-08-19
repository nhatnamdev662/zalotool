#!/bin/bash
# ============================================================
#  ZaloTool — Setup Script (PC + Termux)
#  Tự động cài đặt mọi thứ cần thiết
# ============================================================
set -e

IS_TERMUX=false
if [ -d "/data/data/com.termux" ] || [ -n "$TERMUX_VERSION" ] || command -v pkg &>/dev/null; then
    IS_TERMUX=true
fi

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

INSTALL_DIR="$HOME/.zalotool"

print_banner() {
    echo -e "${CYAN}"
    echo "╔═══════════════════════════════════════════╗"
    echo "║        ZaloTool — Setup Installer         ║"
    echo "║      Zalo × Telegram Bot Installer        ║"
    echo "╚═══════════════════════════════════════════╝"
    echo -e "${NC}"
}

info()  { echo -e "${GREEN}[✓]${NC} $1"; }
warn()  { echo -e "${YELLOW}[!]${NC} $1"; }
error() { echo -e "${RED}[✗]${NC} $1"; }
step()  { echo -e "\n${CYAN}▸ $1${NC}"; }

setup_termux() {
    step "Phát hiện Termux"
    pkg update -y 2>/dev/null || true
    pkg upgrade -y 2>/dev/null || true
    for pkg_name in git python nodejs npm curl; do
        if command -v $pkg_name &>/dev/null; then
            info "$pkg_name OK"
        else
            warn "Cài $pkg_name ..."
            pkg install -y "$pkg_name" 2>/dev/null
            info "Đã cài $pkg_name"
        fi
    done
    if [ ! -d "$HOME/storage" ]; then
        warn "Cấp quyền storage ..."
        termux-setup-storage 2>/dev/null || true
        sleep 2
        info "Đã cấp quyền storage"
    fi
}

setup_pc() {
    step "Phát hiện PC"
    for cmd_name in git python3 node npm; do
        if command -v $cmd_name &>/dev/null; then
            info "$cmd_name OK"
        else
            warn "Thiếu $cmd_name — đang cài ..."
            if [ -f /etc/debian_version ]; then
                apt-get install -y $cmd_name 2>/dev/null || true
            elif [ -f /etc/redhat-release ]; then
                yum install -y $cmd_name 2>/dev/null || true
            elif [ -f /etc/arch-release ]; then
                pacman -S --noconfirm $cmd_name 2>/dev/null || true
            elif command -v brew &>/dev/null; then
                brew install $cmd_name 2>/dev/null || true
            fi
            info "Đã cài $cmd_name"
        fi
    done
}

install_zalotool() {
    step "Cài ZaloTool"
    mkdir -p "$INSTALL_DIR"

    SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
    cp "$SCRIPT_DIR/src/bot.py" "$INSTALL_DIR/src/" 2>/dev/null || mkdir -p "$INSTALL_DIR/src" && cp "$SCRIPT_DIR/src/"*.py "$INSTALL_DIR/src/"
    cp "$SCRIPT_DIR/src/zalo-bridge.js" "$INSTALL_DIR/src/" 2>/dev/null || true
    cp "$SCRIPT_DIR/package.json" "$INSTALL_DIR/" 2>/dev/null || true
    cp "$SCRIPT_DIR/zalo" "$INSTALL_DIR/" 2>/dev/null || true
    chmod +x "$INSTALL_DIR/zalo" 2>/dev/null || true

    step "Cài Node.js dependencies"
    cd "$INSTALL_DIR"
    npm install --no-bin-links 2>/dev/null || npm install 2>/dev/null || true
    info "Node.js OK"

    step "Cài Python dependencies"
    pip3 install --break-system-packages python-telegram-bot httpx apscheduler 2>/dev/null || \
    pip3 install python-telegram-bot httpx apscheduler 2>/dev/null || true
    info "Python OK"

    step "Tạo lệnh 'zalo'"
    cat > "$INSTALL_DIR/zalo" << 'LAUNCHEOF'
#!/bin/bash
INSTALL_DIR="$HOME/.zalotool"
cd "$INSTALL_DIR"
exec python3 "$INSTALL_DIR/src/config_manager.py" "$@"
LAUNCHEOF
    chmod +x "$INSTALL_DIR/zalo"

    mkdir -p "$HOME/.local/bin"
    cp "$INSTALL_DIR/zalo" "$HOME/.local/bin/zalo"
    chmod +x "$HOME/.local/bin/zalo"

    SHELL_RC=""
    for rc in "$HOME/.bashrc" "$HOME/.bash_profile" "$HOME/.zshrc"; do
        if [ -f "$rc" ]; then SHELL_RC="$rc"; break; fi
    done

    if [ -n "$SHELL_RC" ]; then
        if ! grep -q 'zalotool' "$SHELL_RC" 2>/dev/null; then
            echo '' >> "$SHELL_RC"
            echo '# ZaloTool' >> "$SHELL_RC"
            echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$SHELL_RC"
            info "Đã thêm PATH vào $SHELL_RC"
        fi
    fi

    export PATH="$HOME/.local/bin:$PATH"
    info "Lệnh 'zalo' sẵn sàng"
}

print_usage() {
    echo ""
    echo -e "${GREEN}═══════════════════════════════════════════${NC}"
    echo -e "${GREEN}  ✅ Setup hoàn tất!${NC}"
    echo -e "${GREEN}═══════════════════════════════════════════${NC}"
    echo ""
    echo -e "  ${CYAN}1.${NC} Mở terminal mới (hoặc: ${YELLOW}source $SHELL_RC${NC})"
    echo -e "  ${CYAN}2.${NC} Gõ: ${YELLOW}zalo${NC}"
    echo -e "  ${CYAN}3.${NC} Làm theo hướng dẫn"
    echo ""
    echo -e "  ${YELLOW}Ctrl+C${NC} để tắt bot."
    echo -e "  Gõ lại ${YELLOW}zalo${NC} để khởi động lại."
    echo ""
}

print_banner
if $IS_TERMUX; then setup_termux; else setup_pc; fi
install_zalotool
print_usage
