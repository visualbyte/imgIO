#!/usr/bin/env bash
#
# Sign, package and notarize the macOS build for direct download.
#
#   packaging/macos/sign_and_package.sh dist/imgIO.app 0.1.0
#
# Runs the same steps here and in CI, so a signing problem is found before a
# release is published rather than by the person who downloads it.
#
# Environment:
#   SIGN_IDENTITY         full identity name; detected if unset
#   NOTARY_APPLE_ID       Apple ID for notarytool
#   NOTARY_TEAM_ID        team identifier
#   NOTARY_APPLE_PASSWORD app-specific password
#   NOTARY_PROFILE        keychain profile, used instead of the three above
#   OUT_DIR               where the .dmg is written (default: dist/)
#
# Pass --no-notarize to check the signature and the disk image layout without
# sending anything to Apple. That image is renamed `-unnotarized.dmg` so it
# cannot be published by mistake.
#
set -euo pipefail

NOTARIZE=1
positional=()
for argument in "$@"; do
    case "$argument" in
        --no-notarize) NOTARIZE=0 ;;
        *) positional+=("$argument") ;;
    esac
done
set -- "${positional[@]+"${positional[@]}"}"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
APP="${1:-$ROOT/dist/imgIO.app}"
VERSION="${2:-$(cd "$ROOT" && python3 -c 'import pathlib, tomllib; print(tomllib.loads(pathlib.Path("pyproject.toml").read_text())["project"]["version"])')}"
ENTITLEMENTS="$ROOT/packaging/macos/entitlements.plist"
OUT_DIR="${OUT_DIR:-$ROOT/dist}"
DMG="$OUT_DIR/imgIO-$VERSION-macos-$(uname -m).dmg"

# Drawing the background needs Pillow. Locally that lives in the project's
# virtual environment; in CI `python3` is the runner's interpreter with the
# requirements already installed.
if [ -z "${PYTHON:-}" ]; then
    if [ -x "$ROOT/.venv/bin/python" ]; then
        PYTHON="$ROOT/.venv/bin/python"
    else
        PYTHON=python3
    fi
fi

step() { printf '\n==> %s\n' "$*"; }
fail() { printf 'error: %s\n' "$*" >&2; exit 1; }

[ -d "$APP" ] || fail "no app bundle at $APP (build it with PyInstaller first)"
[ -f "$ENTITLEMENTS" ] || fail "no entitlements at $ENTITLEMENTS"

if [ -z "${SIGN_IDENTITY:-}" ]; then
    found="$(security find-identity -v -p codesigning \
        | sed -n 's/.*"\(Developer ID Application.*\)"/\1/p' | sort -u)"
    count="$(printf '%s' "$found" | grep -c . || true)"
    [ "$count" -eq 1 ] || fail "expected one Developer ID Application identity, found $count"
    SIGN_IDENTITY="$found"
fi
step "Signing as $SIGN_IDENTITY"

# Every Mach-O file inside the bundle must be signed before the bundle itself,
# or the outer signature seals objects that carry none. Files cannot contain
# other files, so the order within the bundle does not matter; the app comes
# last, below.
step "Signing nested code"
find "$APP" -type f -exec /bin/bash -c '
    identity="$1"
    shift
    for file in "$@"; do
        case "$(file -b "$file")" in
            Mach-O*)
                if ! message="$(codesign --force --options runtime --timestamp \
                    --sign "$identity" "$file" 2>&1)"; then
                    printf "%s\n" "$message" >&2
                    printf "error: codesign failed for %s\n" "$file" >&2
                    exit 1
                fi
                ;;
        esac
    done
' _ "$SIGN_IDENTITY" {} +

step "Signing the app bundle"
codesign --force --options runtime --timestamp \
    --entitlements "$ENTITLEMENTS" --sign "$SIGN_IDENTITY" "$APP"
codesign --verify --strict --verbose=2 "$APP"

step "Building $DMG"
mkdir -p "$OUT_DIR"
rm -f "$DMG"
BACKGROUND_DIR="$ROOT/build/dmg"
"$PYTHON" "$ROOT/packaging/macos/make_dmg_background.py" "$BACKGROUND_DIR" >/dev/null

if command -v create-dmg >/dev/null 2>&1; then
    create-dmg \
        --volname "imgIO $VERSION" \
        --background "$BACKGROUND_DIR/background.png" \
        --window-pos 200 120 \
        --window-size 660 420 \
        --icon-size 128 \
        --icon "imgIO.app" 165 190 \
        --hide-extension "imgIO.app" \
        --app-drop-link 495 190 \
        --no-internet-enable \
        "$DMG" "$APP" >/dev/null
else
    # create-dmg is a convenience: without it the disk image still installs by
    # dragging, it just lacks the drawn background and icon placement.
    staging="$(mktemp -d)"
    trap 'rm -rf "$staging"' EXIT
    ditto "$APP" "$staging/imgIO.app"
    ln -s /Applications "$staging/Applications"
    hdiutil create -quiet -volname "imgIO $VERSION" -srcfolder "$staging" \
        -format UDZO -ov "$DMG"
fi

step "Signing the disk image"
codesign --force --timestamp --sign "$SIGN_IDENTITY" "$DMG"

if [ "$NOTARIZE" -eq 0 ]; then
    unnotarized="${DMG%.dmg}-unnotarized.dmg"
    mv "$DMG" "$unnotarized"
    step "Signed but NOT notarized: $unnotarized"
    step "Gatekeeper will refuse this on any machine that did not build it"
    exit 0
fi

step "Notarizing"
if [ -n "${NOTARY_PROFILE:-}" ]; then
    auth=(--keychain-profile "$NOTARY_PROFILE")
else
    : "${NOTARY_APPLE_ID:?set NOTARY_APPLE_ID or NOTARY_PROFILE}"
    : "${NOTARY_TEAM_ID:?set NOTARY_TEAM_ID}"
    : "${NOTARY_APPLE_PASSWORD:?set NOTARY_APPLE_PASSWORD}"
    auth=(--apple-id "$NOTARY_APPLE_ID" --team-id "$NOTARY_TEAM_ID" --password "$NOTARY_APPLE_PASSWORD")
fi

submission="$(xcrun notarytool submit "$DMG" --wait --output-format json "${auth[@]}")"
read -r submission_id status <<<"$(printf '%s' "$submission" | python3 -c '
import json, sys
result = json.load(sys.stdin)
print(result.get("id", "-"), result.get("status", "unknown"))
')"
printf 'submission %s: %s\n' "$submission_id" "$status"

if [ "$status" != "Accepted" ]; then
    xcrun notarytool log "$submission_id" "${auth[@]}" || true
    fail "notarization was $status"
fi

step "Stapling and checking"
xcrun stapler staple "$DMG"
xcrun stapler validate "$DMG"
# `--context primary` reports "Insufficient Context" on a disk image; the
# primary-signature context is the one Gatekeeper uses when it opens one.
spctl --assess --type open --context context:primary-signature --verbose=2 "$DMG"

# The disk image is what people download, so check it as they receive it.
mount_point="$(mktemp -d)"
trap 'hdiutil detach "$mount_point" >/dev/null 2>&1 || true; rmdir "$mount_point" 2>/dev/null || true' EXIT
hdiutil attach -nobrowse -readonly -mountpoint "$mount_point" "$DMG" >/dev/null
codesign --verify --strict --verbose=1 "$mount_point/imgIO.app"
spctl --assess --type execute --verbose=2 "$mount_point/imgIO.app"
hdiutil detach "$mount_point" >/dev/null
trap - EXIT
rmdir "$mount_point"

step "Done: $DMG ($(du -h "$DMG" | cut -f1))"
