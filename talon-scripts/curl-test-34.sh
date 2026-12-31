# Run in Ubuntu WSL. API key is read from the local protected file.
# This sends one dry request using the same 10-seller cart as the HTTP trace.
cd /mnt/c/Users/PhiNguyen/yuu/auxiliary/talon-scripts || exit 1

CART_FILE="reports/http-trace-20261228-170802/cart.json"
KEY_FILE="$HOME/.config/talon-loadtest/integration-key-34"
SESSION_ID="phil-test-session-$(cat /proc/sys/kernel/random/uuid)"

test -s "$KEY_FILE" && test -f "$CART_FILE" || {
  echo "Missing Integration Key or cart file" >&2
  return 1 2>/dev/null || exit 1
}

# curl -v prints authorization headers. Filter secrets before displaying output.
curl -q --silent --show-error --verbose --trace-time --max-time 30   --config <(printf 'header = "Authorization: ApiKey-v1 %s"\n' "$(cat "$KEY_FILE")")   -X PUT   -H "Content-Type: application/json"   --data-binary "@$CART_FILE"   "https://ezrx.asia-southeast1.talon.one/v2/customer_sessions/$SESSION_ID?dry=true"   -o /dev/null   -w '\nHTTP: %{http_code}\nDNS: %{time_namelookup}s\nTCP: %{time_connect}s\nTLS: %{time_appconnect}s\nTTFB: %{time_starttransfer}s\nTotal: %{time_total}s\n'   2>&1 | sed -E '/[Aa]uthorization:/I s/([Aa]uthorization:).*/\1 [REDACTED]/'
