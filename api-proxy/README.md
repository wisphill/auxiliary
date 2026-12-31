# API error proxy

Requires Bash 3.2+ and Go 1.20+. Ping uses curl. Run the examples from this folder.

## Toggle a rule without changing make

For a Makefile that invokes `go run`, open a test shell once from the directory
containing your Makefile. Replace the path and exact sandbox hostname.

```bash
bash /path/to/auxiliary/api-proxy/rule.sh shell api.example.com
rule.sh on 502
make abc
rule.sh on 503
make abc
rule.sh on 401
make abc
rule.sh status
rule.sh off
exit
```

This uses the Go overlay described below on macOS, Ubuntu and WSL. No CA
or mitmproxy installation is needed. Only the selected host is mocked.
The file `.local/rule` stores one code shared by all rule sessions in this
checkout. Changes apply on the next request, including retries. You can also
run `bash rule.sh off` from this folder in a second terminal. **Off allows
real requests immediately.** Exiting a shell leaves the saved rule in place.
Status reports the saved rule, not whether a process is using it.

### Optional mitmdump CLI on Apple Silicon

For clients outside Go's standard transport, install the signed macOS ARM64
mitmproxy bundle locally and start capture for a specific process name or PID.
Use the actual application process, which may differ from make or go.

```bash
bash rule.sh install
bash rule.sh capture api.example.com myapp
```

Leave capture running in the foreground. In another terminal here, use
`bash rule.sh on 502`, `bash rule.sh status` and `bash rule.sh off`.
Ctrl+C stops capture. Turning the rule off leaves capture active.
macOS may prompt for network extension permissions. HTTPS requires the
test client to trust `.local/ca/mitmproxy-ca-cert.pem` generated at startup.
The installer does not change trust settings. Keep the private key in
`.local/ca` private. Use a sandbox and verify the mock log before testing
writes. Local capture is [unsupported on WSL](https://docs.mitmproxy.org/stable/concepts/modes/#local-capture).

## Keep the original Go make command

From your project directory, start a temporary Bash shell with the exact
API hostname (no scheme, port or path). Run your usual command inside it.

```bash
bash /path/to/auxiliary/api-proxy/run.sh go-shell api.example.com 502
make abc
export AUX_MOCK_STATUS=503
make abc
exit
```

Choose 200, 401, 502 or 503. Look for `api-proxy: mocked api.example.com -> 502`
on stderr for each matching request. Other hosts retain their usual network
access. Start with a read-only sandbox operation. This is not a network
isolation mechanism.

The shell sets GOFLAGS to use a temporary build overlay for the local Go
standard library. Go programs built inside this shell with go run and using
net/http.Transport get a synthetic response before DNS or TLS, even with
Proxy set to nil. No Makefile, installed Go files or system settings change.
Use this shell only for tests. Avoid building release binaries inside it.
Exit to restore your original shell and remove the temporary files.

Prebuilt binaries, alternative HTTP transports, commands that clear GOFLAGS
or change Go toolchains, and containers can bypass this mock. A local Go
installation outside GOMODCACHE is required. The overlay depends on the Go
transport source layout. Test compatibility offline from this folder with
`bash test.sh` (requires make and curl).

## Wrap a command

Run this from the directory containing your own Makefile. Replace the path
and the exact hostname with yours, omitting the scheme, port and path.

```bash
bash /path/to/auxiliary/api-proxy/run.sh wrap api.example.com 502 -- make abc
```

The wrapper starts a loopback proxy on a free port, runs the command in
the current directory, reports how many requests matched, then exits with
the command's exit code. Choose 200, 401, 502 or 503. This fixed response
applies to all paths on that host. The wrapper ignores the status file and
X-Mock-Status. Other hosts reaching this proxy receive 403, including HTTPS
CONNECT requests. Localhost and loopback addresses bypass it.

The command inherits temporary HTTP_PROXY and HTTPS_PROXY settings, their
lowercase equivalents and a replacement NO_PROXY list. For HTTPS the wrapper
creates a temporary test CA, sets SSL_CERT_FILE, CURL_CA_BUNDLE,
REQUESTS_CA_BUNDLE and NODE_EXTRA_CA_CERTS for the child, and removes the CA
on normal exit. It does not install a system certificate.

**Check the mock count before relying on this for tests.** Clients that
ignore proxy variables can still reach the real API. Clients that use
their own trust store may report TLS errors. Docker containers and existing
services may not inherit these settings. Start with a read-only sandbox
request. A count of zero means no mock response was issued.

Try the bundled example offline with make and curl from this folder.

```bash
bash run.sh wrap api.example.invalid 502 -- make -C test-data abc EXPECTED=502
```

## Reverse proxy

The proxy listens on loopback only. Point your application's API base URL at
`http://127.0.0.1:18080`. All methods and paths use the same override.

## Offline test

Start the proxy in one terminal. Stop it with Ctrl+C.

```bash
bash run.sh
```

In a second terminal, change the response for all clients without restarting.

```bash
bash run.sh ping                         # HTTP 200
echo 502 > status
bash run.sh ping                         # HTTP 502
echo 503 > status
bash run.sh ping                         # HTTP 503
bash run.sh ping -H 'X-Mock-Status: 401' # HTTP 401 for this request only
bash run.sh ping                         # HTTP 503
rm -f status
bash run.sh ping                         # HTTP 200
```

The header takes priority over the local, Git-ignored `status` file.
The file persists across restarts. Both accept 200, 401, 502 or 503.
Invalid codes and empty files return 400. Simulated responses contain
generic JSON such as `{"status":503,"message":"Service Unavailable"}`.
They do not emulate Talon.One response schemas.

Ping prints the HTTP code. Add `--fail` for a nonzero exit on HTTP errors.
For a different port, use `bash run.sh -port 18081` and
`PROXY_PORT=18081 bash run.sh ping`.

## Optional forwarding

```bash
bash run.sh -upstream https://example.com
```

With no override, requests now reach the configured server. Removing
`status` resumes forwarding immediately. Use `echo 200 > status` to simulate
success locally. For Talon.One, substitute your sandbox base URL and configure
authentication in the calling application. The proxy forwards the method,
path, query, body and authorization headers. Use only trusted test servers.
Writes can change sandbox data. Never send real credentials to example.com.

## Checks

```bash
bash run.sh --help
bash test.sh
```

Tests use a temporary status file and a loopback upstream.
