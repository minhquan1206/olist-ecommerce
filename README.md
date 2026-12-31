# Phân tích thương mại điện tử Brazil (Olist)
Pipeline Python + SQLite: nạp 9 file CSV, tạo SQL view và xuất kết quả.

![Tổng quan](exports/olist_overview.png)

## Phát hiện chính
- GMV 15,68 triệu BRL từ 97.905 đơn (01/2017–08/2018), trung bình 160 BRL/đơn. Cao nhất là 11/2017: 1,17 triệu BRL.
- 6,8% đơn đã giao bị trễ. Đơn trễ được 2,27 sao, đúng hạn 4,29 sao.
- Chỉ khoảng 3% khách hàng mua lại.
- Thẻ tín dụng chiếm khoảng 78% giá trị thanh toán.
- Danh mục dẫn đầu (đơn đã giao): health_beauty, watches_gifts, bed_bath_table.

## Đề xuất
- Theo dõi đơn có nguy cơ trễ và báo khách sớm.
- Thử chương trình khuyến khích mua lần hai.

## Cách chạy
1. Tải [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), giải nén vào `data/`.
2. `python -m pip install pandas matplotlib`
3. `python 01_build_olist.py`
4. `python 02_analytics_views.py`
