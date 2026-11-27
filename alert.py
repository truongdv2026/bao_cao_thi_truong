#!/usr/bin/env python3
"""Gửi cảnh báo lỗi báo cáo qua Telegram.

Cách dùng: python3 alert.py "nội dung cảnh báo"
Dùng TELEGRAM_BOT_TOKEN và TELEGRAM_CHAT_ID từ biến môi trường (không ghi cứng).
"""

import os
import sys

import requests


def main() -> int:
    msg = " ".join(sys.argv[1:]).strip() or "Cảnh báo báo cáo thị trường (không có nội dung)"
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not (token and chat):
        print("BỎ QUA: thiếu TELEGRAM_BOT_TOKEN hoặc TELEGRAM_CHAT_ID")
        return 1
    r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                      data={"chat_id": chat, "text": "⚠️ " + msg[:3800]}, timeout=30)
    print("OK Telegram cảnh báo" if r.status_code == 200 else f"LỖI gửi cảnh báo: HTTP {r.status_code}")
    return 0 if r.status_code == 200 else 1


if __name__ == "__main__":
    sys.exit(main())
