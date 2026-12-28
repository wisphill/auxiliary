# Local PostgreSQL + Liquibase verification

This Compose project uses a disposable local PostgreSQL database and mounts the
existing `../../liquibase/ezrxplus` changelog read-only. It never connects to a
shared environment. The test-only `changelog-all.xml` includes every release
directory, `dbsql`, and `db-system-migration`; the production `changelog.xml`
is not changed.

## Start PostgreSQL

```bash
cd liquibase-postgres
cp -n .env.example .env
docker compose up -d postgres
docker compose ps
```

The database is exposed on `localhost:54329` by default:

```text
database: liquibase_verify
username: liquibase
password: liquibase
```

## Verify a changelog

No context or label filter is configured, so every changeset in every included
directory is considered.

```bash
# Parses and validates the changelog structure.
docker compose --profile tools run --rm liquibase validate

# Shows exactly which changesets would run; does not change the database.
docker compose --profile tools run --rm liquibase status --verbose

# Applies the eligible changesets to the local database.
docker compose --profile tools run --rm liquibase update

# Confirms that no eligible changesets remain.
docker compose --profile tools run --rm liquibase status --verbose
```

The changelog files are mounted read-only, so Liquibase cannot modify the
repository. A full history may expose expected dependency or idempotency errors
in old changesets; Liquibase stops at the first such error and reports its file
and changeset ID.

## Run the production changelog

The repository's production `changelog.xml` currently includes both `1.49` and `1.50`.
Use it instead of the test master changelog when verifying both releases:

```bash
docker compose --profile tools run --rm liquibase --changelog-file=changelog.xml update
```

The 1.49 changesets explicitly target all 11 supported markets:
`my,hk,id,kh,kr,mm,ph,sg,th,tw,vn`. They remain constrained to the `dev`,
`stg`, `uat`, and `prod` contexts:

```bash
# Runs eligible changesets for Malaysia. Substitute any of the 11 labels above.
docker compose --profile tools run --rm liquibase update --changelog-file=changelog.xml --label-filter=my
```

## Inspect and reset

```bash
# List the Liquibase execution history.
docker compose exec postgres psql -U liquibase -d liquibase_verify -c 'SELECT id, author, filename, dateexecuted FROM databasechangelog ORDER BY orderexecuted;'

# Stop services while retaining test data.
docker compose down

# Remove the local test database and start completely fresh.
docker compose down -v
```

`docker compose down -v` deletes only this project's named PostgreSQL volume.

## Verify EZRX-58135 only

[Local test evidence](evidence/58135/README.md) covers the MY UAT schema snapshot
on PostgreSQL 18.7. The Compose commands below use the separate local development
database. The dedicated XML includes only 1.49/008.sql.

```bash
docker compose --profile tools run --rm liquibase --changelog-file=changelog-58135.xml status --verbose --context-filter=uat --label-filter=my
docker compose --profile tools run --rm liquibase --changelog-file=changelog-58135.xml update --context-filter=uat --label-filter=my
docker compose exec -T postgres psql -X -U liquibase -d liquibase_verify < test-58135.sql
```

Use an empty local events table for the assertions. They roll back the inserted
rows, but PostgreSQL sequence values advance. For a restored MY snapshot use
`--default-schema-name=schema1 --liquibase-schema-name=schema1` to match its history.
