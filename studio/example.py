"""The example MarkIt shows the first time it is opened: a drawn bracket with a few changes marked on it."""
import datetime
import math
import shutil
import uuid

from PIL import Image, ImageDraw

from . import drawing
from . import server as store

SIZE = (1440, 1000)
EDGE = "#3D4A57"
TOP, SIDE, END, BORE = "#C9D6E2", "#8FA3B6", "#A9BBCB", "#3A4652"
# The bracket, in millimetres: a base plate with two holes, an upright along one edge and a rib between them.
LENGTH, DEPTH, HEIGHT, THICK = 150, 110, 110, 14
RIB = (70, 48, 62, 60)  # how far it runs along the base, its two faces across the depth, and its height
HOLES, RADIUS = ((112, 28), (112, 84)), 11


def iso(x, y, z, s=3.1):
    """Where a point of the bracket falls in the isometric picture."""
    return 700 + (x - y) * math.cos(math.radians(30)) * s, 430 + (x + y) * math.sin(math.radians(30)) * s - z * s


def backdrop(k=1):
    height = SIZE[1] * k
    column = Image.new("RGB", (1, height))
    column.putdata([tuple(round(a + (b - a) * y / (height - 1)) for a, b in zip((236, 240, 244), (198, 206, 215), strict=True))
                    for y in range(height)])
    return column.resize((SIZE[0] * k, height))


def isometric():
    k = 2  # drawn at twice the size and reduced, which smooths the edges
    image = backdrop(k)
    draw = ImageDraw.Draw(image)

    def face(corners, shade):
        draw.polygon([(k * x, k * y) for x, y in (iso(*c) for c in corners)], fill=shade, outline=EDGE, width=k)

    def block(x0, y0, z0, x1, y1, z1):
        face([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], TOP)
        face([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], SIDE)
        face([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], END)
    block(0, 0, 0, LENGTH, DEPTH, THICK)
    block(0, 0, THICK, THICK, DEPTH, HEIGHT)
    block(THICK, RIB[1], THICK, RIB[0], RIB[2], RIB[3])
    for x, y in HOLES:
        face([(x + RADIUS * math.cos(a / 24 * math.tau), y + RADIUS * math.sin(a / 24 * math.tau), THICK)
              for a in range(24)], BORE)
    return image.resize(SIZE, Image.Resampling.LANCZOS)


def front():
    """The bracket seen along its depth: four pixels to the millimetre, the base along the bottom."""
    image = backdrop()
    draw = ImageDraw.Draw(image)

    def box(x0, z0, x1, z1, shade):
        draw.rectangle((420 + 4 * x0, 760 - 4 * z1, 420 + 4 * x1, 760 - 4 * z0), fill=shade, outline=EDGE, width=4)
    box(0, 0, LENGTH, THICK, END)
    box(0, THICK, THICK, HEIGHT, END)  # the upright stands on the plate, as in the isometric view
    box(THICK, THICK, RIB[0], RIB[3], SIDE)
    return image


def top():
    image = backdrop()
    draw = ImageDraw.Draw(image)

    def box(x0, y0, x1, y1, shade):
        draw.rectangle((420 + 4 * x0, 280 + 4 * y0, 420 + 4 * x1, 280 + 4 * y1), fill=shade, outline=EDGE, width=4)
    box(0, 0, LENGTH, DEPTH, TOP)
    box(0, 0, THICK, DEPTH, SIDE)
    box(THICK, RIB[1], RIB[0], RIB[2], SIDE)
    for x, y in HOLES:
        draw.ellipse((420 + 4 * (x - RADIUS), 280 + 4 * (y - RADIUS), 420 + 4 * (x + RADIUS), 280 + 4 * (y + RADIUS)),
                     fill=BORE, outline=EDGE, width=4)
    return image


def mark(number, kind, text, *points):
    return {"Kind": kind, "Color": drawing.COLORS[(number - 1) % len(drawing.COLORS)], "Number": number,
            "Width": min(SIZE) / 200, "Text": text, "Points": [[round(x), round(y)] for x, y in points]}


def write():
    """Add the example to the library as a MarkIt of its own, the way a new MarkIt is added. Returns its id."""
    hole, edge = iso(*HOLES[1], THICK), iso(LENGTH, DEPTH / 2, THICK)
    views = (
        ("Isometric", isometric(), [
            mark(1, "Highlight", "Move this hole 8 mm away from the upright.", (hole[0] - 70, hole[1] - 50), (hole[0] + 70, hole[1] + 50)),
            mark(2, "Arrow", "Add a 2 mm chamfer along this top edge.", (edge[0] + 190, edge[1] - 150), (edge[0] + 12, edge[1] - 8)),
            mark(3, "Pin", "Thicken this rib to 18 mm.", iso(42, RIB[2], 38))]),
        ("Front", front(), [
            mark(4, "Box", "Round this corner to a 6 mm radius.", (392, 292), (456, 356))]),
        ("Top", top(), []),
    )
    now = datetime.datetime.now(datetime.timezone.utc)
    rid = now.strftime("%Y%m%d-%H%M%S-%f") + "-" + uuid.uuid4().hex[:8]
    stage = store.REVIEWS / (".pending-" + rid)
    stage.mkdir(parents=True)
    try:
        sheets = []
        for name, picture, marks in views:
            filename = uuid.uuid4().hex + ".png"
            picture.save(stage / filename)
            sheets.append({"Image": filename, "Name": name, "Marks": marks, "Source": "MarkIt example"})
        # "Example" is what tells the editor to keep new content out of it.
        store.atomic(stage / "review.json", {"Format": 1, "Id": rid, "Title": "Example · sample bracket",
                                             "Source": "MarkIt example", "Created": now.isoformat(),
                                             "Instructions": "Keep the outer size as drawn.",
                                             "NextNumber": 5, "Views": sheets, "Example": True})
        stage.rename(store.REVIEWS / rid)
    finally:
        if stage.exists():  # a write that failed part way leaves nothing behind
            shutil.rmtree(stage, ignore_errors=True)
    return rid
