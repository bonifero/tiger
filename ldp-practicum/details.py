"""Read-only inspection of a problem and the solver's actual iteration snapshots."""
import tkinter as tk
from decimal import Decimal, localcontext
from fractions import Fraction
from tkinter import font as tkfont, ttk

from controls import Button


BG = '#f3f5f9'
WHITE = '#ffffff'
INK = '#17243b'
MUTED = '#68768b'
LINE = '#e2e8f1'
PALE = '#edf2ff'
SIGNS = {'<=': '≤', '>=': '≥'}


def format_number(value, number_format='Дроби'):
    if value is None:
        return '—'
    value = Fraction(value)
    if value.denominator == 1:
        return str(value.numerator)
    if number_format == 'Десятичные':
        with localcontext() as ctx:
            ctx.prec = 12
            decimal = Decimal(value.numerator) / Decimal(value.denominator)
            return str(decimal.normalize()).replace('.', ',')
    if number_format == 'Смешанные':
        whole, remainder = divmod(abs(value.numerator), value.denominator)
        if whole:
            sign = '-' if value < 0 else ''
            return f'{sign}{whole} {remainder}/{value.denominator}'
    return str(value)


def expression(coefficients, names):
    terms = []
    for value, name in zip(coefficients, names):
        if value == 0:
            continue
        coefficient = '' if abs(value) == 1 else format_number(abs(value)) + '·'
        sign = (' − ' if value < 0 else ' + ') if terms else ('−' if value < 0 else '')
        terms.append(f'{sign}{coefficient}{name}')
    return ''.join(terms) or '0'


def model_text(problem, integer=False, goal=False):
    lines = [problem.name, '', f'F = {expression(problem.c, problem.names)} → {problem.sense}', '']
    if problem.description:
        lines[2:2] = [problem.description, '']
    for row, sign, rhs in zip(problem.A, problem.signs, problem.b):
        lines.append(f'{expression(row, problem.names)} {SIGNS.get(sign, sign)} {rhs}')
    domain = 'ℤ' if integer else 'ℝ'
    lines.extend(['', f'{", ".join(problem.names)} ∈ {domain}, все переменные ≥ 0'])
    if integer and goal:
        lines.append('F ∈ ℤ')
    return '\n'.join(lines)


class Details(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent, background=BG)
        self.title('Подробности вычисления')
        self.transient(parent)
        self.geometry(f'{min(960, self.winfo_screenwidth()-60)}x{min(620, self.winfo_screenheight()-100)}')
        self.minsize(420, 290)
        self.family = getattr(parent, 'family', tkfont.nametofont('TkDefaultFont').actual('family'))
        self.body_font = tkfont.Font(self, family=self.family, size=11)
        self.heading_font = tkfont.Font(self, family=self.family, size=11, weight='bold')
        self.events = ()
        self.table_rows = []
        self.number_format = 'Дроби'
        self.bind('<Escape>', lambda _: self.destroy())

        toolbar = tk.Frame(self, bg=BG)
        toolbar.pack(fill='x', padx=16, pady=(12, 8))
        tk.Label(toolbar, text='Подробности вычисления', bg=BG, fg=INK,
                 font=(self.family, 15, 'bold')).pack(side='left')
        Button(toolbar, text='Копировать', command=self.copy_page).pack(side='right')
        self.pages = ttk.Notebook(self)
        self.pages.pack(fill='both', expand=True, padx=16, pady=(0, 14))
        self.model = self._text_tab('Модель')
        self.steps = tk.Frame(self.pages, bg=WHITE)
        self.pages.add(self.steps, text='Симплекс-таблица')
        self.journal = self._text_tab('Журнал')

        chooser = tk.Frame(self.steps, bg=WHITE)
        chooser.pack(fill='x', padx=10, pady=10)
        tk.Label(chooser, text='Шаг', font=self.body_font, bg=WHITE, fg=INK).pack(side='left', padx=(0, 8))
        self.choice = ttk.Combobox(chooser, state='readonly', font=self.body_font)
        self.choice.pack(side='left', fill='x', expand=True)
        self.choice.bind('<<ComboboxSelected>>', self._show_step)
        table_area = tk.Frame(self.steps, bg=WHITE)
        table_area.pack(fill='both', expand=True, padx=10)
        self.table_style = 'LabTwoDetails.Treeview'
        self.table = ttk.Treeview(table_area, show='headings', selectmode='extended', style=self.table_style)
        self.table.tag_configure('pivot', background=PALE)
        self.table.tag_configure('objective', background=BG)
        self._scrollable(table_area, self.table, horizontal=True)
        self.caption = tk.StringVar(self)
        tk.Label(self.steps, textvariable=self.caption, bg=WHITE, fg=MUTED, font=self.body_font,
                 anchor='w').pack(fill='x', padx=10, pady=8)
        for shortcut in ('<Control-c>', '<Command-c>'):
            self.table.bind(shortcut, self._copy_table)

    def _text_tab(self, label):
        page = tk.Frame(self.pages, bg=WHITE)
        self.pages.add(page, text=label)
        field = tk.Text(page, wrap='word', fg=INK, bg=WHITE, font=self.body_font, padx=12,
                        pady=12, borderwidth=0, highlightthickness=0, selectbackground='#cbd9ff',
                        selectforeground=INK, state='disabled', exportselection=False)
        self._scrollable(page, field)
        return field

    @staticmethod
    def _scrollable(parent, widget, horizontal=False):
        parent.rowconfigure(0, weight=1)
        parent.columnconfigure(0, weight=1)
        widget.grid(row=0, column=0, sticky='nsew')
        vertical = ttk.Scrollbar(parent, orient='vertical', command=widget.yview)
        vertical.grid(row=0, column=1, sticky='ns')
        widget.configure(yscrollcommand=vertical.set)
        if horizontal:
            bar = ttk.Scrollbar(parent, orient='horizontal', command=widget.xview)
            bar.grid(row=1, column=0, sticky='ew')
            widget.configure(xscrollcommand=bar.set)

    @staticmethod
    def _set_text(widget, content):
        widget.configure(state='normal')
        widget.delete('1.0', 'end')
        widget.insert('1.0', content)
        widget.configure(state='disabled')

    def display(self, problem, integer, goal, events, log, number_format, scale):
        previous = self.choice.current()
        selected = self.events[previous] if 0 <= previous < len(self.events) - 1 else None
        self.events = tuple(events)
        self.number_format = number_format
        size = max(6, round(11 * scale / 100))
        self.body_font.configure(size=size)
        self.heading_font.configure(size=size)
        style = ttk.Style(self)
        style.configure(self.table_style, font=self.body_font, foreground=INK, background=WHITE,
                        fieldbackground=WHITE, rowheight=self.body_font.metrics('linespace') + max(5, size))
        style.configure(self.table_style + '.Heading', font=self.heading_font, background=BG, foreground=INK)
        self._set_text(self.model, model_text(problem, integer, goal))
        self._set_text(self.journal, log if isinstance(log, str) else '\n'.join(log))
        self.choice.configure(values=[f'{i}. {event.title}' for i, event in enumerate(self.events, 1)])
        if self.events:
            index = next((i for i, event in enumerate(self.events) if event is selected), len(self.events)-1)
            self.choice.current(index)
        else:
            self.choice.set('')
        self._show_step()

    def _show_step(self, _event=None):
        self.table.delete(*self.table.get_children())
        self.table_rows = []
        idx = self.choice.current()
        if idx < 0 or not self.events[idx].rows:
            self.table.configure(columns=())
            self.caption.set('Для этого шага таблицы нет.' if idx >= 0 else 'Шаги появятся после начала расчёта.')
            return
        event = self.events[idx]
        headers = ['Базис', *event.names, 'b']
        column_ids = [f'c{i}' for i in range(len(headers))]
        self.table.configure(columns=column_ids)
        self.table_rows.append(headers)
        widths = [self.heading_font.measure(h) for h in headers]
        width_cache = {}
        for i, row in enumerate(event.rows):
            basic = event.names[event.basis[i]] if i < len(event.basis) else 'Оценки'
            cells = [basic, *(format_number(value, self.number_format) for value in row)]
            tags = ('objective',) if i == len(event.basis) else ()
            if event.pivot is not None and event.pivot[0] == i:
                tags = ('pivot',)
            self.table.insert('', 'end', iid=str(i), values=cells, tags=tags)
            self.table_rows.append(cells)
            for j, cell in enumerate(cells):
                if cell not in width_cache:
                    width_cache[cell] = self.body_font.measure(cell)
                widths[j] = max(widths[j], width_cache[cell])
        for key, title, width in zip(column_ids, headers, widths):
            self.table.heading(key, text=title)
            self.table.column(key, width=max(self.body_font.measure('00000'), width) + 22,
                              minwidth=20, stretch=False, anchor='center')
        caption = f'Итерация {event.iteration}   ·   Отсечений {event.cuts}'
        if event.pivot is not None:
            row, col = event.pivot
            caption += f'   ·   Поворот в строке {row + 1}, столбец {event.names[col]}'
        self.caption.set(caption)

    def _copy(self, text):
        if text:
            self.clipboard_clear()
            self.clipboard_append(text)

    def _copy_table(self, _event=None):
        if self.table_rows:
            indices = [int(i) + 1 for i in self.table.selection()]
            rows = [self.table_rows[0], *(self.table_rows[i] for i in indices)] if indices else self.table_rows
            self._copy('\n'.join('\t'.join(row) for row in rows))
        return 'break'

    def copy_page(self):
        tab = self.pages.index('current')
        if tab == 1:
            return self._copy_table()
        field = self.model if tab == 0 else self.journal
        selected = field.tag_ranges('sel')
        self._copy(field.get(*selected) if selected else field.get('1.0', 'end-1c'))
