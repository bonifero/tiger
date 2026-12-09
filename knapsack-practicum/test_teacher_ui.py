"""Knapsack teacher UI, isolated from the installed task catalogue."""
from dataclasses import replace
from unittest import TestCase

import app as app_module
from app import App
from qa.teacher_scenarios import TeacherScenarios


class TeacherUITests(TeacherScenarios, TestCase):
    app_type = App
    module_file = app_module.__file__

    def problem(self, data):
        return data

    def with_description(self, data, text):
        return replace(data, description=text)

    def choose(self, label):
        self.app.preset_var.set(label)
        self.app.preset_box.event_generate('<<ComboboxSelected>>')
        self.app.update()

    def invalidate_model(self):
        self.window.editor.table.set_value(0, 3, '1')  # F(0) must be zero.

    def test_resize_paste_and_individual_limits(self):
        w, editor = self.window, self.window.editor
        editor.limit.set('6')
        self.assertFalse(w.save_current())
        editor.resize()
        self.assertEqual(editor.table.columns[-1], 'F(6)')
        self.assertFalse(w.save_current())  # New values must be filled explicitly.
        for row in range(4):
            editor.table.set_value(row, 8, '40')
            editor.table.set_value(row, 9, '50')
        self.assertTrue(w.save_current(), w.status.get())
        editor.table.set_value(1, 2, '2')
        self.confirm.return_value = True
        editor.resize()
        self.assertTrue(w.save_current(), w.status.get())
        self.assertEqual(w.current.data.quantities, (6, 2, 6, 6))
        self.app.update()  # Saving remounts the table; wait until it receives events.
        grid = editor.table
        grid.selected = (0, 4)
        self.app.clipboard_clear()
        self.app.clipboard_append('1/3\t2/3\n3\t4')
        grid.canvas.event_generate('<<Paste>>')
        self.app.update()
        self.assertTrue(w.save_current(), w.status.get())
        from fractions import Fraction
        self.assertEqual(w.current.data.values[0][1:3], (Fraction(1, 3), Fraction(2, 3)))
        self.assertEqual(w.current.data.values[1][1:3], (3, 4))

    def test_catalogue_edit_preserves_lesson_and_source_description(self):
        w, app = self.window, self.app
        w.request_close()
        self.assertTrue(app.begin())
        lesson = app.lesson
        grid = app.answer_grid
        row, column = next(iter(grid.editable))
        grid.set_value(row, column, '123')
        draft = grid.get_rows()
        original = app.problem
        app.open_teacher()
        w = app.teacher_window
        w.editor.description_editor.set_text('Другое описание', notify=True)
        self.assertTrue(w.save_current(), w.status.get())
        self.assertIs(app.lesson, lesson)
        self.assertEqual(app.answer_grid.get_rows(), draft)
        self.assertEqual(app.problem, original)
        w.request_close()
        viewer = app.open_description()
        self.assertEqual(viewer.text.get('1.0', 'end-1c'), original.description)
        viewer.request_close()
        app.return_to_editor()
        self.confirm.return_value = True
        self.choose(original.name)
        self.assertIsNone(app.lesson)
        self.assertEqual(app.read_problem().description, 'Другое описание')
