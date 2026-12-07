"""Draw the same numbered annotations in the native viewport and exported sheets."""
import io
import math
import os
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw, ImageFont

from . import server as store


COLORS = ("#B44532", "#176C9D", "#26745B", "#804FA0", "#946115")
NAMES = ("Brick", "Blue", "Green", "Violet", "Ochre")
INK = "#20382F"


@lru_cache(maxsize=100)
def font(px, bold=False):
    filename = "segoeuib.ttf" if bold else "segoeui.ttf"
    try:
        return ImageFont.truetype(str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / filename), max(1, px))
    except OSError:
        return ImageFont.load_default(size=max(1, px))


def lines_for(text, face, width):
    lines = []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split():
            test = (line + " " + word).strip()
            if line and face.getlength(test) > width:
                lines.append(line)
                line = word
            else:
                line = test
            while len(line) > 1 and face.getlength(line) > width:
                lo, hi = 1, len(line)
                while lo < hi:
                    mid = (lo + hi + 1) // 2
                    if face.getlength(line[:mid]) <= width:
                        lo = mid
                    else:
                        hi = mid - 1
                lines.append(line[:lo])
                line = line[lo:]
        lines.append(line)
    return lines


def contrast(color):
    components = [n / 255 for n in ImageColor.getrgb(color)]
    r, g, b = [n / 12.92 if n <= .04045 else ((n + .055) / 1.055) ** 2.4 for n in components]
    return "#17271E" if .2126 * r + .7152 * g + .0722 * b > .179 else "#FFFFFF"


def badge(draw, center, diameter, mark, focused=False):
    x, y = center
    radius = diameter / 2
    if focused:
        halo = radius + max(2, diameter * .12)
        draw.ellipse((x-halo, y-halo, x+halo, y+halo), outline=mark["Color"], width=max(2, round(diameter*.07)))
    draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill=mark["Color"], outline="white", width=max(1, round(diameter*.06)))
    number = str(mark["Number"])
    face = font(max(1, round(diameter * (.5 if len(number) < 3 else .38))), True)
    draw.text((x, y), number, font=face, fill=contrast(mark["Color"]), anchor="mm")


def badge_tile(mark, diameter):
    """A smooth-edged badge on its own clear tile, for legends and the editor's change list."""
    k = 4
    tile = Image.new("RGBA", (diameter * k, diameter * k), (0, 0, 0, 0))
    badge(ImageDraw.Draw(tile), (diameter * k / 2, diameter * k / 2), diameter * k - k, mark)
    return tile.reduce(k)


def bounded(n, lo, hi):
    return max(lo, min(hi, n))


def mark_layout(marks, area, scale, minimum):
    x0, y0, x1, y1 = area
    w, h = x1-x0, y1-y0
    diameter = max(1, min(w, h, max(minimum, min(w, h)*.046)))
    result = {}
    for m in marks:
        pts = [(x0+x*scale, y0+y*scale) for x, y in m["Points"]]
        a, b = pts[0], pts[-1]
        rect = (min(a[0],b[0]), min(a[1],b[1]), max(a[0],b[0]), max(a[1],b[1]))
        kind = m["Kind"]
        stroke = max(1, round(m["Width"]*scale))
        cx, cy = a if kind == "Pin" else (a[0]-diameter*.33, a[1]-diameter*.33)
        item = dict(points=pts, rect=rect, stroke=stroke, diameter=diameter)
        if kind == "Text":
            pad = max(2, stroke*1.4)
            face = font(max(1, round(m["Width"]*scale*4.7)), True)
            lines = lines_for(m["Text"], face, max(10, w*.52-diameter-3*pad))
            line = max(2, face.size*1.32)
            tw = min(w, max(map(face.getlength, lines), default=0)+diameter+3*pad)
            th = min(h, max(line*len(lines), diameter)+2*pad)
            bx, by = bounded(a[0], x0, x1-tw), bounded(a[1], y0, y1-th)
            cx, cy = bx+pad+diameter/2, by+pad+diameter/2
            item.update(rect=(bx,by,bx+tw,by+th), lines=lines, face=face, line=line,
                        origin=(bx+diameter+2*pad, by+pad+max(0, (diameter-line*len(lines))/2)))
        def fit(x, y):
            return bounded(x, x0+diameter/2, x1-diameter/2), bounded(y, y0+diameter/2, y1-diameter/2)
        home = fit(cx, cy)
        center = home
        for ring in range(1, 7):
            if all(math.dist(center, other["center"]) > diameter*1.08 for other in result.values()):
                break
            for i in range(ring*8):
                angle = math.tau*i/(ring*8)
                center = fit(home[0]+math.cos(angle)*diameter*ring*1.15, home[1]+math.sin(angle)*diameter*ring*1.15)
                if all(math.dist(center, other["center"]) > diameter*1.08 for other in result.values()):
                    break
        item.update(center=center, displaced=math.dist(home, center) > 1)
        result[m["Number"]] = item
    return result


def draw_marks(image, marks, area, scale, minimum=0, selected=None, hovered=None, handles=False, grip=3,
               smooth=2_500_000):
    layout = mark_layout(marks, area, scale, minimum)
    if not marks:
        return layout
    # A highlight's wash is blended into the picture itself, beneath every mark, so it never hides one.
    wash = ImageDraw.Draw(image, "RGBA")
    for m in marks:
        if m["Kind"] == "Highlight":
            wash.rectangle(layout[m["Number"]]["rect"], fill=(*ImageColor.getrgb(m["Color"]), 54))
    # Pillow fills shapes with hard edges, so the marks are drawn oversized on a clear layer
    # that covers just the marked part of the image, then reduced onto it. Past `smooth` pixels
    # of marked area the layer is drawn at size, which keeps a large canvas quick to repaint.
    reach = max(item["diameter"] + item["stroke"] for item in layout.values()) + grip + 2
    spots = [p for item in layout.values() for p in (item["rect"][:2], item["rect"][2:], item["center"], *item["points"])]
    left = max(0, math.floor(min(x for x, y in spots) - reach))
    top = max(0, math.floor(min(y for x, y in spots) - reach))
    w = min(image.width, math.ceil(max(x for x, y in spots) + reach)) - left
    h = min(image.height, math.ceil(max(y for x, y in spots) + reach)) - top
    if w <= 0 or h <= 0:
        return layout
    k = 2 if w * h <= smooth else 1
    layer = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)

    def at(point):
        return (point[0] - left) * k, (point[1] - top) * k

    def dot(point, size, color):
        draw.ellipse((point[0]-size/2, point[1]-size/2, point[0]+size/2, point[1]+size/2), fill=color)
    for m in marks:
        item = layout[m["Number"]]
        pts = [at(p) for p in item["points"]]
        box = (*at(item["rect"][:2]), *at(item["rect"][2:]))
        width = item["stroke"] * k
        kind, color = m["Kind"], m["Color"]
        a, b = pts[0], pts[-1]
        if kind in ("Box", "Highlight"):
            draw.rectangle(box, outline=color, width=width)
        elif kind == "Ellipse":
            draw.ellipse(box, outline=color, width=width)
        elif kind == "Arrow":
            length = math.dist(a,b)
            if length:
                ux, uy = (b[0]-a[0])/length, (b[1]-a[1])/length
                head = min(length*.65, width*5.5)
                sx, sy = b[0]-head*ux, b[1]-head*uy
                draw.line((a,(sx,sy)), fill=color, width=width)
                dot(a, width, color)
                draw.polygon((b,(sx-head*.48*uy,sy+head*.48*ux),(sx+head*.48*uy,sy-head*.48*ux)), fill=color)
        elif kind == "Pen":
            if len(pts)>1:
                draw.line(pts, fill=color, width=width, joint="curve")
            for end in (a, b):
                dot(end, width, color)
        elif kind == "Text":
            draw.rectangle(box, fill="white", outline=color, width=max(1,width//2))
            face = font(item["face"].size * k, True)
            x, y = at(item["origin"])
            for line in item["lines"]:
                if y + face.size > box[3]+1:
                    break
                draw.text((x,y),line,font=face,fill=color,anchor="lt")
                y += item["line"] * k
    for m in marks:
        item = layout[m["Number"]]
        if item["displaced"]:
            line = [at(item["center"]), at(item["points"][0])]
            draw.line(line, fill="white", width=max(2,round(item["diameter"]*.12*k)))
            draw.line(line, fill=m["Color"], width=max(1,round(item["diameter"]*.06*k)))
    for m in marks:
        item = layout[m["Number"]]
        badge(draw, at(item["center"]), item["diameter"] * k, m, m["Number"]==(hovered or selected))
        if handles and m["Number"]==selected and m["Kind"] in ("Highlight","Arrow","Box","Ellipse"):
            for x,y in map(at, item["points"]):
                draw.rectangle((x-grip*k,y-grip*k,x+grip*k,y+grip*k),fill="white",outline=m["Color"],width=k)
    layer = layer.reduce(k) if k > 1 else layer
    image.paste(layer, (left, top), layer)
    return layout


def sheet_png(source, view, title, index, count):
    image = source.convert("RGB")
    image.thumbnail((3200,3200),Image.Resampling.LANCZOS)
    iw,ih=image.size
    width=max(720,iw)
    pad=max(20,round(width*.025))
    header=max(78,round(width*.067))
    fs=max(16,round(width*.014))
    face=font(fs)
    line=round(fs*1.45)
    diameter=round(fs*1.9)
    rows=[]
    for m in view["Marks"]:
        lines=lines_for(m["Text"] or "See the marked feature.",face,width-3*pad-diameter)
        if len(lines)>5:
            lines=lines[:4]+[lines[4]+" …"]
        rows.append((m,lines,max(diameter,(1+len(lines))*line)+pad//2))
        if sum(r[2] for r in rows)>5000:
            break
    legend=2*pad+line+sum(r[2] for r in rows) if rows else 0
    out=Image.new("RGB",(width,header+ih+legend),"white")
    x=(width-iw)//2
    out.paste(image,(x,header))
    draw_marks(out,view["Marks"],(x,header,x+iw,header+ih),iw/source.width,smooth=8_000_000)
    d=ImageDraw.Draw(out)
    d.rectangle((0,0,width,header-1),fill=INK)
    d.text((pad,header*.14),view["Name"],font=font(round(header*.32),True),fill="white",anchor="lt")
    d.text((pad,header*.64),title,font=font(round(header*.19)),fill="#DCE9D9",anchor="lt")
    d.text((width-pad,header/2),f"View {index} / {count}",font=font(fs),fill="white",anchor="rm")
    if rows:
        y=header+ih+pad
        heading="Changes on this view" if len(rows)==len(view["Marks"]) else "Changes · additional notes in Change request.txt"
        d.text((pad,y),heading,font=font(fs,True),fill=INK,anchor="lt")
        y+=line+pad//2
        for m,lines,rh in rows:
            tile=badge_tile(m,diameter)
            out.paste(tile,(pad,y),tile)
            tx=pad+diameter+pad//2
            d.text((tx,y),m["Kind"],font=font(fs,True),fill=m["Color"],anchor="lt")
            for i,s in enumerate(lines,1):
                d.text((tx,y+i*line),s,font=face,fill=INK,anchor="lt")
            y+=rh
    encoded=io.BytesIO()
    out.save(encoded,"PNG")
    return encoded.getvalue()


def change_request(review):
    """The written half of a review: every numbered change, view by view, as plain text."""
    brief=["CAD CHANGE REQUEST",review["Title"],*(["Source: "+review["Source"]] if review["Source"] else []),
           "Review ID: "+review["Id"],"Captured: "+review["Created"],""]
    if review.get("Instructions","").strip():
        brief+=[review["Instructions"].strip(),""]
    brief+=["Each numbered badge in the view images matches a numbered change below. "
            "Positions are percentages from the top-left of that view.",""]
    for i,v in enumerate(review["Views"],1):
        brief.append(f"View {i} · {v['Name']} ({store.sheet_name(i,v)})")
        if v.get("Source") and v["Source"]!=review["Source"]:
            brief.append("View source: "+v["Source"])
        with Image.open(store.image_path(review["Id"],v["Image"])) as image:
            w,h=image.size
        for m in v["Marks"]:
            coords=[f"{100*x/w:.1f}%, {100*y/h:.1f}%" for x,y in (m["Points"][0],m["Points"][-1])]
            position=coords[0] if len(m["Points"])==1 else " to ".join(coords)
            brief.append(f"#{m['Number']} {m['Kind']} [{m['Color']}] at {position} from top-left: {m['Text'] or 'See visual markup.'}")
        if not v["Marks"]:
            brief.append("Reference view.")
        brief.append("")
    return "\n".join(brief)


def export_review(review):
    def images():
        for i,v in enumerate(review["Views"],1):
            with Image.open(store.image_path(review["Id"],v["Image"])) as image:
                yield sheet_png(image,v,review["Title"],i,len(review["Views"]))
    return store.write_packet(review,images(),change_request(review))
