#!/usr/bin/env python3
"""Lấy dữ liệu thị trường (VN30, vàng, bạc, crypto) và ghi ra data.json.

Mọi quy đổi được tính sẵn tại đây; report sinh ra chỉ được dùng số trong data.json.
Nếu một nguồn lỗi, lỗi được ghi vào data.json ở mục "errors" và script chạy tiếp.
Script không chứa token/API key; chỉ đọc biến môi trường nếu cần (hiện không cần).
"""

from __future__ import annotations

import json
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
SJC_URL = "https://sjc.com.vn/GoldPrice/Services/PriceService.ashx"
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


# ---------------------------------------------------------------- VN30 (vnstock)
def fetch_vn30() -> dict:
    try:
        from vnstock import Vnstock  # type: ignore
    except ImportError as e:  # pragma: no cover
        raise RuntimeError("Chưa cài vnstock (xem requirements.txt)") from e

    stock = Vnstock().stock(symbol="VN30", source="VCI")
    symbols = list(stock.listing.symbols_by_group("VN30"))

    end = now_local().date()
    start = end - timedelta(days=14)
    s_iso, e_iso = start.isoformat(), end.isoformat()

    rows = []
    for sym in symbols:
        try:
            hist = Vnstock().stock(symbol=sym, source="VCI").quote.history(
                start=s_iso, end=e_iso, interval="1D"
            )
            hist = hist.sort_values("time")
            if len(hist) < 2:
                raise ValueError("không đủ dữ liệu")
            prev, last = hist.iloc[-2], hist.iloc[-1]
            ref = float(prev["close"])
            cur = float(last["close"])
            rows.append({
                "symbol": sym,
                "reference_price": r2(ref),
                "current_price": r2(cur),
                "change_pct": pct(cur, ref),
                "volume": int(last["volume"]),
                "date": str(last["time"])[:10],
            })
        except Exception as ex:  # một mã lỗi không làm dừng cả rổ
            rows.append({"symbol": sym, "error": str(ex)})

    ok = [r for r in rows if "error" not in r]
    ok_sorted = sorted(ok, key=lambda r: r["change_pct"], reverse=True)

    idx = {}
    try:
        h = Vnstock().stock(symbol="VN30", source="VCI").quote.history(
            start=s_iso, end=e_iso, interval="1D"
        ).sort_values("time")
        prev, last = h.iloc[-2], h.iloc[-1]
        idx = {
            "previous_close": r2(prev["close"]),
            "current": r2(last["close"]),
            "change_pct": pct(last["close"], prev["close"]),
            "date": str(last["time"])[:10],
        }
    except Exception as ex:
        idx = {"error": str(ex)}

    return {
        "source": "vnstock (VCI)",
        "constituents_count": len(symbols),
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
def fetch_sjc() -> dict:
    r = requests.post(
        SJC_URL,
        data={"method": "GetCurrentGoldPrices"},
        headers=HEADERS,
        timeout=TIMEOUT,
    )
    r.raise_for_status()
    payload = r.json()
    items = payload.get("data") or payload.get("Data") or []
    out = {"sjc_bar": None, "sjc_ring_9999": None}
    for it in items:
        name = str(it.get("TypeName", "") or it.get("Type", ""))
        branch = str(it.get("BranchName", ""))
        if branch and "Hồ Chí Minh" not in branch:
            continue  # lấy giá tại TP.HCM (giá chung toàn quốc của SJC)
        buy, sell = it.get("BuyValue"), it.get("SellValue")
        if "SJC" in name.upper() and "Miếng" in name and out["sjc_bar"] is None:
            out["sjc_bar"] = {"name": name, "buy_vnd_luong": r2(buy), "sell_vnd_luong": r2(sell)}
        elif "9999" in name and "Nhẫn" in name and out["sjc_ring_9999"] is None:
            out["sjc_ring_9999"] = {"name": name, "buy_vnd_luong": r2(buy), "sell_vnd_luong": r2(sell)}
    if out["sjc_bar"] is None:
        raise RuntimeError("Không đọc được giá SJC miếng từ sjc.com.vn")
    return out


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
    try:
        sjc = fetch_sjc()
        out.update(sjc)
        for key in ("sjc_bar", "sjc_ring_9999"):
            item = out.get(key)
            if item:  # SJC niêm yết theo VNĐ/lượng; chỉ = 1/10 lượng
                for side in ("buy", "sell"):
                    v = item.get(f"{side}_vnd_luong")
                    item[f"{side}_vnd_chi"] = r2(v / 10) if v else None
    except Exception as ex:
        errors.append({"source": "SJC", "error": str(ex)})
        out["sjc_bar"] = None
        out["sjc_ring_9999"] = None
        out["sjc_error"] = str(ex)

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
        sjc_bar = out.get("sjc_bar")
        if sjc_bar and sjc_bar.get("sell_vnd_luong"):
            sell = sjc_bar["sell_vnd_luong"]
            out["premium_sjc_bar_vs_world"] = {
                "diff_vnd_luong": r2(sell - luong),
                "diff_pct": pct(sell, luong),
                "basis": "SJC bán ra / lượng so với XAU quy đổi cùng đơn vị",
            }
        ring = out.get("sjc_ring_9999")
        if ring and ring.get("sell_vnd_luong"):
            sell = ring["sell_vnd_luong"]
            out["premium_ring_9999_vs_world"] = {
                "diff_vnd_luong": r2(sell - luong),
                "diff_pct": pct(sell, luong),
                "basis": "Nhẫn 9999 bán ra / lượng so với XAU quy đổi",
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
        "errors": errors,
    }

    try:
        result["market"] = market_calendar(today)
    except Exception as ex:
        errors.append({"source": "holidays.json", "error": str(ex)})

    try:
        result["vn30"] = fetch_vn30()
    except Exception as ex:
        errors.append({"source": "VN30 (vnstock)", "error": str(ex), "trace": traceback.format_exc(limit=1)})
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

    OUT_FILE.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Đã ghi {OUT_FILE} (lỗi: {len(errors)})")
    for e in errors:
        print(f"  - {e['source']}: {e['error']}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
