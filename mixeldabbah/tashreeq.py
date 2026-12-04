"""Tashreeq: annotate a library/keyboard screenshot with the exact buttons
to press for a maqam. Auto-detects the 12 scale buttons (one-time per-library
calibration fallback), marks maqam notes with green circles + small Arabic
labels in clear space.

CLI: python3 -m mixeldabbah.tashreeq IMAGE --maqam kurd --root G --out out.png [--layout layout.json]
"""
import argparse, json
import numpy as np
from .maqam import MAQAMAT, AR_NOTE, NOTE_NAMES


def _cv2():
    import cv2
    return cv2


G = (60, 235, 60)

def detect_buttons(img):
    cv2 = _cv2()
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray = cv2.medianBlur(gray, 5)
    circles = cv2.HoughCircles(gray, cv2.HOUGH_GRADIENT, dp=1.2, minDist=28,
                               param1=90, param2=26, minRadius=12, maxRadius=26)
    if circles is None:
        return None, None
    pts = [(int(x), int(y)) for x, y, r in circles[0]]
    pts.sort(key=lambda p: p[1])
    rows = []
    for p in pts:
        for row in rows:
            if abs(row[0][1] - p[1]) < 18:
                row.append(p); break
        else:
            rows.append([p])
    rows = [sorted(r) for r in rows]
    rows.sort(key=lambda r: r[0][1])
    # pick adjacent pair: top row of 5 (black keys) directly above bottom row of 7 (white keys)
    for i in range(len(rows) - 1):
        a, b = rows[i], rows[i + 1]
        if len(a) == 5 and len(b) == 7 and abs(b[0][1] - a[0][1]) < 60:
            return a, b
    return None, None

WHITE_PCS = [0, 2, 4, 5, 7, 9, 11]
BLACK_PCS = [1, 3, 6, 8, 10]

def maqam_marks(maqam, root):
    """Returns list of (row, idx, ar_name, glyph): row 0=black/top, 1=white/bottom."""
    ivs = MAQAMAT[maqam.lower()]
    root_pc = NOTE_NAMES.index(root)
    marks = []
    for iv in ivs:
        pc = (root_pc + int(iv)) % 12
        quarter = (iv % 1) != 0
        if quarter or pc in BLACK_PCS:
            npc = (pc + 1) % 12
            ar, glyph = AR_NOTE[NOTE_NAMES[npc]], "♭"
        else:
            ar, glyph = AR_NOTE[NOTE_NAMES[pc]], ""
        if pc in WHITE_PCS:
            marks.append((1, WHITE_PCS.index(pc), ar, glyph))
        else:
            marks.append((0, BLACK_PCS.index(pc), ar, glyph))
    return marks

def annotate(img_path, maqam, root, out_path, layout_path=None):
    cv2 = _cv2()
    from PIL import Image, ImageDraw, ImageFont
    import arabic_reshaper
    from bidi.algorithm import get_display
    img = cv2.imread(img_path)
    layout = None
    if layout_path:
        try:
            layout = json.load(open(layout_path))
        except FileNotFoundError:
            layout = None
    if layout:
        top = [tuple(p) for p in layout["top"]]
        bot = [tuple(p) for p in layout["bottom"]]
    else:
        top, bot = detect_buttons(img)
        if top is None or bot is None or len(top) != 5 or len(bot) != 7:
            raise RuntimeError("auto-detect needs one-time calibration for this library")
        if layout_path:
            json.dump({"top": top, "bottom": bot}, open(layout_path, "w"))
    marks = maqam_marks(maqam, root)
    for row, idx, _, _ in marks:
        cv2.circle(img, (top if row == 0 else bot)[idx], 24, G, 4)
    lvl_pre = {0: 0, 1: 0}
    for row, idx, _, _ in marks:
        x, y = (top if row == 0 else bot)[idx]
        if row == 0:
            y0 = y - 64 - (lvl_pre[0] % 2) * 30
            lvl_pre[0] += 1
        else:
            y0 = y + 34 + (lvl_pre[1] % 2) * 26
            lvl_pre[1] += 1
        edge = y0 + 24 if row == 0 else y0 - 2
        cv2.line(img, (x, edge), (x, y - 24 if row == 0 else y + 24), G, 2)
    pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    d = ImageDraw.Draw(pil)
    fA = ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf", 13)
    fG = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 13)

    boxes = []
    def chip(cx, cy, name, glyph):
        t = get_display(arabic_reshaper.reshape(name))
        bb = d.textbbox((0, 0), t, font=fA)
        wa, ha = bb[2]-bb[0], bb[3]-bb[1]
        wg = 0
        if glyph:
            gb = d.textbbox((0, 0), glyph, font=fG)
            wg = gb[2]-gb[0]+2
        pad = 5
        total = wa+wg
        x0, y0 = cx-total//2-pad, cy-pad
        x1, y1 = cx+total//2+pad, cy+ha+pad
        box = (x0, y0, x1, y1)
        # nudge to avoid overlaps with previous chips
        for _ in range(40):
            clash = any(not (box[2] < b[0] or b[2] < box[0] or box[3] < b[1] or b[3] < box[1]) for b in boxes)
            if not clash:
                break
            box = (box[0], box[1]-2, box[2], box[3]-2)
        boxes.append(box)
        d.rectangle(box, fill=(12, 12, 14), outline=G, width=1)
        tx = box[0]+pad
        if glyph:
            d.text((tx, box[1]+pad-2), glyph, font=fG, fill=G)
        d.text((tx+wg, box[1]+pad-2), t, font=fA, fill=G)

    lvl = {0: 0, 1: 0}
    for row, idx, ar, glyph in marks:
        x, y = (top if row == 0 else bot)[idx]
        if row == 0:
            y0 = y - 64 - (lvl[0] % 2) * 30
            lvl[0] += 1
        else:
            y0 = y + 34 + (lvl[1] % 2) * 26
            lvl[1] += 1
        chip(x, y0, ar, glyph)
    pil.save(out_path)
    return out_path

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("image"); ap.add_argument("--maqam", required=True)
    ap.add_argument("--root", default="C"); ap.add_argument("--out", default="annotated.png")
    ap.add_argument("--layout", default=None)
    a = ap.parse_args()
    print(annotate(a.image, a.maqam, a.root, a.out, a.layout))
