"""Command-line interface for the import pipeline.

Run from the repository root (inside momir_env):

    python3 -m app.importer.cli list-sets [--all]
    python3 -m app.importer.cli import-set SOS [--keep-raw] [--brightness 15]
    python3 -m app.importer.cli jobs
    python3 -m app.importer.cli log <job-id>
    python3 -m app.importer.cli validate
"""

from __future__ import annotations

import argparse
import sys

from . import jobs, mtgjson, set_import, state
from .extract import EXCLUDED_SET_TYPES
from .naming import safe_filename
from .paths import IMAGES_DITHERED


def cmd_list_sets(args) -> int:
    sets = mtgjson.fetch_set_list()
    installed = state.installed_sets()
    rows = [
        s for s in sets
        if s.get('type') not in EXCLUDED_SET_TYPES
        and (args.all or not s.get('isOnlineOnly'))
    ]
    rows.sort(key=lambda s: s.get('releaseDate', ''), reverse=True)
    if not args.all:
        rows = rows[:40]
    print(f'{"CODE":<6} {"RELEASED":<12} {"STATUS":<10} NAME')
    for s in rows:
        code = s.get('code', '')
        status = 'installed' if code.upper() in installed else ''
        print(f'{code:<6} {s.get("releaseDate", ""):<12} {status:<10} {s.get("name", "")}')
    return 0


def cmd_import_set(args) -> int:
    if not set_import.valid_set_code(args.set_code):
        print('Invalid set code', file=sys.stderr)
        return 1
    job = jobs.Job('import-set', args.set_code)
    try:
        job.run(lambda j: set_import.import_set(
            j, args.set_code, brightness=args.brightness, keep_raw=args.keep_raw))
    except RuntimeError as e:
        print(str(e), file=sys.stderr)
        return 1
    return 0 if job.status == 'completed' else 1


def cmd_jobs(_args) -> int:
    records = jobs.list_jobs()
    if not records:
        print('No jobs recorded.')
        return 0
    for r in records:
        line = f'{r["id"]:<40} {r["status"]:<12}'
        if r.get('error'):
            line += f'  {r["error"]}'
        elif r.get('summary'):
            s = r['summary']
            line += (f'  +{s.get("imagesAdded", 0)} img, '
                     f'+{s.get("indexEntriesAdded", 0)} idx, '
                     f'+{s.get("tokensAdded", 0)} tok, '
                     f'{len(s.get("failedCards", []))} failed')
        print(line)
    return 0


def cmd_log(args) -> int:
    text = jobs.job_log_text(args.job_id)
    if not text:
        print(f'No log found for {args.job_id}', file=sys.stderr)
        return 1
    print(text, end='')
    return 0


def cmd_validate(_args) -> int:
    """Check that every index entry has a printable dithered image."""
    from .validate import validate_library

    total, missing = validate_library()
    print(f'{total} index entries, {len(missing)} without a dithered image')
    for name in missing[:50]:
        print(f'  missing: {name}')
    if len(missing) > 50:
        print(f'  ... and {len(missing) - 50} more')
    return 1 if missing else 0


def cmd_set_admin_password(_args) -> int:
    import getpass

    from .. import auth

    password = getpass.getpass('New admin password: ')
    confirm = getpass.getpass('Repeat: ')
    if password != confirm:
        print('Passwords do not match.', file=sys.stderr)
        return 1
    auth.set_password(password)
    print('Admin password set.')
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog='python3 -m app.importer.cli',
                                     description='Mo library import pipeline')
    sub = parser.add_subparsers(dest='command', required=True)

    p = sub.add_parser('list-sets', help='List sets available on MTGJSON')
    p.add_argument('--all', action='store_true', help='Show every set, not just recent paper sets')
    p.set_defaults(func=cmd_list_sets)

    p = sub.add_parser('import-set', help='Import or update one set')
    p.add_argument('set_code', help='MTGJSON set code, e.g. SOS')
    p.add_argument('--brightness', type=int, default=15,
                   help='Extra dither brightness boost %% (default: 15)')
    p.add_argument('--keep-raw', action='store_true',
                   help='Also keep full-colour JPGs in images/ (desktop use)')
    p.set_defaults(func=cmd_import_set)

    p = sub.add_parser('jobs', help='List recorded import jobs')
    p.set_defaults(func=cmd_jobs)

    p = sub.add_parser('log', help='Print the log of a job')
    p.add_argument('job_id')
    p.set_defaults(func=cmd_log)

    p = sub.add_parser('validate', help='Check every index entry has a dithered image')
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser('set-admin-password', help='Set the Mo Admin password')
    p.set_defaults(func=cmd_set_admin_password)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == '__main__':
    sys.exit(main())
