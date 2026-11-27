#!/usr/bin/env python3
"""Vẽ biểu đồ vĩ mô từ data.json.

- chart_combined.png: các chuỗi có dữ liệu gộp trên 1 đồ thị, đưa về gốc 100 tại đầu cửa sổ chung.
- chart_panels.png: 4 biểu đồ độc lập (DXY, M2, thất nghiệp, CPI YoY).
Chuỗi chưa có dữ liệu được ghi chú "Chưa có dữ liệu", không vẽ số giả.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "data.json"
COMBINED_FILE = BASE_DIR / "chart_combined.png"
PANELS_FILE = BASE_DIR / "chart_panels.png"
WINDOW_FROM = date(2025, 1, 1)

SERIES = [
    # key trong data.json, nhãn, màu, đơn vị
    ("dxy_ice", "DXY (ICE)", "#1f77b4", "điểm"),
    ("m2_billion_usd", "M2 (Fed H.6)", "#2ca02c", "tỷ USD"),
    ("unemployment_pct", "Thất nghiệp", "#d62728", "%"),
    ("inflation_yoy_pct", "CPI so cùng kỳ", "#9467bd", "%"),
    ("public_debt_trillion_usd", "Nợ công (Kho bạc)", "#8c564b", "nghìn tỷ USD"),
]


def load(d: dict, key: str):
    s = (d.get("macro") or {}).get("series", {}).get(key, {})
    rows = s.get("data") or []
    pts = [(date.fromisoformat(r["date"]), r["value"]) for r in rows]
    return [p for p in pts if p[0] >= WINDOW_FROM]


def combined(d: dict, generated: str) -> bool:
    data = {key: load(d, key) for key, *_ in SERIES}
    avail = {k: v for k, v in data.items() if v}
    fig, ax = plt.subplots(figsize=(10, 5.5))
    if avail:
        start = max(v[0][0] for v in avail.values())
        for key, label, color, unit in SERIES:
            pts = avail.get(key)
            if not pts:
                continue
            base_pts = [p for p in pts if p[0] >= start]
            if not base_pts:
                continue
            base = base_pts[0][1]
            xs = [p[0] for p in base_pts]
            ys = [p[1] / base * 100 for p in base_pts]
            ax.plot(xs, ys, color=color, linewidth=1.8, label=f"{label} ({base_pts[-1][1]:,.2f} {unit})")
        ax.axhline(100, color="#999", linewidth=0.8, linestyle="--")
        ax.set_ylabel("Chỉ số (gốc = 100 tại đầu kỳ chung)")
        ax.legend(fontsize=9, loc="upper left")
    missing = [label for key, label, *_ in SERIES if not data[key]]
    if missing:
        ax.text(0.99, 0.02, "Chưa có dữ liệu: " + ", ".join(missing), transform=ax.transAxes,
                ha="right", fontsize=9, color="#b00")
    ax.set_title(f"Vĩ mô Hoa Kỳ – biểu đồ gộp – {generated}", fontsize=12, loc="left")
    ax.grid(alpha=0.3)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m/%Y"))
    fig.tight_layout()
    fig.savefig(COMBINED_FILE, dpi=150)
    plt.close(fig)
    return True


def panel(ax, pts, title, unit, color):
    if not pts:
        ax.set_title(title, fontsize=10, loc="left")
        ax.text(0.5, 0.5, "Chưa có dữ liệu", transform=ax.transAxes, ha="center", va="center",
                fontsize=11, color="#b00")
        ax.set_xticks([])
        ax.set_yticks([])
        return
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    ax.plot(xs, ys, color=color, linewidth=1.8)
    ax.set_title(title, fontsize=10, loc="left")
    ax.grid(alpha=0.3)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m/%Y"))
    ax.tick_params(labelsize=8)
    ax.annotate(f"{ys[-1]:,.2f} {unit}", (xs[-1], ys[-1]), textcoords="offset points",
                xytext=(-4, -14), ha="right", fontsize=8, color=color, fontweight="bold")


def panels(d: dict, generated: str) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(10, 7))
    fig.suptitle(f"Vĩ mô Hoa Kỳ – biểu đồ riêng – {generated}", fontsize=12)
    titles = {
        "dxy_ice": "DXY – ICE US Dollar Index",
        "m2_billion_usd": "Cung tiền M2 (tỷ USD, Fed H.6)",
        "unemployment_pct": "Tỷ lệ thất nghiệp (%)",
        "inflation_yoy_pct": "Lạm phát CPI so cùng kỳ (%)",
    }
    for ax, (key, _label, color, unit) in zip(axes.flat, SERIES):
        panel(ax, load(d, key), titles[key], unit, color)
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(PANELS_FILE, dpi=150)
    plt.close(fig)


def main() -> None:
    d = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    gen = d["generated_at"][:10]
    combined(d, gen)
    panels(d, gen)
    print(f"Đã ghi {COMBINED_FILE} và {PANELS_FILE}")


if __name__ == "__main__":
    main()
