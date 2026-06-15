#!/usr/bin/env bash
# Build the report PDF from report/REPORT.md.
#   pandoc (md -> self-contained HTML, SVG diagram embedded) -> Chrome headless (HTML -> PDF)
# weasyprint/wkhtmltopdf aren't used (the macOS weasyprint here lacks native libs);
# Chrome renders the SVG, CJK, and tables faithfully.
#
# Usage:  bash scripts/build_report.sh [output.pdf]
set -euo pipefail
cd "$(dirname "$0")/.."

OUT="${1:-report/R14922185.pdf}"
HTML="/tmp/stocksense_report.html"
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

pandoc report/REPORT.md -s --embed-resources --resource-path=report \
  -c report/pdf.css -o "$HTML"

"$CHROME" --headless=new --disable-gpu --no-pdf-header-footer \
  --print-to-pdf="$OUT" "file://$HTML"

echo "Wrote $OUT"
