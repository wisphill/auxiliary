# EZRX-58135 · 1.49/008.sql · PASS

Verified 2026-12-23 on local PostgreSQL 18.7 using Liquibase 4.31.1, context `uat`, label `my`. The source was a read-only Malaysia UAT snapshot. No migration ran on UAT.

- Git commit `77d99fd3f758ba2baa5bcd0820edb466b7cc91c1`
- SQL SHA-256 `605C16385583260D37885C41E81C196A418B69CA1258D3829BBF6BD367472CD2`
- Liquibase checksum `9:9759802304fde84938817d7eb6727f28`

Restored all schema definitions without ownership or grants and loaded only `schema1.databasechangelog` data. Baseline table counts matched UAT across public (156), schema1 (168) and test_data (18). The history included 1.49/001–007. The test used synthetic rows. UAT deployment privileges and live application traffic were outside the test scope.

| Check | Observed result | Evidence |
|---|---|---|
| Baseline and validation | Events table absent, 155 history rows, validation passed, only 008 pending | [Before](00-before.txt) · [Validate](01-validate.log) · [Status](02-status.log) |
| Apply | One changeset executed, 156 history rows, new table, sequence and index in public | [Update](03-update.log) · [After](04-after.txt) |
| SQL assertions | Defaults, repeated session ID, JSONB, both order types and event types, five statuses and index passed. Three invalid values and NULL session ID rejected. Zero test rows retained. | [Test output](05-tests.log) |
| Repeat | Zero executed, one previously run | [Repeat](06-repeat.log) |
| Rollback | Only 008 rolled back. Table, sequence and index absent. History returned to 155 rows. | [Rollback](07-rollback.log) · [State](08-rolled-back.txt) |
| Reapply | One executed, up to date. Final state matched the first apply. | [Update](09-reapply.log) · [Status](10-status.log) · [Final](11-final.txt) |
