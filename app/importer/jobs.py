"""Persistent, single-slot import jobs.

One job runs at a time across processes (Pi Zero constraint). Each job
has a JSON record and a plain-text log in data/jobs/, so status and history
survive restarts. A job left queued or running by a dead process is detected and
marked 'interrupted'; retrying simply starts a new import of the same set —
the pipeline is incremental, so completed work is skipped.
"""

from __future__ import annotations

import fcntl
import os
import threading
import traceback
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .paths import JOBS_DIR, read_json, write_json_atomic

_RUN_LOCK = threading.Lock()
LOG_MAX_BYTES = 1024 * 1024
LOG_BACKUPS = 2


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


class Job:
    def __init__(self, kind: str, set_code: str):
        stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
        self.id = f'{stamp}-{kind}-{set_code.upper()}-{uuid.uuid4().hex[:8]}'
        self.kind = kind
        self.set_code = set_code.upper()
        self.status = 'queued'
        self.created_at = _now()
        self.finished_at = None
        self.error = None
        self.summary = {}
        self._log_path = JOBS_DIR / f'{self.id}.log'
        self._record_path = JOBS_DIR / f'{self.id}.json'
        JOBS_DIR.mkdir(parents=True, exist_ok=True)
        self._lock_file = None

    # -- logging ------------------------------------------------------------

    def log(self, message: str) -> None:
        line = f'[{datetime.now().strftime("%H:%M:%S")}] {message}'
        print(line, flush=True)
        encoded = (line + '\n').encode('utf-8')
        if len(encoded) > LOG_MAX_BYTES:
            encoded = encoded[:LOG_MAX_BYTES - 32].decode('utf-8', errors='ignore').encode('utf-8')
            encoded += b'\n[log message truncated]\n'
        if self._log_path.exists() and self._log_path.stat().st_size + len(encoded) > LOG_MAX_BYTES:
            for number in range(LOG_BACKUPS, 0, -1):
                source = self._log_path if number == 1 else self._log_path.with_name(f'{self._log_path.name}.{number - 1}')
                if source.exists():
                    os.replace(source, self._log_path.with_name(f'{self._log_path.name}.{number}'))
        with open(self._log_path, 'ab') as f:
            f.write(encoded)

    # -- lifecycle ----------------------------------------------------------

    def _save(self) -> None:
        write_json_atomic(self._record_path, {
            'id': self.id,
            'kind': self.kind,
            'setCode': self.set_code,
            'status': self.status,
            'createdAt': self.created_at,
            'finishedAt': self.finished_at,
            'error': self.error,
            'summary': self.summary,
            'logFile': self._log_path.name,
        })

    def _reserve(self) -> None:
        if not _RUN_LOCK.acquire(blocking=False):
            raise RuntimeError('Another import job is already running')
        try:
            self._lock_file = open(JOBS_DIR / '.import.lock', 'a+')
            try:
                fcntl.flock(self._lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise RuntimeError('Another import job is already running')
            self.status = 'running'
            self._save()
        except BaseException:
            self._release()
            raise

    def _release(self) -> None:
        if self._lock_file is not None:
            self._lock_file.close()
            self._lock_file = None
        _RUN_LOCK.release()

    def _execute(self, work) -> None:
        try:
            self.log(f'Job {self.id} started')
            self.summary = work(self) or {}
            failures = len(self.summary.get('failedCards', [])) + len(self.summary.get('failedTokens', []))
            if failures:
                raise RuntimeError(f'{failures} card or token import(s) failed; retry the job')
            self.status = 'completed'
            self.log('Job completed')
        except Exception as e:
            self.status = 'failed'
            self.error = str(e)
            self.log(f'Job failed: {e}')
            self.log(traceback.format_exc())
        finally:
            try:
                self.finished_at = _now()
                self._save()
            finally:
                self._release()

    def run(self, work) -> None:
        """Run `work(job)` synchronously under the single-job lock."""
        self._reserve()
        self._execute(work)

    def run_in_thread(self, work) -> threading.Thread:
        self._reserve()
        thread = threading.Thread(target=self._execute, args=(work,), daemon=True)
        try:
            thread.start()
        except BaseException:
            try:
                self.status = 'failed'
                self.error = 'Could not start import thread'
                self.finished_at = _now()
                self._save()
            finally:
                self._release()
            raise
        return thread


def is_job_running() -> bool:
    if _RUN_LOCK.locked():
        return True
    lock_path = JOBS_DIR / '.import.lock'
    if not lock_path.exists():
        return False
    with open(lock_path, 'r') as lock_file:
        try:
            fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        fcntl.flock(lock_file, fcntl.LOCK_UN)
    return False


def list_jobs() -> list[dict]:
    """All job records, newest first; stale 'running' records from a previous
    process are reported as 'interrupted'."""
    records = []
    if not JOBS_DIR.exists():
        return records
    for record_path in sorted(JOBS_DIR.glob('*.json'), reverse=True):
        record = read_json(record_path)
        if not record:
            continue
        if record.get('status') in ('queued', 'running') and not is_job_running():
            record['status'] = 'interrupted'
            record['finishedAt'] = _now()
            record['error'] = 'Import interrupted; retry to resume.'
            write_json_atomic(record_path, record)
        records.append(record)
    return records


def get_job(job_id: str) -> dict | None:
    for record in list_jobs():
        if record['id'] == job_id:
            return record
    return None


def job_log_text(job_id: str) -> str:
    log_path = JOBS_DIR / f'{Path(job_id).name}.log'
    paths = [log_path.with_name(f'{log_path.name}.{n}') for n in range(LOG_BACKUPS, 0, -1)] + [log_path]
    return ''.join(path.read_text(encoding='utf-8') for path in paths if path.exists())
