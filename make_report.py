#!/usr/bin/env python3
"""Tạo report.md từ data.json theo mẫu trong CLAUDE.md.

Chỉ dùng số có trong data.json; không tự tính thêm ngoài các trường đã có.
Mục Vàng và Bạc trình bày theo bảng giá Phú Quý: Sản phẩm | Đơn vị | Mua vào | Bán ra.
"""

from __future__ import annotations

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "data.json"
REPORT_FILE = BASE_DIR / "report.md"


def num(x, dec: int = 0) -> str:
    """Định dạng số kiểu Việt Nam: 1.234.567,89"""
    if x is None:
        return "Không có dữ liệu"
    s = f"{x:,.{dec}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def pct(x) -> str:
    if x is None:
        return "—"
    return f"{x:+.2f}%".replace(".", ",")


def err(section: dict | None) -> str | None:
    if not section:
        return "Không có dữ liệu"
    if "error" in section:
        return f"Không có dữ liệu (lỗi nguồn: {section['error']})"
    return None


def market_line(m: dict) -> str:
    if not m.get("market_open"):
        return (f"Thị trường chứng khoán ĐÓNG CỬA hôm nay ({m['holiday_name']}). "
                f"Giao dịch trở lại vào {m['next_trading_day']}, sau {m['days_until_reopen']} ngày nữa.")
    return "- Trạng thái: thị trường mở cửa hôm nay."


def section_macro(d: dict) -> list[str]:
    out = ["## 1) Vĩ mô và hàng hóa"]
    m = (d.get("macro") or {}).get("series", {})
    rows = [
        ("DXY – ICE US Dollar Index (Yahoo Finance)", "dxy_ice", 2, "điểm"),
        ("Dầu WTI – hợp đồng tương lai NYMEX (Yahoo)", "wti_futures", 2, "USD/thùng"),
        ("Dầu Brent – hợp đồng tương lai ICE (Yahoo)", "brent_futures", 2, "USD/thùng"),
        ("Cung tiền M2, đã điều chỉnh mùa vụ (Fed H.6, tỷ USD)", "m2_billion_usd", 1, "tỷ USD"),
        ("Tổng nợ công Hoa Kỳ (Kho bạc, nghìn tỷ USD, theo quý)", "public_debt_trillion_usd", 3, "nghìn tỷ USD"),
    ]
    pending = [
        "Lạm phát CPI so cùng kỳ",
        "Chỉ số PCE (lạm phát Fed ưa thích)",
        "Tỷ lệ thất nghiệp",
    ]
    out.append("| Chỉ tiêu | Giá trị mới nhất | Ngày |")
    out.append("|---|---:|---|")
    for label, key, dec, unit in rows:
        s_ = m.get(key) or {}
        if not s_.get("latest"):
            out.append(f"| {label} | {err(s_) or 'Không có dữ liệu'} | |")
        else:
            out.append(f"| {label} | {num(s_['latest']['value'], dec)} {unit} | {s_['latest']['date']} |")
    for label in pending:
        out.append(f"| {label} | Chờ nguồn – sẽ cập nhật khi có nguồn đáng tin | |")
    note = (d.get("macro") or {}).get("federal_outlays_note") or {}
    if note.get("value_billion_usd") is not None:
        out.append(f"| Chi tiêu liên bang tháng 10/2026 (tỷ USD) – chưa kiểm chứng | {num(note['value_billion_usd'], 1)} | 10/2026 |")
    elif note.get("error"):
        out.append(f"| Chi tiêu liên bang tháng 10/2026 | Không có dữ liệu (lỗi nguồn: {note['error']}) | |")
    out.append("")
    if note.get("value_billion_usd") is not None:
        out.append(f"> Chi tiêu liên bang: nguồn {note['source']}; {note['status']}. {note['press_check']}.")
        out.append("")
    out.extend(weekly_outlook())
    return out


def weekly_outlook() -> list[str]:
    """Đánh giá kinh tế Mỹ, cập nhật thủ công vào thứ 2 hàng tuần (file weekly_outlook.md)."""
    f = BASE_DIR / "weekly_outlook.md"
    out = ["**Đánh giá kinh tế Mỹ (cập nhật thứ 2 hàng tuần)**", ""]
    if f.exists():
        out.append(f.read_text(encoding="utf-8").strip())
    else:
        out.append("Chưa có đánh giá tuần này.")
    out.append("")
    return out


def section_vn30(d: dict) -> list[str]:
    out = ["## 2) Chứng khoán VN30"]
    out.append(market_line(d["market"]) if d.get("market") else "Không có dữ liệu thị trường")
    v = d.get("vn30") or {}
    if "error" in v:
        out.append(f"Không có dữ liệu (lỗi nguồn: {v['error']})")
        return out
    ix = v["index_vn30"]
    if "error" in ix:
        out.append(f"- VN30-Index: Không có dữ liệu (lỗi nguồn: {ix['error']})")
    else:
        out.append(f"- VN30-Index: {num(ix['current'], 2)} ({pct(ix['change_pct'])}), "
                   f"phiên {ix['date']} (đóng cửa phiên trước: {num(ix['previous_close'], 2)})")
    out.append("")
    out.append("| Mã | Giá tham chiếu | Giá hiện tại | % thay đổi | Khối lượng |")
    out.append("|---|---:|---:|---:|---:|")
    for s in v["stocks"]:
        if "error" in s:
            out.append(f"| {s['symbol']} | Không có dữ liệu | | | |")
            continue
        out.append(f"| {s['symbol']} | {num(s['reference_price'])} | {num(s['current_price'])} | "
                   f"{pct(s['change_pct'])} | {num(s['volume'])} |")
    out.append("")
    out.append("**Top 5 tăng:** " + ", ".join(f"{s['symbol']} ({pct(s['change_pct'])})" for s in v["top_gainers"]))
    out.append("")
    losers = [s for s in v["top_losers"] if s["change_pct"] < 0]
    out.append("**Top 5 giảm:** " + (", ".join(f"{s['symbol']} ({pct(s['change_pct'])})" for s in losers)
                                    if losers else "không có mã nào giảm trong phiên"))
    return out


def section_gold(d: dict) -> list[str]:
    out = ["## 3) Vàng"]
    g = d.get("gold") or {}
    ph = g.get("phuquy") or {}
    if "error" in ph or not ph.get("items"):
        out.append(f"Không có dữ liệu Phú Quý (lỗi nguồn: {ph.get('error', 'không rõ')})")
    else:
        out.append(f"**Giá vàng Phú Quý** — cập nhật lúc {ph.get('updated_at') or 'không rõ'}")
        out.append("")
        out.append("| Sản phẩm | Mua vào /chỉ | Bán ra /chỉ | Mua vào /lượng | Bán ra /lượng |")
        out.append("|---|---:|---:|---:|---:|")
        for it in ph["items"]:
            out.append(f"| {it['name']} | {num(it['buy_vnd_chi'])} | {num(it['sell_vnd_chi'])} | "
                       f"{num(it['buy_vnd_luong'])} | {num(it['sell_vnd_luong'])} |")
    out.append("")
    out.append("**Giá vàng thế giới**")
    out.append("")
    out.append("| Chỉ tiêu | Giá trị |")
    out.append("|---|---:|")
    out.append(f"| XAU (USD/ounce) | {num(g.get('xau_usd_oz'), 2)} |")
    out.append(f"| Quy đổi (VNĐ/chỉ) | {num(g.get('xau_vnd_chi'))} |")
    out.append(f"| Quy đổi (VNĐ/lượng) | {num(g.get('xau_vnd_luong'))} |")
    out.append(f"| Tỷ giá Vietcombank bán (VNĐ/USD) | {num((d.get('usd_vcb') or {}).get('sell'))} |")
    out.append("")
    b = g.get("premium_phuquy_bar_vs_world")
    r = g.get("premium_phuquy_ring_vs_world")
    if b:
        out.append(f"- Chênh lệch {b['item']}: {num(b['diff_vnd_luong'])} VNĐ/lượng ({pct(b['diff_pct'])})")
    if r:
        out.append(f"- Chênh lệch {r['item']}: {num(r['diff_vnd_luong'])} VNĐ/lượng ({pct(r['diff_pct'])})")
    return out


def section_silver(d: dict) -> list[str]:
    out = ["## 4) Bạc"]
    s = d.get("silver") or {}
    dm = s.get("domestic")
    if not dm or "error" in dm:
        out.append(f"Không có dữ liệu bạc trong nước (lỗi nguồn: {(dm or {}).get('error', 'không rõ')})")
    else:
        out.append("**Giá bạc trong nước — Phú Quý**")
        out.append("")
        out.append("| Sản phẩm | Đơn vị | Mua vào | Bán ra |")
        out.append("|---|---|---:|---:|")
        out.append(f"| Bạc miếng Phú Quý 999 | VNĐ/lượng | {num(dm['buy_vnd_luong'])} | {num(dm['sell_vnd_luong'])} |")
        out.append(f"| Bạc miếng Phú Quý 999 | VNĐ/kg | {num(dm['buy_vnd_kg'])} | {num(dm['sell_vnd_kg'])} |")
    out.append("")
    out.append("**Giá bạc thế giới**")
    out.append("")
    out.append("| Chỉ tiêu | Giá trị |")
    out.append("|---|---:|")
    out.append(f"| XAG (USD/ounce) | {num(s.get('xag_usd_oz'), 2)} |")
    out.append(f"| Quy đổi (VNĐ/lượng) | {num(s.get('xag_vnd_luong'))} |")
    out.append(f"| Quy đổi (VNĐ/kg) | {num(s.get('xag_vnd_kg'))} |")
    pr = s.get("premium_domestic_vs_world")
    if pr:
        out.append("")
        out.append(f"- Chênh lệch trong nước – thế giới (bán ra): {num(pr['diff_vnd_luong_sell'])} VNĐ/lượng ({pct(pr['diff_pct_sell'])})")
    return out


def section_crypto(d: dict) -> list[str]:
    out = ["## 5) Crypto"]
    c = d.get("crypto") or {}
    if "error" in c or not c.get("coins"):
        out.append(f"Không có dữ liệu crypto (lỗi nguồn: {c.get('error', 'không rõ')})")
        return out
    out.append("| Mã | Giá USD | Giá VNĐ | 24h % | 7d % | Vốn hóa USD |")
    out.append("|---|---:|---:|---:|---:|---:|")
    for x in c["coins"]:
        if "error" in x:
            out.append(f"| {x['symbol']} | Không có dữ liệu | | | | |")
            continue
        out.append(f"| {x['symbol']} | {x['price_usd']} | {num(x['price_vnd'])} | "
                   f"{pct(x['change_24h_pct'])} | {pct(x['change_7d_pct'])} | {num(x['market_cap_usd'])} |")
    return out


def section_comment(d: dict) -> list[str]:
    out = ["## 6) Nhận xét"]
    v = d.get("vn30") or {}
    lines = []
    if v.get("stocks") and v.get("index_vn30", {}).get("change_pct") is not None:
        ok = [s for s in v["stocks"] if "error" not in s]
        up = sum(1 for s in ok if s["change_pct"] > 0)
        flat = sum(1 for s in ok if s["change_pct"] == 0)
        down = sum(1 for s in ok if s["change_pct"] < 0)
        ix = v["index_vn30"]["change_pct"]
        top = v.get("top_gainers") or []
        tail = ""
        if len(top) >= 2:
            tail = f" Mức tăng mạnh nhất: {top[0]['symbol']} {pct(top[0]['change_pct'])}, {top[1]['symbol']} {pct(top[1]['change_pct'])}."
        lines.append(f"- VN30-Index {pct(ix)} trong phiên; trong {len(ok)} mã có {up} mã tăng, {flat} mã đứng giá, {down} mã giảm.{tail}")
    g = d.get("gold") or {}
    r = g.get("premium_phuquy_ring_vs_world")
    if r:
        lines.append(f"- Nhẫn tròn Phú Quý 999.9 bán ra cao hơn XAU quy đổi khoảng {str(r['diff_pct']).replace('.', ',')}%.")
    pr = (d.get("silver") or {}).get("premium_domestic_vs_world")
    if pr:
        lines.append(f"- Bạc trong nước bán ra cao hơn XAG quy đổi khoảng {str(pr['diff_pct_sell']).replace('.', ',')}%.")
    coins = (d.get("crypto") or {}).get("coins") or []
    ok = [c for c in coins if "error" not in c and c.get("change_7d_pct") is not None]
    if ok:
        worst = min(ok, key=lambda c: c["change_7d_pct"])
        lines.append(f"- Crypto: {worst['symbol']} {pct(worst['change_7d_pct'])} trong 7 ngày, mức thấp nhất trong nhóm.")
    out.extend(lines or ["- Không đủ dữ liệu để nhận xét."])
    return out


def main() -> None:
    d = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    head = f"# Báo cáo thị trường – {d['generated_at'][:16].replace('T', ' ')}"
    parts = [head, ""]
    for fn in (section_macro, section_vn30, section_gold, section_silver, section_crypto, section_comment):
        parts.extend(fn(d))
        parts.append("")
    REPORT_FILE.write_text("\n".join(parts).rstrip() + "\n", encoding="utf-8")
    print(f"Đã ghi {REPORT_FILE}")


if __name__ == "__main__":
    main()
