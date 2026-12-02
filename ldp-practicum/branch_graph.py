"""Scrollable, selectable tree of completed LP runs."""
import tkinter as tk
from tkinter import ttk


class BranchGraph(ttk.Frame):
    def __init__(self, parent, select_run, open_run):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, width=100, height=100, bg='#f7f9fc',
                                bd=0, highlightthickness=0, takefocus=True)
        self.canvas.grid(row=0, column=0, sticky='nsew')
        for orient, row, col, sticky in [('horizontal', 1, 0, 'ew'), ('vertical', 0, 1, 'ns')]:
            axis = 'x' if orient == 'horizontal' else 'y'
            bar = ttk.Scrollbar(self, orient=orient, command=getattr(self.canvas, axis + 'view'))
            bar.grid(row=row, column=col, sticky=sticky)
            self.canvas.configure(**{axis + 'scrollcommand': bar.set})
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.selected = None
        self.canvas.tag_bind('node', '<Button-1>', lambda e: self._activate(select_run))
        self.canvas.tag_bind('node', '<Double-1>', lambda e: self._activate(open_run))
        self.canvas.tag_bind('node', '<Enter>', lambda e: self.canvas.configure(cursor='hand2'))
        self.canvas.tag_bind('node', '<Leave>', lambda e: self.canvas.configure(cursor=''))
        self.canvas.bind('<Return>', lambda e: open_run(self.selected) if self.selected is not None else None)
        self.canvas.bind('<MouseWheel>', lambda e: self._wheel(e, 'y'))
        self.canvas.bind('<Shift-MouseWheel>', lambda e: self._wheel(e, 'x'))
        self.canvas.bind('<Button-4>', lambda e: self.canvas.yview_scroll(-2, 'units'))
        self.canvas.bind('<Button-5>', lambda e: self.canvas.yview_scroll(2, 'units'))

    def _activate(self, callback):
        for tag in self.canvas.gettags('current'):
            if tag.startswith('run-'):
                self.canvas.focus_set()
                callback(int(tag[4:]))
                return 'break'

    def _wheel(self, event, axis):
        steps = event.delta if abs(event.delta) < 120 else int(event.delta / 120)
        getattr(self.canvas, axis + 'view_scroll')(-steps, 'units')
        return 'break'

    def draw(self, runs, fmt, statuses, family, percent):
        canvas = self.canvas
        canvas.delete('all')
        self.selected = None
        if not runs:
            canvas.create_text(16, 16, anchor='nw', text='Нет расчётов для отображения',
                               fill='#68768b', font=(family, 11))
            canvas.configure(scrollregion=canvas.bbox('all'))
            return

        scale = percent / 100
        font_size = max(7, round(11 * scale))
        pad, gap = max(7, round(11 * scale)), round(22 * scale)
        width = round(208 * scale)
        children = {run.id: [] for run in runs}
        depth, heights, level_height = {}, {}, {}
        # Runs arrive in creation order, so a visible parent always precedes its children.
        for run in runs:
            has_parent = run.parent in children
            if has_parent:
                children[run.parent].append(run.id)
            level = depth[run.parent] + 1 if has_parent else 0
            depth[run.id] = level
            tag = f'run-{run.id}'
            tags = ('node', tag)
            bg = canvas.create_rectangle(0, 0, width, 1, fill='white', outline='#b8c8de',
                                         tags=(*tags, f'box-{run.id}'))
            y = pad
            fields = [(f'G{run.id}   ·   F = {fmt(run.objective)}', '#254ead', 'bold')]
            if run.parent is None:
                fields.append((run.problem.name, '#536579', 'normal'))
            else:
                fields.append((f'G{run.parent} → {run.note}', '#536579', 'normal'))
            if run.x:
                values = '    '.join(f'{name} = {fmt(v)}' for name, v in zip(run.problem.names, run.x))
                fields.append((values, '#17243b', 'normal'))
            else:
                fields.append((statuses[run.status], '#834125', 'normal'))
            for text, color, weight in fields:
                item = canvas.create_text(pad, y, text=text, width=width - 2*pad, anchor='nw',
                                          font=(family, font_size, weight), fill=color, tags=tags)
                y = canvas.bbox(item)[3] + 3
            heights[run.id] = y + pad - 3
            level_height[level] = max(level_height.get(level, 0), heights[run.id])
            canvas.coords(bg, 0, 0, width, heights[run.id])

        # Reserve one slot per leaf, then centre each parent above its entire subtree.
        slots = {}
        for run in reversed(runs):
            slots[run.id] = sum(slots[i] for i in children[run.id]) or 1
        tops = [gap]
        for level in range(len(level_height)):
            tops.append(tops[-1] + level_height[level] + 2*gap)
        offsets, centers = {}, {}
        next_root = 0
        for run in runs:
            if run.id not in offsets:
                offsets[run.id] = next_root
                next_root += slots[run.id]
            left = offsets[run.id]
            x = gap + (left + (slots[run.id]-1)/2) * (width + gap)
            y = tops[depth[run.id]]
            canvas.move(f'run-{run.id}', x, y)
            cx = centers[run.id] = x + width/2
            if run.parent in centers:
                px = centers[run.parent]
                py = tops[depth[run.parent]] + heights[run.parent]
                mid = y - gap
                canvas.create_line(px, py, px, mid, cx, mid, cx, y-2, arrow='last',
                                   width=2, fill='#8197b4', tags='edge')
            for child in children[run.id]:
                offsets[child] = left
                left += slots[child]
        canvas.tag_lower('edge')
        _, _, right, bottom = canvas.bbox('all')
        canvas.configure(scrollregion=(0, 0, right+gap, bottom+gap))

    def highlight(self, run_id, *, reveal=False):
        if self.selected is not None:
            self.canvas.itemconfigure(f'box-{self.selected}', outline='#b8c8de', fill='white', width=1)
        self.selected = run_id
        if run_id is None:
            return
        box = self.canvas.bbox(f'box-{run_id}')
        if not box:
            return
        self.canvas.itemconfigure(f'box-{run_id}', outline='#315fea', fill='#edf2ff', width=2)
        if reveal:
            region = tuple(map(float, self.canvas.cget('scrollregion').split()))
            for i, axis in enumerate(('x', 'y')):
                view = getattr(self.canvas, axis+'view')()
                length = region[i+2] - region[i]
                lo, hi = (box[i]-region[i])/length, (box[i+2]-region[i])/length
                if lo < view[0] or hi > view[1]:
                    getattr(self.canvas, axis+'view_moveto')(max(0, lo - .02))
