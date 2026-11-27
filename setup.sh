#!/usr/bin/env bash
# Cài thư viện cần cho fetch_prices.py và send_report.py.
set -euo pipefail
cd "$(dirname "$0")"
python3 -m pip install -r requirements.txt
python3 -c "import requests; print('OK: requests đã cài')"
python3 -c "import vnstock" 2>/dev/null && echo "OK: vnstock đã cài" || echo "CẢNH BÁO: chưa cài được vnstock (VN30 sẽ lỗi)"
