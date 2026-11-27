#!/usr/bin/env bash
# Cài thư viện cần cho fetch_prices.py và send_report.py.
set -euo pipefail
cd "$(dirname "$0")"
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt
python3 -c "import requests, vnstock; print('OK: requests + vnstock đã cài')"
