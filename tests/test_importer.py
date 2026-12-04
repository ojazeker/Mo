"""Unit tests for the import pipeline (no network access required).

Run with:  python3 -m unittest discover tests
"""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app.importer import index as index_mod
from app.importer import jobs as jobs_mod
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


if __name__ == '__main__':
    unittest.main()
