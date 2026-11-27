# Báo cáo thị trường tự động

Sinh báo cáo hằng ngày: VN30, vàng (SJC, nhẫn 9999, XAU), bạc (Phú Quý, XAG), crypto (CoinGecko).

## Thành phần
| File | Việc |
|---|---|
| `fetch_prices.py` | Lấy dữ liệu, tính quy đổi, ghi `data.json`. Lỗi một nguồn được ghi vào `errors`, script chạy tiếp. |
| `holidays.json` | Lịch nghỉ giao dịch HOSE 2026–2027, kèm trạng thái `chính thức` / `dự kiến` và nguồn. |
| `send_report.py` | Gửi `report.md` qua Telegram, Zalo Bot, Email (Resend). `--test` gửi tin thử. |
| `CLAUDE.md` | Mẫu báo cáo tiếng Việt và quy tắc chỉ dùng số trong `data.json`. |
| `.claude/settings.json` | Chọn model cho Claude Code trong repo. |
| `requirements.txt`, `setup.sh` | Cài thư viện Python. |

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
- `sjc.com.vn` – giá vàng SJC
- `api.gold-api.com` – giá XAU, XAG (USD/ounce)
- `giabac.phuquygroup.vn` – giá bạc Phú Quý
- `trading.vietcap.com.vn`, `iq.vietcap.com.vn` – dữ liệu VN30 qua vnstock (nguồn VCI)
- `pypi.org`, `files.pythonhosted.org` – cài thư viện (`setup.sh`)
- `api.telegram.org` – gửi Telegram
- `bot-api.zaloplatforms.com` – gửi Zalo Bot
- `api.resend.com` – gửi email

## Lưu ý
- Giá bạc Phú Quý và cấu trúc trang SJC có thể đổi; nếu đổi, sửa `parse_phuquy_silver` / `fetch_sjc` và ghi rõ lỗi trong `data.json`.
- `holidays.json` cần cập nhật khi HOSE công bố lịch chính thức cho các mục `dự kiến`.
