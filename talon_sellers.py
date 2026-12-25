"""Merge seller IDs into CartItem.sellerId using the Management API."""
import argparse
import csv
import io
import re
import json
import os
from pathlib import Path
import sys
import time
import uuid

from talon_campaigns import APP, request

FIELDS = ('entity', 'name', 'title', 'type', 'description', 'editable',
          'restrictedBySuggestions', 'subscribedApplicationsIds',
          'subscribedCatalogsIds', 'allowedSubscriptions', 'hasAllowedList')


def find_attribute():
    matches = []
    offset = 0
    while True:
        page = request('GET', f'/v1/attributes?pageSize=100&skip={offset}')
        rows = page['data']
        matches.extend(x for x in rows if x['name'] == 'sellerId'
                       and x['entity'].lower() == 'cartitem')
        offset += len(rows)
        if offset >= page['totalResultSize']:
            break
        if not rows:
            raise RuntimeError('Incomplete attribute list')
        time.sleep(.4)
    if len(matches) != 1:
        raise RuntimeError(f'Expected one CartItem.sellerId, found {len(matches)}')
    return matches[0]['id']


def csv_bytes(values):
    stream = io.StringIO(newline='')
    writer = csv.writer(stream)
    writer.writerow(['item'])
    writer.writerows([v] for v in values)
    return stream.getvalue().encode()


def export_plan(target, ids, receipt_id, scope):
    """Offline only. A receipt records submitted values, not current membership."""
    original = []
    if receipt_id is not None:
        receipt = Path.home() / '.config/talon-loadtest/allowed-list-56.json'
        record = json.loads(receipt.read_text())
        if record['id'] != receipt_id or set(record['apps']) != scope:
            raise RuntimeError('Import receipt or application scope mismatch')
        original = record['values']
        if not isinstance(original, list) or not all(isinstance(v, str) and v for v in original):
            raise ValueError('Invalid receipt values')
    values = list(dict.fromkeys(original + ids))
    if len(values) > 500000:
        raise ValueError('Merged list exceeds 500000 values')
    data = csv_bytes(values)
    if target.exists() and target.read_bytes() == data:
        print('Skip unchanged CSV', target)
    else:
        temp = target.with_name(f'.{target.name}.{uuid.uuid4().hex}.tmp')
        try:
            temp.write_bytes(data)
            temp.replace(target)
        finally:
            temp.unlink(missing_ok=True)
    print(f'Offline plan: requested={len(ids)} existing={len(set(original) & set(ids))} '
          f'new={len(values)-len(set(original))} total={len(values)}')


def upload(path, values):
    boundary = uuid.uuid4().hex
    head = (f'--{boundary}\r\nContent-Disposition: form-data; name="upFile"; '
            'filename="sellers.csv"\r\nContent-Type: text/csv\r\n\r\n')
    data = head.encode() + csv_bytes(values) + f'\r\n--{boundary}--\r\n'.encode()
    return request('POST', path + '/allowed_list/import', data,
                   'multipart/form-data; boundary=' + boundary)


def merge(attr, ids, apply, scope):
    if (attr['name'] != 'sellerId' or attr['entity'].lower() != 'cartitem'
            or attr['type'].lower() != 'string'):
        raise RuntimeError('Wrong attribute')
    apps = set(attr.get('subscribedApplicationsIds') or [])
    directory = Path.home() / '.config/talon-loadtest'
    log = directory / f"allowed-list-{attr['id']}.json"
    if attr.get('hasAllowedList') and log.is_file():
        record = json.loads(log.read_text())
        if (apps == set(record['apps']) and set(ids).issubset(record['values'])):
            print('Skip previously submitted IDs based on local import receipt',
                  record['id'], 'count', len(ids), 'apps', sorted(apps),
                  '(remote membership not exposed)')
            return
    if attr.get('hasAllowedList') or not isinstance(attr.get('suggestions'), list):
        if set(ids).issubset(attr.get('suggestions') or []):
            print('Skip existing', len(ids))
            return
        raise RuntimeError('Cannot verify the complete inline sellerId picklist')
    old = attr['suggestions']
    added = [s for s in dict.fromkeys(ids) if s not in old]
    print('Applications', sorted(apps), 'Skip', [s for s in ids if s in old], 'Add', added)
    if not added or not apply:
        return
    if APP not in apps or apps != scope:
        raise RuntimeError('Check shared application scope before writing')
    bulk = len(old) + len(added) > 50
    if len(old) + len(added) > 500000:
        raise RuntimeError('Merged list exceeds 500000 values')
    path = f"/v1/attributes/{attr['id']}"
    payload = {k: attr[k] for k in FIELDS if k in attr}
    payload['suggestions'] = old + added
    backup = Path.home() / '.config/talon-loadtest' / f'seller-{uuid.uuid4().hex}.json'
    backup.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with backup.open('x') as out:
        json.dump({'original': attr, 'planned': added}, out)
    print('Snapshot', backup)
    time.sleep(.4)
    if request('GET', path) != attr:
        raise RuntimeError('Attribute changed before update. Re-run preview.')
    if bulk:
        receipt = upload(path, payload['suggestions'])
        if isinstance(receipt, dict):
            print('Import ID', receipt.get('id'))
            if receipt.get('id'):
                temp = backup.with_suffix('.tmp')
                temp.write_text(json.dumps({'id': receipt['id'], 'values': payload['suggestions'],
                                            'apps': sorted(apps)}))
                temp.replace(log)
    else:
        request('PUT', path, payload)
    time.sleep(.4)
    result = request('GET', path)
    if (bulk and result.get('hasAllowedList') and isinstance(receipt, dict)
            and receipt.get('id') and result.get('suggestions') == old
            and all(result.get(k) == attr.get(k) for k in FIELDS if k != 'hasAllowedList')):
        print('Import accepted. Membership unavailable via attribute GET.')
        return
    if (set(result.get('suggestions') or []) != set(payload['suggestions'])
            or any(result.get(k) != attr.get(k) for k in FIELDS
                   if not (bulk and k == 'hasAllowedList'))):
        raise RuntimeError('Verification failed. Inspect the snapshot before retrying.')
    print('Verified additions', len(added))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--prefix', default='SL')
    parser.add_argument('--padding', type=int, default=4)
    parser.add_argument('--export', type=Path, help='Offline candidate CSV only, never upload directly')
    parser.add_argument('--include-receipt', type=int, help='Include previously submitted attribute 56 values in offline CSV')
    parser.add_argument('--start', type=int, default=1000)
    parser.add_argument('--count', type=int, default=10)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--apps', nargs='+', type=int, default=[APP],
                        help='Exact authorized application IDs including 34')
    args = parser.parse_args()
    if (args.start < 0 or not 1 <= args.count <= 500000 or not 0 <= args.padding <= 16
            or not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]*', args.prefix)):
        parser.error('Invalid range, padding or prefix')
    ids = [args.prefix + str(i).zfill(args.padding) for i in range(args.start, args.start + args.count)]
    if args.include_receipt is not None and not args.export:
        parser.error('--include-receipt requires --export')
    if args.export:
        if args.apply:
            parser.error('--export is offline only')
        export_plan(args.export, ids, args.include_receipt, set(args.apps))
        return
    keyfile = Path.home() / '.config/talon-loadtest/attributes-key'
    key = os.getenv('TALON_ATTRIBUTES_API_KEY') or (keyfile.read_text() if keyfile.exists() else '')
    if key.strip():
        os.environ['TALON_MANAGEMENT_API_KEY'] = key.strip()
    aid = find_attribute()
    merge(request('GET', f'/v1/attributes/{aid}'), ids, args.apply, set(args.apps))


if __name__ == '__main__':
    os.umask(0o077)
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError, TypeError) as exc:
        sys.exit(f'Seller setup stopped: {exc}')
