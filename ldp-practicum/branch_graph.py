"""Scrollable, selectable tree of completed LP runs."""
import tkinter as tk
from tkinter import ttk


class BranchGraph(ttk.Frame):
    def __init__(self, parent, select_run, open_run, redraw):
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
        self.redraw = redraw
        self.zoom_percent = 100
        self.wheel_remainder = 0.0
        self.select_run = select_run
        self.open_run = open_run
        self.press = None
        self.last_click = None
        self.canvas.bind('<ButtonPress-1>', self._press)
        self.canvas.bind('<Double-ButtonPress-1>', lambda e: self._press(e, double=True))
        self.canvas.bind('<B1-Motion>', self._drag)
        self.canvas.bind('<ButtonRelease-1>', self._release)
        self.canvas.tag_bind('node', '<Enter>', lambda e: self._cursor('hand2'))
        self.canvas.tag_bind('node', '<Leave>', lambda e: self._cursor(''))
        self.canvas.bind('<Return>', lambda e: open_run(self.selected) if self.selected is not None else None)
        self.canvas.bind('<MouseWheel>', self._wheel)
        self.canvas.bind('<Shift-MouseWheel>', self._scroll_horizontal)
        self.canvas.bind('<Button-4>', lambda e: self._zoom_at(e, 1))
        self.canvas.bind('<Button-5>', lambda e: self._zoom_at(e, -1))
        if self.tk.call('info', 'commands', 'tk::PreciseScrollDeltas'):
            self.canvas.bind('<TouchpadScroll>', self._touchpad)


    def _node_at_pointer(self):
        for tag in self.canvas.gettags('current'):
            if tag.startswith('run-'):
                return int(tag[4:])
        return None

    def _cursor(self, shape):
        if self.press is None:
            self.canvas.configure(cursor=shape)

    def _press(self, event, double=False):
        self.canvas.focus_set()
        self.press = (event.x, event.y)
        self.pressed_node = self._node_at_pointer()
        self.open_on_release = double and self.pressed_node == self.last_click
        self.dragging = False
        self.canvas.scan_mark(event.x, event.y)

    def _drag(self, event):
        if self.press is None:
            return
        if not self.dragging:
            x, y = self.press
            if max(abs(x - event.x), abs(y - event.y)) < 5:
                return
            # Leave room to grab and move even a tree that fits in the viewport.
            bounds = self.canvas.bbox('all')
            if bounds is None:
                return
            left, top, right, bottom = bounds
            dx = max(0, self.canvas.winfo_width() - 40)
            dy = max(0, self.canvas.winfo_height() - 40)
            self.canvas.configure(scrollregion=(left-dx, top-dy, right+dx, bottom+dy), cursor='fleur')
            self.dragging = True
        self.canvas.scan_dragto(event.x, event.y, gain=1)

    def _release(self, event):
        if self.press is None:
            return
        self.press = None
        node = self.pressed_node
        self.last_click = None if self.dragging else node
        self._cursor('hand2' if self._node_at_pointer() is not None else '')
        if not self.dragging and node is not None:
            (self.open_run if self.open_on_release else self.select_run)(node)

    def _wheel(self, event):
        # Windows reports 120 units per notch; older Aqua wheels use small integers.
        divisor = 1 if self.tk.call('tk', 'windowingsystem') == 'aqua' and abs(event.delta) < 120 else 120
        return self._zoom_at(event, event.delta / divisor)

    def _scroll_horizontal(self, event):
        steps = event.delta if abs(event.delta) < 120 else int(event.delta / 120)
        self.canvas.xview_scroll(-steps, 'units')
        return 'break'

    def _touchpad(self, event):
        _, dy = self.tk.splitlist(self.tk.call('tk::PreciseScrollDeltas', event.delta))
        return self._zoom_at(event, int(dy) / 24)

    def _zoom_at(self, event, delta):
        c = self.canvas
        if self.press is not None or not c.find_withtag('node'):
            return 'break'
        self.wheel_remainder += delta
        steps = int(self.wheel_remainder)
        self.wheel_remainder -= steps
        old = self.zoom_percent
        new = max(50, min(300, old + 10 * steps))
        if new == old:
            return 'break'

        x, y = c.canvasx(event.x), c.canvasy(event.y)
        node = self._node_at_pointer()
        tag = f'box-{node}'
        box = c.coords(tag)
        self.zoom_percent = new
        self.redraw(reveal=False)
        if box:
            # Text can wrap differently at the new size. Keep the same point in the card.
            left, top, right, bottom = c.coords(tag)
            x = left + (x-box[0]) * (right-left) / (box[2]-box[0])
            y = top + (y-box[1]) * (bottom-top) / (box[3]-box[1])
        else:
            x, y = x * new / old, y * new / old

        vx, vy = round(x-event.x), round(y-event.y)
        left, top, right, bottom = map(float, c.cget('scrollregion').split())
        left, top = min(left, vx), min(top, vy)
        right = max(right, vx + c.winfo_width())
        bottom = max(bottom, vy + c.winfo_height())
        c.configure(scrollregion=(left, top, right, bottom))
        c.xview_moveto((vx-left) / (right-left))
        c.yview_moveto((vy-top) / (bottom-top))
        return 'break'

    def draw(self, runs, fmt, statuses, family):
        canvas = self.canvas
        self.press = self.last_click = None
        canvas.configure(cursor='')
        canvas.delete('all')
        self.selected = None
        if not runs:
            canvas.create_text(16, 16, anchor='nw', text='Нет расчётов для отображения',
                               fill='#68768b', font=(family, 11))
            canvas.configure(scrollregion=canvas.bbox('all'))
            return

        scale = self.zoom_percent / 100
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
            if run.integral:
                label = canvas.create_text(width - pad - 5, y + 2, anchor='ne', text='целый',
                                           font=(family, font_size, 'bold'), fill='#a12b37', tags=tags)
                x1, y1, x2, y2 = canvas.bbox(label)
                badge = canvas.create_rectangle(x1-4, y1-1, x2+4, y2+1, fill='#ffe6e7',
                                                outline='', tags=tags)
                canvas.tag_lower(badge, label)
                y = y2 + 5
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
