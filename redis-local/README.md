# Local standalone Redis

This Compose project starts one local Redis server. It has no Sentinel,
replication, sharding, or Redis Cluster configuration.

## Start

Run from the repository root with Docker Compose v2 or later.

```bash
cd redis-local
docker compose up -d
docker compose ps
```

Redis is available at `127.0.0.1:6379` by default. Change `REDIS_PORT` in
`.env` (see `.env.example`) if that port is already in use.

## Verify and stop

```bash
docker compose exec redis redis-cli ping
# Expected: PONG

# Stop Redis but preserve its local data.
docker compose down

# Remove Redis and its local named volume.
docker compose down -v
```

The named volume persists Redis data because append-only persistence is enabled.
