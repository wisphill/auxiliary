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

Read [architecture.md](architecture.md) for component boundaries, configuration, data ownership and how to add a tool or service. The repository includes two Codex skills, [$aux-service](.agents/skills/aux-service/SKILL.md) and [$aux-tool](.agents/skills/aux-tool/SKILL.md).
