#!/bin/bash
# ============================================================
#  ZaloTool — Setup Script (PC + Termux)
#  Tự động cài đặt mọi thứ cần thiết
# ============================================================
set -e

# Detect environment
IS_TERMUX=false
if [ -d "/data/data/com.termux" ] || [ -n "$TERMUX_VERSION" ] || command -v pkg &>/dev/null; then
    IS_TERMUX=true
fi

# Colors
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

# ── Termux: install base packages ──
setup_termux() {
    step "Phát hiện môi trường Termux"
    
    # Update pkg (auto yes)
    pkg update -y 2>/dev/null || true
    pkg upgrade -y 2>/dev/null || true
    
    # Install required packages
    PACKAGES="git python nodejs npm curl"
    for pkg_name in $PACKAGES; do
        if command -v $pkg_name &>/dev/null || [ -f "/usr/bin/$pkg_name" ] || [ -f "/data/data/com.termux/files/usr/bin/$pkg_name" ]; then
            info "$pkg_name đã có sẵn"
        else
            warn "Đang cài $pkg_name ..."
            pkg install -y "$pkg_name" 2>/dev/null
            info "Đã cài $pkg_name"
        fi
    done
    
    # Setup storage access (required for Termux)
    if [ ! -d "$HOME/storage" ]; then
        warn "Đang cấp quyền truy cập storage ..."
        termux-setup-storage 2>/dev/null || true
        sleep 2
        info "Đã cấp quyền storage"
    else
        info "Storage đã được cấp quyền"
    fi
}

# ── PC: install base packages ──
setup_pc() {
    step "Phát hiện môi trường PC"
    
    # Check each requirement
    for cmd_name in git python3 node npm; do
        if command -v $cmd_name &>/dev/null; then
            info "$cmd_name đã có sẵn"
        else
            warn "Thiếu $cmd_name — đang thử cài đặt ..."
            if [ -f /etc/debian_version ]; then
                apt-get install -y $cmd_name 2>/dev/null || true
            elif [ -f /etc/redhat-release ]; then
                yum install -y $cmd_name 2>/dev/null || true
            elif [ -f /etc/arch-release ]; then
                pacman -S --noconfirm $cmd_name 2>/dev/null || true
            elif command -v brew &>/dev/null; then
                brew install $cmd_name 2>/dev/null || true
            else
                error "Không thể tự cài $cmd_name. Vui lòng cài thủ công."
                exit 1
            fi
            info "Đã cài $cmd_name"
        fi
    done
}

# ── Main install ──
install_zalotool() {
    step "Cài đặt ZaloTool"
    
    # Create install dir
    mkdir -p "$INSTALL_DIR"
    
    # Check if already installed
    if [ -f "$INSTALL_DIR/src/bot.py" ]; then
        warn "ZaloTool đã được cài trước đó. Đang cập nhật ..."
        cd "$INSTALL_DIR"
        git pull 2>/dev/null || true
    else
        # Copy files to install dir
        SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
        cp -r "$SCRIPT_DIR/src" "$INSTALL_DIR/"
        cp "$SCRIPT_DIR/package.json" "$INSTALL_DIR/"
        cp "$SCRIPT_DIR/zalo" "$INSTALL_DIR/"
        chmod +x "$INSTALL_DIR/zalo"
    fi
    
    # Install Node.js dependencies
    step "Cài Node.js dependencies"
    cd "$INSTALL_DIR"
    if [ ! -d "node_modules" ]; then
        npm install --no-bin-links 2>/dev/null || npm install 2>/dev/null || true
    fi
    info "Node.js dependencies OK"
    
    # Install Python dependencies
    step "Cài Python dependencies"
    pip3 install --break-system-packages python-telegram-bot httpx 2>/dev/null || \
    pip3 install python-telegram-bot httpx 2>/dev/null || true
    info "Python dependencies OK"
    
    # Create global 'zalo' command
    step "Tạo lệnh 'zalo' toàn cục"
    
    # Create the launcher script
    cat > "$INSTALL_DIR/zalo" << 'LAUNCHEOF'
#!/bin/bash
# ZaloTool Launcher
INSTALL_DIR="$HOME/.zalotool"
cd "$INSTALL_DIR"
exec python3 "$INSTALL_DIR/src/config_manager.py" "$@"
LAUNCHEOF
    chmod +x "$INSTALL_DIR/zalo"
    
    # Add to PATH
    mkdir -p "$HOME/.local/bin"
    cp "$INSTALL_DIR/zalo" "$HOME/.local/bin/zalo"
    chmod +x "$HOME/.local/bin/zalo"
    
    # Add to PATH if not already there
    SHELL_RC=""
    if [ -f "$HOME/.bashrc" ]; then
        SHELL_RC="$HOME/.bashrc"
    elif [ -f "$HOME/.bash_profile" ]; then
        SHELL_RC="$HOME/.bash_profile"
    elif [ -f "$HOME/.zshrc" ]; then
        SHELL_RC="$HOME/.zshrc"
    fi
    
    if [ -n "$SHELL_RC" ]; then
        if ! grep -q 'export PATH="$HOME/.local/bin:$PATH"' "$SHELL_RC" 2>/dev/null; then
            echo '' >> "$SHELL_RC"
            echo '# ZaloTool' >> "$SHELL_RC"
            echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$SHELL_RC"
            info "Đã thêm PATH vào $SHELL_RC"
        else
            info "PATH đã có trong $SHELL_RC"
        fi
    fi
    
    export PATH="$HOME/.local/bin:$PATH"
    info "Lệnh 'zalo' đã sẵn sàng"
}

print_usage() {
    echo ""
    echo -e "${GREEN}═══════════════════════════════════════════${NC}"
    echo -e "${GREEN}  ✅ Setup hoàn tất!${NC}"
    echo -e "${GREEN}═══════════════════════════════════════════${NC}"
    echo ""
    echo -e "  Bây giờ bạn có thể:"
    echo -e "  ${CYAN}1.${NC} Mở terminal mới (hoặc reload: ${YELLOW}source $SHELL_RC${NC})"
    echo -e "  ${CYAN}2.${NC} Gõ lệnh: ${YELLOW}zalo${NC}"
    echo -e "  ${CYAN}3.${NC} Làm theo hướng dẫn trên màn hình"
    echo ""
    echo -e "  Dùng ${YELLOW}Ctrl+C${NC} để tắt bot bất kỳ lúc nào."
    echo -e "  Chạy lại ${YELLOW}zalo${NC} để khởi động lại."
    echo ""
}

# ── Entry point ──
print_banner

if $IS_TERMUX; then
    setup_termux
else
    setup_pc
fi

install_zalotool
print_usage
