# Báo cáo thị trường tự động

Sinh báo cáo hằng ngày: vĩ mô và hàng hóa (DXY, dầu – Yahoo), VN30 (Vietcap), vàng (Phú Quý, XAU), bạc (Phú Quý, XAG), crypto (CoinGecko).

## Thành phần
| File | Việc |
|---|---|
| `fetch_prices.py` | Lấy dữ liệu, tính quy đổi, ghi `data.json`. Lỗi một nguồn được ghi vào `errors`, script chạy tiếp. |
| `holidays.json` | Lịch nghỉ giao dịch HOSE 2026–2027, kèm trạng thái `chính thức` / `dự kiến` và nguồn. |
| `make_report.py` | Tạo `report.md` từ `data.json` (vàng, bạc theo bảng giá Phú Quý). |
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
| `BLS_API_KEY` | Khoá đăng ký BLS (miễn phí), để lấy thất nghiệp và CPI ổn định. Không có thì BLS có thể bị giới hạn số lần gọi trong ngày. |

Thiếu biến của kênh nào thì kênh đó bị bỏ qua và được báo lại.

## Chạy
```bash
python3 fetch_prices.py      # tạo data.json
python3 make_report.py       # tạo report.md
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
- `trading.vietcap.com.vn` – dữ liệu VN30 (rổ, giá, chỉ số) từ Vietcap
- `query1.finance.yahoo.com` – DXY (DX-Y.NYB) và giá dầu tương lai (CL=F, BZ=F)
- `stooq.com` – DXY dự phòng (dx.f)
- `api.bls.gov` – thất nghiệp và CPI (BLS)
- `api.fiscaldata.treasury.gov` – tổng nợ công (Kho bạc Mỹ)
- `federalreserve.gov` – M2 (Fed H.6)
- `pypi.org`, `files.pythonhosted.org` – cài thư viện (`setup.sh`)
- `api.telegram.org` – gửi Telegram
- `bot-api.zaloplatforms.com` – gửi Zalo Bot
- `api.resend.com` – gửi email

## Lưu ý
- VN30 lấy trực tiếp từ API của Vietcap (rổ qua `price/symbols/getByGroup`, giá qua `chart/OHLCChart/gap-chart`). Không dùng vnstock.
- Giá vàng lấy từ bảng giá Phú Quý (`banggia.phuquygroup.vn`); giá bạc từ `giabac.phuquygroup.vn`. Nếu trang đổi cấu trúc, sửa `parse_phuquy_gold` / `parse_phuquy_silver` và xem lỗi trong `data.json`.
- `holidays.json` cần cập nhật khi HOSE công bố lịch chính thức cho các mục `dự kiến`.
