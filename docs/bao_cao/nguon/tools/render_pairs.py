"""Render PDF pages side by side: render_pairs.py PDF OUTDIR DPI p1,p2 p3,p4 ..."""
import sys, os
import pymupdf as fitz
pdf, out, dpi = sys.argv[1], sys.argv[2], int(sys.argv[3])
os.makedirs(out, exist_ok=True)
doc = fitz.open(pdf)
for grp in sys.argv[4:]:
    nums = [int(x) for x in grp.split(",")]
    pix = [doc[n - 1].get_pixmap(dpi=dpi) for n in nums]
    w = sum(p.width for p in pix) + 10 * (len(pix) - 1)
    h = max(p.height for p in pix)
    canvas = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, w, h), False)
    canvas.clear_with(200)
    x = 0
    for p in pix:
        p2 = fitz.Pixmap(fitz.csRGB, p) if p.colorspace.n != 3 or p.alpha else p
        p2.set_origin(x, 0)
        canvas.copy(p2, p2.irect)
        x += p.width + 10
    name = os.path.join(out, "p" + "_".join(f"{n:03d}" for n in nums) + ".png")
    canvas.save(name)
    print(name)
