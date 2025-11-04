#!/usr/bin/env bash
set -euo pipefail

echo "[*] Installing yt-dlp (Python package should already be present)."
python -m pip install --upgrade yt-dlp

echo "[*] (Optional) Installing TwitchDownloaderCLI for Linux x64..."
# NOTE: Adjust URL to the latest release if needed.
TD_VER="1.55.0"
TD_URL="https://github.com/lay295/TwitchDownloader/releases/download/$TD_VER/TwitchDownloaderCLI-$TD_VER-linux-x64.zip"
mkdir -p tools && cd tools
if command -v curl >/dev/null 2>&1; then
  curl -L -o twitchdl.zip "$TD_URL" || true
elif command -v wget >/dev/null 2>&1; then
  wget -O twitchdl.zip "$TD_URL" || true
fi
if [ -f twitchdl.zip ]; then
  unzip -o twitchdl.zip || true
  chmod +x TwitchDownloaderCLI
  echo "Add $(pwd) to PATH or move TwitchDownloaderCLI into /usr/local/bin"
else
  echo "Could not download TwitchDownloaderCLI automatically. Please download manually."
fi

echo "[*] Done."
