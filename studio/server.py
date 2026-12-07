"""Local desktop review service. The native publisher supplies the CAD snapshots."""
import base64
import ctypes
import hashlib
import io
import json
import mimetypes
import os
from pathlib import Path
import re
import secrets
import struct
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import webbrowser
import zipfile
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit
from urllib.request import urlopen

from PIL import Image

APP = Path(__file__).resolve().parents[1]
STATIC = APP / "studio"


def saved_files():
    """Where MarkIt keeps what it saves for you: Documents\\Productivity Tools\\MarkIt, wherever Windows has put
    Documents, with the other Productivity Tools' files and not in the folder the program is in. The publisher
    works the same folder out for itself (Library.Files in src/Review.cs). The environment variable MARKIT_FILES
    gives both of them another folder, with its full path, for trying MarkIt out away from your own MarkIts."""
    if os.environ.get("MARKIT_FILES"):
        return Path(os.environ["MARKIT_FILES"])
    documents = ctypes.create_unicode_buffer(260)
    ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, documents)  # 5: the Documents folder
    return Path(documents.value, "Productivity Tools", "MarkIt")


FILES = saved_files()
REVIEWS = FILES / "Reviews"
DATA = FILES / "StudioData"
EXPORTS = FILES / "Exports"
PORT = 48761
ORIGIN = f"http://127.0.0.1:{PORT}"
TOKEN = secrets.token_urlsafe(32)
LOCK = threading.RLock()
PACKETS = {}
ID_RE = re.compile(r"[\w-]{1,100}")
IMAGE_RE = re.compile(r"[0-9a-f]{32}\.png")
KINDS = {"Pin", "Highlight", "Arrow", "Text", "Pen", "Box", "Ellipse"}


def ident(value):
    if not isinstance(value, str) or not ID_RE.fullmatch(value):
        raise ValueError("Invalid review identifier.")
    return value


def safe_name(value):
    clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", str(value)).strip(" .")[:72]
    return clean or "Review"


def atomic(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, suffix=".tmp") as f:
        tmp = Path(f.name)
        f.write(json.dumps(value, ensure_ascii=False).encode("utf-8"))
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def get_review(rid):
    ident(rid)
    base = (source_folder(rid) / "review.json").read_bytes()
    review = json.loads(base.decode("utf-8-sig"))
    draft = DATA / rid / "draft.json"
    raw = draft.read_bytes() if draft.exists() else b""
    if raw:
        edits = json.loads(raw)
        by_image = {v["Image"]: v for v in review["Views"]}
        for view in edits["Views"]:
            by_image[view["Image"]] = view
        review.update(edits)
        gone = set(edits.get("Removed", ()))
        review["Views"] = [v for v in by_image.values() if v["Image"] not in gone]
    review["NextNumber"] = max(review.get("NextNumber", 1), 1 + max(
        (m["Number"] for v in review["Views"] for m in v["Marks"]), default=0))
    return review, hashlib.sha256(base + raw).hexdigest()


class Conflict(Exception):
    pass


def source_folder(rid):
    # Examples ship with Studio and are independent of the native CAD delivery queue.
    return (STATIC / "examples" if rid.startswith("example-") else REVIEWS) / ident(rid)


def moves(item, folder):
    """Whether item went into folder. Within one drive a move happens whole or not at all, and it replaces nothing."""
    try:
        folder.mkdir(parents=True, exist_ok=True)
        item.rename(folder / item.name)
        return True
    except OSError:
        return False


def bring_earlier_work():
    """MarkIt used to save in its own folder. What is still there moves to where it saves now. Returns how many
    items could not move, because they are on another drive or open in another program. Those stay where they
    are, whole, and are tried again the next time MarkIt starts. With MARKIT_FILES set nothing is moved: that
    folder is for trying MarkIt out, and what you have saved stays out of it."""
    left = 0
    if os.environ.get("MARKIT_FILES"):
        return left
    # StudioData goes first. A MarkIt keeps its notes and the views added to it there, under its own name, and must
    # not arrive without them: while they wait in the old place, it waits with them.
    for name, new in (("StudioData", DATA), ("Reviews", REVIEWS), ("Exports", EXPORTS)):
        old = APP / name
        if old == new or not old.is_dir():
            continue
        try:
            for item in old.iterdir():
                # A name that starts with a dot is still being written. A name already taken there is left, not replaced.
                if item.name.startswith(".") or (new / item.name).exists():
                    continue
                waits = name == "Reviews" and (APP / "StudioData" / item.name).exists()
                # Nothing moves to a folder Windows could not name in full, which is what a missing Documents gives.
                if waits or not new.is_absolute() or not moves(item, new):
                    left += 1
            old.rmdir()  # it goes only once it is empty
        except OSError:
            pass
    return left


def published(output):
    """The id of the MarkIt the publisher has just written, from the folder it prints."""
    rid = ident(Path(output.strip()).name)
    if not (REVIEWS / rid / "review.json").is_file():
        # A Draftmark.exe built before MarkIt's files moved to Documents still writes beside itself.
        raise ValueError("MarkIt's publisher, Draftmark.exe, saved these views where the editor does not look. "
                         "It was built from an earlier version of MarkIt: build it again with Build.ps1, in MarkIt's folder.")
    return rid


def checked(q):
    review, version = get_review(q["id"])
    if version != q["version"]:
        raise Conflict("Another window saved this review. Reload it from Library before editing further.")
    return review


def save_review(review):
    rid = review["Id"]
    # The delivered review.json is never rewritten: a rename or a removed view lives in the draft too.
    keys = ("Views", "Instructions", "NextNumber", "Title", "Removed")
    atomic(DATA / rid / "draft.json", {k: review[k] for k in keys if k in review})
    return get_review(rid)[1]


def image_path(rid, filename):
    ident(rid)
    if not IMAGE_RE.fullmatch(filename):
        raise ValueError("Invalid view image.")
    candidate = DATA / rid / filename
    return candidate if candidate.is_file() else source_folder(rid) / filename


def get_image(data):
    raw = base64.b64decode(data, validate=True)
    with Image.open(io.BytesIO(raw)) as img:
        if img.width * img.height > 60_000_000:
            raise ValueError("Crop the image below 60 megapixels.")
        out = Image.new("RGB", img.size, "white")
        rgba = img.convert("RGBA")
        out.paste(rgba, mask=rgba.getchannel("A"))
        return out


def accept_marks(marks):
    for m in marks:
        if (m["Kind"] not in KINDS or not re.fullmatch(r"#[0-9a-fA-F]{6}", m["Color"])
                or not isinstance(m["Number"], int) or m["Number"] < 1 or not m["Points"]):
            raise ValueError("Invalid annotation.")
        if len(m["Points"]) > 200_000 or not 0 < float(m["Width"]) < 100_000:
            raise ValueError("Invalid stroke.")
        for p in m["Points"]:
            if len(p) != 2 or any(not isinstance(n, (int, float)) or not 0 <= n <= 100_000 for n in p):
                raise ValueError("Invalid mark coordinates.")
    return marks


def import_cad(q):
    title = str(q.get("title") or "").strip()
    args = [str(APP / "Draftmark.exe"), "--publish"]
    if title:
        args += ["--title", title]
    if q.get("url"):
        url = str(q["url"])
        if not url.startswith("https://cad.onshape.com/documents/"):
            raise ValueError("Paste a full tab URL from cad.onshape.com.")
        args.append(url)
    else:
        files = q["files"]
        if not files or len(files) > 60:
            raise ValueError("Choose one STL or up to 60 images.")
        target = DATA / "Inputs" / uuid.uuid4().hex
        target.mkdir(parents=True)
        for index, item in enumerate(files):
            name = safe_name(item["name"])
            if Path(name).suffix.lower() not in {".stl", ".png", ".jpeg", ".jpg", ".bmp", ".tif", ".tiff"}:
                raise ValueError("Choose STL, PNG, JPEG, BMP or TIFF.")
            directory = target / str(index)
            directory.mkdir()
            path = directory / name
            path.write_bytes(base64.b64decode(item["data"], validate=True))
            args.append(str(path))
    run = subprocess.run(args, cwd=APP, capture_output=True, text=True, timeout=700,
                         creationflags=subprocess.CREATE_NO_WINDOW)
    if run.returncode:
        raise ValueError(run.stderr.strip() or "CAD import failed.")
    return {"id": published(run.stdout)}


def make_packet(q):
    with LOCK:
        review = checked(q)
    if len(q["images"]) != len(review["Views"]):
        raise ValueError("The export is missing a view.")
    images = (base64.b64decode(encoded, validate=True) for encoded in q["images"])
    return write_packet(review, images, q["brief"])


def sheet_name(index, view):
    return f"{index:02d} - {safe_name(view['Name'])}.png"


def write_packet(review, images, brief):
    EXPORTS.mkdir(parents=True, exist_ok=True)
    token = uuid.uuid4().hex
    folder = EXPORTS / ("Review - " + safe_name(review["Title"]) + " " + time.strftime("%Y-%m-%d %H-%M-%S") + " " + token[:5])
    with tempfile.TemporaryDirectory(dir=EXPORTS) as temp:
        stage = Path(temp) / "packet"
        stage.mkdir()
        files = []
        for i, (view, raw) in enumerate(zip(review["Views"], images, strict=True), start=1):
            name = sheet_name(i, view)
            if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
                raise ValueError("A view could not be rendered.")
            (stage / name).write_bytes(raw)
            files.append(name)
        (stage / "Change request.txt").write_text(brief, encoding="utf-8-sig")
        files.append("Change request.txt")
        with zipfile.ZipFile(stage / "Complete review.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
            for name in files:
                archive.write(stage / name, name)
        stage.rename(folder)
    PACKETS[token] = (folder, files)
    return {"token": token, "path": str(folder), "count": len(files) - 1}


def set_clipboard(blocks):
    """Replace the clipboard with (format, bytes) blocks, the most descriptive format first."""
    from ctypes import wintypes
    user, kernel = ctypes.windll.user32, ctypes.windll.kernel32
    kernel.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    kernel.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel.GlobalLock.restype = ctypes.c_void_p
    kernel.GlobalUnlock.argtypes = kernel.GlobalFree.argtypes = [wintypes.HGLOBAL]
    user.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    user.SetClipboardData.restype = wintypes.HANDLE
    user.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
                                     ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND,
                                     wintypes.HMENU, wintypes.HINSTANCE, ctypes.c_void_p]
    user.CreateWindowExW.restype = wintypes.HWND
    user.OpenClipboard.argtypes = user.DestroyWindow.argtypes = [wintypes.HWND]
    window = user.CreateWindowExW(0, "STATIC", "MarkIt clipboard", 0, 0, 0, 0, 0, -3, None, None, None)
    if not window:
        raise OSError("Windows could not open the clipboard.")
    try:
        for _ in range(6):  # another program may hold the clipboard for a moment
            if user.OpenClipboard(window):
                break
            time.sleep(.04)
        else:
            raise OSError("The clipboard is busy. Try again.")
        try:
            if not user.EmptyClipboard():
                raise OSError("Windows could not clear the clipboard.")
            for fmt, payload in blocks:
                handle = kernel.GlobalAlloc(2, len(payload))
                ptr = kernel.GlobalLock(handle) if handle else None
                if not ptr:
                    kernel.GlobalFree(handle)
                    raise OSError("Could not allocate clipboard memory.")
                ctypes.memmove(ptr, payload, len(payload))
                kernel.GlobalUnlock(handle)
                if not user.SetClipboardData(fmt, handle):  # Windows owns the block only once this succeeds
                    kernel.GlobalFree(handle)
                    raise OSError("Windows could not copy to the clipboard.")
        finally:
            user.CloseClipboard()
    finally:
        user.DestroyWindow(window)


def copy_files(files):
    # CF_HDROP is the native clipboard format used when copying files in Explorer.
    payload = struct.pack("<IiiII", 20, 0, 0, 0, 1) + ("\0".join(map(str, files)) + "\0\0").encode("utf-16-le")
    set_clipboard([(15, payload)])


def copy_image(png):
    """Put a picture on the clipboard: the PNG itself for apps that take it, and a plain bitmap for the rest."""
    user = ctypes.windll.user32
    user.RegisterClipboardFormatW.argtypes = [ctypes.c_wchar_p]
    bitmap = io.BytesIO()
    with Image.open(io.BytesIO(png)) as image:
        image.convert("RGB").save(bitmap, "BMP")
    # CF_DIB is a .bmp without its 14-byte file header.
    set_clipboard([(user.RegisterClipboardFormatW("PNG"), png), (8, bitmap.getvalue()[14:])])


def copy_text(text):
    set_clipboard([(13, (text.replace("\r\n", "\n").replace("\n", "\r\n") + "\0").encode("utf-16-le"))])


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_data(self, body, content_type, status=200, attachment=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        if attachment:
            self.send_header("Content-Disposition", f'attachment; filename="{attachment}"')
        self.end_headers()
        self.wfile.write(body)

    def reply(self, obj, status=200):
        self.send_data(json.dumps(obj).encode(), "application/json", status)

    def allowed(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def do_GET(self):
        if not self.allowed():
            return self.reply({"error": "Local connections only."}, 403)
        path = unquote(urlsplit(self.path).path)
        try:
            if path == "/api/library":
                result = []
                manifests = sorted(REVIEWS.glob("*/review.json"), reverse=True) + list((STATIC / "examples").glob("*/review.json"))
                for manifest in manifests:
                    if manifest.parent.name.startswith("."):
                        continue
                    r = json.loads(manifest.read_text(encoding="utf-8-sig"))
                    result.append({"id": r["Id"], "title": r["Title"], "created": r["Created"]})
                return self.reply({"app": "MarkIt", "token": TOKEN, "reviews": result})
            if path.startswith("/api/review/"):
                with LOCK:
                    r, version = get_review(path.split("/")[-1])
                return self.reply({"review": r, "version": version})
            if path.startswith("/image/"):
                _, _, rid, image = path.split("/")
                return self.send_data(image_path(rid, image).read_bytes(), "image/png")
            if path.startswith("/packet/"):
                folder, _ = PACKETS[path.split("/")[-1]]
                return self.send_data((folder / "Complete review.zip").read_bytes(), "application/zip", attachment="MarkIt review.zip")
            if path == "/Draftmark.ico":
                return self.send_data((APP / "src" / "Draftmark.ico").read_bytes(), "image/x-icon")
            name = {"/": "index.html", "/studio.css": "studio.css", "/studio.js": "studio.js"}.get(path)
            if name:
                return self.send_data((STATIC / name).read_bytes(), mimetypes.guess_type(name)[0] + "; charset=utf-8")
            self.reply({"error": "Not found."}, 404)
        except (KeyError, OSError, ValueError):
            self.reply({"error": "Review or file unavailable."}, 404)

    def do_POST(self):
        origin = f"http://127.0.0.1:{self.server.server_port}"
        if not self.allowed() or self.headers.get("Origin") != origin or not secrets.compare_digest(self.headers.get("X-Draftmark", ""), TOKEN):
            return self.reply({"error": "Reopen the local MarkIt window."}, 403)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 180_000_000:
                return self.reply({"error": "This capture exceeds the 180 MB handoff limit."}, 413)
            q = json.loads(self.rfile.read(length))
            if self.path == "/api/import":
                return self.reply(import_cad(q))
            if self.path == "/api/export":
                return self.reply(make_packet(q))
            if self.path in ("/api/copy", "/api/folder"):
                folder, files = PACKETS[q["token"]]
                if self.path.endswith("copy"):
                    copy_files([folder / f for f in files])
                else:
                    os.startfile(folder)
                return self.reply({"ok": True})
            with LOCK:
                r = checked(q)
                if self.path == "/api/save":
                    views = {v["Image"]: v for v in r["Views"]}
                    for v in q["views"]:
                        dest = views[v["Image"]]
                        dest.update(Name=str(v["Name"])[:140], Marks=accept_marks(v["Marks"]))
                    r.update(Instructions=str(q["instructions"]), NextNumber=max(int(q["next"]), r["NextNumber"]))
                elif self.path == "/api/add":
                    name = uuid.uuid4().hex + ".png"
                    path = DATA / r["Id"] / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with get_image(q["data"]) as image:
                        image.save(path)
                    r["Views"].append({"Name": str(q["name"])[:140], "Image": name, "Marks": [], "Source": str(q["source"])[:260]})
                else:
                    return self.reply({"error": "Not found."}, 404)
                version = save_review(r)
                return self.reply({"version": version})
        except Conflict as e:
            self.reply({"error": str(e)}, HTTPStatus.CONFLICT)
        except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as e:
            self.reply({"error": str(e)}, 400)


def open_studio():
    edge = Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe"
    if edge.is_file():
        subprocess.Popen([str(edge), "--app=" + ORIGIN, "--window-size=1400,880"])
    else:
        webbrowser.open(ORIGIN)


def main():
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        try:
            with urlopen(ORIGIN + "/api/library", timeout=2) as response:
                is_studio = json.load(response).get("app") in ("MarkIt", "Draftmark Studio")
        except (OSError, ValueError):
            is_studio = False
        if not is_studio:
            raise RuntimeError(f"Port {PORT} is occupied by another app.")
        if "--serve" not in sys.argv:
            open_studio()
        return
    bring_earlier_work()
    if "--serve" not in sys.argv:
        open_studio()
    server.serve_forever()


if __name__ == "__main__":
    main()
