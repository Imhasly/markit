"""Exercise the shipped browser client and the local HTTP API in an isolated review library."""
import base64
import tempfile
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time

from urllib.request import urlopen
from zipfile import ZipFile

from PIL import Image
from websockets.sync.client import connect

from sample_review import write_review

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from studio import server

run = Path(tempfile.mkdtemp(prefix="markit-studio-test-"))
server.REVIEWS = run / "Reviews"
server.DATA = run / "StudioData"
server.EXPORTS = run / "Exports"
path = server.REVIEWS / "test-plate" / "review.json"
doc = write_review(path.parent)
http = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
threading.Thread(target=http.serve_forever, daemon=True).start()
origin = "http://127.0.0.1:" + str(http.server_port)
profile = run / "browser-profile"
edge = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft/Edge/Application/msedge.exe"
browser = subprocess.Popen([str(edge), "--headless=new", "--disable-background-networking", "--no-first-run",
                            "--user-data-dir=" + str(profile.resolve()), "--remote-debugging-port=0",
                            "--window-size=1390,850", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for _ in range(120):
        if (profile / "DevToolsActivePort").exists():
            break
        if browser.poll() is not None:
            raise RuntimeError("Headless browser did not start.")
        time.sleep(.15)
    port = (profile / "DevToolsActivePort").read_text().splitlines()[0]
    page = next(t for t in json.load(urlopen("http://127.0.0.1:" + port + "/json/list")) if t["type"] == "page")
    ws = connect(page["webSocketDebuggerUrl"], max_size=25_000_000, proxy=None)
    seq = 0
    def cdp(method, **params):
        global seq
        seq += 1
        ws.send(json.dumps(dict(id=seq, method=method, params=params)))
        for text in ws:
            message = json.loads(text)
            if message.get("id") == seq:
                if "error" in message:
                    raise RuntimeError(message["error"])
                return message["result"]
    def js(expression):
        r = cdp("Runtime.evaluate", expression=expression, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in r:
            raise RuntimeError(r["exceptionDetails"])
        return r.get("result", {}).get("value")
    def wait(expression):
        for _ in range(100):
            if js("Boolean("+expression+")"):
                return
            time.sleep(.07)
        raise AssertionError(expression)
    def ok(condition, name):
        if not condition: raise AssertionError(name)
        print("PASS", name, flush=True)
    def coord(x, y):
        return js("(()=>{let b=canvas.getBoundingClientRect();return [b.x+frame.x+"+str(x)+"*frame.s,b.y+frame.y+"+str(y)+"*frame.s]})()")
    def mouse(event, p, pressed=False):
        cdp("Input.dispatchMouseEvent",type=event,x=p[0],y=p[1],button="left" if pressed or event=="mouseReleased" else "none",buttons=1 if pressed else 0,clickCount=1)
    def drag(a,b):
        mouse("mousePressed", coord(*a), True); mouse("mouseMoved",coord(*b),True); mouse("mouseReleased",coord(*b))
    cdp("Page.enable")
    cdp("Page.navigate",url=origin+"/?review="+doc["Id"])
    wait("typeof photo!=='undefined' && photo && frame")
    ok(js("document.querySelectorAll('#views button').length")==7,"seven CAD views loaded")
    js("document.querySelector('[data-tool=Highlight]').click()")
    drag((678,530),(790,682))
    wait("document.querySelector('#dialog-input')!==null")
    js("document.querySelector('#dialog-input').value='Increase the mounting hole to Ø6 mm.';document.querySelector('#modal .primary').click()")
    wait("view.Marks.length===1")
    js("document.querySelector('[data-tool=Arrow]').click()")
    drag((1085,149),(932,149))
    wait("view.Marks.length===2")
    js("document.querySelector('.row-tools button').click()")
    wait("document.querySelector('#modal').open && document.querySelector('#dialog-input')")
    js("document.querySelector('#dialog-input').value='Increase the radius on this corner.';document.querySelector('#modal .primary').click()")
    wait("view.Marks[1].Text.startsWith('Increase')")
    ok(js("view.Marks[0].Color!==view.Marks[1].Color && document.querySelectorAll('.change .badge').length===2"),"automatic colors and matching ID badges")
    js("document.querySelector('.change').click()")
    ok(js("selected.Number===1 && tool==='Select' && document.querySelector('#ink-label').textContent==='Change 1 color'"),"click note selects matching highlight")
    center=js("(()=>{let t=positions.get(view.Marks[1]);return [t.x+t.d/2,t.y+t.d/2]})()")
    mouse("mousePressed",coord(*center),True);mouse("mouseReleased",coord(*center))
    ok(js("selected.Number===2 && document.querySelector('.change.selected').dataset.number==='2'"),"click numbered canvas badge selects its note")
    js("document.querySelector('#ink').click()");wait("!document.querySelector('#menu').hidden")
    js("document.querySelector('#menu button').click()")
    wait("view.Marks[0].Color===view.Marks[1].Color")
    ok(js("view.Marks[0].Number!==view.Marks[1].Number"),"same-color callouts remain distinct")
    js("document.querySelector('#undo').click()");wait("view.Marks[0].Color!==view.Marks[1].Color")
    js("document.querySelector('#redo').click()");wait("view.Marks[0].Color===view.Marks[1].Color")
    js("document.querySelector('#undo').click()");wait("view.Marks[0].Color!==view.Marks[1].Color")
    ok(True,"undo and redo recoloring")
    js("document.querySelectorAll('#views button')[1].click()");wait("view.Name==='Front' && photo")
    ok(js("view.Marks.length===0"),"marks belong to their angle")
    js("document.querySelector('[data-tool=Pin]').click()")
    p=coord(700,500);mouse("mousePressed",p,True);mouse("mouseReleased",p)
    wait("document.querySelector('#modal').open")
    js("document.querySelector('#dialog-input').value='Check clearance.';document.querySelector('#modal .primary').click()")
    wait("view.Marks.length===1")
    ok(js("view.Marks[0].Number===3"),"numbering is unique across views")
    js("document.querySelectorAll('#views button')[0].click()");wait("view.Name==='Isometric' && photo")
    js("document.querySelector('#brief').value='Keep the outer mounting envelope.';document.querySelector('#brief').dispatchEvent(new Event('input'));")
    js("flush()")
    js("window.beforeTestReload=true")
    cdp("Page.reload",ignoreCache=True)
    wait("!window.beforeTestReload && typeof view!=='undefined' && view && photo && frame")
    ok(js("view.Marks.length===2 && review.Views[1].Marks.length===1 && review.Instructions==='Keep the outer mounting envelope.'"),"durable notes and markup after restart")
    js("document.querySelector('.change').click()")
    screenshot=cdp("Page.captureScreenshot",format="png")
    (run / "Studio preview.png").write_bytes(base64.b64decode(screenshot["data"]))
    js("document.querySelector('#export').click()")
    wait("document.querySelector('#modal a[download]')!==null")
    packet=next(server.EXPORTS.glob("*/Complete review.zip"))
    with ZipFile(packet) as z:
        ok(len(z.namelist())==8,"single packet contains all seven images and the written brief")
        brief=z.read("Change request.txt").decode("utf-8-sig")
        ok("#1 Highlight" in brief and "#2 Arrow" in brief and "#3 Pin" in brief and "Ø6 mm" in brief and "Keep the outer" in brief,"export preserves numbered change descriptions")
        with Image.open(io.BytesIO(z.read("01 - Isometric.png"))) as im:
            pixels=im.convert("RGB")
            for color in [(180,69,50),(23,108,157)]:
                ok(color in set(pixels.crop((0,0,pixels.width,1100)).getdata()) and color in set(pixels.crop((0,1110,pixels.width,pixels.height)).getdata()),"same badge color in exported drawing and legend "+str(color))
    js("document.querySelector('#modal .quiet').click()");wait("!document.querySelector('#modal').open")
    ok(js("(()=>{const a=view.Marks[0],b={...a,Number:99},p=layout(ctx,[a,b],1440,1000,25);return !intersects(p.get(a),p.get(b))&&p.get(b).displaced})()"),"overlapping labels separate with a leader line")
    def publish_test_revision(rid):
        temp=server.REVIEWS/(".pending-"+rid);shutil.copytree(path.parent,temp)
        item=json.loads((temp/"review.json").read_text());item.update(Id=rid,Title=rid,Instructions="",NextNumber=1)
        for v in item["Views"]:v["Marks"]=[]
        (temp/"review.json").write_text(json.dumps(item));temp.rename(server.REVIEWS/rid)
    publish_test_revision("test-revision-a")
    wait("pending==='test-revision-a'")
    ok(js("review.Id")==doc["Id"],"incoming CAD keeps annotated work on screen")
    js("document.querySelector('#delivery').click()");wait("review.Id==='test-revision-a' && photo")
    publish_test_revision("test-revision-b");wait("review.Id==='test-revision-b' && photo")
    ok(True,"idle editor automatically receives the next batch")
    js("""window.testFrame=document.createElement('canvas');testFrame.width=400;testFrame.height=300;
         navigator.mediaDevices.getDisplayMedia=async()=>{const stream=testFrame.captureStream(20);window.testPaint=setInterval(()=>{
         let g=testFrame.getContext('2d');g.fillStyle='#b44532';g.fillRect(0,0,400,300);},45);return stream};
         document.querySelector('#snip').click()""")
    wait("document.querySelector('#modal canvas')!==null")
    bounds=js("(()=>{const b=document.querySelector('#modal canvas').getBoundingClientRect();return [b.x,b.y,b.width,b.height]})()")
    x,y,w,h=bounds
    mouse("mousePressed",(x+w*.15,y+h*.2),True);mouse("mouseMoved",(x+w*.65,y+h*.7),True);mouse("mouseReleased",(x+w*.65,y+h*.7))
    js("clearInterval(testPaint);document.querySelector('#snip-name').value='Detail crop';document.querySelector('#modal .primary').click()")
    wait("view.Name==='Detail crop' && photo")
    ok(js("Math.abs(photo.naturalWidth-200)<2 && Math.abs(photo.naturalHeight-150)<2"),"capture crop stores the selected image area")
    print("QA_OUTPUT="+str(run.resolve()),flush=True)
    ws.close()
finally:
    browser.terminate()
    http.shutdown()
