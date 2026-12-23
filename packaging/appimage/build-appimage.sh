#!/usr/bin/env bash
# Build a self-contained, updatable AppImage of Korugu Kontrol Editor.
#
# The AppImage embeds AppImageUpdate "update information" pointing at GitHub
# Releases. For updates to work, a release tag must publish both
# <name>.AppImage and the matching <name>.AppImage.zsync asset.
#
# Prerequisites: PyInstaller bundles built first (dist/KoruguKontrolEditor and
# dist/korugu), zsyncmake and (optionally) curl.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
ROOT="$(cd -- "$SCRIPT_DIR/../.." >/dev/null 2>&1 && pwd)"
VERSION="${VERSION:-$(sed -nE 's/^version = "([^"]+)".*/\1/p' "$ROOT/pyproject.toml" | head -n1)}"
GUI_DIR="${GUI_DIR:-$ROOT/dist/KoruguKontrolEditor}"
CLI_BIN="${CLI_BIN:-$ROOT/dist/korugu}"
OUT_DIR="${OUT_DIR:-$ROOT/dist}"
WORK_DIR="${WORK_DIR:-$ROOT/build/appimage}"
TOOLS_DIR="${TOOLS_DIR:-${XDG_CACHE_HOME:-$HOME/.cache}/korugu-kontrol-editor/appimage-tools}"
OWNER="${GITHUB_REPO_OWNER:-Omega9}"
REPO="${GITHUB_REPO_NAME:-Korugu-Kontrol-Editor}"
UPDATE_INFO="${APPIMAGE_UPDATE_INFO:-gh-releases-zsync|${OWNER}|${REPO}|latest|Korugu-Kontrol-Editor-*.AppImage.zsync}"

if [[ -z "$VERSION" ]]; then
    echo "Cannot read version from pyproject.toml" >&2
    exit 1
fi
if [[ ! -x "$GUI_DIR/korugu-editor" ]]; then
    echo "GUI bundle not found: $GUI_DIR/korugu-editor" >&2
    echo "Build it first: python -m PyInstaller --noconfirm --clean packaging/korugu-editor.spec" >&2
    exit 1
fi
if [[ ! -x "$CLI_BIN" ]]; then
    echo "CLI binary not found: $CLI_BIN" >&2
    echo "Build it first: python -m PyInstaller --noconfirm --clean packaging/korugu-cli.spec" >&2
    exit 1
fi
if ! command -v zsyncmake >/dev/null 2>&1; then
    echo "zsyncmake is required to create the .zsync file (install the zsync package)" >&2
    exit 1
fi

APPIMAGETOOL_BIN="${APPIMAGETOOL:-}"
if [[ -z "$APPIMAGETOOL_BIN" ]]; then
    mkdir -p "$TOOLS_DIR"
    APPIMAGETOOL_BIN="$TOOLS_DIR/appimagetool-x86_64.AppImage"
    if [[ ! -x "$APPIMAGETOOL_BIN" ]]; then
        if ! command -v curl >/dev/null 2>&1; then
            echo "curl or appimagetool is required" >&2
            exit 1
        fi
        echo "Downloading appimagetool"
        curl -fL --retry 2 -o "$APPIMAGETOOL_BIN.part" \
            "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage"
        mv "$APPIMAGETOOL_BIN.part" "$APPIMAGETOOL_BIN"
        chmod +x "$APPIMAGETOOL_BIN"
    fi
fi

mkdir -p "$OUT_DIR" "$WORK_DIR"
APPDIR="$WORK_DIR/AppDir"
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/applications" \
         "$APPDIR/usr/share/icons/hicolor/256x256/apps"

cp -a "$GUI_DIR/." "$APPDIR/usr/bin/"
cp "$CLI_BIN" "$APPDIR/usr/bin/korugu"
chmod +x "$APPDIR/usr/bin/korugu-editor" "$APPDIR/usr/bin/korugu"
cp "$ROOT/packaging/korugu-kontrol-editor.desktop" "$APPDIR/korugu-kontrol-editor.desktop"
cp "$ROOT/packaging/korugu-kontrol-editor.png" "$APPDIR/korugu-kontrol-editor.png"
cp "$ROOT/packaging/korugu-kontrol-editor.desktop" "$APPDIR/usr/share/applications/"
cp "$ROOT/packaging/korugu-kontrol-editor.png" \
   "$APPDIR/usr/share/icons/hicolor/256x256/apps/"

cat > "$APPDIR/AppRun" <<'EOF'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
export PATH="$HERE/usr/bin:$PATH"
exec "$HERE/usr/bin/korugu-editor" "$@"
EOF
chmod +x "$APPDIR/AppRun"

OUTPUT_NAME="Korugu-Kontrol-Editor-${VERSION}-x86_64.AppImage"
rm -f "$OUT_DIR/$OUTPUT_NAME" "$OUT_DIR/$OUTPUT_NAME.zsync"
cd "$OUT_DIR"
ARCH=x86_64 "$APPIMAGETOOL_BIN" \
    --no-appstream \
    -u "$UPDATE_INFO" \
    "$APPDIR" \
    "$OUT_DIR/$OUTPUT_NAME"

if [[ ! -f "$OUT_DIR/$OUTPUT_NAME" || ! -f "$OUT_DIR/$OUTPUT_NAME.zsync" ]]; then
    echo "AppImage or zsync file was not created in $OUT_DIR" >&2
    exit 1
fi
echo "Built: $OUT_DIR/$OUTPUT_NAME"
echo "Update information: $UPDATE_INFO"
echo "Zsync: $OUT_DIR/$OUTPUT_NAME.zsync"
