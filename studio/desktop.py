"""MarkIt native Windows editor."""
import copy
import ctypes
import datetime
import hashlib
import json
import math
import os
import queue
import shutil
import subprocess
import tempfile
import threading
import time
import tkinter as tk
import uuid
from pathlib import Path
from tkinter import filedialog, messagebox

from PIL import Image, ImageDraw, ImageGrab, ImageTk

from . import drawing, example, kit, logo, snipping
from . import server as store

TOOLS={  # name: icon, shortcut, what the status bar says while the tool is active
    "Select":("select","V","Click a mark to select it. Drag it to move, or drag a handle to reshape."),
    "Pin":("pin","N","Click a feature, then type what should change."),
    "Highlight":("highlight","G","Drag over the area that should change."),
    "Arrow":("arrow","A","Drag towards the feature you mean."),
    "Text":("text","T","Click where the text should sit on the drawing."),
    "Pen":("pen","P","Drag to sketch freehand."),
    "Box":("box","R","Drag to outline an area."),
    "Ellipse":("ellipse","O","Drag to circle a feature."),
    "Pan":("pan","H","Drag to move around. The wheel zooms and a middle-drag pans with any tool."),
}
GROUPS={"Pin","Box","Pan"}  # tools that open a new group on the toolbar
SHAPES={"Arrow","Highlight","Box","Ellipse"}
WEIGHTS=(("Fine",.65),("Standard",1),("Bold",1.6))
IMAGE_TYPES=[("Image files","*.png *.jpg *.jpeg *.bmp *.tif *.tiff")]
TITLE="MarkIt"


def text(parent,value="",*,size=13,bold=False,fg=kit.TEXT,bg=None,**kw):
    kw.setdefault("anchor","w")
    return tk.Label(parent,text=value,font=kit.font(size,bold),background=bg or parent["bg"],foreground=fg,bd=0,**kw)


def divider(parent):
    tk.Frame(parent,bg=kit.LINE,width=kit.px(1),height=kit.px(20)).pack(side="left",padx=kit.px(7))


QUOTES={ord(c):c*2 for c in "'‘’‚‛"}  # PowerShell reads each of these as a single quote


def quoted(path):
    """A path in single quotes for PowerShell, which then expands nothing in it."""
    return "'"+str(path).translate(QUOTES)+"'"


def publisher_ready():
    """Whether Draftmark.exe is built, and from the source as it is now. One built before an update that changed
    the source can save where this editor no longer looks."""
    try:
        built=(store.APP/"Draftmark.exe").stat().st_mtime
        return all(source.stat().st_mtime<=built for source in (store.APP/"src").glob("*.cs"))
    except OSError:
        return False


def left_behind():
    """What MarkIt says as it opens when work an earlier version saved could not be moved to where it saves now."""
    return "\n".join([
        "MarkIt now keeps what it saves here:","",str(store.FILES),"",
        "Some of what an earlier version saved could not be moved there. It is still in MarkIt's own folder, in Reviews, "
        "StudioData and Exports:","",str(store.APP),"",
        "Close any program that has those files open, then start MarkIt again. If that does not move them, for example "
        "because the two folders are on different drives, move what is in each of the three folders into the folder of "
        "the same name in the new place yourself."])


def agent_prompt():
    """What Add content copies for an agent: how to send pictures of the design to this copy of MarkIt."""
    publisher=store.APP/"Draftmark.exe"
    build=[] if publisher_ready() else [
        "MarkIt's publisher, Draftmark.exe, is not in that folder yet, or is older than its source. Build it first with this "
        "PowerShell command. Build.ps1 compiles MarkIt's own C# source, in its src folder, with the .NET compiler that comes "
        "with Windows:","",
        f"powershell -ExecutionPolicy Bypass -File {quoted(store.APP/'Build.ps1')} -OutputPath {quoted(publisher)}",""]
    return "\n".join([
        "Add pictures of the design we are working on to MarkIt, so that I can mark the changes I want on them. This needs "
        "an agent that can run PowerShell commands on this Windows PC. If you cannot, say so, and I will add the pictures "
        "myself.","",
        "MarkIt is on this computer, in this folder:",str(store.APP),"",*build,
        "1. Save each view I need as an image file: PNG is best, and JPEG, BMP and TIFF also work. For a 3D design that is "
        "usually an isometric view and the front, top and right views, each filling its picture. Name each file after its "
        "view (Isometric.png, Front.png), because the file name becomes the name of the view.",
        "2. Send them to MarkIt with this PowerShell command, with the design's name and revision as the title. Inside the "
        "single quotes, write any apostrophe twice:","",
        f"& {quoted(publisher)} --publish --title '<design and revision>' '<first image>' '<second image>' | Out-String","",
        "Keep | Out-String: it makes PowerShell wait for the publisher and show what it prints. One STL file, or the link of "
        "an Onshape Part Studio or Assembly tab, can go in place of the images, and MarkIt then makes the seven standard "
        "views itself. The Onshape link works only when my Onshape API keys are set as the Windows user environment "
        "variables ONSHAPE_ACCESS_KEY and ONSHAPE_SECRET_KEY. If they are not, use images.",
        "3. When it works, the command prints the folder it wrote and $LASTEXITCODE is 0. When it fails, it prints a line "
        "that starts with \"MarkIt:\" and gives the reason, and $LASTEXITCODE is 1. If MarkIt is open it shows the views, "
        "or says that they have arrived, within a few seconds. Otherwise they are there the next time it is opened. Tell "
        "me when they are in.",
        "If Windows will not run Draftmark.exe (for example \"An Application Control policy has blocked this file\"), or "
        "the file has gone, do not change any security setting and do not rebuild it again and again. Tell me the folder "
        "the pictures are in, and I will add them myself with Add content > Image files.","",
        "I will mark them up and paste back the numbered pictures with a change request. Wait for that before you change "
        "the design."])


def tint(color,fraction=.1,base=None):
    # The panel's own color with a little of a mark's color in it, or the words' color with a lot of it.
    base=[int((base or kit.SURFACE)[i:i+2],16) for i in (1,3,5)]
    return "#"+"".join(f"{round(b+(int(color[i:i+2],16)-b)*fraction):02x}" for i,b in zip((1,3,5),base))


class NoteBox(tk.Frame):
    """The note editor that opens beside a mark on the drawing."""
    def __init__(self,app,mark,fresh):
        super().__init__(app.canvas,bg=mark["Color"],padx=kit.px(2),pady=kit.px(2),cursor="arrow")
        self.app,self.mark,self.fresh,self.original=app,mark,fresh,mark["Text"]
        body=tk.Frame(self,bg=kit.SURFACE,padx=kit.px(10),pady=kit.px(8))
        body.pack()
        head=tk.Frame(body,bg=kit.SURFACE)
        head.pack(fill="x")
        self.tag=tk.Label(head,image=app.badge(mark),bg=kit.SURFACE,bd=0)
        self.tag.pack(side="left")
        self.title=text(head,"Text on the drawing" if mark["Kind"]=="Text" else "What should change?",size=12,bold=True,fg=tint(mark["Color"],.6,kit.TEXT))
        self.title.pack(side="left",padx=kit.px(8))
        self.entry=tk.Text(body,width=36,height=2,wrap="word",undo=True,font=kit.font(13),bg=kit.SURFACE,fg=kit.TEXT,
                           insertbackground=kit.INK,selectbackground=kit.EDGE,selectforeground=kit.TEXT,
                           relief="flat",bd=0,highlightthickness=0,padx=0,pady=kit.px(6))
        self.entry.insert("1.0",mark["Text"])
        self.entry.edit_reset()  # Ctrl+Z in the box must not undo the note it opened with
        self.entry.pack(fill="x")
        text(body,"Enter to save  ·  Shift+Enter for a new line  ·  Esc to cancel",size=11,fg=kit.FAINT).pack(anchor="w")
        self.entry.bind("<Return>",lambda e:(app.close_note(),"break")[1])
        self.entry.bind("<Shift-Return>",lambda e:None)
        self.entry.bind("<Escape>",lambda e:(app.close_note(keep=False),"break")[1])
        self.entry.bind("<KeyRelease>",lambda e:app.typing(self))
        self.entry.bind("<FocusOut>",lambda e:app.root.after_idle(app.note_blur,self))

    def value(self):
        return self.entry.get("1.0","end-1c").strip()

    def fit(self):
        # Only a box that has been placed has a width to wrap its text to.
        self.entry.update_idletasks()
        lines=self.entry.count("1.0","end","displaylines")
        self.entry.configure(height=max(2,min(6,lines[0] if lines else 1)))

    def recolor(self):
        self.configure(bg=self.mark["Color"])
        self.title.configure(fg=tint(self.mark["Color"],.6,kit.TEXT))
        self.tag.configure(image=self.app.badge(self.mark))


class Card(tk.Frame):
    """One numbered change in the side panel, in the color of its mark."""
    def __init__(self,app,mark):
        n,color=mark["Number"],mark["Color"]
        super().__init__(app.notes.body,bg=color,highlightthickness=kit.px(1))
        self.app,self.mark=app,mark
        self.body=tk.Frame(self,padx=kit.px(10),pady=kit.px(8))
        self.body.pack(fill="both",expand=True,padx=(kit.px(3),0))
        self.head=tk.Frame(self.body)
        self.head.pack(fill="x")
        self.tag=tk.Label(self.head,image=app.badge(mark),bd=0)
        self.tag.pack(side="left")
        self.kind=text(self.head,mark["Kind"],size=12,bold=True,fg=tint(color,.6,kit.TEXT))
        self.kind.pack(side="left",padx=kit.px(8))
        self.actions=tk.Frame(self.head)
        self.revise=kit.Button(self.actions,icon="edit",command=lambda:app.edit(n),kind="quiet",height=24,width=kit.px(26),glyph=14,tip="Edit the note",keys="Enter")
        self.remove=kit.Button(self.actions,icon="delete",command=lambda:app.delete(n),kind="quiet",height=24,width=kit.px(26),glyph=14,tip="Delete this change",keys="Del")
        self.revise.pack(side="left")
        self.remove.pack(side="left")
        self.note=text(self.body,wraplength=app.wrap,justify="left")
        self.note.pack(anchor="w",fill="x",pady=(kit.px(6),0))
        for w in (self,self.body,self.head,self.tag,self.kind,self.note):
            w.configure(cursor="hand2")
            w.bind("<Button-1>",lambda e:app.select(n,reveal=True))
            w.bind("<Double-Button-1>",lambda e:app.edit(n))
            w.bind("<Enter>",lambda e:app.hover(n))
            w.bind("<Leave>",lambda e:app.hover(None))
        self.set_text(mark["Text"])
        self.paint()

    def set_text(self,value):
        self.note.configure(text=value or "Add a note",fg=kit.TEXT if value else kit.FAINT)

    def paint(self):
        n,color=self.mark["Number"],self.mark["Color"]
        chosen=n==self.app.selected
        hot=chosen or n==self.app.hovered
        bg=tint(color,.22) if chosen else tint(color,.12) if hot else kit.SURFACE
        self.configure(highlightbackground=color if hot else kit.LINE)
        for w in (self.body,self.head,self.tag,self.kind,self.note,self.actions,self.revise,self.remove):
            w.configure(bg=bg)
        if chosen:
            self.actions.pack(side="right")
        else:
            self.actions.pack_forget()


class Tile(tk.Frame):
    """One view in the rail: thumbnail, name and how many changes it carries."""
    def __init__(self,app,view):
        super().__init__(app.rail.body,cursor="hand2")
        self.app,self.view,self.hot=app,view,False
        self.bar=tk.Frame(self,width=kit.px(3))
        self.bar.pack(side="left",fill="y")
        self.thumb=tk.Label(self,image=app.thumb(view),bd=0)
        self.thumb.pack(side="left",padx=(kit.px(7),kit.px(9)),pady=kit.px(6))
        self.labels=tk.Frame(self)
        self.labels.pack(side="left",fill="x",expand=True)
        self.name=text(self.labels,wraplength=app.rail_wrap,justify="left")
        self.name.pack(anchor="w")
        self.sub=text(self.labels,size=12,fg=kit.FAINT)
        for w in (self,self.thumb,self.labels,self.name,self.sub):
            w.bind("<Button-1>",lambda e:app.view is view or app.show_view(view))
            w.bind("<Double-Button-1>",lambda e:app.rename(view))
            w.bind("<Button-3>",lambda e:app.view_menu(e,view))
            w.bind("<Enter>",lambda e:self.warm(True))
            w.bind("<Leave>",lambda e:self.warm(False))
        self.refresh()

    def warm(self,flag):
        self.hot=flag
        self.paint()

    def refresh(self):
        n=len(self.view["Marks"])
        self.name.configure(text=self.view["Name"])
        self.sub.configure(text=f"{n} change"+("s" if n!=1 else ""))
        if n:
            self.sub.pack(anchor="w")
        else:
            self.sub.pack_forget()
        self.paint()

    def paint(self):
        active=self.view is self.app.view
        bg=kit.PRESSED if active else kit.HOVER if self.hot else kit.BACKDROP
        self.bar.configure(bg=kit.INK if active else bg)
        for w in (self,self.thumb,self.labels,self.name,self.sub):
            w.configure(bg=bg)
        self.name.configure(font=kit.font(13,active))


class Desktop:
    def __init__(self,root):
        self.root=root
        root.title(TITLE)
        root.configure(bg=kit.SURFACE)
        root.iconbitmap(default=str(store.APP/"src"/"Draftmark.ico"))
        kit.start(root)
        sw,sh=root.winfo_screenwidth(),root.winfo_screenheight()
        w=min(kit.px(1480),round(sw*.94))
        h=min(kit.px(920),round(sh*.89))
        root.geometry(f"{w}x{h}+{max(0,(sw-w)//2)}+{max(0,(sh-h)//2-14)}")
        root.minsize(min(kit.px(960),w),min(kit.px(540),h))
        self.review=self.view=self.source=None
        self.version=""
        self.reviews={}
        self.paths=()
        self.pending=None
        self.history={}
        self.tool="Pin"
        self.selected=self.hovered=None
        self.fixed_color=None
        self.weight=1
        self.zoom=1
        self.pan=(0,0)
        self.gesture=None
        self.note=None
        self.layout={}
        self.scale=1
        self.area=(0,0,1,1)
        self.base_key=None
        self.thumbs={}
        self.badges={}
        self.tools={}
        self.cards={}
        self.tiles=[]
        self.packet=None
        self.dirty=False
        self.save_job=self.paint_job=None
        self.busy=False
        self.close_after_job=False
        self.results=queue.Queue()
        self.status=tk.StringVar(value="Ready")
        self.build()
        self.first_open()
        self.scan(initial=True)
        root.bind("<MouseWheel>",self.wheel)
        root.bind("<KeyPress>",self.key)
        root.protocol("WM_DELETE_WINDOW",self.close)
        root.report_callback_exception=self.callback_error
        root.update_idletasks()
        kit.caption(root,kit.SURFACE)
        self.timer=root.after(1250,self.tick)

    def build(self):
        root,px=self.root,kit.px
        small=wsmall(root)
        top=tk.Frame(root,bg=kit.SURFACE,height=px(50),padx=px(10))
        top.pack(fill="x")
        top.pack_propagate(False)
        self.logo=ImageTk.PhotoImage(logo.mark(px(24)),master=root)  # the mark alone: its disc would vanish on the bar
        tk.Label(top,image=self.logo,bg=kit.SURFACE,bd=0).pack(side="left",padx=px(4))
        self.title_b=kit.Button(top,command=self.library_menu,menu=True,size=14,tip="Switch to another MarkIt")
        self.title_b.pack(side="left")
        kit.Button(top,"New MarkIt",icon="add",command=self.new_review,kind="outline",tip="Start an empty MarkIt to add views to",
                   keys="Ctrl+N").pack(side="left",padx=(px(8),px(4)))
        self.content_b=kit.Button(top,"Add content",icon="images",command=lambda:self.add_menu(self.content_b),menu=True,
                                  kind="outline",tip="Bring a snip, an image, an STL or an Onshape tab into this MarkIt")
        self.content_b.pack(side="left")
        self.copy_more=kit.Button(top,icon="down",command=self.copy_menu,kind="primary",width=px(30),glyph=10,
                                  corners=(False,True,True,False),tip="More ways to copy")
        self.copy_more.pack(side="right")
        self.copy_b=kit.Button(top,"Copy content",icon="copy",command=self.export,kind="primary",corners=(True,False,False,True),
                               tip="Copy every view and the change request, ready to paste into any agent",keys="Ctrl+E")
        self.copy_b.pack(side="right",padx=(0,px(1)))
        kit.Button(top,"Snip",icon="snip",command=self.snip,kind="outline",tip="Snip part of the screen into this MarkIt",
                   keys="Ctrl+Shift+S").pack(side="right",padx=px(8))
        tk.Frame(root,bg=kit.LINE,height=px(1)).pack(fill="x")
        foot=tk.Frame(root,bg=kit.BACKDROP,height=px(30),padx=px(8))
        foot.pack(side="bottom",fill="x")
        foot.pack_propagate(False)
        self.delivery=kit.Button(foot,icon="live",command=self.open_pending,kind="quiet",height=24,size=12,bold=False,glyph=8,
                                 tip="New CAD views from the publisher open here on their own")
        self.delivery.pack(side="left")
        self.show_delivery()
        kit.Button(foot,icon="keys",command=self.shortcuts,kind="quiet",height=24,width=px(28),glyph=14,tip="Keyboard shortcuts",keys="F1").pack(side="right")
        text(foot,size=12,fg=kit.MUTED,textvariable=self.status).pack(side="right",padx=(px(10),px(6)))
        tk.Frame(foot,bg=kit.LINE,width=px(1),height=px(14)).pack(side="right",padx=px(4))
        kit.Button(foot,icon="fit",command=self.fit,kind="quiet",height=24,width=px(28),glyph=14,tip="Fit the view to the window",keys="F").pack(side="right")
        kit.Button(foot,icon="add",command=lambda:self.zoom_by(1.22),kind="quiet",height=24,width=px(26),glyph=12,tip="Zoom in",keys="Ctrl +").pack(side="right")
        self.zoom_b=kit.Button(foot,"100%",command=self.toggle_zoom,kind="quiet",height=24,width=px(50),size=12,bold=False,
                               tip="Switch between fit and 100%",keys="Ctrl+1")
        self.zoom_b.pack(side="right")
        kit.Button(foot,icon="minus",command=lambda:self.zoom_by(1/1.22),kind="quiet",height=24,width=px(26),glyph=12,tip="Zoom out",keys="Ctrl −").pack(side="right")
        self.size=text(foot,size=12,fg=kit.FAINT)
        self.size.pack(side="right",padx=px(10))
        self.hint=text(foot,size=12,fg=kit.MUTED)
        self.hint.pack(side="left",padx=px(12))
        tk.Frame(root,bg=kit.LINE,height=px(1)).pack(side="bottom",fill="x")
        main=tk.Frame(root,bg=kit.LINE)
        main.pack(fill="both",expand=True)
        main.columnconfigure(1,weight=1)
        main.rowconfigure(0,weight=1)
        rail,side=px(172 if small else 196),px(252 if small else 292)
        self.rail_wrap=rail-px(92)
        self.wrap=side-px(60)
        left=tk.Frame(main,width=rail,bg=kit.BACKDROP)
        left.grid(row=0,column=0,sticky="ns",padx=(0,px(1)))
        left.pack_propagate(False)
        head=tk.Frame(left,bg=kit.BACKDROP,height=px(46),padx=px(12))
        head.pack(fill="x")
        head.pack_propagate(False)
        kit.label(head,"Views").pack(side="left")
        self.view_count=text(head,size=12,fg=kit.FAINT)
        self.view_count.pack(side="left",padx=px(6))
        self.add_b=kit.Button(head,icon="add",command=lambda:self.add_menu(self.add_b),height=28,width=px(28),glyph=14,tip="Add content to this MarkIt")
        self.add_b.pack(side="right")
        self.rail=kit.ScrollPanel(left,kit.BACKDROP)
        self.rail.pack(fill="both",expand=True)
        center=tk.Frame(main,bg=kit.SURFACE)
        center.grid(row=0,column=1,sticky="nsew")
        bar=tk.Frame(center,bg=kit.SURFACE,height=px(46),padx=px(8))
        bar.pack(fill="x")
        bar.pack_propagate(False)
        toolset,steps,self.palette,self.strokes=(tk.Frame(bar,bg=kit.SURFACE) for _ in range(4))
        toolset.pack(side="left")
        steps.pack(side="right")
        for name,(icon,shortcut,_) in TOOLS.items():
            if name in GROUPS:
                divider(toolset)
            b=kit.Button(toolset,icon=icon,command=lambda n=name:self.set_tool(n),kind="tool",width=px(34),tip=name,keys=shortcut)
            b.pack(side="left",padx=px(1))
            self.tools[name]=b
        self.undo_b=kit.Button(steps,icon="undo",command=lambda:self.undo(False),width=px(34),tip="Undo",keys="Ctrl+Z")
        self.undo_b.pack(side="left",padx=px(1))
        self.redo_b=kit.Button(steps,icon="redo",command=lambda:self.undo(True),width=px(34),tip="Redo",keys="Ctrl+Y")
        self.redo_b.pack(side="left")
        divider(self.palette)
        self.swatches={None:kit.Swatch(self.palette,drawing.COLORS,lambda:self.set_color(None),"Automatic: each change gets its own color")}
        for name,color in zip(drawing.NAMES,drawing.COLORS):
            self.swatches[color]=kit.Swatch(self.palette,(color,),lambda c=color:self.set_color(c),name)
        for s in self.swatches.values():
            s.pack(side="left")
        divider(self.strokes)
        self.weights={}
        for i,(name,value) in enumerate(WEIGHTS,1):
            self.weights[value]=kit.Button(self.strokes,icon=f"weight{i}",command=lambda v=value:self.set_weight(v),kind="tool",width=px(32),tip=name+" stroke")
            self.weights[value].pack(side="left",padx=px(1))
        bar.bind("<Configure>",lambda e:self.fit_toolbar(e.width-2*px(8)-toolset.winfo_reqwidth()-steps.winfo_reqwidth()))
        tk.Frame(center,bg=kit.LINE,height=px(1)).pack(fill="x")
        self.canvas=tk.Canvas(center,bg=kit.WORKSPACE,highlightthickness=0,bd=0,width=40,height=40,takefocus=True)
        self.canvas.pack(fill="both",expand=True)
        self.canvas.bind("<Configure>",lambda e:self.schedule_paint())
        self.canvas.bind("<ButtonPress-1>",self.press)
        self.canvas.bind("<B1-Motion>",self.motion)
        self.canvas.bind("<ButtonRelease-1>",self.release)
        self.canvas.bind("<Motion>",self.motion)
        self.canvas.bind("<Leave>",lambda e:self.hover(None) if not self.gesture else None)
        self.canvas.bind("<ButtonPress-2>",lambda e:self.start_pan(e))
        self.canvas.bind("<B2-Motion>",self.motion)
        self.canvas.bind("<ButtonRelease-2>",self.release)
        self.canvas.bind("<Double-Button-1>",self.double_click)
        self.canvas.bind("<Button-3>",self.context_menu)
        self.toast=kit.Toast(self.canvas)
        self.blank=tk.Frame(self.canvas,bg=kit.WORKSPACE)
        tk.Label(self.blank,image=kit.icon("snip",px(40),kit.FAINT),bg=kit.WORKSPACE,bd=0).pack()
        self.blank_title=text(self.blank,size=17,bold=True,anchor="center")
        self.blank_title.pack(pady=(px(12),px(4)))
        text(self.blank,"Snip your CAD window, paste a screenshot or open image files.",fg=kit.MUTED,anchor="center").pack()
        row=tk.Frame(self.blank,bg=kit.WORKSPACE)
        row.pack(pady=px(18))
        kit.Button(row,"Snip the screen",icon="snip",command=self.snip,kind="primary").pack(side="left")
        kit.Button(row,"Paste",icon="paste",command=self.paste,kind="outline").pack(side="left",padx=px(8))
        kit.Button(row,"Open files…",icon="file",command=self.add_files,kind="outline").pack(side="left")
        right=tk.Frame(main,bg=kit.SURFACE,width=side)
        right.grid(row=0,column=2,sticky="ns",padx=(px(1),0))
        right.pack_propagate(False)
        head=tk.Frame(right,bg=kit.SURFACE,height=px(46),padx=px(14))
        head.pack(fill="x")
        head.pack_propagate(False)
        kit.label(head,"Changes").pack(side="left")
        self.count=text(head,size=12,fg=kit.FAINT)
        self.count.pack(side="left",padx=px(6))
        overall=tk.Frame(right,bg=kit.SURFACE,padx=px(12),pady=px(12))
        overall.pack(side="bottom",fill="x")
        tk.Frame(right,bg=kit.LINE,height=px(1)).pack(side="bottom",fill="x")
        kit.label(overall,"Overall note").pack(anchor="w",pady=(0,px(6)))
        self.brief=tk.Text(overall,height=4,wrap="word",font=kit.font(13),bg=kit.SURFACE,fg=kit.TEXT,insertbackground=kit.INK,
                           selectbackground=kit.EDGE,selectforeground=kit.TEXT,
                           padx=px(8),pady=px(6),relief="flat",bd=0,highlightthickness=px(1),highlightbackground=kit.EDGE,
                           highlightcolor=kit.INK,undo=True)
        self.brief.pack(fill="x")
        self.brief.bind("<<Modified>>",self.brief_changed)
        self.brief_hint=kit.placeholder(self.brief,"Anything that applies to every view")
        self.notes=kit.ScrollPanel(right,kit.SURFACE)
        self.notes.pack(fill="both",expand=True,padx=(px(12),px(2)))
        self.show_title()
        self.brief_hint()
        self.refresh_tools()
        self.stage()

    def fit_toolbar(self,room):
        # A narrow window keeps the tools and undo; the stroke weights give way first, then the colors.
        need=0
        for group in (self.palette,self.strokes):
            need+=group.winfo_reqwidth()
            if room<need:
                group.pack_forget()
            elif not group.winfo_manager():
                group.pack(side="left")

    def callback_error(self,exc,value,tb):
        self.status.set(str(value))
        messagebox.showerror(TITLE,str(value),parent=self.root)

    def say(self,message,symbol="check"):
        self.toast.show(message,symbol)

    def menu(self,anchor,items,point=None):
        previous=getattr(self,"popup",None)
        if previous is not None and previous.winfo_exists():
            previous.destroy()
        self.popup=kit.popup(anchor,items,point)

    def library_menu(self):
        current=self.review["Id"] if self.review else None
        items=[(r["Title"],lambda i=i:self.open(i),{"checked":i==current}) for i,r in self.reviews.items()]
        if self.review:
            items+=[None,("Rename this MarkIt…",self.rename_review,{"icon":"rename"})]
        self.menu(self.title_b,items or [("No MarkIts yet",None,{"enabled":False})])

    def add_menu(self,anchor):
        # Everything here lands in the open MarkIt as new views, or starts one when none is open.
        self.menu(anchor,[("Snip the screen",self.snip,{"icon":"snip","keys":"Ctrl+Shift+S"}),
                          ("Paste from the clipboard",self.paste,{"icon":"paste","keys":"Ctrl+V"}),
                          ("Image files…",self.add_files,{"icon":"images"}),
                          None,("STL model…",self.add_model,{"icon":"file"}),
                          ("Onshape tab link…",self.choose_url,{"icon":"link"}),
                          None,("Get an agent to add images",self.copy_prompt,{"icon":"copy"})])

    def copy_menu(self):
        self.menu(self.copy_b,[("Copy every view and the change request",self.export,{"icon":"copy","keys":"Ctrl+E"}),
                               ("Copy this view as an image",self.copy_view,{"icon":"image","keys":"Ctrl+C"}),
                               ("Copy the change request as text",self.copy_text,{"icon":"document","keys":"Ctrl+Shift+C"}),
                               None,("Open the exports folder",self.open_exports,{"icon":"folder"})])

    def view_menu(self,e,v):
        self.menu(self.rail,[("Rename…",lambda:self.rename(v),{"icon":"rename","keys":"F2"}),
                             ("Remove from this MarkIt",lambda:self.delete_view(v),{"icon":"delete"})],(e.x_root,e.y_root))

    def context_menu(self,e):
        n=self.hit(e.x,e.y) if self.source is not None else None
        if n:
            self.select(n)
            items=[("Edit the note",lambda:self.edit(n),{"icon":"edit","keys":"Enter"}),
                   ("Delete",lambda:self.delete(n),{"icon":"delete","keys":"Del"})]
        else:
            items=[("Paste image",self.paste,{"icon":"paste","keys":"Ctrl+V"}),
                   ("Copy this view as an image",self.copy_view,{"icon":"image","keys":"Ctrl+C"}),
                   None,("Fit to the window",self.fit,{"icon":"fit","keys":"F"})]
        self.menu(self.canvas,items,(e.x_root,e.y_root))

    def set_color(self,color):
        m=self.mark(self.selected)
        if m and color:
            if m["Color"]!=color:
                self.remember()
                m["Color"]=color
                self.edited()
                if self.note:
                    self.note.recolor()
        else:
            self.fixed_color=color
            self.refresh_tools()

    def set_weight(self,value):
        m=self.mark(self.selected)
        if m and m["Kind"]!="Pin":
            width=min(self.source.size)/200*value
            if m["Width"]!=width:
                self.remember()
                m["Width"]=width
                self.edited()
        else:
            self.weight=value
            self.refresh_tools()

    def set_tool(self,name,clear=True):
        self.close_note()
        self.cancel_gesture()
        self.tool=name
        if clear:
            self.selected=self.hovered=None
        self.style_cards()
        self.refresh_tools()
        self.schedule_paint()

    def refresh_tools(self):
        for k,b in self.tools.items():
            b.select(k==self.tool)
        m=self.mark(self.selected)
        color=m["Color"] if m else self.fixed_color
        for c,s in self.swatches.items():
            s.select(c==color)
        weight=m["Width"]*200/min(self.source.size) if m and m["Kind"]!="Pin" else self.weight
        for value,b in self.weights.items():
            b.select(abs(value-weight)<.01)
        self.canvas.configure(cursor="arrow" if self.tool=="Select" else "fleur" if self.tool=="Pan" else "crosshair")
        self.hint.configure(text=TOOLS[self.tool][2] if self.source is not None else "")
        past,future=self.history.get(self.view["Image"] if self.view else "",([],[]))
        self.undo_b.enable(bool(past))
        self.redo_b.enable(bool(future))

    def new_color(self):
        n=self.review["NextNumber"] if self.review else 1
        return self.fixed_color or drawing.COLORS[(n-1)%len(drawing.COLORS)]

    def mark(self,number):
        return next((m for m in self.view["Marks"] if m["Number"]==number),None) if self.view and number else None

    def badge(self,m):
        key=(m["Number"],m["Color"],kit.px(22))
        if key not in self.badges:
            self.badges[key]=ImageTk.PhotoImage(drawing.badge_tile(m,key[2]),master=self.root)
        return self.badges[key]

    def thumb(self,v):
        key=v["Image"]
        if key not in self.thumbs:
            w,h=kit.px(60),kit.px(44)
            card=Image.new("RGB",(w,h),kit.SURFACE)
            with Image.open(store.image_path(self.review["Id"],key)) as img:
                img.thumbnail((w-2,h-2),Image.Resampling.LANCZOS)
                card.paste(img.convert("RGB"),((w-img.width)//2,(h-img.height)//2))
            ImageDraw.Draw(card).rectangle((0,0,w-1,h-1),outline=kit.EDGE)
            self.thumbs[key]=ImageTk.PhotoImage(card,master=self.root)
        return self.thumbs[key]

    def library(self):
        return tuple(p for p in sorted(store.REVIEWS.glob("*/review.json"),reverse=True)
                     if not p.parent.name.startswith("."))+tuple(sorted((store.STATIC/"examples").glob("*/review.json")))

    def first_open(self):
        # An empty library is given the example, so the first thing MarkIt shows is a drawing with changes marked on it.
        if self.library():
            return
        try:
            example.write()
        except OSError:
            return  # a folder that cannot be written to still opens, with nothing in it
        self.toast.show("This is an example. Snip or paste a picture to start a MarkIt of your own.","info",12000)

    def target(self):
        # The MarkIt that new content joins. The example keeps to itself: content added while it is open starts a new MarkIt.
        return None if not self.review or self.review.get("Example") else self.review["Id"]

    def scan(self,initial=False):
        paths=self.library()
        if self.paths==paths and not initial:
            return
        old=set(self.reviews)
        records={}
        for p in paths:
            try:
                r=json.loads(p.read_text(encoding="utf-8-sig"))
                records[r["Id"]]={"Title":r["Title"]}
                draft=store.DATA/r["Id"]/"draft.json"
                if draft.exists():
                    records[r["Id"]]["Title"]=json.loads(draft.read_text(encoding="utf-8")).get("Title",r["Title"])
            except (OSError,ValueError,KeyError,TypeError):
                continue  # one unreadable review must not keep the rest of the library from loading
        self.paths,self.reviews=paths,records
        live=[i for i in records if not i.startswith("example-")]
        if initial and records:
            pref={}
            try:
                pref=json.loads((store.DATA/"desktop-state.json").read_text(encoding="utf-8"))
            except (FileNotFoundError,ValueError):
                pass
            drafts=sorted((p for p in store.DATA.glob("*/draft.json") if p.parent.name in records),
                          key=lambda p:p.stat().st_mtime,reverse=True)
            candidates=[pref.get("last"),drafts[0].parent.name if drafts else None,next(iter(records))]
            if live and pref.get("seen") and pref["seen"]!=live[0]:
                candidates.insert(0,live[0])
            self.open(next(i for i in candidates if i in records),pref.get("view"))
        elif not initial:
            incoming=next((i for i in live if i not in old),None)
            if incoming:
                if self.review and (self.dirty or self.gesture or self.note or self.root.grab_current() or self.busy or
                        self.root.focus_get()==self.brief or  # the example's own note and marks are not work in progress
                        (self.target() and (self.review["Instructions"] or any(v["Marks"] for v in self.review["Views"])))):
                    self.pending=incoming
                    self.show_delivery()
                    self.say("New CAD views have arrived. Open them from the status bar when you are ready.","info")
                else:
                    self.open(incoming)

    def preferences(self):
        if self.review:
            latest=next((i for i in self.reviews if not i.startswith("example-")),None)
            store.atomic(store.DATA/"desktop-state.json",{"last":self.review["Id"],"seen":latest,
                                                          "view":self.view["Image"] if self.view else None})

    def show_delivery(self):
        self.delivery.relabel("Open the new CAD views" if self.pending else "Listening for CAD")
        self.delivery.select(bool(self.pending))

    def open_pending(self):
        if self.pending:
            self.open(self.pending)
        else:
            self.library_menu()

    def open(self,rid,image=None):
        self.close_note()
        self.cancel_gesture()
        self.flush()
        review,version=store.get_review(rid)
        self.review,self.version=review,version
        self.history.clear()
        self.thumbs.clear()
        self.show_title()
        self.load_brief()
        if rid==self.pending:
            self.pending=None
            self.show_delivery()
            self.toast.hide()
        views=review["Views"]
        self.show_view(next((v for v in views if v["Image"]==image),views[0] if views else None))
        self.status.set("Saved")

    def show_title(self):
        title=self.review["Title"] if self.review else "No MarkIt open"
        self.title_b.relabel(title[:43]+"…" if len(title)>44 else title)

    def load_brief(self):
        self.brief.delete("1.0","end")
        self.brief.insert("1.0",self.review.get("Instructions","") if self.review else "")
        self.brief.edit_modified(False)
        self.brief.edit_reset()
        self.brief_hint()

    def stage(self):
        # Until there is a drawing, the canvas offers the three ways to bring one in.
        if self.source is None:
            self.canvas.delete("preview")
            self.blank_title.configure(text="This MarkIt has no views yet" if self.review else "Nothing to mark up yet")
            self.blank.place(relx=.5,rely=.46,anchor="center")
            self.zoom_b.relabel("")
        else:
            self.blank.place_forget()

    def show_view(self,v):
        # v is None for a MarkIt that has no views yet.
        source=None
        if v:  # read the picture before anything changes, so one that cannot be read leaves the editor where it was
            with Image.open(store.image_path(self.review["Id"],v["Image"])) as img:
                source=img.convert("RGB")
        self.close_note()
        self.cancel_gesture()
        self.source,self.view=source,v
        self.base_key=None
        self.selected=self.hovered=None
        self.size.configure(text="{} × {} px".format(*self.source.size) if v else "")
        self.stage()
        self.fit()
        self.style_views()
        self.render_notes()
        self.preferences()

    def step_view(self,step):
        views=self.review["Views"] if self.review else []
        i=next((i for i,v in enumerate(views) if v is self.view),None)
        if i is not None and 0<=i+step<len(views):
            self.show_view(views[i+step])

    def render_views(self):
        for child in self.rail.body.winfo_children():
            child.destroy()
        views=self.review["Views"] if self.review else []
        self.view_count.configure(text=str(len(views)) if views else "")
        self.tiles=[Tile(self,v) for v in views]
        for t in self.tiles:
            t.pack(fill="x")

    def style_views(self):
        views=self.review["Views"] if self.review else []
        if len(self.tiles)!=len(views) or any(t.view is not v for t,v in zip(self.tiles,views)):
            self.render_views()
        for t in self.tiles:
            t.refresh()
            if t.view is self.view:
                self.rail.reveal(t)

    def render_notes(self):
        for child in self.notes.body.winfo_children():
            child.destroy()
        self.cards={}
        marks=self.view["Marks"] if self.view else []
        self.count.configure(text=str(len(marks)) if marks else "")
        if self.view and not marks:
            text(self.notes.body,"Each mark you add is listed here with its number, so the notes and the drawing stay matched.",
                 fg=kit.FAINT,wraplength=self.wrap+kit.px(16),justify="left").pack(anchor="w",padx=kit.px(2),pady=kit.px(4))
        for m in marks:
            self.cards[m["Number"]]=Card(self,m)
            self.cards[m["Number"]].pack(fill="x",pady=(0,kit.px(8)),padx=(0,kit.px(8)))
        self.refresh_tools()

    def style_cards(self):
        for card in self.cards.values():
            card.paint()

    def select(self,n,reveal=False):
        if self.note and self.note.mark["Number"]!=n:
            self.close_note()
        self.selected=n
        self.hovered=None
        if reveal and n:
            self.tool="Select"
            if n in self.layout:
                x,y=self.layout[n]["center"]
                w,h=self.canvas.winfo_width(),self.canvas.winfo_height()
                if not (15<x<w-15 and 15<y<h-15):
                    self.pan=(self.pan[0]+w/2-x,self.pan[1]+h/2-y)
        self.style_cards()
        if n in self.cards and not reveal:
            self.notes.reveal(self.cards[n])
        self.refresh_tools()
        self.schedule_paint()

    def hover(self,n):
        if n!=self.hovered:
            previous=self.hovered
            self.hovered=n
            for k in (previous,n):
                if k in self.cards:
                    self.cards[k].paint()
            self.schedule_paint()

    def fit_scale(self):
        w,h=self.canvas.winfo_width(),self.canvas.winfo_height()
        return min(max(1,w-kit.px(40))/self.source.width,max(1,h-kit.px(40))/self.source.height)

    def fit(self):
        self.zoom=1
        self.pan=(0,0)
        self.schedule_paint()

    def actual(self):
        if self.source is not None:
            self.zoom=1/self.fit_scale()
            self.pan=(0,0)
            self.schedule_paint()

    def toggle_zoom(self):
        if abs(self.zoom-1)<.01 and self.pan==(0,0):
            self.actual()
        else:
            self.fit()

    def zoom_by(self,factor,x=None,y=None):
        if self.gesture or self.source is None:
            return
        w,h=self.canvas.winfo_width(),self.canvas.winfo_height()
        x,y=(w/2 if x is None else x),(h/2 if y is None else y)
        old=self.zoom
        self.zoom=drawing.bounded(old*factor,min(.4,old),12)
        ratio=self.zoom/old
        self.pan=((self.pan[0]+w/2-x)*ratio-w/2+x,(self.pan[1]+h/2-y)*ratio-h/2+y)
        self.schedule_paint()

    def schedule_paint(self):
        if self.paint_job is None:
            self.paint_job=self.root.after_idle(self.paint)

    def paint(self):
        self.paint_job=None
        c=self.canvas
        w,h=c.winfo_width(),c.winfo_height()
        if self.source is None or w<10 or h<10:
            return
        iw,ih=self.source.size
        s=max(.001,self.fit_scale()*self.zoom)
        x=(w-iw*s)/2+self.pan[0]
        y=(h-ih*s)/2+self.pan[1]
        self.scale=s
        self.area=(x,y,x+iw*s,y+ih*s)
        key=(id(self.source),w,h,s,x,y)
        if key!=self.base_key:
            self.base=Image.new("RGB",(w,h),kit.WORKSPACE)
            d=ImageDraw.Draw(self.base)
            d.rectangle((x-1,y-1,x+iw*s,y+ih*s),outline=kit.EDGE)
            left,top=max(0,math.ceil(x)),max(0,math.ceil(y))
            right,bottom=min(w,math.floor(x+iw*s)),min(h,math.floor(y+ih*s))
            if left<right and top<bottom:
                crop=(max(0,(left-x)/s),max(0,(top-y)/s),min(iw,(right-x)/s),min(ih,(bottom-y)/s))
                picture=self.source.resize((right-left,bottom-top),Image.Resampling.BILINEAR,box=crop)
                self.base.paste(picture,(left,top))
            self.base_key=key
        display=self.base.copy()
        marks=self.view["Marks"]
        if self.gesture and self.gesture["kind"]=="draw":
            marks=[*marks,self.gesture["mark"]]
        self.layout=drawing.draw_marks(display,marks,self.area,s,kit.px(22),self.selected,self.hovered,self.tool=="Select",kit.px(4))
        self.preview=ImageTk.PhotoImage(display,master=self.root)
        if c.find_withtag("preview"):
            c.itemconfigure("preview",image=self.preview)
        else:
            c.create_image(0,0,anchor="nw",image=self.preview,tags="preview")
        self.zoom_b.relabel(f"{s:.0%}")
        self.place_note()

    def model(self,e):
        x,y,_,_=self.area
        w,h=self.source.size
        return [drawing.bounded((e.x-x)/self.scale,0,w-1),drawing.bounded((e.y-y)/self.scale,0,h-1)]

    def hit(self,x,y,badge_only=False):
        marks=self.view["Marks"] if self.view else []
        for m in reversed(marks):
            item=self.layout.get(m["Number"])
            if item and math.dist((x,y),item["center"])<=item["diameter"]*.55:
                return m["Number"]
        if badge_only:
            return None
        for m in reversed(marks):
            item=self.layout.get(m["Number"])
            if not item:
                continue
            if m["Kind"] in ("Arrow","Pen"):
                pts=item["points"]
                for a,b in zip(pts,pts[1:] or pts):
                    dx,dy=b[0]-a[0],b[1]-a[1]
                    f=drawing.bounded(((x-a[0])*dx+(y-a[1])*dy)/(dx*dx+dy*dy or 1),0,1)
                    if math.dist((x,y),(a[0]+f*dx,a[1]+f*dy)) < kit.px(5)+item["stroke"]/2:
                        return m["Number"]
            elif m["Kind"]!="Pin":
                ax,ay,bx,by=item["rect"]
                if ax-kit.px(4)<=x<=bx+kit.px(4) and ay-kit.px(4)<=y<=by+kit.px(4):
                    return m["Number"]
        return None

    def start_pan(self,e):
        self.gesture={"kind":"pan","start":(e.x,e.y),"pan":self.pan}

    def press(self,e):
        self.close_note()
        self.canvas.focus_set()
        if self.source is None:
            return
        if self.tool=="Pan":
            self.start_pan(e)
            return
        x,y,r,b=self.area
        if not (x<=e.x<=r and y<=e.y<=b):
            return
        pt=self.model(e)
        n=self.hit(e.x,e.y,badge_only=self.tool!="Select")
        if n or self.tool=="Select":
            self.tool="Select"
            self.select(n)
            if n:
                m=self.mark(n)
                handle=None
                if m["Kind"] in SHAPES:
                    handle=next((i for i,p in enumerate(m["Points"]) if math.dist(p,pt)*self.scale<kit.px(8)),None)
                self.gesture={"kind":"move","mark":m,"before":copy.deepcopy(m["Points"]),"start":pt,"handle":handle}
            return
        mark={"Kind":self.tool,"Color":self.new_color(),"Number":self.review["NextNumber"],
              "Width":min(self.source.size)/200*self.weight,"Text":"","Points":[pt]}
        self.selected=self.hovered=None
        if self.tool in ("Pin","Text"):
            self.commit(mark)
        else:
            if self.tool!="Pen":
                mark["Points"].append(pt[:])
            self.gesture={"kind":"draw","mark":mark,"start":pt}
            self.schedule_paint()

    def motion(self,e):
        if self.source is None:
            return
        g=self.gesture
        if not g:
            self.hover(self.hit(e.x,e.y))
            return
        pt=self.model(e)
        if g["kind"]=="pan":
            self.pan=(g["pan"][0]+e.x-g["start"][0],g["pan"][1]+e.y-g["start"][1])
        elif g["kind"]=="draw":
            m=g["mark"]
            if m["Kind"]=="Pen":
                if math.dist(pt,m["Points"][-1])*self.scale>=1:
                    m["Points"].append(pt)
            else:
                m["Points"][1]=pt
        else:
            if g["handle"] is not None:
                g["mark"]["Points"][g["handle"]]=pt
            else:
                before=g["before"]
                dx=drawing.bounded(pt[0]-g["start"][0],-min(p[0] for p in before),self.source.width-1-max(p[0] for p in before))
                dy=drawing.bounded(pt[1]-g["start"][1],-min(p[1] for p in before),self.source.height-1-max(p[1] for p in before))
                g["mark"]["Points"]=[[x+dx,y+dy] for x,y in before]
        self.schedule_paint()

    def release(self,e):
        g=self.gesture
        if not g:
            return
        self.motion(e)
        self.gesture=None
        if g["kind"]=="draw":
            m=g["mark"]
            if m["Kind"]=="Pen" or math.dist(*m["Points"])*self.scale>=3:
                self.commit(m)
        elif g["kind"]=="move" and g["before"]!=g["mark"]["Points"]:
            m=g["mark"]
            points=m["Points"]
            m["Points"]=g["before"]
            self.remember()
            m["Points"]=points
            self.edited()
        self.schedule_paint()

    def commit(self,m):
        self.remember()
        self.view["Marks"].append(m)
        self.review["NextNumber"]+=1
        self.selected=m["Number"]
        self.edited()
        if m["Kind"]!="Pen":  # a sketch is usually several strokes, so it does not stop to ask for a note each time
            self.annotate(m,fresh=True)

    def annotate(self,m,fresh=False):
        self.close_note()
        self.note=NoteBox(self,m,fresh)
        self.place_note()

    def place_note(self):
        # Keep the note box beside its mark without covering it: right, else left, else below, else above.
        box=self.note
        item=self.layout.get(box.mark["Number"]) if box else None
        if not item:
            return
        w,h=self.canvas.winfo_width(),self.canvas.winfo_height()
        bw,bh=box.winfo_reqwidth(),box.winfo_reqheight()
        gap=kit.px(10)
        (cx,cy),r=item["center"],item["diameter"]/2
        ax,ay,bx,by=item["rect"]
        x0,y0,x1,y1=min(ax,cx-r),min(ay,cy-r),max(bx,cx+r),max(by,cy+r)
        if x1+gap+bw<=w-gap:
            x,y=x1+gap,y0
        elif x0-gap-bw>=gap:
            x,y=x0-gap-bw,y0
        elif y1+gap+bh<=h-gap:
            x,y=x0,y1+gap
        else:
            x,y=x0,y0-gap-bh
        shown=box.winfo_manager()
        box.place(x=round(drawing.bounded(x,gap,max(gap,w-bw-gap))),y=round(drawing.bounded(y,gap,max(gap,h-bh-gap))))
        if not shown:
            box.fit()
            box.entry.focus_set()
            box.entry.mark_set("insert","end-1c")
            self.place_note()

    def typing(self,box):
        if box is not self.note or box.value()==box.mark["Text"]:
            return
        m=box.mark
        m["Text"]=box.value()
        box.fit()
        if m["Number"] in self.cards:
            self.cards[m["Number"]].set_text(m["Text"])
        if m["Kind"]=="Text":
            self.schedule_paint()
        else:
            self.place_note()

    def note_blur(self,box):
        # Clicking into another field finishes the note; switching to another program leaves it open.
        try:
            elsewhere=self.root.focus_get() not in (None,box.entry)
        except KeyError:
            return
        if box is self.note and elsewhere:
            self.close_note()

    def close_note(self,keep=True):
        # Returns True when closing abandoned a mark that had only just been drawn.
        box,self.note=self.note,None
        if not box:
            return False
        m,value,typed=box.mark,box.value(),box.mark["Text"]
        try:
            focused=self.root.focus_get() is box.entry
        except KeyError:
            focused=False
        box.destroy()
        if focused:
            self.canvas.focus_set()
        if not keep or (m["Kind"]=="Text" and not value):
            if box.fresh:
                self.drop(m)
                return True
            value=box.original
        if value!=box.original and not box.fresh:
            m["Text"]=box.original
            self.remember()
        m["Text"]=value
        if value!=box.original or value!=typed:  # the second case: a cancelled edit an autosave already caught
            self.changed()
        if m["Number"] in self.cards:
            self.cards[m["Number"]].set_text(value)
        self.refresh_tools()
        self.schedule_paint()
        return False

    def drop(self,m):
        # Abandon a mark that was only just drawn, leaving no step behind in undo.
        self.view["Marks"]=[x for x in self.view["Marks"] if x["Number"]!=m["Number"]]
        past,_=self.history.get(self.view["Image"],([],[]))
        while past and any(x["Number"]==m["Number"] for x in past[-1]):
            past.pop()
        if past:
            past.pop()
        if self.review["NextNumber"]==m["Number"]+1:
            self.review["NextNumber"]=m["Number"]
        self.selected=self.hovered=None
        self.edited()

    def cancel_gesture(self):
        if self.gesture and self.gesture["kind"]=="move":
            self.gesture["mark"]["Points"]=self.gesture["before"]
        self.gesture=None

    def double_click(self,e):
        n=self.hit(e.x,e.y) if self.source is not None else None
        if n and self.note and self.note.fresh and self.note.mark["Number"]==n:
            return "break"  # the second click of a double-click on a mark that was only just placed
        if n and self.tool=="Select":
            self.cancel_gesture()
            self.edit(n)
            return "break"
        self.press(e)

    def remember(self):
        past,future=self.history.setdefault(self.view["Image"],([],[]))
        marks=copy.deepcopy(self.view["Marks"])
        if self.note:  # words still being typed are not history until the note is saved
            for m in marks:
                if m["Number"]==self.note.mark["Number"]:
                    m["Text"]=self.note.original
        past.append(marks)
        del past[:-50]
        future.clear()

    def undo(self,redo):
        if self.close_note() and not redo:
            return  # abandoning the mark that was being placed is the step back
        if self.gesture or not self.view:
            return
        past,future=self.history.get(self.view["Image"],([],[]))
        take,put=(future,past) if redo else (past,future)
        if take:
            put.append(copy.deepcopy(self.view["Marks"]))
            self.view["Marks"]=take.pop()
            self.selected=self.hovered=None
            self.edited()

    def edit(self,n):
        m=self.mark(n)
        if m and self.note and self.note.mark["Number"]==n:
            self.note.entry.focus_set()
        elif m:
            self.select(n,reveal=True)
            self.annotate(m)

    def delete(self,n):
        self.close_note()
        if self.mark(n):
            self.remember()
            self.view["Marks"]=[m for m in self.view["Marks"] if m["Number"]!=n]
            self.selected=self.hovered=None
            self.edited()

    def edited(self):
        self.changed()
        self.style_views()
        self.render_notes()
        self.schedule_paint()

    def brief_changed(self,e=None):
        if self.brief.edit_modified():
            self.brief.edit_modified(False)
            if self.review:
                self.review["Instructions"]=self.brief.get("1.0","end-1c")
                self.changed()

    def changed(self):
        self.dirty=True
        self.status.set("Saving…")
        if self.save_job:
            self.root.after_cancel(self.save_job)
        self.save_job=self.root.after(320,self.flush)

    def flush(self):
        if self.save_job:
            self.root.after_cancel(self.save_job)
            self.save_job=None
        if not self.dirty or not self.review:
            return
        if self.gesture and self.gesture["kind"]=="move":
            self.save_job=self.root.after(320,self.flush)
            return
        try:
            store.checked({"id":self.review["Id"],"version":self.version})
        except store.Conflict:
            self.fork_conflict()
            return
        self.version=store.save_review(self.review)
        self.dirty=False
        self.status.set("Saved")

    def fork_conflict(self):
        # Keep both sets of edits if an older Studio window also saved the same draft.
        self.close_note()  # a note still being typed belongs in the copy, and must not start a second one
        r=copy.deepcopy(self.review)
        original=r["Id"]
        now=datetime.datetime.now(datetime.timezone.utc)
        rid=now.strftime("%Y%m%d-%H%M%S-%f")+"-"+uuid.uuid4().hex[:8]
        r.update(Id=rid,Title=r["Title"]+" · Desktop copy",Created=now.isoformat())
        stage=store.REVIEWS/(".pending-"+rid)
        stage.mkdir(parents=True)
        try:
            for v in r["Views"]:
                shutil.copyfile(store.image_path(original,v["Image"]),stage/v["Image"])
            store.atomic(stage/"review.json",r)
            stage.rename(store.REVIEWS/rid)
        finally:
            if stage.exists():
                for file in stage.iterdir():
                    file.unlink()
                stage.rmdir()
        image=self.view["Image"] if self.view else None
        self.dirty=False
        self.reviews[rid]={"Title":r["Title"]}
        self.open(rid,image)
        self.say("Another window saved this MarkIt. Your edits carry on in this copy.","info")

    def wheel(self,e):
        if e.widget==self.canvas:
            self.zoom_by(1.17 if e.delta>0 else 1/1.17,e.x,e.y)
        else:
            for panel in (self.rail,self.notes):
                if str(e.widget).startswith(str(panel)):
                    panel.canvas.yview_scroll(-1 if e.delta>0 else 1,"units")
                    break

    def key(self,e):
        if self.root.grab_current() or isinstance(e.widget,(tk.Text,tk.Entry)) or e.state&0x20000:
            return
        k=e.keysym.lower()
        ctrl,shift=bool(e.state&4),bool(e.state&1)
        if ctrl:
            if k=="z": self.undo(shift)
            elif k=="y": self.undo(True)
            elif k=="v": self.paste()
            elif k=="c": self.copy_text() if shift else self.copy_view()
            elif k=="e": self.export()
            elif k=="n": self.new_review()
            elif k=="s" and shift: self.snip()
            elif k in ("equal","plus","kp_add"): self.zoom_by(1.22)
            elif k in ("minus","kp_subtract"): self.zoom_by(1/1.22)
            elif k=="0": self.fit()
            elif k=="1": self.actual()
            else: return
        else:
            keymap={shortcut.lower():name for name,(_,shortcut,_) in TOOLS.items()}
            if k in keymap: self.set_tool(keymap[k])
            elif k=="delete": self.delete(self.selected)
            elif k=="escape": self.set_tool("Select")
            elif k=="f": self.fit()
            elif k in ("return","kp_enter"): self.edit(self.selected)
            elif k=="f2": self.rename()
            elif k in ("prior","next"): self.step_view(-1 if k=="prior" else 1)
            elif k in ("f1","question"): self.shortcuts()
            else: return
        return "break"

    def shortcuts(self):
        kit.sheet(self.root,"Keyboard shortcuts",[
            ("Tools",[(name,shortcut) for name,(_,shortcut,_) in TOOLS.items()]),
            ("Marks",[("Edit the selected note","Enter"),("Save the note","Enter"),("New line in a note","Shift+Enter"),
                      ("Cancel the note","Esc"),("Delete the selected mark","Del"),("Undo","Ctrl+Z"),("Redo","Ctrl+Y"),
                      ("Back to Select","Esc")]),
            ("Views",[("New MarkIt","Ctrl+N"),("Snip the screen","Ctrl+Shift+S"),("Paste an image","Ctrl+V"),
                      ("Previous or next view","PgUp  PgDn"),("Rename the view","F2"),("Fit to the window","F"),
                      ("Show at 100%","Ctrl+1"),("Zoom","Wheel")]),
            ("Copy content",[("Copy every view and the request","Ctrl+E"),("Copy this view as an image","Ctrl+C"),
                                    ("Copy the request as text","Ctrl+Shift+C")])])

    def rename(self,v=None):
        v=v or self.view
        if v:
            name=kit.ask(self.root,"Rename view","View name",v["Name"])
            if name and name!=v["Name"]:
                v["Name"]=name
                self.changed()
                self.style_views()

    def rename_review(self):
        if self.review:
            name=kit.ask(self.root,"Rename MarkIt","MarkIt name",self.review["Title"])
            if name and name!=self.review["Title"]:
                self.review["Title"]=self.reviews[self.review["Id"]]["Title"]=name
                self.changed()
                self.show_title()

    def delete_view(self,v=None):
        v=v or self.view
        views=self.review["Views"] if self.review else []
        if v is None or self.busy or self.gesture:
            return
        n=len(v["Marks"])
        if n and not messagebox.askyesno(TITLE,f"Remove “{v['Name']}” and its {n} change{'s' if n!=1 else ''} from this MarkIt?",parent=self.root):
            return
        self.close_note()
        i=next(i for i,x in enumerate(views) if x is v)
        views.pop(i)
        self.review.setdefault("Removed",[]).append(v["Image"])
        self.history.pop(v["Image"],None)
        self.changed()
        if v is self.view:
            self.show_view(views[min(i,len(views)-1)] if views else None)
        else:
            self.style_views()

    def new_review(self):
        # An empty MarkIt, ready for snips, pasted images and files to be added as its views.
        if self.busy or self.gesture:
            return
        if self.target() and not self.review["Views"] and not self.brief.get("1.0","end-1c").strip():
            self.say("This MarkIt is still empty. Add content to it first.","info")  # rather than pile up blank ones
            return
        now=datetime.datetime.now(datetime.timezone.utc)
        rid=now.strftime("%Y%m%d-%H%M%S-%f")+"-"+uuid.uuid4().hex[:8]
        title=now.astimezone().strftime("Markup %#d %b %H:%M")
        stage=store.REVIEWS/(".pending-"+rid)
        stage.mkdir(parents=True)
        store.atomic(stage/"review.json",{"Format":1,"Id":rid,"Title":title,
                     "Source":"","Created":now.isoformat(),"Instructions":"","NextNumber":1,"Views":[]})
        stage.rename(store.REVIEWS/rid)
        # Listed first, as the newest, before the next scan, which then neither takes it for a delivery nor drops one waiting.
        self.reviews={rid:{"Title":title},**self.reviews}
        self.open(rid)

    def add_model(self):
        file=filedialog.askopenfilename(parent=self.root,title="Add views of an STL model",filetypes=[("STL models","*.stl")])
        if file:
            self.publish([file])

    def choose_url(self):
        url=kit.ask(self.root,"Add views from Onshape","Part Studio or Assembly tab link",action="Add")
        if url:
            target=self.target()
            self.run_job("Capturing Onshape views…",lambda:store.import_cad({"url":url})["id"],lambda rid:self.absorb(rid,target))

    def publish(self,files):
        def work():
            result=subprocess.run([str(store.APP/"Draftmark.exe"),"--publish",*files],cwd=store.APP,
                                  capture_output=True,text=True,timeout=700,creationflags=subprocess.CREATE_NO_WINDOW)
            if result.returncode:
                raise ValueError(result.stderr.strip() or "CAD import failed.")
            return store.published(result.stdout)
        target=self.target()
        self.run_job("Preparing CAD views…",work,lambda rid:self.absorb(rid,target))

    def absorb(self,rid,target):
        # The publisher always writes a MarkIt of its own. Its views move into the MarkIt that asked for them.
        # If that one is no longer open, they arrive like any other delivery instead. Asked for with nothing
        # open, or from the example, they stay a MarkIt of their own, which opens if nothing else has been since.
        if target is None and self.target() is None:
            self.open_published(rid)
            return
        if not self.review or self.review["Id"]!=target:
            self.scan()
            return
        made,_=store.get_review(rid)
        base=store.DATA/target
        base.mkdir(parents=True,exist_ok=True)
        views=[{"Image":v["Image"],"Name":v["Name"],"Marks":[],"Source":v.get("Source") or made["Source"]} for v in made["Views"]]
        for v in views:
            shutil.copyfile(store.image_path(rid,v["Image"]),base/v["Image"])
        self.close_note()
        self.review["Views"].extend(views)
        self.dirty=True
        self.flush()
        self.show_view(next(v for v in self.review["Views"] if v["Image"]==views[0]["Image"]))
        # Only once the views are saved does the publisher's copy go, manifest first so it is never listed half removed.
        folder=store.source_folder(rid)
        try:
            (folder/"review.json").unlink()
        except OSError:
            return
        shutil.rmtree(folder,ignore_errors=True)

    def open_published(self,rid):
        self.scan()
        self.open(rid)

    def run_job(self,status,work,done):
        if self.busy:
            return
        self.busy=True
        self.status.set(status)
        def worker():
            try:
                self.results.put((done,work(),None))
            except Exception as exc:
                self.results.put((done,None,exc))
        threading.Thread(target=worker,daemon=True).start()

    def tick(self):
        try:
            try:
                done,result,error=self.results.get_nowait()
            except queue.Empty:
                pass
            else:
                self.busy=False
                if self.close_after_job and not error:
                    self.close()
                    return
                self.close_after_job=False
                self.status.set("Saving…" if self.dirty else "Saved")
                if error:
                    self.status.set(str(error))
                    messagebox.showerror(TITLE,str(error),parent=self.root)
                else:
                    done(result)
            if not self.busy and not self.root.grab_current():
                self.scan()
                factor=kit.display_scale(self.root)
                if factor!=kit.scale and not self.gesture:
                    self.rescale(factor)
        finally:
            if not getattr(self,"closing",False):
                self.timer=self.root.after(600 if self.busy else 1400,self.tick)

    def rescale(self,factor):
        # The window is now on a display with different scaling: rebuild the interface at that size.
        self.close_note()
        self.brief_changed()
        for child in self.root.winfo_children():
            child.destroy()
        kit.start(self.root,factor)
        self.thumbs.clear()
        self.badges.clear()
        self.tools={}
        self.tiles=[]
        self.base_key=None
        self.build()
        self.load_brief()
        self.style_views()
        self.render_notes()
        if self.source is not None:
            self.size.configure(text="{} × {} px".format(*self.source.size))
        self.schedule_paint()

    def add_files(self):
        files=filedialog.askopenfilenames(parent=self.root,title="Add views",filetypes=IMAGE_TYPES)
        if files:
            self.import_views([(Path(f),Path(f).stem,f) for f in files])

    @staticmethod
    def save_image(image,target):
        if image.width*image.height>60_000_000:
            raise ValueError("Crop the image below 60 megapixels.")
        flattened=Image.new("RGB",image.size,"white")
        rgba=image.convert("RGBA")
        flattened.paste(rgba,mask=rgba.getchannel("A"))
        flattened.save(target,"PNG")

    def import_views(self,items):
        # Add pictures to the open MarkIt as new views, starting a MarkIt first when none is open or the example is.
        if self.busy or self.gesture:
            return
        if self.target() is None:
            self.new_review()
        self.close_note()
        self.flush()
        base=store.DATA/self.review["Id"]
        base.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=base,prefix=".pending-") as temp:
            views=[]
            for source,name,provenance in items:
                filename=uuid.uuid4().hex+".png"
                if isinstance(source,Path):
                    with Image.open(source) as image:
                        self.save_image(image,Path(temp)/filename)
                else:
                    self.save_image(source,Path(temp)/filename)
                views.append({"Image":filename,"Name":name,"Marks":[],"Source":provenance})
            for view in views:
                (Path(temp)/view["Image"]).rename(base/view["Image"])
        self.review["Views"].extend(views)
        self.dirty=True
        self.flush()
        self.show_view(next(v for v in self.review["Views"] if v["Image"]==views[0]["Image"]))
        self.canvas.focus_set()

    def paste(self):
        if self.busy or self.gesture:
            return
        try:
            content=ImageGrab.grabclipboard()
        except OSError:
            self.say("The clipboard is busy. Try pasting again.","warn")
            return
        if isinstance(content,Image.Image):
            number=len(self.review["Views"])+1 if self.target() else 1
            with content:
                self.import_views([(content,f"View {number}","Clipboard")])
        elif isinstance(content,list) and content:
            files=[Path(f) for f in content]
            formats={".png",".jpg",".jpeg",".bmp",".gif",".tif",".tiff",".webp"}
            if any(f.suffix.lower() not in formats or not f.is_file() for f in files):
                self.say("Copy an image or image files first, then paste.","info")
                return
            self.import_views([(f,f.stem,str(f)) for f in files])
        else:
            self.say("Copy an image first, then paste.","info")

    def snip(self):
        if self.busy or self.gesture:
            return
        self.close_note()
        self.busy=True
        original_state=self.root.state()
        self.root.withdraw()
        def capture(box):
            try:
                image=ImageGrab.grab(bbox=box,all_screens=True) if box else None
            finally:
                self.root.state(original_state)
                self.root.lift()
                self.busy=False
            if self.close_after_job:
                self.close()
            elif image is not None:
                number=len(self.review["Views"])+1 if self.target() else 1
                self.import_views([(image,f"Detail {number}","Screen snip")])
        def select_region():
            try:
                # Let the compositor remove the translucent panels before reading pixels.
                snipping.choose_region(self.root,snipping.display_rectangles(),
                                       lambda box:self.root.after(100,capture,box))
            except Exception:
                capture(None)
                raise
        self.root.after(200,select_region)

    def export(self):
        if not self.review or self.busy or self.gesture:
            return
        if not self.review["Views"]:
            self.say("Add a view first. There is nothing to copy yet.","info")
            return
        self.close_note()
        self.flush()
        snapshot=copy.deepcopy(self.review)
        self.run_job("Preparing the views…",lambda:drawing.export_review(snapshot),self.exported)

    def exported(self,packet):
        self.packet,names=store.PACKETS.pop(packet["token"])
        store.copy_files([self.packet/n for n in names])
        n=packet["count"]
        self.say(f"Copied {n} view{'s' if n!=1 else ''} and the change request. Paste with Ctrl+V.")

    def copy_view(self):
        if not self.view or self.busy or self.gesture:
            return
        self.close_note()
        views=self.review["Views"]
        index=next(i for i,v in enumerate(views,1) if v is self.view)
        store.copy_image(drawing.sheet_png(self.source,self.view,self.review["Title"],index,len(views)))
        self.say("Copied this view as an image. Paste with Ctrl+V.")

    def copy_text(self):
        if not self.review or self.busy or self.gesture:
            return
        self.close_note()
        store.copy_text(drawing.change_request(self.review))
        self.say("Copied the change request as text.")

    def copy_prompt(self):
        store.copy_text(agent_prompt())
        self.say("Copied a prompt. Paste it into an agent that can run commands on this PC.")

    def open_exports(self):
        store.EXPORTS.mkdir(parents=True,exist_ok=True)
        os.startfile(self.packet if self.packet and self.packet.exists() else store.EXPORTS)

    def close(self):
        if self.busy:
            self.close_after_job=True
            self.status.set("Finishing the current operation before closing…")
            return
        self.close_note()
        self.cancel_gesture()
        self.brief_changed()
        self.flush()
        self.preferences()
        self.closing=True
        self.root.destroy()


def wsmall(root):
    return root.winfo_screenwidth()/kit.scale<1300


def main():
    from ctypes import wintypes
    user=ctypes.windll.user32
    snipping.enable_monitor_dpi()
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Draftmark.Studio.Desktop")
    kernel=ctypes.WinDLL("kernel32",use_last_error=True)
    kernel.CreateMutexW.argtypes=[ctypes.c_void_p,wintypes.BOOL,wintypes.LPCWSTR]
    kernel.CreateMutexW.restype=wintypes.HANDLE
    # The Productivity Tools launcher works this name out too, to show whether MarkIt is open
    # (markit_mutex in its tools.py), so a change here must be matched there.
    key=hashlib.sha256(str(store.APP).casefold().encode()).hexdigest()[:16]
    handle=kernel.CreateMutexW(None,False,"Local\\DraftmarkStudioDesktop-"+key)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    already_open=ctypes.get_last_error()==183
    try:
        if already_open:
            user.FindWindowW.argtypes=[wintypes.LPCWSTR,wintypes.LPCWSTR]
            user.FindWindowW.restype=wintypes.HWND
            user.ShowWindow.argtypes=[wintypes.HWND,ctypes.c_int]
            user.SetForegroundWindow.argtypes=[wintypes.HWND]
            for _ in range(24):
                hwnd=user.FindWindowW("TkTopLevel",TITLE)
                if hwnd:
                    user.ShowWindow(hwnd,9)
                    user.SetForegroundWindow(hwnd)
                    break
                time.sleep(.05)
            return
        left=store.bring_earlier_work()  # before the library is read, so that MarkIts made earlier are in it
        root=tk.Tk()
        Desktop(root)
        if left:
            root.after(200,lambda:messagebox.showwarning(TITLE,left_behind(),parent=root))
        root.mainloop()
    finally:
        kernel.CloseHandle.argtypes=[wintypes.HANDLE]
        kernel.CloseHandle(handle)
