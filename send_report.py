#!/usr/bin/env python3
"""Gửi report.md qua Telegram, Zalo Bot và Email (Resend).

Biến môi trường (không ghi cứng trong code):
  TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
  ZALO_BOT_TOKEN, ZALO_CHAT_ID
  RESEND_API_KEY, REPORT_EMAIL

Kênh nào thiếu biến môi trường thì bỏ qua và báo lại; không dừng cả script.
Dùng --test để gửi một tin thử ngắn tới cả 3 kênh.
"""

from __future__ import annotations

import argparse
import base64
import html
import os
import re
import sys
from pathlib import Path

import requests

BASE_DIR = Path(__file__).resolve().parent
REPORT_FILE = BASE_DIR / "report.md"
CHARTS = [BASE_DIR / "chart_combined.png", BASE_DIR / "chart_panels.png"]
TIMEOUT = 30
ZALO_MAX = 2000
HEADERS = {"User-Agent": "market-report-bot/1.0"}


def env(name: str) -> str | None:
    v = os.environ.get(name, "").strip()
    return v or None


# ---------------------------------------------------------------- Telegram
def send_telegram(text: str, summary: str, test: bool) -> str:
    token, chat = env("TELEGRAM_BOT_TOKEN"), env("TELEGRAM_CHAT_ID")
    if not (token and chat):
        return "BỎ QUA Telegram: thiếu TELEGRAM_BOT_TOKEN hoặc TELEGRAM_CHAT_ID"
    base = f"https://api.telegram.org/bot{token}"
    msg = "🧪 Tin thử từ market-report" if test else summary
    r = requests.post(f"{base}/sendMessage", data={
        "chat_id": chat, "text": msg[:4000],
    }, timeout=TIMEOUT)
    if r.status_code != 200 or not r.json().get("ok"):
        return f"LỖI Telegram sendMessage: HTTP {r.status_code}"
    if not test:
        for chart in CHARTS:
            if chart.exists():
                with chart.open("rb") as f:
                    r = requests.post(f"{base}/sendPhoto", data={"chat_id": chat, "caption": chart.stem},
                                      files={"photo": (chart.name, f, "image/png")}, timeout=TIMEOUT)
                if r.status_code != 200 or not r.json().get("ok"):
                    return f"LỖI Telegram sendPhoto ({chart.name}): HTTP {r.status_code}"
    if not test and REPORT_FILE.exists():
        with REPORT_FILE.open("rb") as f:
            r = requests.post(f"{base}/sendDocument", data={"chat_id": chat},
                              files={"document": ("report.md", f, "text/markdown")},
                              timeout=TIMEOUT)
        if r.status_code != 200 or not r.json().get("ok"):
            return f"LỖI Telegram sendDocument: HTTP {r.status_code}"
    return "OK Telegram"


# ---------------------------------------------------------------- Zalo Bot
def chunk_text(text: str, limit: int = ZALO_MAX) -> list[str]:
    chunks, cur = [], ""
    for para in text.split("\n"):
        while len(para) > limit:  # dòng quá dài: cắt cứng
            if cur:
                chunks.append(cur)
                cur = ""
            chunks.append(para[:limit])
            para = para[limit:]
        candidate = f"{cur}\n{para}" if cur else para
        if len(candidate) > limit:
            chunks.append(cur)
            cur = para
        else:
            cur = candidate
    if cur:
        chunks.append(cur)
    return chunks


def send_zalo(text: str, test: bool) -> str:
    token, chat = env("ZALO_BOT_TOKEN"), env("ZALO_CHAT_ID")
    if not (token and chat):
        return "BỎ QUA Zalo: thiếu ZALO_BOT_TOKEN hoặc ZALO_CHAT_ID"
    parts = ["🧪 Tin thử từ market-report"] if test else chunk_text(text)
    url = "https://bot-api.zaloplatforms.com/sendMessage"
    for i, part in enumerate(parts, 1):
        r = requests.post(
            url,
            headers={"Authorization": f"Bearer {token}", **HEADERS},
            json={"chat_id": chat, "text": part},
            timeout=TIMEOUT,
        )
        if r.status_code != 200:
            return f"LỖI Zalo (phần {i}/{len(parts)}): HTTP {r.status_code}"
    return f"OK Zalo ({len(parts)} tin)"


# ---------------------------------------------------------------- Email (Resend)
def md_to_html(md: str) -> str:
    """Chuyển Markdown đơn giản (tiêu đề, bảng, danh sách, in đậm) sang HTML."""
    out, in_table, in_list = [], False, False
    for raw in md.splitlines():
        line = raw.rstrip()
        if line.startswith("|") and line.endswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                continue
            if not in_table:
                out.append('<table border="1" cellpadding="6" cellspacing="0" '
                           'style="border-collapse:collapse;font-family:Arial,sans-serif;font-size:14px">')
                tag = "th"
                in_table = True
            else:
                tag = "td"
            out.append("<tr>" + "".join(
                f"<{tag} style='text-align:left'>{inline(c)}</{tag}>" for c in cells) + "</tr>")
            continue
        if in_table:
            out.append("</table>")
            in_table = False
        if line.startswith("- "):
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{inline(line[2:])}</li>")
            continue
        if in_list:
            out.append("</ul>")
            in_list = False
        m = re.match(r"^(#{1,4})\s+(.*)", line)
        if m:
            lvl = len(m.group(1)) + 1
            out.append(f"<h{lvl}>{inline(m.group(2))}</h{lvl}>")
        elif line:
            out.append(f"<p>{inline(line)}</p>")
    if in_table:
        out.append("</table>")
    if in_list:
        out.append("</ul>")
    return ("<html><body style='font-family:Arial,sans-serif;max-width:800px'>"
            + "\n".join(out) + "</body></html>")


def inline(s: str) -> str:
    s = html.escape(s)
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)


def send_email(md: str, test: bool) -> str:
    key, to = env("RESEND_API_KEY"), env("REPORT_EMAIL")
    if not (key and to):
        return "BỎ QUA Email: thiếu RESEND_API_KEY hoặc REPORT_EMAIL"
    body = "<p>🧪 Tin thử từ market-report</p>" if test else md_to_html(md)
    payload = {
        "from": os.environ.get("REPORT_FROM", "Market Report <onboarding@resend.dev>"),
        "to": [to],
        "subject": "[TEST] Market report" if test else "Báo cáo thị trường",
        "html": body,
    }
    if not test and REPORT_FILE.exists():
        # Đính kèm report.md (base64) để người nhận có file gốc
        payload["attachments"] = [{
            "filename": "report.md",
            "content": base64.b64encode(REPORT_FILE.read_bytes()).decode("ascii"),
        }]
        for chart in CHARTS:
            if chart.exists():
                payload["attachments"].append({
                    "filename": chart.name,
                    "content": base64.b64encode(chart.read_bytes()).decode("ascii"),
                })
    r = requests.post(
        "https://api.resend.com/emails",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", **HEADERS},
        json=payload,
        timeout=TIMEOUT,
    )
    if r.status_code not in (200, 201):
        return f"LỖI Email Resend: HTTP {r.status_code}"
    return "OK Email"


# ---------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true", help="gửi tin thử ngắn tới cả 3 kênh")
    args = ap.parse_args()

    if args.test:
        md, summary = "", ""
    else:
        if not REPORT_FILE.exists():
            print(f"Không thấy {REPORT_FILE}", file=sys.stderr)
            return 1
        md = REPORT_FILE.read_text(encoding="utf-8")
        summary = summarize(md)

    results = []
    for fn in (
        lambda: send_telegram(md, summary, args.test),
        lambda: send_zalo(md, args.test),
        lambda: send_email(md, args.test),
    ):
        try:
            results.append(fn())
        except Exception as ex:  # một kênh lỗi không dừng kênh khác
            results.append(f"LỖI không xác định: {ex}")

    for r in results:
        print(r)
    return 0


def summarize(md: str, max_len: int = 3500) -> str:
    """Bản tóm tắt cho Telegram: các dòng tiêu đề và nhận xét, cắt gọn."""
    lines = [l for l in md.splitlines() if l.strip()]
    text = "\n".join(lines)
    return text[:max_len]


if __name__ == "__main__":
    sys.exit(main())
