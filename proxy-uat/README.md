# Proxy UAT

Dùng Bash và Docker Compose v2, chạy trong thư mục này. Kết nối mạng nội bộ có đường tới PostgreSQL UAT trước khi kiểm tra.

```bash
bash start.sh
bash start.sh --check-only
docker compose down
```

Lệnh đầu tạo lại proxy và ngắt phiên cũ. Cần chạy lại lệnh này khi thay đổi .env hoặc khi container đã dừng vì cấu hình có mật khẩu chỉ nằm trên tmpfs. Docker Compose up riêng lẻ sẽ chờ script nạp cấu hình. Lệnh thứ hai kiểm tra mà không tạo lại container. Lệnh cuối dừng proxy.

DBeaver dùng PostgreSQL, 127.0.0.1, cổng 16134, SSL mode require. Lấy database, username và password lần lượt từ POSTGRES_DBNAME, POSTGRES_USER và POSTGRES_PWD của ../../rewards-service/.env. Không sửa .env trỏ ngược về proxy. Mặc định chỉ mở localhost. Dùng `bash start.sh --tailscale` để mở thêm cổng 16134 trên IP Tailscale của máy A và kiểm tra qua IP Tailscale. Dùng `bash start.sh --tailscale --check-only` để thử lại. Chạy `bash start.sh` không kèm tham số để quay về localhost và ngắt các phiên hiện tại. Cài Tailscale CLI trên macOS hoặc Linux. Khi dùng CLI Windows qua WSL, script tự tìm IP Tailscale của Windows. Proxy dùng TLS tới backend và tối đa 5 kết nối theo cấu hình server.

Script thử xác thực và kiểm tra quy tắc bằng EXPLAIN không có ANALYZE, rồi đọc current_user, current_database() và trạng thái TLS của phiên backend. Nếu bước sau timeout, kiểm tra đường mạng, VPN và firewall tới POSTGRES_HOST và POSTGRES_PORT. Không thay đổi dữ liệu hoặc cài trigger.

Quy tắc regex trong proxy.template.cnf chặn các từ khóa ghi phổ biến, kể cả DELETE có WHERE. Có thể chặn nhầm chuỗi hoặc bỏ sót hàm có tác dụng ghi. Muốn đảm bảo chỉ đọc, dùng role PostgreSQL chỉ đọc. Quyền thực tế và database có thể truy cập phụ thuộc vào tài khoản PostgreSQL. Không chia sẻ tài khoản UAT cho người khác.

logs/query.* và logs/session.* lưu SQL và phiên đăng nhập cục bộ, có thể chứa dữ liệu nhạy cảm. Không đưa log vào Git. Quản trị viên Docker có thể đọc cấu hình trong container.

## Test DBeaver

Đặt Connection name là **uat**. Giữ trường Database đúng bằng POSTGRES_DBNAME. Chọn PostgreSQL, cổng 16134 và SSL mode require. Máy B dùng IP Tailscale của A. Username và password lấy từ cấu hình dịch vụ.

Sau khi Test Connection thành công, chạy riêng từng câu.

```sql
SELECT current_user, current_database(), ssl
FROM pg_stat_ssl WHERE pid = pg_backend_pid();
```

Kết quả phải khớp tài khoản và database trong cấu hình, ssl phải là true.

```sql
EXPLAIN DELETE FROM proxy_policy_probe;
```

Kỳ vọng PROXY_UAT_BLOCK. Không dùng ANALYZE. EXPLAIN chỉ lập kế hoạch.

## Giữ kết nối

ProxySQL tự ping các kết nối backend nhàn rỗi trong pool mỗi 10 giây, với thời gian chờ 200 ms. TCP keepalive bật với thời gian chờ ban đầu 120 giây. Không cần cron hoặc container ping riêng. Khi pool trống, cơ chế này không tạo phiên mới. VPN bị ngắt hoặc máy ngủ vẫn có thể làm mất phiên. Kết nối lại và kiểm tra trạng thái giao dịch trước khi thử lại.

Nếu gặp SQLSTATE 3D000, kiểm tra tên database trong DBeaver. Chỉ điền mật khẩu vào ô Password vì tên database có thể được ghi trong log.

## Thêm tài khoản Singapore

ProxySQL xác thực từng username. Quyền CONNECT của user MY tới database SG không đăng ký user SG ở proxy.

1. Nếu chưa có file, chạy `cp -n sg.env.example sg.env`. Chỉ sửa `sg.env` trên máy A. File này được Git bỏ qua.
2. Điền `POSTGRES_PWD` với mật khẩu SG. Dùng `POSTGRES_USER=ezrxplussg_db_uat` và `POSTGRES_DBNAME=ezrxplussg-pgsqldb-uat`. Không đặt dấu # trước các dòng này. Giữ file riêng tư và không đưa mật khẩu vào file mẫu.
3. Chạy `bash start.sh --tailscale` để nạp lại cả hai tài khoản. Lệnh này ngắt phiên đang mở. Dùng `bash start.sh` nếu chỉ cần localhost.
4. Chạy `bash start.sh --tailscale --check-only` để kiểm tra lại. Chế độ này không nạp thay đổi. Kết quả phải có hai dòng PASS cho hai user và database tương ứng.

Nếu không có sg.env hoặc mật khẩu trống, lần khởi động tiếp theo chỉ nạp user chính. Cả hai tài khoản cùng dùng host, port, SSL và quy tắc SQL của proxy. POSTGRES_DBNAME là database dùng để kiểm tra kết nối. PostgreSQL quyết định quyền truy cập của từng user.
