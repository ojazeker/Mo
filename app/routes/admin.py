"""Admin routes: /api/admin/... — library and import management (Phase 4).

All routes except login/session require an authenticated admin session.
The backend only ever invokes the known import pipeline with a validated
set code; nothing here executes arbitrary input.
"""

from __future__ import annotations

import re
from functools import wraps

from flask import Blueprint, Response, jsonify, request, session

from .. import auth
from ..importer import jobs, mtgjson, set_import, state
from ..importer.extract import EXCLUDED_SET_TYPES
from ..importer.index import load_index, load_token_data
from ..importer.validate import validate_library

bp = Blueprint('admin', __name__)

SET_CODE_RE = re.compile(r'^[A-Za-z0-9]{2,8}$')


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
    if not SET_CODE_RE.match(set_code):
        return jsonify({'error': 'Invalid set code'}), 400
    if jobs.is_job_running():
        return jsonify({'error': 'Another import job is already running'}), 409
    job = jobs.Job('import-set', set_code)
    job.run_in_thread(lambda j: set_import.import_set(j, set_code))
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
