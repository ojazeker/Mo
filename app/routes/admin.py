"""Admin routes: /api/admin/... — library and import management (Phase 4).

All routes except login/session require an authenticated admin session.
Imports use validated set codes; text printing accepts plain text only.
"""

from __future__ import annotations

import json
import subprocess
from functools import wraps

import requests
from flask import Blueprint, Response, jsonify, request, session

from .. import auth
from ..importer import jobs, mtgjson, set_import, state
from ..importer.extract import EXCLUDED_SET_TYPES
from ..importer.index import load_index, load_token_data
from ..importer.validate import validate_library
from ..printer import print_landscape_text, print_text

bp = Blueprint('admin', __name__)

def require_admin(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get('admin'):
            return jsonify({'error': 'Not authenticated'}), 401
        return f(*args, **kwargs)
    return wrapper


# ── Session ──────────────────────────────────────────────────────────────────

@bp.route('/api/admin/login', methods=['POST'])
def login():
    if not auth.is_configured():
        return jsonify({
            'error': 'No admin password set. Run: python3 -m app.importer.cli set-admin-password',
        }), 503
    data = request.get_json(silent=True) or {}
    if not auth.verify_password(data.get('password', '')):
        return jsonify({'error': 'Wrong password'}), 401
    session['admin'] = True
    return jsonify({'success': True})


@bp.route('/api/admin/logout', methods=['POST'])
def logout():
    session.pop('admin', None)
    return jsonify({'success': True})


@bp.route('/api/admin/session')
def session_info():
    return jsonify({
        'authenticated': bool(session.get('admin')),
        'passwordConfigured': auth.is_configured(),
    })


@bp.route('/api/admin/internet')
@require_admin
def internet_status():
    try:
        with requests.head(
            f'{mtgjson.MTGJSON_BASE}/SetList.json',
            headers=mtgjson.HEADERS, timeout=5,
        ) as response:
            response.raise_for_status()
    except requests.RequestException:
        return jsonify({
            'online': False,
            'message': 'Cannot reach MTGJSON from this device. Check internet access or try again later.',
        })
    return jsonify({'online': True, 'message': 'MTGJSON is reachable from this device.'})


@bp.route('/api/admin/print-text', methods=['POST'])
@require_admin
def print_plain_text():
    data = request.get_json(silent=True)
    text = data.get('text') if isinstance(data, dict) else None
    if not isinstance(text, str) or not text.strip() or len(text) > 2000:
        return jsonify({'error': 'Enter text to print (maximum 2000 characters).'}), 400
    landscape = data.get('landscape', False)
    if not isinstance(landscape, bool):
        return jsonify({'error': 'Landscape must be true or false.'}), 400
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    if any((ord(char) < 32 and char not in '\n\t') or ord(char) == 127 for char in text):
        return jsonify({'error': 'Text must not contain printer control characters.'}), 400
    try:
        if landscape:
            print_landscape_text(text.expandtabs(4))
        else:
            print_text(text.expandtabs(4))
    except ValueError as error:
        return jsonify({'error': str(error)}), 400
    except OSError:
        return jsonify({'error': 'Could not print text. Check the printer connection and power.'}), 503
    return jsonify({'success': True})


def _nmcli_fields(line):
    fields = ['']
    escaped = False
    for char in line:
        if escaped:
            fields[-1] += char
            escaped = False
        elif char == '\\':
            escaped = True
        elif char == ':':
            fields.append('')
        else:
            fields[-1] += char
    if escaped:
        fields[-1] += '\\'
    return fields


@bp.route('/api/admin/wifi/scan', methods=['POST'])
@require_admin
def scan_wifi():
    try:
        result = subprocess.run(
            ['nmcli', '-t', '--escape', 'yes', '-f', 'SSID,SECURITY,SIGNAL',
             'device', 'wifi', 'list', 'ifname', 'wlan0', '--rescan', 'yes'],
            capture_output=True, text=True, timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return jsonify({'error': 'Could not scan for Wi-Fi networks. Enter the network name manually.'}), 503
    if result.returncode:
        return jsonify({'error': 'Wi-Fi scanning failed or is unavailable in hotspot mode. Enter the network name manually.'}), 503
    networks = {}
    for line in result.stdout.splitlines():
        fields = _nmcli_fields(line)
        if len(fields) != 3:
            continue
        ssid = fields[0]
        if not ssid:
            continue
        security = fields[1]
        if ssid not in networks:
            networks[ssid] = {'ssid': ssid, 'security': security}
    return jsonify({'networks': list(networks.values())})


@bp.route('/api/admin/wifi', methods=['POST'])
@require_admin
def save_wifi():
    if not request.is_json:
        return jsonify({'error': 'Expected JSON Wi-Fi settings.'}), 400
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or set(data) != {'ssid', 'security', 'password'}:
        return jsonify({'error': 'Invalid Wi-Fi settings.'}), 400
    try:
        result = subprocess.run(
            ['sudo', '-n', '/usr/local/libexec/mo-wifi-setup'],
            input=json.dumps(data), capture_output=True, text=True, timeout=20,
        )
    except (OSError, subprocess.SubprocessError):
        return jsonify({'error': 'Wi-Fi setup is unavailable. Install the Pi service setup first.'}), 503
    if result.returncode == 2:
        return jsonify({'error': result.stderr.strip() or 'Invalid Wi-Fi settings.'}), 400
    if result.returncode:
        return jsonify({'error': 'Could not save Wi-Fi settings. Check the Pi service setup.'}), 503
    return jsonify({'success': True})


# ── Library overview ─────────────────────────────────────────────────────────

@bp.route('/api/admin/overview')
@require_admin
def overview():
    index = load_index()
    by_type: dict[str, int] = {}
    for entry in index:
        slug = entry.get('card_type', 'creature')
        by_type[slug] = by_type.get(slug, 0) + 1
    return jsonify({
        'totalCards': len(index),
        'cardsByType': by_type,
        'totalTokens': len(load_token_data()),
        'installedSets': state.installed_sets(),
        'jobRunning': jobs.is_job_running(),
    })


@bp.route('/api/admin/validate', methods=['POST'])
@require_admin
def validate():
    total, missing = validate_library()
    return jsonify({
        'totalEntries': total,
        'missingImages': len(missing),
        'sample': missing[:25],
    })


# ── Sets ─────────────────────────────────────────────────────────────────────

@bp.route('/api/admin/sets')
@require_admin
def list_sets():
    try:
        sets = mtgjson.fetch_set_list()
    except Exception as e:
        return jsonify({'error': f'Could not load set list: {e}'}), 502
    installed = state.installed_sets()
    result = []
    for s in sorted(sets, key=lambda s: s.get('releaseDate', ''), reverse=True):
        if s.get('type') in EXCLUDED_SET_TYPES or s.get('isOnlineOnly'):
            continue
        code = (s.get('code') or '').upper()
        entry = {
            'code': code,
            'name': s.get('name', ''),
            'releaseDate': s.get('releaseDate', ''),
            'type': s.get('type', ''),
            'totalSetSize': s.get('totalSetSize', 0),
            'installed': code in installed,
        }
        if code in installed:
            entry['importedAt'] = installed[code].get('importedAt', '')
        result.append(entry)
    return jsonify({'sets': result})


# ── Import jobs ──────────────────────────────────────────────────────────────

@bp.route('/api/admin/import/<set_code>', methods=['POST'])
@require_admin
def start_import(set_code):
    if not set_import.valid_set_code(set_code):
        return jsonify({'error': 'Invalid set code'}), 400
    if jobs.is_job_running():
        return jsonify({'error': 'Another import job is already running'}), 409
    job = jobs.Job('import-set', set_code)
    try:
        job.run_in_thread(lambda j: set_import.import_set(j, set_code))
    except RuntimeError as e:
        return jsonify({'error': str(e)}), 409
    return jsonify({'success': True, 'jobId': job.id})


@bp.route('/api/admin/jobs')
@require_admin
def list_jobs():
    return jsonify({'jobs': jobs.list_jobs(), 'jobRunning': jobs.is_job_running()})


@bp.route('/api/admin/jobs/<job_id>')
@require_admin
def job_detail(job_id):
    record = jobs.get_job(job_id)
    if record is None:
        return jsonify({'error': 'Job not found'}), 404
    return jsonify(record)


@bp.route('/api/admin/jobs/<job_id>/log')
@require_admin
def job_log(job_id):
    return Response(jobs.job_log_text(job_id), mimetype='text/plain')
