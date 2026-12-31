SHELL := /bin/bash
.PHONY: abc
abc:
	@set -euo pipefail; \
	for scheme in http https; do \
	  code=$$(curl -qsS --max-time 5 -o /dev/null -w '%{http_code}' --data 'fixture' "$$scheme://api.example.invalid/test"); \
	  echo "$$scheme $$code"; \
	  [[ $$code == "$(EXPECTED)" ]]; \
	done
