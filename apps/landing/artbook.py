"""从落地页的插画和台词生成中文设定集。

在 apps/landing 下执行 python artbook.py。依赖 PyMuPDF、fonttools、ImageMagick 和 Noto Serif CJK。
静态站构建直接使用 public/Aurore.pdf。
"""

import io
import json
from pathlib import Path
from subprocess import check_output

import fitz as pdf
from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

data = json.loads(
    check_output(
        [
            "node",
            "--input-type=module",
            "-e",
            "import {texts,times} from './src/content/copy.js';console.log(JSON.stringify({...texts.zh,times}))",
        ]
    )
)
doc = pdf.open()
font_path = Path("/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc")
if not font_path.exists():
    font_path = Path("/usr/share/fonts/google-noto-serif-cjk-vf-fonts/NotoSerifCJK-VF.ttc")
font = TTFont(font_path, fontNumber=2)
sub = subset.Subsetter(options=subset.Options(retain_gids=True))
sub.populate(text=Path(__file__).read_text() + json.dumps(data, ensure_ascii=False))
sub.subset(font)
if "fvar" in font:
    instantiateVariableFont(font, {"wght": 400}, inplace=True, updateFontNames=True, downgradeCFF2=True)
buf = io.BytesIO()
font.save(buf)


def rgb(c):
    return tuple(x / 255 for x in bytes.fromhex(c))


ink = "142453"
blue = "2551AE"
grey = "475981"
white = "FFFFFF"


def new(bg="FFFFFF"):
    global page
    page = doc.new_page(width=1000, height=640)
    page.draw_rect(page.rect, fill=rgb(bg), color=None)
    page.insert_font(fontname="song", fontbuffer=buf.getvalue())


def text(x, y, s, size=17, c=ink, f="song"):
    page.insert_text((x, y), s, fontname=f, fontsize=size, color=rgb(c))


def image(name, x, y, w, h):
    ext = "png" if name == "aurore" else "jpeg"
    binary = check_output(["convert", "public/" + name + ".webp", "-quality", "95", ext + ":-"])
    page.insert_image(pdf.Rect(x, y, x + w, y + h), stream=binary)


def head(en, zh):
    text(50, 44, "AURORABOT     /     AURORE", 11, blue, "hebo")
    text(742, 44, en, 11, blue, "hebo")
    page.draw_line((50, 62), (950, 62), color=rgb("D5DDEF"), width=0.75)
    text(50, 122, zh, 36)


def lines(x, y, s, n=15, k=16, lead=29, c=grey):
    row = ""
    for a in s:
        if len(row) >= n and a not in "，。、？！……」":
            text(x, y, row, k, c)
            row = ""
            y += lead
        row += a
    if row:
        text(x, y, row, k, c)
    return y


new()
image("sky", -90, 0, 1280, 640)
image("aurore", 395, 18, 734, 734)
text(68, 94, "A U R O R A B O T     /     C H A R A C T E R   A R T B O O K", 12, "B3FFF7", "helv")
text(59, 268, "Aurore", 114, white, "tiit")
text(68, 346, "流星来信", 44, white)
text(71, 404, "角色设定集   ·   概念稿", 18, white)
new()
head("CHARACTER  /  EXPRESSIONS", "六种心情")
image("faces", 285, 161, 665, 443)
for i, (label, line) in enumerate(zip(data["faces"], data["lines"])):
    y = 196 + i * 70
    text(50, y, label, 19, blue)
    text(50, y + 25, line, 14, grey)
new("F5F8FF")
head("STORY  /  KEY FRAMES", "从清晨到次日")
image("story", 50, 153, 449, 449)
for i, (time, section) in enumerate(zip(data["times"], data["chapters"])):
    y = 185 + i * 111
    text(540, y, time, 14, blue, "hebo")
    text(604, y, section["title"], 21)
    lines(540, y + 31, section["line"], 26, 15, 24)
new("081946")
image("postcard", 0, 0, 1000, 500)
text(58, 555, data["sign"], 18, white)
text(58, 605, data["wishText"], 25, "A8FFF3")
text(785, 589, "Aurore", 46, white, "tiit")
doc.set_metadata({"title": "Aurore · 流星来信", "author": "AuroraBot", "subject": "角色设定集 · 概念稿"})
doc.set_toc([[1, t, i + 1] for i, t in enumerate(["流星来信", "六种心情", "从清晨到次日", "照片背面"])])
doc.save("public/Aurore.pdf", garbage=4, deflate=True)
with pdf.open("public/Aurore.pdf") as proof:
    assert len(proof) == 4 and "流星来信" in proof[0].get_text()
    for p in proof:
        for block in p.get_text("blocks"):
            if block[-1] == 0:
                assert block[2] <= 1000 and block[3] <= 640, block
