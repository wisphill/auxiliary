"""Check or initialize the dedicated Sample Campaigns seller smoke session."""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

from talon_campaigns import BASE

# Historical integration ID. The application is selected by the key, not the ID.
SESSION = 'PhilTest-seller-smoke-34-01'
APP = 1


def get_key():
    key = os.getenv('TALON_INTEGRATION_KEY', '').strip()
    if not key:
        host = ''
        for line in (Path(__file__).resolve().parents[1] / 'rewards-service/.env').read_text().splitlines():
            m = re.match(r'^TALON_(BASE_URL|INTEGRATION_KEY)\s*[:=]\s*(.*)', line)
            if not m:
                continue
            value = m[2].strip().strip('"').rstrip('/')
            if m[1] == 'BASE_URL':
                host = value
            elif host == BASE:
                key = value
    if not re.fullmatch('[a-fA-F0-9]{64}', key):
        raise RuntimeError('Missing valid integration key for this deployment')
    return key


def session(key, items=None):
    body = None
    if items is not None:
        body = json.dumps({'customerSession': {'state': 'open', 'cartItems': items},
                           'responseContent': ['customerSession']}).encode()
    req = urllib.request.Request(BASE + '/v2/customer_sessions/' + SESSION,
                                 data=body, method='GET' if body is None else 'PUT',
                                 headers={'Authorization': 'ApiKey-v1 ' + key,
                                          'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=30) as response:
        result = json.load(response)
    current = result['customerSession']
    if current['applicationId'] != APP or current['integrationId'] != SESSION or current['id'] != 8:
        raise RuntimeError('Unexpected application or session. Check the integration key.')
    return current


def main():
    parser = argparse.ArgumentParser(description='Verify persisted seller IDs on session 8 in app 1')
    parser.add_argument('--apply', action='store_true', help='Restore the test cart if missing items')
    args = parser.parse_args()
    key = get_key()
    items = [{'name': 'PhilTest', 'sku': f'PHILTEST-{i}', 'quantity': 1, 'price': 1,
              'attributes': {'sellerId': f'Seller-PhilTest{i}'}} for i in range(1, 101)]
    current = session(key)
    if current['state'] != 'open' or current.get('profileId'):
        raise RuntimeError('Expected an open anonymous test session')

    def matches(cart):
        return len(cart) == len(items) and all(
            all(actual.get(k) == v for k, v in expected.items())
            for actual, expected in zip(cart, items))

    if matches(current['cartItems']):
        print('Skip PUT. Verified app 1, session 8, 100 seller IDs.')
        return
    if not args.apply or any(x['sku'] not in {i['sku'] for i in items} for x in current['cartItems']):
        raise RuntimeError('Cart differs. No changes made.')
    session(key, items)
    if not matches(session(key)['cartItems']):
        raise RuntimeError('Cart verification failed')
    print('Verified 100 seller IDs after PUT')


if __name__ == '__main__':
    try:
        main()
    except (OSError, RuntimeError, KeyError, ValueError) as exc:
        sys.exit(f'Session check failed: {exc}')
