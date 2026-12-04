import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app import helpers
from app.importer.paths import write_json_atomic


class LibraryReloadTests(unittest.TestCase):
    def test_imported_cards_and_tokens_reload_without_restart(self):
        for getter, path_name, cache_name, version_name in (
            (helpers.get_card_text_index, 'INDEX_PATH', '_CARD_TEXT_INDEX', '_CARD_TEXT_INDEX_VERSION'),
            (helpers.get_token_data, 'TOKEN_DATA_PATH', '_TOKEN_DATA', '_TOKEN_DATA_VERSION'),
        ):
            with self.subTest(path=path_name), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / 'data.json'
                with mock.patch.object(helpers, path_name, path), \
                     mock.patch.object(helpers, cache_name, None), \
                     mock.patch.object(helpers, version_name, None):
                    self.assertEqual(getter(), [])
                    write_json_atomic(path, [{'name': 'Old'}])
                    self.assertEqual(getter(), [{'name': 'Old'}])
                    with mock.patch.object(helpers, 'load_token_data', wraps=helpers.load_token_data) as load:
                        self.assertEqual(getter(), [{'name': 'Old'}])
                        load.assert_not_called()
                    write_json_atomic(path, [{'name': 'New'}])
                    self.assertEqual(getter(), [{'name': 'New'}])
