# ProxySQL lab cho PostgreSQL

Chạy Bash tại thư mục này với Docker Compose v2 và Python 3.

```bash
bash start.sh
# Sau khi ProxySQL khởi động, kiểm tra trên bộ dữ liệu mẫu 200 dòng
bash test.sh
# Tùy chọn mở psql tương tác qua ProxySQL
docker compose run --rm --entrypoint psql client -X -w
```

Hai dịch vụ thường trực là ProxySQL 3.1.14 và PostgreSQL 16. Script tạo client tạm trong mạng front rồi xóa sau khi kiểm tra. PostgreSQL chỉ nằm trong mạng storage nội bộ.

## DBeaver trên máy A

Chọn PostgreSQL, Database Native. Host 127.0.0.1, port 16133, database sandbox, username lab_writer, password lab_backend_only. Thay thông tin cũ nếu đã lưu kết nối trước đó. Có thể kiểm tra bằng SELECT current_user, count(*) FROM demo;

DBeaver → ProxySQL → PostgreSQL dùng cùng tài khoản lab_writer. Khi đổi mật khẩu phải cập nhật role trong PostgreSQL, pgsql_users trong proxysql.cnf và client kiểm thử trong compose.yaml. init.sql chỉ chạy khi khởi tạo database. Mật khẩu mẫu trong repo chỉ dùng cho lab.

Chạy compose.yaml mặc định chỉ mở localhost. Để chia sẻ thêm qua Tailscale, dùng cấu hình bên dưới. Không có cổng host cho PostgreSQL gốc.

## Tailscale trên máy A

```bash
bash start.sh --tailscale
```

Máy B dùng DBeaver với IP Tailscale của máy A và port 16133. Giữ thông tin đăng nhập của lab. Script tự tìm IP Tailscale. Kết nối phụ thuộc vào quyền truy cập của tailnet và tường lửa máy A. Những thiết bị được phép tới cổng này có thể thử đăng nhập bằng thông tin mẫu. Chỉ dùng dữ liệu giả. IP client trong log có thể bị Docker NAT thay đổi.

Để ngừng chia sẻ và giữ localhost, chạy `docker compose -f compose.yaml up -d --no-deps --force-recreate proxy`. Các phiên qua proxy sẽ ngắt.

## Xem log gần nhất

```bash
files=(logs/query.*)
tail -n 20 -f "${files[${#files[@]}-1]}"
```

Ctrl+C để dừng xem. logs/session.* lưu sự kiện kết nối. Trong bài thử, câu bị proxy từ chối có hostgroup_id -1, không nên dùng riêng trường này để kết luận kết quả truy vấn. Prepared statement có thể chỉ ghi $1. Log không xác nhận giao dịch đã commit. Log cũ bao gồm các lần thiết lập ban đầu. Bảo vệ và giới hạn thời gian lưu vì SQL có thể chứa dữ liệu nhạy cảm.

## Giới hạn

Rule 10 cho phép dạng DELETE FROM demo WHERE id = hoặc <= với số nguyên không âm hoặc $1. Rule 20 từ chối các từ khóa đã cấu hình. Regex có thể chặn nhầm hoặc bỏ sót, không phải bộ phân tích SQL. Trigger của demo hủy DELETE trên 100 dòng mỗi câu sau khi PostgreSQL đã xử lý. Nhiều lệnh nhỏ vẫn cộng dồn được. lab_writer chỉ có SELECT và DELETE trên demo. Không sử dụng cấu hình này cho production. Trước khi mở LAN cần xác thực riêng từng người, TLS, firewall và quản lý secret riêng.

## Dừng và đặt lại

```bash
docker compose down
```

Database nằm trên tmpfs, mất dữ liệu khi dừng container DB. Lần chạy mới khởi tạo 200 dòng từ init.sql. File log vẫn ở đây. Khi sửa proxysql.cnf chạy bash start.sh --no-deps --force-recreate proxy để nạp lại.

## Giữ kết nối

ProxySQL tự ping các kết nối backend nhàn rỗi trong pool mỗi 10 giây, với thời gian chờ 200 ms. TCP keepalive bật với thời gian chờ ban đầu 120 giây. Không cần cron hoặc container ping riêng. Khi pool trống, cơ chế này không tạo phiên mới. VPN bị ngắt hoặc máy ngủ vẫn có thể làm mất phiên. Kết nối lại và kiểm tra trạng thái giao dịch trước khi thử lại.

Nếu gặp SQLSTATE 3D000, kiểm tra tên database trong DBeaver. Chỉ điền mật khẩu vào ô Password vì tên database có thể được ghi trong log.
