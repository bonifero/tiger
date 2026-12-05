"""Editable LP matrix with one native input control for the selected cell."""
import tkinter as tk
from tkinter import font as tkfont, messagebox, ttk

from model import Problem, number
from controls import Button


SIGNS = {'<=': '≤', '>=': '≥', '=': '=', '<': '<', '>': '>'}
ASCII_SIGN = {label: sign for sign, label in SIGNS.items()}
WHITE, INK, MUTED, LINE, BLUE = '#ffffff', '#17243b', '#68768b', '#e2e8f1', '#315fea'


class ModelEditor(tk.Frame):
    """Dimension controls and a scrollable table, followed by its objective row F."""

    def __init__(self, parent, on_change, *, style_name='LPMatrix.Treeview'):
        super().__init__(parent, bg=WHITE)
        self.on_change = on_change
        self.enabled = True
        self.names, self.rows = [], []
        self.custom_names = False
        self.cell = None
        self.field = None
        self.percent = 100
        self.family = getattr(self._root(), 'family', tkfont.nametofont('TkDefaultFont').actual('family'))
        self.style = ttk.Style(self)
        self.style_name = style_name
        self.style.configure(self.style_name, background=WHITE, foreground=INK,
                             fieldbackground=WHITE, borderwidth=0, relief='flat')
        self.style.map(self.style_name, background=[('selected', '#e6eeff')],
                       foreground=[('selected', INK)])
        self.style.configure(self.style_name + '.Heading', foreground=MUTED,
                             background='#f3f6fb', relief='flat', padding=2)

        bar = tk.Frame(self, bg=WHITE)
        bar.grid(row=0, column=0, columnspan=2, sticky='ew', pady=(0, 6))
        dimensions = tk.Frame(bar, bg=WHITE)
        actions = tk.Frame(bar, bg=WHITE)
        dimensions.grid(row=0, column=0, sticky='w')
        actions.grid(row=1, column=0, sticky='w', pady=(3, 0))
        self.n, self.m = tk.StringVar(self), tk.StringVar(self)
        self.controls = []
        for label, variable, limit in [('Переменных', self.n, 100), ('Ограничений', self.m, 200)]:
            tk.Label(dimensions, text=label, bg=WHITE, fg=MUTED).pack(side='left', padx=(0, 4))
            spin = ttk.Spinbox(dimensions, textvariable=variable, from_=1, to=limit, width=4,
                               command=self._apply_dimensions)
            spin.pack(side='left', padx=(0, 12))
            spin.bind('<Return>', self._apply_dimensions)
            spin.bind('<FocusOut>', self._apply_dimensions)
            self.controls.append(spin)
        self.plus = Button(actions, width=0, text='+ Строка', command=self.add_row)
        self.minus = Button(actions, width=0, text='Удалить строку', command=self.remove_row)
        for button in (self.plus, self.minus):
            button.pack(side='left', padx=(0, 5))

        def wrap_actions(event):
            single_line = event.width >= dimensions.winfo_reqwidth() + actions.winfo_reqwidth()
            actions.grid(row=0 if single_line else 1, column=1 if single_line else 0,
                         sticky='w', pady=(0 if single_line else 3, 0))

        bar.bind('<Configure>', wrap_actions)
        self.table = ttk.Treeview(self, show='tree headings', selectmode='browse',
                                  style=self.style_name, takefocus=True, height=5)
        self.table.grid(row=1, column=0, sticky='nsew')
        vertical = ttk.Scrollbar(self, orient='vertical', command=self.table.yview)
        horizontal = ttk.Scrollbar(self, orient='horizontal', command=self.table.xview)
        vertical.grid(row=1, column=1, sticky='ns')
        horizontal.grid(row=2, column=0, sticky='ew')
        self.table.configure(xscrollcommand=lambda a, b: self._scroll(horizontal, a, b),
                             yscrollcommand=lambda a, b: self._scroll(vertical, a, b))
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)
        self.table.bind('<Configure>', lambda _event: self._position())
        self.table.bind('<Button-1>', self._click)
        self.table.bind('<Return>', self._edit_selected)
        self.table.bind('<F2>', self._edit_selected)
        self.table.bind('<KeyPress>', self._type)
        self.table.bind('<<TreeviewSelect>>', lambda _event: self._buttons())
        self._bind_navigation(self.table)
        self.set_problem(Problem([0], [[0]], [0], ['<=']))

    def set_problem(self, problem):
        self.description = problem.description
        self._close_field()
        self.names = list(problem.names)
        self.custom_names = bool(problem.variable_names)
        self.rows = [[*map(str, row), SIGNS[sign], str(rhs)]
                     for row, sign, rhs in zip(problem.A, problem.signs, problem.b)]
        self.rows.append(list(map(str, problem.c)))
        self.cell = None
        self._rebuild()
        self.table.xview_moveto(0)
        self.table.yview_moveto(0)

    def get_problem(self, name, sense, *, description=None):
        self._apply_dimensions()
        def numeric(row, col):
            try:
                return number(self.rows[row][col])
            except (ValueError, ZeroDivisionError) as error:
                self._edit(row, col)
                label = 'F' if row == len(self.rows) - 1 else f'Ограничение {row + 1}'
                column = self.names[col] if col < len(self.names) else 'Правая часть'
                raise ValueError(f'{label}, {column}: введите число или дробь.') from error

        count = len(self.names)
        goal_row = len(self.rows) - 1
        return Problem([numeric(goal_row, j) for j in range(count)],
                       [[numeric(i, j) for j in range(count)] for i in range(goal_row)],
                       [numeric(i, count + 1) for i in range(goal_row)],
                       [ASCII_SIGN[row[count]] for row in self.rows[:-1]],
                       sense, name, tuple(self.names) if self.custom_names else (),
                       self.description if description is None else description)

    def set_scale(self, percent):
        self.percent = int(percent)
        self._layout()
        self._position()

    def set_enabled(self, enabled):
        self.enabled = bool(enabled)
        if not self.enabled:
            self._close_field()
        for control in self.controls:
            control.state(['!disabled' if self.enabled else 'disabled'])
        self._buttons()

    def _layout(self):
        scale = self.percent / 100
        size = max(6, round(11 * scale))
        self.font = (self.family, size)
        self.style.configure(self.style_name, rowheight=max(16, round(30 * scale)), font=self.font)
        self.style.configure(self.style_name + '.Heading', font=(self.family, size, 'bold'))
        # Ask Tk for text widths, including custom names from legacy INI files.
        measure = tkfont.Font(self, family=self.family, size=size, weight='bold').measure
        for col, title in enumerate(['Показатель', *self.names, 'Знак', 'Правая часть']):
            label = 'Ограничение 200' if col == 0 else title
            width = max(round(58 * scale), measure(label) + round(24 * scale))
            self.table.column(f'#{col}', width=width, minwidth=width, stretch=False,
                              anchor='w' if col == 0 else 'center')
        if self.field is not None:
            self.field.configure(font=self.font)

    def _rebuild(self):
        self.n.set(len(self.names))
        self.m.set(len(self.rows) - 1)
        cols = tuple(f'v{i}' for i in range(len(self.names))) + ('sign', 'rhs')
        self.table.configure(columns=cols)
        self.table.heading('#0', text='Показатель', anchor='w')
        for col, label in zip(cols, [*self.names, 'Знак', 'Правая часть']):
            self.table.heading(col, text=label, anchor='center')
        self.table.delete(*self.table.get_children())
        for i, row in enumerate(self.rows):
            goal = i == len(self.rows) - 1
            self.table.insert('', 'end', iid=str(i), text='F' if goal else f'Ограничение {i + 1}',
                              values=row, tags=('goal' if goal else 'even' if i % 2 == 0 else 'odd',))
        self.table.tag_configure('goal', background='#edf2ff', foreground=INK)
        self.table.tag_configure('odd', background='#f7f9fc')
        self._layout()
        self._buttons()

    def _apply_dimensions(self, event=None):
        if not self.enabled or not self.rows:
            return
        old_n, old_m = len(self.names), len(self.rows) - 1
        try:
            n, m = int(self.n.get()), int(self.m.get())
            if not (1 <= n <= 100 and 1 <= m <= 200):
                raise ValueError
        except ValueError:
            self.n.set(old_n)
            self.m.set(old_m)
            return
        if (n, m) == (old_n, old_m):
            return
        changes = []
        if n < old_n:
            changes.append(f'столбцы переменных {n + 1}–{old_n}')
        if m < old_m:
            changes.append(f'строки ограничений {m + 1}–{old_m}')
        if changes:
            # Restore counts before the modal dialog takes keyboard focus.
            self.n.set(old_n)
            self.m.set(old_m)
            if not messagebox.askyesno('Уменьшить таблицу?', 'Будут удалены ' + ', '.join(changes) + '.',
                                       parent=self.winfo_toplevel()):
                return
        self._close_field()
        goal = self.rows.pop()
        self.names = self.names[:n] + [f'x{i + 1}' for i in range(old_n, n)]
        extra = ['0'] * max(0, n - old_n)
        self.rows = [row[:min(old_n, n)] + extra + row[-2:] for row in self.rows[:m]]
        self.rows.extend([*(['0'] * n), '≤', '0'] for _ in range(m - len(self.rows)))
        self.rows.append(goal[:n] + extra)
        self.cell = None
        self._rebuild()
        self.on_change()

    def add_row(self):
        if self.enabled and len(self.rows) <= 200:
            self.m.set(len(self.rows))
            self._apply_dimensions()
            self._edit(len(self.rows) - 2, 0)

    def remove_row(self):
        selected = self.table.selection()
        if not self.enabled or not selected or len(self.rows) <= 2:
            return
        row = int(selected[0])
        if row >= len(self.rows) - 1:
            return
        if messagebox.askyesno('Удалить ограничение?', f'Удалить строку «Ограничение {row + 1}»?',
                               parent=self.winfo_toplevel()):
            self._close_field()
            del self.rows[row]
            self.cell = None
            self._rebuild()
            self._edit(min(row, len(self.rows) - 2), 0)
            self.on_change()

    def _buttons(self):
        selected = self.table.selection()
        removable = (self.enabled and len(self.rows) > 2 and selected
                     and int(selected[0]) < len(self.rows) - 1)
        self.minus.state(['!disabled' if removable else 'disabled'])
        self.plus.state(['!disabled' if self.enabled and len(self.rows) <= 200 else 'disabled'])

    def _scroll(self, bar, first, last):
        bar.set(first, last)
        if float(first) <= 0 and float(last) >= 1:
            bar.grid_remove()
        else:
            bar.grid()
        self._position()

    def _position(self):
        if self.field is None:
            return
        row, col = self.cell
        box = self.table.bbox(str(row), f'#{col + 1}')
        if not box:
            self.field.place_forget()
            return
        x, y, w, h = box
        self.field.place(x=x + 1, y=y + 1, width=max(1, w - 2), height=max(1, h - 2))

    def _click(self, event):
        row = self.table.identify_row(event.y)
        if not row or self.table.identify_region(event.x, event.y) not in ('cell', 'tree'):
            return
        row = int(row)
        col = int(self.table.identify_column(event.x)[1:]) - 1
        if self.enabled and 0 <= col < len(self.rows[row]):
            self._edit(row, col)
            return 'break'
        self._close_field()
        self.cell = None

    def _edit_selected(self, _event=None):
        selected = self.table.selection()
        self._edit(*(self.cell or (int(selected[0]) if selected else 0, 0)))
        return 'break'

    def _type(self, event):
        if self.enabled and event.char and event.char.isprintable() and not event.state & 0x0c:
            self._edit_selected()
            if isinstance(self.field, ttk.Entry) and not isinstance(self.field, ttk.Combobox):
                self.value.set(event.char)
                self.field.icursor('end')
            return 'break'

    def _edit(self, row, col):
        if not self.enabled:
            return
        self._close_field()
        self.cell = (row, col)
        self.table.focus(str(row))
        self.table.selection_set(str(row))
        self.table.see(str(row))
        self._reveal_column(col)
        self.original = self.rows[row][col]
        self.value = tk.StringVar(self, value=self.original)
        if col == len(self.names):
            self.field = ttk.Combobox(self.table, textvariable=self.value, values=tuple(SIGNS.values()),
                                      state='readonly', justify='center', font=self.font, takefocus=False)
        else:
            self.field = ttk.Entry(self.table, textvariable=self.value, justify='center',
                                   font=self.font, takefocus=False)
        self.value.trace_add('write', self._changed)
        self._position()
        self.field.focus_set()
        self.field.selection_range(0, 'end')
        self._bind_navigation(self.field)
        self.field.bind('<Escape>', self._revert)
        self.field.bind('<Return>', lambda _e: self._move(1, 0))

    def _reveal_column(self, col):
        widths = [self.table.column(f'#{i}', 'width') for i in range(len(self.names) + 3)]
        left, right = sum(widths[:col + 1]), sum(widths[:col + 2])
        total, visible = sum(widths), max(1, self.table.winfo_width() - 3)
        offset = round(self.table.xview()[0] * total)
        if left < offset:
            self.table.xview_moveto(left / total)
        elif right > offset + visible:
            self.table.xview_moveto(max(0, right - visible) / total)

    def _changed(self, *_):
        row, col = self.cell
        self.rows[row][col] = self.value.get()
        self.table.set(str(row), f'#{col + 1}', self.value.get())
        self.on_change()

    def _close_field(self):
        if self.field is not None:
            self.field.destroy()
            self.field = None

    def _revert(self, _event):
        if self.value.get() != self.original:
            self.value.set(self.original)
        self._close_field()
        self.table.focus_set()
        return 'break'

    def _bind_navigation(self, widget):
        for key in ('<Shift-Tab>', '<ISO_Left_Tab>'):
            widget.bind(key, lambda _e: self._tab(-1))
        widget.bind('<Tab>', lambda _e: self._tab(1))
        for key, dr, dc in [('Up', -1, 0), ('Down', 1, 0), ('Left', 0, -1), ('Right', 0, 1)]:
            if key == 'Down' and isinstance(widget, ttk.Combobox):
                continue  # Open the native sign menu.
            widget.bind(f'<{key}>', lambda _e, r=dr, c=dc: self._move(r, c))

    def _tab(self, direction):
        if not self.enabled:
            return
        if self.cell is None:
            self._edit(0, 0)
            return 'break'
        row, col = self.cell
        col += direction
        if not 0 <= col < len(self.rows[row]):
            row += direction
            if not 0 <= row < len(self.rows):
                self._close_field()
                self.cell = None
                next_widget = self.table.tk_focusNext() if direction > 0 else self.table.tk_focusPrev()
                next_widget.focus_set()
                return 'break'
            col = 0 if direction > 0 else len(self.rows[row]) - 1
        self._edit(row, col)
        return 'break'

    def _move(self, dr, dc):
        if not self.enabled:
            return
        if self.cell is None:
            return self._edit_selected()
        row, col = self.cell
        if dc and self.field is not None and not self.field.selection_present():
            cursor = self.field.index('insert')
            if (dc < 0 and cursor > 0) or (dc > 0 and cursor < len(self.value.get())):
                return  # Standard Entry binding moves the insertion point.
        row = max(0, min(len(self.rows) - 1, row + dr))
        col = max(0, min(len(self.rows[row]) - 1, col + dc))
        self._edit(row, col)
        return 'break'
