"""Teacher catalogue persistence, isolated from the installed JSON variants."""
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from model import Problem
from variant_files import catalog, load_variants


class TeacherCatalogTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.catalog = catalog(self.folder)
        self.data = Problem('Задание', 4, (1, 2), ((0, '1/3', 5), (0, 7)),
                            ('Первый', 'Второй'), 'Условие преподавателя\nВторая строка')

    def test_create_edit_rename_and_delete_last_variant(self):
        entry = self.catalog.write(self.data)
        self.assertEqual(self.catalog.entries()[0].data, self.data)
        edited = replace(self.data, name='Новое название', capacity=6, description='Новое условие\n\nС абзацами')
        updated = self.catalog.write(edited, entry)
        self.assertEqual(updated.path, entry.path)
        self.assertEqual(load_variants(self.folder), {'Новое название': edited})
        self.catalog.delete(updated)
        self.assertEqual(load_variants(self.folder, allow_empty=True), {})

    def test_oversized_description_does_not_replace_readable_variant(self):
        from formats import MAX_FILE_BYTES
        entry = self.catalog.write(self.data)
        before = entry.path.read_bytes()
        oversized = replace(self.data, description='я' * MAX_FILE_BYTES)
        with self.assertRaisesRegex(ValueError, '2 МиБ'):
            self.catalog.write(oversized, entry)
        self.assertEqual(entry.path.read_bytes(), before)
        self.assertEqual(self.catalog.read(entry.path).data, self.data)

    def test_equal_names_remain_distinct(self):
        first = self.catalog.write(self.data)
        second = self.catalog.write(self.data)
        self.assertNotEqual(first.path, second.path)
        self.assertEqual(set(load_variants(self.folder)), {'Задание', 'Задание (2)'})
        self.catalog.delete(first)
        self.assertEqual(self.catalog.entries(), [second])

    def test_external_changes_block_stale_save_and_delete(self):
        entry = self.catalog.write(self.data)
        entry.path.write_text('{"changed":true}', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'изменён'):
            self.catalog.write(self.data, entry)
        with self.assertRaisesRegex(ValueError, 'изменён'):
            self.catalog.delete(entry)
        self.assertEqual(entry.path.read_text(), '{"changed":true}')

    def test_broken_file_can_be_repaired_in_place(self):
        path = self.folder / 'broken.json'
        path.write_text('{')
        entry = self.catalog.entries()[0]
        self.assertTrue(entry.error)
        updated = self.catalog.write(self.data, entry)
        self.assertEqual(updated.data, self.data)
        self.assertEqual(updated.path, path)

    def test_failed_save_preserves_the_original(self):
        entry = self.catalog.write(self.data)
        before = entry.path.read_bytes()
        with patch.object(self.catalog, 'save', side_effect=PermissionError('read only')):
            with self.assertRaises(PermissionError):
                self.catalog.write(self.data, entry)
        self.assertEqual(entry.path.read_bytes(), before)

    def test_new_catalogue_can_be_created_after_missing_folder(self):
        fresh = catalog(self.folder / 'new')
        self.assertEqual(fresh.entries(), [])
        entry = fresh.write(self.data)
        self.assertEqual(load_variants(entry.path.parent), {'Задание': self.data})


if __name__ == '__main__':
    unittest.main()
