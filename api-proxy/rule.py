"""Return a test response only for the configured hostname."""
import os
from pathlib import Path
from http import HTTPStatus

from mitmproxy import http

host = os.environ["AUX_RULE_HOST"].lower()
state = Path(os.environ["AUX_RULE_FILE"])


def request(flow: http.HTTPFlow) -> None:
    if flow.request.host.lower() != host:
        return
    try:
        value = state.read_text(encoding="ascii").strip()
    except FileNotFoundError:
        return
    except (OSError, UnicodeError):
        value = ""
    code = int(value) if value in {"200", "401", "502", "503"} else 500
    flow.response = http.Response.make(
        code,
        f'{{"status":{code},"message":"{HTTPStatus(code).phrase}"}}\n'.encode(),
        {"Content-Type": "application/json", "Cache-Control": "no-store"},
    )
    print(f"api-proxy: mocked {host} -> {code}", flush=True)
