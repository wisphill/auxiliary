"""Wait for the current WSL job and resume only interrupted network batches."""
import fcntl
import re
import subprocess
import sys
import time
from pathlib import Path

from talon_seller_campaigns import LOG

log = LOG.with_name('philtest-6000.log')
guard = LOG.with_suffix('.supervisor').open('a')
fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
for attempt in range(1, 13):
    with LOG.with_suffix('.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        lines = log.read_text().splitlines()
        last = lines[-1] if lines else ''
    if last.startswith('COMPLETE'):
        break
    if not re.search(r'HTTP (429|50[0234]):|timed out|Temporary failure in name resolution|Connection reset|Remote end closed|Network is unreachable|Connection aborted|EOF occurred', last, re.I):
        sys.exit('Stopped for review')
    time.sleep(min(300, 60 * attempt))
    with log.open('a') as f:
        print('Resuming after transient failure', attempt, flush=True, file=f)
        result = subprocess.run([sys.executable, '-uB', 'talon_seller_campaigns.py',
                                 '--count', '6000', '--apply'], cwd=Path(__file__).resolve().parent,
                                stdout=f, stderr=subprocess.STDOUT)
    if result.returncode == 0:
        break
