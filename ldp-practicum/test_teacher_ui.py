"""LP teacher UI, using a disposable catalogue and actual Tk events."""
from dataclasses import replace
import time
from unittest import TestCase

import app as app_module
from app import App
from qa.teacher_scenarios import TeacherScenarios


class TeacherUITests(TeacherScenarios, TestCase):
    app_type = App
    module_file = app_module.__file__

    def problem(self, data):
        return data.problem

    def with_description(self, data, text):
        return replace(data, problem=replace(data.problem, description=text))

    def choose(self, label):
        self.app.preset.set(label)
        self.app.preset.event_generate('<<ComboboxSelected>>')
        self.app.update()

    def invalidate_model(self):
        matrix = self.window.editor.matrix
        matrix._edit(0, 0)
        matrix.value.set('не число')

    def test_settings_resize_and_existing_solution_are_preserved(self):
        w, app = self.window, self.app
        w.request_close()
        app.solve_button.invoke()
        until = time.monotonic() + 8
        while app.running and time.monotonic() < until:
            app.update()
            time.sleep(.005)
        self.assertFalse(app.running)
        answer = app.answer
        self.assertIsNotNone(answer)
        app.open_teacher()
        w = app.teacher_window
        editor = w.editor
        editor.matrix.n.set('4')
        editor.matrix.m.set('3')
        editor.flush()
        editor.matrix._edit(0, 0)
        editor.matrix.value.set('61')
        editor.integer.set(True)
        editor.goal.set(True)
        editor.direction.set('Максимум')
        editor.description_editor.set_text('Изменённая задача', notify=True)
        self.assertTrue(w.save_current(), w.status.get())
        saved = w.current.data
        self.assertEqual(saved.problem.A[0], (61, 30, 20, 0))
        self.assertEqual(len(saved.problem.b), 3)
        self.assertEqual(saved.problem.sense, 'max')
        self.assertTrue(saved.integer and saved.integer_goal)
        self.assertIs(app.answer, answer)
        self.assertEqual(app.read_problem(), answer.problem)
        w.request_close()
        self.choose(saved.problem.name)
        self.assertEqual(app.read_problem(), saved.problem)
        self.assertTrue(app.integer.get() and app.integer_goal.get())
        self.assertIsNone(app.answer)
