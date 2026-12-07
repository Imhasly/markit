"""Generate a review with synthetic images for isolated editor checks."""
import json
import uuid
from PIL import Image, ImageDraw


def write_review(folder, annotated=False):
    folder.mkdir(parents=True)
    views = []
    for index, name in enumerate(("Isometric", "Front", "Right", "Top", "Rear", "Left", "Bottom")):
        filename = uuid.uuid4().hex + ".png"
        with Image.new("RGB", (1440, 1000), "white") as image:
            draw = ImageDraw.Draw(image)
            draw.rounded_rectangle((290, 230, 1140, 790), radius=60, fill="#dce2df", outline="#435950", width=5)
            draw.ellipse((650+index*6, 480, 795+index*6, 625), fill="white", outline="#435950", width=4)
            image.save(folder / filename)
        views.append({"Image":filename, "Name":name, "Marks":[], "Source":"Synthetic fixture"})
    if annotated:
        for number, kind, color, points in (
            (1, "Highlight", "#B44532", [[655,470],[810,640]]),
            (2, "Arrow", "#176C9D", [[1020,255],[950,290]]),
        ):
            views[0]["Marks"].append({"Number":number,"Kind":kind,"Color":color,"Points":points,
                                      "Width":5,"Text":f"Test change {number}"})
    review = {"Format":1, "Id":folder.name, "Title":"Test plate", "Source":"Synthetic fixture",
              "Created":"2026-01-01T00:00:00Z", "Instructions":"", "NextNumber":3 if annotated else 1,
              "Views":views}
    (folder / "review.json").write_text(json.dumps(review), encoding="utf-8")
    return review
