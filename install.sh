#!/usr/bin/env bash
# KediCAD installer - links this folder into FreeCAD's Mod directory.
#
# POSIX counterpart of install.ps1. Nothing is copied, it is LINKED: there is
# one source, this folder. After "git pull", FreeCAD loads the new version on
# its next start.
#
#     ./install.sh                          # find everything automatically
#     ./install.sh --freecad-cmd /path/to/FreeCADCmd
#     ./install.sh --force                  # replace an existing link
#
# FreeCAD must be 1.1 or newer. On Linux the AppImage works either directly
# (--freecad-cmd /path/to/FreeCAD.AppImage) or through its console binary.

set -u

SOURCE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FORCE=0
FREECAD_CMD_OVERRIDE=""
PROBLEMS=0

ok()     { printf '  [+] %s\n' "$*"; }
warn()   { printf '  [!] %s\n' "$*"; }
fail()   { printf '  [x] %s\n' "$*"; PROBLEMS=$((PROBLEMS + 1)); }
header() { printf '\n%s\n' "$*"; }

while [ $# -gt 0 ]; do
    case "$1" in
        --freecad-cmd) FREECAD_CMD_OVERRIDE="${2:-}"; shift 2 ;;
        --force)       FORCE=1; shift ;;
        -h|--help)     sed -n '2,17p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) fail "unknown option: $1"; exit 2 ;;
    esac
done

printf '\nKediCAD installer\nsource: %s\n' "$SOURCE"

# --- 1. Is this really the KediCAD folder ---------------------------------
header "1) Repository"
if [ -f "$SOURCE/InitGui.py" ] && [ -f "$SOURCE/kedicad/conversation.py" ]; then
    ok "repository files found"
else
    fail "this folder is not the KediCAD repository (InitGui.py / kedicad/ missing)"
    exit 1
fi

# --- 2. FreeCAD -----------------------------------------------------------
header "2) FreeCAD 1.1+"

# Runs a FreeCAD console command with a Python one-liner and returns the value
# printed on a MARKED line. Not the last line: FreeCAD starts every installed
# addon before running -c, and addons print at startup ("AICopilot module
# loaded." broke the first version of this).
_run_fc() {
    local cmd="$1" code="$2"
    "$cmd" -c "$code" 2>/dev/null | sed -n 's/^KEDICAD_MARK=//p' | tail -n 1
}

declare -a CANDIDATES=()
if [ -n "$FREECAD_CMD_OVERRIDE" ]; then
    CANDIDATES+=("$FREECAD_CMD_OVERRIDE")
fi
for c in FreeCADCmd freecadcmd; do
    command -v "$c" >/dev/null 2>&1 && CANDIDATES+=("$c")
done
# macOS bundles
shopt -s nullglob 2>/dev/null || true
for b in /Applications/FreeCAD*.app; do
    [ -x "$b/Contents/Resources/bin/freecadcmd" ] && \
        CANDIDATES+=("$b/Contents/Resources/bin/freecadcmd")
    [ -x "$b/Contents/MacOS/FreeCADCmd" ] && \
        CANDIDATES+=("$b/Contents/MacOS/FreeCADCmd")
done
# Common Linux locations, including an AppImage named freecad/app
for p in /usr/bin/freecadcmd /usr/local/bin/freecadcmd \
         "$HOME/AppImages/freecad.appimage" "$HOME/AppImages/FreeCAD.AppImage"; do
    [ -x "$p" ] && CANDIDATES+=("$p")
done
command -v freecad >/dev/null 2>&1 && CANDIDATES+=("$(command -v freecad)")

MOD_DIR=""
FC_VERSION=""
for cand in "${CANDIDATES[@]}"; do
    [ -n "$cand" ] || continue
    d="$(_run_fc "$cand" 'import FreeCAD, os; print("KEDICAD_MARK=" + os.path.join(FreeCAD.getUserAppDataDir(), "Mod"))')"
    case "$d" in
        /*/Mod|*/Mod) MOD_DIR="$d"; FC_CMD="$cand"; break ;;
    esac
done

if [ -n "$MOD_DIR" ]; then
    ok "found: $FC_CMD"
    FC_VERSION="$(_run_fc "$FC_CMD" 'import FreeCAD; print("KEDICAD_MARK=" + ".".join(str(p) for p in FreeCAD.Version()[:3]))')"
    if [ -n "$FC_VERSION" ]; then
        ok "version $FC_VERSION"
        case "$FC_VERSION" in
            1.0*|0.*) fail "FreeCAD 1.1 or newer is required (1.0 and older will not work)" ;;
        esac
    else
        warn "could not read the version (continuing anyway)"
    fi
else
    fail "FreeCAD not found (looked for FreeCADCmd/freecadcmd and an AppImage)"
    printf '      install it from https://www.freecad.org/downloads.php, or:\n'
    printf '      ./install.sh --freecad-cmd /path/to/FreeCADCmd\n'
fi

# --- 3. Claude Code CLI ---------------------------------------------------
header "3) Claude Code CLI"
if command -v claude >/dev/null 2>&1; then
    ok "command found: $(command -v claude)"
    cv="$(claude --version 2>/dev/null | head -n 1 || true)"
    if [ -n "$cv" ]; then ok "version $cv"; else warn "claude --version did not answer"; fi
else
    fail "the claude command is not on PATH"
    printf '      npm install -g @anthropic-ai/claude-code\n'
    printf '      then:  claude     (sign in with your Claude plan in the browser)\n'
fi

# --- 4. Subscription or API key ------------------------------------------
header "4) Subscription or API key"
if [ -n "${ANTHROPIC_API_KEY:-}" ]; then
    warn "ANTHROPIC_API_KEY is set - the CLI will bill that API key, not your plan."
    printf '      To remove it for this shell:  unset ANTHROPIC_API_KEY\n'
    printf '      (and delete the export from your shell profile)\n'
else
    ok "ANTHROPIC_API_KEY is not set - your Claude plan will be used"
fi

# --- 5. Link into FreeCAD -------------------------------------------------
header "5) Link into FreeCAD"
LINK="$MOD_DIR/KediCAD"

if [ -z "$MOD_DIR" ]; then
    fail "no Mod directory known - FreeCAD was not found (step 2)"
else
    mkdir -p "$MOD_DIR" && ok "Mod directory: $MOD_DIR"

    if [ -L "$LINK" ]; then
        current="$(readlink "$LINK")"
        if [ "$current" = "$SOURCE" ]; then
            ok "KediCAD link already points to the right place"
        elif [ "$FORCE" -eq 1 ]; then
            ln -sfn "$SOURCE" "$LINK"
            ok "linked: $LINK -> $SOURCE"
        else
            warn "KediCAD link exists but points elsewhere: $current"
            printf '      to replace it:  ./install.sh --force\n'
        fi
    elif [ -e "$LINK" ]; then
        # NEVER delete a real folder: it may contain the user's work.
        fail "a real folder is in the way: $LINK"
        printf '      move or delete it, then run this script again\n'
    else
        ln -s "$SOURCE" "$LINK"
        ok "linked: $LINK -> $SOURCE"
    fi

    # Until v0.3.0 the addon was called CADdy and linked as Mod/CADdy. If that
    # old link still points HERE, FreeCAD would load the workbench twice.
    OLD="$MOD_DIR/CADdy"
    if [ -L "$OLD" ] && [ "$(readlink "$OLD")" = "$SOURCE" ]; then
        rm -f "$OLD"
        ok "removed the old CADdy link (the addon is now called KediCAD)"
    fi
fi

# --- Result ---------------------------------------------------------------
printf '\n'
if [ "$PROBLEMS" -eq 0 ]; then
    printf 'Installation complete.\n'
    printf 'Start FreeCAD; KediCAD will appear in the workbench list.\n'
    if [ -n "$FC_CMD" ]; then
        printf '\nTo verify:\n  %s %s/tests/test_yukleme_fc.py\n' "$FC_CMD" "$SOURCE"
    fi
    printf '\n'
else
    printf '%s problem(s) left - fix the [x] lines above.\n\n' "$PROBLEMS"
    exit 1
fi
