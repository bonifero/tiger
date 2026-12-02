"""Editable JSON catalogue, portable paths and safe UI reloads."""
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from app import App
from formats import save
from model import Problem
from variant_files import load_variants, variants_directory


class VariantFilesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.problem = Problem('Вариант преподавателя', 3, (1,), ((0, 5, 7),))

    def test_external_edits_additions_and_deletions_are_loaded(self):
        path = self.folder / 'example.json'
        save(path, self.problem)
        self.assertEqual(list(load_variants(self.folder).values()), [self.problem])
        edited = replace(self.problem, capacity=4, values=((0, 9, 15),))
        save(path, edited)
        save(self.folder / 'variant-1.JSON', replace(edited, name='Новый'))
        (self.folder / 'ignored.txt').write_text('not json')
        self.assertEqual(list(load_variants(self.folder).values()), [edited, replace(edited, name='Новый')])
        path.unlink()
        self.assertEqual(list(load_variants(self.folder)), ['Новый'])

    def test_duplicate_names_remain_individually_selectable(self):
        for name, capacity in [('a.json', 1), ('b.json', 2), ('c.json', 3)]:
            save(self.folder / name, replace(self.problem, capacity=capacity))
        variants = load_variants(self.folder)
        self.assertEqual(list(variants), ['Вариант преподавателя', 'Вариант преподавателя (2)',
                                         'Вариант преподавателя (3)'])
        self.assertEqual([p.capacity for p in variants.values()], [1, 2, 3])

    def test_missing_empty_and_invalid_catalogues_have_actionable_errors(self):
        with self.assertRaisesRegex(ValueError, 'не найдена'):
            load_variants(self.folder / 'missing')
        with self.assertRaisesRegex(ValueError, 'нет JSON'):
            load_variants(self.folder)
        save(self.folder / 'valid.json', self.problem)
        path = self.folder / 'broken.json'
        for payload in ('{', '{"version":1,"version":1}', '[]',
                        '{"version":1,"name":"bad","capacity":1,"weights":[1],"values":[[1]]}'):
            with self.subTest(payload=payload):
                path.write_text(payload)
                with self.assertRaisesRegex(ValueError, 'broken.json:'):
                    load_variants(self.folder)

    def test_paths_are_relative_to_source_or_exe_not_working_directory(self):
        import variant_files
        with patch.object(variant_files.sys, 'frozen', False, create=True):
            self.assertEqual(variants_directory(), Path(variant_files.__file__).resolve().parent / 'variants')
        with patch.object(variant_files.sys, 'frozen', True, create=True), \
             patch.object(variant_files.sys, 'executable', str(self.folder / 'Knapsack-Practicum.exe')):
            self.assertEqual(variants_directory(), self.folder.resolve() / 'variants')


class VariantInterfaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.problem = Problem('Задача', 3, (1,), ((0, 5, 7),), labels=('Груз 1',))
        self.path = save(self.folder / 'example.json', self.problem)
        self.app = App(variants_dir=self.folder)
        self.addCleanup(lambda: self.app.destroy())
        self.app.withdraw()
        self.app.update_idletasks()

    def open_list(self):
        # Execute the real combobox postcommand, without needing a visible popup.
        self.app.tk.call(self.app.preset_box.cget('postcommand'))

    def choose(self, label):
        self.app.preset_var.set(label)
        self.app.preset_box.event_generate('<<ComboboxSelected>>')
        self.app.update_idletasks()

    def test_startup_and_selection_use_replaced_json(self):
        self.assertEqual(self.app.read_problem(), self.problem)
        edited = replace(self.problem, capacity=5, weights=(2,), values=((0, 11, 25),))
        save(self.path, edited)
        # File changes after opening the list must also be picked up on selection.
        self.choose(self.problem.name)
        self.assertEqual(self.app.read_problem(), edited)
        self.assertEqual(self.app.problem, edited)

    def test_popup_discovers_renamed_added_and_removed_variants(self):
        renamed = replace(self.problem, name='Переименованный')
        save(self.path, renamed)
        added_path = save(self.folder / 'new.JSON', replace(self.problem, name='Новый'))
        self.open_list()
        self.assertEqual(self.app.preset_box.cget('values'), ('Переименованный', 'Новый'))
        self.choose('Переименованный')
        self.assertEqual(self.app.problem, renamed)
        added_path.unlink()
        self.open_list()
        self.assertEqual(self.app.preset_box.cget('values'), ('Переименованный',))

    def test_failed_reload_preserves_answers_and_never_applies_stale_data(self):
        self.assertTrue(self.app.begin())
        self.app.answer_grid.set_value(0, 1, '123')
        lesson = self.app.lesson
        self.app.return_to_editor()
        self.path.write_text('{')
        with patch('app.messagebox.askyesno') as confirm:
            self.choose(self.problem.name)
            confirm.assert_not_called()
        self.assertIn('example.json', self.app.message_var.get())
        self.assertIs(self.app.lesson, lesson)
        self.assertEqual(self.app.problem, self.problem)
        self.app.navigate_to_lesson()
        self.assertEqual(self.app.answer_grid.rows[0][1], '123')
        self.app.return_to_editor()
        edited = replace(self.problem, capacity=5)
        save(self.path, edited)
        self.open_list()
        self.assertIs(self.app.lesson, lesson)  # Refreshing the list is not applying it.
        with patch('app.messagebox.askyesno', return_value=False):
            self.choose(edited.name)
        self.assertIs(self.app.lesson, lesson)
        with patch('app.messagebox.askyesno', return_value=True):
            self.choose(edited.name)
        self.assertIsNone(self.app.lesson)
        self.assertEqual(self.app.read_problem(), edited)

    def test_deleted_selection_cannot_apply_cached_problem(self):
        save(self.folder / 'other.json', replace(self.problem, name='Другой'))
        self.path.unlink()
        self.choose(self.problem.name)
        self.assertEqual(self.app.problem, self.problem)
        self.assertIn('Выберите вариант заново', self.app.message_var.get())
        self.assertEqual(self.app.preset_box.cget('values'), ('Другой',))

    def test_duplicate_names_cancel_and_editor_navigation_keep_selection(self):
        second = replace(self.problem, capacity=5)
        save(self.folder / 'second.json', second)
        self.open_list()
        self.choose('Задача (2)')
        self.assertEqual(self.app.read_problem(), second)
        self.app.begin()
        self.app.return_to_editor()
        self.assertEqual(self.app.preset_var.get(), 'Задача (2)')
        with patch('app.messagebox.askyesno', return_value=False):
            self.choose('Задача')
        self.assertEqual(self.app.preset_var.get(), 'Задача (2)')
        self.assertEqual(self.app.problem, second)

    def test_saving_into_catalogue_appears_in_dropdown(self):
        destination = self.folder / 'saved.json'
        self.app.capacity_var.set('5')
        with patch('app.filedialog.asksaveasfilename', return_value=str(destination)), \
             patch('app.simpledialog.askstring', return_value='Мой вариант'):
            self.app.save_file()
        self.open_list()
        self.assertIn('Мой вариант', self.app.preset_box.cget('values'))
        self.choose('Мой вариант')
        self.assertEqual(self.app.read_problem().capacity, 5)
        self.assertEqual(self.app.problem.name, 'Мой вариант')

    def test_missing_folder_does_not_restore_hidden_builtin_variants(self):
        self.app.destroy()
        folder = self.folder / 'missing'
        self.app = App(variants_dir=folder)
        self.app.withdraw()
        self.assertEqual(self.app.variants, {})
        self.assertIn('не найдена', self.app.message_var.get())
        folder.mkdir()
        save(folder / 'example.json', self.problem)
        self.assertTrue(self.app.refresh_presets())
        self.app.preset_box.current(0)
        self.app.choose_preset()
        self.assertEqual(self.app.problem, self.problem)

    def test_startup_with_invalid_catalogue_is_recoverable(self):
        self.app.destroy()
        self.path.write_text('{')
        self.app = App(variants_dir=self.folder)
        self.app.withdraw()
        self.assertEqual(self.app.variants, {})
        self.assertIn('example.json', self.app.message_var.get())
        self.assertEqual(self.app.problem.name, 'Своя задача')
        save(self.path, self.problem)
        self.assertTrue(self.app.refresh_presets())
        self.app.preset_box.current(0)
        self.app.choose_preset()
        self.assertEqual(self.app.read_problem(), self.problem)


if __name__ == '__main__':
    unittest.main()
