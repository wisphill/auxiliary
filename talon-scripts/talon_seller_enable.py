"""Enable the first 1,250 PhilTest sellers in Test. No Integration API requests."""
import argparse
import fcntl
import json
import random
import time

import yaml
from talon_seller_fill import core, limited, receipts, Transient

JOURNAL = core.LOG.with_name('philtest-enabled-34.jsonl')


def targets():
    config = yaml.safe_load(core.CONFIG.read_text())
    if config['application'] != 34:
        raise RuntimeError('Unexpected application')
    saved = receipts()
    result = {}
    for seller in range(1, 1251):
        for slot in range(1, 9):
            campaign, _ = core.plan(config, seller, slot)
            row = saved[campaign['name']]
            cid = row['campaign']
            if (row['spec'] != campaign['description'] or not row['ruleset']
                    or cid in result or row['source'] != 51):
                raise RuntimeError('Invalid receipt for '+campaign['name'])
            result[cid] = dict(campaign, activeRulesetId=row['ruleset'])
    return result


def check(current, cid, expected):
    if (current['id'] != cid or current['applicationId'] != 34
            or current['state'] not in ('disabled', 'enabled')
            or set(current['tags']) != set(expected['tags'])
            or any(current.get(k) != v for k,v in expected.items() if k not in ('state','tags'))
            or any(current.get(k) for k in ('startTime','endTime','attributes','campaignGroups',
                                           'linkedStoreIds','reevaluateOnReturn','valueMapsIds'))):
        raise RuntimeError(f'Campaign {cid} changed, stopping')
    return current['state'] == 'enabled' and current.get('frontendState') == 'running'


def enable(cid, expected):
    path = f'{core.BASE}/{cid}'
    for attempt in range(10):
        try:
            current = limited('GET', path)
            if check(current, cid, expected):
                return 'existing'
            if current['state'] != 'disabled':
                raise RuntimeError(f'Unexpected frontend state for {cid}')
            limited('PUT', path, dict(expected, state='enabled'))
            if not check(limited('GET', path), cid, expected):
                raise RuntimeError(f'Not running after update {cid}')
            return 'enabled'
        except Transient as exc:
            if attempt == 9:
                raise
            delay = max(getattr(exc, 'delay', 0), min(120, 2**attempt)) + random.random()
            print('Read again before retry', cid, exc, round(delay), flush=True)
            time.sleep(delay)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    batch = targets()
    print('Target', len(batch), 'campaigns in app 34', flush=True)
    if not args.apply:
        return
    with core.LOG.with_suffix('.lock').open('a') as lock:
        # Wait for the creation job to finish its inventory check.
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not core.LOG.with_name('philtest-fill.log').read_text().strip().endswith('COMPLETE 15352 disabled campaigns verified'):
            raise RuntimeError('Initial inventory not confirmed')
        with JOURNAL.open('a') as out:
            for i, (cid, spec) in enumerate(batch.items(), 1):
                status = enable(cid, spec)
                print(json.dumps(dict(id=cid, name=spec['name'], ruleset=spec['activeRulesetId'],
                                      status=status, timestamp=time.time())), file=out, flush=True)
                print(time.strftime('%FT%T%z'), i, 'of', len(batch), cid, spec['name'], status, 'running', flush=True)
        core.call = limited
        verified = set()
        for item in core.pages(core.BASE):
            cid = item['id']
            if cid in batch and check(item, cid, batch[cid]):
                verified.add(cid)
        if verified != set(batch):
            raise RuntimeError(f'Final verification: only {len(verified)} running')
        print('COMPLETE', len(verified), 'running', flush=True)


if __name__ == '__main__':
    main()
