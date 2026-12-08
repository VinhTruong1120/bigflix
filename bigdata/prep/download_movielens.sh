#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
RAW_DIR="$PROJECT_ROOT/bigdata/data/raw"

mkdir -p "$RAW_DIR"
cd "$RAW_DIR"

ZIP_URL="https://files.grouplens.org/datasets/movielens/ml-25m.zip"
MD5_URL="https://files.grouplens.org/datasets/movielens/ml-25m.zip.md5"

echo "[1/4] Downloading ml-25m.zip.md5..."
curl -fL "$MD5_URL" -o ml-25m.zip.md5

if [ -f "$RAW_DIR/ml-25m/ratings.csv" ] && [ ! -f "$RAW_DIR/ml-25m.zip" ]; then
    echo "ml-25m already extracted and zip removed."
    exit 0
fi

echo "[2/4] Downloading ml-25m.zip..."
curl -fL -C - "$ZIP_URL" -o ml-25m.zip

echo "[3/4] Checking MD5..."
EXPECTED_MD5=$(grep -oE '[0-9a-fA-F]{32}' ml-25m.zip.md5 | head -n 1 | tr '[:upper:]' '[:lower:]')
ACTUAL_MD5=$(md5 -q ml-25m.zip | tr '[:upper:]' '[:lower:]')

echo "Expected MD5: $EXPECTED_MD5"
echo "Actual MD5:   $ACTUAL_MD5"

if [ "$EXPECTED_MD5" != "$ACTUAL_MD5" ]; then
    echo "ERROR: MD5 mismatch!" >&2
    exit 1
fi
echo "MD5 verified OK."

echo "[4/4] Extracting ml-25m.zip and removing zip..."
unzip -q -o ml-25m.zip
rm -f ml-25m.zip
echo "Done! Extracted to $RAW_DIR/ml-25m and deleted ml-25m.zip."
