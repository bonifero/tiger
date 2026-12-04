"""Drive real Tk actions and keep distinct models and answers through branching."""
import tempfile
import time
import tkinter as tk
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

    def test_manual_branch_bound(self):
        app = self.app
        root = self.solve()
        app.make_branch(root, 0, '<=', 33)
        left = self.solve()
        self.assertEqual(left.x[:2], (33, Fraction(135, 4)))
        app.branch_dialog(left)
        app.update()
        dialog = next(w for w in app.winfo_children() if isinstance(w, tk.Toplevel))
        panel = dialog.winfo_children()[0]
        row, actions = panel.winfo_children()[1:]
        var, sign, entry = row.winfo_children()
        create = actions.winfo_children()[0]
        self.assertEqual(var.get(), 'x1')
        self.assertEqual(entry.get(), '')
        self.assertTrue(create.instate(['disabled']))
        var.current(1)
        sign.current(1)
        sign.event_generate('<<ComboboxSelected>>')
        self.assertEqual(entry.get(), '')
        entry.insert(0, '34')
        var.current(0)
        var.event_generate('<<ComboboxSelected>>')
        self.assertEqual(entry.get(), '34')
        create.invoke()
        child = app.read_problem()
        self.assertEqual((child.A[-1], child.signs[-1], child.b[-1]), ((1, 0, 0), '>=', 34))
        self.assertEqual(root.problem.b, (3000, 300))

    def test_graph_nodes_select_open_and_filter(self):
        app = self.app
        root = self.solve()
        app.make_branch(root, 0, '<=', 33)
        left = self.solve()
        app.make_branch(root, 0, '>=', 34)
        right = self.solve()
        app.navigate('История')
        h = app.history
        h.views.select(h.graph)
        app.update()
        c = h.graph.canvas
        self.assertEqual(len(c.find_withtag('edge')), 2)
        text = [c.itemcget(i, 'text') for i in c.find_withtag('run-1') if c.type(i) == 'text']
        self.assertNotIn('целый', text)
        for zoom in (50, 300, 100):
            h.graph.zoom_percent = zoom
            h.refresh()
            items = c.find_withtag('run-2')
            label = next(i for i in items if c.type(i) == 'text' and c.itemcget(i, 'text') == 'целый')
            badge = next(i for i in items if c.type(i) == 'rectangle' and i not in c.find_withtag('box-2'))
            _, top, badge_right, bottom = c.coords(badge)
            box = c.coords('box-2')
            pad = max(7, round(11 * zoom / 100))
            self.assertAlmostEqual(box[2] - badge_right, pad, delta=2)
            self.assertAlmostEqual(box[3] - bottom, pad, delta=2)
            self.assertTrue(all(c.bbox(i)[3] <= top for i in items if c.type(i) == 'text' and i != label))
        self.assertIn('267/4', ' '.join(text))
        self.assertIn('x2 = 135/4', ' '.join(text))
        left_box = c.coords('box-1')
        right_box = c.coords('box-2')
        self.assertGreaterEqual(right_box[0], left_box[2])
        self.assertLess(c.coords('box-0')[3], left_box[1])
        c.xview_moveto(0)
        c.yview_moveto(1)
        x = round(left_box[0] + 8 - c.canvasx(0))
        y = round(left_box[1] + 8 - c.canvasy(0))
        c.event_generate('<Motion>', x=x, y=y)
        c.event_generate('<ButtonPress-1>', x=x, y=y, time=100)
        c.event_generate('<ButtonRelease-1>', x=x, y=y, time=110)
        app.update()
        self.assertIs(h.selected(), left)
        self.assertIn('267/4', h.text.get('1.0', 'end'))
        c.event_generate('<ButtonPress-1>', x=x, y=y, time=180)
        c.event_generate('<ButtonRelease-1>', x=x, y=y, time=190)
        app.update()
        self.assertEqual(app.page, 'Решение')
        self.assertIs(app.answer, left)
        app.navigate('История')
        h.only_integer.set(True)
        h.refresh()
        self.assertFalse(c.find_withtag('run-0'))
        self.assertTrue(c.find_withtag('run-2'))
        self.assertIs(h.selected(), right)
        self.assertFalse(c.find_withtag('edge'))
        h.views.select(0)
        self.assertIs(h.selected(), right)

    def test_graph_wheel_zoom_stays_at_pointer(self):
        app = self.app
        root = self.solve()
        app.make_branch(root, 0, '<=', 33)
        selected = self.solve()
        app.navigate('История')
        h = app.history
        h.views.select(h.graph)
        app.update()
        c = h.graph.canvas
        c.xview_moveto(0)
        c.yview_moveto(0)
        x1, y1, x2, y2 = c.coords('box-0')
        x = round((x1+x2)/2 - c.canvasx(0))
        y = round((y1+y2)/2 - c.canvasy(0))
        c.event_generate('<Motion>', x=x, y=y)
        c.event_generate('<MouseWheel>', x=x, y=y, delta=120)
        app.update()
        a, b, d, e = c.coords('box-0')
        self.assertGreater(d-a, x2-x1)
        self.assertAlmostEqual(c.canvasx(x), (a+d)/2, delta=2)
        self.assertAlmostEqual(c.canvasy(y), (b+e)/2, delta=2)
        self.assertIs(h.selected(), selected)
        self.assertEqual(app.zoom.get(), '100%')
        self.assertEqual(h.graph.zoom_percent, 110)
        h.refresh()
        self.assertEqual(h.graph.zoom_percent, 110)
        c.event_generate('<MouseWheel>', x=x, y=y, delta=-120)
        self.assertEqual(c.coords('box-0'), [x1, y1, x2, y2])
        for delta, limit in [(12000, 300), (-12000, 50)]:
            c.event_generate('<MouseWheel>', x=x, y=y, delta=delta)
            self.assertEqual(h.graph.zoom_percent, limit)
        if c.tk.call('info', 'commands', 'tk::PreciseScrollDeltas'):
            c.event_generate('<TouchpadScroll>', x=x, y=y, delta=24)
            self.assertEqual(h.graph.zoom_percent, 60)

    def test_graph_drag_from_node_and_background(self):
        app = self.app
        root = self.solve()
        app.make_branch(root, 0, '<=', 33)
        child = self.solve()
        app.navigate('История')
        h = app.history
        h.views.select(h.graph)
        app.update()
        h.select_run(child.id)
        c = h.graph.canvas
        c.xview_moveto(0)
        c.yview_moveto(0)
        x1, y1, _, _ = c.coords('box-0')
        node_point = round(x1 + 6 - c.canvasx(0)), round(y1 + 6 - c.canvasy(0))
        for x, y in (node_point, (4, 4)):
            before = c.canvasx(0), c.canvasy(0)
            c.event_generate('<Motion>', x=x, y=y)
            c.event_generate('<ButtonPress-1>', x=x, y=y)
            c.event_generate('<B1-Motion>', x=x+38, y=y+25)
            c.event_generate('<ButtonRelease-1>', x=x+38, y=y+25)
            app.update()
            self.assertAlmostEqual(c.canvasx(0), before[0] - 38, delta=2)
            self.assertAlmostEqual(c.canvasy(0), before[1] - 25, delta=2)
            self.assertIs(h.selected(), child)
            self.assertEqual(app.page, 'История')

    def test_remove_subtree_and_clear_hidden_history(self):
        app = self.app
        root = self.solve()
        app.make_branch(root, 0, '<=', 33)
        left = self.solve()
        app.make_branch(root, 0, '>=', 34)
        right = self.solve()
        app.make_branch(left, 1, '<=', 33)
        leaf = self.solve()
        app.navigate('История')
        h = app.history
        h.select_run(left.id)
        with patch('run_history.messagebox.askyesno', return_value=False):
            h.delete_button.invoke()
        self.assertEqual(len(app.runs), 4)
        with patch('run_history.messagebox.askyesno', return_value=True):
            h.delete_button.invoke()
        self.assertEqual(list(app.runs), [root.id, right.id])
        self.assertIs(h.selected(), root)
        self.assertIsNone(app.answer)
        self.assertIsNone(app.source)
        self.assertEqual(app.read_problem(), leaf.problem)
        app.make_branch(right, 1, '>=', 0)
        new = self.solve()
        self.assertGreater(new.id, leaf.id)
        self.assertEqual(new.parent, right.id)
        app.navigate('История')
        h.only_integer.set(True)
        h.refresh()
        self.assertFalse(h.list.exists(str(root.id)))
        with patch('run_history.messagebox.askyesno', return_value=True):
            h.select_run(right.id)
            h.delete_button.invoke()
        self.assertEqual(list(app.runs), [root.id])
        self.assertIsNone(h.selected())
        self.assertTrue(h.clear_button.instate(['!disabled']))
        with patch('run_history.messagebox.askyesno', return_value=True):
            h.clear_button.invoke()
        self.assertFalse(app.runs)
        self.assertTrue(h.clear_button.instate(['disabled']))
        after = self.solve()
        self.assertEqual((after.id, after.parent), (0, None))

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
