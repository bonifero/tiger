"""The LP-specific form used by the shared teacher window."""
import tkinter as tk
from tkinter import ttk

from controls import Button, Combobox
from editor import ModelEditor
from model import Problem
from variant_files import Variant
from practicum_common.description import DescriptionEditor

WHITE, MUTED = '#ffffff', '#68768b'


def blank_variant():
    return Variant(Problem([0, 0], [[0, 0]], [0], ['<=']))


class VariantEditor(tk.Frame):
    def __init__(self, parent, on_change):
        super().__init__(parent, bg=WHITE)
        self.integer = tk.BooleanVar(self)
        self.goal = tk.BooleanVar(self)
        self.direction = tk.StringVar(self, 'Максимум')
        self.original = blank_variant()
        bar = tk.Frame(self, bg=WHITE)
        bar.pack(fill='x', pady=(0, 12))
        tk.Label(bar, text='Целевая функция', bg=WHITE, fg=MUTED).pack(side='left', padx=(0, 8))
        Combobox(bar, textvariable=self.direction, values=('Максимум', 'Минимум'),
                 state='readonly', width=12).pack(side='left')
        self.description_editor = DescriptionEditor(self, on_change, Button=Button)
        self.description_editor.pack(side='bottom', fill='x', pady=(12, 0))
        self.description = self.description_editor.text
        flags = tk.Frame(self, bg=WHITE)
        flags.pack(side='bottom', fill='x', pady=(12, 0))
        ttk.Checkbutton(flags, text='Целые переменные', variable=self.integer).pack(side='left')
        self.goal_button = ttk.Checkbutton(flags, text='Целая функция F', variable=self.goal)
        self.goal_button.pack(side='left', padx=12)
        self.matrix = ModelEditor(self, on_change, style_name='TeacherLPMatrix.Treeview')
        self.matrix.pack(fill='both', expand=True)
        for variable in (self.integer, self.goal, self.direction):
            variable.trace_add('write', lambda *_: on_change())
        self.integer.trace_add('write', lambda *_: self._flags())

    def _flags(self):
        self.goal_button.state(['!disabled' if self.integer.get() else 'disabled'])

    def load(self, variant):
        self.original = variant
        self.description_editor.set_text(variant.problem.description)
        self.direction.set('Минимум' if variant.problem.sense == 'min' else 'Максимум')
        self.integer.set(variant.integer)
        self.goal.set(variant.integer_goal)
        self.matrix.set_problem(variant.problem)
        self._flags()

    def flush(self):
        self.matrix._apply_dimensions()
        self.matrix._close_field()

    def read(self, name):
        self.flush()
        problem = self.matrix.get_problem(name, 'min' if self.direction.get() == 'Минимум' else 'max',
                                          description=self.description_editor.get_text())
        return Variant(problem, self.integer.get(), self.goal.get(),
                       self.original.number_format, self.original.by_step)
