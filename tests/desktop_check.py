"""Exercise the native editor against an isolated synthetic review."""
import copy
import ctypes
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import tkinter as tk
from types import SimpleNamespace
from unittest.mock import patch
import zipfile

from PIL import Image
from sample_review import write_review

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from studio import desktop, drawing, logo, server as store

WIRED=(store.FILES,store.REVIEWS,store.DATA,store.EXPORTS)  # as the editor uses them, before any check points them elsewhere


def write(app,note):
    """Type into the open note box and save it, as Enter does."""
    app.note.entry.insert("1.0",note)
    app.typing(app.note)
    app.close_note()


def check_notes(app,root,at):
    marks=app.view["Marks"]
    past,_=app.history.setdefault(app.view["Image"],([],[]))
    count,number,depth=len(marks),app.review["NextNumber"],len(past)
    app.set_tool("Pin")
    app.press(at(300,300))
    assert app.note.fresh and app.selected==number and len(app.view["Marks"])==count+1
    app.note.entry.insert("1.0","Not wanted")
    app.typing(app.note)
    assert app.mark(number)["Text"]=="Not wanted" and app.cards[number].note["text"]=="Not wanted"
    app.close_note(keep=False)
    assert len(app.view["Marks"])==count and app.review["NextNumber"]==number and len(past)==depth
    app.set_tool("Text")
    app.press(at(500,300))
    app.close_note()
    assert len(app.view["Marks"])==count and app.review["NextNumber"]==number
    app.press(at(500,300))
    app.note.entry.insert("1.0","Datum A")
    app.typing(app.note)
    root.update()
    assert app.layout[number]["lines"]==["Datum A"]
    app.close_note()
    assert app.mark(number)["Text"]=="Datum A" and app.note is None
    app.edit(number)
    app.note.entry.delete("1.0","end")
    app.close_note()
    assert app.mark(number)["Text"]=="Datum A"
    app.undo(False)
    assert len(app.view["Marks"])==count
    print("PASS note box on the drawing: live text, Enter keeps, Esc discards a new mark and leaves no undo step")


def check_menus(app,root):
    shown=[]
    def record(menu,x,y):
        shown.append([menu.entrycget(i,"label").strip() for i in range(menu.index("end")+1) if menu.type(i)!="separator"])
    spot=SimpleNamespace(x=-50,y=-50,x_root=10,y_root=10)
    with patch.object(tk.Menu,"tk_popup",record):
        app.library_menu()
        app.content_b.invoke()
        app.add_b.invoke()
        app.copy_menu()
        app.view_menu(spot,app.view)
        app.context_menu(spot)
    library,content,rail,handover,view,canvas=shown
    assert library==[app.review["Title"],"Rename this MarkIt…"]
    assert content==rail==["Snip the screen","Paste from the clipboard","Image files…","STL model…","Onshape tab link…",
                           "Get an agent to add images"]
    assert handover[0]=="Copy every view and the change request" and len(handover)==4 and len(view)==2 and len(canvas)==3
    assert list(app.tools)[1:6]==["Pin","Highlight","Arrow","Text","Pen"]
    # Key presses only reach a window that holds the focus, so the dialogs are driven through their own controls.
    def dialog():
        return next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel))
    def answer(value,button):
        prompt,field,save,cancel=dialog().winfo_children()[0].winfo_children()
        entry=field.winfo_children()[0]
        assert entry.get()=="Old name"
        entry.delete(0,"end")
        entry.insert(0,value)
        (save,cancel)[button].invoke()
    root.after(60,answer,"  Bracket rev B ",0)
    assert desktop.kit.ask(root,"Rename MarkIt","MarkIt name","Old name")=="Bracket rev B"
    root.after(60,answer,"Bracket rev C",1)
    assert desktop.kit.ask(root,"Rename MarkIt","MarkIt name","Old name") is None
    assert app.key(SimpleNamespace(widget=app.canvas,keysym="F1",state=0))=="break" and root.grab_current() is dialog()
    assert app.key(SimpleNamespace(widget=app.canvas,keysym="v",state=0)) is None
    dialog().destroy()
    root.update()
    assert root.grab_current() is None
    assert app.key(SimpleNamespace(widget=app.canvas,keysym="e",state=0x20004)) is None
    print("PASS menus, the rename question, the shortcut sheet and AltGr left alone")


def check_pointer(app,root):
    """Drive the controls with pointer events, as the mouse does."""
    def click(widget,times=1):
        widget.event_generate("<Enter>")
        for _ in range(times):
            widget.event_generate("<ButtonPress-1>",x=5,y=5)
            widget.event_generate("<ButtonRelease-1>",x=5,y=5)
        root.update()
    click(app.tools["Arrow"])
    assert app.tool=="Arrow" and app.tools["Arrow"].chosen and not app.tools["Select"].chosen
    click(app.swatches[drawing.COLORS[1]])
    assert app.new_color()==drawing.COLORS[1] and app.swatches[drawing.COLORS[1]].chosen
    click(app.swatches[None])
    assert app.fixed_color is None and app.swatches[None].chosen
    first=app.view["Marks"][0]["Number"]
    card=app.cards[first]
    click(card.note)
    assert app.selected==first and app.tool=="Select" and app.cards[first] is card and card.actions.winfo_manager()
    app.close_note()
    click(card.kind,times=2)
    assert app.note.mark["Number"]==first and app.cards[first] is card
    click(card.revise)
    assert app.note.mark["Number"]==first
    app.close_note()
    click(app.tiles[1].name)
    assert app.view is app.review["Views"][1] and app.tiles[1].bar["bg"]==desktop.kit.INK
    click(app.tiles[0].thumb)
    zoom=app.zoom
    app.canvas.event_generate("<MouseWheel>",delta=120,x=200,y=200)
    assert app.zoom>zoom
    app.fit()
    button=app.tools["Pin"]
    button.event_generate("<Enter>")
    for _ in range(16):
        time.sleep(.05)
        root.update()
    assert [w for w in button.winfo_children() if isinstance(w,tk.Toplevel)]
    button.event_generate("<ButtonPress-1>",x=5,y=5)
    root.update()
    assert not button.winfo_children()
    button.event_generate("<ButtonRelease-1>",x=5,y=5)
    button.event_generate("<Leave>")
    root.update()
    assert app.tool=="Pin" and not button.winfo_children() and not button.hot
    print("PASS pointer events on tools, color dots, change cards, view tiles, the wheel and a tooltip that a click dismisses")


def check_edges(app,root,at):
    """Cases an independent review of the note box and the drawing turned up."""
    sheet=Image.new("RGB",(800,500),"#A6B9CC")
    arrow={"Kind":"Arrow","Color":"#176C9D","Number":1,"Width":6,"Text":"","Points":[[100,250],[700,250]]}
    wash={"Kind":"Highlight","Color":"#B44532","Number":2,"Width":6,"Text":"","Points":[[300,150],[500,350]]}
    drawing.draw_marks(sheet,[arrow,wash],(0,0,800,500),1,25)
    assert sheet.getpixel((400,250))==(23,108,157)
    assert all(abs(a-b)<3 for a,b in zip(sheet.getpixel((400,200)),(169,160,171)))
    # A cancelled edit never reaches the saved draft or the undo history, even when a color change saves mid-edit.
    first=app.view["Marks"][0]
    number,words,color=first["Number"],first["Text"],first["Color"]
    app.edit(number)
    root.update()
    assert int(app.note.entry["height"])==2
    try:
        app.note.entry.edit_undo()
    except tk.TclError:
        pass
    assert app.note.entry.get("1.0","end-1c")==words
    app.note.entry.insert("end"," never mind")
    app.typing(app.note)
    app.set_color(next(c for c in drawing.COLORS if c!=color))
    app.flush()
    app.close_note(keep=False)
    app.flush()
    assert store.get_review(app.review["Id"])[0]["Views"][0]["Marks"][0]["Text"]==words==app.mark(number)["Text"]
    app.undo(False)
    assert app.mark(number)["Text"]==words and app.mark(number)["Color"]==color
    # An empty new text mark: Edit keeps it and its box, and Undo removes only it.
    count=len(app.view["Marks"])
    app.set_tool("Text")
    app.press(at(900,800))
    root.update()
    fresh=app.note.mark["Number"]
    app.edit(fresh)
    assert app.mark(fresh) and app.note.mark["Number"]==fresh and app.note.winfo_manager()
    app.undo(False)
    assert len(app.view["Marks"])==count and app.note is None
    # The second click of a double-click on a new pin is ignored.
    app.set_tool("Pin")
    spot=at(1200,800)
    app.press(spot)
    root.update()
    app.release(spot)
    assert app.double_click(spot)=="break" and app.tool=="Pin" and app.note.fresh
    app.close_note(keep=False)
    assert len(app.view["Marks"])==count
    app.select(number)
    assert app.key(SimpleNamespace(widget=app.canvas,keysym="BackSpace",state=0)) is None and app.mark(number)
    # A picture that cannot be read leaves the editor on the view it had.
    views=app.review["Views"]
    path=store.image_path(app.review["Id"],views[2]["Image"])
    path.rename(path.with_suffix(".gone"))
    try:
        app.show_view(views[2])
        raise AssertionError("a missing picture should be reported")
    except FileNotFoundError:
        pass
    finally:
        path.with_suffix(".gone").rename(path)
    assert app.view is views[0] and app.source is not None
    app.set_tool("Select")
    print("PASS a highlight over other marks, cancelled notes kept out of saves and undo, a new text mark, double-click, a missing picture")


def check_handover(app):
    copied=[]
    with patch.object(store,"set_clipboard",side_effect=copied.append):
        app.exported(drawing.export_review(app.review))
        assert "Paste with Ctrl+V" in app.toast.message
        app.copy_view()
        app.copy_text()
    (files,),(png,dib),(words,)=copied
    names=files[1][20:].decode("utf-16-le")
    assert files[0]==15 and "01 - Isometric.png" in names and "Change request.txt" in names
    assert app.packet.is_dir() and (app.packet/"Complete review.zip").is_file()
    assert dib[0]==8 and png[1].startswith(b"\x89PNG")
    header=b"BM"+struct.pack("<IHHI",14+len(dib[1]),0,0,54)
    with Image.open(io.BytesIO(png[1])) as sheet, Image.open(io.BytesIO(header+dib[1])) as bitmap:
        assert sheet.size==bitmap.size and sheet.convert("RGB").getpixel((5,5))==bitmap.convert("RGB").getpixel((5,5))
        assert sheet.width>=app.source.width and sheet.height>app.source.height
    request=words[1].decode("utf-16-le")
    assert words[0]==13 and request.endswith("\0") and "\r\n" in request
    assert "#3 Highlight" in request and "(01 - Isometric.png)" in request
    print("PASS Copy content: files, the current view as PNG and bitmap, and the change request as text")


def check_paste(app,directory):
    def pixels(fmt):
        data=io.BytesIO()
        Image.new("RGBA",(73,41),(212,40,10,255)).convert("RGB").save(data,fmt)
        return data.getvalue()

    active=app.review["Id"]
    count=len(app.review["Views"])
    with patch.object(Image.core,"grabclipboard_win32",return_value=("png",pixels("PNG"))):
        assert app.key(SimpleNamespace(widget=app.canvas,keysym="v",state=4))=="break"
        assert app.review["Id"]==active and len(app.review["Views"])==count+1
        assert app.source.size==(73,41) and app.source.getpixel((5,5))==(212,40,10)
        assert app.key(SimpleNamespace(widget=app.brief,keysym="v",state=4)) is None
    # A new MarkIt starts with no views and takes them as they are added. It is not taken for a delivery either.
    app.toast.hide()  # the message the previous check left
    assert app.key(SimpleNamespace(widget=app.canvas,keysym="n",state=4))=="break"
    rid=app.review["Id"]
    assert rid!=active and app.review["Views"]==[] and app.view is None and app.source is None
    assert app.review["Title"].startswith("Markup ") and app.blank.winfo_manager() and not app.tiles and not app.cards
    assert app.pending is None and not app.delivery.chosen and not app.toast.winfo_manager()
    folders=len(list(store.REVIEWS.iterdir()))
    app.new_review()
    assert app.review["Id"]==rid and len(list(store.REVIEWS.iterdir()))==folders and "still empty" in app.toast.message
    app.export()
    app.copy_view()
    assert not app.busy and "Add a view first" in app.toast.message
    with patch.object(Image.core,"grabclipboard_win32",return_value=("DIB",pixels("BMP")[14:])):
        app.paste()
    assert app.review["Id"]==rid and app.source.size==(73,41) and not app.blank.winfo_manager()
    with patch.object(desktop.kit,"ask",return_value="Pasted part"):
        app.rename_review()
    with patch.object(desktop.kit,"ask",return_value=None):
        app.rename_review()
    assert app.review["Title"]=="Pasted part" and app.title_b.label=="Pasted part"
    assert len(store.get_review(active)[0]["Views"])==count+1
    files=[directory/f"{name}.png" for name in ("Front view","Side view")]
    for f in files:
        f.write_bytes(pixels("PNG"))
    with patch.object(desktop.ImageGrab,"grabclipboard",return_value=list(map(str,files))):
        app.paste()
    app.open(rid)
    assert [v["Name"] for v in app.review["Views"]]==["View 1","Front view","Side view"]
    assert app.review["Title"]=="Pasted part"
    with patch.object(desktop.ImageGrab,"grabclipboard",return_value=None):
        app.paste()
        assert "Copy an image first" in app.toast.message
    with patch.object(desktop.ImageGrab,"grabclipboard",return_value=[str(files[0]),str(directory/"bad.txt")]):
        app.paste()
        assert len(app.review["Views"])==3
    packet=drawing.export_review(app.review)
    with zipfile.ZipFile(Path(packet["path"])/"Complete review.zip") as z:
        assert len(z.namelist())==4 and "02 - Front view.png" in z.namelist()
        request=z.read("Change request.txt").decode("utf-8-sig")
        assert "Source: " not in request.split("View 1")[0] and "View source: Clipboard" in request
    app.delete_view(app.review["Views"][1])
    app.flush()
    app.scan(initial=True)
    assert app.reviews[rid]["Title"]=="Pasted part"
    app.open(rid)
    assert [v["Name"] for v in app.review["Views"]]==["View 1","Side view"] and len(app.tiles)==2
    app.delete_view(app.review["Views"][0])
    app.delete_view()
    assert app.review["Views"]==[] and app.view is None and app.blank.winfo_manager() and not app.canvas.find_withtag("preview")
    app.flush()
    app.scan(initial=True)
    assert app.review["Id"]==rid and app.review["Views"]==[] and app.title_b.label=="Pasted part"
    # Views the publisher renders join the MarkIt that asked for them instead of starting another one.
    def published(name):
        made=store.REVIEWS/name
        shutil.copytree(store.STATIC/"examples"/"example-test",made)
        data=json.loads((made/"review.json").read_text(encoding="utf-8"))
        data.update(Id=name,Title="Bracket",Source="bracket.stl")
        for view in data["Views"]:
            view.update(Marks=[],Source="bracket.stl")
        store.atomic(made/"review.json",data)
        return made
    made=published("published-bracket")
    def refuse(folder,ignore_errors=False):
        assert ignore_errors and not (folder/"review.json").exists()
    with patch.object(desktop.shutil,"rmtree",refuse):
        app.absorb(made.name,rid)
    assert app.review["Id"]==rid and [v["Name"] for v in app.review["Views"]][::6]==["Isometric","Bottom"]
    assert app.view["Source"]=="bracket.stl" and app.source.size==(1440,1000) and len(app.tiles)==7
    shutil.rmtree(made)
    app.scan()
    assert made.name not in app.reviews and len(store.get_review(rid)[0]["Views"])==7
    later=published("published-later")
    app.absorb(later.name,"a MarkIt that is no longer open")
    assert later.exists() and later.name in app.reviews and len(store.get_review(rid)[0]["Views"])==7
    shutil.rmtree(later)
    app.scan()
    app.open(rid)
    print("PASS clipboard PNG, DIB, Explorer images, text focus, an empty MarkIt, rename, removed views, published views joining it, persistence and export")


def check_icon():
    """The .ico holds the icon at each of its sizes exactly as studio/logo.py draws it there."""
    with Image.open(logo.ICO) as ico:
        assert sorted(ico.info["sizes"])==[(s,s) for s in logo.SIZES]
        for s in logo.SIZES:
            ico.size=(s,s)
            ico.load()
            assert ico.convert("RGBA").tobytes()==logo.icon(s).tobytes(),s


def check_logo(app):
    """The top bar shows the mark alone, drawn at px(24) for the display's scale."""
    side=desktop.kit.px(24)
    mark=logo.mark(side)
    photo=app.logo._PhotoImage__photo
    assert (photo.width(),photo.height())==(side,side)
    for y in range(side):
        for x in range(side):
            r,g,b,a=mark.getpixel((x,y))
            assert photo.transparency_get(x,y) if a==0 else a<255 or tuple(photo.get(x,y))==(r,g,b),(x,y)
    labels,stack=[],list(app.root.winfo_children())
    while stack:
        w=stack.pop()
        stack+=w.winfo_children()
        labels+=[w] if isinstance(w,tk.Label) and w.cget("image")==str(app.logo) else []
    assert len(labels)==1 and labels[0].cget("bg")==desktop.kit.SURFACE


def screen_locked():
    """While the PC is locked the lock screen is the foreground app, and a capture returns it instead of the desktop."""
    user,kernel=ctypes.windll.user32,ctypes.windll.kernel32
    kernel.OpenProcess.restype=ctypes.c_void_p
    pid=ctypes.c_ulong()
    user.GetWindowThreadProcessId(user.GetForegroundWindow(),ctypes.byref(pid))
    process=kernel.OpenProcess(0x1000,False,pid.value)
    if not process:
        return False
    name,size=ctypes.create_unicode_buffer(520),ctypes.c_ulong(520)
    kernel.QueryFullProcessImageNameW(ctypes.c_void_p(process),0,name,ctypes.byref(size))
    kernel.CloseHandle(ctypes.c_void_p(process))
    return name.value.lower().endswith("lockapp.exe")


def check_snip(app,root):
    screens=desktop.snipping.display_rectangles()
    results=[]
    attributes=tk.Toplevel.attributes
    def transparent(window,*args):
        if "-alpha" in args:
            args=(*args[:-1],0.0)
        return attributes(window,*args)
    def windows(displays):
        with patch.object(tk.Toplevel,"attributes",transparent):
            panels=desktop.snipping.choose_region(root,displays,results.append)
        root.update()
        for panel,(x,y,r,b) in zip(panels,displays,strict=True):
            assert (panel.winfo_rootx(),panel.winfo_rooty(),panel.winfo_width(),panel.winfo_height())==(x,y,r-x,b-y)
        return panels
    panels=windows(screens)
    user=ctypes.windll.user32
    dpi=[user.GetDpiForWindow(p.winfo_id()) for p in panels]
    canvas=panels[-1].winfo_children()[0]
    canvas.event_generate("<ButtonPress-1>",x=235,y=170)
    canvas.event_generate("<B1-Motion>",x=35,y=20)
    canvas.event_generate("<ButtonRelease-1>",x=35,y=20)
    x,y=screens[-1][:2]
    assert results.pop()==(x+35,y+20,x+235,y+170)
    assert screens==desktop.snipping.display_rectangles()
    # Cross the seam from a display above and to the left of the primary.
    panels=windows([(-300,-200,0,0),(0,0,400,250)])
    canvas=panels[0].winfo_children()[0]
    canvas.event_generate("<ButtonPress-1>",x=245,y=160)
    canvas.event_generate("<B1-Motion>",x=390,y=260)
    canvas.event_generate("<ButtonRelease-1>",x=390,y=260)
    box=results.pop()
    assert box==(-55,-40,90,60)
    # Exercise the actual capture/restore path with controlled pixels.
    def immediate(ms,fn,*args):
        return fn(*args)
    count=len(app.review["Views"])
    with patch.object(root,"after",side_effect=immediate), \
         patch.object(desktop.snipping,"choose_region",side_effect=lambda r,d,done:done(box)), \
         patch.object(desktop.ImageGrab,"grab",return_value=Image.new("RGB",(145,100),"#176C9D")) as capture:
        app.snip()
    capture.assert_called_once_with(bbox=box,all_screens=True)
    assert not app.busy and app.source.size==(145,100) and app.view["Name"]==f"Detail {count+1}"
    with patch.object(desktop.kit,"ask",return_value="Across displays"):
        app.rename()
    assert app.view["Name"]=="Across displays" and app.tiles[-1].name["text"]=="Across displays"
    panels=windows(screens)
    panels[0].event_generate("<Escape>")
    root.update()
    assert results==[None] and not any(p.winfo_exists() for p in panels)
    assert screens==desktop.snipping.display_rectangles()
    print(f"PASS snip geometry on {len(screens)} attached displays ({dpi} DPI), cross-screen drag, capture and Escape")
    if screen_locked():
        print("SKIP physical pixel capture: Windows is locked, so the screen cannot be read")
        return
    # Read only the interior of an app-owned color patch on each display.
    for left,top,right,bottom in screens:
        x,y=left+(right-left)//2,top+(bottom-top)//2
        patch_window=tk.Toplevel(root)
        try:
            patch_window.overrideredirect(True)
            patch_window.attributes("-topmost",True)
            patch_window.configure(bg="#27a26e")
            patch_window.geometry(f"120x90+{x}+{y}")
            root.update()
            time.sleep(.12)
            with desktop.ImageGrab.grab(bbox=(x+10,y+10,x+110,y+80),all_screens=True) as pixels:
                assert pixels.size==(100,70) and pixels.convert("RGB").getcolors()==[(7000,(39,162,110))]
        finally:
            patch_window.destroy()
    print("PASS physical pixel capture of a controlled test patch on each attached monitor")


def test():
    with tempfile.TemporaryDirectory(prefix="draftmark-desktop-") as tmp:
        directory=Path(tmp)
        store.REVIEWS=directory/"Reviews"
        store.DATA=directory/"StudioData"
        store.EXPORTS=directory/"Exports"
        store.REVIEWS.mkdir()
        store.STATIC=directory/"studio"
        write_review(store.STATIC/"examples"/"example-test",annotated=True)
        (store.REVIEWS/"damaged").mkdir()
        (store.REVIEWS/"damaged"/"review.json").write_text("{not a review",encoding="utf-8")
        desktop.snipping.enable_monitor_dpi()
        root=tk.Tk()
        root.attributes("-alpha",0)
        app=desktop.Desktop(root)
        try:
            root.update()
            assert app.review["Id"]=="example-test" and len(app.review["Views"])==7
            assert list(app.reviews)==["example-test"]
            assert root.title()=="MarkIt"
            v=app.view
            assert list(app.layout)==[1,2] and len(app.cards)==2 and len(app.tiles)==7
            def at(x,y):
                return SimpleNamespace(x=app.area[0]+x*app.scale,y=app.area[1]+y*app.scale)
            def drag(tool,a,b,note=None):
                app.tools[tool].invoke()
                app.press(at(*a))
                app.motion(at(*b))
                app.release(at(*b))
                if note is not None:
                    write(app,note)
                root.update()
            drag("Highlight",(280,180),(450,360),"Leave 2 mm clearance.")
            m=v["Marks"][-1]
            assert m["Kind"]=="Highlight" and m["Number"]==3 and "2 mm" in m["Text"]
            app.fixed_color=m["Color"]
            drag("Arrow",(470,350),(380,250))
            other=v["Marks"][-1]
            assert other["Number"]==4 and other["Color"]==m["Color"] and app.note.mark is other
            for n in (3,4):
                x,y=app.layout[n]["center"]
                app.press(SimpleNamespace(x=x,y=y))
                app.release(SimpleNamespace(x=x,y=y))
                assert app.selected==n and n in app.cards and app.note is None
            app.edit(3)
            assert app.tool=="Select" and app.note.entry.get("1.0","end-1c")=="Leave 2 mm clearance."
            app.note.entry.delete("1.0","end")
            write(app,"Target clearance 3 mm.")
            assert app.mark(3)["Text"]=="Target clearance 3 mm."
            app.undo(False)
            assert app.mark(3)["Text"]=="Leave 2 mm clearance."
            app.undo(True)
            app.edit(3)
            app.note.entry.insert("end"," Never mind.")
            app.typing(app.note)
            app.close_note(keep=False)
            assert app.mark(3)["Text"]=="Target clearance 3 mm."
            app.select(3,reveal=True)
            before=copy.deepcopy(app.mark(3)["Points"])
            app.press(at(360,280))
            app.release(at(380,300))
            assert app.mark(3)["Points"]!=before
            app.undo(False)
            assert app.mark(3)["Points"]==before
            app.undo(True)
            assert app.mark(3)["Points"]!=before
            width=app.mark(3)["Width"]
            app.select(3)
            app.weights[1.6].invoke()
            assert app.mark(3)["Width"]==width*1.6 and app.weights[1.6].chosen and app.weight==1
            app.undo(False)
            app.show_view(app.review["Views"][1])
            assert not app.view["Marks"]
            for t in ("Pin","Text"):
                app.set_tool(t)
                app.press(at(130 if t=="Pin" else 750,150))
                write(app,"Keep radius")
                root.update()
            drag("Pen",(400,500),(455,555))
            assert app.note is None
            drag("Box",(600,600),(710,690))
            drag("Ellipse",(900,750),(1000,820))
            assert len(app.view["Marks"])==5
            app.delete(app.view["Marks"][-1]["Number"])
            app.undo(False)
            assert len(app.view["Marks"])==5
            check_notes(app,root,at)
            app.brief.insert("end"," Use existing fasteners.")
            root.update()
            app.flush()
            r,version=store.get_review("example-test")
            assert r["Instructions"].endswith("existing fasteners.") and len(r["Views"][0]["Marks"])==4
            app.import_views([(Image.new("RGB",(250,150),"#B44532"),"Detail crop","Screen snip")])
            assert app.view["Name"]=="Detail crop" and app.source.size==(250,150)
            app.open("example-test")
            assert len(app.review["Views"])==8
            packet=drawing.export_review(app.review)
            with zipfile.ZipFile(Path(packet["path"])/"Complete review.zip") as z:
                assert len(z.namelist())==9
                brief=z.read("Change request.txt").decode("utf-8-sig")
                assert "#3 Highlight" in brief and "#4 Arrow" in brief and "Target clearance 3 mm." in brief
                png=Image.open(io.BytesIO(z.read("01 - Isometric.png"))).convert("RGB")
                color=tuple(bytes.fromhex(m["Color"][1:]))
                for piece in (png.crop((0,0,png.width,1000)),png.crop((0,1110,png.width,png.height))):
                    assert color in {c for _,c in piece.getcolors(piece.width*piece.height)}
            print("PASS native tools, two-way number matching, same-color marks, undo/redo, persisted drafts, annotated PNGs and ZIP")
            check_handover(app)
            check_menus(app,root)
            check_pointer(app,root)
            check_edges(app,root,at)
            app.delete_view(app.review["Views"][-1])
            app.flush()
            assert len(store.get_review("example-test")[0]["Views"])==7
            actual=desktop.kit.scale
            check_icon()
            check_logo(app)
            app.say("Still showing while the window changes display")
            stale=app.toast
            app.rescale(1.5 if actual!=1.5 else 1.25)
            stale.hide()
            root.update()
            assert len(app.tools)==9 and len(app.tiles)==7 and len(app.cards)==4 and list(app.layout)==[1,2,3,4]
            assert app.brief.get("1.0","end-1c").endswith("existing fasteners.")
            check_logo(app)
            app.rescale(actual)
            root.update()
            check_logo(app)
            print("PASS removing a delivered view and rebuilding the interface for a display with different scaling")
            print(f"PASS the icon file holds its {len(logo.SIZES)} sizes as drawn, and the top bar redraws the mark at px(24) for each scale")
            def deliver(rid):
                original=store.STATIC/"examples"/"example-test"
                temp=store.REVIEWS/(".pending-"+rid)
                shutil.copytree(original,temp)
                data=json.loads((temp/"review.json").read_text(encoding="utf-8"))
                data.update(Id=rid,Title=rid,Instructions="",NextNumber=1)
                for view in data["Views"]:
                    view["Marks"]=[]
                store.atomic(temp/"review.json",data)
                temp.rename(store.REVIEWS/rid)
                app.scan()
            deliver("delivery-a")
            assert app.pending=="delivery-a" and app.review["Id"]=="example-test" and app.delivery.chosen
            app.open_pending()
            assert not app.delivery.chosen
            deliver("delivery-b")
            assert app.review["Id"]=="delivery-b"
            external,version=store.get_review("delivery-b")
            external["Instructions"]="Other window"
            store.save_review(external)
            app.set_tool("Pin")
            app.press(at(300,300))
            app.note.entry.insert("1.0","Typed during the clash")
            app.typing(app.note)
            folders={p.name for p in store.REVIEWS.iterdir()}
            app.review["Instructions"]="Desktop window"
            app.dirty=True
            app.flush()
            assert app.review["Id"]!="delivery-b" and len({p.name for p in store.REVIEWS.iterdir()}-folders)==1
            assert store.get_review("delivery-b")[0]["Instructions"]=="Other window"
            assert app.review["Instructions"]=="Desktop window" and app.note is None
            assert [m["Text"] for m in app.review["Views"][0]["Marks"]]==["Typed during the clash"]
            print("PASS incoming CAD, active-review protection and concurrent-edit recovery")
            check_paste(app,directory)
            check_snip(app,root)
        finally:
            close(root)


def close(root):
    """Destroy the window with no timers left behind to fire into the next one."""
    for job in root.tk.call("after","info"):
        root.tk.call("after","cancel",job)
    root.destroy()


def check_first_run(writable=True):
    """An empty library is given the example, and the first picture starts a MarkIt beside it. Where the example
    cannot be written, nothing is open and every command is harmless."""
    with tempfile.TemporaryDirectory(prefix="draftmark-first-") as tmp:
        directory=Path(tmp)
        store.REVIEWS=directory/"Reviews"
        store.DATA=directory/"StudioData"
        store.EXPORTS=directory/"Exports"
        store.STATIC=directory/"studio"
        root=tk.Tk()
        root.attributes("-alpha",0)
        with patch.object(desktop.example,"write",side_effect=None if writable else OSError("read-only"),wraps=desktop.example.write):
            app=desktop.Desktop(root)
        try:
            root.update()
            if writable:
                sample=app.review["Id"]
                assert app.review["Title"]=="Example · sample bracket" and list(app.reviews)==[sample]
                assert [(v["Name"],len(v["Marks"])) for v in app.review["Views"]]==[("Isometric",3),("Front",1),("Top",0)]
                assert list(app.layout)==[1,2,3] and len(app.cards)==3 and len(app.tiles)==3
                assert "example" in app.toast.message and app.toast.winfo_manager()=="place"
                assert all(0<=x<1440 and 0<=y<1000 for v in app.review["Views"] for m in v["Marks"] for x,y in m["Points"])
                request=drawing.change_request(app.review)
                assert "#1 Highlight" in request and "#4 Box" in request and "Reference view." in request
            else:
                assert app.review is None and app.blank.winfo_manager() and app.title_b.label=="No MarkIt open"
                for command in (app.export,app.copy_view,app.copy_text,app.delete_view,app.rename,app.rename_review,app.fit,app.actual):
                    command()
                app.undo(False)
                app.set_tool("Arrow")
                app.press(SimpleNamespace(x=50,y=50))
            # The prompt names this copy's own publisher, quoted for PowerShell, with the build step only while it is missing,
            # and says in both cases what to do when Windows will not run the publisher.
            for folder,built in (("O'Brien’s tools",False),("Built",True)):
                home=directory/folder
                home.mkdir()
                if built:
                    (home/"Draftmark.exe").write_bytes(b"")
                copied=[]
                with patch.object(store,"APP",home),patch.object(store,"set_clipboard",side_effect=copied.append):
                    app.copy_prompt()
                prompt=copied[0][0][1].decode("utf-16-le")
                assert "& '"+str(home/"Draftmark.exe").replace("'","''").replace("’","’’")+"' --publish --title" in prompt
                assert ("Build it first" in prompt)!=built and "run commands on this PC" in app.toast.message
                assert "do not change any security setting" in prompt and "Add content > Image files" in prompt
            with patch.object(desktop.ImageGrab,"grabclipboard",return_value=Image.new("RGB",(60,40),"#176C9D")):
                app.paste()
            root.update()
            assert [v["Name"] for v in app.review["Views"]]==["View 1"] and app.source.size==(60,40)
            assert not app.blank.winfo_manager() and len(app.tiles)==1 and app.title_b.label.startswith("Markup ")
            if writable:
                # The example keeps to itself: the picture started a MarkIt of its own, and so do a snip and published views.
                own=app.review["Id"]
                assert own!=sample and list(app.reviews)==[own,sample] and len(store.get_review(sample)[0]["Views"])==3
                app.open(sample)
                assert app.target() is None and not app.dirty
                with patch.object(root,"after",side_effect=lambda ms,fn,*args:fn(*args)), \
                     patch.object(desktop.snipping,"choose_region",side_effect=lambda r,d,done:done((0,0,80,50))), \
                     patch.object(desktop.ImageGrab,"grab",return_value=Image.new("RGB",(80,50),"#26745B")):
                    app.snip()
                assert app.view["Name"]=="Detail 1" and app.review["Id"] not in (own,sample)
                app.open(sample)
                made=store.REVIEWS/"published-from-the-example"
                write_review(made)
                app.absorb(made.name,app.target())
                assert app.review["Id"]==made.name and made.exists() and len(store.get_review(sample)[0]["Views"])==3
                # A delivery that arrives while the example is open opens by itself: its marks are not work in progress.
                app.open(sample)
                write_review(store.REVIEWS/"delivered")
                app.scan()
                assert app.review["Id"]=="delivered" and app.pending is None
                # Emptied of its views and its note, the example still keeps to itself.
                app.open(sample)
                with patch.object(desktop.messagebox,"askyesno",return_value=True):
                    while app.review["Views"]:
                        app.delete_view(app.review["Views"][0])
                app.brief.delete("1.0","end")
                app.brief_changed()
                app.flush()
                with patch.object(desktop.ImageGrab,"grabclipboard",return_value=Image.new("RGB",(60,40),"#804FA0")):
                    app.paste()
                assert app.review["Id"]!=sample and store.get_review(sample)[0]["Views"]==[]
                print("PASS first run: the example with its four changes; a pasted image, a snip, published views and a delivery each keep out of it, even once it is emptied")
            else:
                print("PASS first run where the example cannot be written: nothing open, then a pasted image starts a MarkIt")
        finally:
            close(root)


def listing(*folders):
    """Every file and folder under the given folders, and what each file holds."""
    return {str(p):p.read_bytes() if p.is_file() else None for folder in folders for p in sorted(folder.rglob("*"))}


def check_saved_files():
    """What MarkIt saves goes to Documents\\Productivity Tools\\MarkIt, or to the folder MARKIT_FILES names. Work that an
    earlier version left in the program's own folder moves there before the window opens. Each MarkIt moves whole,
    nothing is replaced, and what cannot move is reported. With MARKIT_FILES set, nothing moves."""
    with patch.dict(os.environ):
        os.environ.pop("MARKIT_FILES",None)
        # The publisher asks .NET for Documents, and so does Windows PowerShell: the editor must name the same folder.
        documents=subprocess.run(["powershell","-NoProfile","-Command",
                                  "[Console]::OutputEncoding=[Text.Encoding]::UTF8;[Environment]::GetFolderPath('MyDocuments')"],
                                 capture_output=True,encoding="utf-8-sig",check=True).stdout.strip()
        assert documents and store.saved_files()==Path(documents,"Productivity Tools","MarkIt")
        os.environ["MARKIT_FILES"]=r"D:\Somewhere else\MarkIt files"
        assert store.saved_files()==Path(r"D:\Somewhere else\MarkIt files")
    assert WIRED[0]==store.saved_files() and WIRED[1:]==(WIRED[0]/"Reviews",WIRED[0]/"StudioData",WIRED[0]/"Exports")
    with patch.dict(os.environ),tempfile.TemporaryDirectory(prefix="draftmark-move-") as tmp:
        os.environ.pop("MARKIT_FILES",None)  # set, it would keep everything below from moving: see the end
        home,files=Path(tmp)/"program",Path(tmp)/"Documents"/"Productivity Tools"/"MarkIt"
        store.REVIEWS,store.DATA,store.EXPORTS=files/"Reviews",files/"StudioData",files/"Exports"
        # Nothing has been saved yet, so not even the MarkIt folder is there: an export makes it, and so does opening the exports folder.
        packet=Path(store.write_packet({"Title":"First","Views":[]},[],"Nothing to change.")["path"])
        assert packet.parent==store.EXPORTS and (packet/"Change request.txt").is_file()
        shutil.rmtree(files)
        with patch.object(desktop.os,"startfile") as shown:
            desktop.Desktop.open_exports(SimpleNamespace(packet=None))
        shown.assert_called_once_with(store.EXPORTS)
        assert store.EXPORTS.is_dir()
        with patch.object(store,"APP",files):  # told to save in the program's own folder, MarkIt leaves even an empty folder alone
            assert store.bring_earlier_work()==0 and store.EXPORTS.is_dir()
        shutil.rmtree(files)
        def earlier(name,title=None):
            """A MarkIt as an earlier version left it beside the program, with its notes if it has a new title."""
            write_review(home/"Reviews"/name)
            if title:
                (home/"StudioData"/name).mkdir(parents=True)
                (home/"StudioData"/name/"draft.json").write_text(json.dumps({"Views":[],"Title":title}),encoding="utf-8")
        earlier("earlier","Renamed earlier")
        earlier("twice")
        (home/"Reviews"/".pending-half").mkdir()
        (home/"StudioData"/"desktop-state.json").write_text("{}",encoding="utf-8")
        (home/"Exports"/"Review - earlier").mkdir(parents=True)
        (home/"Exports"/"Review - earlier"/"Change request.txt").write_text("Earlier",encoding="utf-8")
        write_review(store.REVIEWS/"twice")
        (store.DATA/"desktop-state.json").parent.mkdir()
        (store.DATA/"desktop-state.json").write_text('{"last":"twice"}',encoding="utf-8")
        ours=(store.REVIEWS/"twice"/"review.json").read_bytes()
        theirs=(home/"Reviews"/"twice"/"review.json").read_bytes()
        with patch.object(store,"APP",home):
            assert store.bring_earlier_work()==0
            moved=listing(home,files)
            assert store.bring_earlier_work()==0 and listing(home,files)==moved
        assert len(list((store.REVIEWS/"earlier").glob("*.png")))==7 and store.get_review("earlier")[0]["Title"]=="Renamed earlier"
        # A name already taken in the new place is left on both sides, a folder and a file alike, and so is a write in progress.
        assert sorted(p.name for p in (home/"Reviews").iterdir())==[".pending-half","twice"]
        assert (store.REVIEWS/"twice"/"review.json").read_bytes()==ours and (home/"Reviews"/"twice"/"review.json").read_bytes()==theirs
        assert (store.DATA/"desktop-state.json").read_text(encoding="utf-8")=='{"last":"twice"}'
        assert [p.name for p in (home/"StudioData").iterdir()]==["desktop-state.json"]
        assert sorted(p.name for p in store.REVIEWS.iterdir())==["earlier","twice"]
        assert (store.EXPORTS/"Review - earlier"/"Change request.txt").read_text(encoding="utf-8")=="Earlier"
        assert not (home/"Exports").exists()
        # A MarkIt whose notes cannot move yet, because another program has one of them open, waits with them, whole.
        earlier("held","Held back")
        with patch.object(store,"APP",home):
            with open(home/"StudioData"/"held"/"draft.json","rb"):
                assert store.bring_earlier_work()==2
                assert not (store.REVIEWS/"held").exists() and not (store.DATA/"held").exists()
                assert (home/"Reviews"/"held"/"review.json").is_file() and (home/"StudioData"/"held"/"draft.json").is_file()
            assert store.bring_earlier_work()==0
        assert store.get_review("held")[0]["Title"]=="Held back" and not (home/"Reviews"/"held").exists()
        # Notes copied to the new place by hand, and not moved, keep their MarkIt waiting, and counted, until it is copied too.
        earlier("copied","Copied by hand")
        shutil.copytree(home/"StudioData"/"copied",store.DATA/"copied")
        with patch.object(store,"APP",home):
            assert store.bring_earlier_work()==1 and not (store.REVIEWS/"copied").exists()
            shutil.copytree(home/"Reviews"/"copied",store.REVIEWS/"copied")
            assert store.bring_earlier_work()==0
        assert store.get_review("copied")[0]["Title"]=="Copied by hand" and (home/"Reviews"/"copied"/"review.json").is_file()
        # Told to save in the program's own folder, MarkIt moves nothing.
        moved=listing(files)
        with patch.object(store,"APP",files):
            assert store.bring_earlier_work()==0
        assert listing(files)==moved
        # The editor does the move before it reads the library, so a MarkIt made earlier is in it from the start.
        earlier("later")
        seen,said=[],[]
        def window(root):
            root.withdraw()
            seen.append(sorted(p.name for p in store.REVIEWS.iterdir()))
            root.after(350,root.destroy)  # long enough for a warning to have come, had there been one
        def warned(title,message,parent):
            said.append(message)
            parent.destroy()
        with patch.object(store,"APP",home),patch.object(store,"FILES",files),patch.object(desktop,"Desktop",window), \
             patch.object(desktop.messagebox,"showwarning",warned):
            desktop.main()
            assert seen==[["copied","earlier","held","later","twice"]] and not said
            # What could not be moved is reported as MarkIt opens, with both folders named.
            earlier("stuck","Stuck")
            with open(home/"StudioData"/"stuck"/"draft.json","rb"):
                desktop.main()
            assert len(said)==1 and str(home) in said[0] and str(files) in said[0]
            assert (home/"Reviews"/"stuck").exists() and not (store.REVIEWS/"stuck").exists() and len(seen)==2
        # Started a second time while it is open, MarkIt moves nothing: the open one is using the folders.
        kernel=ctypes.WinDLL("kernel32",use_last_error=True)
        kernel.CreateMutexW.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_wchar_p]
        kernel.CreateMutexW.restype=ctypes.c_void_p
        kernel.CloseHandle.argtypes=[ctypes.c_void_p]
        key=hashlib.sha256(str(home).casefold().encode()).hexdigest()[:16]
        open_already=kernel.CreateMutexW(None,False,"Local\\DraftmarkStudioDesktop-"+key)
        try:
            moved=listing(home,files)
            with patch.object(store,"APP",home),patch.object(desktop,"TITLE","No such MarkIt window"), \
                 patch.object(desktop,"Desktop",side_effect=AssertionError("a second window opened")), \
                 patch.object(desktop.time,"sleep"):
                desktop.main()
            assert listing(home,files)==moved and (home/"Reviews"/"stuck").exists()
        finally:
            kernel.CloseHandle(open_already)
        # The browser client's service does the move too, before it serves.
        served=[]
        class Service:
            def __init__(self,*args):
                pass
            def serve_forever(self):
                served.append(sorted(p.name for p in store.REVIEWS.iterdir()))
        with patch.object(store,"APP",home),patch.object(store,"ThreadingHTTPServer",Service),patch.object(store,"open_studio"):
            store.main()
        assert served==[["copied","earlier","held","later","stuck","twice"]] and store.get_review("stuck")[0]["Title"]=="Stuck"
        # The publisher's answer is taken only if its MarkIt is where the editor looks. One built before the move is not.
        assert store.published(str(store.REVIEWS/"later")+"\r\n")=="later"
        (store.REVIEWS/"half-written").mkdir()
        for name in ("written-by-an-old-publisher","half-written"):
            try:
                store.published(str(home/"Reviews"/name))
                raise AssertionError("views the editor cannot find should be reported")
            except ValueError as error:
                assert "Build.ps1" in str(error)
        # The prompt for agents gives the build step while the publisher is missing, and while it is older than its source.
        (home/"src").mkdir()
        (home/"src"/"Review.cs").write_text("// source",encoding="utf-8")
        with patch.object(store,"APP",home):
            assert not desktop.publisher_ready() and "Build it first" in desktop.agent_prompt()
            (home/"Draftmark.exe").write_bytes(b"")
            assert desktop.publisher_ready() and "Build it first" not in desktop.agent_prompt()
            os.utime(home/"src"/"Review.cs",(time.time()+60,time.time()+60))
            assert not desktop.publisher_ready() and "older than its source" in desktop.agent_prompt()
        # Where Windows cannot say where Documents is, the new place is not a full path, and nothing is moved to it.
        earlier("nowhere")
        here=os.getcwd()
        os.chdir(tmp)
        try:
            with patch.object(store,"APP",home),patch.object(store,"REVIEWS",Path("Productivity Tools","MarkIt","Reviews")):
                assert store.bring_earlier_work()==3  # this one, and the two whose names are taken only in the real new place
            assert (home/"Reviews"/"nowhere").exists() and not Path("Productivity Tools").exists()
        finally:
            os.chdir(here)
        # With MARKIT_FILES set, MarkIt is on trial: what was saved before stays beside the program, out of the trial's folder.
        os.environ["MARKIT_FILES"]=str(Path(tmp)/"trial")
        moved=listing(home,files)
        with patch.object(store,"APP",home):
            assert store.bring_earlier_work()==0
        assert listing(home,files)==moved and (home/"Reviews"/"nowhere").exists()
    print("PASS saved files: Documents\\Productivity Tools\\MarkIt, or where MARKIT_FILES says; earlier work moves there before the window opens, each MarkIt whole and nothing replaced, and not at all while MARKIT_FILES is set; what cannot move is reported; an old publisher is reported, and the prompt then asks for a new build")


if __name__=="__main__":
    with patch("webbrowser.open",side_effect=AssertionError("Unexpected browser launch")), \
         patch("socket.socket",side_effect=AssertionError("Unexpected network listener")):
        test()
        check_first_run()
        check_first_run(writable=False)
        check_saved_files()
