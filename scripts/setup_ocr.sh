#!/usr/bin/env bash
# Install Tesseract chi_sim language pack for OCR.
set -euo pipefail

TESSDATA="${TESSDATA_PREFIX:-}"
if [[ -z "$TESSDATA" ]]; then
  if [[ -d "/opt/homebrew/share/tessdata" ]]; then
    TESSDATA="/opt/homebrew/share/tessdata"
  elif [[ -d "/usr/local/share/tessdata" ]]; then
    TESSDATA="/usr/local/share/tessdata"
  else
    echo "Error: tessdata directory not found. Install Tesseract first:"
    echo "  brew install tesseract"
    exit 1
  fi
fi

if ! command -v tesseract >/dev/null 2>&1; then
  echo "Installing tesseract..."
  brew install tesseract
fi

if tesseract --list-langs 2>/dev/null | grep -qx "chi_sim"; then
  echo "chi_sim already installed at $TESSDATA/chi_sim.traineddata"
  exit 0
fi

echo "Installing chi_sim language pack to $TESSDATA ..."
TARGET="$TESSDATA/chi_sim.traineddata"
URL="https://github.com/tesseract-ocr/tessdata/raw/main/chi_sim.traineddata"
MIRROR="https://ghfast.top/https://github.com/tesseract-ocr/tessdata/raw/main/chi_sim.traineddata"

if curl -fsSL --connect-timeout 30 -o "$TARGET" "$URL"; then
  echo "Downloaded from GitHub."
elif curl -fsSL --connect-timeout 30 -o "$TARGET" "$MIRROR"; then
  echo "Downloaded from mirror."
else
  echo "Trying: brew install tesseract-lang"
  brew install tesseract-lang
fi

if tesseract --list-langs 2>/dev/null | grep -qx "chi_sim"; then
  echo "chi_sim installed successfully."
else
  echo "Error: chi_sim still not available after setup."
  exit 1
fi
