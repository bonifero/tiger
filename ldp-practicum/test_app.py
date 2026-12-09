"""Startup and table editing through the lab's regular desktop interface."""
from unittest import TestCase
from unittest.mock import patch

from app import App
from presets import PRESETS


class StartupTests(TestCase):
    def setUp(self):
        self.app = App()
        self.addCleanup(self.app.destroy)
        self.app.update()

    def test_editor_and_navigation(self):
        app = self.app
        self.assertEqual(list(app.nav), ['Решение', 'История'])
        self.assertEqual(app.read_problem(), PRESETS[0])
        self.assertFalse(app.running)
        app.nav['История'].invoke()
        self.assertTrue(app.nav['История'].instate(['selected']))
        self.assertEqual(app.history.list.get_children(), ())

    def test_editor_resize_delete_and_scale(self):
        ed = self.app.editor
        ed._edit(0, 0)
        self.assertTrue(ed.field.selection_present())
        ed.value.set('61')
        ed._tab(1)
        self.assertEqual(ed.cell, (0, 1))
        ed.n.set('4')
        ed.m.set('3')
        expanded = self.app.read_problem()
        self.assertEqual(expanded.A[0], (61, 30, 20, 0))
        self.assertEqual(expanded.c, (1, 1, 1, 0))
        with patch('editor.messagebox.askyesno', return_value=False):
            ed.n.set(1)
            self.assertEqual(self.app.read_problem(), expanded)
        ed.table.selection_set('1')
        with patch('editor.messagebox.askyesno', return_value=True):
            ed.remove_row()
        reduced = self.app.read_problem()
        self.assertEqual(reduced.b, (3000, 0))
        for zoom in ('50%', '100%', '150%'):
            self.app.zoom.set(zoom)
            self.assertEqual(self.app.read_problem(), reduced)

    def test_actions_remain_visible_in_a_compact_window(self):
        app = self.app
        app.geometry('940x590')
        for zoom in ('50%', '100%', '150%'):
            app.zoom.set(zoom)
            app.navigate('Решение')
            app.update()
            for w in (app.direction_box, app.ip_button, app.goal_button, app.branch_button,
                      app.copy_button, app.editor.plus, app.editor.minus, app.solve_button):
                with self.subTest(zoom=zoom, widget=w):
                    self.assertTrue(w.winfo_ismapped())
                    self.assertGreaterEqual(w.winfo_width() + 2, w.winfo_reqwidth())
            self.assertTrue(app.plan.winfo_ismapped())
            self.assertGreaterEqual(app.plan.winfo_height(), 36)
            app.navigate('История')
            app.update()
            self.assertTrue(all(b.winfo_ismapped() for b in app.history.buttons))

    def test_large_editor(self):
        self.app.editor.n.set('100')
        self.app.editor.m.set('200')
        self.app.update_idletasks()
        problem = self.app.read_problem()
        self.assertEqual((len(problem.c), len(problem.A)), (100, 200))
        self.assertEqual(len(self.app.editor.table.get_children()), 201)
        self.assertLess(len(self.app.editor.table.winfo_children()), 3)
