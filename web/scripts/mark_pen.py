"""The mark, drawn with a pen: the wāw of web/src/mark.ts.

    fontforge -quiet -lang=py -script web/scripts/mark_pen.py     # writes web/src/mark.ts; then: node web/scripts/icons.ts

A pen (an oval nib: its width, its thickness and the angle it is held at) follows one line: round the head, down the neck and
out along the tail. FontForge works out the outline the nib leaves, so where the letter is thick and where it is thin
comes from the pen. The eye is a square held at the pen's angle. To change the mark, change the pen or the line, not the outline.

FontForge is needed only for this; the outline it gave is what is tracked. web/index.html has the outline written out in two
places, and test/icons.test.ts holds them to it.
"""
import math
import os
import sys

import fontforge

PEN = (186, 62, 132)               # width, thickness, angle in degrees
HEAD = (600, 640, 172, 1.08)       # the line round the head: its middle, its radius, how much taller than wide
ROUND = (300, 30)                  # from where to where it goes round, in degrees, clockwise over the top
TAIL = (40, 100)                   # where the pen is lifted
NECK, LIFT = 400, (380, -115)      # how far the neck holds its direction, and how the tail comes in to its end
EYE = (596, 644, 165)              # its middle and its side
HEIGHT = 77                        # of the mark in mark.ts

OUT = os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "../src/mark.ts")


def line():
    """The line the pen follows, as Bézier pieces: (start, control, control, end)."""
    cx, cy, r, tall = HEAD
    start, end = (math.radians(a) for a in ROUND)
    n = math.ceil(abs(end - start) / math.radians(60))
    at = lambda a: (cx + r * math.cos(a), cy + tall * r * math.sin(a))
    along = lambda a: (-r * math.sin(a), tall * r * math.cos(a))
    out = []
    for i in range(n):
        p, q = (start + (end - start) * k / n for k in (i, i + 1))
        h = 4 / 3 * math.tan((q - p) / 4)
        (x0, y0), (x1, y1), (u0, v0), (u1, v1) = at(p), at(q), along(p), along(q)
        out.append(((x0, y0), (x0 + h * u0, y0 + h * v0), (x1 - h * u1, y1 - h * v1), (x1, y1)))
    (x, y), (u, v) = at(end), along(end)
    k = -NECK / math.hypot(u, v)
    return out + [((x, y), (x + k * u, y + k * v), (TAIL[0] + LIFT[0], TAIL[1] + LIFT[1]), TAIL)]


def size(contour):
    x0, y0, x1, y1 = contour.boundingBox()
    return (x1 - x0) * (y1 - y0)


def outline():
    """The path and its width, HEIGHT high, from 0, 0 at the top left."""
    glyph = fontforge.font().createChar(-1, "waw")
    stroke, pieces = fontforge.contour(), line()
    stroke.moveTo(*pieces[0][0])
    for _, a, b, end in pieces:
        stroke.cubicTo(a, b, end)
    layer = fontforge.layer()
    layer += stroke
    glyph.foreground = layer
    width, thick, angle = PEN
    glyph.stroke("elliptical", width, thick, math.radians(angle), "butt", "round")
    glyph.removeOverlap()
    # what the nib left open inside the head is closed, and the eye cut there
    layer = fontforge.layer()
    layer += max(glyph.foreground, key=size)
    x, y, side = EYE
    c, s = (side / 2 * f(math.radians(angle)) for f in (math.cos, math.sin))
    eye = fontforge.contour()
    eye.moveTo(x + c - s, y + s + c)
    for p in ((x + c + s, y + s - c), (x - c + s, y - s - c), (x - c - s, y - s + c)):
        eye.lineTo(*p)
    eye.closed = True
    layer += eye
    glyph.foreground = layer
    glyph.simplify(0.6, ("mergelines", "setstarttoextremum"))
    glyph.addExtrema()
    glyph.correctDirection()
    x0, y0, x1, y1 = glyph.boundingBox()
    k = HEIGHT / (y1 - y0)
    said = lambda p: "%g %g" % (round((p.x - x0) * k, 2) + 0, round((y1 - p.y) * k, 2) + 0)
    d = ""
    for contour in glyph.foreground:
        points = list(contour)
        first = next(i for i, p in enumerate(points) if p.on_curve)
        points = points[first:] + points[:first + 1]
        d += "M" + said(points[0])
        i = 1
        while i < len(points):
            if points[i].on_curve:
                d += "L" + said(points[i])
                i += 1
            else:
                d += "C" + " ".join(map(said, points[i:i + 3]))
                i += 3
        d += "Z"
    return d, round((x1 - x0) * k, 2)


if __name__ == "__main__":
    d, width = outline()
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(f'''/** The app's mark: a wāw, the first letter of its name, with a square for its eye (fill-rule evenodd, y down). Drawn by
 *  scripts/mark_pen.py, which writes this file. */
export const MARK = "{d}";
/** Its box: x0, y0, x1, y1. */
export const MARK_BOX = [0, 0, {width:g}, {HEIGHT}] as const;
''')
    print("web/src/mark.ts:", len(d), "characters,", width, "x", HEIGHT)
