---
name: aux-service
description: Run, diagnose, add or update local Docker Compose services and labs in auxiliary, including standalone Redis and the Colima toolchain.
---

Follow [the Bash rules](../../../AGENTS.md) for WSL, Ubuntu and macOS. Run `bash scripts/check.sh` from the root. Use `bash scripts/docker.sh compose` if the native Docker CLI is unavailable in WSL.

Read the component table in the root README and the selected project's README. Scope Compose to that directory. For a standalone Redis request use `redis-local`. The Redis in `dev.toolchain` uses a separate volume and competes for the same default host port.

For example, from the repository root run

```bash
cd redis-local
docker compose config --quiet
docker compose up -d --wait
docker compose exec -T redis redis-cli ping
```

Expect PONG. If the port is occupied, check the owner and use an available override in this project's ignored .env. Leave requested services running. For a temporary test, stop only what you started. Use `docker compose down` for a requested project shutdown. Preserve volumes unless data deletion is explicitly requested.

For `dev.toolchain`, use the Makefile for the full stack. `make upd` changes macOS DNS with sudo. For validation alone use a sample COLIMA_IP with Compose config. Preserve project names, volume keys, mount paths and existing Make targets.

For new services follow the [repository architecture](../../../architecture.md#docker-services-and-labs). Check existing port assignments, add a health check and document a protocol-level probe. Verify config, startup and the probe when Docker is available. Distinguish static checks from live results.
