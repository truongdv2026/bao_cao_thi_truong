#!/usr/bin/env python3
"""Vẽ biểu đồ chỉ số vĩ mô từ data.json -> chart.png.

Bốn ô: chỉ số USD (DTWEXBGS), cung tiền M2 (tỷ USD), tỷ lệ thất nghiệp (%), lạm phát CPI YoY (%).
Chỉ dùng số có trong data.json.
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
CHART_FILE = BASE_DIR / "chart.png"


def series(d: dict, key: str):
    s = (d.get("macro") or {}).get("series", {}).get(key, {})
    rows = s.get("data") or []
    xs = [date.fromisoformat(r["date"]) for r in rows]
    ys = [r["value"] for r in rows]
    return xs, ys, s.get("latest")


def panel(ax, key_data, title, unit, color):
    xs, ys, latest = key_data
    if not xs:
        ax.set_title(f"{title}\nKhông có dữ liệu", fontsize=10)
        ax.axis("off")
        return
    ax.plot(xs, ys, color=color, linewidth=1.8)
    ax.set_title(title, fontsize=10, loc="left")
    ax.grid(alpha=0.3)
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.tick_params(labelsize=8)
    last_x, last_y = xs[-1], ys[-1]
    ax.annotate(f"{last_y:,.2f} {unit}".replace(",", "."), (last_x, last_y),
                textcoords="offset points", xytext=(-4, 8), ha="right", fontsize=8,
                color=color, fontweight="bold")


def main() -> None:
    d = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    fig, axes = plt.subplots(2, 2, figsize=(10, 7))
    fig.suptitle(f"Chỉ số vĩ mô Hoa Kỳ (nguồn FRED) – {d['generated_at'][:10]}", fontsize=12)

    panel(axes[0][0], series(d, "dollar_broad_index"), "Chỉ số USD (DTWEXBGS, rổ thương mại rộng)", "", "#1f77b4")
    panel(axes[0][1], series(d, "m2_billion_usd"), "Cung tiền M2 (tỷ USD)", "", "#2ca02c")
    panel(axes[1][0], series(d, "unemployment_pct"), "Tỷ lệ thất nghiệp (%)", "%", "#d62728")
    panel(axes[1][1], series(d, "inflation_yoy_pct"), "Lạm phát CPI so cùng kỳ (%)", "%", "#9467bd")

    fig.text(0.01, 0.01,
             "Lưu ý: DTWEXBGS là chỉ số USD của FRED, không phải DXY của ICE (rổ khác nhau).",
             fontsize=8, color="#555")
    fig.tight_layout(rect=[0, 0.03, 1, 0.96])
    fig.savefig(CHART_FILE, dpi=150)
    print(f"Đã ghi {CHART_FILE}")


if __name__ == "__main__":
    main()
