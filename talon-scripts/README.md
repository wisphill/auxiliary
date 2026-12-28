# Talon.One development tools

From the repository root in Bash, create a Python environment once and activate it for each session.

```bash
python3 -m venv talon-scripts/.venv
source talon-scripts/.venv/bin/activate
python3 -m pip install -r talon-scripts/requirements.txt
bash talon-scripts/run.sh --help
bash talon-scripts/run.sh campaigns template emma --count 1
bash talon-scripts/run.sh bootstrap sellers --export-sellers talon-scripts/preview.csv
```

Both examples work offline. Output paths are relative to the calling directory. Use a new filename for each export. The launcher forwards flags to the matching Python script. Recovery commands perform remote writes. From the repository root, `bash talon-scripts/run.sh seller-resume --apply` resumes failed batches. `bash talon-scripts/run.sh seller-run --apply` runs the fill job with an exclusive lock and up to five attempts after interruptions. It logs to `~/.config/talon-loadtest/philtest-fill.log`. Use `bash talon-scripts/run.sh seller-fill` for offline validation.

## Campaign copies

Start in the `auxiliary` repository root. The scripts and YAML templates live in `talon-scripts/`. The seller plans and candidate CSV are in `talon-scripts/test-data/`. Install PyYAML for templates and requests for the seller fill script.

This utility targets the Test sandbox, application 34. It uses Python 3 standard library and the Talon.One Management API. The API key created for this workflow is stored in `~/.config/talon-loadtest/management-key`; keep this file private. The key expires on 2027-01-24 and is scoped to application 34.

```bash
cd talon-scripts
export TALON_MANAGEMENT_API_KEY="$(cat ~/.config/talon-loadtest/management-key)"
bash run.sh campaigns list
# Create one disabled copy, then delete it and verify deletion:
bash run.sh campaigns copy 53 --cleanup
# Create multiple disabled copies and keep them:
bash run.sh campaigns copy 53 --count 10
```

Choose a source ID from `list`. Copying preserves rules and achievements, but Talon.One does not copy coupons, referral codes, or stores. Copies start disabled, so they will not be evaluated until separately activated. Campaigns containing value maps cannot be copied. See https://docs.talon.one/docs/product/campaigns/copy-campaigns.

`--cleanup` deletes only copies returned by the current request, after checking their ID, name and application. If a request times out or its response is unexpected, a copy may still have been created; inspect the application for the printed `LOADTEST-` name and clean it up manually. Without `--cleanup`, copies remain in the sandbox. Requests are sequential and paused between copies, not a high-throughput load generator. Management API limits apply.

## YAML campaign templates

Run in Bash with Python 3 and PyYAML (python3-yaml). The script reads talon_campaigns.yaml next to the script. Each entry under campaigns selects one enabled Talon.One template in Test (34). The rules live in Talon.One. The YAML controls template ID, name prefix, count and time placeholders.

```bash
bash run.sh campaigns template emma --count 10
bash run.sh campaigns template emma --apply --cleanup
bash run.sh campaigns template welcome --apply --cleanup
# Keep 10 disabled campaigns
bash run.sh campaigns template emma --count 10 --apply
```

Without --apply the script prints payloads only. The CLI count overrides YAML (1 to 100). With --cleanup each new campaign is removed immediately and checked for HTTP 404. Keep the printed IDs if retaining campaigns. No command activates them.

- emma uses template 6 from Sample Campaigns / 86 (Emma Test 2). A positive session total triggers a 10% discount without a coupon code.
- welcome uses template 5 from Test / 53. Adjust both quoted timestamps with explicit time zones to cover the OnboardDate of ezrx_onboarded events. LoyaltyOptIn must be true.

Creation reads TALON_TEMPLATE_API_KEY or ~/.config/talon-loadtest/template-key. Listing, copying and cleanup use TALON_MANAGEMENT_API_KEY or ~/.config/talon-loadtest/management-key. Both local keys expire on 2027-01-24.

## Resumable bootstrap

Run from `auxiliary/talon-scripts`. Each listed step is independent. A failed step is reported with a nonzero final exit status, while the remaining selected steps continue. Use --skip sellers to intentionally omit a blocked step.

    bash run.sh bootstrap sellers
    bash run.sh bootstrap sellers --apply
    bash run.sh bootstrap sellers emma welcome --skip sellers --batch trial01

The sellers step targets Seller-PhilTest1 through Seller-PhilTest100. It needs TALON_ATTRIBUTES_API_KEY or ~/.config/talon-loadtest/attributes-key for GET /v1/attributes, GET /v1/attributes/{attributeId} and POST /v1/attributes/{attributeId}/allowed_list/import. Preview reads the current list. Only application 34 is assumed. For shared attributes, specify --apps with the complete authorized set only after checking scope. Never upload `test-data/Seller-PhilTest.candidates.csv` directly because imports replace existing values. An unreadable external list blocks updates and prevents blind retries.

Campaign template and copy commands now use stable names per batch, source/configuration and index. Reuse --batch to resume sequential runs, or change it for a fresh batch. A matching name is skipped even with --cleanup. Earlier random names are not matched. Avoid concurrent runs of the same batch. On an ambiguous write wait for API visibility before resuming. This is not a distributed lock.

## Shared seller run and real session check

    bash run.sh bootstrap sellers --apps 1 34 42 --apply
    bash run.sh session

Attribute 56 is shared. Import 193 submitted the three original suggestions plus Seller-PhilTest1 through Seller-PhilTest100. When the external list is enabled, GET returns only the original suggestions. A local receipt in ~/.config/talon-loadtest/allowed-list-56.json avoids replaying that import. It does not detect subsequent remote edits. Never replace an unreadable list from this receipt.

The session checker reads the open session 8 in Sample Campaigns (1) via the Integration API. Its historical integration ID contains 34 but the key selects app 1. The checker uses TALON_INTEGRATION_KEY or the matching Asia deployment in `rewards-service/.env` alongside the `auxiliary` repository. It verifies 100 cart items with attributes.sellerId and skips matching data. --apply can restore the test cart via a real PUT. This checks persistence only. A value outside the picklist was also accepted by the session endpoint.

## Campaign rate limits

The fill and enable scripts share a per-endpoint limiter across workers in one
process. Normal throughput is capped just below 2 requests per second. HTTP 429
halves the affected rate down to 0.125 requests per second. The next attempt
waits for the longest of Retry-After (seconds or HTTP date), exponential backoff
and the new interval, plus jitter. Each successful request restores 0.1 requests
per second up to the cap. Other endpoints retain their own pace.

GET retries up to five times. Writes use the existing reconciliation flow
before retrying. Fill rechecks the inventory and revisions. Enable reads the
campaign again before another PUT. Monitor HTTP 429 and Recovery lines in the
batch log. Run offline tests from this folder with:

    python3 -B -m unittest -v test_talon_pacing

## Test 34 session load tests (Ubuntu WSL)

Use Python 3, Grafana k6 (tested with 2.4.0) and the local campaign activation
journal at ~/.config/talon-loadtest/philtest-enabled-34.jsonl. The runner
looks for ~/.local/bin/k6-2.4.0 first, then k6 on PATH. Supply an app 34
Integration API key via TALON_INTEGRATION_KEY_34 or a private file at
~/.config/talon-loadtest/integration-key-34. Do not commit keys.

    python3 load_sessions.py --mock --mode both --rps 5 --seconds 5 --sellers 10
    python3 load_sessions.py --mode dry --rps 1 --seconds 30 --sellers 5
    python3 load_sessions.py --mode both --rps 1 --seconds 30 --sellers 5

The mock uses only loopback. Real runs target the eZRx deployment. Each phase
first makes one dry preflight request and checks the application ID, session
ID, state and a matching discount. The preflight is excluded from statistics.
Dry requests evaluate an open cart without persistence. Closed requests
persist a new anonymous closed session on every iteration, up to RPS times
seconds per phase. No automatic retry of closed sessions. The run aborts on
401, 403 or 429. Check the deployment's load-test plan before increasing RPS.

Each ID starts with phil-test-session- and a random suffix. Each cart samples
distinct sellers from the 1,250 enabled seller groups, one SKU per seller,
quantity one and price 500 to 1,000. This exercises qualifying baskets.
Talon.One selects the campaigns. The script counts unique matching discount
campaign IDs, not one campaign per effect. Reports are under reports/ in
Markdown and JSON. Compare dry and closed independently, since closed also
writes data. Do not use mock timings to estimate Talon.One performance.
