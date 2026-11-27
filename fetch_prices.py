#!/usr/bin/env python3
"""Lấy dữ liệu thị trường (VN30, vàng, bạc, crypto) và ghi ra data.json.

Mọi quy đổi được tính sẵn tại đây; report sinh ra chỉ được dùng số trong data.json.
Nếu một nguồn lỗi, lỗi được ghi vào data.json ở mục "errors" và script chạy tiếp.
Script không chứa token/API key; chỉ đọc biến môi trường nếu cần (hiện không cần).
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import traceback
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import xml.etree.ElementTree as ET

import requests

BASE_DIR = Path(__file__).resolve().parent
OUT_FILE = BASE_DIR / "data.json"
HOLIDAYS_FILE = BASE_DIR / "holidays.json"
TZ = ZoneInfo("Asia/Ho_Chi_Minh")
TIMEOUT = 20
HEADERS = {"User-Agent": "market-report-bot/1.0"}

# Hằng số quy đổi
GRAM_PER_CHI = 3.75
GRAM_PER_LUONG = 37.5
GRAM_PER_TROY_OZ = 31.1035
OZ_PER_KG = 32.1507  # 1 kg = 32,1507 ounce (theo yêu cầu)

# CoinGecko: ID cố định từng đồng
COIN_IDS = {
    "BTC": "bitcoin",
    "ETH": "ethereum",
    "SOL": "solana",
    "SUI": "sui",
    "NEAR": "near",
    "AVAX": "avalanche-2",
    "BNB": "binancecoin",
    "COMP": "compound-governance-token",
    "ENA": "ethena",
    "HYPE": "hyperliquid",
    "RAY": "raydium",
    "QNT": "quant-network",
    "ASTER": "aster-2",
    "ONDO": "ondo-finance",
    "ZEC": "zcash",
}

# Nguồn (có thể chỉnh tại đây nếu nhà cung cấp đổi endpoint)
VCB_XML_URL = "https://portal.vietcombank.com.vn/Usercontrols/TVPortal.TyGia/pXML.aspx"
GOLD_API_URL = "https://api.gold-api.com/price/{sym}"
COINGECKO_URL = "https://api.coingecko.com/api/v3/coins/markets"
PHUQUY_SILVER_URL = "https://giabac.phuquygroup.vn/"  # Bảng giá bạc Phú Quý (HTML)


def now_local() -> datetime:
    return datetime.now(TZ)


def r2(x):
    return None if x is None else round(float(x), 2)


def pct(new, old):
    if new is None or old in (None, 0):
        return None
    return round((float(new) - float(old)) / float(old) * 100, 2)


def get_json(url, retries: int = 3, wait: int = 20, **kw):
    """GET JSON; khi bị giới hạn tần suất (HTTP 429) thì chờ rồi thử lại."""
    for attempt in range(retries):
        r = requests.get(url, headers=HEADERS, timeout=TIMEOUT, **kw)
        if r.status_code == 429 and attempt < retries - 1:
            time.sleep(wait * (attempt + 1))
            continue
        r.raise_for_status()
        return r.json()


# ---------------------------------------------------------------- lịch nghỉ
def market_calendar(today: date) -> dict:
    info = {
        "market_open": False,
        "holiday_name": None,
        "next_trading_day": None,
        "days_until_reopen": None,
        "holiday_status": None,
    }
    data = json.loads(HOLIDAYS_FILE.read_text(encoding="utf-8"))
    hol = {h["date"]: h for h in data.get("holidays", [])}

    def is_trading(d: date) -> bool:
        return d.weekday() < 5 and d.isoformat() not in hol

    if today.isoformat() in hol:
        h = hol[today.isoformat()]
        info["holiday_name"] = h["name"]
        info["holiday_status"] = h.get("status")
    elif today.weekday() >= 5:
        info["holiday_name"] = "Cuối tuần"

    info["market_open"] = is_trading(today)

    d = today + timedelta(days=1)
    for _ in range(400):
        if is_trading(d):
            break
        d += timedelta(days=1)
    info["next_trading_day"] = d.isoformat()
    info["days_until_reopen"] = 0 if info["market_open"] else (d - today).days
    return info


# ---------------------------------------------------------------- VN30 (Vietcap)
VCI_BASE = "https://trading.vietcap.com.vn/api"
VCI_HEADERS = {
    # Header mà tài liệu API của Vietcap yêu cầu cho endpoint công khai
    "Accept": "application/json, text/plain, */*",
    "Content-Type": "application/json",
    "Referer": "https://trading.vietcap.com.vn/",
    "Origin": "https://trading.vietcap.com.vn",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
}


def vci_get(path: str, **params):
    r = requests.get(f"{VCI_BASE}/{path}", params=params or None, headers=VCI_HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    return r.json()


def vci_daily(symbol: str, count_back: int = 10):
    """Nến ngày của một mã/chỉ số: trả về list (ngày, đóng cửa, khối lượng), cũ -> mới."""
    payload = {
        "timeFrame": "ONE_DAY",
        "symbols": [symbol],
        "to": int(now_local().timestamp()) + 86400,
        "countBack": count_back,
    }
    r = requests.post(f"{VCI_BASE}/chart/OHLCChart/gap-chart", json=payload,
                      headers=VCI_HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    data = r.json()
    if not data or not data[0].get("c"):
        raise ValueError(f"Vietcap không trả dữ liệu cho {symbol}")
    d = data[0]
    rows = []
    for t, c, v in zip(d["t"], d["c"], d["v"]):
        day = datetime.fromtimestamp(int(t), tz=TZ).date().isoformat()
        rows.append({"date": day, "close": float(c), "volume": int(v)})
    rows.sort(key=lambda x: x["date"])
    return rows


def fetch_vn30() -> dict:
    members = [x["symbol"] for x in vci_get("price/symbols/getByGroup", group="VN30")]
    rows = []
    for sym in members:
        try:
            hist = vci_daily(sym)
            if len(hist) < 2:
                raise ValueError("không đủ dữ liệu")
            prev, last = hist[-2], hist[-1]
            rows.append({
                "symbol": sym,
                "reference_price": r2(prev["close"]),
                "current_price": r2(last["close"]),
                "change_pct": pct(last["close"], prev["close"]),
                "volume": last["volume"],
                "date": last["date"],
            })
        except Exception as ex:  # một mã lỗi không làm dừng cả rổ
            rows.append({"symbol": sym, "error": str(ex)})

    ok = [r for r in rows if "error" not in r]
    ok_sorted = sorted(ok, key=lambda r: r["change_pct"], reverse=True)

    try:
        hist = vci_daily("VN30", count_back=10)
        prev, last = hist[-2], hist[-1]
        idx = {
            "previous_close": r2(prev["close"]),
            "current": r2(last["close"]),
            "change_pct": pct(last["close"], prev["close"]),
            "date": last["date"],
        }
    except Exception as ex:
        idx = {"error": str(ex)}

    return {
        "source": "Vietcap (trading.vietcap.com.vn)",
        "constituents_count": len(members),
        "index_vn30": idx,
        "stocks": rows,
        "top_gainers": ok_sorted[:5],
        "top_losers": list(reversed(ok_sorted[-5:])),
        "previous_close_note": "reference_price = giá đóng cửa phiên giao dịch trước",
    }


# ---------------------------------------------------------------- tỷ giá VCB
def fetch_usd_vcb() -> dict:
    r = requests.get(VCB_XML_URL, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    root = ET.fromstring(r.content)
    for ex in root.iter("Exrate"):
        if ex.get("CurrencyCode") == "USD":
            def num(v):
                return float(v.replace(",", "")) if v and v.strip() not in ("", "-") else None
            return {
                "buy": num(ex.get("Buy")),
                "transfer": num(ex.get("Transfer")),
                "sell": num(ex.get("Sell")),
                "unit": "VNĐ/USD",
                "source": "Vietcombank",
            }
    raise RuntimeError("Không tìm thấy USD trong XML Vietcombank")


# ---------------------------------------------------------------- vàng
PHUQUY_GOLD_URL = "https://banggia.phuquygroup.vn/"


def parse_phuquy_gold(html: str) -> dict:
    """Đọc bảng giá vàng Phú Quý (VNĐ/chỉ): mua lẻ, bán lẻ."""
    import html as htmllib

    upd = re.search(r'app-header__value[^>]*>([^<]+)<', html)
    items = []
    for row in re.findall(r"<tr>(.*?)</tr>", html, flags=re.S):
        name_m = re.search(r'fz-1-3em">([^<]+)</td>', row)
        if not name_m:
            continue
        buy_m = re.search(r'text-buy fz-1-5em">([^<]+)</td>', row)
        sell_m = re.search(r'text-sell fz-1-5em">([^<]+)</td>', row)
        name = htmllib.unescape(name_m.group(1)).strip()
        if "SJC" in name.upper():  # không dùng giá SJC theo yêu cầu
            continue
        if "trang sức" in name.lower() and "999.9" not in name:
            continue  # chỉ giữ vàng trang sức 999.9, bỏ 999, 99, 98

        def num(m):
            if not m:
                return None
            t = m.group(1).replace(",", "").replace(".", "").strip()
            return float(t) if t.isdigit() else None

        buy, sell = num(buy_m), num(sell_m)
        if buy is None and sell is None:
            continue
        items.append({
            "name": name,
            "buy_vnd_chi": r2(buy),
            "sell_vnd_chi": r2(sell),
            "buy_vnd_luong": r2(buy * 10) if buy else None,
            "sell_vnd_luong": r2(sell * 10) if sell else None,
        })
    if not items:
        raise RuntimeError("Không đọc được bảng giá vàng trên banggia.phuquygroup.vn")
    return {
        "source": "Phú Quý (banggia.phuquygroup.vn)",
        "updated_at": htmllib.unescape(upd.group(1)).strip() if upd else None,
        "items": items,
    }


def fetch_xau_usd() -> float:
    d = get_json(GOLD_API_URL.format(sym="XAU"))
    return float(d["price"])


def fetch_xag_usd() -> float:
    d = get_json(GOLD_API_URL.format(sym="XAG"))
    return float(d["price"])


def vnd_per_chi_from_oz(usd_oz: float, rate: float) -> float:
    return usd_oz * rate / GRAM_PER_TROY_OZ * GRAM_PER_CHI


def vnd_per_luong_from_oz(usd_oz: float, rate: float) -> float:
    return vnd_per_chi_from_oz(usd_oz, rate) * 10


def vnd_per_kg_from_oz(usd_oz: float, rate: float) -> float:
    return usd_oz * rate * OZ_PER_KG


def build_gold(rate: float | None, errors: list) -> dict:
    out = {"unit_notes": "1 chỉ = 3,75 g; 1 lượng = 10 chỉ"}
    phuquy = None
    try:
        r = requests.get(PHUQUY_GOLD_URL, headers=HEADERS, timeout=TIMEOUT)
        r.raise_for_status()
        phuquy = parse_phuquy_gold(r.text)
        out["phuquy"] = phuquy
    except Exception as ex:
        errors.append({"source": "Vàng Phú Quý", "error": str(ex)})
        out["phuquy"] = {"error": str(ex)}

    usd_oz = None
    try:
        usd_oz = fetch_xau_usd()
        out["xau_usd_oz"] = r2(usd_oz)
    except Exception as ex:
        errors.append({"source": "XAU (gold-api)", "error": str(ex)})
        out["xau_usd_oz"] = None

    if usd_oz and rate:
        chi = vnd_per_chi_from_oz(usd_oz, rate)
        luong = vnd_per_luong_from_oz(usd_oz, rate)
        out["xau_vnd_chi"] = r2(chi)
        out["xau_vnd_luong"] = r2(luong)
        if phuquy and phuquy.get("items"):
            bar = next((i for i in phuquy["items"] if "1 lượng" in i["name"]), None)
            ring = next((i for i in phuquy["items"] if "Nhẫn" in i["name"]), None)
            for key, item in (("premium_phuquy_bar_vs_world", bar), ("premium_phuquy_ring_vs_world", ring)):
                if item and item.get("sell_vnd_luong"):
                    sell = item["sell_vnd_luong"]
                    out[key] = {
                        "item": item["name"],
                        "diff_vnd_luong": r2(sell - luong),
                        "diff_pct": pct(sell, luong),
                        "basis": "Phú Quý bán lẻ / lượng so với XAU quy đổi cùng đơn vị",
                    }
    return out


# ---------------------------------------------------------------- bạc
def parse_phuquy_silver(html: str) -> dict:
    """Trích giá bạc 999 mua/bán (VNĐ/lượng) từ trang Phú Quý.

    Cấu trúc trang có thể thay đổi; hàm tìm dòng có chữ 'Bạc' và 2 số lớn liền sau.
    """
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"\s+", " ", text)
    m = re.search(r"Bạc.{0,200}?(\d[\d\.,]{5,}).{0,80}?(\d[\d\.,]{5,})", text, re.IGNORECASE)
    if not m:
        raise RuntimeError("Không tìm thấy dòng giá bạc trên trang Phú Quý")

    def num(s):
        return float(s.replace(".", "").replace(",", ""))

    return {"buy_vnd_luong": num(m.group(1)), "sell_vnd_luong": num(m.group(2))}


def build_silver(rate: float | None, errors: list) -> dict:
    out = {"unit_notes": "1 lượng = 37,5 g; 1 kg = 32,1507 ounce"}
    try:
        r = requests.get(PHUQUY_SILVER_URL, headers=HEADERS, timeout=TIMEOUT)
        r.raise_for_status()
        dom = parse_phuquy_silver(r.text)
        out["domestic"] = {
            "source": "Phú Quý",
            "buy_vnd_luong": r2(dom["buy_vnd_luong"]),
            "sell_vnd_luong": r2(dom["sell_vnd_luong"]),
            "buy_vnd_kg": r2(dom["buy_vnd_luong"] / 37.5 * 1000),
            "sell_vnd_kg": r2(dom["sell_vnd_luong"] / 37.5 * 1000),
        }
    except Exception as ex:
        errors.append({"source": "Bạc trong nước (Phú Quý)", "error": str(ex)})
        out["domestic"] = None

    try:
        usd_oz = fetch_xag_usd()
        out["xag_usd_oz"] = r2(usd_oz)
        if rate:
            out["xag_vnd_luong"] = r2(vnd_per_luong_from_oz(usd_oz, rate))
            out["xag_vnd_kg"] = r2(vnd_per_kg_from_oz(usd_oz, rate))
            if out.get("domestic"):
                w = out["xag_vnd_luong"]
                out["premium_domestic_vs_world"] = {
                    "diff_vnd_luong_sell": r2(out["domestic"]["sell_vnd_luong"] - w),
                    "diff_pct_sell": pct(out["domestic"]["sell_vnd_luong"], w),
                }
    except Exception as ex:
        errors.append({"source": "XAG (gold-api)", "error": str(ex)})
        out["xag_usd_oz"] = None
    return out


# ---------------------------------------------------------------- crypto
def build_crypto(rate: float | None, errors: list) -> dict:
    try:
        data = get_json(
            COINGECKO_URL,
            params={
                "vs_currency": "usd",
                "ids": ",".join(COIN_IDS.values()),
                "price_change_percentage": "24h,7d",
                "per_page": 250,
                "page": 1,
            },
        )
    except Exception as ex:
        errors.append({"source": "CoinGecko", "error": str(ex)})
        return {"source": "CoinGecko", "error": str(ex), "coins": []}

    by_id = {c["id"]: c for c in data}
    coins = []
    for sym, cid in COIN_IDS.items():
        c = by_id.get(cid)
        if not c:
            coins.append({"symbol": sym, "coingecko_id": cid, "error": "không có dữ liệu"})
            continue
        usd = c.get("current_price")
        coins.append({
            "symbol": sym,
            "coingecko_id": cid,
            "price_usd": usd,
            "price_vnd": r2(usd * rate) if (usd and rate) else None,
            "change_24h_pct": r2(c.get("price_change_percentage_24h")),
            "change_7d_pct": r2(c.get("price_change_percentage_7d_in_currency")),
            "market_cap_usd": c.get("market_cap"),
        })
    return {"source": "CoinGecko", "usd_vnd_rate": rate, "coins": coins}


# ---------------------------------------------------------------- vĩ mô (Yahoo Finance)
def fetch_yahoo_close(symbol: str, label: str, rng: str = "1mo") -> dict:
    d = get_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}",
                 params={"range": rng, "interval": "1d"})
    res = d["chart"]["result"][0]
    rows = [{"date": datetime.fromtimestamp(t, tz=TZ).date().isoformat(), "value": round(float(c), 3)}
            for t, c in zip(res["timestamp"], res["indicators"]["quote"][0]["close"]) if c is not None]
    return {"source": f"Yahoo Finance ({symbol}, {label})", "data": rows, "latest": rows[-1]}


def fetch_dxy() -> dict:
    """DXY (ICE US Dollar Index). Ưu tiên Yahoo (DX-Y.NYB), dự phòng Stooq (dx.f)."""
    errs = []
    try:
        return fetch_yahoo_close("DX-Y.NYB", "ICE US Dollar Index", rng="2y")
    except Exception as ex:
        errs.append(f"Yahoo: {ex}")
    try:
        r = requests.get("https://stooq.com/q/d/l/?s=dx.f&i=d", headers=HEADERS, timeout=TIMEOUT)
        r.raise_for_status()
        rows = []
        for line in r.text.strip().splitlines()[1:][-30:]:
            parts = line.split(",")
            if len(parts) >= 5 and parts[4] not in ("", "N/D"):
                rows.append({"date": parts[0], "value": round(float(parts[4]), 3)})
        if rows:
            return {"source": "Stooq (dx.f, ICE US Dollar Index futures)", "data": rows, "latest": rows[-1]}
        errs.append("Stooq: không có dữ liệu")
    except Exception as ex:
        errs.append(f"Stooq: {ex}")
    raise RuntimeError("; ".join(errs))


MACRO_FROM = "2021-01-01"
FED_H6_URL = "https://www.federalreserve.gov/releases/h6/current/default.htm"
MONTHS = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "June": 6, "June.": 6, "July": 7,
          "Aug": 8, "Sept": 9, "Oct": 10, "Nov": 11, "Dec": 12}


def fetch_fed_m2() -> dict:
    """M2 (đã điều chỉnh mùa vụ, tỷ USD) từ bảng Money Stock Measures của Fed H.6."""
    import html as htmllib
    r = requests.get(FED_H6_URL, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    text = r.text
    i = text.index('id="t1tg1"')
    t = text[i:text.index("</table>", i)]
    rows = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", t, flags=re.S):
        cells = [htmllib.unescape(re.sub(r"<[^>]+>", "", c)).strip()
                 for c in re.findall(r"<(?:th|td)[^>]*>(.*?)</(?:th|td)>", row, flags=re.S)]
        if len(cells) < 3:
            continue
        m = re.match(r"([A-Za-z]+)\.?\s+(\d{4})$", cells[0])
        if not m or m.group(1) not in MONTHS:
            continue
        month = MONTHS[m.group(1)]
        val = float(cells[2].replace(",", ""))  # cột 2 = M2 (SA)
        rows.append({"date": f"{m.group(2)}-{month:02d}-01", "value": val})
    if not rows:
        raise RuntimeError("Không đọc được bảng M2 trên Fed H.6")
    rows = [x for x in rows if x["date"] >= MACRO_FROM]
    return {"source": "Federal Reserve H.6 (federalreserve.gov) – M2 SA, tỷ USD",
            "data": rows, "latest": rows[-1]}


BLS_API_URL = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
TREASURY_DEBT_URL = ("https://api.fiscaldata.treasury.gov/services/api/fiscal_service/"
                     "v2/accounting/od/debt_outstanding")


def fetch_bls(errors: list) -> dict:
    """Thất nghiệp (LNS14000000) và CPI (CUUR0000SA0) từ BLS. Dùng BLS_API_KEY nếu có."""
    key = os.environ.get("BLS_API_KEY", "").strip()
    payload = {"seriesid": ["LNS14000000", "CUUR0000SA0"],
               "startyear": str(int(MACRO_FROM[:4]) - 1),
               "endyear": str(now_local().year)}
    if key:
        payload["registrationkey"] = key
    r = requests.post(BLS_API_URL, json=payload, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    body = r.json()
    if body.get("status") != "REQUEST_SUCCEEDED":
        raise RuntimeError("BLS: " + "; ".join(body.get("message") or ["không rõ"]))
    series = {x["seriesID"]: x["data"] for x in body["Results"]["series"]}

    def rows_of(sid):
        out = []
        for x in series.get(sid, []):
            if x["period"].startswith("M") and x["period"] != "M13" and x["value"] not in ("", "-"):
                out.append({"date": f"{x['year']}-{x['period'][1:]}-01", "value": float(x["value"])})
        return sorted(out, key=lambda z: z["date"])

    unemp = [x for x in rows_of("LNS14000000") if x["date"] >= MACRO_FROM]
    cpi = rows_of("CUUR0000SA0")
    by = {x["date"][:7]: x["value"] for x in cpi}
    yoy = []
    for x in cpi:
        prev = by.get(f"{int(x['date'][:4]) - 1}-{x['date'][5:7]}")
        if prev and x["date"] >= MACRO_FROM:
            yoy.append({"date": x["date"], "value": round((x["value"] / prev - 1) * 100, 2)})
    return {
        "unemployment": {"source": "BLS LNS14000000", "data": unemp, "latest": unemp[-1] if unemp else None},
        "cpi_yoy": {"source": "BLS CUUR0000SA0 (CPI-U, không điều chỉnh mùa vụ), YoY tính trong script",
                    "data": yoy, "latest": yoy[-1] if yoy else None},
    }


def fetch_public_debt() -> dict:
    """Tổng nợ công (Kho bạc Mỹ, Debt Outstanding), nghìn tỷ USD, theo quý."""
    r = requests.get(TREASURY_DEBT_URL, params={"format": "json", "sort": "-record_date",
                                                "page[size]": 40}, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    rows = []
    for x in r.json().get("data", []):
        if x["record_date"] >= MACRO_FROM:
            rows.append({"date": x["record_date"], "value": round(float(x["debt_outstanding_amt"]) / 1e12, 3)})
    rows.sort(key=lambda z: z["date"])
    if not rows:
        raise RuntimeError("Kho bạc: không có dữ liệu nợ công từ 2021")
    return {"source": "U.S. Treasury Fiscal Data – Debt Outstanding (nghìn tỷ USD, theo quý)",
            "data": rows, "latest": rows[-1]}


def fetch_macro(errors: list) -> dict:
    out = {"source": "Yahoo Finance", "series": {}}
    try:
        out["series"]["dxy_ice"] = fetch_dxy()
    except Exception as ex:
        errors.append({"source": "DXY (Yahoo/Stooq)", "error": str(ex)})
        out["series"]["dxy_ice"] = {"error": str(ex)}
    try:
        bls = fetch_bls(errors)
        out["series"]["unemployment_pct"] = bls["unemployment"]
        out["series"]["inflation_yoy_pct"] = bls["cpi_yoy"]
    except Exception as ex:
        errors.append({"source": "BLS (thất nghiệp, CPI)", "error": str(ex)})
        out["series"]["unemployment_pct"] = {"error": str(ex)}
        out["series"]["inflation_yoy_pct"] = {"error": str(ex)}
    try:
        out["series"]["public_debt_trillion_usd"] = fetch_public_debt()
    except Exception as ex:
        errors.append({"source": "Nợ công (Kho bạc Mỹ)", "error": str(ex)})
        out["series"]["public_debt_trillion_usd"] = {"error": str(ex)}
    try:
        out["series"]["m2_billion_usd"] = fetch_fed_m2()
    except Exception as ex:
        errors.append({"source": "M2 (Fed H.6)", "error": str(ex)})
        out["series"]["m2_billion_usd"] = {"error": str(ex)}
    for key, sym, label in (("wti_futures", "CL=F", "NYMEX WTI"), ("brent_futures", "BZ=F", "ICE Brent")):
        try:
            out["series"][key] = fetch_yahoo_close(sym, label)
        except Exception as ex:
            errors.append({"source": f"Dầu {sym} (Yahoo)", "error": str(ex)})
            out["series"][key] = {"error": str(ex)}
    return out


# ---------------------------------------------------------------- main
def main() -> int:
    now = now_local()
    today = now.date()
    errors: list[dict] = []
    result: dict = {
        "generated_at": now.isoformat(timespec="seconds"),
        "timezone": "Asia/Ho_Chi_Minh",
        "market": None,
        "vn30": None,
        "usd_vcb": None,
        "gold": None,
        "silver": None,
        "crypto": None,
        "macro": None,
        "errors": errors,
    }

    try:
        result["market"] = market_calendar(today)
    except Exception as ex:
        errors.append({"source": "holidays.json", "error": str(ex)})

    try:
        result["vn30"] = fetch_vn30()
    except Exception as ex:
        errors.append({"source": "VN30 (Vietcap)", "error": str(ex), "trace": traceback.format_exc(limit=1)})
        result["vn30"] = {"error": str(ex)}

    rate = None
    try:
        result["usd_vcb"] = fetch_usd_vcb()
        rate = result["usd_vcb"].get("sell")
    except Exception as ex:
        errors.append({"source": "Vietcombank", "error": str(ex)})
        result["usd_vcb"] = {"error": str(ex)}

    result["gold"] = build_gold(rate, errors)
    result["silver"] = build_silver(rate, errors)
    result["crypto"] = build_crypto(rate, errors)
    result["macro"] = fetch_macro(errors)

    OUT_FILE.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Đã ghi {OUT_FILE} (lỗi: {len(errors)})")
    for e in errors:
        print(f"  - {e['source']}: {e['error']}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
