"""Seller-specific pilot in Test. Preview by default, --apply leaves campaigns disabled."""
import argparse
import fcntl
import re
import json
import random
import sys
import time
from pathlib import Path

import yaml
from talon_campaigns import request

BASE = '/v1/applications/34/campaigns'
CONFIG = Path(__file__).with_suffix('.yaml')
LOG = Path.home() / '.config/talon-loadtest/seller-campaigns-34.jsonl'


last = {}


def call(method, path, body=None):
    # Sequential requests. Limit each endpoint across campaign IDs.
    endpoint = (method, re.sub(r'/[0-9]+', '/:id', path.split('?')[0]))
    time.sleep(max(0, last.get(endpoint, 0) + .40 - time.monotonic()))
    last[endpoint] = time.monotonic()
    return request(method, path, body)


def pages(path):
    offset = 0
    while True:
        page = call('GET', f'{path}?pageSize=100&skip={offset}')
        yield from page['data']
        offset += len(page['data'])
        if offset >= page['totalResultSize']:
            return
        if not page['data']:
            raise RuntimeError('Incomplete page')


def plan(config, n, slot=1):
    seller = f'Seller-PhilTest{n}'
    tier = config['tiers'][(n + slot - 2) % len(config['tiers'])]
    rng = random.Random(f"{config['seed']}:{seller}")
    if slot > 1:
        rng = random.Random(f"{config['seed']}:{seller}:slot{slot}")
    pct = rng.randint(*tier['percent'])
    low, high = tier['minimum']
    minimum = rng.randrange(low, high + 1, 10)
    if not (0 < pct <= 100 and minimum > 0):
        raise ValueError('Invalid discount or minimum')
    title = f'{seller} {pct}% off at {minimum}'
    campaign = dict(name=f'PhilTest-Seller-{n:04d}', description=title, state='disabled',
                    tags=['PhilTest', 'seller-pilot', tier['name']], limits=[], features=[])
    if slot > 1:
        campaign['name'] += f'-C{slot:02d}'
        campaign['tags'].append(f'PhilTest-C{slot:02d}')
    predicate = dict(type='checkAttribute', operator='equals',
                     attribute='$Item.Attributes.sellerId', value=seller)
    selector = dict(name='SellerItems', type='selector', source='$Session.CartItems',
                    steps=[dict(type='filter', predicate=predicate)])
    price = '$Bindings.SellerItems.Price'
    gate = dict(type='checkAttribute', operator='greaterThanOrEqual',
                attribute=price, value=minimum)
    discount = dict(type='awardDiscount', name=title, partial=False,
                    value='{{' + price + f' * {pct}%' + '}}',
                    target=dict(type='selector', name='SellerItems', prorated=True))
    rule = dict(title=title, blocks=[gate, discount])
    return campaign, dict(promotionRules=[rule], selectors=[selector])


def clean(value):
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items() if k not in ('id', 'tags')}
    if isinstance(value, list):
        return [clean(x) for x in value]
    return value


def record(item, rid=None):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open('a') as f:
        print(json.dumps(dict(app=34, name=item['name'], campaign=item['id'],
                              ruleset=rid, source=51, spec=item['description'])), file=f)


def deploy(campaign, spec, existing):
    name = campaign['name']
    matches = [c for c in existing if c['name'] == name]
    if len(matches) > 1:
        raise RuntimeError('Duplicate campaign name')
    item = matches[0] if matches else call('POST', BASE, campaign)
    cid = item['id']
    print('Existing' if matches else 'Created', cid, flush=True)
    path = f'{BASE}/{cid}'
    def check(current):
        if current['id'] != cid:
            raise RuntimeError('Wrong campaign ID')
        if (current['applicationId'] != 34 or current['id'] != cid or
                any(current.get(k) != campaign[k] for k in ('state','name','description')) or
                set(current['tags']) != set(campaign['tags'])):
            raise RuntimeError(f'Campaign conflict {cid}')
        return current
    def read():
        return check(call('GET', path))
    item = read() if matches else check(item)
    rules = path.replace('/v1/', '/v2/') + '/rulesets'
    rid = item.get('activeRulesetId')
    revisions = []
    if not rid:
        record(item)
        revisions = list(pages(path + '/rulesets')) if matches else []
        if len(revisions) > 1:
            raise RuntimeError('Ambiguous ruleset history')
        rid = revisions[0]['id'] if revisions else call('POST', rules, spec)['id']
        print('Ruleset', rid, flush=True)
    def verify():
        actual = call('GET', f'{rules}/{rid}')
        if (actual['campaignId'] != cid or actual.get('strikethroughRules') or
                any(clean(actual.get(k)) != v for k,v in spec.items())):
            raise RuntimeError(f'Unexpected ruleset {rid}')
    if not item.get('activeRulesetId'):
        if revisions:
            verify()
        if matches and read().get('activeRulesetId'):
            raise RuntimeError('Campaign changed')
        call('PUT', path, dict(campaign, activeRulesetId=rid))
    if read().get('activeRulesetId') != rid:
        raise RuntimeError('Ruleset not linked')
    verify()
    record(item, rid)
    print('Verified disabled', cid, rid, flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--count', type=int, default=3)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    config = yaml.safe_load(CONFIG.read_text())
    if config['application'] != 34 or not 1 <= args.count <= 6000:
        parser.error('Test 34 only, count 1..6000')
    if args.apply:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        lock = LOG.with_suffix('.lock').open('a')
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    existing = list(pages(BASE)) if args.apply else []
    verified = {}
    if args.apply and LOG.exists():
        for line in LOG.read_text().splitlines():
            row = json.loads(line)
            if row['app'] == 34 and row.get('ruleset'):
                verified[row['name']] = row
    created = 0
    started = time.monotonic()
    for n in range(1, args.count+1):
        campaign, spec = plan(config, n)
        print(campaign['name'], campaign['description'], flush=True)
        if args.apply:
            prior = verified.get(campaign['name'])
            matches = [x for x in existing if x['name'] == campaign['name']]
            if (prior and len(matches) == 1 and matches[0]['id'] == prior['campaign']
                    and matches[0].get('activeRulesetId') == prior['ruleset']
                    and matches[0]['state'] == 'disabled'
                    and matches[0].get('description') == prior['spec'] == campaign['description']
                    and set(matches[0]['tags']) == set(campaign['tags'])):
                print('Skip verified', n, prior['campaign'], prior['ruleset'])
                continue
            deploy(campaign, spec, existing)
            created += int(not any(x['name'] == campaign['name'] for x in existing))
            print(time.strftime('%FT%T%z'), 'verified', n, 'of', args.count,
                  'new', created, 'seconds', round(time.monotonic()-started), flush=True)
    if args.apply:
        names = [x['name'] for x in pages(BASE) if x['state']=='disabled' and x.get('activeRulesetId')]
        if any(names.count(plan(config,n)[0]['name']) != 1 for n in range(1, args.count+1)):
            raise RuntimeError('Final inventory mismatch')
        print('COMPLETE', args.count, 'disabled campaigns verified', flush=True)


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, ValueError, KeyError, OSError) as exc:
        sys.exit(str(exc))

