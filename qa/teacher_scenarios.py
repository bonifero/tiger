"""Shared real-Tk teacher scenarios; each lab supplies its model-specific adapter.

All writes go to a disposable catalogue. Confirmation dialogs are answered explicitly.
"""
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch

LONG_TEXT = 'Условие задачи: 100%\n\n' + ('Большое описание с дробью 1/3 и символами ≤ ≥.\n' * 80)


class TeacherScenarios:
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name) / 'variants'
        shutil.copytree(Path(self.module_file).parent / 'variants', self.folder)
        self.app = self.app_type(variants_dir=self.folder)
        self.addCleanup(self.app.destroy)
        self.callback_errors = []
        self.app.report_callback_exception = lambda *error: self.callback_errors.append(error)
        self.app.update()
        self.ask = self.enterContext(patch('tkinter.messagebox.askyesnocancel', return_value=None))
        self.confirm = self.enterContext(patch('tkinter.messagebox.askyesno', return_value=False))
        self.errors = self.enterContext(patch('tkinter.messagebox.showerror'))
        self.app.open_teacher()
        self.app.update()
        self.window = self.app.teacher_window

    def tearDown(self):
        self.assertEqual(self.callback_errors, [], 'Unhandled Tk callback exception')

    def type_description(self, text):
        field = self.window.editor.description_editor.text
        field.delete('1.0', 'end')
        field.insert('1.0', text)
        self.app.update()

    def test_description_save_reselect_and_reopen(self):
        w = self.window
        original = self.app.read_problem()
        path = w.current.path
        self.type_description(LONG_TEXT)
        self.assertTrue(w.dirty)
        w.save_button.invoke()
        self.app.update()
        self.assertFalse(w.dirty, w.status.get())
        self.assertEqual(w.current.path, path)
        self.assertEqual(self.problem(w.current.data).description, LONG_TEXT)
        self.assertEqual(self.app.read_problem(), original)
        label = w.name.get()
        self.assertTrue(w.request_close())
        self.choose(label)
        self.assertEqual(self.app.read_problem().description, LONG_TEXT)
        block = self.app.description_block
        block.preview.event_generate('<Button-1>')
        self.app.update()
        viewer = block.window
        self.assertEqual(viewer.text.get('1.0', 'end-1c'), LONG_TEXT)
        self.assertEqual(str(viewer.text['state']), 'disabled')
        viewer.copy()
        # Tk 9 on macOS corrupts a multibyte boundary when requesting STRING.
        # UTF8_STRING and the native pasteboard contain the correct complete text.
        copied = (self.app.selection_get(selection='CLIPBOARD', type='UTF8_STRING')
                  if sys.platform == 'darwin' else self.app.clipboard_get())
        self.assertEqual(copied, LONG_TEXT)
        viewer.text.yview_moveto(1)
        self.assertGreater(viewer.text.yview()[0], 0)
        viewer.request_close()
        self.app.open_teacher()
        self.app.update()
        self.assertEqual(self.app.teacher_window.editor.description_editor.get_text(), LONG_TEXT)

    def test_expand_cancel_apply_and_restore_modal_parent(self):
        w = self.window
        editor = w.editor.description_editor
        original = editor.get_text()
        editor.expand()
        self.app.update()
        dialog = editor.window
        self.assertIs(dialog.grab_current(), dialog)
        dialog.text.insert('end', ' правка')
        dialog.request_close()  # Cancel confirmation: keep editing.
        self.assertTrue(dialog.winfo_exists())
        self.assertEqual(editor.get_text(), original)
        self.ask.return_value = False
        dialog.request_close()
        self.assertEqual(editor.get_text(), original)
        self.assertIs(w.grab_current(), w)
        editor.expand()
        dialog = editor.window
        dialog.text.delete('1.0', 'end')
        self.app.clipboard_clear()
        self.app.clipboard_append(LONG_TEXT)
        self.app.update()
        dialog.text.event_generate('<<Paste>>')
        self.app.update()
        self.assertEqual(dialog.text.get('1.0', 'end-1c'), LONG_TEXT)
        dialog.apply()
        self.app.update()
        self.assertEqual(editor.get_text(), LONG_TEXT)
        self.assertTrue(w.dirty)
        self.assertIs(w.grab_current(), w)
        self.assertEqual(self.problem(w.catalog.read(w.current.path).data).description, original)

    def test_closing_teacher_keeps_unapplied_expanded_description(self):
        w = self.window
        original_path = w.current.path
        editor = w.editor.description_editor
        editor.expand()
        self.app.update()
        dialog = editor.window
        dialog.text.insert('end', '\nЕщё не применено')
        self.assertFalse(w.request_close())
        self.assertTrue(dialog.winfo_exists())
        self.assertTrue(w.winfo_exists())
        self.ask.return_value = True  # Apply text, then save the variant.
        self.assertTrue(w.request_close())
        self.assertTrue(self.problem(w.catalog.read(original_path).data).description.endswith('Ещё не применено'))

    def test_unsaved_text_blocks_switch_and_close_then_reverts(self):
        w = self.window
        entry = w.current
        self.type_description('Не сохранено')
        target = next(key for key in w.entries if key != str(entry.path))
        w.list.selection_set(target)
        self.app.update()
        self.assertEqual(w.current, entry)
        self.assertEqual(w.list.selection(), (str(entry.path),))
        self.assertFalse(w.request_close())
        self.assertTrue(w.winfo_exists())
        self.confirm.return_value = True
        w.revert_button.invoke()
        self.app.update()
        self.assertFalse(w.dirty)
        self.assertEqual(w.editor.description_editor.get_text(), self.problem(entry.data).description)

    def test_save_on_switch_and_discard_on_close(self):
        w = self.window
        original_path = w.current.path
        self.type_description('Сохранить при переключении')
        self.ask.return_value = True
        target = next(key for key in w.entries if key != str(original_path))
        w.list.selection_set(target)
        self.app.update()
        self.assertEqual(str(w.current.path), target)
        self.assertEqual(self.problem(w.catalog.read(original_path).data).description,
                         'Сохранить при переключении')
        before = w.current.path.read_bytes()
        self.type_description('Отбросить')
        self.ask.return_value = False
        self.assertTrue(w.request_close())
        self.assertEqual(Path(target).read_bytes(), before)

    def test_add_rename_delete_and_empty_catalogue(self):
        w = self.window
        count = len(w.entries)
        w.add()
        self.type_description('Новое условие\nВторая строка')
        w.name.set('Свой вариант')
        self.assertTrue(w.save_current(), w.status.get())
        path = w.current.path
        self.assertEqual(len(w.entries), count + 1)
        w.name.set('Переименованный вариант')
        self.assertTrue(w.save_current(), w.status.get())
        self.assertEqual(w.current.path, path)
        self.assertIn('Переименованный вариант', self.app.variants)
        w.delete_button.invoke()  # Cancel deletion.
        self.assertTrue(path.exists())
        self.confirm.return_value = True
        w.delete_button.invoke()
        self.assertFalse(path.exists())
        self.assertNotIn('Переименованный вариант', self.app.variants)
        while w.current:
            w.delete_current()
        self.assertEqual(self.app.variants, {})
        self.assertEqual(w.editor.description_editor.get_text(), '')
        w.name.set('Первый вариант')
        self.assertTrue(w.save_current(), w.status.get())
        self.assertIn('Первый вариант', self.app.variants)

    def test_empty_name_invalid_model_and_failed_write_keep_original(self):
        w = self.window
        original = w.current.path.read_bytes()
        name = w.name.get()
        w.name.set('  ')
        self.assertFalse(w.save_current())
        self.assertIn('название', w.status.get())
        w.name.set(name)
        self.invalidate_model()
        self.assertFalse(w.save_current())
        self.assertEqual(w.current.path.read_bytes(), original)
        w._display(w.current)
        self.type_description('Не должно записаться')
        with patch.object(w.catalog, 'save', side_effect=PermissionError('read only')):
            self.assertFalse(w.save_current())
        self.assertTrue(w.dirty)
        self.assertEqual(w.current.path.read_bytes(), original)

    def test_external_edit_blocks_overwrite_and_reloads(self):
        w = self.window
        data = self.with_description(w.current.data, 'Изменено извне')
        w.catalog.save(w.current.path, data)
        before = w.current.path.read_bytes()
        self.type_description('Устаревший черновик')
        self.assertFalse(w.save_current())
        self.assertIn('вне редактора', w.status.get())
        self.confirm.return_value = True
        w.delete_current()
        self.assertEqual(w.current.path.read_bytes(), before)
        self.ask.return_value = False
        w.reload()
        self.app.update()
        self.assertEqual(w.editor.description_editor.get_text(), 'Изменено извне')
        self.assertFalse(w.dirty)

    def test_broken_variant_repair_and_empty_description(self):
        w = self.window
        path = self.folder / '000-broken.json'
        path.write_text('{', encoding='utf-8')
        w.reload()
        w.list.selection_set(str(path))
        self.app.update()
        self.assertTrue(w.current.error)
        self.assertIn('Файл не прочитан', w.status.get())
        w.name.set('Исправленное задание')
        self.assertTrue(w.save_current(), w.status.get())
        self.assertEqual(w.current.path, path)
        self.assertEqual(self.problem(w.current.data).description, '')
        w.request_close()
        self.choose('Исправленное задание')
        self.assertIn('Описание пока не задано', self.app.description_block.preview['text'])
        viewer = self.app.description_block.open()
        self.assertIn('Описание пока не задано', viewer.text.get('1.0', 'end'))
        viewer.request_close()

    def test_compact_teacher_controls_remain_visible(self):
        w = self.window
        w.geometry('980x640')
        self.app.update()
        for widget in (w.save_button, w.delete_button, w.name_entry,
                       w.editor.description_editor, w.editor.description_editor.text):
            with self.subTest(widget=widget):
                self.assertTrue(widget.winfo_ismapped())
                self.assertGreater(widget.winfo_height(), 10)
                self.assertLessEqual(widget.winfo_rooty() + widget.winfo_height(),
                                     w.winfo_rooty() + w.winfo_height())
