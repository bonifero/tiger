"""КТЗ · Практикум. Offline Windows desktop application (Python/Tk)."""
import ctypes
import sys
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from transport import Problem
from lesson import Lesson
from presets import PRESETS
from variant_files import read_variant, save_variant, load_catalogue, variants_directory, append_variant

BG = '#f3f5f9'
INK = '#17243b'
MUTED = '#66758d'
NAVY = '#12233c'
BLUE = '#315fea'
GREEN = '#087f69'
LINE = '#dce3ee'
FONT = 'Segoe UI'


def label(parent, text='', size=11, color=INK, bold=False, bg='white', **kw):
    return tk.Label(parent, text=text, font=(FONT,size,'bold' if bold else 'normal'),
                    fg=color, bg=bg, **kw)


class ScrollArea(tk.Frame):
    def __init__(self, parent, bg='white'):
        super().__init__(parent,bg=bg)
        self.canvas=tk.Canvas(self,bg=bg,highlightthickness=0)
        self.inner=tk.Frame(self.canvas,bg=bg)
        self.canvas.create_window(0,0,anchor='nw',window=self.inner)
        self.v=ttk.Scrollbar(self,orient='vertical',command=self.canvas.yview)
        self.h=ttk.Scrollbar(self,orient='horizontal',command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=self.v.set,xscrollcommand=self.h.set)
        self.canvas.grid(row=0,column=0,sticky='nsew')
        self.v.grid(row=0,column=1,sticky='ns')
        self.h.grid(row=1,column=0,sticky='ew')
        self.rowconfigure(0,weight=1);self.columnconfigure(0,weight=1)
        self.inner.bind('<Configure>',lambda e:self.canvas.configure(scrollregion=self.canvas.bbox('all')))


class Matrix(tk.Frame):
    W,H=92,68
    def __init__(self,parent,click):
        super().__init__(parent,bg='white')
        self.click=click
        self.canvas=tk.Canvas(self,bg='white',highlightthickness=0)
        self.xbar=ttk.Scrollbar(self,orient='horizontal',command=self.canvas.xview)
        self.ybar=ttk.Scrollbar(self,orient='vertical',command=self.canvas.yview)
        self.canvas.configure(xscrollcommand=self.xbar.set,yscrollcommand=self.ybar.set)
        self.canvas.grid(row=0,column=0,sticky='nsew')
        self.ybar.grid(row=0,column=1,sticky='ns')
        self.xbar.grid(row=1,column=0,sticky='ew')
        self.columnconfigure(0,weight=1);self.rowconfigure(0,weight=1)
        self.canvas.bind('<Button-1>',self._click)
        self.problem=None
        self.zoom=1.0
        self.potential_entries=[]
        self.input_state=None

    def _click(self,event):
        if not self.problem:return
        j=int(self.canvas.canvasx(event.x)//self.W)-1
        i=int(self.canvas.canvasy(event.y)//self.H)-1
        if 0<=i<self.problem.m and 0<=j<self.problem.n:self.click((i,j))

    def draw(self,lesson,original=False):
        saved=[e.get() for e in self.potential_entries] if self.input_state is lesson.state else []
        for e in self.potential_entries:e.destroy()
        self.potential_entries=[]
        self.input_state=lesson.state
        self.problem=p=lesson.problem
        c=self.canvas;c.delete('all')
        w,h=92,68
        state=lesson.state
        basis=state.basis if state else lesson.builder.basis
        plan=state.plan if state else lesson.builder.plan
        longest=max(len(str(value)) for value in (*p.supply,*p.demand,
                    *(x for row in p.costs for x in row),*(x for row in plan for x in row)))
        w=max(92,12*longest+24)
        self.W=w*self.zoom;self.H=h*self.zoom
        a=p.supply if state or original else lesson.builder.a
        b=p.demand if state or original else lesson.builder.b
        deltas=state.deltas() if state and lesson.phase in ('optimal','enter','cycle','theta','pivot','done') and not original else None
        cycle=state.cycle(lesson.entering) if state and lesson.phase in ('theta','pivot') and not original else []
        signs={cell:('+' if k%2==0 else '−') for k,cell in enumerate(cycle)}
        extra=0 if original else 1
        for i in range(p.m+2+extra):
            for j in range(p.n+2+extra):
                x,y=j*w,i*h
                fill='white'
                if i in (0,p.m+1,p.m+2) or j in (0,p.n+1,p.n+2):fill='#f5f7fb'
                cell=(i-1,j-1)
                if not original and cell in basis:fill='#edf5ff'
                if not original and cell in lesson.selected:fill='#d8e5ff'
                if cell in signs:fill='#e0f5ef' if signs[cell]=='+' else '#fff0e2'
                c.create_rectangle(x,y,x+w,y+h,fill=fill,outline=LINE)
                text=''
                if i==0 and j==0:text=''
                elif i==0 and j==p.n+2:text='uᵢ'
                elif j==0 and i==p.m+2:text='vⱼ'
                elif i==0 and 1<=j<=p.n:text=f'B{j}' + (' · Ф' if p.dummy_col and j==p.n else '')
                elif j==0 and 1<=i<=p.m:text=f'A{i}'+(' · Ф' if p.dummy_row and i==p.m else '')
                elif i==0 and j==p.n+1:text='Запас'
                elif j==0 and i==p.m+1:text='Спрос'
                elif j==p.n+1 and 1<=i<=p.m:text=str(a[i-1])
                elif i==p.m+1 and 1<=j<=p.n:text=str(b[j-1])
                elif i==p.m+1 and j==p.n+1:text=str(sum(a))
                elif 1<=i<=p.m and 1<=j<=p.n:
                    cost=p.costs[i-1][j-1]
                    if original:
                        c.create_text(x+w/2,y+h/2,text=str(cost),font=(FONT,13),fill=INK)
                    else:
                        c.create_text(x+9,y+12,anchor='w',text='c',font=(FONT,9),fill=MUTED)
                        c.create_text(x+22,y+12,anchor='w',text=str(cost),font=(FONT,9),fill=BLUE)
                        value=plan[i-1][j-1]
                        shown=(str(value) if value else '0*') if cell in basis else '·'
                        c.create_text(x+w/2,y+37,text=shown,font=(FONT,15,'bold'),fill=INK if cell in basis else '#bdc7d6')
                        if deltas is not None:
                            d=deltas[i-1][j-1]
                            c.create_text(x+w-7,y+h-10,anchor='e',text=f'δ {d}',font=(FONT,9,'bold'),fill=MUTED)
                        if cell in signs:c.create_text(x+w-12,y+15,text=signs[cell],font=(FONT,16,'bold'),fill=GREEN if signs[cell]=='+' else '#b66c24')
                        if cell in lesson.selected or (lesson.phase in ('amount','cycle') and cell==lesson.entering):
                            c.create_rectangle(x+2,y+2,x+w-2,y+h-2,outline=BLUE,width=3)
                if text:c.create_text(x+w/2,y+h/2,text=text,font=(FONT,10,'bold'),fill=INK,width=w-6)
        if not original and lesson.accepted_potentials is not None:
            u,v=lesson.accepted_potentials
            for i,val in enumerate(u):c.create_text((p.n+2.5)*w,(i+1.5)*h,text=f'u = {val}',font=(FONT,10),fill=MUTED)
            for j,val in enumerate(v):c.create_text((j+1.5)*w,(p.m+2.5)*h,text=f'v = {val}',font=(FONT,10),fill=MUTED)
        c.scale('all',0,0,self.zoom,self.zoom)
        for item in c.find_all():
            if c.type(item)=='text':
                font=c.itemcget(item,'font')
                parts=self.tk.splitlist(font)
                c.itemconfigure(item,font=(parts[0],max(6,round(int(parts[1])*self.zoom)),*parts[2:]))
        if not original and lesson.phase=='potentials':
            positions=[((p.n+2.5)*w,(i+1.5)*h) for i in range(p.m)]
            positions += [((j+1.5)*w,(p.m+2.5)*h) for j in range(p.n)]
            for k,(x,y) in enumerate(positions):
                e=ttk.Entry(c,justify='center',font=(FONT,max(6,round(11*self.zoom))))
                if k<len(saved):e.insert(0,saved[k])
                c.create_window(x*self.zoom,y*self.zoom,window=e,width=(w-12)*self.zoom,height=32*self.zoom)
                self.potential_entries.append(e)
        c.configure(scrollregion=(0,0,(p.n+2+extra)*self.W,(p.m+2+extra)*self.H))


class App:
    def __init__(self,root):
        self.root=root
        self.lesson=None
        self.feedback=''
        self.feedback_ok=True
        self.entries=[]
        self.variants_dir=variants_directory()
        self.variants=dict(PRESETS)
        self.sources={}
        self.names={}
        self.selected=None
        startup_error=''
        if self.variants_dir.exists():
            try:self.variants,self.sources,self.names=load_catalogue(self.variants_dir)
            except ValueError as error:startup_error=str(error)
        self.zoom=tk.DoubleVar(value=100)
        root.title('КТЗ · Практикум')
        icon=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))/'icon.ico'
        if icon.exists():
            try:root.iconbitmap(str(icon))
            except tk.TclError:pass
        root.geometry('1280x850');root.minsize(1050,720)
        root.configure(bg=BG)
        style=ttk.Style(root);style.theme_use('clam')
        style.configure('.',font=(FONT,11))
        style.configure('TButton',padding=(14,10),background='#edf1f8',foreground=INK,borderwidth=0)
        style.map('TButton',background=[('active','#e0e7f3')])
        style.configure('Primary.TButton',background=BLUE,foreground='white',padding=(16,11))
        style.map('Primary.TButton',background=[('active','#244ed1'),('disabled','#9bafd9')])
        style.configure('TEntry',padding=7,fieldbackground='white',bordercolor=LINE)
        style.configure('TCombobox',padding=7,fieldbackground='white')
        style.configure('TNotebook',background=BG,borderwidth=0)
        style.configure('TNotebook.Tab',padding=(8,10),background=BG,font=(FONT,10))
        style.map('TNotebook.Tab',background=[('selected','white')],foreground=[('selected',BLUE)])
        self.sidebar=tk.Frame(root,bg=NAVY,width=220)
        self.sidebar.pack(side='left',fill='y');self.sidebar.pack_propagate(False)
        label(self.sidebar,'КТЗ',size=28,bold=True,color='white',bg=NAVY).pack(anchor='w',padx=25,pady=(27,0))
        label(self.sidebar,'П Р А К Т И К У М',size=9,color='#93a8c6',bg=NAVY).pack(anchor='w',padx=27,pady=(0,32))
        label(self.sidebar,'МЕТОД ПОТЕНЦИАЛОВ',size=8,color='#8298b6',bg=NAVY).pack(anchor='w',padx=25,pady=(0,14))
        self.nav=[]
        for title in ['01   Исходные данные','02   Начальный план','03   Потенциалы','04   Оптимальность','05   Цикл и θ','06   Результат']:
            item=label(self.sidebar,title,size=11,color='#aabbd2',bg=NAVY,anchor='w',padx=15,pady=13)
            item.pack(fill='x',padx=10,pady=3);self.nav.append(item)
        label(self.sidebar,'Лабораторная работа № 1\n\nПошаговое решение.\nПроверка на каждом этапе.',size=10,color='#93a8c6',bg=NAVY,justify='left').pack(side='bottom',anchor='w',padx=25,pady=28)
        self.main=tk.Frame(root,bg=BG);self.main.pack(side='left',fill='both',expand=True)
        self.header=tk.Frame(self.main,bg=BG);self.header.pack(fill='x',padx=28,pady=(24,16))
        label(self.header,'Транспортная задача',size=23,bold=True,bg=BG).pack(side='left')
        self.new_button=ttk.Button(self.header,text='Новая задача',command=self.setup)
        toolbar=tk.Frame(self.main,bg=BG)
        toolbar.pack(fill='x',padx=28,pady=(0,10))
        label(toolbar,'Масштаб таблицы',size=10,bg=BG).pack(side='left',padx=(0,10))
        self.zoom_minus=ttk.Button(toolbar,text='−',width=3,command=lambda:self.step_zoom(-10))
        self.zoom_minus.pack(side='left')
        self.zoom_text=tk.StringVar(value='100%')
        self.zoom_input=ttk.Combobox(toolbar,textvariable=self.zoom_text,width=7,
                                    values=('50%','75%','100%','125%','150%','200%'))
        self.zoom_input.pack(side='left',padx=6)
        self.zoom_input.bind('<Return>',self.apply_zoom)
        self.zoom_input.bind('<<ComboboxSelected>>',self.apply_zoom)
        self.zoom_input.bind('<FocusOut>',self.apply_zoom)
        self.zoom_plus=ttk.Button(toolbar,text='+',width=3,command=lambda:self.step_zoom(10))
        self.zoom_plus.pack(side='left')
        self.zoom_fit=ttk.Button(toolbar,text='По ширине',command=self.fit_width)
        self.zoom_fit.pack(side='left',padx=8)
        root.bind('<Control-Key-0>',self.reset_zoom)
        root.bind_class('KtzWheel','<MouseWheel>',self.scroll_table)
        root.bind('<Map>',self.register_wheel_target,add='+')
        self.body=tk.Frame(self.main,bg=BG);self.body.pack(fill='both',expand=True,padx=28,pady=(0,22))
        self.setup()
        if startup_error:self.setup_error(startup_error)

    def apply_zoom(self,event=None):
        try:
            value=int(self.zoom_text.get().strip().removesuffix('%').strip())
            if not 10<=value<=200:raise ValueError()
        except ValueError:
            self.zoom_text.set(f'{round(self.zoom.get())}%')
            self.root.bell()
        else:self.change_zoom(value)
        return 'break'

    def step_zoom(self,delta):
        self.change_zoom(self.zoom.get()+delta)

    def reset_zoom(self,event=None):
        self.change_zoom(100)
        return 'break'

    def table_canvas(self,widget):
        canvases=([self.matrix.canvas,self.original_matrix.canvas] if self.lesson
                  else [self.editor.canvas] if hasattr(self,'editor') else [])
        while widget is not None:
            if widget in canvases:return widget
            widget=getattr(widget,'master',None)
        return None

    def zoom_wheel(self,event,canvas=None):
        if canvas is None:canvas=self.table_canvas(event.widget)
        if canvas is None:return
        if event.delta:
            x=event.x_root-canvas.winfo_rootx()
            y=event.y_root-canvas.winfo_rooty()
            self.change_zoom(self.zoom.get()+(10 if event.delta>0 else -10),
                             anchor=(canvas,x,y))
        return 'break'

    def register_wheel_target(self,event):
        widget=event.widget
        if isinstance(widget,tk.Misc) and 'KtzWheel' not in widget.bindtags():
            widget.bindtags(('KtzWheel',*widget.bindtags()))

    def scroll_table(self,event):
        try:
            target=self.root.winfo_containing(event.x_root,event.y_root)
        except KeyError:
            return
        if target is None or target.winfo_toplevel()!=self.root or not event.delta:
            return
        owner=target
        while owner is not None and not isinstance(owner,(ScrollArea,Matrix,tk.Text)):
            if owner is getattr(self,'logbar',None):
                owner=self.log
                break
            owner=owner.master
        if owner is None:
            return
        if event.state & 4:
            if isinstance(owner,Matrix) or owner is self.editor:
                self.zoom_wheel(event,owner.canvas)
            return 'break'
        view=owner if isinstance(owner,tk.Text) else owner.canvas
        horizontal=bool(event.state & 1) or target is getattr(owner,'h',None) or target is getattr(owner,'xbar',None)
        if (isinstance(owner,Matrix) or owner is self.editor) and view.yview()==(0.0,1.0):
            horizontal=True
        first,last=view.xview() if horizontal else view.yview()
        if (event.delta>0 and first>0) or (event.delta<0 and last<1):
            scroll=view.xview_scroll if horizontal else view.yview_scroll
            scroll((-1 if event.delta>0 else 1)*max(1,abs(event.delta)//120),'units')
        return 'break'

    def change_zoom(self,value=None,anchor=None):
        value=max(10,min(200,round(self.zoom.get() if value is None else value)))
        canvases=([self.matrix.canvas,self.original_matrix.canvas] if self.lesson
                  else [self.editor.canvas] if hasattr(self,'editor') else [])
        views=[]
        for canvas in canvases:
            region=canvas.cget('scrollregion')
            if not region:continue
            left,top,right,bottom=map(float,canvas.tk.splitlist(region))
            width,height=right-left,bottom-top
            x,y=(anchor[1:] if anchor and anchor[0] is canvas else (0,0))
            # A table that fits stays at the top-left. Do not anchor empty space
            # outside it, or a later enlargement unexpectedly scrolls the table.
            if width<=canvas.winfo_width():x=0
            if height<=canvas.winfo_height():y=0
            views.append((canvas,max(0,canvas.canvasx(x)-left)/max(1,width),
                          max(0,canvas.canvasy(y)-top)/max(1,height),x,y))
        self.zoom.set(value)
        self.zoom_text.set(f'{value}%')
        self.zoom_minus.state(['disabled'] if value==10 else ['!disabled'])
        self.zoom_plus.state(['disabled'] if value==200 else ['!disabled'])
        if self.lesson:
            for matrix,original in [(self.matrix,False),(self.original_matrix,True)]:
                matrix.zoom=value/100
                matrix.draw(self.lesson,original)
        elif hasattr(self,'cost_entries'):
            size=max(6,round(11*value/100))
            for entry in [*self.supply_entries,*self.demand_entries,*(e for row in self.cost_entries for e in row)]:
                entry.configure(font=(FONT,size),width=max(1,round(8*value/100)))
        self.root.update_idletasks()
        for canvas,fx,fy,x,y in views:
            left,top,right,bottom=map(float,canvas.tk.splitlist(canvas.cget('scrollregion')))
            width,height=right-left,bottom-top
            offset_x=max(0,min(fx*width-x,max(0,width-canvas.winfo_width())))
            offset_y=max(0,min(fy*height-y,max(0,height-canvas.winfo_height())))
            canvas.xview_moveto(offset_x/max(1,width))
            canvas.yview_moveto(offset_y/max(1,height))

    def fit_width(self):
        self.root.update_idletasks()
        if self.lesson:
            tab=self.notebook.index(self.notebook.select())
            if tab>1:self.notebook.select(0)
            original=tab==1
            matrix=self.original_matrix if original else self.matrix
            canvas=matrix.canvas
            width=float(canvas.tk.splitlist(canvas.cget('scrollregion'))[2])
            self.change_zoom(int((canvas.winfo_width()-2)*self.zoom.get()/max(1,width)))
        else:
            canvas=self.editor.canvas
            # Entry widths and fonts are rounded; measure the actual editor at each size.
            low,high=10,200
            while low<high:
                middle=(low+high+1)//2
                self.change_zoom(middle)
                if self.editor.inner.winfo_reqwidth()<=canvas.winfo_width()-2:low=middle
                else:high=middle-1
            self.change_zoom(low)
        canvas.xview_moveto(0)
        canvas.yview_moveto(0)

    def activate_nav(self,index):
        for k,item in enumerate(self.nav):item.configure(bg='#253e61' if k==index else NAVY,fg='white' if k==index else '#aabbd2')

    def clear(self):
        for widget in self.body.winfo_children():widget.destroy()

    def setup(self):
        if self.lesson and self.lesson.phase!='done':
            self._confirm_reset()
            return
        self._setup()

    def _confirm_reset(self):
        dialog=tk.Toplevel(self.root);dialog.withdraw();dialog.title('Новая задача');dialog.transient(self.root)
        dialog.configure(bg='white');dialog.resizable(False,False)
        label(dialog,'Начать новую задачу?',size=16,bold=True).pack(padx=28,pady=(25,12))
        label(dialog,'Текущий учебный сеанс будет завершён.\nИсходные файлы приложения не изменяются.',justify='left').pack(padx=28,pady=(0,20))
        buttons=tk.Frame(dialog,bg='white');buttons.pack(padx=24,pady=(0,24))
        ttk.Button(buttons,text='Продолжить решение',command=dialog.destroy).pack(side='left',padx=5)
        ttk.Button(buttons,text='Новая задача',style='Primary.TButton',command=lambda:(dialog.destroy(),self._setup())).pack(side='left',padx=5)
        dialog.update_idletasks()
        x=self.root.winfo_rootx()+(self.root.winfo_width()-dialog.winfo_reqwidth())//2
        y=self.root.winfo_rooty()+(self.root.winfo_height()-dialog.winfo_reqheight())//2
        dialog.geometry(f'{x:+d}{y:+d}')
        dialog.deiconify();dialog.grab_set()

    def _setup(self):
        self.show_conditions(False)

    def show_editor(self):
        self.show_conditions(True)

    def show_conditions(self,editing):
        self.lesson=None
        self.editing=editing
        self.clear()
        self.activate_nav(0)
        self.new_button.pack_forget()
        head=tk.Frame(self.body,bg=BG)
        head.pack(fill='x')
        label(head,'Редактор вариантов' if editing else 'Условие задачи',size=15,bold=True,bg=BG).pack(side='left')
        if not editing:
            self.balance_errors=self.balance_hints=0
            ttk.Button(head,text='Подсказка',command=self.balance_hint).pack(side='right')
            self.balance_stats=label(head,bg=BG,size=10,color=MUTED)
            self.balance_stats.pack(side='right',padx=8)
            self.update_balance_stats()
        bar=tk.Frame(self.body,bg='white',padx=8,pady=8)
        bar.pack(fill='x',pady=(0,6))
        self.preset=ttk.Combobox(bar,values=list(self.variants),state='readonly',width=32)
        self.preset.pack(side='left',padx=(0,6))
        self.preset.bind('<<ComboboxSelected>>',lambda event:self.load_preset())
        if editing:
            ttk.Button(bar,text='Открыть файл…',command=self.open_variant).pack(side='left')
            ttk.Button(bar,text='На главную',command=self._setup).pack(side='right')
            dims=tk.Frame(self.body,bg=BG)
            dims.pack(fill='x',pady=4)
            for title,attr,initial in [('Строки','rows',4),('Столбцы','cols',3)]:
                label(dims,title,bg=BG).pack(side='left')
                box=ttk.Spinbox(dims,from_=1,to=30,width=4)
                box.set(initial)
                box.pack(side='left',padx=(4,10))
                setattr(self,attr,box)
            ttk.Button(dims,text='Новая таблица',command=self.create_empty).pack(side='left')
            meta=tk.Frame(self.body,bg=BG)
            meta.pack(fill='x')
            meta.columnconfigure(1,weight=1)
            for i,(title,attr) in enumerate([('Название','name_entry'),('Условие','description_entry'),
                                             ('Тарифы дефицита','shortage_entry')]):
                label(meta,title,bg=BG,size=10).grid(row=i,column=0,sticky='w',padx=(0,8))
                entry=ttk.Entry(meta)
                entry.grid(row=i,column=1,sticky='ew')
                setattr(self,attr,entry)
            label(meta,'При заданных штрафах укажите тарифы для потребителей через пробел.',bg=BG,size=9).grid(row=3,column=1,sticky='w')
        else:
            sets=tk.Frame(self.body,bg=BG)
            sets.pack(fill='x',pady=(0,4))
            ttk.Button(sets,text='Загрузить варианты…',command=self.open_variants).pack(side='left')
            ttk.Button(sets,text='Встроенные варианты',command=self.use_presets).pack(side='left',padx=4)
            ttk.Button(bar,text='Редактировать варианты',command=self.show_editor).pack(side='right')
            self.description_label=label(self.body,bg=BG,wraplength=760,justify='left')
            self.description_label.pack(anchor='w',pady=(2,8))
        self.editor=ScrollArea(self.body)
        self.setup_note=label(self.body,'',bg=BG,color=MUTED,anchor='w',justify='left',wraplength=850)
        footer=tk.Frame(self.body,bg=BG)
        footer.pack(side='bottom',fill='x')
        self.setup_note.pack(side='bottom',fill='x',pady=4)
        self.editor.pack(fill='both',expand=True)
        if editing:
            ttk.Button(footer,text='Сохранить',command=self.save_current).pack(side='left')
            ttk.Button(footer,text='Сохранить как…',command=self.export_variant).pack(side='left',padx=4)
            self.delete_button=ttk.Button(footer,text='Удалить файл…',command=self.delete_variant)
            self.delete_button.pack(side='left')
        else:
            ttk.Button(footer,text='Проверить баланс',command=self.check_balance).pack(side='left')
            ttk.Button(footer,text='Добавить строку',command=lambda:self.add_dummy('row')).pack(side='left',padx=4)
            ttk.Button(footer,text='Добавить столбец',command=lambda:self.add_dummy('col')).pack(side='left')
            ttk.Button(footer,text='Сбросить таблицу',command=self.load_preset).pack(side='left',padx=4)
            ttk.Button(footer,text='Приступить к решению →',style='Primary.TButton',command=self.start).pack(side='right')
        if self.variants:
            self.preset.set(self.selected if self.selected in self.variants else next(iter(self.variants)))
            self.load_preset()
        elif editing:
            self.create_empty()
        else:
            self.use_presets()

    def load_preset(self):
        key=self.preset.get()
        if not self.editing and self.selected!=key:
            self.balance_errors=self.balance_hints=0
            self.update_balance_stats()
        self.selected=key
        p=self.variants[key]
        self.edit_problem(p)
        if self.editing:
            self.rows.set(str(p.m-int(p.dummy_row)))
            self.cols.set(str(p.n-int(p.dummy_col)))
            self.name_entry.delete(0,'end')
            self.name_entry.insert(0,self.names.get(self.selected,self.selected))
            self.delete_button.configure(state='normal' if self.selected in self.sources else 'disabled')
        self.setup_note.configure(text='')

    def use_presets(self):
        self.variants=dict(PRESETS)
        self.sources={}
        self.names={}
        self.selected=None
        self._setup()

    def select_file(self,path,name,problem):
        path=Path(path).resolve()
        for key in list(self.sources):
            if self.sources[key]==path:
                del self.sources[key],self.variants[key]
                self.names.pop(key,None)
        self.selected=append_variant(self.variants,name,problem)
        self.sources[self.selected]=path
        self.names[self.selected]=name
        self.preset.configure(values=list(self.variants))
        self.preset.set(self.selected)
        self.load_preset()

    def open_variant(self):
        path=filedialog.askopenfilename(parent=self.root,title='Открыть вариант',
                                       initialdir=str(self.variants_dir),filetypes=[('Вариант JSON','*.json')])
        if path:
            try:self.select_file(path,*read_variant(path))
            except ValueError as error:self.setup_error(str(error))

    def open_variants(self):
        directory=filedialog.askdirectory(parent=self.root,title='Папка вариантов',
                                          initialdir=str(self.variants_dir),mustexist=True)
        if not directory:return
        try:variants,sources,names=load_catalogue(directory)
        except ValueError as error:
            self.setup_error(str(error));return
        self.variants,self.sources,self.names=variants,sources,names
        self.variants_dir=Path(directory)
        self.selected=None
        self.show_conditions(self.editing)

    def save_current(self):
        self.save_to(self.sources.get(self.selected))

    def export_variant(self):
        self.save_to(None)

    def save_to(self,path):
        try:
            problem=self.read_problem()
            name=self.name_entry.get().strip()
            if not name:raise ValueError('Введите название варианта.')
            if path is None:
                path=filedialog.asksaveasfilename(parent=self.root,title='Сохранить вариант',
                    initialdir=str(self.variants_dir),defaultextension='.json',filetypes=[('Вариант JSON','*.json')])
                if not path:return
            path=save_variant(path,problem,name)
            self.select_file(path,name,problem)
            self.setup_note.configure(text=f'Сохранено: {path.name}',fg=GREEN)
        except (ValueError,OSError) as error:self.setup_error(str(error))

    def delete_variant(self):
        path=self.sources.get(self.selected)
        if path is None or not messagebox.askyesno('Удалить вариант',f'Удалить файл {path}?',parent=self.root):return
        try:path.unlink()
        except OSError as error:
            self.setup_error(str(error));return
        del self.sources[self.selected],self.variants[self.selected]
        self.names.pop(self.selected,None)
        self.selected=None
        self.show_editor()

    def create_empty(self):
        try:
            m,n=int(self.rows.get()),int(self.cols.get())
            if not(1<=m<=30 and 1<=n<=30):raise ValueError()
            self.selected=None
            self.preset.set('')
            self.delete_button.configure(state='disabled')
            self.name_entry.delete(0,'end')
            self.edit_problem(Problem(tuple((0,)*n for _ in range(m)),(0,)*m,(0,)*n))
            self.setup_note.configure(text='')
        except ValueError:self.setup_note.configure(text='Размерность: целые числа от 1 до 30.',fg='#b33c41')

    def edit_problem(self,p):
        for widget in self.editor.inner.winfo_children():widget.destroy()
        self.edit_shape=p.m,p.n;self.edit_source=p
        if self.editing:
            for field,value in ((self.description_entry,p.description),(self.shortage_entry,' '.join(map(str,p.shortage_costs)))):
                field.delete(0,'end')
                field.insert(0,value)
        else:
            self.description_label.configure(text=p.description or 'Описание к варианту не задано.')
        frame=self.editor.inner
        label(frame,'Тариф cᵢⱼ',size=10,color=MUTED).grid(row=0,column=0,padx=16,pady=15)
        for j in range(p.n):label(frame,f'B{j+1}'+(' · фикт.' if p.dummy_col and j==p.n-1 else ''),bold=True).grid(row=0,column=j+1,pady=15)
        label(frame,'Запас aᵢ',bold=True,color=GREEN).grid(row=0,column=p.n+1,padx=12)
        self.cost_entries=[];self.supply_entries=[];self.demand_entries=[]
        def entry(value,i,j,vector=False):
            e=ttk.Entry(frame,width=8,justify='center');e.insert(0,str(value));e.grid(row=i,column=j,padx=4,pady=5,ipady=4)
            dummy_input=(p.dummy_row and i==p.m) or (p.dummy_col and j==p.n)
            if not self.editing and not dummy_input:e.state(['readonly'])
            return e
        for i in range(p.m):
            label(frame,f'A{i+1}'+(' · фикт.' if p.dummy_row and i==p.m-1 else ''),bold=True).grid(row=i+1,column=0,padx=14)
            self.cost_entries.append([entry(p.costs[i][j],i+1,j+1) for j in range(p.n)])
            self.supply_entries.append(entry(p.supply[i],i+1,p.n+1,True))
        label(frame,'Спрос bⱼ',bold=True,color=GREEN).grid(row=p.m+1,column=0,padx=14,pady=12)
        self.demand_entries=[entry(p.demand[j],p.m+1,j+1,True) for j in range(p.n)]
        self.change_zoom()

    def read_problem(self):
        costs=tuple(tuple(int(e.get().strip()) for e in row) for row in self.cost_entries)
        a=tuple(int(e.get().strip()) for e in self.supply_entries)
        b=tuple(int(e.get().strip()) for e in self.demand_entries)
        if any(abs(x)>10**12 for x in (*a,*b,*(x for row in costs for x in row))):
            raise ValueError('Максимальное значение в интерфейсе — 1 000 000 000 000.')
        description=self.edit_source.description
        shortage=self.edit_source.shortage_costs
        if self.editing:
            description=self.description_entry.get().strip()
            shortage=tuple(int(x) for x in self.shortage_entry.get().split())
        return Problem(costs,a,b,self.edit_source.dummy_row,self.edit_source.dummy_col,description,shortage)

    def setup_error(self,error):
        self.setup_note.configure(text='Ошибка исходных данных.' if isinstance(error,Exception) else str(error),fg='#b33c41')

    def update_balance_stats(self):
        self.balance_stats.configure(text=f'Ошибки / подсказки: {self.balance_errors} / {self.balance_hints}')

    def balance_hint(self):
        self.balance_hints+=1
        self.update_balance_stats()
        p=self.edit_source
        supply=sum(p.supply[:-1] if p.dummy_row else p.supply)
        demand=sum(p.demand[:-1] if p.dummy_col else p.demand)
        if supply>demand:
            hint=f'Добавьте фиктивный столбец. Его спрос равен {supply} − {demand} = {supply-demand}.'
        elif demand>supply:
            hint=f'Добавьте фиктивную строку. Её запас равен {demand} − {supply} = {demand-supply}.'
            if p.shortage_costs:hint+=' Тарифы по условию: '+', '.join(map(str,p.shortage_costs))+'.'
        else:
            hint=f'Запас и спрос равны {supply}. Можно приступать к решению.'
        self.setup_note.configure(text=hint,fg=BLUE)

    def balance_error(self,message):
        self.balance_errors+=1
        self.update_balance_stats()
        self.setup_error(message)

    def check_balance(self):
        try:
            p=self.read_problem()
        except ValueError:
            self.balance_error('Ошибка исходных данных.');return
        totals=f'Производство: {sum(p.supply)}. Потребление: {sum(p.demand)}.'
        try:self.validate_editor(p)
        except ValueError:
            if p.dummy_row or p.dummy_col:self.balance_error(f'{totals} Проверьте баланс и исходные данные.')
            else:self.setup_note.configure(text=f'{totals} Баланс не соблюдён.',fg=INK)
            return
        self.setup_note.configure(text=f'{totals} Баланс соблюдён.',fg=GREEN)

    def add_dummy(self,side='col'):
        try:
            p=self.read_problem()
            if p.dummy_row or p.dummy_col:
                raise ValueError('Фиктивная вершина уже добавлена. Исправьте её объём и тарифы.')
            if side=='col':
                if p.n>=31:raise ValueError('Размерность превышена.')
                p=Problem(tuple(row+(0,) for row in p.costs),p.supply,p.demand+(0,),dummy_col=True,description=p.description,shortage_costs=p.shortage_costs)
            else:
                if p.m>=31:raise ValueError('Размерность превышена.')
                p=Problem(p.costs+((0,)*p.n,),p.supply+(0,),p.demand,dummy_row=True,description=p.description,shortage_costs=p.shortage_costs)
            self.edit_problem(p)
            target=self.demand_entries[-1] if side=='col' else self.supply_entries[-1]
            tariffs=[row[-1] for row in self.cost_entries] if side=='col' else self.cost_entries[-1]
            for field in [target,*tariffs]:field.delete(0,'end')
            target.focus_set()
            self.setup_note.configure(text='')
        except ValueError as error:self.setup_error(error)

    def validate_editor(self,p):
        p.validate_balance()

    def start(self):
        try:
            p=self.read_problem()
            self.validate_editor(p)
            self.lesson=Lesson(p)
            self.lesson.errors=self.balance_errors
            self.lesson.hints=self.balance_hints
        except ValueError:
            self.balance_error('Ошибка исходных данных.');return
        self.feedback='Условия приняты. Баланс проверен.'
        self.feedback_ok=True
        self.show_lesson()

    def show_lesson(self):
        self.clear();self.new_button.pack(side='right')
        self.summary=tk.Frame(self.body,bg=BG);self.summary.pack(fill='x',pady=(0,15))
        self.stat_labels=[]
        for title in ['СТОИМОСТЬ ПЛАНА','ИТЕРАЦИЯ','ОШИБКИ / ПОДСКАЗКИ']:
            card=tk.Frame(self.summary,bg='white',padx=18,pady=12);card.pack(side='left',fill='x',expand=True,padx=(0,10))
            label(card,title,size=8,color=MUTED).pack(anchor='w')
            val=label(card,'',size=20,bold=True);val.pack(anchor='w');self.stat_labels.append(val)
        self.workspace=tk.Frame(self.body,bg=BG);self.workspace.pack(fill='both',expand=True)
        self.workspace.columnconfigure(0,weight=1);self.workspace.columnconfigure(1,weight=0,minsize=350)
        self.workspace.rowconfigure(0,weight=1)
        left=tk.Frame(self.workspace,bg='white');left.grid(row=0,column=0,sticky='nsew',padx=(0,14))
        self.notebook=ttk.Notebook(left);self.notebook.pack(fill='both',expand=True)
        gridtab=tk.Frame(self.notebook,bg='white');originaltab=tk.Frame(self.notebook,bg='white');historytab=tk.Frame(self.notebook,bg='white')
        self.notebook.add(gridtab,text='Рабочая таблица');self.notebook.add(originaltab,text='Исходные данные');self.notebook.add(historytab,text='Журнал')
        self.matrix=Matrix(gridtab,self.select);self.matrix.pack(fill='both',expand=True,padx=12,pady=12)
        self.original_matrix=Matrix(originaltab,lambda cell:None);self.original_matrix.pack(fill='both',expand=True,padx=12,pady=12)
        if self.lesson.problem.description:
            desc=ScrollArea(self.notebook)
            self.notebook.add(desc,text='Условие')
            label(desc.inner,self.lesson.problem.description,wraplength=440,justify='left',padx=12,pady=12).pack(anchor='nw')
        self.log=tk.Text(historytab,bg='white',fg=INK,font=(FONT,11),wrap='word',relief='flat',padx=15,pady=15)
        self.logbar=ttk.Scrollbar(historytab,command=self.log.yview);self.log.configure(yscrollcommand=self.logbar.set)
        self.logbar.pack(side='right',fill='y');self.log.pack(fill='both',expand=True)
        question_scroll=ScrollArea(self.workspace)
        question_scroll.grid(row=0,column=1,sticky='nsew')
        question_scroll.grid_propagate(False)
        self.question=tk.Frame(question_scroll.inner,bg='white',padx=20,pady=20)
        self.question.pack(fill='both',expand=True)
        self.refresh()

    def select(self,cell):
        if self.lesson.phase not in ('cell','enter','cycle'):return
        if self.lesson.phase=='cycle':
            if cell in self.lesson.selected:self.lesson.selected.remove(cell)
            else:self.lesson.selected.add(cell)
        else:self.lesson.selected={cell}
        self.matrix.draw(self.lesson)
        self.selection.configure(text='Выбрано: '+self.lesson.cells_text(self.lesson.selected))

    def refresh(self):
        l=self.lesson;phase=l.phase
        step=1 if phase in ('cell','amount','basis') else 2 if phase=='potentials' else 3 if phase=='optimal' else 5 if phase=='done' else 4
        self.activate_nav(step)
        self.stat_labels[0].configure(text=str(l.state.cost) if l.state else 'строится')
        self.stat_labels[1].configure(text=str(l.state.iteration) if l.state else '0')
        self.stat_labels[2].configure(text=f'{l.errors} / {l.hints}')
        self.matrix.zoom=self.original_matrix.zoom=self.zoom.get()/100
        self.matrix.draw(l);self.original_matrix.draw(l,True)
        self.log.configure(state='normal');self.log.delete('1.0','end')
        for k,item in enumerate(l.history,1):self.log.insert('end',f'{k:02d}   {item}\n\n')
        self.log.configure(state='disabled');self.log.see('end')
        for widget in self.question.winfo_children():widget.destroy()
        titles={'cell':'Минимальный тариф','amount':'Объём перевозки','basis':'Начальный план готов','potentials':'Рассчитайте потенциалы','optimal':'Дальнейшее действие','enter':'Входящая клетка','cycle':'Постройте цикл','theta':'Определите θ','pivot':'Переход к новому плану','done':'Решение завершено'}
        label(self.question,f'ШАГ {step+1:02d}',size=9,bold=True,color=BLUE).pack(anchor='w')
        label(self.question,titles[phase],size=17,bold=True,wraplength=285,justify='left').pack(anchor='w',pady=(9,14))
        if phase=='cycle':
            label(self.question,'Выберите остальные вершины цикла. Уже выделенную входящую клетку выбирать повторно не нужно.',size=10,wraplength=285,justify='left').pack(anchor='w',pady=(0,8))
        self.selection=label(self.question,'Выбрано: —',size=10,color=BLUE,wraplength=285,justify='left')
        if phase in ('cell','enter','cycle'):self.selection.pack(anchor='w',pady=(16,4))
        self.answer=None;self.u_entry=None;self.v_entry=None
        if phase in ('amount','theta'):
            label(self.question,'Ваш ответ',size=10,bold=True).pack(anchor='w',pady=(18,5))
            self.answer=ttk.Entry(self.question,width=22,font=(FONT,15));self.answer.pack(fill='x');self.answer.bind('<Return>',lambda e:self.check())
        buttons=tk.Frame(self.question,bg='white');buttons.pack(fill='x',pady=(18,8))
        if phase=='optimal':
            ttk.Button(buttons,text='Завершить',style='Primary.TButton',command=lambda:self.check(True)).pack(side='left',expand=True,fill='x',padx=(0,6))
            ttk.Button(buttons,text='Продолжить',command=lambda:self.check(False)).pack(side='left',expand=True,fill='x')
        elif phase!='done':
            text='Показать новый план →' if phase=='pivot' else 'К потенциалам →' if phase=='basis' else 'Проверить ответ'
            ttk.Button(buttons,text=text,style='Primary.TButton',command=self.check).pack(fill='x')
        else:ttk.Button(buttons,text='Решить другую задачу',style='Primary.TButton',command=self._setup).pack(fill='x')
        self.feedback_label=label(self.question,'',size=10,color='#b33c41',bg='#fff0f0',wraplength=265,justify='left',anchor='w',padx=10,pady=10)
        self.update_feedback()
        self.hint_button=None
        if phase not in ('done','basis','pivot'):
            self.hint_button=ttk.Button(self.question,text='Подсказка',command=self.hint)
            self.hint_button.pack(fill='x',pady=(0,8))
        self.hint_label=label(self.question,'',size=10,color='#2454a6',bg='#edf4ff',wraplength=265,justify='left',anchor='w',padx=10,pady=10)

    def hint(self):
        self.hint_label.configure(text='Подсказка\n\n'+self.lesson.hint())
        self.hint_label.pack(fill='x',pady=(0,12))
        self.stat_labels[2].configure(text=f'{self.lesson.errors} / {self.lesson.hints}')

    def check(self,answer=None):
        try:
            if self.lesson.phase in ('amount','theta'):answer=int(self.answer.get().strip())
            elif self.lesson.phase=='potentials':
                values=[int(e.get().strip()) for e in self.matrix.potential_entries]
                answer=(values[:self.lesson.problem.m],values[self.lesson.problem.m:])
        except ValueError:
            self.lesson.errors+=1
            self.feedback='Ошибка ввода.';self.feedback_ok=False
            self.update_feedback();return
        accepted,feedback=self.lesson.check(answer)
        self.feedback,self.feedback_ok=('' if accepted else feedback),accepted
        if accepted:self.refresh()
        else:self.update_feedback()

    def update_feedback(self):
        self.stat_labels[2].configure(text=f'{self.lesson.errors} / {self.lesson.hints}')
        if self.feedback_ok:
            self.feedback_label.pack_forget()
        else:
            self.feedback_label.configure(text=self.feedback)
            self.feedback_label.pack(fill='x',pady=(0,12))


def main():
    if sys.platform=='win32':
        try:ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError,OSError):pass
    root=tk.Tk()
    if '--smoke-test' in sys.argv:root.withdraw()
    app=App(root)
    if '--smoke-test' in sys.argv:
        root.update_idletasks()
        app.check_balance()
        app.add_dummy()
        for row in app.cost_entries:row[-1].insert(0,'0')
        app.demand_entries[-1].insert(0,'90')
        app.start()
        root.update_idletasks()
        assert app.lesson is not None
        assert app.lesson.problem.n==4
        root.destroy()
        print('Tk startup, problem editor, balancing and lesson rendering: OK')
    else:root.mainloop()


if __name__=='__main__':main()
