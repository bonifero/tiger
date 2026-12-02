"""Completed runs are immutable. Reopening one creates an editable working copy."""
from dataclasses import dataclass
import tkinter as tk
from tkinter import messagebox, ttk

from branch_graph import BranchGraph
from controls import Button, Card
from details import expression, format_number, model_text
from model import Problem


STATUS = {
    'optimal': 'Оптимум', 'infeasible': 'Нет допустимого решения',
    'unbounded': 'Целевая функция не ограничена', 'limit': 'Достигнут лимит',
    'undetermined': 'Целочисленный статус не установлен', 'stopped': 'Остановлено',
    'error': 'Ошибка вычисления',
}
SIGNS = {'<=': '≤', '>=': '≥'}


@dataclass(frozen=True)
class Run:
    id: int
    parent: int | None
    problem: Problem
    integer: bool
    goal: bool
    status: str
    note: str
    x: tuple
    objective: object
    events: tuple
    log: tuple

    @property
    def integral(self):
        return self.status == 'optimal' and all(v.denominator == 1 for v in self.x)

    def report(self, form):
        heading = f'Расчёт G{self.id}'
        if self.parent is not None:
            heading += f'\nРодитель: G{self.parent} · {self.note}'
        lines = [heading, '', model_text(self.problem, self.integer, self.goal), '', STATUS[self.status]]
        if self.status == 'optimal':
            lines.extend(f'{name} = {format_number(value, form)}' for name, value in zip(self.problem.names, self.x))
            lines.append(f'F = {format_number(self.objective, form)}')
            lines.append('Целый план' if self.integral else 'Дробный план')
        elif self.log:
            lines.append(self.log[-1])
        return '\n'.join(lines)


def change_note(parent, p, integer, goal):
    if parent is None:
        return 'Исходная задача'
    old = parent.problem
    count = len(old.b)
    if old.c == p.c and old.sense == p.sense and old.names == p.names and (
            old.A == p.A[:count] and old.b == p.b[:count] and old.signs == p.signs[:count]):
        if len(p.b) > count:
            return ', '.join(f'{expression(row, p.names)} {SIGNS.get(s, s)} {b}'
                             for row, s, b in zip(p.A[count:], p.signs[count:], p.b[count:]))
        if (parent.integer, parent.goal) != (integer, goal):
            return 'Изменён режим расчёта'
        return 'Повторный расчёт'
    return 'Изменена модель'


def copy_text(widget, text):
    if text:
        widget.clipboard_clear()
        widget.clipboard_append(text)


class History(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg='#f3f5f9')
        self.app = app
        self.table_percent = 100
        self.only_integer = tk.BooleanVar(self)
        top = tk.Frame(self, bg=self['bg'])
        top.pack(fill='x', pady=(0, 14))
        app.label(top, 'История расчётов', size=22, bold=True).pack(side='left')
        ttk.Checkbutton(top, text='Только целые планы', variable=self.only_integer,
                        command=self.refresh).pack(side='right')
        card = Card(self)
        content = ttk.Panedwindow(card, orient='horizontal')
        content.pack(fill='both', expand=True, padx=12, pady=12)
        self.views = ttk.Notebook(content, style='Reference.TNotebook')
        left = tk.Frame(self.views, bg='white')
        self.graph = BranchGraph(self.views, self.select_run, self.open_node, self.draw_graph)
        self.views.add(left, text='Таблица')
        self.views.add(self.graph, text='Граф ветвей')
        self.views.bind('<<NotebookTabChanged>>', lambda e: self.draw_graph())
        right = tk.Frame(content, bg='white')
        content.add(self.views, weight=3)
        content.add(right, weight=2)
        self.list = ttk.Treeview(left, height=3, style='RunHistory.Treeview', columns=('variant', 'status', 'value'), selectmode='browse')
        for col, title, size in [('#0', 'Узел', 80), ('variant', 'Задача', 170), ('status', 'Статус', 120), ('value', 'F', 84)]:
            self.list.heading(col, text=title, anchor='w')
            self.list.column(col, width=size, minwidth=45, stretch=(col != '#0'))
        scroll = ttk.Scrollbar(left, command=self.list.yview)
        scroll.grid(row=0, column=1, sticky='ns')
        horizontal = ttk.Scrollbar(left, orient='horizontal', command=self.list.xview)
        def set_xview(first, last):
            if float(first) <= 0 and float(last) >= 1:
                horizontal.grid_remove()
            else:
                horizontal.grid(row=1, column=0, sticky='ew')
            horizontal.set(first, last)
        self.list.configure(yscrollcommand=scroll.set, xscrollcommand=set_xview)
        self.list.grid(row=0, column=0, sticky='nsew')
        left.columnconfigure(0, weight=1)
        left.rowconfigure(0, weight=1)
        self.list.bind('<<TreeviewSelect>>', lambda e: self.preview())
        self.list.bind('<Double-1>', lambda e: self.open())
        self.list.bind('<Return>', lambda e: self.open())
        self.text = tk.Text(right, width=25, height=5, wrap='word', font=(app.family, 11), padx=14, pady=10,
                            highlightthickness=0, borderwidth=0, bg='white', fg='#17243b',
                            selectbackground='#c6d9ff', selectforeground='#17243b', state='disabled')
        scroll = ttk.Scrollbar(right, command=self.text.yview)
        scroll.pack(side='right', fill='y')
        self.text.configure(yscrollcommand=scroll.set)
        self.text.pack(fill='both', expand=True)
        actions = tk.Frame(self, bg=self['bg'])
        actions.pack(side='bottom', fill='x', pady=(12, 0))
        card.pack(fill='both', expand=True)
        self.buttons = []
        for title, action in [('Открыть расчёт', self.open), ('Создать ветвь', self.branch), ('Копировать', self.copy)]:
            button = Button(actions, text=title, command=action)
            button.pack(side='left', padx=(0, 8))
            self.buttons.append(button)
        self.clear_button = Button(actions, text='Очистить историю', width=0,
                                   style='Danger.TButton', command=self.clear)
        self.clear_button.pack(side='right')
        self.delete_button = Button(actions, text='Удалить ветвь', width=0,
                                    style='Danger.TButton', command=self.delete_branch)
        self.delete_button.pack(side='right', padx=8)
        for shortcut in ('<Control-c>', '<Command-c>'):
            self.list.bind(shortcut, lambda e: self.copy())
            self.graph.canvas.bind(shortcut, lambda e: self.copy())

    def set_scale(self, percent):
        if self.table_percent != percent:
            self.table_percent = percent
            self.graph.zoom_percent = percent
        size = max(6, round(11 * percent / 100))
        style = ttk.Style(self)
        style.configure('RunHistory.Treeview', rowheight=max(16, round(31 * percent / 100)),
                        font=(self.app.family, size))
        style.configure('RunHistory.Treeview.Heading', font=(self.app.family, size, 'bold'))
        for col, width in [('#0', 80), ('variant', 170), ('status', 120), ('value', 84)]:
            self.list.column(col, width=round(width * percent / 100))
        self.text.configure(font=(self.app.family, size))

    def selected(self):
        ids = self.list.selection()
        return self.app.runs.get(int(ids[0])) if ids else None

    def refresh(self, selected=None):
        old = self.selected()
        if selected is None and old:
            selected = old.id
        self.list.delete(*self.list.get_children())
        last = None
        for run in self.app.runs.values():
            if self.only_integer.get() and not run.integral:
                continue
            parent = str(run.parent) if run.parent is not None and self.list.exists(str(run.parent)) else ''
            last = str(run.id)
            self.list.insert(parent, 'end', iid=last, text=f'G{run.id}', open=True,
                             values=(run.problem.name, STATUS[run.status], self.app.fmt(run.objective)))
        item = str(selected) if selected is not None and self.list.exists(str(selected)) else last
        if item is not None:
            self.list.selection_set(item)
            self.list.see(item)
        self.draw_graph()
        self.preview()

    def draw_graph(self, *, reveal=True):
        if self.views.select() != str(self.graph):
            return
        runs = [r for r in self.app.runs.values() if self.list.exists(str(r.id))]
        self.graph.draw(runs, self.app.fmt, STATUS, self.app.family)
        selected = self.selected()
        self.graph.highlight(selected.id if selected else None, reveal=reveal)

    def select_run(self, run_id):
        self.list.selection_set(str(run_id))
        self.list.see(str(run_id))
        self.preview()

    def open_node(self, run_id):
        self.select_run(run_id)
        self.open()

    def preview(self):
        selected = self.selected()
        if self.views.select() == str(self.graph):
            self.graph.highlight(selected.id if selected else None)
        body = selected.report(self.app.form.get()) if selected else (
            'Нет расчётов с целым планом.' if self.only_integer.get() else 'Здесь появятся модель и результат каждого расчёта.')
        self.text.configure(state='normal')
        self.text.delete('1.0', 'end')
        self.text.insert('1.0', body)
        self.text.configure(state='disabled')
        self.clear_button.state(['!disabled' if self.app.runs else 'disabled'])
        for button in (*self.buttons, self.delete_button):
            button.state(['!disabled'] if selected else ['disabled'])

    def clear(self):
        if self.app.runs and messagebox.askyesno('Очистить историю?',
                'Удалить все расчёты и ветви, включая скрытые фильтром?', parent=self):
            self.app.remove_history()

    def delete_branch(self):
        run = self.selected()
        if run and messagebox.askyesno('Удалить ветвь?',
                f'Удалить G{run.id} и все его дочерние узлы, включая скрытые фильтром?', parent=self):
            self.app.remove_history(run.id)

    def open(self):
        if self.selected():
            self.app.restore(self.selected())

    def branch(self):
        if self.selected():
            self.app.branch_dialog(self.selected())

    def copy(self):
        if self.selected():
            copy_text(self, self.selected().report(self.app.form.get()))
        return 'break'
