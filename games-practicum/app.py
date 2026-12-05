"""Игры · Практикум. Offline Windows desktop application (Python/Tk)."""
import sys
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from number_format import answer_text, calculation_text, editable_number, rounded_answer, vector_text
from solver import number
from lesson import Lesson, PHASE_TITLES
from presets import PRESETS
from variant_files import Game, read_variant, save_variant, load_catalogue, variants_directory, append_variant

BG = '#f3f5f9'
INK = '#17243b'
MUTED = '#66758d'
NAVY = '#12233c'
BLUE = '#315fea'
GREEN = '#087f69'
RED = '#b33c41'
LINE = '#dce3ee'
FONT = 'Segoe UI'

NAV_ITEMS = ['01   Условие', '02   Нижняя/верхняя цена', '03   Седловая точка',
             '04   Стратегии игры', '05   Цена игры', '06   Вероятности', '07   Результат']


def label(parent, text='', size=11, color=INK, bold=False, bg='white', **kw):
    return tk.Label(parent, text=text, font=(FONT, size, 'bold' if bold else 'normal'),
                     fg=color, bg=bg, **kw)


class ScrollArea(tk.Frame):
    def __init__(self, parent, bg='white'):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self.canvas.create_window(0, 0, anchor='nw', window=self.inner)
        self.v = ttk.Scrollbar(self, orient='vertical', command=self.canvas.yview)
        self.h = ttk.Scrollbar(self, orient='horizontal', command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=self.v.set, xscrollcommand=self.h.set)
        self.canvas.grid(row=0, column=0, sticky='nsew')
        self.v.grid(row=0, column=1, sticky='ns')
        self.h.grid(row=1, column=0, sticky='ew')
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.inner.bind('<Configure>', self.update_scrollregion)
        self.canvas.bind('<Configure>', self.update_scrollregion)

    def update_scrollregion(self, event):
        width = max(self.inner.winfo_reqwidth(), self.canvas.winfo_width())
        height = max(self.inner.winfo_reqheight(), self.canvas.winfo_height())
        self.canvas.configure(scrollregion=(0, 0, width, height))


class MatrixArea(ScrollArea):
    def __init__(self, parent):
        super().__init__(parent)
        self.cells = tk.Frame(self.inner, bg='white')
        self.cells.pack(anchor='nw')

    def resize(self, percent):
        factor = percent / 100
        size = max(6, round(11 * factor))
        ttk.Style(self).configure('Matrix.TEntry', padding=round(7 * factor))
        for cell in self.cells.winfo_children():
            position = cell.grid_info()
            row, col = position['row'], position['column']
            if isinstance(cell, ttk.Entry):
                base_width = 12 if col == 0 else 10 if row == 0 else 8
                width = max(1, round(base_width * min(1, 11 * factor / size)))
                cell.configure(font=(FONT, size), width=width, style='Matrix.TEntry')
                cell.grid_configure(padx=round(4 * factor), pady=round(4 * factor))
            else:
                weight = 'bold' if (row == 0) != (col == 0) else 'normal'
                cell.configure(font=(FONT, size, weight), padx=round(10 * factor), pady=round(9 * factor))


class App:
    def __init__(self, root):
        self.root = root
        self.lesson = None
        self.feedback = ''
        self.feedback_ok = True
        self.variants_dir = variants_directory()
        self.variants = PRESETS.copy()
        self.sources = {}
        self.selected = None
        startup_error = ''
        if self.variants_dir.exists():
            try:
                self.variants, self.sources = load_catalogue(self.variants_dir)
            except ValueError as error:
                startup_error = f'{error} Открыты встроенные варианты.'
        root.title('Игры · Практикум')
        root.geometry('1280x850')
        root.minsize(1050, 720)
        root.configure(bg=BG)
        style = ttk.Style(root)
        style.theme_use('clam')
        style.configure('.', font=(FONT, 11))
        style.configure('TButton', padding=(14, 10), background='#edf1f8', foreground=INK, borderwidth=0)
        style.map('TButton', background=[('active', '#e0e7f3')])
        style.configure('Primary.TButton', background=BLUE, foreground='white', padding=(16, 11))
        style.map('Primary.TButton', background=[('active', '#244ed1'), ('disabled', '#9bafd9')])
        style.configure('TEntry', padding=7, fieldbackground='white', bordercolor=LINE)
        style.configure('TCombobox', padding=7, fieldbackground='white')
        style.configure('TNotebook', background=BG, borderwidth=0)
        style.configure('TNotebook.Tab', padding=(8, 10), background=BG, font=(FONT, 10))
        style.map('TNotebook.Tab', background=[('selected', 'white')], foreground=[('selected', BLUE)])
        self.sidebar = tk.Frame(root, bg=NAVY, width=220)
        self.sidebar.pack(side='left', fill='y')
        self.sidebar.pack_propagate(False)
        label(self.sidebar, 'ИГРЫ', size=28, bold=True, color='white', bg=NAVY).pack(anchor='w', padx=25, pady=(27, 0))
        label(self.sidebar, 'П Р А К Т И К У М', size=9, color='#93a8c6', bg=NAVY).pack(anchor='w', padx=27, pady=(0, 32))
        label(self.sidebar, 'МАТРИЧНЫЕ ИГРЫ', size=8, color='#8298b6', bg=NAVY).pack(anchor='w', padx=25, pady=(0, 14))
        self.nav = []
        for title in NAV_ITEMS:
            item = label(self.sidebar, title, size=11, color='#aabbd2', bg=NAVY, anchor='w', padx=15, pady=13)
            item.pack(fill='x', padx=10, pady=3)
            self.nav.append(item)
        label(self.sidebar, 'Лабораторная работа № 4\n\nСмешанные стратегии.\nСведение к ЛП.',
              size=10, color='#93a8c6', bg=NAVY, justify='left').pack(side='bottom', anchor='w', padx=25, pady=28)
        self.main = tk.Frame(root, bg=BG)
        self.main.pack(side='left', fill='both', expand=True)
        self.header = tk.Frame(self.main, bg=BG)
        self.header.pack(fill='x', padx=28, pady=(24, 16))
        label(self.header, 'Матричные игры', size=23, bold=True, bg=BG).pack(side='left')
        self.new_button = ttk.Button(self.header, text='Новая задача', command=self.setup)
        self.zoom = 100
        self.zoom_text = tk.StringVar(root, value='100%')
        toolbar = tk.Frame(self.main, bg=BG)
        toolbar.pack(fill='x', padx=28, pady=(0, 8))
        label(toolbar, 'Масштаб таблицы', size=10, bg=BG).pack(side='left', padx=(0, 10))
        self.zoom_minus = ttk.Button(toolbar, text='−', width=3, command=lambda: self.change_zoom(self.zoom - 10))
        self.zoom_minus.pack(side='left')
        zoom_input = ttk.Combobox(toolbar, textvariable=self.zoom_text, width=7,
                                  values=('50%', '75%', '100%', '125%', '150%', '200%'))
        zoom_input.pack(side='left', padx=6)
        for event in ('<Return>', '<<ComboboxSelected>>', '<FocusOut>'):
            zoom_input.bind(event, self.apply_zoom)
        self.zoom_plus = ttk.Button(toolbar, text='+', width=3, command=lambda: self.change_zoom(self.zoom + 10))
        self.zoom_plus.pack(side='left')
        ttk.Button(toolbar, text='По ширине', command=self.fit_width).pack(side='left', padx=8)
        root.bind('<Control-Key-0>', self.reset_zoom)
        # Handle a wheel event before an Entry, Combobox or Scrollbar class can consume it.
        root.bind_class('PracticumWheel', '<MouseWheel>', self.scroll_under_pointer)
        root.bind('<Map>', self.register_wheel_target, add='+')
        self.body = tk.Frame(self.main, bg=BG)
        self.body.pack(fill='both', expand=True, padx=28, pady=(0, 22))
        self.setup()
        if startup_error:
            self.setup_error(startup_error)

    def apply_zoom(self, event=None):
        try:
            value = int(self.zoom_text.get().strip().removesuffix('%').strip())
            if not 10 <= value <= 200:
                raise ValueError
        except ValueError:
            self.zoom_text.set(f'{self.zoom}%')
            self.root.bell()
        else:
            self.change_zoom(value)
        return 'break'

    def reset_zoom(self, event=None):
        self.change_zoom(100)
        return 'break'

    def change_zoom(self, value, anchor=(0, 0)):
        value = max(10, min(200, value))
        self.zoom_text.set(f'{value}%')
        if value == self.zoom:
            return
        canvas = self.table.canvas
        cells = self.table.cells
        self.root.update_idletasks()
        x, y = anchor
        if cells.winfo_width() <= canvas.winfo_width():
            x = 0
        if self.table.inner.winfo_height() <= canvas.winfo_height():
            y = 0
        # The description above the preview matrix keeps its original size.
        top = cells.winfo_y()
        old_y = canvas.canvasy(y)
        fx = max(0, canvas.canvasx(x)) / max(1, cells.winfo_width())
        fy = max(0, old_y - top) / max(1, cells.winfo_height())
        self.zoom = value
        self.zoom_minus.state(['disabled'] if value == 10 else ['!disabled'])
        self.zoom_plus.state(['disabled'] if value == 200 else ['!disabled'])
        self.table.resize(value)
        self.root.update_idletasks()
        target_y = old_y if old_y < top else cells.winfo_y() + fy * cells.winfo_height()
        canvas.xview_moveto(max(0, fx * cells.winfo_width() - x) / max(1, self.table.inner.winfo_width()))
        canvas.yview_moveto(max(0, target_y - y) / max(1, self.table.inner.winfo_height()))

    def register_wheel_target(self, event):
        widget = event.widget
        if isinstance(widget, tk.Misc) and 'PracticumWheel' not in widget.bindtags():
            widget.bindtags(('PracticumWheel', *widget.bindtags()))

    def scroll_under_pointer(self, event):
        try:
            target = self.root.winfo_containing(event.x_root, event.y_root)
        except KeyError:
            return  # Tk manages the private widgets in an open combobox list.
        if target is None or target.winfo_toplevel() != self.root or not event.delta:
            return
        owner = target
        while owner is not None and not isinstance(owner, (ScrollArea, tk.Text)):
            if owner is getattr(self, 'logbar', None):
                owner = self.log
                break
            owner = owner.master
        if owner is None:
            return
        direction = 1 if event.delta > 0 else -1
        if event.state & 0x4:
            if isinstance(owner, MatrixArea):
                canvas = owner.canvas
                anchor = (event.x_root - canvas.winfo_rootx(), event.y_root - canvas.winfo_rooty())
                self.change_zoom(self.zoom + direction * 10, anchor)
            return 'break'
        view = owner.canvas if isinstance(owner, ScrollArea) else owner
        horizontal = event.state & 0x1 or (isinstance(owner, ScrollArea) and target is owner.h)
        if not horizontal and isinstance(owner, MatrixArea) and view.yview() == (0.0, 1.0):
            horizontal = True
        first, last = view.xview() if horizontal else view.yview()
        if (direction > 0 and first > 0) or (direction < 0 and last < 1):
            scroll = view.xview_scroll if horizontal else view.yview_scroll
            steps = max(1, abs(event.delta) // 120)
            scroll(-direction * steps * (3 if isinstance(view, tk.Text) else 1), 'units')
        return 'break'

    def fit_width(self):
        if self.lesson:
            self.notebook.select(self.table)
        self.root.update_idletasks()
        if not self.table.cells.winfo_children():
            return
        canvas = self.table.canvas
        low, high = 10, 200
        while low < high:
            middle = (low + high + 1) // 2
            self.table.resize(middle)
            self.root.update_idletasks()
            if self.table.cells.winfo_reqwidth() <= canvas.winfo_width():
                low = middle
            else:
                high = middle - 1
        self.table.resize(low)
        self.change_zoom(low)
        canvas.xview_moveto(0)
        canvas.yview_moveto(0)

    def activate_nav(self, index):
        for k, item in enumerate(self.nav):
            item.configure(bg='#253e61' if k == index else NAVY, fg='white' if k == index else '#aabbd2')

    def clear(self):
        for widget in self.body.winfo_children():
            widget.destroy()

    # ---------------------------------------------------------------- setup
    def setup(self):
        if self.lesson and self.lesson.phase != 'done':
            self._confirm_reset()
            return
        self._setup()

    def _confirm_reset(self):
        dialog = tk.Toplevel(self.root)
        dialog.withdraw()
        dialog.title('Новая задача')
        dialog.transient(self.root)
        dialog.configure(bg='white')
        dialog.resizable(False, False)
        label(dialog, 'Начать новую задачу?', size=16, bold=True).pack(padx=28, pady=(25, 12))
        label(dialog, 'Текущий учебный сеанс будет завершён.\nИсходные файлы приложения не изменяются.',
              justify='left').pack(padx=28, pady=(0, 20))
        buttons = tk.Frame(dialog, bg='white')
        buttons.pack(padx=24, pady=(0, 24))
        ttk.Button(buttons, text='Продолжить решение', command=dialog.destroy).pack(side='left', padx=5)
        ttk.Button(buttons, text='Новая задача', style='Primary.TButton',
                   command=lambda: (dialog.destroy(), self._setup())).pack(side='left', padx=5)
        dialog.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - dialog.winfo_reqwidth()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - dialog.winfo_reqheight()) // 2
        dialog.geometry(f'{x:+d}{y:+d}')
        dialog.deiconify()
        dialog.grab_set()

    def _setup(self):
        self.lesson = None
        self.clear()
        self.activate_nav(0)
        self.new_button.pack_forget()
        label(self.body, 'Выберите вариант', size=15, bold=True, bg=BG).pack(anchor='w', pady=(0, 10))
        bar = tk.Frame(self.body, bg='white', padx=12, pady=12)
        bar.pack(fill='x')
        self.variant_picker(bar, self.preview)
        ttk.Button(bar, text='Загрузить варианты…', command=self.open_variants).pack(side='left', padx=6)
        ttk.Button(bar, text='Редактировать варианты', command=self.show_editor).pack(side='left')
        ttk.Button(self.body, text='Встроенные варианты', command=self.use_presets).pack(anchor='w', pady=8)
        self.table = MatrixArea(self.body)
        self.preview_description = label(self.table.inner, '', wraplength=670, justify='left', padx=10, pady=10)
        self.preview_description.pack(before=self.table.cells, anchor='w')
        self.table.canvas.bind('<Configure>', lambda event: self.preview_description.configure(
            wraplength=max(1, event.width - 22)), add='+')
        self.setup_note = label(self.body, '', bg=BG, wraplength=700)

        self.start_button = ttk.Button(self.body, text='Приступить к решению →', style='Primary.TButton',
                                       command=self.start)
        self.start_button.pack(side='bottom', anchor='e')
        self.setup_note.pack(side='bottom', anchor='w', pady=6)
        self.table.pack(fill='both', expand=True)
        self.preview()

    def variant_picker(self, bar, on_select):
        self.preset = ttk.Combobox(bar, values=list(self.variants), state='readonly', width=34)
        self.selected = self.selected if self.selected in self.variants else next(iter(self.variants), '')
        self.preset.set(self.selected)
        self.preset.pack(side='left', fill='x', expand=True)
        self.preset.bind('<<ComboboxSelected>>', lambda event: on_select())

    def preview(self):
        self.selected = self.preset.get()
        for widget in self.table.cells.winfo_children():
            widget.destroy()
        game = self.variants.get(self.selected)
        self.start_button.configure(state='normal' if game else 'disabled')
        self.preview_description.configure(text=game.description if game else '')
        if game:
            self.draw_matrix(self.table.cells, game)
        self.table.canvas.xview_moveto(0)
        self.table.canvas.yview_moveto(0)

    def use_presets(self):
        self.variants = PRESETS.copy()
        self.sources = {}
        self._setup()

    def show_editor(self):
        self.clear()
        label(self.body, 'Редактор вариантов', size=15, bold=True, bg=BG).pack(anchor='w')
        picker = tk.Frame(self.body, bg=BG)
        picker.pack(fill='x', pady=6)
        self.variant_picker(picker, self.load_preset)
        ttk.Button(picker, text='Открыть файл…', command=self.open_variant).pack(side='left', padx=6)
        ttk.Button(picker, text='На главную', command=self._setup).pack(side='left')
        bar = tk.Frame(self.body, bg='white', padx=10, pady=6)
        bar.pack(fill='x', pady=4)
        label(bar, 'Строк (А)').grid(row=0, column=2, padx=(0, 5))
        self.rows = ttk.Spinbox(bar, from_=1, to=8, width=3)
        self.rows.set('3')
        self.rows.grid(row=0, column=3, padx=(0, 10))
        label(bar, 'Столбцов (B)').grid(row=0, column=4, padx=(0, 5))
        self.cols = ttk.Spinbox(bar, from_=1, to=8, width=3)
        self.cols.set('3')
        self.cols.grid(row=0, column=5, padx=(0, 8))
        ttk.Button(bar, text='Новая таблица', command=self.create_empty).grid(row=0, column=6)
        names = tk.Frame(self.body, bg=BG)
        names.pack(fill='x', pady=5)
        label(names, 'Название', bg=BG).pack(side='left', padx=(0, 8))
        self.name_entry = ttk.Entry(names)
        self.name_entry.pack(side='left', fill='x', expand=True)
        self.table = MatrixArea(self.body)
        desc_bar = tk.Frame(self.body, bg=BG)
        label(desc_bar, 'Описание задачи (необязательно)', size=10, bg=BG, color=MUTED).pack(anchor='w')
        self.description_box = tk.Text(desc_bar, height=3, wrap='word', font=(FONT, 10), padx=8, pady=6)
        self.description_box.pack(fill='x', pady=(2, 0))
        self.setup_note = label(self.body, '', bg=BG, color=MUTED, anchor='w', justify='left', wraplength=890)
        footer = tk.Frame(self.body, bg=BG)
        footer.pack(side='bottom', fill='x')
        self.setup_note.pack(side='bottom', fill='x', pady=4)
        desc_bar.pack(side='bottom', fill='x', pady=(6, 0))
        self.table.pack(fill='both', expand=True)
        ttk.Button(footer, text='Сохранить', style='Primary.TButton', command=self.save_current).pack(side='left')
        ttk.Button(footer, text='Сохранить как…', command=self.export_variant).pack(side='left', padx=6)
        self.delete_button = ttk.Button(footer, text='Удалить файл…', command=self.delete_variant)
        self.delete_button.pack(side='right')
        if self.variants:
            self.load_preset()
        else:
            self.create_empty()

    def load_preset(self):
        if self.preset.get() not in self.variants:
            return
        self.selected = self.preset.get()
        self.delete_button.configure(state='normal' if self.selected in self.sources else 'disabled')
        g = self.variants[self.selected]
        self.rows.set(str(len(g.matrix)))
        self.cols.set(str(len(g.matrix[0])))
        self.edit_problem(g)
        self.setup_note.configure(text='')

    def open_variant(self):
        path = filedialog.askopenfilename(parent=self.root, title='Загрузить вариант',
                                           initialdir=str(self.variants_dir), filetypes=[('Вариант JSON', '*.json')])
        if not path:
            return
        try:
            name, g = read_variant(path)
        except ValueError as error:
            self.setup_error(str(error))
            return
        self.select_file(Path(path), name, g)

    def select_file(self, path, name, game):
        path = path.resolve()
        previous = next((key for key, source in self.sources.items() if source == path), None)
        if previous is not None:
            del self.sources[previous]
            del self.variants[previous]
        self.selected = append_variant(self.variants, name, game)
        self.sources[self.selected] = path
        self.preset.configure(values=list(self.variants))
        self.preset.set(self.selected)
        self.load_preset()

    def open_variants(self):
        directory = filedialog.askdirectory(parent=self.root, title='Загрузить все варианты из папки',
                                             initialdir=str(self.variants_dir), mustexist=True)
        if not directory:
            return
        try:
            variants, sources = load_catalogue(directory)
        except ValueError as error:
            self.setup_error(str(error))
            return
        self.variants, self.sources = variants, sources
        self.selected = None
        self.variants_dir = Path(directory)
        self._setup()

    def save_current(self):
        self.save_to(self.sources.get(self.selected))

    def export_variant(self):
        self.save_to(None)

    def save_to(self, path):
        try:
            game = self.read_problem()
            if path is None:
                filename = filedialog.asksaveasfilename(parent=self.root, title='Сохранить вариант',
                    initialdir=str(self.variants_dir), defaultextension='.json', filetypes=[('Вариант JSON', '*.json')])
                if not filename:
                    return
                path = Path(filename)
            path = save_variant(path, game)
        except (OSError, ValueError) as error:
            self.setup_error(str(error))
            return
        self.select_file(path, game.name, game)
        self.setup_note.configure(text=f'Сохранено: {path.name}', fg=GREEN)

    def delete_variant(self):
        path = self.sources.get(self.selected)
        if path is None or not messagebox.askyesno('Удалить вариант', f'Удалить файл {path}?', parent=self.root):
            return
        try:
            path.unlink()
        except OSError as error:
            self.setup_error(str(error))
            return
        del self.sources[self.selected]
        del self.variants[self.selected]
        self.show_editor()

    def create_empty(self):
        try:
            m, n = int(self.rows.get()), int(self.cols.get())
            if not (1 <= m <= 8 and 1 <= n <= 8):
                raise ValueError()
            g = Game(tuple((0,) * n for _ in range(m)),
                      tuple(f'А{i + 1}' for i in range(m)), tuple(f'B{j + 1}' for j in range(n)),
                      name='Новая задача', description='')
            self.selected = None
            self.preset.set('')
            self.delete_button.configure(state='disabled')
            self.edit_problem(g)
            self.setup_note.configure(text='')
        except ValueError:
            self.setup_note.configure(text='Размерность: целые числа от 1 до 8.', fg=RED)

    def edit_problem(self, g):
        for widget in self.table.cells.winfo_children():
            widget.destroy()
        self.edit_shape = len(g.matrix), len(g.matrix[0])
        self.name_entry.delete(0, 'end')
        self.name_entry.insert(0, g.name)
        frame = self.table.cells
        label(frame, 'A \\ B', size=10, color=MUTED).grid(row=0, column=0, padx=10, pady=12)
        self.col_entries = []
        for j in range(self.edit_shape[1]):
            e = ttk.Entry(frame, width=10, justify='center', font=(FONT, 10))
            e.insert(0, g.col_labels[j])
            e.grid(row=0, column=j + 1, padx=4, pady=12)
            self.col_entries.append(e)
        self.row_entries = []
        self.cell_entries = []
        for i in range(self.edit_shape[0]):
            re = ttk.Entry(frame, width=12, font=(FONT, 10))
            re.insert(0, g.row_labels[i])
            re.grid(row=i + 1, column=0, padx=(0, 8), pady=4)
            self.row_entries.append(re)
            row_cells = []
            for j in range(self.edit_shape[1]):
                ce = ttk.Entry(frame, width=8, justify='center')
                ce.insert(0, editable_number(g.matrix[i][j]))
                ce.grid(row=i + 1, column=j + 1, padx=4, pady=4, ipady=4)
                row_cells.append(ce)
            self.cell_entries.append(row_cells)
        self.table.resize(self.zoom)
        self.description_box.delete('1.0', 'end')
        self.description_box.insert('end', g.description)

    def read_problem(self):
        matrix = tuple(tuple(number(e.get().strip()) for e in row) for row in self.cell_entries)
        row_labels = tuple(e.get().strip() for e in self.row_entries)
        col_labels = tuple(e.get().strip() for e in self.col_entries)
        description = self.description_box.get('1.0', 'end').strip()
        name = self.name_entry.get().strip()
        return Game(matrix, row_labels, col_labels, name=name, description=description)

    def setup_error(self, error):
        self.setup_note.configure(text=str(error), fg=RED)

    # --------------------------------------------------------------- lesson
    def start(self):
        try:
            self.lesson = Lesson(self.variants[self.preset.get()])
        except ValueError as error:
            self.setup_error(error)
            return
        self.feedback = 'Условие принято.'
        self.feedback_ok = True
        self.show_lesson()

    def show_lesson(self):
        self.clear()
        self.new_button.pack(side='right')
        self.summary = tk.Frame(self.body, bg=BG)
        self.summary.pack(fill='x', pady=(0, 15))
        self.stat_labels = []
        for title in ['ЭТАП', 'ЦЕНА ИСХОДНОЙ ИГРЫ', 'ОШИБКИ / ПОДСКАЗКИ']:
            card = tk.Frame(self.summary, bg='white', padx=18, pady=12)
            card.pack(side='left', fill='x', expand=True, padx=(0, 10))
            label(card, title, size=8, color=MUTED).pack(anchor='w')
            val = label(card, '', size=16, bold=True)
            val.pack(anchor='w')
            self.stat_labels.append(val)
        self.workspace = tk.Frame(self.body, bg=BG)
        self.workspace.pack(fill='both', expand=True)
        self.workspace.columnconfigure(0, weight=1)
        self.workspace.columnconfigure(1, weight=0, minsize=360)
        self.workspace.rowconfigure(0, weight=1)
        left = tk.Frame(self.workspace, bg='white')
        left.grid(row=0, column=0, sticky='nsew', padx=(0, 14))
        bounds = tk.Frame(left, bg=LINE)
        bounds.pack(side='bottom', fill='x')
        self.alpha_label = label(bounds, bg='#f5f7fb', bold=True, pady=6)
        self.beta_label = label(bounds, bg='#f5f7fb', bold=True, pady=6)
        for column, field in enumerate((self.alpha_label, self.beta_label)):
            bounds.columnconfigure(column, weight=1, uniform='bounds')
            field.grid(row=0, column=column, sticky='nsew', padx=1, pady=1)
            field.bind('<Configure>', lambda event: event.widget.configure(wraplength=max(1, event.width - 8)))
        self.notebook = ttk.Notebook(left)
        self.notebook.pack(fill='both', expand=True)
        self.table = MatrixArea(self.notebook)
        desctab = tk.Frame(self.notebook, bg='white')
        historytab = tk.Frame(self.notebook, bg='white')
        self.notebook.add(self.table, text='Матрица')
        self.notebook.add(desctab, text='Описание')
        self.notebook.add(historytab, text='Журнал')
        self.displayed_matrix = None
        self.before_shift = tk.BooleanVar(self.table, value=False)
        self.shift_toggle = ttk.Checkbutton(self.table, text='Показать матрицу до сдвига',
                                            variable=self.before_shift, command=self.update_lesson_matrix)
        label(desctab, self.lesson.game.description or 'Описание не задано.', size=12, bg='white',
              wraplength=560, justify='left', anchor='nw', padx=20, pady=20).pack(anchor='nw', fill='both', expand=True)
        self.log = tk.Text(historytab, bg='white', fg=INK, font=(FONT, 11), wrap='word', relief='flat', padx=15, pady=15)
        self.logbar = ttk.Scrollbar(historytab, command=self.log.yview)
        self.log.configure(yscrollcommand=self.logbar.set)
        self.logbar.pack(side='right', fill='y')
        self.log.pack(fill='both', expand=True)
        question_scroll = ScrollArea(self.workspace)
        question_scroll.grid(row=0, column=1, sticky='nsew')
        question_scroll.grid_propagate(False)
        self.question = tk.Frame(question_scroll.inner, bg='white', padx=20, pady=20)
        self.question.pack(fill='both', expand=True)
        self.refresh()

    def draw_matrix(self, frame, g, matrix=None):
        if matrix is None:
            matrix = g.matrix
        m, n = len(matrix), len(g.col_labels)
        label(frame, 'A \\ B', size=10, color=MUTED, padx=10, pady=9).grid(row=0, column=0, sticky='nsew')
        for j in range(n):
            label(frame, g.col_labels[j], bold=True, bg='#edf5ff', padx=10, pady=9).grid(row=0, column=j + 1, sticky='nsew')
        for i in range(m):
            label(frame, g.row_labels[i], bold=True, bg='#edf5ff', padx=10, pady=9).grid(row=i + 1, column=0, sticky='nsew')
            for j in range(n):
                label(frame, calculation_text(matrix[i][j]), padx=10, pady=9).grid(row=i + 1, column=j + 1, sticky='nsew')
        self.table.resize(self.zoom)

    def update_lesson_matrix(self):
        lsn = self.lesson
        using_lp = lsn.phase == 'solve' or lsn.solution is not None
        scaled = using_lp and lsn.multiplier != 1
        matrix = lsn.working_matrix if scaled else lsn.matrix
        title = f'Матрица × {lsn.multiplier}' if scaled else 'Матрица'
        if using_lp and lsn.shift:
            self.shift_toggle.grid(row=2, column=0, sticky='w', padx=8, pady=4)
            if self.before_shift.get():
                title = 'Матрица до сдвига'
            else:
                matrix = lsn.lp_matrix
                title = 'Матрица для ЛП'
        if matrix is not self.displayed_matrix:
            for widget in self.table.cells.winfo_children():
                widget.destroy()
            self.draw_matrix(self.table.cells, lsn.game, matrix)
            self.displayed_matrix = matrix
        self.notebook.tab(self.table, text=title)

    def refresh(self):
        lsn = self.lesson
        phase = lsn.phase
        using_lp = phase == 'solve' or lsn.solution is not None
        scaled = using_lp and lsn.multiplier != 1
        self.update_lesson_matrix()
        alpha = '—' if phase == 'alpha' else calculation_text(lsn.saddle.alpha)
        beta = '—' if phase in ('alpha', 'beta') else calculation_text(lsn.saddle.beta)
        origin = ' (исх.)' if scaled or (using_lp and lsn.shift) else ''
        self.alpha_label.configure(text=f'Нижняя цена{origin}\nα = {alpha}')
        self.beta_label.configure(text=f'Верхняя цена{origin}\nβ = {beta}')
        self.activate_nav(lsn.step)
        self.stat_labels[0].configure(text=PHASE_TITLES[lsn.phase])
        self.stat_labels[1].configure(text=answer_text(lsn.value) if lsn.value is not None else '—')
        self.stat_labels[2].configure(text=f'{lsn.errors} / {lsn.hints}')
        self.log.configure(state='normal')
        self.log.delete('1.0', 'end')
        for k, item in enumerate(lsn.history, 1):
            self.log.insert('end', f'{k:02d}   {item}\n\n')
        self.log.configure(state='disabled')
        self.log.see('end')
        for widget in self.question.winfo_children():
            widget.destroy()
        label(self.question, f'ШАГ {lsn.step + 1:02d}', size=9, bold=True, color=BLUE).pack(anchor='w')
        label(self.question, PHASE_TITLES[phase], size=17, bold=True, wraplength=300, justify='left').pack(anchor='w', pady=(9, 10))
        label(self.question, self._prompt(phase), size=10, wraplength=300, justify='left', color=MUTED).pack(anchor='w', pady=(0, 14))
        if scaled:
            label(self.question, f'Рабочая матрица = исходная × {lsn.multiplier}.', size=10,
                  wraplength=300, justify='left').pack(anchor='w', pady=(0, 8))
        if using_lp and lsn.shift:
            label(self.question, f'Сдвиг c = {calculation_text(lsn.shift)}. Для ЛП к каждому элементу '
                  'рабочей матрицы прибавлен c.', size=10, wraplength=300,
                  justify='left').pack(anchor='w', pady=(0, 8))
        if lsn.solution:
            s = lsn.solution
            info = (f'x = {vector_text(s.x, calculation_text)}\n'
                    f'y = {vector_text(s.y, calculation_text)}')
            if not s.shift:
                info += '\nСдвиг c = 0'
            if phase == 'probabilities':
                info += f'\nЦена с шага 05: {calculation_text(s.lp_value)}'
            label(self.question, info, size=10, bg='#edf4ff', color=INK, justify='left', anchor='w',
                  padx=10, pady=10, wraplength=300).pack(anchor='w', fill='x', pady=(0, 12))
        self._build_input(phase)
        self.feedback_label = label(self.question, '', size=10, color=RED, bg='#fff0f0', wraplength=280, justify='left', anchor='w', padx=10, pady=10)
        self.update_feedback()
        self.hint_button = None
        if phase not in ('done', 'solve'):
            self.hint_button = ttk.Button(self.question, text='Подсказка', command=self.hint)
            self.hint_button.pack(fill='x', pady=(0, 8))
        self.hint_label = label(self.question, '', size=10, color='#2454a6', bg='#edf4ff', wraplength=280, justify='left', anchor='w', padx=10, pady=10)

    @staticmethod
    def _prompt(phase):
        return {
            'alpha': 'Введите нижнюю цену игры.',
            'beta': 'Введите верхнюю цену игры.',
            'saddle': 'Есть ли у игры седловая точка?',
            'pure': 'Выберите строку и столбец седловой точки.',
            'solve': 'Выполните расчёт симплекс-методом.',
            'value': 'Введите максимальный выигрыш и минимальный проигрыш для матрицы, по которой решались задачи ЛП.',
            'probabilities': 'Введите вероятности для каждой стратегии обоих игроков.',
            'done': 'Решение зафиксировано. Можно начать новую задачу.',
        }[phase]

    def _build_input(self, phase):
        lsn = self.lesson
        if phase in ('alpha', 'beta'):
            label(self.question, 'Ваш ответ', size=10, bold=True).pack(anchor='w', pady=(4, 5))
            self.answer_entry = ttk.Entry(self.question, width=22, font=(FONT, 15))
            self.answer_entry.pack(fill='x')
            self.answer_entry.bind('<Return>', lambda e: self.check())
            ttk.Button(self.question, text='Проверить ответ', style='Primary.TButton',
                       command=self.check).pack(fill='x', pady=(10, 8))
        elif phase == 'saddle':
            buttons = tk.Frame(self.question, bg='white')
            buttons.pack(fill='x', pady=(0, 8))
            ttk.Button(buttons, text='Да, есть',
                       command=lambda: self.check(True)).pack(side='left', expand=True, fill='x', padx=(0, 6))
            ttk.Button(buttons, text='Нет', command=lambda: self.check(False)).pack(side='left', expand=True, fill='x')
        elif phase == 'pure':
            label(self.question, 'Строка (А)', size=10, bold=True).pack(anchor='w', pady=(4, 3))
            self.row_combo = ttk.Combobox(self.question, values=list(range(1, lsn.m + 1)), state='readonly', width=6)
            self.row_combo.pack(anchor='w')
            label(self.question, 'Столбец (B)', size=10, bold=True).pack(anchor='w', pady=(10, 3))
            self.col_combo = ttk.Combobox(self.question, values=list(range(1, lsn.n + 1)), state='readonly', width=6)
            self.col_combo.pack(anchor='w')
            ttk.Button(self.question, text='Проверить ответ', style='Primary.TButton',
                       command=self.check).pack(fill='x', pady=(14, 8))
        elif phase == 'solve':
            ttk.Button(self.question, text='Решить задачи ЛП', style='Primary.TButton',
                       command=self.check).pack(fill='x', pady=(4, 8))
        elif phase in ('value', 'probabilities'):
            instruction = ('Используйте точные x и y. Введите точную дробь или округлите ответ до 4 знаков.'
                           if phase == 'value' else 'Точная дробь или число, округлённое до 4 знаков.')
            label(self.question, instruction,
                  size=10, color=MUTED, wraplength=280, justify='left').pack(anchor='w')
            if phase == 'value':
                self.answer_entries = self._answer_fields(self.question, (
                    'Максимальный выигрыш игрока А', 'Минимальный проигрыш игрока B'))
            else:
                groups = tk.Frame(self.question, bg='white')
                groups.pack(fill='x', pady=(6, 0))
                self.probability_entries = []
                for col, (title, names) in enumerate((
                        ('Игрок А (p)', lsn.game.row_labels), ('Игрок B (q)', lsn.game.col_labels))):
                    group = tk.Frame(groups, bg='white')
                    group.grid(row=0, column=col, sticky='nw', padx=(0, 8))
                    label(group, title, size=10, bold=True).pack(anchor='w')
                    self.probability_entries.append(self._answer_fields(group, names, wraplength=132))
            ttk.Button(self.question, text='Проверить ответ', style='Primary.TButton',
                       command=self.check).pack(fill='x', pady=(14, 8))
        elif phase == 'done':
            if lsn.solution:
                s = lsn.solution
                price = editable_number(s.lp_value)
                if s.shift:
                    price += f' − {editable_number(s.shift)}'
                if lsn.multiplier != 1:
                    price = f'({price}) ÷ {lsn.multiplier}'
                if s.shift or lsn.multiplier != 1:
                    price += f' = {editable_number(lsn.value)}'
                if lsn.value != rounded_answer(lsn.value):
                    price += f' ≈ {answer_text(lsn.value)}'
                summary = (f'Цена исходной игры ν = {price}\n'
                           f'p = {vector_text(lsn.solution.p)}\n'
                           f'q = {vector_text(lsn.solution.q)}')
            else:
                row, col = lsn.pure_choice
                summary = (f'Седловая точка ({row + 1}, {col + 1})\n'
                           f'Игрок А — {lsn.game.row_labels[row]}\n'
                           f'Игрок B — {lsn.game.col_labels[col]}\n'
                           f'Цена игры ν = {answer_text(lsn.value)}')
            label(self.question, summary, size=11, bg='#edf9f3', color=GREEN, justify='left', anchor='w',
                  padx=10, pady=10, wraplength=280).pack(anchor='w', fill='x', pady=(0, 10))
            ttk.Button(self.question, text='Решить другую задачу', style='Primary.TButton',
                       command=self._setup).pack(fill='x')

    @staticmethod
    def _answer_fields(parent, names, wraplength=280):
        entries = []
        for name in names:
            label(parent, name, size=10, wraplength=wraplength, justify='left').pack(anchor='w', pady=(6, 2))
            entry = ttk.Entry(parent, width=14)
            entry.pack(anchor='w')
            entries.append(entry)
        return entries

    def hint(self):
        self.hint_label.configure(text='Подсказка\n\n' + self.lesson.hint())
        self.hint_label.pack(fill='x', pady=(0, 12))
        self.stat_labels[2].configure(text=f'{self.lesson.errors} / {self.lesson.hints}')

    def check(self, forced=None):
        lsn = self.lesson
        try:
            if lsn.phase in ('alpha', 'beta'):
                answer = number(self.answer_entry.get().strip())
            elif lsn.phase == 'saddle':
                answer = forced
            elif lsn.phase == 'pure':
                answer = (int(self.row_combo.get()) - 1, int(self.col_combo.get()) - 1)
            elif lsn.phase == 'value':
                answer = tuple(number(e.get().strip()) for e in self.answer_entries)
            elif lsn.phase == 'probabilities':
                answer = tuple(tuple(number(e.get().strip()) for e in group)
                               for group in self.probability_entries)
            else:
                answer = None
        except ValueError:
            lsn.errors += 1
            self.feedback, self.feedback_ok = 'Ошибка ввода.', False
            self.update_feedback()
            return
        try:
            accepted, feedback = lsn.check(answer)
        except Exception as error:
            messagebox.showerror('Ошибка вычисления', str(error))
            return
        self.feedback, self.feedback_ok = ('' if accepted else feedback), accepted
        if accepted:
            self.refresh()
        else:
            self.update_feedback()

    def update_feedback(self):
        self.stat_labels[2].configure(text=f'{self.lesson.errors} / {self.lesson.hints}')
        if self.feedback_ok:
            self.feedback_label.pack_forget()
        else:
            self.feedback_label.configure(text=self.feedback)
            self.feedback_label.pack(fill='x', pady=(0, 12))


def main():
    if sys.platform == 'win32':
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass
    root = tk.Tk()
    if '--smoke-test' in sys.argv:
        root.withdraw()
    app = App(root)
    if '--smoke-test' in sys.argv:
        root.update_idletasks()
        assert app.lesson is None
        app.start()
        root.update_idletasks()
        assert app.lesson is not None
        root.destroy()
        print('Tk startup, problem editor and lesson rendering: OK')
    else:
        root.mainloop()


if __name__ == '__main__':
    main()
