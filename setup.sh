#!/bin/bash
set -e

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_CONFIG="$REPO_DIR/.config"
REPO_LOCAL_BIN="$REPO_DIR/.local/bin"
REPO_LOCAL_LIBEXEC="$REPO_DIR/.local/libexec"
HOME_CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}"
HOME_LOCAL_BIN="$HOME/.local/bin"
HOME_LOCAL_LIBEXEC="$HOME/.local/libexec"
REPO_UNITS="$REPO_DIR/systemd/user"
HOME_UNITS="$HOME_CONFIG/systemd/user"
FEATURES="$HOME_CONFIG/dotfiles/features"
INPUT_GROUP_ADDED=${DOTFILES_INPUT_GROUP_ADDED:-0}
BROWSER_DEFERRED=0

if [ "$(id -u)" -eq 0 ]; then
    echo "Run setup.sh as your login user, not as root." >&2
    exit 1
fi

backup_target() {
    local target="$1"
    local label="$2"
    local backup="$target.backup.$(date +%s%N)"

    mv "$target" "$backup"
    echo "Backed up existing $label to $backup"
}

link_path() {
    local source="$1"
    local target="$2"
    local label="$3"

    if [ -L "$target" ] && [ "$(readlink "$target")" = "$source" ]; then
        echo "$label already linked, skipping"
        return
    fi

    if [ -e "$target" ] || [ -L "$target" ]; then
        backup_target "$target" "$label"
    fi

    ln -s "$source" "$target"
    echo "Applied $label"
}

install_local_bins() {
    [ -d "$REPO_LOCAL_BIN" ] || return

    mkdir -p "$HOME_LOCAL_BIN"

    for SOURCE in "$REPO_LOCAL_BIN"/*; do
        [ -f "$SOURCE" ] || continue

        NAME="$(basename "$SOURCE")"
        TARGET="$HOME_LOCAL_BIN/$NAME"

        link_path "$SOURCE" "$TARGET" "$NAME"
    done

    link_path "$REPO_DIR/time.sh" "$HOME_LOCAL_BIN/dotfiles-time" "terminal clock"
}

install_workstation_helpers() {
    mkdir -p "$HOME_LOCAL_LIBEXEC"
    local source name
    for source in "$REPO_LOCAL_LIBEXEC"/*; do
        [ -f "$source" ] || continue
        name=$(basename "$source")
        link_path "$source" "$HOME_LOCAL_LIBEXEC/$name" "$name"
    done
}

# Optional services, remembered per machine in ~/.config/dotfiles/features.
OPTIONAL_UNITS="wayvnc:wayvnc.service syncthing:syncthingy.service"

feature_enabled() {
    [ -f "$FEATURES" ] && grep -qx "$1" "$FEATURES"
}

install_units() {
    command -v systemctl >/dev/null 2>&1 || return 0
    mkdir -p "$HOME_UNITS"
    local units=() pair
    if [ -x /opt/vivaldi/vivaldi-bin ] || flatpak info com.vivaldi.Vivaldi >/dev/null 2>&1; then
        units+=(vivaldi-devtools.service vivaldi-webdriver.service)
    fi
    for pair in $OPTIONAL_UNITS; do
        feature_enabled "${pair%%:*}" && units+=("${pair#*:}")
    done
    local unit
    for unit in "${units[@]}"; do
        link_path "$REPO_UNITS/$unit" "$HOME_UNITS/$unit" "$unit"
    done
    systemctl --user daemon-reload || return 0
    for unit in "${units[@]}"; do
        systemctl --user enable "$unit" >/dev/null 2>&1 || echo "Could not enable $unit" >&2
    done
}

# A tmux host without Sway records its agent sessions from a user service (a desktop's Sway config
# starts the same `agent-sessions watch`), so the desktop that lists it can restore them after a reboot.
install_session_recorder() {
    command -v sway >/dev/null 2>&1 && return 0
    command -v systemctl >/dev/null 2>&1 && command -v tmux >/dev/null 2>&1 || return 0
    mkdir -p "$HOME_UNITS"
    link_path "$REPO_UNITS/agent-sessions.service" "$HOME_UNITS/agent-sessions.service" "agent-sessions.service"
    systemctl --user daemon-reload && systemctl --user enable --now agent-sessions.service >/dev/null 2>&1 \
        || echo "Could not start agent-sessions.service" >&2
    loginctl show-user "$USER" -p Linger 2>/dev/null | grep -q yes \
        || echo "Run 'loginctl enable-linger' so agent sessions are recorded without a login."
}

# Agent skills: Claude Code reads ~/.claude/skills, Codex reads ~/.agents/skills.
install_skills() {
    local source name dir
    for source in "$REPO_DIR"/skills/*/; do
        [ -d "$source" ] || continue
        source=${source%/}
        name=$(basename "$source")
        for dir in .claude .agents; do
            [ "$dir" = .agents ] && [ ! -d "$HOME/.agents" ] && [ ! -d "$HOME/.codex" ] && continue
            [ "$dir" = .claude ] && [ ! -d "$HOME/.claude" ] && continue
            mkdir -p "$HOME/$dir/skills"
            local target="$HOME/$dir/skills/$name"
            # A backup left in a skills folder would load as a second copy of the skill.
            if { [ -e "$target" ] || [ -L "$target" ]; } && [ "$(readlink "$target")" != "$source" ]; then
                local keep="${XDG_STATE_HOME:-$HOME/.local/state}/dotfiles/replaced-skills/$dir"
                mkdir -p "$keep"
                mv "$target" "$keep/$name.$(date +%s%N)"
                echo "Moved the existing $name skill ($dir) to $keep"
            fi
            link_path "$source" "$target" "$name skill ($dir)"
        done
    done
}

# tmux reads ~/.tmux.conf before ~/.config/tmux/tmux.conf, so move an old one aside.
install_tmux_config() {
    if [ -e "$HOME/.tmux.conf" ] || [ -L "$HOME/.tmux.conf" ]; then
        backup_target "$HOME/.tmux.conf" "~/.tmux.conf"
    fi
    if command -v tmux >/dev/null 2>&1 && tmux list-sessions >/dev/null 2>&1; then
        tmux source-file "$HOME_CONFIG/tmux/tmux.conf" || true
    fi
}

while [ "${1:-}" = "--enable" ]; do
    case "${2:-}" in
        wayvnc|syncthing)
            mkdir -p "$(dirname "$FEATURES")"
            feature_enabled "$2" || echo "$2" >> "$FEATURES" ;;
        *) printf 'Usage: %s [--enable wayvnc|syncthing]... [--tools-only]\n' "$0" >&2; exit 2 ;;
    esac
    shift 2
done

if [ "${1:-}" = "--tools-only" ]; then
    if [ "$#" -ne 1 ]; then
        printf 'Usage: %s --tools-only\n' "$0" >&2
        exit 2
    fi
    install_local_bins
    install_workstation_helpers
    install_session_recorder
    install_skills
    exit 0
fi

install_local_bins
install_workstation_helpers
python3 "$REPO_DIR/scripts/install-desktop.py" "$REPO_DIR" || {
    result=$?
    if [ "$result" -ne 3 ]; then
        exit "$result"
    fi
    BROWSER_DEFERRED=1
}
mkdir -p "$HOME_CONFIG"

for SOURCE in "$REPO_CONFIG"/*; do
    [ -d "$SOURCE" ] || continue

    NAME="$(basename "$SOURCE")"
    TARGET="$HOME_CONFIG/$NAME"

    # A machine can keep its own copy of a config: list its name in ~/.config/dotfiles/keep-local.
    if [ -f "$HOME_CONFIG/dotfiles/keep-local" ] && grep -qx "$NAME" "$HOME_CONFIG/dotfiles/keep-local"; then
        echo "$NAME config kept local (keep-local)"
        continue
    fi
    link_path "$SOURCE" "$TARGET" "$NAME config"
done
install_tmux_config
install_units
install_session_recorder
install_skills
python3 "$REPO_DIR/scripts/install-agent-hooks.py" || echo "Could not wire the agent alert hooks" >&2

if command -v swaymsg >/dev/null 2>&1 && [ -n "${SWAYSOCK:-}" ]; then
    swaymsg reload || echo "Could not reload Sway; reload it manually after setup" >&2
else
    echo "Sway is not running in this shell; config will load on next Sway start"
fi

if [ "$INPUT_GROUP_ADDED" -eq 1 ]; then
    echo "Log out completely and log back in before sway-mouse-flick can read input devices."
fi

if [ "$BROWSER_DEFERRED" -eq 1 ]; then
    echo "Close Vivaldi and rerun the installer to finish applying browser preferences." >&2
    exit 3
fi
