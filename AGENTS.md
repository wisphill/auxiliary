# Auxiliary scripting rules

- Use Bash for every host-side script and command example across this repository. Support Ubuntu, Ubuntu on WSL and macOS including its default Bash 3.2. Keep Go and Python application logic in their native languages behind Bash launchers.
- Use LF, #!/usr/bin/env bash and set -euo pipefail. Quote paths, forward arguments intact, propagate errors and resolve bundled resources relative to the script. Keep user-supplied paths relative to the caller.
- Avoid unguarded GNU-only utilities, operating-system-specific paths, and dependencies on a Windows shell. Isolate optional platform adapters and provide portable defaults. Use scripts/docker.sh for Docker CLI detection. Container commands may use the shell shipped in the image.
- Keep credentials out of Git, command arguments and output. Load settings as data. Use loopback by default and opt into sharing explicitly.
- Update each component README. Run bash scripts/check.sh and appropriate component tests. Validate without remote writes or changes to live services. Report which platforms were actually tested.
