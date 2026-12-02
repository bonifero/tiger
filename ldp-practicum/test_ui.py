"""Drive real Tk actions and keep distinct models and answers through branching."""
import tempfile
import time
from fractions import Fraction
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from app import App
from model import Problem
from presets import PRESETS


class UITests(TestCase):
    def setUp(self):
        self.app = App()
        self.addCleanup(self.app.destroy)
        self.app.update()

    def wait(self, condition):
        until = time.monotonic() + 8
        while not condition() and time.monotonic() < until:
            self.app.update()
            time.sleep(.005)
        self.assertTrue(condition())

    def solve(self):
        self.app.solve_button.invoke()
        self.wait(lambda: not self.app.running)
        return self.app.answer

    def test_branch_history_copy_and_restore(self):
        app = self.app
        root = self.solve()
        self.assertEqual(root.objective, Fraction(200, 3))
        app.make_branch(root, 0, '<=', 33)
        left = self.solve()
        self.assertEqual(left.objective, Fraction(267, 4))
        app.make_branch(root, 0, '>=', 34)
        right = self.solve()
        self.assertEqual(right.objective, 68)
        app.make_branch(left, 1, '<=', 33)
        leaf = self.solve()
        self.assertEqual((leaf.x, leaf.objective), ((33, 33, 1), 67))
        app.nav['История'].invoke()
        self.assertEqual(app.history.list.get_children('0'), ('1', '2'))
        self.assertEqual(app.history.list.get_children('1'), ('3',))
        app.history.only_integer.set(True)
        app.history.refresh()
        self.assertFalse(app.history.list.exists('0'))
        self.assertTrue(app.history.list.exists('3'))
        app.history.only_integer.set(False)
        app.history.refresh()
        app.history.list.selection_set('1')
        app.history.copy()
        self.assertIn('267/4', app.clipboard_get())
        self.assertIn('x1 ≤ 33', app.clipboard_get())
        app.history.open()
        self.assertEqual(app.read_problem(), left.problem)
        self.assertEqual(app.value.get(), '267/4')
        app.form.set('Смешанные')
        self.assertEqual(app.value.get(), '66 3/4')
        app.editor._edit(0, 0)
        app.editor.value.set('62')
        self.assertTrue(app.dirty)
        self.assertIsNone(app.answer)
        self.assertEqual(app.value.get(), '—')
        self.assertEqual(app.runs[1].problem.A[0][0], 60)
        self.assertEqual(app.runs[3], leaf)

    def test_step_stop_and_restart(self):
        app = self.app
        app.integer.set(True)
        app.step_button.invoke()
        self.wait(lambda: bool(app.events))
        self.assertTrue(app.running)
        self.assertEqual(len(app.events), 1)
        app.show_details()
        app.details.pages.select(app.details.steps)
        app._update_details()
        self.assertTrue(app.details.choice['values'])
        app.stop_button.invoke()
        self.assertEqual(app.answer.status, 'stopped')
        self.assertEqual(app.value.get(), '—')
        run = self.solve()
        self.assertEqual((run.status, run.objective), ('optimal', 67))
        self.assertEqual(run.problem, PRESETS[0])
        app.details.destroy()
        app.integer.set(False)
        self.assertIsNone(app.answer)

    def test_save_open_and_cancellation(self):
        app = self.app
        p = Problem(['1/2'], [[1]], [3], ['<='])
        app.set_problem(p)
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / 'model.ini')
            with patch('app.filedialog.asksaveasfilename', return_value=path):
                app.save_file()
            app.integer.set(True)
            self.assertTrue(app.dirty)
            with patch('app.filedialog.askopenfilename', return_value=path):
                with patch('app.messagebox.askyesno', return_value=False):
                    app.open_file()
                self.assertTrue(app.integer.get())
                with patch('app.messagebox.askyesno', return_value=True):
                    app.open_file()
            self.assertFalse(app.integer.get())
            self.assertFalse(app.dirty)
            self.assertEqual(self.solve().objective, Fraction(3, 2))
            app.direction.set('Минимум')
            self.assertIsNone(app.answer)
            self.assertTrue(app.dirty)
