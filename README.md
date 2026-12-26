# Auxiliary

Local development services and command-line tools. Each folder owns its dependencies, configuration and instructions. Choose one component and run it independently. There is no repository-wide startup step.

## Start Redis with Docker

From the repository root, with Docker running and the Compose plugin installed, run

```bash
docker compose -f redis-local/compose.yaml up -d --wait
docker compose -f redis-local/compose.yaml exec -T redis redis-cli ping
# PONG
docker compose -f redis-local/compose.yaml down
```

Connect to `127.0.0.1:6379` while Redis is running. Stopping it preserves the data volume. If the toolchain already owns port 6379, set `REDIS_PORT=6380` in `redis-local/.env`.

## Run a tool with Bash

```bash
bash jwt-generator/run.sh -h
bash talon-scripts/run.sh --help
```

See each folder for setup. The JWT tool needs Go and a local secret to generate tokens. Talon supports offline previews and explicit sandbox operations.

## Components

| Folder | Purpose | Entry point inside the folder |
| --- | --- | --- |
| [redis-local](redis-local/README.md) | Standalone Redis with persistent data | `docker compose up -d --wait` |
| [proxysql-lab](proxysql-lab/README.md) | ProxySQL and PostgreSQL lab | `docker compose up -d` |
| [liquibase-postgres](liquibase-postgres/README.md) | PostgreSQL for migration verification | `docker compose up -d postgres` |
| [traefik-local](traefik-local/README.md) | Local reverse proxy and branch previews | `docker compose up -d` |
| [dev.toolchain](dev.toolchain/READme.md) | Colima stack with LocalStack, DNS, Jenkins, Go, Playwright, Redis and PostgreSQL | `make upd` configures macOS DNS with sudo and starts the stack |
| [jwt-generator](jwt-generator/README.md) | Generate a development token | `bash run.sh -h` |
| [talon-scripts](talon-scripts/README.md) | Preview campaigns and prepare seller fixtures | `bash run.sh --help` |

## Repository architecture

Keep one top-level folder per independently runnable component. Related containers that form one lab share a folder. A standalone service and its counterpart in `dev.toolchain` have separate data volumes. Keep the existing toolchain directory name and Compose project names stable so Docker can reuse local state.

- **Docker services** own a `compose.yaml`, a README and any required configuration. Give new projects a unique name, bind published ports to loopback by default, and document a readiness check, shutdown and data retention. The imported toolchain retains its original `docker-compose.yml` and host bindings. Use it on a trusted development machine.
- **Manual tools** expose `bash <folder>/run.sh` and keep native commands available. Forward arguments and exit codes. Resolve packaged files relative to the script and user-supplied paths relative to the caller. Keep dependencies, fixtures and ignored runtime files inside the component.
- **Skills** live in `.agents/skills/<name>/SKILL.md`. Use [$aux-service](.agents/skills/aux-service/SKILL.md) for Compose projects and [$aux-tool](.agents/skills/aux-tool/SKILL.md) for manual tools. Each skill describes how to run, extend and verify its component type.
- **Documentation** shared across components lives in [docs](docs/). Keep setup, examples and troubleshooting next to their component. Update the table when adding a folder.

Use development credentials and synthetic fixtures. Keep real secrets, generated tokens and local data out of Git. This repository is for development only.
