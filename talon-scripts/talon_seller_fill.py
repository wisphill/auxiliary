"""Fill slots 2..8 only for the 1919 verified sellers in app 34."""
import argparse
import concurrent.futures as futures
import fcntl
import json
import os
import random
import re
import threading
import time
from collections import defaultdict
from email.utils import parsedate_to_datetime

import requests
import yaml
import talon_seller_campaigns as core
from talon_campaigns import BASE as HOST

N = 1919
TOTAL = N * 7
local = threading.local()
locks = defaultdict(threading.Lock)
MAX_RATE = 1 / .51  # leave a small margin under two starts per second
MIN_RATE = .125
GET_RETRIES = 5


def retry_after(header):
    value = (header or '').strip()
    if re.fullmatch(r'[0-9]+(?:[.][0-9]+)?', value):
        return float(value)
    try:
        return max(0, parsedate_to_datetime(value).timestamp() - time.time())
    except (ValueError, TypeError, OverflowError, OSError):
        return 0


class Pace:
    """Access under the per-endpoint lock, shared by all workers."""
    def __init__(self):
        self.rate = MAX_RATE
        self.last = float('-inf')
        self.resume_at = 0
        self.strikes = 0

    def wait(self):
        due = max(self.resume_at, self.last + 1 / self.rate)
        if stop.wait(max(0, due - time.monotonic())):
            raise futures.CancelledError()

    def throttle(self, header):
        self.rate = max(MIN_RATE, self.rate / 2)
        self.strikes = min(7, self.strikes + 1)
        delay = max(retry_after(header), 2 ** (self.strikes - 1), 1 / self.rate)
        delay += random.uniform(.1, .5)
        self.resume_at = time.monotonic() + delay
        return delay

    def success(self):
        self.strikes = 0
        self.rate = min(MAX_RATE, self.rate + .1)


paces = defaultdict(Pace)
stop = threading.Event()
log_lock = threading.Lock()
write_lock = threading.Lock()
progress = 0
save = core.record


conflicts = defaultdict(int)


class Transient(Exception):
    pass


class Throttled(Transient):
    pass


def record(*args):
    with log_lock:
        save(*args)


def limited(method, path, body=None):
    if not hasattr(local, 'session'):
        local.session = requests.Session()
        key = os.getenv('TALON_MANAGEMENT_API_KEY','').strip() or (core.LOG.parent/'management-key').read_text().strip()
        local.session.headers.update({'Authorization': 'ManagementKey-v1 ' + key, 'Accept':'application/json'})
    endpoint = (method, re.sub(r'/[0-9]+', '/:id', path.split('?')[0]))
    with locks[endpoint]:
        pace = paces[endpoint]
        for attempt in range(GET_RETRIES + 1):
            pace.wait()
            try:
                if method == 'GET':
                    result = send(method, path, body, pace)
                else:
                    with write_lock:
                        result = send(method, path, body, pace)
            except Throttled as exc:
                # Writes must go through the caller's read-before-retry logic.
                if method != 'GET':
                    raise
                if attempt == GET_RETRIES:
                    raise RuntimeError(f'GET retry limit reached: {path}') from exc
                continue
            previous = pace.rate
            pace.success()
            if previous < MAX_RATE:
                print('Recovery', *endpoint, f'{pace.rate:.2f} req/s', flush=True)
            return result


def send(method, path, body, pace):
    if stop.is_set():
        raise futures.CancelledError()
    pace.last = time.monotonic()
    try:
        response = local.session.request(method, HOST+path, json=body, timeout=35, allow_redirects=False)
    except (requests.Timeout, requests.ConnectionError) as exc:
        raise Transient(type(exc).__name__) from None
    code = response.status_code
    if code == 409:
        name = (body or {}).get('name', '')
        try:
            detail = response.json()
            message = str(detail.get('message',''))[:240]
            message = re.sub(r'[A-Za-z0-9_-]{32,}', '[redacted]', message)
        except (ValueError, AttributeError):
            message = 'No JSON error message'
        context = f'HTTP 409 {method} {path} {name} {message}'
        print(time.strftime('%FT%T%z'), context, flush=True)
        with log_lock:
            conflicts[method,path,name] += 1
            attempts = conflicts[method,path,name]
        if attempts <= 3 and (method == 'POST' or
                (method == 'PUT' and 'Campaign set was updated' in message)):
            # Stop workers. run() re-reads all pages and unfinished revisions before any new POST.
            raise Transient(context)
        raise RuntimeError(context)
    if code == 429:
        err = Throttled(f'HTTP 429 {method} {path}')
        err.delay = pace.throttle(response.headers.get('Retry-After'))
        print(err, f'wait {err.delay:.2f}s, reduced to {pace.rate:.2f} req/s', flush=True)
        raise err
    if code in (500,502,503,504):
        err = Transient(f'HTTP {code} {method} {path}')
        err.delay = retry_after(response.headers.get('Retry-After'))
        raise err
    if not 200 <= code < 300:
        raise RuntimeError(f'HTTP {code} {method} {path}')
    return response.json() if response.content else None


def inventory():
    index = defaultdict(list)
    for item in core.pages(core.BASE):
        if item['name'].startswith('PhilTest-Seller-'):
            index[item['name']].append(item)
    return index


def receipts():
    result = {}
    for line in core.LOG.read_text().splitlines():
        row = json.loads(line)
        if row['app']==34:
            result[row['name']] = row
    return result


def matches(c, rows, receipt):
    if len(rows)!=1 or not receipt or not receipt.get('ruleset'):
        return False
    a = rows[0]
    return (a['applicationId']==34 and a['id']==receipt['campaign']
            and a.get('activeRulesetId')==receipt['ruleset'] and a['state']=='disabled'
            and a.get('description')==receipt['spec']==c['description']
            and set(a['tags'])==set(c['tags']))


def run(config):
    global progress
    stop.clear()
    current = inventory()
    saved = receipts()
    pending = []
    for n in range(1,N+1):
        for slot in range(1,9):
            c, spec = core.plan(config,n,slot)
            name = c['name']
            rows = current[name]
            if matches(c, rows, saved.get(name)):
                continue
            if slot == 1 or len(rows)>1:
                raise RuntimeError('Missing or conflicting baseline '+name)
            if rows and (not saved.get(name) or saved[name]['campaign'] != rows[0]['id']):
                if rows[0].get('description') != c['description'] or set(rows[0]['tags']) != set(c['tags']):
                    raise RuntimeError('Unexpected existing campaign '+name)
            pending.append((c,spec,rows))
    done = TOTAL-len(pending)
    print('Baseline verified',N,'additional verified',done,'pending',len(pending))
    jobs = iter(pending)
    active = {}
    with futures.ThreadPoolExecutor(max_workers=8) as pool:
        try:
            while True:
                while len(active)<8:
                    job = next(jobs,None)
                    if not job:
                        break
                    active[pool.submit(core.deploy,*job)] = job[0]['name']
                if not active:
                    break
                for task in futures.wait(active,return_when=futures.FIRST_COMPLETED).done:
                    name = active.pop(task)
                    task.result()
                    done += 1
                    progress += 1
                    print(time.strftime('%FT%T%z'), 'verified', done, 'of',TOTAL, name)
        except BaseException:
            stop.set()
            raise
    final = inventory()
    saved = receipts()
    for n in range(1,N+1):
        for slot in range(1,9):
            c,_ = core.plan(config,n,slot)
            name = c['name']
            if not matches(c,final[name],saved.get(name)):
                raise RuntimeError('Final verification failed '+name)
    print('COMPLETE',N*8,'disabled campaigns verified')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply',action='store_true')
    args = parser.parse_args()
    config = yaml.safe_load(core.CONFIG.read_text())
    if config['application']!=34:
        raise ValueError('Wrong app')
    names = set()
    for n in range(1,N+1):
        for slot in range(1,9):
            c,s = core.plan(config,n,slot)
            if s['selectors'][0]['steps'][0]['predicate']['value'] != f'Seller-PhilTest{n}' or c['name'] in names:
                raise ValueError('Invalid mapping')
            names.add(c['name'])
    print('Validated',len(names),'unique names and seller mappings')
    if not args.apply:
        return
    lock = core.LOG.with_suffix('.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
    core.call = limited
    core.record = record
    failures = 0
    print(time.strftime('%FT%T%z'), 'Resume with serialized writes, reconciling inventory')
    while True:
        before = progress
        try:
            run(config)
            return
        except Transient as exc:
            failures = 1 if progress > before else failures + 1
            if failures >= 15:
                raise RuntimeError('15 retries without progress') from exc
            delay = max(getattr(exc,'delay',0),min(300,10*2**(failures-1)))+random.uniform(1,5)
            print('Reconcile after',exc,'in',round(delay),'s')
            time.sleep(delay)



if __name__=='__main__':
    main()
