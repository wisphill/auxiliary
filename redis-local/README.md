# Local standalone Redis

This Compose project starts one local Redis server. It has no Sentinel,
replication, sharding, or Redis Cluster configuration.

## Start

```powershell
cd C:\Users\PhiNguyen\yuu\auxiliary\redis-local
Copy-Item .env.example .env
docker compose up -d
docker compose ps
```

Redis is available at `localhost:6379` by default. Change `REDIS_PORT` in
`.env` if that port is already in use.

## Verify and stop

```powershell
docker compose exec redis redis-cli ping
# Expected: PONG

# Stop Redis but preserve its local data.
docker compose down

# Remove Redis and its local named volume.
docker compose down -v
```

The named volume persists Redis data because append-only persistence is enabled.
