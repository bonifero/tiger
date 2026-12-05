"""Knapsack-specific input form for the shared teacher window."""
import tkinter as tk
from tkinter import ttk, messagebox

from controls import Button
from model import Problem, parse_number, fmt_number
from practicum_common.description import DescriptionEditor

WHITE, MUTED, LINE = '#ffffff', '#68768b', '#e2e8f1'


def blank_variant():
    return Problem('Новый вариант', 4, (1, 1), ((0, 0, 0), (0, 0, 0)))


class VariantEditor(tk.Frame):
    def __init__(self, parent, on_change, grid_type):
        super().__init__(parent, bg=WHITE)
        self.on_change, self.grid_type = on_change, grid_type
        self.table = None
        self.capacity = tk.StringVar(self)
        self.count = tk.StringVar(self)
        self.limit = tk.StringVar(self)
        bar = tk.Frame(self, bg=WHITE)
        bar.pack(fill='x', pady=(0, 12))
        for label, variable, low, high in [('Ёмкость B', self.capacity, 1, 200),
                                          ('Грузов', self.count, 1, 12), ('Лимит x', self.limit, 0, 200)]:
            tk.Label(bar, text=label, bg=WHITE, fg=MUTED).pack(side='left', padx=(0, 5))
            ttk.Spinbox(bar, textvariable=variable, from_=low, to=high, width=3).pack(side='left', padx=(0, 12))
            variable.trace_add('write', lambda *_: on_change())
        Button(bar, text='Применить размеры', command=self.resize).pack(side='left')
        self.description_editor = DescriptionEditor(self, on_change, Button=Button)
        self.description_editor.pack(side='bottom', fill='x', pady=(12, 0))
        self.description = self.description_editor.text
        self.table_area = tk.Frame(self, bg=WHITE)
        self.table_area.pack(fill='both', expand=True)

    @staticmethod
    def integer(raw, label, low, high):
        value = parse_number(raw)
        if value.denominator != 1 or not low <= value <= high:
            raise ValueError(f'{label}: нужно целое число от {low} до {high}.')
        return int(value)

    def load(self, problem):
        self.capacity.set(problem.capacity)
        self.count.set(len(problem.weights))
        self.applied_limit = max(problem.quantities)
        self.limit.set(self.applied_limit)
        self.description_editor.set_text(problem.description)
        labels = problem.labels or tuple(f'Груз {j+1}' for j in range(len(problem.weights)))
        rows = [[labels[j], str(w), str(len(values)-1), *map(fmt_number, values)]
                for j, (w, values) in enumerate(zip(problem.weights, problem.values))]
        self.mount(rows)

    def mount(self, rows):
        if self.table is not None:
            self.table.destroy()
        count = max(map(len, rows))
        self.table = self.grid_type(self.table_area,
                    ['Название', 'Вес a', 'Лимит', *[f'F({i})' for i in range(count-3)]],
                    [row + [None]*(count-len(row)) for row in rows],
                    editable={(r, c) for r, row in enumerate(rows) for c in range(len(row))},
                    widths=[155, 80, 85] + [75]*(count-3),
                    on_change=self.on_change, font_family=self._root().family, font_size=11)
        self.table.pack(fill='both', expand=True)

    def flush(self):
        if self.table is not None:
            self.table.commit()

    def resize(self):
        try:
            self.flush()
            count = self.integer(self.count.get(), 'Число грузов', 1, 12)
            common = self.integer(self.limit.get(), 'Лимит', 0, 200)
            rows = [[v for c, v in enumerate(row) if (r, c) in self.table.editable]
                    for r, row in enumerate(self.table.get_rows())]
            changed_common = common != self.applied_limit
            result = []
            shrinks = count < len(rows)
            for i in range(count):
                if i < len(rows):
                    row = rows[i]
                    limit = common if changed_common else self.integer(row[2], f'Лимит груза {i+1}', 0, 200)
                    values = row[3:]
                    shrinks = shrinks or len(values) > limit+1
                    result.append(row[:2] + [str(limit)] + (values + ['']*(limit+1))[:limit+1])
                else:
                    result.append([f'Груз {i+1}', '1', str(common), '0'] + ['']*common)
            if shrinks and not messagebox.askyesno('Уменьшить таблицу?',
                    'Значения за новыми границами будут удалены из черновика. Продолжить?', parent=self.winfo_toplevel()):
                return
            if result != rows:
                self.mount(result)
                self.on_change()
            self.applied_limit = max(int(row[2]) for row in result)
            self.limit.set(self.applied_limit)
        except (ValueError, TypeError) as error:
            messagebox.showerror('Проверьте размеры', str(error), parent=self.winfo_toplevel())

    def read(self, name):
        self.flush()
        rows = self.table.get_rows()
        self.table.mark_invalid(())
        capacity = self.integer(self.capacity.get(), 'Ёмкость', 1, 200)
        if self.integer(self.count.get(), 'Число грузов', 1, 12) != len(rows) or self.integer(
                self.limit.get(), 'Лимит', 0, 200) != self.applied_limit:
            raise ValueError('Нажмите «Применить размеры» и заполните новые ячейки.')
        weights, values, labels = [], [], []
        for i, row in enumerate(rows):
            labels.append(row[0].strip() or f'Груз {i+1}')
            def cell(column, read):
                try:
                    return read(row[column])
                except (ValueError, TypeError):
                    self.table.mark_invalid({(i, column)})
                    raise ValueError(f'Груз {i+1}, {self.table.columns[column]}: проверьте значение.') from None
            weights.append(cell(1, lambda raw: self.integer(raw, 'Вес', 1, 10**12)))
            limit = cell(2, lambda raw: self.integer(raw, 'Лимит', 0, 200))
            columns = [c for c in range(3, len(row)) if (i, c) in self.table.editable]
            if len(columns) != limit+1:
                self.table.mark_invalid({(i, 2)})
                raise ValueError(f'Груз {i+1}: примените размеры после изменения лимита.')
            numbers = tuple(cell(c, parse_number) for c in columns)
            for c, number in zip(columns, numbers):
                if number < 0 or (c == 3 and number != 0):
                    self.table.mark_invalid({(i, c)})
                    raise ValueError('Ценности должны быть неотрицательными, F(0) должна быть равна 0.')
            values.append(numbers)
        return Problem(name, capacity, tuple(weights), tuple(values), tuple(labels),
                       self.description_editor.get_text())
