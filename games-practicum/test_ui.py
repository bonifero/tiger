"""Tk widget construction/rendering checks, without mouse/keyboard injection."""
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
import tkinter as tk
from fractions import Fraction as Q
from app import App
from lesson import Lesson
from variant_files import Game, load_variant, save_variant


EXAMPLE = Game(
    matrix=(('0.8', '0.2', '0.4'), ('0.4', '0.5', '0.6'), ('0.1', '0.7', '0.3')),
    row_labels=('А1', 'А2', 'А3'), col_labels=('В1', 'В2', 'В3'),
    name='Пример', description='Вооружение и помехи.')

SADDLE = Game(matrix=(('3', '4'), ('1', '2')), row_labels=('А1', 'А2'),
              col_labels=('B1', 'B2'), name='Седловая', description='')


def enter(entry, text):
    entry.delete(0, 'end')
    entry.insert(0, text)


class RenderingTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = App(self.root)

    def tearDown(self):
        self.root.destroy()

    def test_bounds_follow_accepted_answers_and_remain_visible_on_step_three(self):
        app = self.app
        self.root.geometry('1050x720')
        self.root.deiconify()
        for game, alpha, beta in ((EXAMPLE, '0,4', '0,6'), (SADDLE, '3', '3')):
            app.lesson = Lesson(game)
            app.show_lesson()
            self.assertEqual(app.alpha_label.cget('text'), 'Нижняя цена\nα = —')
            self.assertEqual(app.beta_label.cget('text'), 'Верхняя цена\nβ = —')
            enter(app.answer_entry, alpha)
            app.check()
            self.assertEqual(app.alpha_label.cget('text'), f'Нижняя цена\nα = {alpha}')
            enter(app.answer_entry, '-10')
            app.check()
            self.assertEqual(app.beta_label.cget('text'), 'Верхняя цена\nβ = —')
            enter(app.answer_entry, beta)
            app.check()
            self.assertIn('ШАГ 03', [w.cget('text') for w in app.question.winfo_children()
                                     if isinstance(w, tk.Label)])
            for tab in app.notebook.tabs():
                app.notebook.select(tab)
                self.root.update()
                for field, value in ((app.alpha_label, alpha), (app.beta_label, beta)):
                    self.assertTrue(field.winfo_viewable())
                    self.assertTrue(field.cget('text').endswith(' = ' + value))
            self.assertEqual(app.lesson.hints, 0)
            app.check(app.lesson.saddle.exists)
            self.assertTrue(app.beta_label.cget('text').endswith(f'β = {beta}'))
            app._setup()

    def test_guidance_is_hidden_until_requested_on_each_step(self):
        app = self.app
        for game in (EXAMPLE, SADDLE):
            lesson = Lesson(game)
            app.lesson = lesson
            app.show_lesson()
            while lesson.phase != 'done':
                phase = lesson.phase
                with self.subTest(game=game.name, phase=phase):
                    texts = '\n'.join(w.cget('text') for w in app.question.winfo_children()
                                      if isinstance(w, tk.Label) and w.winfo_manager())
                    for clue in ('минимумов', 'максимумов', 'α = β', 'Lmin', 'Lmax', 'ν*', 'Σp', 'Σq'):
                        self.assertNotIn(clue, texts)
                    self.assertFalse(app.hint_label.winfo_manager())
                    if phase in ('value', 'probabilities'):
                        for datum in ('x = ', 'y = ', 'Сдвиг c = '):
                            self.assertIn(datum, texts)
                    if app.hint_button is not None:
                        count = lesson.hints
                        app.hint_button.invoke()
                        self.assertEqual(lesson.hints, count + 1)
                        self.assertEqual(app.hint_label.winfo_manager(), 'pack')
                        self.assertTrue(app.hint_label.cget('text').startswith('Подсказка\n\n'))
                    s = lesson.saddle
                    if phase == 'pure':
                        answer = (s.rows[0], s.cols[0])
                    elif phase == 'value':
                        answer = (lesson.solution.lp_value,) * 2
                    elif phase == 'probabilities':
                        answer = (lesson.solution.p, lesson.solution.q)
                    else:
                        answer = {'alpha': s.alpha, 'beta': s.beta, 'saddle': s.exists, 'solve': None}[phase]
                    self.assertTrue(lesson.check(answer)[0])
                    app.refresh()
            self.assertIsNone(app.hint_button)
            self.assertFalse(app.hint_label.winfo_manager())

    def test_matrix_decimal_display_and_lossless_editing(self):
        app = self.app
        game = Game((('4/5', '1/3', '-0.00005'),), ('А',), ('X', 'Y', 'Z'))
        app.variants = {game.name: game}
        app._setup()
        texts = [w.cget('text') for w in app.table.cells.winfo_children()]
        self.assertIn('0,8', texts)
        self.assertIn('-0,00005', texts)
        app.show_editor()
        self.assertEqual([e.get() for e in app.cell_entries[0]], ['0,8', '1/3', '-0,00005'])
        self.assertEqual(app.read_problem(), game)

    def test_no_saddle_full_path_with_hints_and_errors(self):
        app = self.app
        app.lesson = Lesson(EXAMPLE)
        app.show_lesson()
        self.root.update_idletasks()

        # --- alpha: wrong answer first, does not advance, does not reveal value.
        enter(app.answer_entry, '0')
        app.check()
        self.assertEqual(app.lesson.phase, 'alpha')
        self.assertEqual(app.lesson.errors, 1)
        self.assertEqual(app.feedback, 'Ошибка ответа.')
        self.assertFalse(app.hint_label.winfo_manager())
        hints_before = app.lesson.hints
        app.hint_button.invoke()
        self.assertEqual(app.lesson.hints, hints_before + 1)
        self.assertIn('0,4', app.hint_label.cget('text'))
        enter(app.answer_entry, '2/5')
        app.check()
        self.assertEqual(app.lesson.phase, 'beta')
        self.assertEqual(app.lesson.errors, 1)

        # --- beta
        enter(app.answer_entry, '3/5')
        app.check()
        self.assertEqual(app.lesson.phase, 'saddle')

        # --- saddle: no saddle point in this matrix
        app.check(False)
        self.assertEqual(app.lesson.phase, 'solve')
        self.assertIsNone(app.hint_button)
        self.assertEqual(app.notebook.tab(app.table, 'text'), 'Матрица × 10')
        self.assertEqual(app.table.cells.grid_slaves(row=1, column=1)[0].cget('text'), '8')

        # --- solve: single action button, no judged answer
        app.check()
        self.assertEqual(app.lesson.phase, 'value')
        self.assertIsNotNone(app.lesson.solution)
        self.assertEqual(app.lesson.solution.lmin, Q(7, 32))
        self.assertEqual(app.lesson.solution.x, (Q(1, 32), Q(3, 16), 0))
        self.assertEqual(app.lesson.solution.y, (Q(3, 32), Q(1, 8), 0))

        # --- value: wrong, then hint, then correct
        enter(app.answer_entries[0], '4,5714')
        enter(app.answer_entries[1], '0,4571')
        app.check()
        self.assertEqual(app.lesson.phase, 'value')
        self.assertEqual(app.lesson.errors, 2)
        app.hint_button.invoke()
        self.assertIn('4,5714', app.hint_label.cget('text'))
        enter(app.answer_entries[1], str(app.lesson.solution.lp_value))
        app.check()
        self.assertEqual(app.lesson.phase, 'probabilities')
        self.assertIsNone(app.lesson.value)

        fields_a, fields_b = app.probability_entries
        self.assertEqual((len(fields_a), len(fields_b)), (3, 3))
        buttons = [w for w in app.question.winfo_children()
                   if isinstance(w, tk.ttk.Button) and w.cget('text') == 'Проверить ответ']
        self.assertEqual(len(buttons), 1)
        p = ('0,1429', '0,8571', '0')
        for e, v in zip(fields_a, p):
            enter(e, str(v))
        for e in fields_b:
            enter(e, '0')
        buttons[0].invoke()
        self.assertEqual(app.lesson.phase, 'probabilities')
        self.assertEqual(app.lesson.errors, 3)
        self.assertEqual(tuple(e.get() for e in fields_a), p)
        for e, v in zip(fields_b, ('0,4286', '0,5714', '0')):
            enter(e, v)
        buttons[0].invoke()
        self.assertEqual(app.lesson.phase, 'done')
        self.assertEqual(app.lesson.errors, 3)
        self.assertEqual(app.lesson.value, Q(16, 35))

        # --- done screen shows the final summary; a fresh setup resets cleanly.
        summary_texts = [w.cget('text') for w in app.question.winfo_children()
                          if isinstance(w, tk.Label) and 'ν = ' in w.cget('text')]
        self.assertTrue(any('0,4571' in text and '(0,1429; 0,8571; 0)' in text for text in summary_texts))
        app._setup()
        self.root.update_idletasks()
        self.assertIsNone(app.lesson)

    def test_saddle_point_path(self):
        app = self.app
        game = Game(((1, 2), (3, 3)), ('План А1', 'План А2'), ('Сценарий B1', 'Сценарий B2'))
        app.lesson = Lesson(game)
        app.show_lesson()
        self.root.update_idletasks()
        self.assertTrue(app.lesson.saddle.exists)

        enter(app.answer_entry, '3')
        app.check()
        self.assertEqual(app.lesson.phase, 'beta')
        enter(app.answer_entry, '3')
        app.check()
        self.assertEqual(app.lesson.phase, 'saddle')

        app.check(True)
        self.assertEqual(app.lesson.phase, 'pure')

        self.assertEqual(app.row_combo.get(), '')
        self.assertEqual(app.col_combo.get(), '')
        app.row_combo.current(1)
        app.col_combo.current(1)
        app.check()
        self.assertEqual(app.lesson.phase, 'done')
        self.assertEqual(app.lesson.value, Q(3))
        self.assertEqual(app.lesson.errors, 0)
        texts = [w.cget('text') for w in app.question.winfo_children() if isinstance(w, tk.Label)]
        self.assertIn('Седловая точка (2, 2)\nИгрок А — План А2\nИгрок B — Сценарий B2\nЦена игры ν = 3', texts)

    def test_shifted_matrix_is_visible_before_solving_and_alongside_results(self):
        app = self.app
        game = Game((('0', '0.1'), ('0.2', '-0.1')), ('А1', 'А2'), ('B1', 'B2'))
        app.lesson = Lesson(game)
        app.show_lesson()
        def shown():
            return [[app.table.cells.grid_slaves(row=i, column=j)[0].cget('text')
                     for j in (1, 2)] for i in (1, 2)]

        self.assertFalse(app.shift_toggle.winfo_manager())
        for value in ('0', '0,1'):
            enter(app.answer_entry, value)
            app.check()
        app.check(False)
        self.assertEqual(app.lesson.phase, 'solve')
        self.assertEqual(shown(), [['2', '3'], ['4', '1']])
        app.check()
        self.assertEqual(app.lesson.solution.shift, 2)
        enter(app.answer_entries[0], '0,5')
        app.shift_toggle.invoke()
        self.assertEqual(shown(), [['0', '1'], ['2', '-1']])
        self.assertEqual(app.answer_entries[0].get(), '0,5')
        app.shift_toggle.invoke()
        enter(app.answer_entries[1], '0,5')
        app.check()
        self.assertEqual(app.lesson.phase, 'value')
        app.hint_button.invoke()
        self.assertIn('В оба поля введите 2,5.', app.hint_label.cget('text'))
        for field in app.answer_entries:
            enter(field, '2,5')
        app.check()
        self.assertEqual(app.lesson.phase, 'probabilities')
        self.assertEqual(shown(), [['2', '3'], ['4', '1']])
        for group, vector in zip(app.probability_entries, (app.lesson.solution.p, app.lesson.solution.q)):
            for entry, value in zip(group, vector):
                enter(entry, str(value))
        app.check()
        self.assertEqual(app.lesson.value, Q(1, 20))
        self.assertTrue(any('(2,5 − 2) ÷ 10 = 0,05' in w.cget('text')
                            for w in app.question.winfo_children() if isinstance(w, tk.Label)))

    def test_wrong_saddle_answer_is_rejected(self):
        app = self.app
        app.lesson = Lesson(SADDLE)
        app.show_lesson()
        enter(app.answer_entry, '3')
        app.check()
        enter(app.answer_entry, '3')
        app.check()
        self.assertEqual(app.lesson.phase, 'saddle')
        app.check(False)
        self.assertEqual(app.lesson.phase, 'saddle')
        self.assertEqual(app.lesson.errors, 1)

    def test_custom_dimensions_round_trip_into_lesson(self):
        app = self.app
        app.show_editor()
        app.rows.set('2')
        app.cols.set('2')
        app.create_empty()
        self.root.update_idletasks()
        for row in app.cell_entries:
            for e in row:
                enter(e, '1')
        with tempfile.TemporaryDirectory() as folder:
            app.save_to(Path(folder) / 'custom.json')
            app._setup()
            app.start()
        self.root.update_idletasks()
        self.assertIsNotNone(app.lesson)
        self.assertEqual(app.lesson.matrix, ((Q(1), Q(1)), (Q(1), Q(1))))

    def test_edit_and_delete_the_selected_file_with_duplicate_names(self):
        app = self.app
        with tempfile.TemporaryDirectory() as folder:
            first = save_variant(Path(folder) / 'first.json', SADDLE)
            second = save_variant(Path(folder) / 'second.json', SADDLE)
            with patch('app.filedialog.askdirectory', return_value=folder):
                app.open_variants()
            app.preset.current(1)
            app.preview()
            app.show_editor()
            enter(app.name_entry, 'Исправленный вариант')
            enter(app.cell_entries[0][0], '7')
            app.save_current()
            self.assertEqual(load_variant(first), SADDLE)
            self.assertEqual(load_variant(second).matrix[0][0], 7)
            self.assertEqual(app.selected, 'Исправленный вариант')
            with patch('app.messagebox.askyesno', return_value=False):
                app.delete_variant()
            self.assertTrue(second.exists())
            with patch('app.messagebox.askyesno', return_value=True):
                app.delete_variant()
            self.assertFalse(second.exists())
            self.assertEqual(load_variant(first), SADDLE)
            app._setup()
            app.start()
            self.assertEqual(app.lesson.game, SADDLE)

    def test_wheel_scrolls_only_the_area_under_the_pointer(self):
        app = self.app
        self.root.geometry('1050x720+20+20')
        self.root.attributes('-topmost', True)
        self.root.deiconify()
        app.lesson = Lesson(EXAMPLE)
        app.show_lesson()
        self.root.update()

        def wheel_over(widget, delta=-120):
            x = widget.winfo_rootx() + 3
            y = widget.winfo_rooty() + 3
            self.assertIs(self.root.winfo_containing(x, y), widget)
            self.root.event_generate('<MouseWheel>', delta=delta, rootx=x, rooty=y)
            self.root.update()

        # A fitting matrix stays at the origin, even after repeated wheel input.
        cell = app.table.cells.grid_slaves(row=1, column=1)[0]
        wheel_over(cell)
        self.assertEqual((app.table.canvas.canvasx(0), app.table.canvas.canvasy(0)), (0, 0))
        question_area = app.question.master.master.master
        tk.Frame(app.question, height=800).pack()
        self.root.update()
        wheel_over(app.answer_entry)
        self.assertGreater(question_area.canvas.yview()[0], 0)
        wheel_over(question_area.v)
        self.assertEqual(app.table.canvas.yview(), (0.0, 1.0))
        app.notebook.select(2)
        app.log.configure(state='normal')
        app.log.insert('end', 'Запись\n' * 100)
        app.log.configure(state='disabled')
        self.root.update()
        wheel_over(app.log)
        before = app.log.yview()[0]
        self.assertGreater(before, 0)
        wheel_over(app.logbar)
        self.assertGreater(app.log.yview()[0], before)

    def test_table_zoom_preserves_inputs_and_fits_visible_viewport(self):
        app = self.app
        self.root.geometry('1050x720+20+20')
        self.root.attributes('-topmost', True)
        self.root.deiconify()
        self.root.update()
        initial = app.table.cells.winfo_reqwidth()
        app.zoom_plus.invoke()
        self.assertEqual(app.zoom, 110)
        self.assertGreater(app.table.cells.winfo_reqwidth(), initial)
        app.show_editor()
        app.cols.set('8')
        app.create_empty()
        entry = app.cell_entries[0][0]
        enter(entry, '-1/')
        app.zoom_text.set('125%')
        app.apply_zoom()
        app.zoom_text.set('abc')
        app.apply_zoom()
        self.assertEqual(app.zoom_text.get(), '125%')
        app.fit_width()
        self.assertLessEqual(app.table.cells.winfo_reqwidth(), app.table.canvas.winfo_width())
        self.assertEqual(entry.get(), '-1/')
        current = app.zoom
        entry.event_generate('<Control-MouseWheel>', delta=120, x=4, y=4)
        self.assertEqual(app.zoom, current + 10)
        app.reset_zoom()
        self.assertEqual(app.zoom, 100)
        app.change_zoom(10)
        self.assertTrue(app.zoom_minus.instate(['disabled']))
        app.change_zoom(200)
        self.assertTrue(app.zoom_plus.instate(['disabled']))
        app._setup()
        app.start()
        enter(app.answer_entry, '1/3')
        app.notebook.select(1)
        app.fit_width()
        self.assertEqual(app.notebook.select(), str(app.table))
        self.assertEqual(app.answer_entry.get(), '1/3')
        self.assertEqual(app.lesson.phase, 'alpha')


if __name__ == '__main__':
    unittest.main()
