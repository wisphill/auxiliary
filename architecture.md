# Auxiliary repository architecture

Auxiliary is a collection of independent development environments and command-line tools. A developer can start Redis without starting Jenkins, or generate a local JWT without installing Docker. Each top-level component owns its runtime, configuration, data and shutdown procedure. There is no shared startup command or required background process.

Use the [component catalog](README.md#components) to find a runnable example. This document defines the conventions that apply across the repository.

## Component boundaries

Choose a folder boundary based on what a developer runs together. Keep a database and its proxy in one lab when they share a lifecycle. Give a service its own folder when developers need to run it independently.

| Component | Entry point | What the folder owns |
| --- | --- | --- |
| Docker service or lab | Docker Compose | Containers, networks, ports, volumes, health checks and supporting files |
| Manual tool | `bash <folder>/run.sh` | Launcher, native source, dependencies, configuration and test fixtures |
| Repository skill | `.agents/skills/<name>/SKILL.md` | Instructions for choosing, running and verifying a workflow |

Skills guide Codex through the same commands a developer can run manually. A component must remain usable without Codex.

## Bash portability

[AGENTS.md](AGENTS.md) applies to every component. Use Bash for host automation on WSL, Ubuntu and macOS. Keep application code in its native language. Use [the Docker helper](scripts/docker.sh) to handle CLI and path differences.

## Docker services and labs

Give each new Compose project a unique, stable `name` in its own `compose.yaml`. Keep internal connections on the project network. Publish only the ports needed by host clients and bind them to loopback by default. Provide a configurable host port when collisions are likely.

- [Redis](redis-local/compose.yaml) runs independently. The host connects to `127.0.0.1:6379`, and Redis persists data in a project-scoped volume.
- [ProxySQL](proxysql-lab/compose.yaml) publishes the proxy and keeps PostgreSQL on an internal network. Its client runs on demand.
- [SAP HANA](proxy-hana/README.md) forwards TCP to the HANA SQL endpoint. Client authentication stays with HANA. Tailscale access is opt-in.
- [Proxy UAT](proxy-uat/README.md) reads sibling service settings and loads its configuration into container memory.
- [Liquibase](liquibase-postgres/compose.yaml) runs migrations as a one-off job against the lab database. The changelogs come from the sibling `liquibase` checkout.
- [Traefik](traefik-local/compose.yaml) reads routes from its folder. Its branch preview helper also uses a host checkout of `rewards-service` and user-level systemd services or a detached process with a PID file.

Document startup, readiness, a functional check and shutdown in the component README. Use `docker compose down` for normal teardown. Treat volume deletion as a separate reset operation.

### Existing development stack

[dev.toolchain](dev.toolchain/docker-compose.yml) retains its original Compose file, Make targets and host bindings. Keep the folder name, volume keys and bind mount paths stable. Compose derives the default project name from the directory, and LocalStack stores files under `dev.toolchain/volume/`. Moving a checkout requires moving any needed bind-mounted data separately.

The stack's Redis and standalone Redis use separate volumes but both default to host port 6379. To run both, set `REDIS_PORT=6380` in `redis-local/.env`. The standalone instance then listens on host port 6380 while its container still uses 6379.

Use the full stack on a trusted development machine. On macOS with Colima, `make upd` changes DNS, and Jenkins runs privileged with Docker socket access. `make stop` brings down the containers and leaves the host resolver configuration in place.

## Manual tools

A Bash launcher handles argument forwarding and locating the native program. Keep application logic in the native implementation. Provide help without performing the operation and propagate failures to the calling shell.

- [JWT generator](jwt-generator/run.sh) changes into its own folder so Go finds the module and its ignored `.env`.
- [Talon scripts](talon-scripts/run.sh) locate Python files relative to the launcher and preserve the caller's working directory for export and configuration paths. Versioned CSV fixtures live in [test-data](talon-scripts/test-data/).

Distinguish offline operations from sandbox access in the tool README. For example, Talon's seller export works offline, while a seller preview without an export reads the remote list. Document any command that writes to a sandbox, including recovery scripts.

## Configuration and data

Keep dependencies and configuration local to each component. Document external checkouts, host utilities and platform requirements in that folder. Provide sanitized examples for configurable values and ignore local secrets, generated exports, caches and runtime data. Use synthetic fixtures for repeatable tests. Keep production credentials and deployment workflows outside this repository.

## Adding a component

1. Create a descriptive top-level folder. Include a README with prerequisites and a minimal working example.
2. Follow [aux-service](.agents/skills/aux-service/SKILL.md) for Compose projects or [aux-tool](.agents/skills/aux-tool/SKILL.md) for Bash tools. Add a dedicated skill only when a workflow needs additional guidance.
3. For a service, validate the Compose configuration, start it, probe it and verify shutdown. For a tool, check help, invalid arguments and an offline example from outside its folder.
4. Add the component to the [root catalog](README.md#components). Update this document when repository-wide conventions change. Keep domain-specific designs under [docs](docs/).
