"""Native Tk desktop interface and original procedural plant illustrations."""

from __future__ import annotations

from datetime import datetime
import math
import os
import queue
import random
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
import webbrowser

from book_forest.catalog import BY_ID, PLANTS
from book_forest.store import Store
from book_forest.weread import Client, sync

try:
    from book_forest.credentials import WEREAD_API_KEY as OWNER_KEY
except ImportError:
    OWNER_KEY = ""

BG = "#f4f2e9"
PANEL = "#fffdf7"
INK = "#203c32"
MUTED = "#668071"
ACCENT = "#397b60"
GROUND = "#e1e8cf"


def _rounded_card(c, x1, y1, x2, y2, radius, **kwargs):
    points = [x1+radius,y1, x2-radius,y1, x2,y1, x2,y1+radius,
              x2,y2-radius, x2,y2, x2-radius,y2, x1+radius,y2,
              x1,y2, x1,y2-radius, x1,y1+radius, x1,y1]
    return c.create_polygon(points,smooth=True,splinesteps=12,**kwargs)


def _blend(a, b, t):
    x = tuple(int(a[i:i + 2], 16) for i in (1, 3, 5))
    y = tuple(int(b[i:i + 2], 16) for i in (1, 3, 5))
    return "#" + "".join(f"{int(u * (1-t) + v * t):02x}" for u, v in zip(x, y))


def _time(value):
    try:
        return datetime.fromtimestamp(int(value)).strftime("%Y-%m-%d") if value else ""
    except (ValueError, TypeError, OverflowError):
        return ""


def draw_plant(c, x, y, plant, progress, highlights=0, thoughts=0, scale=1, tag="plant"):
    """Draw one plant from shape archetypes, with deterministic species variation."""
    growth = .24 + .76 * max(0, min(100, progress)) / 100
    height = (38 + 113 * growth) * scale
    spread = (20 + 40 * growth) * scale
    rng = random.Random(plant.id)
    green = plant.color
    dark = "#547c5d"
    stem = "#826e56"
    kwargs = {"tags": (tag,)}
    c.create_oval(x - 49*scale, y - 5*scale, x + 49*scale, y + 7*scale,
                  fill="#c7d7bc", outline="", **kwargs)

    def leaf(px, py, size, color=None):
        color = color or _blend(green, "#5d9d6f", .34)
        c.create_oval(px-size, py-size*.5, px+size, py+size*.5,
                      fill=color, outline="", **kwargs)

    def bloom(px, py, size=6):
        for angle in range(0, 360, 72):
            dx = math.cos(math.radians(angle)) * size*.8
            dy = math.sin(math.radians(angle)) * size*.8
            c.create_oval(px+dx-size*.48, py+dy-size*.48, px+dx+size*.48, py+dy+size*.48,
                          fill=green, outline="", **kwargs)
        c.create_oval(px-2*scale, py-2*scale, px+2*scale, py+2*scale,
                      fill="#f5d67a", outline="", **kwargs)

    if plant.form == "tree":
        trunk_top = y-height*.72
        c.create_line(x, y, x, trunk_top, width=max(2, 3.8*scale+growth*3*scale), fill=stem, **kwargs)
        for i in range(7):
            side = -1 if i % 2 else 1
            yy = y-height*(.37 + .074*i)
            dx = side*spread*(.45 + (i % 3)*.16)
            c.create_line(x, yy, x+dx, yy-height*.17, fill=stem, width=2*scale, **kwargs)
        clusters = [(0,-.92,.53),(-.55,-.67,.43),(.55,-.68,.43),(-.32,-.96,.43),(.31,-1.04,.43)]
        for ox, oy, radius in clusters:
            px, py, rr = x+spread*ox, y+height*oy, spread*radius
            c.create_oval(px-rr,py-rr*.8,px+rr,py+rr*.8,
                          fill=_blend(green,"#689c6c",rng.uniform(.15,.42)), outline="", **kwargs)
            c.create_oval(px-rr*.72,py-rr*.67,px+rr*.12,py-rr*.12,
                          fill=_blend(green,"#e2edbf",.31),outline="",**kwargs)
        for i in range(min(14, highlights)):
            theta = i*2.4
            px = x+math.sin(theta)*spread*.72
            py = y-height*(.7+.32*((i*7)%11)/11)
            leaf(px, py, 3.4*scale, "#ebd889")
        for i in range(min(9, thoughts)):
            theta = i*2.75
            px = x+math.sin(theta)*spread*.68
            py = y-height*(.67+.34*((i*3)%9)/9)
            bloom(px, py, 4*scale)
    elif plant.form == "shrub":
        for i in range(7):
            side = (i-3)/3
            px, py = x+side*spread*.72, y-height*(.48+(.08 if i%2 else 0))
            c.create_line(x,y-5*scale,px,py,fill=stem,width=2*scale, **kwargs)
            radius = spread*.27
            c.create_oval(px-radius,py-radius,px+radius,py+radius,
                          fill=_blend(green,"#5c9f77",i/12),outline="", **kwargs)
        for i in range(min(15, highlights+thoughts)):
            px = x+(i%5-2)*spread*.33
            py = y-height*(.47+(i//5)*.16)
            bloom(px, py, (4 if i < thoughts else 2.3)*scale)
    elif plant.form == "flower":
        stems = 1 + min(4, int(growth*4))
        for i in range(stems):
            px = x+(i-(stems-1)/2)*spread*.48
            py = y-height*(.62+(.18 if i%2 else .0))
            c.create_line(x+(i-(stems-1)/2)*4*scale,y,px,py,fill=dark,width=2.5*scale, **kwargs)
            leaf((x+px)/2-7*scale,(y+py)/2,8*scale)
            bloom(px,py,(9 if i==0 else 7)*scale)
        for i in range(min(10, thoughts)):
            bloom(x+(i%5-2)*spread*.3,y-(i//5+1)*11*scale,3*scale)
    elif plant.form == "vine":
        points = [x,y]
        for i in range(1, 12):
            points.extend([x+math.sin(i*.8)*spread*.65,y-height*i/11])
        c.create_line(*points,fill=dark,width=3*scale,smooth=True, **kwargs)
        for i in range(1, 11):
            px = x+math.sin(i*.8)*spread*.65
            py = y-height*i/11
            leaf(px+(11 if i%2 else -11)*scale,py,7*scale)
            if i%3==0 or i <= thoughts:
                bloom(px,py,4*scale)
    elif plant.form == "fern":
        for side in (-1, 0, 1):
            c.create_line(x,y,x+side*spread*.75,y-height*(.6 if side else 1),
                          fill=dark,width=2*scale,smooth=True, **kwargs)
            for i in range(1,9):
                px=x+side*spread*.75*i/9
                py=y-height*(.6 if side else 1)*i/9
                leaf(px+8*scale,py+2*scale,5*scale)
                leaf(px-8*scale,py-2*scale,5*scale)
        for i in range(min(thoughts,7)):
            c.create_oval(x+(i-3)*5*scale-2*scale,y-5*scale,
                          x+(i-3)*5*scale+2*scale,y-1*scale,fill="#e9bc77",outline="", **kwargs)
    else:  # succulent
        for i in range(12):
            angle=i*math.pi/6
            dx=math.cos(angle)*spread*.58
            dy=math.sin(angle)*spread*.13
            c.create_polygon(x,y-height*.35,x+dx-8*scale,y-height*.35+dy,
                             x+dx,y-height*(.7 if i%3==0 else .55)+dy,
                             x+dx+8*scale,y-height*.35+dy,
                             fill=_blend(green,"#619b7c",i/24),outline="", **kwargs)
        for i in range(min(thoughts,6)):
            bloom(x+(i-2.5)*7*scale,y-height*(.65+(.08 if i%2 else 0)),3*scale)


class App:
    def __init__(self, root):
        self.root = root
        self.store = Store()
        self.api_key = os.environ.get("WEREAD_API_KEY") or OWNER_KEY
        self.queue = queue.Queue()
        self.busy = False
        self.selected = None
        self.visible_books = []
        self.tree_tags = {}
        self.detail_window = None
        self._pulse_after = None
        self._sparkles = []
        self._sparkle_phase = 0
        root.title("书籍森林 · Book Forest")
        root.geometry("1320x800")
        root.minsize(1020,650)
        root.configure(bg=BG)
        self._build()
        self.reload()
        root.after(100,self._drain)
        root.after(90,self._animate_sparkles)
        root.protocol("WM_DELETE_WINDOW",self._close)

    def _button(self,parent,label,command):
        return tk.Button(parent,text=label,command=command,bg=ACCENT,fg="white",activebackground="#245e4a",
                         activeforeground="white",relief="flat",padx=12,pady=8,cursor="hand2",
                         font=("Microsoft YaHei UI",10))

    def _build(self):
        header=tk.Frame(self.root,bg=INK,height=80)
        header.pack(fill="x")
        tk.Label(header,text="书 籍 森 林",font=("Microsoft YaHei UI",20,"bold"),bg=INK,fg="#f7f2dc").pack(side="left",padx=24,pady=17)
        tk.Label(header,text="❧  让阅读慢慢生长",bg=INK,fg="#d0e3c7",font=("Microsoft YaHei UI",10)).pack(side="left")
        actions=tk.Frame(header,bg=INK)
        actions.pack(side="right",padx=19)
        for name,action in (("连接微信读书",self.connect),("同步书架",self.start_sync),("植物图鉴",self.open_catalog)):
            self._button(actions,name,action).pack(side="left",padx=4)

        body=tk.Frame(self.root,bg=BG)
        body.pack(fill="both",expand=True,padx=20,pady=(18,12))
        left=tk.Frame(body,bg=PANEL,width=258)
        left.pack(side="left",fill="y",padx=(0,15))
        left.pack_propagate(False)
        center=tk.Frame(body,bg=PANEL)
        center.pack(side="left",fill="both",expand=True)

        tk.Label(left,text="我的书架",font=("Microsoft YaHei UI",15,"bold"),bg=PANEL,fg=INK).pack(anchor="w",padx=15,pady=(18,8))
        self.search=tk.StringVar()
        self.search.trace_add("write",lambda *_:self.reload())
        tk.Entry(left,textvariable=self.search,font=("Microsoft YaHei UI",11),relief="solid",bd=1).pack(fill="x",padx=14,pady=(0,12),ipady=6)
        self.book_list=tk.Listbox(left,relief="flat",bg=PANEL,fg=INK,selectbackground="#d5e5d2",
                                  selectforeground=INK,activestyle="none",font=("Microsoft YaHei UI",11),bd=0)
        self.book_list.pack(fill="both",expand=True,padx=11)
        self.book_list.bind("<<ListboxSelect>>",self._from_list)
        tk.Label(left,text="点击书名或植物，翻开阅读痕迹",bg=PANEL,fg=MUTED,
                 font=("Microsoft YaHei UI",9)).pack(anchor="w",padx=14,pady=(10,5))
        self._button(left,"体验示例",self.demo).pack(fill="x",padx=12,pady=(7,5))
        utilities=tk.Frame(left,bg=PANEL)
        utilities.pack(fill="x",padx=10,pady=(2,13))
        for name,action in (("清除示例",self.clear_demo),("导出备份",self.export_backup),("恢复备份",self.import_backup)):
            tk.Button(utilities,text=name,command=action,bg=PANEL,fg=MUTED,relief="flat",
                      cursor="hand2",font=("Microsoft YaHei UI",9)).pack(side="left",expand=True)

        tk.Label(center,text="我的阅读森林",font=("Microsoft YaHei UI",20,"bold"),bg=PANEL,fg=INK).pack(anchor="w",padx=24,pady=(21,3))
        tk.Label(center,text="一书一株植物。阅读让它生长，划线和想法让它拥有自己的模样。",
                 font=("Microsoft YaHei UI",10),bg=PANEL,fg=MUTED).pack(anchor="w",padx=25,pady=(0,10))
        self.summary=tk.StringVar(value="")
        tk.Label(center,textvariable=self.summary,font=("Microsoft YaHei UI",11,"bold"),
                 bg="#e6eee0",fg=ACCENT,anchor="w",padx=15,pady=10).pack(fill="x",padx=20,pady=(0,12))
        canvas_box=tk.Frame(center,bg=PANEL)
        canvas_box.pack(fill="both",expand=True,padx=10,pady=(0,9))
        self.canvas=tk.Canvas(canvas_box,bg="#eaf1e8",highlightthickness=0)
        bar=ttk.Scrollbar(canvas_box,orient="vertical",command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right",fill="y");self.canvas.pack(side="left",fill="both",expand=True)
        self.canvas.bind("<Configure>",lambda _:self.draw())
        self.canvas.bind("<MouseWheel>",lambda e:self.canvas.yview_scroll(int(-e.delta/120),"units"))

        self.status=tk.StringVar(value="点击「同步书架」更新微信读书数据" if self.api_key else "离线可用 · 连接微信读书后点击「同步书架」")
        tk.Label(self.root,textvariable=self.status,anchor="w",bg=BG,fg=MUTED,font=("Microsoft YaHei UI",10)).pack(fill="x",padx=21,pady=(0,10))

    def reload(self):
        self.visible_books=self.store.books(self.search.get())
        self.book_list.delete(0,"end")
        for b in self.visible_books:
            progress=f"{b['progress']}%" if b["synced_at"] else "进度待同步"
            self.book_list.insert("end",f"{b['title']}  ·  {progress}")
        count,notes=self.store.counts()
        finished=sum(b["progress"]>=100 for b in self.store.books())
        self.summary.set(f"{count} 本书     ·     {finished} 本读完     ·     {notes} 条阅读痕迹")
        self.draw()
        if self.detail_window and self.detail_window.winfo_exists():self.show_detail()

    def draw(self):
        c=self.canvas
        if not c.winfo_exists():return
        c.delete("all")
        width=max(c.winfo_width(),480)
        columns=max(2,min(6,width//188))
        rows=max(1,math.ceil(len(self.visible_books)/columns))
        full_height=max(c.winfo_height(),rows*245+90)
        for stripe in range(0,full_height,16):
            ratio=min(1,stripe/max(full_height,1))
            c.create_rectangle(0,stripe,width,stripe+17,fill=_blend("#f2f8ef","#e4edde",ratio),outline="")
        c.create_oval(width-160,-68,width+55,145,fill="#fff8dd",outline="")
        for i in range(0,full_height,245):
            c.create_oval(-90,i+168,width+110,i+265,fill="#dce9d8",outline="")
            c.create_oval(-30,i+196,width+75,i+254,fill="#d4e3cb",outline="")
            rng=random.Random(i)
            for _ in range(max(6,width//75)):
                gx=rng.randrange(max(1,width))
                gy=i+224+rng.randrange(17)
                c.create_line(gx,gy,gx+2,gy-5,fill="#a5c397",width=2)
                if rng.randrange(4)==0:
                    c.create_oval(gx-2,gy-8,gx+2,gy-4,fill="#edcf96",outline="")
        self._sparkles=[]
        for row in range(rows):
            for j in range(3):
                rng=random.Random(row*43+j*17)
                px=rng.uniform(25,max(26,width-25))
                py=row*245+rng.uniform(30,105)
                dot=c.create_oval(px-2,py-2,px+2,py+2,fill="#e5c87e",outline="")
                self._sparkles.append((dot,px,py,row+j*2.2))
        self.tree_tags={}
        if not self.visible_books:
            c.create_text(width/2,185,text="森林还在等待第一本书\n\n点击「同步书架」，或用「体验示例」先逛一逛。",
                          fill=MUTED,font=("Microsoft YaHei UI",15),justify="center")
        for index,b in enumerate(self.visible_books):
            col,row=index%columns,index//columns
            x=(col+.5)*width/columns
            y=row*245+205
            plant=BY_ID.get(b["plant_id"])
            if not plant:continue
            notes=self.store.notes(b["book_id"])
            h=sum(n["kind"]=="highlight" for n in notes)
            t=sum(n["kind"]=="thought" for n in notes)
            tag=f"book_{index}"
            self.tree_tags[tag]=b["book_id"]
            card=f"card_{index}"
            _rounded_card(c,x-84,y-180,x+84,y+64,16,fill="#d8e4d7",outline="",tags=(tag,))
            _rounded_card(c,x-84,y-184,x+84,y+58,16,fill="#fffef9",
                          outline="#a7c7ab" if b["book_id"]==self.selected else "#e4ecdf",
                          width=2 if b["book_id"]==self.selected else 1,tags=(tag,card))
            c.create_oval(x-63,y-155,x+63,y-17,fill="#f0f6e9",outline="",tags=(tag,))
            draw_plant(c,x,y-7,plant,b["progress"],h,t,scale=.88,tag=tag)
            title=b["title"][:11]+("…" if len(b["title"])>11 else "")
            c.create_text(x,y+15,text=title,fill=INK,font=("Microsoft YaHei UI",10,"bold"),tags=(tag,))
            progress=f"{b['progress']}%" if b["synced_at"] else "进度待同步"
            c.create_text(x,y+38,text=f"{plant.name}  ·  {progress}",fill=MUTED,
                          font=("Microsoft YaHei UI",9),tags=(tag,))
            c.tag_bind(tag,"<Button-1>",lambda _,bid=b["book_id"]:self.select(bid))
            c.tag_bind(tag,"<Enter>",lambda _,card=card:c.itemconfigure(card,outline="#91ba97",width=2))
            c.tag_bind(tag,"<Leave>",lambda _,card=card,bid=b["book_id"]:
                       c.itemconfigure(card,outline="#a7c7ab" if bid==self.selected else "#e4ecdf",
                                       width=2 if bid==self.selected else 1))
        c.configure(scrollregion=(0,0,width,full_height))

    def _animate_sparkles(self):
        if not self.root.winfo_exists():return
        self._sparkle_phase+=.12
        for dot,x,y,offset in self._sparkles:
            dx=math.sin(self._sparkle_phase+offset)*4
            dy=math.cos(self._sparkle_phase*.7+offset)*4
            self.canvas.coords(dot,x+dx-2,y+dy-2,x+dx+2,y+dy+2)
        self.root.after(90,self._animate_sparkles)

    def _from_list(self,_):
        selection=self.book_list.curselection()
        if selection and selection[0]<len(self.visible_books):
            self.select(self.visible_books[selection[0]]["book_id"],from_list=True)

    def select(self,book_id,from_list=False):
        self.selected=book_id
        if not from_list:
            for i,b in enumerate(self.visible_books):
                if b["book_id"]==book_id:
                    self.book_list.selection_clear(0,"end")
                    self.book_list.selection_set(i)
                    self.book_list.see(i)
                    break
        self.draw();self._pulse(book_id);self._open_detail();self.show_detail()

    def _pulse(self, book_id):
        if self._pulse_after:
            self.root.after_cancel(self._pulse_after)
            self._pulse_after=None
        try:
            index=next(i for i,b in enumerate(self.visible_books) if b["book_id"]==book_id)
        except StopIteration:
            return
        c=self.canvas
        width=max(c.winfo_width(),480)
        columns=max(2,min(6,width//188))
        x=(index%columns+.5)*width/columns
        y=(index//columns)*245+205
        def frame(step):
            if not c.winfo_exists():return
            c.delete("selection_pulse")
            if step>=12:
                self._pulse_after=None
                return
            radius=30+step*4
            c.create_oval(x-radius,y-63-radius*.35,x+radius,y-63+radius*.35,
                          outline=_blend("#8abf92","#eaf1e8",step/12),
                          width=max(1,3-step//5),tags="selection_pulse")
            self._pulse_after=self.root.after(45,lambda:frame(step+1))
        frame(0)

    def _open_detail(self):
        if self.detail_window and self.detail_window.winfo_exists():
            self.detail_window.lift()
            return
        win=tk.Toplevel(self.root)
        win.title("书籍森林 · 阅读痕迹")
        win.geometry("610x690")
        win.minsize(440,400)
        win.configure(bg=PANEL)
        self.detail_window=win
        self.detail=tk.Text(win,bg=PANEL,fg=INK,relief="flat",wrap="word",padx=26,pady=23,
                            font=("Microsoft YaHei UI",11),spacing2=5,cursor="arrow")
        scroll=ttk.Scrollbar(win,command=self.detail.yview)
        self.detail.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right",fill="y");self.detail.pack(fill="both",expand=True)
        self.detail.tag_configure("heading",font=("Microsoft YaHei UI",19,"bold"),foreground=INK,spacing3=12)
        self.detail.tag_configure("sub",font=("Microsoft YaHei UI",11,"bold"),foreground=ACCENT,spacing1=16)
        self.detail.tag_configure("muted",foreground=MUTED)
        self.detail.configure(state="disabled")

    def show_detail(self):
        if not self.detail_window or not self.detail_window.winfo_exists():return
        box=self.detail
        box.configure(state="normal");box.delete("1.0","end")
        b=self.store.get_book(self.selected) if self.selected else None
        if not b:
            box.insert("end","走进森林\n","heading")
            box.insert("end","点击一株植物，看看它属于哪本书。\n\n划线会留下叶片；你的想法会让植物开花。\n\n")
            count,notes=self.store.counts()
            box.insert("end",f"{count} 本书 · {notes} 条阅读痕迹\n\n", "sub")
        else:
            p=BY_ID.get(b["plant_id"])
            notes=self.store.notes(b["book_id"])
            box.insert("end",b["title"]+"\n","heading")
            box.insert("end",f"{b['author']}\n\n","muted")
            if p:
                box.insert("end",p.name+"\n","sub")
                box.insert("end",p.description+"\n")
                box.insert("end",p.scientific+"\n\n","muted")
            progress=f"{b['progress']}%" if b["synced_at"] else "待同步"
            box.insert("end",f"阅读进度  {progress}\n","sub")
            if b["last_read_at"]:box.insert("end",f"最近阅读：{_time(b['last_read_at'])}\n")
            box.insert("end",f"阅读痕迹  {len(notes)} 条\n","sub")
            if not notes:box.insert("end","你划下的句子和写过的想法，会在同步后长到这里。\n")
            for n in notes:
                label="✦ 我的想法" if n["kind"]=="thought" else "❧ 划线"
                place=f" · {n['chapter_name']}" if n["chapter_name"] else ""
                box.insert("end",f"\n{label}{place}\n","sub")
                if n["excerpt"]:box.insert("end",n["excerpt"][:450]+"\n","muted")
                box.insert("end",n["content"][:1300]+"\n")
            if p:
                box.insert("end","\n植物资料：Kew POWO（点击打开）\n","sub")
                box.tag_add("link","end-2l","end-1l")
                box.tag_configure("link",foreground="#3677a2",underline=True)
                box.tag_bind("link","<Button-1>",lambda _,url=p.source_url:webbrowser.open(url))
        box.configure(state="disabled")

    def connect(self):
        key=simpledialog.askstring("连接微信读书","输入从微信读书官方 Skill 页面获取的本人 API Key：",
                                   show="*",parent=self.root)
        if key is not None:
            self.api_key=key.strip()
            self.status.set("已准备好同步 · 密钥只保存在本次运行的内存中" if self.api_key else "已清除本次运行的 API Key")

    def start_sync(self):
        if self.busy:return
        if not self.api_key:
            self.connect()
            if not self.api_key:return
        self.busy=True
        self.status.set("正在连接微信读书…")
        def work():
            try:
                client=Client(self.api_key)
                sync(client,lambda kind,payload:self.queue.put((kind,payload)))
            except Exception as exc:
                self.queue.put(("error",str(exc)))
        threading.Thread(target=work,daemon=True).start()

    def _drain(self):
        changed=False
        try:
            while True:
                kind,payload=self.queue.get_nowait()
                if kind=="status":self.status.set(payload)
                elif kind=="shelf":
                    try:
                        for raw in payload:
                            self.store.upsert_book(str(raw["bookId"]),raw["title"],raw.get("author") or "",
                                                   raw.get("readerLink") or raw.get("deepLink") or "")
                        changed=True
                        count,_=self.store.counts()
                        self.status.set(f"已载入 {count} 本书，阅读进度正在逐本更新…")
                    except Exception as exc:
                        self.status.set(f"书架本地保存失败：{exc}")
                elif kind=="book":
                    try:
                        raw,progress,notes=payload
                        book_id=str(raw["bookId"])
                        self.store.upsert_book(book_id,raw["title"],raw.get("author") or "",
                                               raw.get("readerLink") or raw.get("deepLink") or "")
                        if progress is not None:
                            self.store.update_progress(book_id,progress["progress"],progress.get("chapterUid"),
                                                       progress.get("recordReadingTime") or 0,
                                                       progress.get("updateTime"),progress.get("finishTime"))
                        if notes is not None:self.store.put_notes(book_id,notes)
                        changed=True
                    except Exception as exc:
                        self.status.set(f"本地保存失败：{exc}")
                elif kind=="done":
                    self.busy=False
                    count,notes=self.store.counts()
                    self.status.set(f"同步完成 · {count} 本书、{notes} 条阅读痕迹；本轮 {payload[0]} 本成功，{payload[1]} 本部分失败")
                elif kind=="error":
                    self.busy=False
                    self.status.set("同步失败 · 本地旧记录仍可查看")
                    messagebox.showerror("同步未完成",payload,parent=self.root)
        except queue.Empty:
            pass
        if changed:self.reload()
        if self.root.winfo_exists():self.root.after(150,self._drain)

    def demo(self):
        samples=[("demo:1","山茶与下午",14),("demo:2","慢慢读完的河",56),("demo:3","从山间到海边",100),
                 ("demo:4","夜里的植物学",34),("demo:5","星空与远方",78)]
        for bid,title,progress in samples:
            self.store.upsert_book(bid,"[示例] "+title,"体验记录")
            self.store.update_progress(bid,progress)
        self.store.put_notes("demo:2",[
            {"note_id":"demo:h1","kind":"highlight","content":"读到这里，想要把这一句留下。"},
            {"note_id":"demo:t1","kind":"thought","content":"这段话让我重新理解了旅程。","excerpt":"读到这里，想要把这一句留下。"},
        ])
        self.reload()
        self.status.set("已种下 5 本示例书 · [示例] 记录可与真实书籍区分")

    def clear_demo(self):
        self.store.remove_demo()
        if self.selected and self.selected.startswith("demo:"):
            self.selected=None
        self.reload()
        self.status.set("示例书已清除 · 真实书籍不受影响")

    def open_catalog(self):
        win=tk.Toplevel(self.root)
        win.title("植物图鉴 · 48 种植物")
        win.geometry("780x620")
        win.configure(bg=BG)
        tk.Label(win,text="植物图鉴",font=("Microsoft YaHei UI",20,"bold"),bg=BG,fg=INK).pack(anchor="w",padx=20,pady=16)
        frame=tk.Frame(win,bg=BG);frame.pack(fill="both",expand=True,padx=16,pady=(0,16))
        names=tk.Listbox(frame,width=20,exportselection=False,font=("Microsoft YaHei UI",11),relief="flat",bg=PANEL)
        names.pack(side="left",fill="y")
        preview=tk.Canvas(frame,bg="#eaf0df",height=270,highlightthickness=0)
        preview.pack(side="top",fill="both",expand=True,padx=(16,0))
        description=tk.Label(frame,bg=BG,fg=INK,wraplength=520,justify="left",font=("Microsoft YaHei UI",12))
        description.pack(side="bottom",fill="x",padx=18,pady=16)
        for p in PLANTS:names.insert("end",p.name)
        def pick(_=None):
            selected=names.curselection()
            if not selected:return
            p=PLANTS[selected[0]]
            preview.delete("all")
            w=max(preview.winfo_width(),400)
            draw_plant(preview,w/2,220,p,100,4,3,1.35)
            description.configure(text=f"{p.name} · {p.scientific}\n\n{p.description}\n\n类别：{p.form}   |   点击名称可对照 Kew POWO 资料")
        names.bind("<<ListboxSelect>>",pick)
        names.selection_set(0)
        win.after(100,pick)
        self._button(win,"在 Kew POWO 查看当前植物",lambda:webbrowser.open(PLANTS[names.curselection()[0]].source_url) if names.curselection() else None).pack(pady=(0,14))

    def export_backup(self):
        filename=filedialog.asksaveasfilename(defaultextension=".sqlite3",filetypes=[("SQLite 备份","*.sqlite3")],
                                              initialfile="BookForest-backup-"+datetime.now().strftime("%Y%m%d")+".sqlite3")
        if filename:
            try:self.store.backup(filename);self.status.set("备份已保存："+filename)
            except Exception as exc:messagebox.showerror("备份失败",str(exc),parent=self.root)

    def import_backup(self):
        filename=filedialog.askopenfilename(filetypes=[("SQLite 备份","*.sqlite3"),("所有文件","*.*")])
        if not filename:return
        if not messagebox.askyesno("恢复备份","即将用所选备份替换当前森林。程序会先自动保存当前数据副本。继续吗？",parent=self.root):return
        try:
            rescue=self.store.restore(filename)
            self.selected=None;self.reload()
            self.status.set(f"恢复完成 · 原数据副本：{rescue}")
        except Exception as exc:messagebox.showerror("恢复失败",str(exc),parent=self.root)

    def _close(self):
        if self.busy and not messagebox.askyesno("同步进行中","同步尚未完成，现在退出吗？",parent=self.root):return
        self.api_key=""
        self.store.close()
        self.root.destroy()


def launch():
    root=tk.Tk()
    App(root)
    root.mainloop()
