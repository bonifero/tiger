"""Shared task-description preview and large reading/editing windows."""
import tkinter as tk
from tkinter import ttk, messagebox

WHITE, INK, MUTED, LINE, BLUE = '#ffffff', '#17243b', '#68768b', '#e2e8f1', '#315fea'
EMPTY = 'Описание пока не задано. Его можно добавить в редакторе преподавателя.'


class DescriptionWindow(tk.Toplevel):
    def __init__(self, parent, title, content, *, Button, on_apply=None):
        super().__init__(parent, bg=WHITE)
        self.title('Описание задачи' if on_apply is None else 'Редактирование описания')
        self.transient(parent.winfo_toplevel())
        self.geometry(f'{min(860, self.winfo_screenwidth()-60)}x{min(620, self.winfo_screenheight()-100)}')
        self.minsize(520, 360)
        self.on_apply, self.original = on_apply, content
        self.previous_grab = self.grab_current()
        family = self._root().family
        header = tk.Frame(self, bg=WHITE, padx=22, pady=18)
        header.pack(fill='x')
        self.heading = tk.Label(header, text=title, bg=WHITE, fg=INK, anchor='w', justify='left',
                                font=(family, 17, 'bold'), wraplength=760)
        self.heading.pack(fill='x')
        self.heading.bind('<Configure>', lambda e: self.heading.configure(wraplength=max(1, e.width)))
        if on_apply:
            tk.Label(header, text='После редактирования текста сохраните вариант.', bg=WHITE,
                     fg=MUTED, font=(family, 10)).pack(anchor='w', pady=(8, 0))
        actions = tk.Frame(self, bg=WHITE, padx=22, pady=14)
        actions.pack(side='bottom', fill='x')
        if on_apply:
            Button(actions, text='Отмена', command=self.request_close).pack(side='left')
            Button(actions, text='Применить текст', style='Primary.TButton', command=self.apply).pack(side='right')
        else:
            Button(actions, text='Копировать', command=self.copy).pack(side='left')
            Button(actions, text='Закрыть', command=self.request_close).pack(side='right')
        area = tk.Frame(self, bg=WHITE, padx=22)
        area.pack(fill='both', expand=True)
        area.columnconfigure(0, weight=1)
        area.rowconfigure(0, weight=1)
        self.text = tk.Text(area, wrap='word', bg=WHITE, fg=INK, insertbackground=INK,
                            relief='flat', highlightthickness=1 if on_apply else 0,
                            highlightbackground=LINE, font=(family, 12), padx=10, pady=10,
                            selectbackground='#dce8ff', selectforeground=INK, undo=bool(on_apply))
        self.text.grid(row=0, column=0, sticky='nsew')
        scroll = ttk.Scrollbar(area, command=self.text.yview)
        scroll.grid(row=0, column=1, sticky='ns')
        self.text.configure(yscrollcommand=scroll.set)
        self.text.insert('1.0', content if on_apply else content or EMPTY)
        if not on_apply:
            self.text.configure(state='disabled')
        else:
            self.grab_set()
            self.text.focus_set()
            for mod in ('Control', 'Command'):
                self.bind(f'<{mod}-s>', lambda _: self._apply_shortcut())
        self.protocol('WM_DELETE_WINDOW', self.request_close)
        self.bind('<Escape>', lambda _: self.request_close())

    def _apply_shortcut(self):
        self.apply()
        return 'break'

    def copy(self):
        self.clipboard_clear()
        self.clipboard_append(self.original)

    def apply(self):
        self.on_apply(self.text.get('1.0', 'end-1c'))
        self._close()

    def _close(self):
        if self.on_apply:
            self.grab_release()
        self.destroy()
        if self.on_apply and self.previous_grab is not None and self.previous_grab.winfo_exists():
            self.previous_grab.grab_set()

    def request_close(self):
        if self.on_apply and self.text.get('1.0', 'end-1c') != self.original:
            answer = messagebox.askyesnocancel('Применить текст?',
                'Перенести изменения в редактируемый вариант?', parent=self)
            if answer is None:
                return False
            if answer:
                self.apply()
                return True
        self._close()
        return True


class DescriptionBlock(tk.Frame):
    """Two-line preview; the whole block and its button open the complete task."""
    def __init__(self, parent, get_content, *, Button):
        super().__init__(parent, bg=WHITE, highlightbackground=LINE, highlightthickness=1,
                         padx=12, pady=8, cursor='hand2', takefocus=True)
        self.get_content, self.Button = get_content, Button
        self.window = None
        family = self._root().family
        header = tk.Frame(self, bg=WHITE, cursor='hand2')
        header.pack(fill='x')
        title = tk.Label(header, text='Описание задачи', bg=WHITE, fg=INK, cursor='hand2',
                          font=(family, 11, 'bold'))
        title.pack(side='left')
        Button(header, text='Развернуть ↗', command=self.open).pack(side='right')
        self.preview = tk.Label(self, bg=WHITE, fg=MUTED, cursor='hand2', height=2,
                                anchor='nw', justify='left', font=(family, 10), wraplength=800)
        self.preview.pack(fill='x', pady=(4, 0))
        self.preview.bind('<Configure>', lambda e: self.preview.configure(wraplength=max(1, e.width)))
        for widget in (self, header, title, self.preview):
            widget.bind('<Button-1>', lambda _: self.open())
        for key in ('<Return>', '<space>'):
            self.bind(key, lambda _: self._open_shortcut())

    def refresh(self):
        _, content = self.get_content()
        preview = ' '.join((content or EMPTY).split())
        if len(preview) > 250:
            preview = preview[:250].rsplit(' ', 1)[0] + '…'
        self.preview.configure(text=preview)
        if self.window is not None and self.window.winfo_exists():
            self.window.destroy()
            self.window = None

    def _open_shortcut(self):
        self.open()
        return 'break'

    def open(self):
        if self.window is not None and self.window.winfo_exists():
            self.window.lift()
        else:
            self.window = DescriptionWindow(self, *self.get_content(), Button=self.Button)
        return self.window


class DescriptionEditor(tk.Frame):
    """Matching multiline editor for both teacher forms, with an expanded draft."""
    def __init__(self, parent, on_change, *, Button):
        super().__init__(parent, bg=WHITE)
        self.on_change, self.Button = on_change, Button
        self.window = None
        family = self._root().family
        header = tk.Frame(self, bg=WHITE)
        header.pack(fill='x', pady=(0, 5))
        tk.Label(header, text='Описание задачи', bg=WHITE, fg=MUTED,
                 font=(family, 10)).pack(side='left')
        Button(header, text='Развернуть ↗', command=self.expand).pack(side='right')
        area = tk.Frame(self, bg=WHITE)
        area.pack(fill='both', expand=True)
        area.columnconfigure(0, weight=1)
        area.rowconfigure(0, weight=1)
        self.text = tk.Text(area, height=3, width=1, wrap='word', relief='flat',
                            highlightthickness=1, highlightbackground=LINE, bg=WHITE, fg=INK,
                            insertbackground=INK, selectbackground='#dce8ff', selectforeground=INK,
                            font=(family, 10), padx=8, pady=6, undo=True)
        self.text.grid(row=0, column=0, sticky='nsew')
        scroll = ttk.Scrollbar(area, command=self.text.yview)
        scroll.grid(row=0, column=1, sticky='ns')
        self.text.configure(yscrollcommand=scroll.set)
        self.text.bind('<<Modified>>', self._changed)

    def _changed(self, _event=None):
        if self.text.edit_modified():
            self.text.edit_modified(False)
            self.on_change()

    def set_text(self, text, *, notify=False):
        changed = text != self.get_text()
        self.text.delete('1.0', 'end')
        self.text.insert('1.0', text)
        self.text.edit_reset()
        self.text.edit_modified(False)
        if notify and changed:
            self.on_change()

    def get_text(self):
        return self.text.get('1.0', 'end-1c')

    def finish_edit(self):
        if self.window is not None and self.window.winfo_exists():
            return self.window.request_close()
        return True

    def expand(self):
        if self.window is not None and self.window.winfo_exists():
            self.window.lift()
            return
        self.window = DescriptionWindow(self, 'Описание задачи', self.get_text(), Button=self.Button,
            on_apply=lambda text: self.set_text(text, notify=True))
