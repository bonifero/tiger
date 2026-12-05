"""Offline LP and integer programming workbench for laboratory 2."""
from collections import deque
from dataclasses import replace
from math import prod
from pathlib import Path
import queue
import sys
import threading
import tkinter as tk
from tkinter import filedialog, font as tkfont, messagebox, ttk

from controls import Button, Card, Combobox, install
from details import Details, format_number, model_text
from editor import ModelEditor
from formats import index_names, load_workbench, save
from model import Problem, number
from variant_files import load_variants, variants_directory, catalog, Variant
from practicum_common.description import DescriptionBlock
from run_history import History, Run, STATUS, change_note, copy_text
from simplex import solve

BG, WHITE, INK, MUTED = '#f3f5f9', '#ffffff', '#17243b', '#68768b'
BLUE, PALE, LINE = '#315fea', '#edf2ff', '#e2e8f1'
FORMS = ('Дроби', 'Смешанные', 'Десятичные')
DIRECTIONS = {'Минимум': 'min', 'Максимум': 'max'}


class Calculation:
    """Only the Tk thread reads or writes widgets. Each launch owns its queue."""
    def __init__(self, problem, integer, goal, automatic):
        self.problem, self.integer, self.goal = problem, integer, goal
        self.queue = queue.Queue(maxsize=4)
        self.cancel = threading.Event()
        self.gate = threading.Event()
        self.auto = threading.Event()
        if automatic:
            self.auto.set()
        self.gate.set()
        threading.Thread(target=self._work, daemon=True).start()

    def _send(self, item):
        while not self.cancel.is_set():
            try:
                self.queue.put(item, timeout=.1)
                return
            except queue.Full:
                pass

    def _work(self):
        try:
            steps = solve(self.problem, self.integer, self.goal)
            while not self.cancel.is_set():
                while not self.cancel.is_set():
                    if self.auto.is_set() or self.gate.wait(.1):
                        break
                if self.cancel.is_set():
                    return
                self.gate.clear()
                event = next(steps, None)
                if event is None:
                    return
                self._send(event)
                if event.status != 'running':
                    return
        except Exception as error:
            self._send(error)

    def stop(self):
        self.cancel.set()
        self.gate.set()


class App(tk.Tk):
    def __init__(self, variants_dir=None):
        super().__init__()
        self.title('ЛП · Практикум — Лабораторная работа № 2')
        self.geometry(f'{min(1340, self.winfo_screenwidth()-40)}x{min(810, self.winfo_screenheight()-80)}')
        self.minsize(940, 590)
        self.configure(bg=BG)
        families = set(tkfont.families(self))
        self.family = next((f for f in ('Segoe UI', 'SF Pro Text', 'Helvetica Neue', 'Arial') if f in families), 'Arial')
        self.option_add('*Font', (self.family, 11))
        self._style()
        self.runs = {}
        self.next_run_id = 0
        self.source = None     # Snapshot from which this draft was opened or branched.
        self.answer = None     # Snapshot corresponding exactly to the current editor.
        self.file_path = None
        self.job = None
        self.details = None
        self.dirty = False
        self.loading = False
        self.events = deque()
        self.event_cells = 0
        self.log = []
        self.by_step = False
        self.page = 'Решение'
        self.integer = tk.BooleanVar(self)
        self.integer_goal = tk.BooleanVar(self)
        self.direction = tk.StringVar(self, 'Минимум')
        self.form = tk.StringVar(self, FORMS[0])
        self.zoom = tk.StringVar(self, '100%')
        self.status = tk.StringVar(self)
        self.value = tk.StringVar(self, '—')
        self.result_title = tk.StringVar(self)
        self.caption = tk.StringVar(self)
        self.variants_dir = Path(variants_dir) if variants_dir is not None else variants_directory()
        self.variants = {}
        catalog_error = None
        try:
            self.variants = load_variants(self.variants_dir)
        except (OSError, ValueError) as error:
            catalog_error = str(error)
        self.teacher_window = None
        self._shell()
        self._solution_page()
        self.history = History(self.content, self)
        for var in (self.integer, self.integer_goal, self.direction):
            var.trace_add('write', self.changed)
        self.form.trace_add('write', self.refresh_display)
        self.zoom.trace_add('write', self.refresh_display)
        initial = next(iter(self.variants.values()), Variant(Problem([0, 0], [[0, 0]], [0], ['<='])))
        self.set_problem(initial.problem, initial.integer, initial.integer_goal)
        self.form.set(initial.number_format)
        self.by_step = initial.by_step
        if catalog_error:
            self.status.set(f'Не удалось загрузить варианты: {catalog_error}')
        self.navigate('Решение')
        self.poll_id = self.after(30, self.poll)
        self.protocol('WM_DELETE_WINDOW', self.close)
        for mod in ('Control', 'Command'):
            self.bind(f'<{mod}-s>', lambda _: self.save_file())
            self.bind(f'<{mod}-o>', lambda _: self.open_file())

    def _style(self):
        style = ttk.Style(self)
        style.theme_use('clam')
        style.configure('.', font=(self.family, 11), background=BG, foreground=INK, bordercolor=LINE)
        style.configure('TCheckbutton', background=WHITE, foreground=INK, focuscolor=BLUE)
        style.map('TCheckbutton', background=[('active', PALE)], foreground=[('disabled', MUTED)])
        style.configure('Treeview', background=WHITE, fieldbackground=WHITE, foreground=INK, rowheight=31, borderwidth=0)
        style.map('Treeview', background=[('selected', '#dce8ff')], foreground=[('selected', INK)])
        style.configure('Treeview.Heading', background=BG, foreground=MUTED, relief='flat', padding=5)
        install(self, self.family, 11)

    def label(self, parent, text='', *, size=11, bold=False, color=INK, **options):
        return tk.Label(parent, text=text, bg=parent['bg'], fg=color, bd=0,
                        font=(self.family, size, 'bold' if bold else 'normal'), **options)

    def _shell(self):
        header = tk.Frame(self, bg=WHITE, padx=22, pady=12)
        header.pack(fill='x')
        icon = tk.Canvas(header, width=30, height=30, bg=WHITE, highlightthickness=0)
        icon.pack(side='left', padx=(0, 9))
        icon.create_polygon(5, 23, 5, 13, 16, 5, 24, 9, 18, 23, fill='#c9d9ff', outline=BLUE, width=2)
        icon.create_line(3, 3, 3, 26, 28, 26, fill=INK, width=2)
        self.label(header, 'ЛП · Практикум', size=15, bold=True).pack(side='left', padx=(0, 22))
        self.nav = {}
        for name in ('Решение', 'История'):
            button = Button(header, text=name, width=9, command=lambda n=name: self.navigate(n),
                            style='Navigation.TButton')
            button.pack(side='left', padx=(0, 6))
            self.nav[name] = button
        Combobox(header, textvariable=self.zoom, values=('50%', '75%', '100%', '125%', '150%'), width=5, state='readonly').pack(side='right')
        self.label(header, 'Масштаб таблиц', size=10, color=MUTED).pack(side='right', padx=8)
        Button(header, text='Преподавателю', command=self.open_teacher).pack(side='right', padx=(0, 12))
        tk.Frame(self, bg=LINE, height=1).pack(fill='x')
        self.footer = tk.Frame(self, bg=WHITE, padx=20, pady=10)
        self.footer.pack(side='bottom', fill='x')
        self.label(self.footer, textvariable=self.status, color=MUTED, anchor='w', wraplength=410).pack(side='left', fill='x', expand=True)
        self.actions = tk.Frame(self.footer, bg=WHITE)
        self.actions.pack(side='right')
        Button(self.actions, text='Подробности', command=self.show_details).pack(side='left', padx=3)
        self.step_button = Button(self.actions, text='Следующий шаг', command=self.step)
        self.step_button.pack(side='left', padx=3)
        self.stop_button = Button(self.actions, text='Остановить', command=self.stop)
        self.stop_button.pack(side='left', padx=3)
        self.solve_button = Button(self.actions, text='Решить', command=self.run_all, style='Primary.TButton')
        self.solve_button.pack(side='left', padx=3)
        self.content = tk.Frame(self, bg=BG, padx=18, pady=14)
        self.content.pack(fill='both', expand=True)

    def _solution_page(self):
        self.work = tk.Frame(self.content, bg=BG)
        eyebrow = self.label(self.work, 'Лабораторная работа № 2', size=10, color=MUTED)
        eyebrow.pack(anchor='w')
        heading = self.label(self.work, 'Линейное программирование', size=23, bold=True)
        heading.pack(anchor='w', pady=(1, 10))
        tools = tk.Frame(self.work, bg=BG)
        tools.pack(fill='x', pady=(0, 12))
        self.preset = Combobox(tools, state='readonly', values=tuple(self.variants), postcommand=self.refresh_presets, width=34)
        self.preset.pack(side='left', padx=(0, 8))
        self.preset.bind('<<ComboboxSelected>>', self.choose)
        self.file_menu = ttk.Menubutton(tools, text='Файл ▾', style='TButton', direction='below')
        menu = tk.Menu(self.file_menu, tearoff=False)
        for label, fn in [('Новая задача…', self.new_problem), ('Открыть…', self.open_file), ('Сохранить', self.save_file),
                          ('Сохранить как…', lambda: self.save_file(True)), ('Очистить коэффициенты…', self.clear_values),
                          ('Индексы переменных…', self.indices_dialog)]:
            menu.add_command(label=label, command=fn)
        self.file_menu.configure(menu=menu)
        self.file_menu.pack(side='left')
        self.label(tools, textvariable=self.caption, size=10, color=MUTED).pack(side='right')
        self.description_block = DescriptionBlock(self.work,
            lambda: (self.problem.name, self.problem.description), Button=Button)
        self.description_block.pack(fill='x', pady=(0, 12))
        compact_work = None
        def fit_work(_event):
            nonlocal compact_work
            compact = self.winfo_height() < 680
            if compact == compact_work:
                return
            compact_work = compact
            if compact:
                eyebrow.pack_forget()
            else:
                eyebrow.pack(anchor='w', before=heading)
            heading.configure(font=(self.family, 18 if compact else 23, 'bold'))
            heading.pack_configure(pady=(1, 4 if compact else 10))
            tools.pack_configure(pady=(0, 6 if compact else 12))
            self.description_block.pack_configure(pady=(0, 6 if compact else 12))
            self.description_block.preview.configure(height=1 if compact else 2)
        self.work.bind('<Configure>', fit_work)
        grid = tk.Frame(self.work, bg=BG)
        grid.pack(fill='both', expand=True)
        grid.columnconfigure(0, weight=2, uniform='workspace')
        grid.columnconfigure(1, weight=1, uniform='workspace')
        grid.rowconfigure(0, weight=1)
        model_card = Card(grid)
        model_card.grid(row=0, column=0, sticky='nsew', padx=(0, 6))
        left = tk.Frame(model_card, bg=WHITE)
        left.pack(fill='both', expand=True, padx=14, pady=14)
        self.label(left, 'Модель', size=15, bold=True).pack(anchor='w', pady=(0, 10))
        self.editor = ModelEditor(left, self.changed)
        settings = tk.Frame(left, bg=WHITE)
        self.label(settings, 'Направление оптимизации', size=10, color=MUTED).pack(side='left', padx=(0, 8))
        self.direction_box = Combobox(settings, textvariable=self.direction, values=tuple(DIRECTIONS), width=11, state='readonly')
        self.direction_box.pack(side='left')
        flags = tk.Frame(left, bg=WHITE)
        flags.pack(side='bottom', fill='x', pady=(6, 0))
        settings.pack(side='bottom', fill='x', pady=(8, 0))
        self.editor.pack(fill='both', expand=True)
        self.ip_button = ttk.Checkbutton(flags, text='Целые переменные', variable=self.integer)
        self.ip_button.pack(side='left')
        self.goal_button = ttk.Checkbutton(flags, text='Целая функция F', variable=self.integer_goal)
        self.goal_button.pack(side='left', padx=12)
        card = Card(grid)
        card.grid(row=0, column=1, sticky='nsew', padx=(6, 0))
        right = tk.Frame(card, bg=WHITE)
        right.pack(fill='both', expand=True, padx=14, pady=14)
        self.label(right, 'Результат', size=15, bold=True).pack(anchor='w')
        self.label(right, textvariable=self.result_title, size=10, color=MUTED,
                   wraplength=215, justify='left').pack(anchor='w', pady=(2, 8))
        metric = tk.Frame(right, bg=PALE, padx=12, pady=6)
        metric.pack(fill='x', pady=(0, 8))
        metric_label = self.label(metric, 'Целевая функция F', size=10, color=MUTED)
        metric_label.pack(anchor='w')
        self.metric = self.label(metric, textvariable=self.value, size=21, bold=True, color=BLUE, anchor='w')
        self.metric.pack(fill='x')
        self.metric.bind('<Double-1>', lambda _: copy_text(self, self.value.get()))
        compact_result = None
        def fit_result(event):
            nonlocal compact_result
            compact = event.height < 300
            if compact == compact_result:
                return
            compact_result = compact
            metric_label.configure(text='F' if compact else 'Целевая функция F')
            metric_label.pack_configure(side='left' if compact else 'top', anchor='w')
            self.metric.pack_configure(side='right' if compact else 'top', fill='x', expand=compact)
            self.metric.configure(font=(self.family, 15 if compact else 21, 'bold'))
        right.bind('<Configure>', fit_result)
        form_row = tk.Frame(right, bg=WHITE)
        form_row.pack(fill='x', pady=(0, 6))
        self.label(form_row, 'Числа', size=10, color=MUTED).pack(side='left', padx=(0, 8))
        Combobox(form_row, textvariable=self.form, values=FORMS, state='readonly', width=12).pack(side='left')
        table_box = tk.Frame(right, bg=WHITE)
        self.plan = ttk.Treeview(table_box, columns=('x', 'value'), show='headings', height=3, style='Plan.Treeview')
        for col, label in [('x', 'Имя'), ('value', 'Значение')]:
            self.plan.heading(col, text=label, anchor='w')
            self.plan.column(col, width=85, minwidth=45, anchor='w')
        sy = ttk.Scrollbar(table_box, command=self.plan.yview)
        sy.pack(side='right', fill='y')
        self.plan.configure(yscrollcommand=sy.set)
        self.plan.pack(fill='both', expand=True)
        for shortcut in ('<Control-c>', '<Command-c>'):
            self.plan.bind(shortcut, self.copy_plan)
        row = tk.Frame(right, bg=WHITE)
        # Reserve actions before the headings/metric on short Windows windows.
        row.pack(side='bottom', fill='x', pady=(6, 0), before=right.winfo_children()[0])
        table_box.pack(fill='both', expand=True)
        self.branch_button = Button(row, width=0, text='Создать ветвь', command=lambda: self.branch_dialog(self.answer))
        self.branch_button.pack(side='left')
        self.copy_button = Button(row, width=0, text='Копировать', command=self.copy_report)
        self.copy_button.pack(side='left', padx=(5, 0))

    @property
    def running(self):
        return self.job is not None

    def fmt(self, v):
        return '—' if v is None else format_number(v, self.form.get())

    def read_problem(self):
        return self.editor.get_problem(self.problem.name, DIRECTIONS[self.direction.get()])

    def navigate(self, page):
        self.page = page
        self.work.pack_forget()
        self.history.pack_forget()
        for name, button in self.nav.items():
            button.state(['selected' if name == page else '!selected'])
        if page == 'Решение':
            self.work.pack(fill='both', expand=True)
            self.actions.pack(side='right')
        else:
            self.actions.pack_forget()
            self.history.pack(fill='both', expand=True)
            self.history.refresh()

    def _lock_controls(self):
        self.editor.set_enabled(not self.running)
        for w in (self.preset, self.direction_box):
            w.configure(state='disabled' if self.running else 'readonly')
        for w in (self.ip_button, self.file_menu):
            w.state(['disabled' if self.running else '!disabled'])
        self.goal_button.state(['disabled' if self.running or not self.integer.get() else '!disabled'])
        self.stop_button.state(['!disabled' if self.running else 'disabled'])

    def _reset_steps(self):
        self.events.clear()
        self.event_cells = 0
        self.log = []

    def set_problem(self, problem, integer=False, goal=False, *, source=None, answer=None, path=None):
        self.loading = True
        try:
            self.problem = problem
            self.source, self.answer, self.file_path = source, answer, path
            self.integer.set(integer)
            self.integer_goal.set(goal)
            self.direction.set('Минимум' if problem.sense == 'min' else 'Максимум')
            self.preset_label = next((label for label, item in self.variants.items()
                if item.problem == problem and item.integer == integer and item.integer_goal == goal), problem.name)
            self.preset.set(self.preset_label)
            self.editor.set_problem(problem)
            self.description_block.refresh()
        finally:
            self.loading = False
        self._reset_steps()
        if answer:
            self.events.extend(answer.events)
            self.log = list(answer.log)
        self.dirty = False
        self.by_step = False
        self.status.set('Расчёт открыт из истории' if answer else 'Готово к решению')
        self._lock_controls()
        self.refresh_display()

    def changed(self, *_):
        if self.loading or self.running:
            return
        self.dirty = True
        self.answer = None
        self._reset_steps()
        self.status.set('Модель изменена · требуется расчёт')
        self.goal_button.state(['!disabled' if self.integer.get() else 'disabled'])
        # An incomplete number is legal while typing. The solver validates on launch.
        if self.details:
            if self.details.winfo_exists():
                self.details.destroy()
            self.details = None
        self._show_result()

    def allow_replace(self, *, closing=False):
        if self.running or (self.dirty and (closing or not self.answer)):
            if not messagebox.askyesno('Заменить текущую задачу?', 'Прервать расчёт и открыть другую задачу?' if self.running
                    else 'Заменить текущую модель с несохранёнными изменениями?', parent=self):
                return False
        if self.running:
            self.stop()
        return True

    def refresh_presets(self):
        try:
            variants = load_variants(self.variants_dir)
        except (OSError, ValueError) as error:
            self.status.set(f'Не удалось загрузить варианты: {error}')
            return False
        self.variants = variants
        self.preset.configure(values=tuple(variants))
        return True

    def choose(self, _event=None):
        label = self.preset.get()
        if not self.refresh_presets():
            self.preset.set(self.preset_label)
            return
        chosen = self.variants.get(label)
        if chosen is None:
            self.status.set('Список вариантов изменился. Выберите вариант заново.')
            self.preset.set(self.preset_label)
            return
        if self.allow_replace():
            self.set_problem(chosen.problem, chosen.integer, chosen.integer_goal)
            self.form.set(chosen.number_format)
            self.by_step = chosen.by_step
            self.preset_label = label
            self.preset.set(label)
        else:
            self.preset.set(self.preset_label)

    def open_teacher(self):
        if self.teacher_window is not None and self.teacher_window.winfo_exists():
            self.teacher_window.lift()
            return
        from practicum_common.variant_manager import VariantManager
        from teacher import VariantEditor, blank_variant
        self.teacher_window = VariantManager(self, lab='Лабораторная № 2 · Линейное программирование',
            catalog=catalog(self.variants_dir), editor_factory=VariantEditor, new_data=blank_variant,
            on_catalog_change=self.refresh_presets, Button=Button, Card=Card)

    def new_problem(self):
        if self.allow_replace():
            self.set_problem(Problem([0, 0], [[0, 0]], [0], ['<=']))

    def clear_values(self):
        if not messagebox.askyesno('Очистить коэффициенты?', 'Обнулить таблицу и целевую функцию?', parent=self):
            return
        n = len(self.editor.names)
        m = len(self.editor.rows) - 1
        p = Problem([0]*n, [[0]*n for _ in range(m)], [0]*m, ['<=']*m, DIRECTIONS[self.direction.get()],
                    self.problem.name, tuple(self.editor.names), self.problem.description)
        self.editor.set_problem(p)
        self.changed()

    def open_file(self):
        if self.running:
            return
        path = filedialog.askopenfilename(parent=self, filetypes=[('Задачи', '*.json *.ini'), ('Все файлы', '*.*')])
        if path:
            try:
                p, ip, goal, form, by_step = load_workbench(path)
                if self.allow_replace():
                    self.set_problem(p, ip, goal, path=path)
                    self.form.set(form)
                    self.by_step = by_step
                    (self.step_button if by_step else self.solve_button).focus_set()
            except (OSError, ValueError, KeyError) as err:
                messagebox.showerror('Ошибка чтения задачи', str(err), parent=self)

    def save_file(self, save_as=False):
        if self.running:
            return
        try:
            p = self.read_problem()
            path = None if save_as else self.file_path
            if not path:
                path = filedialog.asksaveasfilename(parent=self, defaultextension='.json', initialfile=p.name + '.json',
                                                    filetypes=[('Модель JSON', '*.json'), ('Задача LDPTechs', '*.ini')])
            if path:
                save(path, p, self.integer.get(), self.integer_goal.get(), number_format=self.form.get(), by_step=self.by_step)
                self.file_path = path
                self.dirty = False
                self.status.set('Сохранено · ' + Path(path).name)
        except (OSError, ValueError) as err:
            messagebox.showerror('Ошибка сохранения', str(err), parent=self)

    def indices_dialog(self):
        from tkinter import simpledialog
        try:
            p = self.read_problem()
            raw = simpledialog.askstring('Индексы переменных',
                    f'Введите от 1 до 3 размерностей через пробел. Их произведение должно равняться {len(p.c)}.',
                    initialvalue=str(len(p.c)), parent=self)
            if raw is None:
                return
            sizes = tuple(int(s) for s in raw.split())
            if not 1 <= len(sizes) <= 3 or any(s < 1 for s in sizes):
                raise ValueError('Укажите от одной до трёх положительных размерностей.')
            if prod(sizes) != len(p.c):
                raise ValueError('Произведение размерностей должно совпадать с числом переменных.')
            self.editor.set_problem(replace(p, variable_names=index_names(sizes)))
            self.changed()
        except ValueError as err:
            messagebox.showerror('Индексы переменных', str(err), parent=self)

    def start(self, automatic):
        if self.running:
            return False
        try:
            p = self.read_problem()
        except ValueError as err:
            messagebox.showerror('Проверьте модель', str(err), parent=self)
            return False
        self.answer = None
        self._reset_steps()
        self.by_step = not automatic
        self.job = Calculation(p, self.integer.get(), self.integer_goal.get(), automatic)
        self._lock_controls()
        self.navigate('Решение')
        self.status.set('Выполняется расчёт…')
        self._show_result()
        self._update_details()
        return True

    def step(self):
        if self.job:
            self.by_step = True
            self.job.auto.clear()
            self.job.gate.set()
        else:
            self.start(False)

    def run_all(self):
        if self.job:
            self.by_step = False
            self.job.auto.set()
            self.job.gate.set()
        else:
            self.start(True)

    def _record_event(self, e):
        self.events.append(e)
        self.event_cells += sum(map(len, e.rows))
        while len(self.events) > 1 and (len(self.events) > 300 or self.event_cells > 200_000):
            self.event_cells -= sum(map(len, self.events.popleft().rows))
        self.log.append(f'{len(self.log)+1}. {e.title} · итерация {e.iteration} · отсечений {e.cuts}'
                        + (f' · F = {e.objective}' if e.objective is not None else ''))

    def poll(self):
        updated = False
        for _ in range(12):
            if not self.job:
                break
            try:
                item = self.job.queue.get_nowait()
            except queue.Empty:
                break
            if isinstance(item, Exception):
                self.log.append(str(item))
                self._finish('error')
                break
            self._record_event(item)
            updated = True
            if item.status != 'running':
                self._finish(item.status, item)
                break
            self.status.set(item.title)
        if updated and self.job:
            self._update_details()
        self.poll_id = self.after(30, self.poll)

    def _finish(self, status, event=None):
        job, self.job = self.job, None
        job.stop()
        is_optimal = status == 'optimal' and event is not None
        run = Run(self.next_run_id, self.source.id if self.source else None, job.problem, job.integer,
                  job.goal, status, change_note(self.source, job.problem, job.integer, job.goal),
                  event.x if is_optimal else (), event.objective if is_optimal else None,
                  tuple(self.events), tuple(self.log))
        self.runs[run.id] = run
        self.next_run_id += 1
        self.source = self.answer = run
        self.status.set(self.log[-1] if status == 'error' else f'G{run.id} · {STATUS[status]}')
        self._lock_controls()
        self._show_result()
        self._update_details()
        if self.page == 'История':
            self.history.refresh(run.id)

    def stop(self):
        if self.job:
            self.log.append('Расчёт остановлен пользователем.')
            self._finish('stopped')

    def restore(self, run):
        if self.allow_replace():
            self.set_problem(run.problem, run.integer, run.goal, source=run, answer=run)
            self.navigate('Решение')

    def remove_history(self, root_id=None):
        if not self.runs or (root_id is not None and root_id not in self.runs):
            return
        if root_id is None:
            self.runs.clear()
            self.next_run_id = 0
            parent_id = None
        else:
            parent_id = self.runs[root_id].parent
            removed = {root_id}
            # Creation order puts every parent before its descendants, including filtered runs.
            for run in self.runs.values():
                if run.parent in removed:
                    removed.add(run.id)
            for run_id in removed:
                del self.runs[run_id]
        if self.source and self.source.id not in self.runs:
            self.source = None
        if self.answer and self.answer.id not in self.runs:
            self.answer = None
            self._reset_steps()
            self._update_details()
        self.status.set('История очищена' if root_id is None else f'Ветвь G{root_id} удалена')
        self._show_result()
        self.history.refresh(parent_id)

    def branch_dialog(self, run):
        if not run or self.running:
            return
        if len(run.problem.b) >= 200:
            messagebox.showinfo('Предел размерности', 'Редактор поддерживает до 200 ограничений.', parent=self)
            return
        if self.page == 'История' and self.dirty and self.answer is not run and not self.allow_replace():
            return
        dlg = tk.Toplevel(self, bg=WHITE)
        dlg.title(f'Новая ветвь от G{run.id}')
        dlg.transient(self)
        panel = tk.Frame(dlg, bg=WHITE, padx=18, pady=16)
        panel.pack(fill='both', expand=True)
        self.label(panel, f'Дополнительное ограничение · G{run.id}', size=14, bold=True).pack(anchor='w', pady=(0, 12))
        row = tk.Frame(panel, bg=WHITE)
        row.pack(fill='x')
        var = Combobox(row, state='readonly', values=run.problem.names, width=10)
        var.pack(side='left')
        op = Combobox(row, state='readonly', values=('≤', '≥'), width=3)
        op.pack(side='left', padx=6)
        op.current(0)
        rhs = tk.StringVar(dlg)
        bound_entry = ttk.Entry(row, textvariable=rhs, width=12)
        bound_entry.pack(side='left')
        var.current(0)

        def apply(*_):
            if not rhs.get().strip():
                bound_entry.focus_set()
                return
            try:
                self.make_branch(run, var.current(), '<=' if op.current() == 0 else '>=', number(rhs.get()))
            except ValueError as err:
                messagebox.showerror('Проверьте границу', str(err), parent=dlg)
                return
            dlg.destroy()

        actions = tk.Frame(panel, bg=WHITE)
        actions.pack(fill='x', pady=(14, 0))
        create = Button(actions, text='Создать ветвь', style='Primary.TButton', command=apply)
        create.pack(side='right')
        create.state(['disabled'])
        rhs.trace_add('write', lambda *_: create.state(['!disabled' if rhs.get().strip() else 'disabled']))
        Button(actions, text='Отмена', command=dlg.destroy).pack(side='right', padx=6)
        dlg.bind('<Escape>', lambda _: dlg.destroy())
        dlg.bind('<Return>', apply)
        dlg.grab_set()
        bound_entry.focus_set()

    def make_branch(self, run, var, sign, bound):
        p = run.problem
        row = tuple(int(i == var) for i in range(len(p.c)))
        child = replace(p, A=(*p.A, row), signs=(*p.signs, sign), b=(*p.b, bound))
        self.set_problem(child, run.integer, run.goal, source=run)
        self.dirty = True
        self.status.set(f'Добавлено ограничение {p.names[var]} {"≤" if sign == "<=" else "≥"} {bound}')
        self.navigate('Решение')

    def _show_result(self):
        run = self.answer
        self.caption.set(f'Расчёт G{run.id}' if run else (f'Ветвь от G{self.source.id}' if self.source else 'Исходная задача'))
        self.value.set(self.fmt(run.objective if run else None))
        if run and run.status == 'optimal':
            self.result_title.set('Оптимум · ' + ('целый план' if run.integral else 'дробный план'))
        else:
            self.result_title.set(STATUS[run.status] if run else ('Вычисление…' if self.running else 'Ожидает расчёта'))
        self.plan.delete(*self.plan.get_children())
        for i, name in enumerate(self.editor.names):
            self.plan.insert('', 'end', values=(name, self.fmt(run.x[i]) if run and run.x else '—'))
        self.branch_button.state(['!disabled' if run else 'disabled'])
        self.copy_button.state(['disabled' if self.running else '!disabled'])

    def copy_plan(self, _event=None):
        selection = self.plan.selection()
        if selection:
            copy_text(self, '\n'.join(' = '.join(map(str, self.plan.item(i, 'values'))) for i in selection))
        else:
            self.copy_report()
        return 'break'

    def copy_report(self):
        try:
            report = self.answer.report(self.form.get()) if self.answer else model_text(self.read_problem(), self.integer.get(), self.integer_goal.get())
            copy_text(self, report)
            self.status.set('Скопировано в буфер обмена')
        except ValueError as err:
            messagebox.showerror('Проверьте модель', str(err), parent=self)

    def refresh_display(self, *_):
        scale = int(self.zoom.get().strip('%'))
        self.editor.set_scale(scale)
        self.history.set_scale(scale)
        style = ttk.Style(self)
        size = max(6, round(11 * scale / 100))
        style.configure('Plan.Treeview', rowheight=max(16, round(31 * scale / 100)), font=(self.family, size))
        style.configure('Plan.Treeview.Heading', font=(self.family, size, 'bold'))
        self._show_result()
        self._update_details()
        if self.page == 'История':
            self.history.refresh()

    def _update_details(self):
        if self.details and self.details.winfo_exists():
            p = self.job.problem if self.job else self.answer.problem if self.answer else self.read_problem()
            self.details.display(p, self.integer.get(), self.integer_goal.get(), tuple(self.events), self.log,
                                 self.form.get(), int(self.zoom.get().strip('%')))

    def show_details(self):
        try:
            self.read_problem()
            if not self.details or not self.details.winfo_exists():
                self.details = Details(self)
            self._update_details()
            self.details.lift()
        except ValueError as err:
            messagebox.showerror('Проверьте модель', str(err), parent=self)

    def close(self):
        if self.teacher_window is not None and self.teacher_window.winfo_exists():
            if not self.teacher_window.request_close():
                return
        if self.allow_replace(closing=True):
            self.destroy()

    def destroy(self):
        if self.job:
            self.job.stop()
        if hasattr(self, 'poll_id'):
            self.after_cancel(self.poll_id)
        super().destroy()


if __name__ == '__main__':
    app = App()
    if '--smoke-test' in sys.argv:
        app.start(True)
        def finish_smoke():
            if app.running:
                app.after(30, finish_smoke)
            else:
                app.destroy()
        app.after(30, finish_smoke)
    app.mainloop()
    if '--smoke-test' in sys.argv and (not app.answer or app.answer.status != 'optimal' or str(app.answer.objective) != '200/3'):
        sys.exit(1)
