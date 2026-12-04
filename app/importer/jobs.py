"""Persistent, single-slot import jobs.

One job runs at a time (Pi Zero constraint and plan requirement). Each job
has a JSON record and a plain-text log in data/jobs/, so status and history
survive restarts. A job left 'running' by a dead process is detected and
marked 'interrupted'; retrying simply starts a new import of the same set —
the pipeline is incremental, so completed work is skipped.
"""

from __future__ import annotations

import threading
import traceback
from datetime import datetime, timezone
from pathlib import Path

from .paths import JOBS_DIR, read_json, write_json_atomic

_RUN_LOCK = threading.Lock()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


class Job:
    def __init__(self, kind: str, set_code: str):
        stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
        self.id = f'{stamp}-{kind}-{set_code.upper()}'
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
        self._save()

    # -- logging ------------------------------------------------------------

    def log(self, message: str) -> None:
        line = f'[{datetime.now().strftime("%H:%M:%S")}] {message}'
        print(line, flush=True)
        with open(self._log_path, 'a', encoding='utf-8') as f:
            f.write(line + '\n')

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

    def run(self, work) -> None:
        """Run `work(job)` synchronously under the single-job lock."""
        if not _RUN_LOCK.acquire(blocking=False):
            raise RuntimeError('Another import job is already running')
        try:
            self.status = 'running'
            self._save()
            self.log(f'Job {self.id} started')
            self.summary = work(self) or {}
            self.status = 'completed'
            self.log('Job completed')
        except Exception as e:
            self.status = 'failed'
            self.error = str(e)
            self.log(f'Job failed: {e}')
            self.log(traceback.format_exc())
        finally:
            self.finished_at = _now()
            self._save()
            _RUN_LOCK.release()

    def run_in_thread(self, work) -> threading.Thread:
        thread = threading.Thread(target=self.run, args=(work,), daemon=True)
        thread.start()
        return thread


def is_job_running() -> bool:
    return _RUN_LOCK.locked()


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
        if record.get('status') == 'running' and not is_job_running():
            record['status'] = 'interrupted'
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
    return log_path.read_text(encoding='utf-8') if log_path.exists() else ''
