# Báo cáo thị trường – hướng dẫn cho Claude

Repo này tạo báo cáo thị trường hằng ngày từ `data.json` (do `fetch_prices.py` sinh ra).

## Quy tắc bắt buộc
- Chỉ dùng số có trong `data.json`. Không tự tính, không ước đoán, không làm tròn khác đi.
- Nếu một trường trong `data.json` là `null` hoặc có `error`, ghi "Không có dữ liệu (lỗi nguồn: …)" tại đúng mục đó.
- Ngày tháng và thứ lấy từ `market` trong `data.json`.

## Trạng thái thị trường
Nếu `market.market_open` = `false`, mở đầu mục 2 (Chứng khoán VN30) bằng đúng câu:

> Thị trường chứng khoán ĐÓNG CỬA hôm nay (<holiday_name>). Giao dịch trở lại vào <thứ, ngày>, sau <days_until_reopen> ngày nữa.

Trong đó `<thứ, ngày>` lấy từ `market.next_trading_day`, và kèm giá đóng cửa gần nhất (`vn30.index_vn30.current`, `vn30.index_vn30.date`).

## Mục 1: Vĩ mô và hàng hóa
Bảng chỉ tiêu lấy từ `macro.series` trong `data.json`: DXY ICE (`dxy_ice`, Yahoo), thất nghiệp (`unemployment_pct`, BLS), lạm phát CPI so cùng kỳ (`inflation_yoy_pct`, BLS), dầu WTI tương lai (`wti_futures`), dầu Brent tương lai (`brent_futures`), cung tiền M2 (`m2_billion_usd`, Fed H.6), tổng nợ công (`public_debt_trillion_usd`, Kho bạc Mỹ). Ghi kỳ dữ liệu của từng chỉ tiêu; nếu `error` thì ghi "Không có dữ liệu (lỗi nguồn: …)".

## Mẫu báo cáo (tiếng Việt)

# Báo cáo thị trường – <generated_at>

## 1) Vĩ mô và hàng hóa
- Bảng chỉ tiêu như mô tả ở trên

## 2) Chứng khoán VN30
- Trạng thái: (theo quy tắc trên)
- VN30-Index: <current> (<change_pct>%), phiên <date>
- Bảng 30 mã: Mã | Giá tham chiếu | Giá hiện tại | % thay đổi | Khối lượng
- Top 5 tăng: Mã (% thay đổi)
- Top 5 giảm: Mã (% thay đổi)

## 3) Vàng
- Phú Quý (`gold.phuquy.items`): từng sản phẩm, mua lẻ / bán lẻ, VNĐ/chỉ và VNĐ/lượng; ghi giờ cập nhật `gold.phuquy.updated_at`
- XAU: USD/ounce; quy đổi VNĐ/chỉ và VNĐ/lượng (tỷ giá Vietcombank: `usd_vcb.sell`)
- Chênh lệch Phú Quý – thế giới: `premium_phuquy_bar_vs_world` và `premium_phuquy_ring_vs_world` (VNĐ/lượng và %)

## 4) Bạc
- Giá trong nước (Phú Quý): mua / bán, VNĐ/lượng và VNĐ/kg
- XAG: USD/ounce; quy đổi VNĐ/lượng và VNĐ/kg
- Chênh lệch trong nước – thế giới (nếu có)

## 5) Crypto
Bảng: Mã | Giá USD | Giá VNĐ | 24h % | 7d % | Vốn hóa USD

## 6) Nhận xét
3–5 dòng, chỉ dựa trên số liệu trong `data.json` (ví dụ: mã nào tăng/giảm mạnh, chênh lệch vàng trong nước so với thế giới). Không dự báo giá.
