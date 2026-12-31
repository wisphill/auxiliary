"""Run sequential k6 tests on verified PhilTest sellers. Default is dry only."""
import argparse
import collections
import datetime as dt
import json
import math
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import tempfile
import threading
import time

HERE = Path(__file__).resolve().parent
CONF = Path.home()/'.config/talon-loadtest'
PREFIX = 'phil-test-session-'
APP = 34


def pool():
    slots = {}
    for line in (CONF/'philtest-enabled-34.jsonl').read_text().splitlines():
        row = json.loads(line)
        m = re.fullmatch(r'PhilTest-Seller-(\d{4})(?:-C0([2-8]))?', row['name'])
        if not m or row['status'] not in ('existing','enabled') or not row['ruleset']:
            continue
        n, slot = int(m[1]), int(m[2] or 1)
        slots[n,slot] = row['id']
    rows = [dict(seller=f'Seller-PhilTest{i}', ids=[slots[i,j] for j in range(1,9)])
            for i in range(1,1251)]
    if len({cid for r in rows for cid in r['ids']}) != 10000:
        raise ValueError('Expected 10000 unique verified campaigns')
    return rows


def metrics(path, args):
    points, dropped = [], 0
    if path.exists():
        with path.open() as f:
            for line in f:
                item = json.loads(line)
                if item['type'] != 'Point':
                    continue
                if item['metric'] == 'session_ms':
                    points.append(item['data'])
                if item['metric'] == 'dropped_iterations':
                    dropped += int(item['data']['value'])
    valid = [p for p in points if p['tags']['valid']=='true']
    values = sorted(p['value'] for p in valid)
    def pct(p):
        return values[math.ceil(len(values)*p)-1] if values else None
    def avg(k):
        return round(statistics.mean(int(p['tags'][k]) for p in valid),2) if valid else None
    return dict(requests=len(points),valid=len(valid),dropped=dropped,
                http=dict(collections.Counter(p['tags']['http'] for p in points)),
                error_pct=round(100*(1-len(valid)/len(points)),2) if points else None,
                p50=pct(.5),p95=pct(.95),p99=pct(.99),campaigns=avg('campaigns'),
                matched=avg('matched'),effects=avg('effects'),
                no_discount=sum(int(p['tags']['campaigns'])==0 for p in valid),
                multi_campaign=sum(int(p['tags']['campaigns'])>1 for p in valid),
                all_sellers=sum(int(p['tags']['matched'])==args.sellers for p in valid))


def report(out, data):
    (out/'summary.json').write_text(json.dumps(data,indent=2))
    title = 'LOCAL MOCK ONLY' if data['mock'] else 'Talon.One / Test 34'
    lines = [f'# {title}', '', data['started'], '',
             f"Target {data['rps']} req/s for {data['seconds']} s per scenario. "
             f"{data['sellers']} distinct sellers per cart, {data['sellers']*8} candidate campaigns.",
             '', '| Scenario | Result | Requests | Valid | Dropped | Errors % | P50 ms | P95 ms | P99 ms | Avg campaigns | Avg sellers matched |',
             '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for name,m in data['results'].items():
        keys = ['result','requests','valid','dropped','error_pct','p50','p95','p99','campaigns','matched']
        lines.append('| '+name+' | '+' | '.join(str(m[k]) if m[k]!=None else '-' for k in keys)+' |')
    lines += ['', 'Latency covers client-side HTTP round trip for valid responses only. Preflight excluded.',
              'Campaign counts use distinct expected campaign IDs in discount effects. Other effects are excluded.']
    for name,m in data['results'].items():
        lines += ['',f"**{name}** — HTTP {m['http']}. {m['multi_campaign']} multi-campaign responses, "
                  f"{m['all_sellers']} matching all sellers, {m['no_discount']} without a matching discount."]
    if data['mock']:
        lines += ['', 'Synthetic responses validate the harness only. No Talon.One latency was measured.']
    (out/'report.md').write_text('\n'.join(lines)+'\n')



def watch_status(path, done, offset, interval=2):
    """Stream completed measured responses from k6's JSON output."""
    counts = collections.Counter()
    dropped = 0
    pending = ''
    while not done.wait(interval):
        if not path.exists():
            continue
        with path.open() as stream:
            # Keep an offset on the function's stream instead of rescanning the file.
            stream.seek(offset[0])
            chunk = stream.read()
            offset[0] = stream.tell()
        pending += chunk
        lines = pending.split('\n')
        pending = lines.pop()
        for line in lines:
            if not line:
                continue
            record = json.loads(line)
            if record.get('type') != 'Point':
                continue
            if record.get('metric') == 'session_ms':
                counts[record['data']['tags']['http']] += 1
            elif record.get('metric') == 'dropped_iterations':
                dropped += record['data']['value']
        statuses = '  '.join(f'HTTP {code}: {counts.get(code, 0)}' for code in ('200','502','503'))
        other = {code: value for code, value in counts.items() if code not in ('200','502','503')}
        print(f"\n[HTTP live] {statuses}  Other: {other or 0}  "
              f"Completed: {sum(counts.values())}  Dropped: {int(dropped)}", flush=True)



def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode',choices=['dry','closed','both'],default='dry')
    p.add_argument('--rps',type=int,default=1)
    p.add_argument('--seconds',type=int,default=30)
    p.add_argument('--sellers',type=int,default=5)
    p.add_argument('--mock',action='store_true')
    a=p.parse_args()
    if not (1<=a.rps<=100 and 1<=a.seconds<=3600 and 2<=a.sellers<=100):
        p.error('Expected 1..100 rps, 1..3600 seconds, 2..100 sellers')
    os.umask(0o077)
    binary = Path.home()/'.local/bin/k6-2.4.0'
    if not binary.exists():
        binary = shutil.which('k6')
    if not binary:
        p.error('Install Grafana k6 in WSL')
    rows=pool()
    env={k:os.environ[k] for k in ('HOME','PATH','LANG','SSL_CERT_FILE') if k in os.environ}
    if a.mock:
        from local_session_mock import start
        env['LOCAL_PORT']=str(start(rows))
    else:
        keyfile=CONF/'integration-key-34'
        key=os.getenv('TALON_INTEGRATION_KEY_34','').strip()
        if not key and keyfile.exists():
            key=keyfile.read_text().strip()
        if not re.fullmatch('[0-9a-fA-F]{64}',key):
            p.error('App 34 Integration Key missing. Set TALON_INTEGRATION_KEY_34 or '+str(keyfile))
        env['TALON_INTEGRATION_KEY_34']=key
    now=dt.datetime.now(dt.timezone.utc)
    out=HERE/'reports'/now.strftime(('%Y%m%d-%H%M%S-%f')+('-mock' if a.mock else '-app34'))
    out.mkdir(parents=True)
    data=dict(started=now.isoformat(),**vars(a),results={})
    print(out,flush=True)
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'pool.json'
        path.write_text(json.dumps(rows))
        env.update(POOL_FILE=str(path),RPS=str(a.rps),SELLERS=str(a.sellers),SECONDS_COUNT=str(a.seconds))
        for mode in (['dry','closed'] if a.mode=='both' else [a.mode]):
            raw=Path(d)/(mode+'.json')
            print(f'[{mode}] Starting preflight, then {a.rps} RPS for {a.seconds}s '
                  f'with {a.sellers} sellers per session', flush=True)
            begin=time.monotonic()
            done = threading.Event()
            offset = [0]
            monitor = threading.Thread(target=watch_status, args=(raw, done, offset), daemon=True)
            monitor.start()
            try:
                result=subprocess.run([binary,'run','--no-usage-report','--summary-mode','compact',
                                       '--out','json='+str(raw),HERE/'sessions.k6.js'],env=dict(env,MODE=mode))
            finally:
                done.set()
                monitor.join()
            m=metrics(raw,a)
            m['wall_seconds']=round(time.monotonic()-begin,2)
            m['result']='aborted' if result.returncode else ('ok' if m['requests']==m['valid']==a.rps*a.seconds and not m['dropped'] else 'partial')
            data['results'][mode]=m
            report(out,data)
            print(mode,m,flush=True)
            if m['result']!='ok' or m['no_discount']==m['valid']:
                raise SystemExit('Stopped before additional traffic. Review report.md')


if __name__=='__main__':
    main()
