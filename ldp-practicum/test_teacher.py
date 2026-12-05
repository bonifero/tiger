"""Teacher catalogue regressions; use temporary files, never the shipped variants."""
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from model import Problem
from variant_files import Variant, catalog, load_variants


class TeacherCatalogTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.catalog = catalog(self.folder)
        self.data = Variant(Problem([2, 3], [[1, 1]], [4], ['<='], name='Задание', variable_names=('x1', 'x2'),
                                    description='Условие преподавателя\nВторая строка'),
                            True, True, 'Смешанные', True)

    def test_create_edit_rename_and_delete_preserve_all_settings(self):
        entry = self.catalog.write(self.data)
        self.assertEqual(self.catalog.entries()[0].data, self.data)
        edited = replace(self.data, problem=replace(self.data.problem, name='Новое название', c=(5, 6),
                                                   description='Новое условие\n\nС абзацами'))
        updated = self.catalog.write(edited, entry)
        self.assertEqual(updated.path, entry.path)
        self.assertEqual(load_variants(self.folder), {'Новое название': edited})
        self.catalog.delete(updated)
        self.assertEqual(load_variants(self.folder), {})

    def test_equal_names_have_distinct_files_and_choices(self):
        first = self.catalog.write(self.data)
        second = self.catalog.write(self.data)
        self.assertNotEqual(first.path, second.path)
        self.assertEqual(set(load_variants(self.folder)), {'Задание', 'Задание (2)'})
        self.catalog.delete(first)
        self.assertEqual(self.catalog.entries(), [second])

    def test_external_change_is_not_overwritten_or_deleted(self):
        entry = self.catalog.write(self.data)
        entry.path.write_text('{"changed":true}', encoding='utf-8')
        for action in (lambda: self.catalog.write(self.data, entry), lambda: self.catalog.delete(entry)):
            with self.assertRaisesRegex(ValueError, 'изменён'):
                action()
        self.assertEqual(entry.path.read_text(), '{"changed":true}')

    def test_broken_file_can_be_repaired_in_place(self):
        path = self.folder / 'broken.json'
        path.write_text('{')
        entry = self.catalog.entries()[0]
        self.assertTrue(entry.error)
        self.assertEqual(self.catalog.write(self.data, entry).data, self.data)
        self.assertEqual(list(self.folder.iterdir()), [path])

    def test_failed_save_keeps_existing_file(self):
        entry = self.catalog.write(self.data)
        before = entry.path.read_bytes()
        with patch.object(self.catalog, 'save', side_effect=PermissionError('read only')):
            with self.assertRaises(PermissionError):
                self.catalog.write(self.data, entry)
        self.assertEqual(entry.path.read_bytes(), before)

    def test_removed_file_is_not_recreated_by_stale_editor(self):
        entry = self.catalog.write(self.data)
        entry.path.unlink()
        with self.assertRaisesRegex(ValueError, 'удалён'):
            self.catalog.write(self.data, entry)
        self.assertFalse(entry.path.exists())


if __name__ == '__main__':
    unittest.main()
