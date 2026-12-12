#!/usr/bin/env bash
# image-agent-installer-managed
set -Eeuo pipefail

VERSION="0.3.0"
WHEEL_NAME="local_image_agent-0.3.0-py3-none-any.whl"
WHEEL_URL="https://github.com/frs777/image-agent/releases/download/v0.3.0/${WHEEL_NAME}"
WHEEL_SHA256="c8b4a1ca5e6d737444a6c9762c77bca91716d9abae674065fa86c81a7e3b91ee"

DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
BASE_DIR="$DATA_HOME/image-agent"
RELEASE_DIR="$BASE_DIR/releases/$VERSION"
BIN_DIR="${XDG_BIN_HOME:-$HOME/.local/bin}"
LAUNCHER="$BIN_DIR/image-agent"
STAGE_DIR=""
LAUNCHER_TMP=""
RELEASE_CREATED=0
SUCCESS=0

usage() {
    cat <<'EOF'
Image Agent per-user installer

Usage:
  bash Image-agent-install.sh

Requirements:
  - Linux, Bash, Python 3.14.x with venv and pip
  - curl and sha256sum
  - Internet access to GitHub Releases and PyPI

Installs only for the current user:
  application: ~/.local/share/image-agent/releases/0.3.0
  command:     ~/.local/bin/image-agent

The installer does not use sudo, install system packages, install Lemonade,
download Lemonade models, or change Lemonade configuration.
EOF
}

cleanup() {
    if [[ -n "$STAGE_DIR" && -d "$STAGE_DIR" ]]; then
        rm -rf -- "$STAGE_DIR"
    fi
    if [[ -n "$LAUNCHER_TMP" && -e "$LAUNCHER_TMP" ]]; then
        rm -f -- "$LAUNCHER_TMP"
    fi
    if [[ "$SUCCESS" -ne 1 && "$RELEASE_CREATED" -eq 1 && -d "$RELEASE_DIR" ]]; then
        rm -rf -- "$RELEASE_DIR"
    fi
}
trap cleanup EXIT

if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then
    usage
    exit 0
fi
if [[ "$#" -ne 0 ]]; then
    printf 'Unknown argument: %s\n\n' "$1" >&2
    usage >&2
    exit 2
fi

fail() {
    printf 'Image Agent installer: ERROR: %s\n' "$*" >&2
    exit 1
}

for command_name in python3.14 curl sha256sum; do
    command -v "$command_name" >/dev/null 2>&1 || fail "missing required command: $command_name"
done

python3.14 - <<'PY' || exit 1
import sys
import venv

if sys.version_info[:2] != (3, 14):
    raise SystemExit(
        f"Image Agent requires Python 3.14.x; found {sys.version.split()[0]}"
    )
print(f"Using Python {sys.version.split()[0]}")
PY

if [[ -e "$LAUNCHER" ]]; then
    if ! grep -Fq '# image-agent-installer-managed' "$LAUNCHER" 2>/dev/null; then
        fail "$LAUNCHER already exists and is not managed by this installer; refusing to replace it"
    fi
    if [[ -x "$RELEASE_DIR/venv/bin/image-agent" ]]; then
        printf 'Image Agent %s is already installed at %s\n' "$VERSION" "$RELEASE_DIR"
        exit 0
    fi
fi

[[ ! -e "$RELEASE_DIR" ]] || fail "target already exists: $RELEASE_DIR (refusing to overwrite)"

mkdir -p -- "$BASE_DIR/releases" "$BIN_DIR"
STAGE_DIR="$(mktemp -d "$BASE_DIR/.install-${VERSION}.XXXXXX")"

printf 'Downloading Image Agent %s...\n' "$VERSION"
curl --fail --location --silent --show-error \
    --output "$STAGE_DIR/$WHEEL_NAME" "$WHEEL_URL"

printf '%s  %s\n' "$WHEEL_SHA256" "$STAGE_DIR/$WHEEL_NAME" | sha256sum --check --status \
    || fail "wheel SHA-256 mismatch; downloaded package was rejected"

printf 'Creating an isolated Python environment...\n'
python3.14 -m venv "$STAGE_DIR/venv"
"$STAGE_DIR/venv/bin/python" -m pip install --disable-pip-version-check --no-cache-dir \
    "$STAGE_DIR/$WHEEL_NAME"

"$STAGE_DIR/venv/bin/image-agent" --help >/dev/null \
    || fail "installed CLI smoke test failed"

# Keep the verified wheel beside the venv for optional dependency installation.
RELEASE_WHEEL="$STAGE_DIR/$WHEEL_NAME"
printf 'Preparing the per-user command...\n'
LAUNCHER_TMP="$(mktemp "$BIN_DIR/.image-agent.XXXXXX")"
cat >"$LAUNCHER_TMP" <<EOF
#!/usr/bin/env bash
# image-agent-installer-managed
exec "$RELEASE_DIR/venv/bin/image-agent" "\$@"
EOF
chmod 0755 "$LAUNCHER_TMP"

mv -- "$STAGE_DIR" "$RELEASE_DIR"
STAGE_DIR=""
RELEASE_CREATED=1
mv -f -- "$LAUNCHER_TMP" "$LAUNCHER"
LAUNCHER_TMP=""
SUCCESS=1

printf '\nImage Agent %s installed successfully.\n' "$VERSION"
printf 'Command: %s\n' "$LAUNCHER"
printf 'Verified wheel retained at: %s/%s\n' "$RELEASE_DIR" "$WHEEL_NAME"
case ":$PATH:" in
    *":$BIN_DIR:"*) ;;
    *) printf 'Add this directory to PATH: %s\n' "$BIN_DIR" ;;
esac
printf 'Lemonade Server and its models are separate prerequisites; see docs/installation-linux.md.\n'
