---
name: aux-tool
description: Run, add or maintain manually invoked Bash tools in auxiliary, including the Go JWT generator and Talon Python fixtures and previews.
---

Follow [the Bash rules](../../../AGENTS.md) for WSL, Ubuntu and macOS. Run `bash scripts/check.sh` from the root. Use `bash scripts/docker.sh compose` if the native Docker CLI is unavailable in WSL.

Read the root component table and the chosen tool's README. Run `bash <folder>/run.sh --help` from the repository root to discover options. Keep output containing tokens or credentials out of transcripts.

For Talon, activate its Python environment and use offline commands for validation. For example, run `bash talon-scripts/run.sh campaigns template emma --count 1` or use `bootstrap sellers --export-sellers` with a fresh temporary path. Plain sellers preview reads the remote list. Candidate CSVs are incomplete replacements. The resume script can perform real writes. Keep remote writes scoped to explicit user requests.

Follow the [manual tool conventions](../../../architecture.md#manual-tools). Create one top-level folder with a README, a small Bash launcher and native source. Keep dependencies local and document prerequisites. Resolve bundled files from the script location and preserve caller-relative paths for input and output. Forward arguments as `"$@"` and use `exec` for the final command. Provide help without performing the task. Keep fixtures under test-data and ignore local credentials and generated output.

Check Bash syntax, help, invalid arguments and one representative offline invocation from outside the folder. Verify exit status and output without changing shared data. Add the component to the root table.
