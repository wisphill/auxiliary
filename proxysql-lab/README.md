# ProxySQL lab cho PostgreSQL

Chạy PowerShell 7 tại thư mục này với Docker Desktop ở chế độ Linux containers.

```powershell
docker compose up -d
# Sau khi ProxySQL khởi động, kiểm tra trên bộ dữ liệu mẫu 200 dòng
./test.ps1
# Tùy chọn mở psql tương tác qua ProxySQL
docker compose run --rm --entrypoint psql client -X -w
```

Hai dịch vụ thường trực là ProxySQL 3.1.14 và PostgreSQL 16. Script tạo client tạm trong mạng front rồi xóa sau khi kiểm tra. PostgreSQL chỉ nằm trong mạng storage nội bộ.

## DBeaver trên máy A

Chọn PostgreSQL, Database Native. Host 127.0.0.1, port 16133, database sandbox, username lab_writer, password lab_backend_only. Thay thông tin cũ nếu đã lưu kết nối trước đó. Có thể kiểm tra bằng SELECT current_user, count(*) FROM demo;

DBeaver → ProxySQL → PostgreSQL dùng cùng tài khoản lab_writer. Khi đổi mật khẩu phải cập nhật role trong PostgreSQL, pgsql_users trong proxysql.cnf và client kiểm thử trong compose.yaml. init.sql chỉ chạy khi khởi tạo database. Mật khẩu mẫu trong repo chỉ dùng cho lab.

Chỉ proxy công bố cổng trên loopback. Máy B qua LAN chưa thể truy cập. Trước khi triển khai nhiều máy cần cấu hình TLS, xác thực riêng từng người, giới hạn IP truy cập proxy và chỉ cho phép proxy truy cập DB. Kiểm thử dùng psql, chưa kiểm tra DBeaver hay IP qua NAT.

## Xem log gần nhất

```powershell
$file = Get-ChildItem ./logs/query.* | Sort-Object LastWriteTime | Select-Object -Last 1
Get-Content $file.FullName -Tail 20 -Wait | ForEach-Object { $_ | ConvertFrom-Json | Select-Object starttime,client,username,event,query,error,hostgroup_id }
```

Ctrl+C để dừng xem. logs/session.* lưu sự kiện kết nối. Trong bài thử, câu bị proxy từ chối có hostgroup_id -1, không nên dùng riêng trường này để kết luận kết quả truy vấn. Prepared statement có thể chỉ ghi $1. Log không xác nhận giao dịch đã commit. Log cũ bao gồm các lần thiết lập ban đầu. Bảo vệ và giới hạn thời gian lưu vì SQL có thể chứa dữ liệu nhạy cảm.

## Giới hạn

Rule 10 cho phép dạng DELETE FROM demo WHERE id = hoặc <= với số nguyên không âm hoặc $1. Rule 20 từ chối các từ khóa đã cấu hình. Regex có thể chặn nhầm hoặc bỏ sót, không phải bộ phân tích SQL. Trigger của demo hủy DELETE trên 100 dòng mỗi câu sau khi PostgreSQL đã xử lý. Nhiều lệnh nhỏ vẫn cộng dồn được. lab_writer chỉ có SELECT và DELETE trên demo. Không sử dụng cấu hình này cho production. Trước khi mở LAN cần xác thực riêng từng người, TLS, firewall và quản lý secret riêng.

## Dừng và đặt lại

```powershell
docker compose down
```

Database nằm trên tmpfs, mất dữ liệu khi dừng container DB. Lần chạy mới khởi tạo 200 dòng từ init.sql. File log vẫn ở đây. Khi sửa proxysql.cnf chạy docker compose up -d --no-deps --force-recreate proxy để nạp lại.

