# Báo cáo thị trường tự động

Sinh báo cáo hằng ngày: VN30 (Vietcap), vàng (Phú Quý, BTMC, XAU), bạc (Phú Quý, XAG), crypto (CoinGecko).

## Thành phần
| File | Việc |
|---|---|
| `fetch_prices.py` | Lấy dữ liệu, tính quy đổi, ghi `data.json`. Lỗi một nguồn được ghi vào `errors`, script chạy tiếp. |
| `holidays.json` | Lịch nghỉ giao dịch HOSE 2026–2027, kèm trạng thái `chính thức` / `dự kiến` và nguồn. |
| `send_report.py` | Gửi `report.md` qua Telegram, Zalo Bot, Email (Resend). `--test` gửi tin thử. |
| `CLAUDE.md` | Mẫu báo cáo tiếng Việt và quy tắc chỉ dùng số trong `data.json`. |
| `.claude/settings.json` | Chọn model cho Claude Code trong repo. |
| `requirements.txt`, `setup.sh` | Cài thư viện Python (chỉ cần `requests`). |

## Cài đặt
```bash
./setup.sh
```

## Biến môi trường (không ghi vào code)
| Biến | Dùng cho |
|---|---|
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Telegram |
| `ZALO_BOT_TOKEN`, `ZALO_CHAT_ID` | Zalo Bot |
| `RESEND_API_KEY`, `REPORT_EMAIL` | Email (tuỳ chọn `REPORT_FROM`) |

Thiếu biến của kênh nào thì kênh đó bị bỏ qua và được báo lại.

## Chạy
```bash
python3 fetch_prices.py      # tạo data.json
python3 send_report.py       # gửi report.md
python3 send_report.py --test
```

## Tên miền cần truy cập (thêm vào Network access)
Liệt kê đầy đủ để cấu hình allowlist:

- `api.coingecko.com` – giá crypto
- `portal.vietcombank.com.vn` – tỷ giá USD
- `banggia.phuquygroup.vn` – giá vàng Phú Quý (VNĐ/chỉ)
- `api.gold-api.com` – giá XAU, XAG (USD/ounce)
- `giabac.phuquygroup.vn` – giá bạc Phú Quý
- `btmc.vn` – giá vàng BTMC (chưa có quyền truy cập, cần thêm vào allowlist)
- `trading.vietcap.com.vn` – dữ liệu VN30 (rổ, giá, chỉ số) từ Vietcap
- `pypi.org`, `files.pythonhosted.org` – cài thư viện (`setup.sh`)
- `api.telegram.org` – gửi Telegram
- `bot-api.zaloplatforms.com` – gửi Zalo Bot
- `api.resend.com` – gửi email

## Lưu ý
- VN30 lấy trực tiếp từ API của Vietcap (rổ qua `price/symbols/getByGroup`, giá qua `chart/OHLCChart/gap-chart`). Không dùng vnstock.
- Giá vàng lấy từ bảng giá Phú Quý (`banggia.phuquygroup.vn`); giá bạc từ `giabac.phuquygroup.vn`. Nếu trang đổi cấu trúc, sửa `parse_phuquy_gold` / `parse_phuquy_silver` và xem lỗi trong `data.json`.
- BTMC chưa lấy được giá: cần thêm `btmc.vn` vào Allowed domains và viết parser cho trang giá của BTMC.
- `holidays.json` cần cập nhật khi HOSE công bố lịch chính thức cho các mục `dự kiến`.
