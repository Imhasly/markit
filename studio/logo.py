"""The MarkIt icon: a snip frame of three green corner brackets whose fourth corner is an amber badge with a 1.

Run as a script to write src/Draftmark.ico, each frame drawn for its own size."""
from itertools import pairwise
from pathlib import Path

from PIL import Image, ImageDraw

ICO = Path(__file__).resolve().parents[1] / "src" / "Draftmark.ico"
SIZES = (16, 20, 24, 30, 32, 40, 48, 64, 128, 256)
DISC, GREEN, AMBER = (0x10, 0x12, 0x16, 255), (0x6F, 0xD9, 0xA6, 255), (0xFF, 0xA6, 0x30, 255)
CLEAR = (0, 0, 0, 0)

# In units of the icon's width, its centre at (0.5, 0.5).
STROKE = 0.10
REACH, ARM = 0.245, 0.17  # from the centre to each bracket's corner, and the length of a bracket's arms
ONE, ONE_STROKE = 0.13, 0.08  # the height and stroke of the 1
MARGIN = 0.08  # around the mark alone, as a share of its size
OPEN = 10  # the smallest badge, in pixels across, whose 1 stays open; a smaller badge is plain
FIT = 64  # below this many pixels the brackets are fitted to whole pixels, which keeps them sharp
SMOOTH = 16  # drawn this many times larger and reduced, which smooths the edges


def shapes(lo, hi, stroke, arm=ARM):
    """The three brackets, the badge and the 1, for bracket corners at lo and hi."""
    brackets = (((lo[0] + arm, lo[1]), (lo[0], lo[1]), (lo[0], lo[1] + arm)),
                ((lo[0] + arm, hi[1]), (lo[0], hi[1]), (lo[0], hi[1] - arm)),
                ((hi[0] - arm, hi[1]), (hi[0], hi[1]), (hi[0], hi[1] - arm)))
    # The badge fills the square the missing top-right bracket would span, its stroke included.
    badge = (hi[0] - arm / 2, lo[1] + arm / 2, (arm + stroke) / 2 + 0.005)
    # Two round-capped strokes as wide as each other, set a little right of the badge's centre to look centred.
    x, top = badge[0] + 0.10 * ONE, badge[1] - ONE / 2
    return brackets, badge, ((x - 0.40 * ONE, top + 0.30 * ONE), (x, top), (x, top + ONE))


def picture(size, disc):
    """The mark at size pixels, on its disc or on a clear square."""
    lo, hi = 0.5 - REACH, 0.5 + REACH
    if disc:
        side, left, top = 1, 0, 0
    else:
        _, badge, _ = shapes((lo, lo), (hi, hi), STROKE)
        extent = (lo - STROKE / 2, badge[1] - badge[2], badge[0] + badge[2], hi + STROKE / 2)
        side = max(extent[2] - extent[0], extent[3] - extent[1]) * (1 + 2 * MARGIN)
        left, top = (extent[0] + extent[2] - side) / 2, (extent[1] + extent[3] - side) / 2
    scale = size / side  # pixels to the unit
    stroke, arm = STROKE, ARM
    lo, hi = (lo, lo), (hi, hi)
    if size < FIT:  # each stroke a whole number of pixels wide, its edges and its arms' ends on pixel edges
        width = max(1, round(STROKE * scale))
        stroke = width / scale

        def fitted(v, origin):
            return (round((v - origin) * scale - width / 2) + width / 2) / scale + origin
        lo, hi = (fitted(lo[0], left), fitted(lo[1], top)), (fitted(hi[0], left), fitted(hi[1], top))
        # at least one whole pixel of dark between the arms that face each other, and between an arm and the badge
        arm = min(round(ARM * scale), (round(min(hi[0] - lo[0], hi[1] - lo[1]) * scale) - width - 1) // 2) / scale
    brackets, badge, numeral = shapes(lo, hi, stroke, arm)
    n = size * SMOOTH
    unit = n / side
    image = Image.new("RGBA", (n, n), CLEAR)
    draw = ImageDraw.Draw(image)

    def at(x, y):
        return (x - left) * unit, (y - top) * unit

    def line(points, width, fill):
        r = width * unit / 2
        points = [at(x, y) for x, y in points]
        for (ax, ay), (bx, by) in pairwise(points):
            length = ((bx - ax) ** 2 + (by - ay) ** 2) ** .5
            nx, ny = -(by - ay) / length * r, (bx - ax) / length * r
            draw.polygon(((ax + nx, ay + ny), (bx + nx, by + ny), (bx - nx, by - ny), (ax - nx, ay - ny)), fill=fill)
        for x, y in points:
            draw.ellipse((x - r, y - r, x + r, y + r), fill=fill)
    if disc:
        draw.ellipse((0, 0, n - 1, n - 1), fill=DISC)
    for bracket in brackets:
        line(bracket, stroke, GREEN)
    (x, y), r = at(*badge[:2]), badge[2] * unit
    draw.ellipse((x - r, y - r, x + r, y + r), fill=AMBER)
    if 2 * badge[2] * scale >= OPEN:
        line(numeral, ONE_STROKE, DISC if disc else CLEAR)  # cut out of the badge
    return image.resize((size, size), Image.Resampling.LANCZOS)


def icon(size):
    """The app icon at size pixels: the mark on its near-black disc."""
    return picture(size, True)


def mark(size):
    """The mark alone, without its disc, at size pixels on a clear square."""
    return picture(size, False)


def write(path=ICO):
    frames = [icon(size) for size in SIZES]
    frames[-1].save(path, format="ICO", sizes=[(s, s) for s in SIZES], append_images=frames[:-1])


if __name__ == "__main__":
    write()
