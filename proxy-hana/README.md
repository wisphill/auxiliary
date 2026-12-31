# SAP HANA TCP proxy

Run in this directory with Bash and Docker Compose v2. The Docker host needs VPN access to the HANA SQL endpoint. The default target is 10.93.21.31 port 36041, the VPN DNS address for zpsgbwbpcqatdb.zuelligpharma.interpharma.local at setup time. To change it, copy .env.example to .env and edit HANA_HOST and HANA_PORT. Use a hostname only if it resolves inside Docker. No database credentials belong in the file.

```bash
bash start.sh                         # localhost only
bash start.sh --tailscale             # localhost and the host's Tailscale IP
bash start.sh --tailscale --check-only
bash start.sh --stop
```

The listener restarts with Docker unless explicitly stopped. Changing published ports interrupts existing sessions. The container health check verifies the listener, and the script also checks outbound TCP separately. Neither checks a database login.

## DBeaver

Select SAP HANA. Use 127.0.0.1 locally or the host's Tailscale IP from a permitted peer, port 16137. Enter your own HANA credentials in DBeaver. Retain the database team's TLS and certificate verification settings. A TCP tunnel adds no database TLS, SQL filtering or query logs. Limit access with tailnet policy. If the server requires its certificate hostname, use the database team's approved hostname configuration.

Use Test Connection and then run this read-only check.

```sql
SELECT CURRENT_USER FROM DUMMY;
```

If TCP works but the login fails, confirm the tenant SQL port and TLS requirements with the HANA administrator. A VPN reconnect may be necessary after sleep.
