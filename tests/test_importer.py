"""Unit tests for the import pipeline (no network access required).

Run with:  python3 -m unittest discover tests
"""

import json
import fcntl
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

from app.importer import index as index_mod
from app.importer import jobs as jobs_mod
from app.importer import dither
from app.importer import set_import, state
from app.importer.extract import (
    card_type_slug,
    entry_dedupe_key,
    extract_set_cards,
    index_entry,
    is_importable_card,
)
from app.importer.naming import normalize_name, safe_filename


class NamingTests(unittest.TestCase):
    def test_safe_filename_strips_slash_and_quotes(self):
        self.assertEqual(safe_filename('Yawgmoth\'s "Will" / Won\'t'), 'Yawgmoths Will  Wont')

    def test_normalize_lowercases_and_trims(self):
        self.assertEqual(normalize_name("  Ball Lightning "), 'ball lightning')
        # Must match the app's normalize_card_name_for_image behaviour
        self.assertEqual(normalize_name("Lim-Dûl's Vault"), "lim-dûls vault")


class ExtractTests(unittest.TestCase):
    def test_type_priority_matches_desktop_scripts(self):
        self.assertEqual(card_type_slug('Artifact Creature — Golem'), 'creature')
        self.assertEqual(card_type_slug('Legendary Planeswalker — Jace'), 'planeswalker')
        self.assertEqual(card_type_slug('Artifact Land'), 'land')
        self.assertEqual(card_type_slug('Artifact — Equipment'), 'artifact')
        self.assertEqual(card_type_slug('Instant'), 'instant')
        self.assertIsNone(card_type_slug('Conspiracy'))

    def test_import_filters(self):
        base = {'name': 'Test', 'type': 'Creature', 'availability': ['paper']}
        self.assertTrue(is_importable_card(base))
        self.assertFalse(is_importable_card({**base, 'name': 'A-Test'}))
        self.assertFalse(is_importable_card({**base, 'isFunny': True}))
        self.assertFalse(is_importable_card({**base, 'availability': ['arena']}))
        self.assertFalse(is_importable_card({**base, 'layout': 'meld'}))

    def test_extract_dedupes_by_name_and_type(self):
        payload = {'data': {'cards': [
            {'name': 'Opt', 'type': 'Instant', 'manaValue': 1.0,
             'identifiers': {'scryfallOracleId': 'abc'}, 'availability': ['paper']},
            {'name': 'Opt', 'type': 'Instant', 'manaValue': 1.0,
             'identifiers': {'scryfallOracleId': 'abc'}, 'availability': ['paper']},
            {'name': 'Gob', 'type': 'Creature — Goblin', 'manaValue': 2.0,
             'availability': ['paper', 'arena']},
        ]}}
        cards = extract_set_cards(payload)
        self.assertEqual(len(cards), 2)
        self.assertEqual(cards[0]['oracle_id'], 'abc')
        self.assertEqual(cards[0]['image_cmc'], 1)
        self.assertEqual(cards[1]['card_type'], 'creature')

    def test_index_entry_fields_are_stable(self):
        entry = index_entry({'name': 'Opt', 'type': 'Instant', 'manaValue': 1.0,
                             'text': 'Scry 1.', 'manaCost': '{U}'})
        self.assertEqual(
            set(entry),
            {'name', 'manaValue', 'text', 'type', 'card_type', 'manaCost', 'power', 'toughness'},
        )
        self.assertEqual(entry['card_type'], 'instant')
        self.assertEqual(entry['power'], '?')


class IndexMergeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.index_path = Path(self.tmp.name) / 'card_text_index.json'
        self.token_path = Path(self.tmp.name) / 'token_data.json'
        self.patches = [
            mock.patch.object(index_mod, 'INDEX_PATH', self.index_path),
            mock.patch.object(index_mod, 'TOKEN_DATA_PATH', self.token_path),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def _entry(self, name, text='x'):
        return index_entry({'name': name, 'type': 'Instant', 'manaValue': 1.0, 'text': text})

    def test_merge_appends_without_duplicates(self):
        self.index_path.write_text(json.dumps([self._entry('Opt', 'Scry 1.')]))
        added = index_mod.merge_entries([
            self._entry('Opt', 'Scry 1.'),   # exact duplicate → skipped
            self._entry('Shock', 'Deal 2.'),
        ])
        self.assertEqual(added, 1)
        result = json.loads(self.index_path.read_text())
        self.assertEqual([e['name'] for e in result], ['Opt', 'Shock'])

    def test_merge_is_idempotent(self):
        index_mod.merge_entries([self._entry('Shock')])
        again = index_mod.merge_entries([self._entry('Shock')])
        self.assertEqual(again, 0)
        self.assertEqual(len(json.loads(self.index_path.read_text())), 1)

    def test_dedupe_key_distinguishes_different_text(self):
        self.assertNotEqual(
            entry_dedupe_key(self._entry('Opt', 'a')),
            entry_dedupe_key(self._entry('Opt', 'b')),
        )

    def test_token_merge_dedupes_by_oracle_id(self):
        added = index_mod.merge_token_metadata([
            {'oracle_id': 'o1', 'name': 'Goblin'},
            {'oracle_id': 'o1', 'name': 'Goblin'},
            {'oracle_id': 'o2', 'name': 'Soldier'},
        ])
        self.assertEqual(added, 2)
        again = index_mod.merge_token_metadata([{'oracle_id': 'o2', 'name': 'Soldier'}])
        self.assertEqual(again, 0)


class JobTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.jobs_dir = Path(self.tmp.name)
        self.patch = mock.patch.object(jobs_mod, 'JOBS_DIR', self.jobs_dir)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_successful_job_persists_record_and_log(self):
        job = jobs_mod.Job('import-set', 'sos')
        job.run(lambda j: {'imagesAdded': 3})
        record = jobs_mod.get_job(job.id)
        self.assertEqual(record['status'], 'completed')
        self.assertEqual(record['summary'], {'imagesAdded': 3})
        self.assertEqual(record['setCode'], 'SOS')
        self.assertIn('Job completed', jobs_mod.job_log_text(job.id))

    def test_failed_job_records_error(self):
        job = jobs_mod.Job('import-set', 'SOS')

        def boom(_job):
            raise RuntimeError('network down')

        job.run(boom)
        record = jobs_mod.get_job(job.id)
        self.assertEqual(record['status'], 'failed')
        self.assertEqual(record['error'], 'network down')

    def test_stale_running_record_reported_as_interrupted(self):
        job = jobs_mod.Job('import-set', 'SOS')
        job.status = 'running'
        job._save()
        records = jobs_mod.list_jobs()
        self.assertEqual(records[0]['status'], 'interrupted')

    def test_partial_failures_are_retryable(self):
        job = jobs_mod.Job('import-set', 'SOS')
        job.run(lambda _: {'failedCards': ['Card'], 'failedTokens': []})
        self.assertEqual(jobs_mod.get_job(job.id)['status'], 'failed')
        self.assertEqual(jobs_mod.get_job(job.id)['summary']['failedCards'], ['Card'])

    def test_other_process_lock_prevents_import(self):
        lock_path = self.jobs_dir / '.import.lock'
        with lock_path.open('w') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.assertTrue(jobs_mod.is_job_running())
            with self.assertRaisesRegex(RuntimeError, 'already running'):
                jobs_mod.Job('import-set', 'SOS').run(lambda _: {})
        self.assertFalse(jobs_mod.is_job_running())

    def test_job_log_rotates_and_is_read_in_order(self):
        with mock.patch.object(jobs_mod, 'LOG_MAX_BYTES', 80), \
             mock.patch.object(jobs_mod, 'LOG_BACKUPS', 2):
            job = jobs_mod.Job('import-set', 'SOS')
            for i in range(5):
                job.log(f'entry-{i} ' + 'x' * 30)
            text = jobs_mod.job_log_text(job.id)
            self.assertNotIn('entry-0', text)
            self.assertLess(text.index('entry-2'), text.index('entry-3'))
            self.assertLess(text.index('entry-3'), text.index('entry-4'))


class ImportRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        patches = [
            mock.patch.object(set_import, 'STAGING_DIR', self.root / 'staging'),
            mock.patch.object(set_import, 'IMAGES_DITHERED', self.root / 'images'),
            mock.patch.object(index_mod, 'INDEX_PATH', self.root / 'index.json'),
            mock.patch.object(index_mod, 'TOKEN_DATA_PATH', self.root / 'tokens.json'),
            mock.patch.object(state, 'LIBRARY_STATE_PATH', self.root / 'state.json'),
            mock.patch.object(jobs_mod, 'JOBS_DIR', self.root / 'jobs'),
            mock.patch.object(set_import.mtgjson, 'fetch_set', return_value={'data': {
                'name': 'Test set', 'cards': [{'name': 'Test Card', 'type': 'Creature',
                'manaValue': 1, 'availability': ['paper'], 'scryfallOracleId': 'one'}]}}),
            mock.patch.object(set_import.scryfall, 'collection_lookup', return_value={'one': {'id': 'one'}}),
            mock.patch.object(set_import.scryfall, 'fetch_card_image', return_value=Image.new('RGB', (384, 10), 'white')),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(self.tmp.cleanup)

    def test_retry_replaces_corrupt_staged_image_and_ignores_unrelated_file(self):
        staged = self.root / 'staging/TST/creature/1/Test Card.bmp'
        staged.parent.mkdir(parents=True)
        staged.write_bytes(b'partial bmp')
        unrelated = self.root / 'staging/TST/creature/1/Other.bmp'
        Image.new('1', (384, 10)).save(unrelated)
        job = jobs_mod.Job('import-set', 'TST')
        job.run(lambda j: set_import.import_set(j, 'TST'))
        self.assertEqual(job.status, 'completed')
        result = self.root / 'images/creature/1/Test Card.bmp'
        with Image.open(result) as image:
            image.load()
            self.assertEqual(image.width, 384)
        self.assertFalse((self.root / 'images/creature/1/Other.bmp').exists())
        self.assertEqual(len(index_mod.load_index()), 1)

    def test_import_rejects_path_as_set_code(self):
        with self.assertRaisesRegex(ValueError, 'Invalid set code'):
            set_import.import_set(mock.Mock(), '../other')

    def test_retry_after_failure_during_publish_finishes_without_duplicates(self):
        job = jobs_mod.Job('import-set', 'TST')
        with mock.patch.object(index_mod, 'merge_entries', side_effect=RuntimeError('disk error')):
            job.run(lambda j: set_import.import_set(j, 'TST'))
        self.assertEqual(job.status, 'failed')
        self.assertTrue((self.root / 'images/creature/1/Test Card.bmp').exists())
        retry = jobs_mod.Job('import-set', 'TST')
        retry.run(lambda j: set_import.import_set(j, 'TST'))
        self.assertEqual(retry.status, 'completed')
        self.assertEqual(len(index_mod.load_index()), 1)

    def test_failed_dithering_does_not_replace_existing_staged_image(self):
        destination = self.root / 'staging' / 'image.bmp'
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b'old')
        image = mock.Mock()
        def fail_save(output, _format):
            output.write(b'incomplete')
            raise OSError('disk error')
        image.save.side_effect = fail_save
        with mock.patch.object(dither, 'dither', return_value=image):
            with self.assertRaises(OSError):
                dither.dither_to_file(Image.new('RGB', (1, 1)), destination)
        self.assertEqual(destination.read_bytes(), b'old')
        self.assertEqual(list(destination.parent.iterdir()), [destination])


class DeployTests(unittest.TestCase):
    def test_failed_transfer_preserves_library_and_does_not_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            calls = root / 'calls'
            for name, script in {
                'npm': 'exit 0',
                'ssh': 'echo ssh >> "$CALLS"; exit 0',
                'rsync': 'printf "%s\\n" "$@" >> "$CALLS"; [ "$FAIL_TRANSFER" != 1 ] || exit 23',
            }.items():
                command = root / name
                command.write_text('#!/bin/sh\n' + script + '\n')
                command.chmod(0o755)
            env = dict(os.environ, PATH=f'{root}:{os.environ["PATH"]}', CALLS=str(calls), PI_USER='test', FAIL_TRANSFER='1')
            script = Path(__file__).resolve().parents[1] / 'scripts/deploy/deploy_pi.sh'
            result = subprocess.run(['bash', str(script), '--target', 'example'],
                                    env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 23)
            args = calls.read_text()
            self.assertIn('/images_dithered', args)
            self.assertIn('/app/data', args)
            self.assertIn('--delay-updates', args)
            self.assertIn('/config.sh', args)
            self.assertNotIn('ssh\n', args)
            env['FAIL_TRANSFER'] = '0'
            retry = subprocess.run(['bash', str(script), '--target', 'example'],
                                   env=env, capture_output=True, text=True)
            self.assertEqual(retry.returncode, 0)
            self.assertEqual(calls.read_text().count('ssh\n'), 2)


if __name__ == '__main__':
    unittest.main()
