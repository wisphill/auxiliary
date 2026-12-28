# Local rewards proxy

Start the proxy once with Docker Compose v2 available:

```bash
cd traefik-local
docker compose up -d
```

Docker restarts the container on startup unless it was explicitly stopped. Run
rewards-service on port 7099 and configure the Cloudflare tunnel hostname
`rewards-service.foolosophy.dev` to use `http://localhost:8099` as its origin.
Restart the tunnel after changing its configuration.

The proxy forwards all paths to rewards-service. It rewrites `/query/api/rewards` to `/query` for the UAT URL. Open `http://localhost:8099/` for GraphQL Playground.

```bash
curl -i http://localhost:8099/query/api/rewards
```


## Branch previews with Bash

Use the existing proxy on 8099 and existing Cloudflare hostname. No tunnel changes
are needed. Run from this directory with Git access to Azure, Go,
curl, Python 3 and access to the configured database. The script
uses the existing Docker Desktop CLI from Bash if Traefik misses a file event.
A proxy restart can briefly interrupt requests on 8099.

```bash
bash preview.sh up main
bash preview.sh ls
bash preview.sh up feat/EZRX-56525-trigger-customer-code-api-v2
bash preview.sh url feat/EZRX-56525-trigger-customer-code-api-v2
bash preview.sh down feat/EZRX-56525-trigger-customer-code-api-v2
```

Point the FE GraphQL client at the full preview endpoint
`https://rewards-service.foolosophy.dev/main/api/rewards/query`.
Keep the usual authorization header. The preview URL is for GraphQL requests.
Open the same preview URL in a browser for GraphiQL. The preview build uses a temporary copy of common-lib to set the branch endpoint for HTTP and WebSocket requests. The default Playground still targets the default service.

All previews use `/<normalized-branch>/api/rewards/query`. The script lowercases
the full branch name, replaces runs of non-ASCII-alphanumeric characters with
one hyphen and trims leading and trailing hyphens. For example, `feat/EZRX-56525`
maps to `/feat-ezrx-56525/api/rewards/query`. A second branch with the same
normalized name cannot replace an existing preview. The url command prints
the expected URL without deploying the branch.

Run up again to deploy
a new commit. Restart previews after a reboot or WSL shutdown.
On macOS or without user systemd, nohup logs and PID files live in
`~/.local/state/rewards-preview/run/`. On systemd hosts check `journalctl --user -u 'rewards-preview-main-*' -n 50`.

Only deploy trusted branches. Each API uses the sibling rewards-service .env
through a symlink, so previews share its database and external integrations.
Set REWARDS_ENV to an alternate file to isolate data. REWARDS_REPO overrides
the sibling checkout used to read the origin URL and locate the default .env.
Only cmd/server runs. No worker or migration runs.

The script fetches into a separate bare repository under
~/.local/state/rewards-preview and builds in a temporary detached worktree.
It manages the marked sections of routes.yml. Remove previews with down before
sharing the static configuration. The X-Rewards-Preview response header shows
the normalized branch name, commit and port.
