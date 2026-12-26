"""Run selected independent fixtures sequentially, reporting partial failures."""
import argparse
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('steps', nargs='+', choices=['sellers', 'emma', 'welcome'])
    parser.add_argument('--skip', action='append', default=[], choices=['sellers', 'emma', 'welcome'])
    parser.add_argument('--apps', nargs='+', type=int, default=[34])
    parser.add_argument('--batch', default='default')
    parser.add_argument('--seller-count', type=int, default=100, help='Total PhilTest IDs starting at 1')
    parser.add_argument('--export-sellers', type=Path, help='Write offline CSV only')
    parser.add_argument('--include-receipt', type=int, help='Local import ID for offline merge')
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    if args.export_sellers and (args.apply or args.steps != ['sellers'] or args.skip):
        parser.error('Offline export requires only the sellers step without --apply or --skip')
    if args.include_receipt is not None and not args.export_sellers:
        parser.error('--include-receipt requires --export-sellers')
    failed = []
    for step in dict.fromkeys(args.steps):
        if step in args.skip:
            print('Skipped', step, flush=True)
            continue
        if step == 'sellers':
            command = ['talon_sellers.py', '--prefix', 'Seller-PhilTest', '--padding', '0',
                       '--start', '1', '--count', str(args.seller_count), '--apps', *map(str, args.apps)]
            if args.export_sellers:
                command.extend(['--export', str(args.export_sellers.resolve())])
                if args.include_receipt is not None:
                    command.extend(['--include-receipt', str(args.include_receipt)])
        else:
            command = ['talon_campaigns.py', 'template', step, '--batch', args.batch]
        if args.apply:
            command.append('--apply')
        print('Running', step, flush=True)
        result = subprocess.run([sys.executable, '-B', *command], cwd=Path(__file__).parent)
        if result.returncode:
            failed.append(step)
    if failed:
        sys.exit('Failed steps: ' + ', '.join(failed))


if __name__ == '__main__':
    main()
