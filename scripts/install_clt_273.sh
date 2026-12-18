#!/usr/bin/env bash
# Install official Apple Command Line Tools for Xcode 27.3 (142-28105) on
# OPD2515 macOS 27.3 (26C5035r), bypassing the cross-container ROSV
# `installer -target /` free-space preflight bug (Code=107).
#
# Run directly on the tablet (or via SSH):
#   bash scripts/install_clt_273.sh [--dry-run]
set -euo pipefail

DRY_RUN=0
if [[ "${1:-}" == "--dry-run" ]]; then
  DRY_RUN=1
fi

BASE_URL="https://swcdn.apple.com/content/downloads/08/36/142-28105-A_F0FG4R1Z8A/izhlhjech0hbdntjjczgxtbxekul3hbw4l"
PKGS=(
  "CLTools_Executables.pkg"
  "CLTools_macOS_SDK.pkg"
  "CLTools_macOSNMOS_SDK.pkg"
  "CLTools_macOSLMOS_SDK.pkg"
  "CLTools_SwiftBackDeploy.pkg"
)
TARGET_DIR="/Library/Developer/CommandLineTools"
WORK_DIR="/tmp/clt273-install"

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "ERROR: Run this script on the OPD2515 tablet running macOS 27.3." >&2
  exit 1
fi

echo "==> Free space check:"
df -h / /System/Volumes/Data

if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "==> [dry-run] Would download and extract into ${TARGET_DIR}:"
  for p in "${PKGS[@]}"; do
    echo "    ${BASE_URL}/${p}"
  done
  exit 0
fi

rm -rf "$WORK_DIR"
mkdir -p "$WORK_DIR"
trap 'rm -rf "$WORK_DIR"' EXIT

for p in "${PKGS[@]}"; do
  echo "==> Downloading ${p}..."
  curl -fL --retry 3 --retry-delay 2 --progress-bar "${BASE_URL}/${p}" -o "${WORK_DIR}/${p}"
done

sudo mkdir -p "$TARGET_DIR"
for p in "${PKGS[@]}"; do
  b="${p%.pkg}"
  echo "==> Expanding ${p}..."
  pkgutil --expand-full "${WORK_DIR}/${p}" "${WORK_DIR}/${b}"
  if [[ -d "${WORK_DIR}/${b}/Payload/Library/Developer/CommandLineTools" ]]; then
    echo "==> Installing Payload of ${p}..."
    sudo ditto "${WORK_DIR}/${b}/Payload/Library/Developer/CommandLineTools" "$TARGET_DIR"
  fi
  if [[ -x "${WORK_DIR}/${b}/Scripts/postinstall" ]]; then
    echo "==> Running postinstall of ${p}..."
    sudo "${WORK_DIR}/${b}/Scripts/postinstall" "${WORK_DIR}/${p}" "$TARGET_DIR" "/" "/" || true
  fi
  rm -rf "${WORK_DIR}/${b}"
done

sudo xcode-select --switch "$TARGET_DIR"

echo "==> Verification:"
xcode-select -p
python3 --version
git --version
clang --version | head -n 2
swift --version | head -n 1
xcrun --show-sdk-path
xcrun --show-sdk-version
echo "PASS: Official Apple Command Line Tools 27.3 installed."
