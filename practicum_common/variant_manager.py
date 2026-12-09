"""One teacher-window layout, with a separate mathematical form for each lab."""
import tkinter as tk
from tkinter import ttk, messagebox

BG, WHITE, INK, MUTED = '#f3f5f9', '#ffffff', '#17243b', '#68768b'
BLUE, LINE, GREEN, RED = '#315fea', '#e2e8f1', '#17795a', '#bf3946'


class VariantManager(tk.Toplevel):
    def __init__(self, parent, *, lab, catalog, editor_factory, new_data, on_catalog_change, Button, Card):
        super().__init__(parent)
        self.withdraw()
        self.title(f'Редактор вариантов · {lab}')
        self.transient(parent)
        self.configure(bg=BG)
        self.geometry(f'{min(1220, self.winfo_screenwidth()-60)}x{min(820, self.winfo_screenheight()-100)}')
        self.minsize(980, 640)
        self.family = parent.family
        self.catalog, self.new_data = catalog, new_data
        self.on_catalog_change = on_catalog_change
        self.current = None
        self.entries = {}
        self.dirty = False
        self.loading = True
        self.name = tk.StringVar(self)
        self.status = tk.StringVar(self)
        self.count = tk.StringVar(self)
        header = tk.Frame(self, bg=WHITE, padx=24, pady=16)
        header.pack(fill='x')
        self.label(header, 'ПРЕПОДАВАТЕЛЮ', size=9, color=BLUE, bold=True).pack(anchor='w')
        self.label(header, 'Редактор вариантов', size=22, bold=True).pack(anchor='w', pady=(3, 2))
        self.label(header, lab, color=MUTED).pack(anchor='w')
        footer = tk.Frame(self, bg=WHITE, padx=20, pady=12)
        footer.pack(side='bottom', fill='x')
        buttons = tk.Frame(footer, bg=WHITE)
        buttons.pack(side='right')
        self.revert_button = Button(buttons, text='Отменить изменения', command=self.revert)
        self.revert_button.pack(side='left', padx=(0, 8))
        self.save_button = Button(buttons, text='Сохранить вариант', style='Primary.TButton', command=self.save_current)
        self.save_button.pack(side='left')
        self.feedback = self.label(footer, textvariable=self.status, color=MUTED, anchor='w', width=1, justify='left')
        self.feedback.pack(side='left', fill='x', expand=True, padx=(0, 16))
        self.feedback.bind('<Configure>', lambda e: self.feedback.configure(wraplength=max(1, e.width-4)))
        area = tk.Frame(self, bg=BG, padx=18, pady=18)
        area.pack(fill='both', expand=True)
        area.columnconfigure(1, weight=1)
        area.rowconfigure(0, weight=1)
        list_card = Card(area)
        list_card.grid(row=0, column=0, sticky='nsew', padx=(0, 12))
        left = tk.Frame(list_card, bg=WHITE, width=260)
        left.pack(fill='both', expand=True, padx=14, pady=14)
        left.pack_propagate(False)
        title = tk.Frame(left, bg=WHITE)
        title.pack(fill='x', pady=(0, 12))
        self.label(title, 'Варианты', size=14, bold=True).pack(side='left')
        self.label(title, textvariable=self.count, color=MUTED).pack(side='right')
        tools = tk.Frame(left, bg=WHITE)
        tools.pack(fill='x', pady=(0, 10))
        Button(tools, text='+ Добавить', command=self.add).pack(side='left')
        Button(tools, text='Обновить', command=self.reload).pack(side='right')
        bottom = tk.Frame(left, bg=WHITE)
        bottom.pack(side='bottom', fill='x', pady=(10, 0))
        self.delete_button = Button(bottom, text='Удалить вариант', style='Danger.TButton', command=self.delete_current)
        self.delete_button.pack(fill='x')
        self.label(bottom, 'Изменения попадут в список заданий\nпосле сохранения.', size=9, color=MUTED,
                   justify='left').pack(anchor='w', pady=(10, 0))
        table_area = tk.Frame(left, bg=WHITE)
        table_area.pack(fill='both', expand=True)
        style = ttk.Style(self)
        style.configure('Variants.Treeview', rowheight=36, background=WHITE, fieldbackground=WHITE,
                        foreground=INK, borderwidth=0, font=(self.family, 10))
        style.layout('Variants.Treeview', [('Treeview.treearea', {'sticky': 'nswe'})])
        style.map('Variants.Treeview', background=[('selected', '#edf2ff')], foreground=[('selected', BLUE)])
        self.list = ttk.Treeview(table_area, columns=('name',), show='tree', selectmode='browse',
                                 style='Variants.Treeview', height=8)
        self.list.column('#0', width=230, minwidth=180, stretch=True)
        self.list.column('name', width=0, stretch=False)
        self.list.configure(displaycolumns=())
        style.layout('Variants.Vertical.TScrollbar', [('Vertical.Scrollbar.trough',
            {'sticky': 'ns', 'children': [('Vertical.Scrollbar.thumb', {'expand': True, 'sticky': 'nswe'})]})])
        style.configure('Variants.Vertical.TScrollbar', background='#cbd6e8', troughcolor='#f4f6fa',
                        borderwidth=0, arrowsize=0, width=10)
        scroll = ttk.Scrollbar(table_area, command=self.list.yview, style='Variants.Vertical.TScrollbar')
        scroll.pack(side='right', fill='y')
        self.list.configure(yscrollcommand=scroll.set)
        self.list.pack(fill='both', expand=True)
        self.list.tag_configure('error', foreground=RED)
        self.list.bind('<<TreeviewSelect>>', self.select)
        edit_card = Card(area)
        edit_card.grid(row=0, column=1, sticky='nsew')
        right = tk.Frame(edit_card, bg=WHITE)
        right.pack(fill='both', expand=True, padx=18, pady=16)
        self.label(right, 'Название варианта', size=10, color=MUTED).pack(anchor='w', pady=(0, 6))
        self.name_entry = ttk.Entry(right, textvariable=self.name, font=(self.family, 12))
        self.name_entry.pack(fill='x', pady=(0, 14))
        self.editor = editor_factory(right, self.changed)
        self.editor.pack(fill='both', expand=True)
        self.name.trace_add('write', self.changed)
        self.protocol('WM_DELETE_WINDOW', self.request_close)
        for mod in ('Control', 'Command'):
            self.bind(f'<{mod}-s>', lambda _: self._shortcut(self.save_current))
            self.bind(f'<{mod}-n>', lambda _: self._shortcut(self.add))
        self.loading = False
        self._reload_entries()
        self.deiconify()
        self.lift()
        self.grab_set()

    def label(self, parent, text='', *, size=11, bold=False, color=INK, **options):
        return tk.Label(parent, text=text, bg=parent['bg'], fg=color,
                        font=(self.family, size, 'bold' if bold else 'normal'), **options)

    @staticmethod
    def _shortcut(action):
        action()
        return 'break'

    def message(self, text, *, error=False, success=False):
        self.status.set(text)
        self.feedback.configure(fg=RED if error else GREEN if success else MUTED)

    def changed(self, *_):
        if not self.loading:
            self.dirty = True
            self.message('Есть несохранённые изменения.')
            self._buttons()

    def _buttons(self):
        self.delete_button.state(['!disabled' if self.current else 'disabled'])
        self.revert_button.state(['!disabled' if self.dirty else 'disabled'])

    def _display(self, entry):
        self.loading = True
        try:
            self.current = entry
            self.name.set(entry.name if entry else 'Новый вариант')
            self.editor.load(entry.data if entry and not entry.error else self.new_data())
            self._restore_selection()
        finally:
            self.loading = False
        self.dirty = False
        self._buttons()
        if entry and entry.error:
            self.message(f'Файл не прочитан: {entry.error} Заполните условие заново или удалите вариант.', error=True)
        else:
            self.message('Измените условие и сохраните вариант.' if entry else 'Заполните новый вариант и нажмите «Сохранить вариант».')

    def _restore_selection(self):
        key = str(self.current.path) if self.current else None
        if key and self.list.exists(key):
            self.list.selection_set(key)
            self.list.see(key)
        else:
            self.list.selection_remove(*self.list.selection())

    def _reload_entries(self, preferred=None):
        try:
            records = self.catalog.entries()
        except (OSError, ValueError) as error:
            self.message(f'Не удалось открыть список: {error}', error=True)
            if not self.entries and self.current is None:
                self._display(None)
                self.message(f'Не удалось открыть список: {error}', error=True)
            return False
        self.loading = True
        self.entries = {str(entry.path): entry for entry in records}
        self.list.delete(*self.list.get_children())
        labels = set()
        for entry in records:
            label, suffix = entry.name, 2
            while label in labels:
                label = f'{entry.name} ({suffix})'
                suffix += 1
            labels.add(label)
            self.list.insert('', 'end', iid=str(entry.path), text=label,
                             tags=('error',) if entry.error else ())
        self.count.set(str(len(records)))
        self.loading = False
        self._display(self.entries.get(str(preferred), records[0] if records else None))
        return True

    def _allow_leave(self):
        if not self.editor.description_editor.finish_edit():
            return False
        self.editor.flush()
        if not self.dirty:
            return True
        answer = messagebox.askyesnocancel('Сохранить изменения?',
                    'В варианте есть несохранённые изменения. Сохранить их перед переходом?', parent=self)
        return self.save_current() if answer else answer is False

    def select(self, _event=None):
        if self.loading or not self.list.selection():
            return
        entry = self.entries[self.list.selection()[0]]
        if self.current and entry.path == self.current.path:
            return
        if self._allow_leave():
            self._display(entry)
        else:
            self._restore_selection()

    def add(self):
        if self._allow_leave():
            self._display(None)
            self.name_entry.focus_set()
            self.name_entry.selection_range(0, 'end')

    def reload(self):
        if self._allow_leave():
            self._reload_entries(self.current.path if self.current else None)

    def revert(self):
        if self.dirty and messagebox.askyesno('Отменить изменения?',
                'Вернуть вариант к последней сохранённой версии?', parent=self):
            if self.current:
                self._reload_entries(self.current.path)
            else:
                self._display(None)

    def save_current(self):
        try:
            name = self.name.get().strip()
            if not name:
                self.name_entry.focus_set()
                raise ValueError('Укажите название варианта.')
            data = self.editor.read(name)
            saved = self.catalog.write(data, self.current)
        except (OSError, ValueError, TypeError, KeyError) as error:
            self.message(f'Не удалось сохранить: {error}', error=True)
            return False
        self.dirty = False
        self._reload_entries(saved.path)
        if self.on_catalog_change() is False:
            self.message('Вариант сохранён, но в других файлах каталога есть ошибки. Исправьте их в редакторе.', error=True)
        else:
            self.message('Вариант сохранён. Он доступен в списке заданий.', success=True)
        return True

    def delete_current(self):
        if self.current is None:
            return
        if not messagebox.askyesno('Удалить вариант?',
                f'Удалить «{self.current.name}» из списка заданий? Файл варианта будет удалён.'
                + (' Несохранённые изменения также будут удалены.' if self.dirty else ''), parent=self):
            return
        try:
            self.catalog.delete(self.current)
        except (OSError, ValueError) as error:
            self.message(f'Не удалось удалить: {error}', error=True)
            return
        self.dirty = False
        self._reload_entries()
        if self.on_catalog_change() is False:
            self.message('Вариант удалён. В других файлах каталога ещё есть ошибки.', error=True)
        else:
            self.message('Вариант удалён из списка заданий.', success=True)

    def request_close(self):
        if not self._allow_leave():
            return False
        self.grab_release()
        self.destroy()
        return True
