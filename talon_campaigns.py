import argparse
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.request
import hashlib
import re
from pathlib import Path

BASE = 'https://ezrx.asia-southeast1.talon.one'
APP = 34


class ApiError(RuntimeError):
    def __init__(self, code, method, path):
        self.code = code
        super().__init__(f'HTTP {code}: {method} {path}')


def request(method, path, body=None, content_type='application/json'):
    template = path.endswith('/create_campaign_from_template')
    env = 'TALON_TEMPLATE_API_KEY' if template else 'TALON_MANAGEMENT_API_KEY'
    file = Path.home() / '.config/talon-loadtest' / ('template-key' if template else 'management-key')
    key = os.environ.get(env, '').strip()
    if not key and file.exists():
        key = file.read_text().strip()
    if not key:
        raise RuntimeError(f'Set {env} or configure {file}')
    data = body if isinstance(body, bytes) or body is None else json.dumps(body).encode()
    req = urllib.request.Request(BASE + path, data=data, method=method, headers={
        'Authorization': 'ManagementKey-v1 ' + key, 'Accept': 'application/json',
        'Content-Type': content_type})
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            raw = response.read()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as exc:
        raise ApiError(exc.code, method, path) from None


def slots(path, args, count, prefix, spec):
    if not re.fullmatch(r'[a-zA-Z0-9_-]{1,40}', args.batch):
        raise ValueError('Invalid batch name')
    token = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:12]
    existing = set()
    if args.command == 'copy' or args.apply:
        offset = 0
        while True:
            page = request('GET', f'{path}?pageSize=100&skip={offset}')
            existing.update(x['name'] for x in page['data'])
            offset += len(page['data'])
            if offset >= page['totalResultSize']:
                break
            if not page['data']:
                raise RuntimeError('Incomplete campaign listing')
            time.sleep(.4)
    for i in range(1, count + 1):
        name = f'LOADTEST-{prefix}-{args.batch}-{token}-{i:04d}'
        if name in existing:
            print('Skip existing', name)
            continue
        yield name


def from_yaml(args, path):
    import yaml
    try:
        config = yaml.safe_load(args.config.read_text(encoding='utf-8'))
        if config['application_id'] != APP:
            raise ValueError('Only Test (34) is supported')
        preset = config['campaigns'][args.preset]
        count = preset['count'] if args.count is None else args.count
        tid = preset['template_id']
        if type(count) is not int or not 1 <= count <= 100 or type(tid) is not int or tid <= 0:
            raise ValueError('Expected positive template_id and count 1..100')
        times = preset.get('times', {})
        parsed = {}
        for key, value in times.items():
            parsed[key] = dt.datetime.fromisoformat(str(value).replace('Z', '+00:00'))
            if not parsed[key].tzinfo:
                raise ValueError('Use timestamps with timezone')
        if tid == 5 and parsed['onboard_start'] >= parsed['onboard_end']:
            raise ValueError('onboard_start must precede onboard_end')
        prefix = preset['prefix']
    except (yaml.YAMLError, KeyError, TypeError, ValueError, AttributeError, OSError) as exc:
        raise RuntimeError(f'Invalid YAML preset {args.preset}: {exc}') from exc
    for name in slots(path, args, count, prefix, [args.preset, tid, times]):
        body = {'name': name, 'templateId': tid, 'templateParamValues': [
            {'name': k, 'type': 'templateParameter', 'valueType': 'time',
             'expression': ['parseTime', v.isoformat()]} for k, v in parsed.items()]}
        print(json.dumps(body), flush=True)
        if not args.apply:
            continue
        result = request('POST', f'/v1/applications/{APP}/create_campaign_from_template', body)
        item = result['campaign']
        cid = item['id']
        if (type(cid) is not int or item['name'] != name or item['applicationId'] != APP
                or item.get('templateId') != tid or item['state'] != 'disabled'):
            raise RuntimeError(f'Unexpected campaign response. Check {name} in Test')
        print(f'Created disabled campaign {cid}', flush=True)
        try:
            ruleset = result['ruleset']
            if not ruleset.get('rules'):
                raise RuntimeError('No rules returned')
            print(f"Ruleset {ruleset['id']}: {len(ruleset['rules'])} rules")
        finally:
            if args.cleanup:
                request('DELETE', f'{path}/{cid}')
                try:
                    request('GET', f'{path}/{cid}')
                except RuntimeError as exc:
                    if not str(exc).startswith('HTTP 404:'):
                        raise
                    print(f'Deleted and verified campaign {cid}')
                else:
                    raise RuntimeError(f'Campaign {cid} still exists')
        time.sleep(0.4)


def main():
    parser = argparse.ArgumentParser(description='Copy a campaign in the Test sandbox (application 34).')
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('list')
    template = sub.add_parser('template', help='Preview a YAML preset or create disabled campaigns')
    template.add_argument('preset')
    template.add_argument('--config', type=Path, default=Path(__file__).with_suffix('.yaml'))
    template.add_argument('--count', type=int)
    template.add_argument('--apply', action='store_true')
    template.add_argument('--cleanup', action='store_true')
    copy = sub.add_parser('copy')
    copy.add_argument('source_id', type=int)
    for command in (template, copy):
        command.add_argument('--batch', default='default', help='Reuse this name to resume')
    copy.add_argument('--count', type=int, default=1)
    copy.add_argument('--cleanup', action='store_true', help='Delete each newly created copy after verifying its ID')
    args = parser.parse_args()
    path = f'/v1/applications/{APP}/campaigns'
    if args.command == 'template':
        return from_yaml(args, path)
    if args.command == 'list':
        print(json.dumps(request('GET', path + '?pageSize=100'), indent=2, ensure_ascii=False))
        return
    if not 1 <= args.count <= 100:
        parser.error('--count must be between 1 and 100')
    for name in slots(path, args, args.count, f'copy-{args.source_id}', args.source_id):
        print(f'Creating copy: {name}', flush=True)
        result = request('POST', f'{path}/{args.source_id}/copy', {'applicationIds': [APP], 'name': name})
        print(json.dumps(result, ensure_ascii=False), flush=True)
        items = result.get('data', []) if isinstance(result, dict) else []
        matches = [x for x in items if x.get('name') == name and x.get('applicationId') == APP and isinstance(x.get('id'), int)]
        if len(matches) != 1:
            raise RuntimeError('Unexpected copy response; inspect output and clean up manually if necessary')
        campaign_id = matches[0]['id']
        print(f'Created campaign {campaign_id}: {name}', flush=True)
        if args.cleanup:
            request('DELETE', f'{path}/{campaign_id}')
            try:
                request('GET', f'{path}/{campaign_id}')
            except RuntimeError as exc:
                if 'HTTP 404:' not in str(exc):
                    raise
                print(f'Deleted and verified campaign {campaign_id}', flush=True)
            else:
                raise RuntimeError(f'Campaign {campaign_id} still exists after deletion')
        time.sleep(0.4)


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, OSError, ValueError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        sys.exit(1)


