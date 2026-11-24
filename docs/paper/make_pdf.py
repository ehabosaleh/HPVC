"""Build docs/middleware-technical-report.pdf.

    pip install reportlab
    python docs/paper/make_pdf.py

Measured numbers come from experiment.json (produced by running four peers
on one machine, see section 7 of the report).
"""
import json
import os

from reportlab.graphics.shapes import Circle, Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, KeepTogether, PageTemplate, Paragraph, Spacer, Table,
                                TableStyle)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "middleware-technical-report.pdf")
DATA = json.load(open(os.path.join(HERE, "experiment.json")))

# --- fonts ---------------------------------------------------------------------
FONT_DIR = "/System/Library/Fonts/Supplemental"
try:
    for name, f in [("Serif", "Times New Roman.ttf"), ("Serif-Bold", "Times New Roman Bold.ttf"),
                    ("Serif-Italic", "Times New Roman Italic.ttf"),
                    ("Serif-BoldItalic", "Times New Roman Bold Italic.ttf")]:
        pdfmetrics.registerFont(TTFont(name, os.path.join(FONT_DIR, f)))
    pdfmetrics.registerFontFamily("Serif", normal="Serif", bold="Serif-Bold", italic="Serif-Italic",
                                  boldItalic="Serif-BoldItalic")
    SERIF, BOLD, ITALIC = "Serif", "Serif-Bold", "Serif-Italic"
except Exception:  # not on macOS: fall back to the built-in Times (ASCII symbols only)
    SERIF, BOLD, ITALIC = "Times-Roman", "Times-Bold", "Times-Italic"
MONO = "Courier"

PAGE_W, PAGE_H = A4
MARGIN = 22 * mm
TEXT_W = PAGE_W - 2 * MARGIN
INK = colors.HexColor("#1a1a1a")
GREY = colors.HexColor("#555555")
LIGHT = colors.HexColor("#f2f2f2")
ACCENT = colors.HexColor("#2b4c7e")

# --- styles ---------------------------------------------------------------------
S = {
    "title": ParagraphStyle("title", fontName=BOLD, fontSize=17, leading=21, alignment=TA_CENTER, spaceAfter=8),
    "author": ParagraphStyle("author", fontName=SERIF, fontSize=11, leading=14, alignment=TA_CENTER),
    "affil": ParagraphStyle("affil", fontName=ITALIC, fontSize=9.5, leading=12, alignment=TA_CENTER,
                            textColor=GREY, spaceAfter=14),
    "abs_head": ParagraphStyle("abs_head", fontName=BOLD, fontSize=10, leading=13, alignment=TA_CENTER,
                               spaceAfter=3),
    "abstract": ParagraphStyle("abstract", fontName=SERIF, fontSize=9.6, leading=12.6, alignment=TA_JUSTIFY,
                               leftIndent=12 * mm, rightIndent=12 * mm),
    "keywords": ParagraphStyle("keywords", fontName=SERIF, fontSize=9.4, leading=12.4, leftIndent=12 * mm,
                               rightIndent=12 * mm, spaceBefore=5, spaceAfter=10),
    "h1": ParagraphStyle("h1", fontName=BOLD, fontSize=12.5, leading=16, spaceBefore=12, spaceAfter=5),
    "h2": ParagraphStyle("h2", fontName=BOLD, fontSize=10.8, leading=14, spaceBefore=8, spaceAfter=3),
    "body": ParagraphStyle("body", fontName=SERIF, fontSize=10.5, leading=13.8, alignment=TA_JUSTIFY,
                           spaceAfter=6),
    "bullet": ParagraphStyle("bullet", fontName=SERIF, fontSize=10.5, leading=13.8, alignment=TA_JUSTIFY,
                             leftIndent=14, bulletIndent=4, spaceAfter=2.5),
    "caption": ParagraphStyle("caption", fontName=SERIF, fontSize=9.2, leading=11.6, alignment=TA_JUSTIFY,
                              spaceBefore=4, spaceAfter=10),
    "cell": ParagraphStyle("cell", fontName=SERIF, fontSize=8.9, leading=10.8, alignment=TA_LEFT),
    "cellb": ParagraphStyle("cellb", fontName=BOLD, fontSize=8.9, leading=10.8, alignment=TA_LEFT),
    "eq": ParagraphStyle("eq", fontName=SERIF, fontSize=11, leading=15, alignment=TA_CENTER),
    "eqn": ParagraphStyle("eqn", fontName=SERIF, fontSize=10.5, leading=15, alignment=TA_RIGHT),
    "code": ParagraphStyle("code", fontName=MONO, fontSize=8.3, leading=10.6, alignment=TA_LEFT),
    "ref": ParagraphStyle("ref", fontName=SERIF, fontSize=9.3, leading=11.8, alignment=TA_JUSTIFY,
                          leftIndent=16, firstLineIndent=-16, spaceAfter=3),
}

story = []
_fig = [0]
_tab = [0]
_eq = [0]


def P(text, style="body"):
    story.append(Paragraph(text, S[style]))


def H1(text):
    P(text, "h1")


def H2(text):
    P(text, "h2")


def bullets(items):
    for it in items:
        story.append(Paragraph(it, S["bullet"], bulletText="•"))
    story.append(Spacer(1, 4))


def EQ(text, label=None):
    _eq[0] += 1
    num = label or "(%d)" % _eq[0]
    t = Table([[Paragraph(text, S["eq"]), Paragraph(num, S["eqn"])]], colWidths=[TEXT_W - 36, 36])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 3),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    story.append(t)


def figure(drawing, caption):
    _fig[0] += 1
    story.append(KeepTogether([drawing, Paragraph("<b>Fig. %d</b>&nbsp;&nbsp;%s" % (_fig[0], caption),
                                                   S["caption"])]))
    return _fig[0]


def table(rows, widths, caption, header=True):
    _tab[0] += 1
    data = [[Paragraph(str(c), S["cellb" if (header and i == 0) else "cell"]) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    st = [("LINEABOVE", (0, 0), (-1, 0), 0.9, INK), ("LINEBELOW", (0, -1), (-1, -1), 0.9, INK),
          ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 2.2),
          ("BOTTOMPADDING", (0, 0), (-1, -1), 3.6), ("LEFTPADDING", (0, 0), (-1, -1), 4),
          ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
    if header:
        st.append(("LINEBELOW", (0, 0), (-1, 0), 0.5, INK))
    t.setStyle(TableStyle(st))
    cap = Paragraph("<b>Table %d</b>&nbsp;&nbsp;%s" % (_tab[0], caption), S["caption"])
    story.append(KeepTogether([cap, t, Spacer(1, 10)]))


def algorithm(title, lines):
    rows = [[Paragraph("<b>%s</b>" % title, ParagraphStyle("at", parent=S["cell"], fontSize=9.4))]]
    body = "<br/>".join("%2d&nbsp;&nbsp;%s" % (i + 1, l.replace(" ", "&nbsp;")) for i, l in enumerate(lines))
    rows.append([Paragraph(body, S["code"])])
    t = Table(rows, colWidths=[TEXT_W])
    t.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 0.9, INK), ("LINEBELOW", (0, 0), (-1, 0), 0.5, INK),
                           ("LINEBELOW", (0, -1), (-1, -1), 0.9, INK), ("TOPPADDING", (0, 0), (-1, -1), 3),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    story.append(KeepTogether([t, Spacer(1, 10)]))


# --- drawing helpers ---------------------------------------------------------------

def arrow(d, x1, y1, x2, y2, color=INK, width=0.8, dash=None, head=5):
    import math
    ln = Line(x1, y1, x2, y2, strokeColor=color, strokeWidth=width)
    if dash:
        ln.strokeDashArray = dash
    d.add(ln)
    a = math.atan2(y2 - y1, x2 - x1)
    p1 = (x2 - head * math.cos(a - 0.4), y2 - head * math.sin(a - 0.4))
    p2 = (x2 - head * math.cos(a + 0.4), y2 - head * math.sin(a + 0.4))
    d.add(Polygon([x2, y2, p1[0], p1[1], p2[0], p2[1]], fillColor=color, strokeColor=color, strokeWidth=0.4))


def box(d, x, y, w, h, label, sub=None, fill=LIGHT, size=8.5):
    d.add(Rect(x, y, w, h, rx=4, ry=4, fillColor=fill, strokeColor=INK, strokeWidth=0.7))
    ty = y + h / 2 + (2 if sub else -3)
    d.add(String(x + w / 2, ty, label, fontName=BOLD, fontSize=size, textAnchor="middle", fillColor=INK))
    if sub:
        d.add(String(x + w / 2, y + h / 2 - 9, sub, fontName=ITALIC, fontSize=6.8, textAnchor="middle",
                     fillColor=GREY))


def text(d, x, y, s, size=8, font=None, anchor="middle", color=INK):
    d.add(String(x, y, s, fontName=font or SERIF, fontSize=size, textAnchor=anchor, fillColor=color))


def node(d, x, y, label, r=11, fill=colors.white, stroke=INK, cross=False):
    d.add(Circle(x, y, r, fillColor=fill, strokeColor=stroke, strokeWidth=0.8))
    text(d, x, y - 3, label, 8.5, BOLD)
    if cross:
        d.add(Line(x - r, y - r, x + r, y + r, strokeColor=colors.HexColor("#b03030"), strokeWidth=1.4))
        d.add(Line(x - r, y + r, x + r, y - r, strokeColor=colors.HexColor("#b03030"), strokeWidth=1.4))


def fig_overlay():
    d = Drawing(TEXT_W, 150)
    cx = TEXT_W / 2
    root = (cx, 128)
    l1 = [(cx - 150, 82), (cx, 82), (cx + 150, 82)]
    l2 = [(l1[0][0] - 45, 36), (l1[0][0], 36), (l1[0][0] + 45, 36), (l1[1][0] - 25, 36), (l1[1][0] + 25, 36),
          (l1[2][0] - 30, 36), (l1[2][0] + 30, 36)]
    parents = [0, 0, 0, 1, 1, 2, 2]
    for p in l1:
        d.add(Line(root[0], root[1] - 11, p[0], p[1] + 11, strokeColor=INK, strokeWidth=0.8))
    for c, pi in zip(l2, parents):
        d.add(Line(l1[pi][0], l1[pi][1] - 11, c[0], c[1] + 11, strokeColor=INK, strokeWidth=0.8))
    node(d, *root, "R", fill=colors.HexColor("#dfe7f3"))
    for i, p in enumerate(l1):
        node(d, *p, "S%d" % (i + 1), fill=colors.HexColor("#eef2f8"))
    for i, c in enumerate(l2):
        node(d, *c, "v%d" % (i + 1), r=9)
    text(d, cx + 22, 132, "project owner (root super-peer)", 7.5, ITALIC, "start", GREY)
    text(d, l1[2][0] + 20, 90, "super-peer", 7.5, ITALIC, "start", GREY)
    text(d, l2[6][0] + 14, 26, "sub-peers (leaves)", 7.5, ITALIC, "start", GREY)
    text(d, 4, 8, "Each edge is one invitation that was accepted; a row in network_tree / computing_tree "
                  "on both of its end points.", 7.5, ITALIC, "start", GREY)
    return d


def fig_architecture():
    W = TEXT_W
    d = Drawing(W, 182)
    bw, bh, sw, cw, gap = 58, 30, 46, 44, 12   # box, socket and channel widths
    side = (W - cw - 12) / 2                    # width of each version box
    cl, sr = 0, W - side
    yt, ym, yb = 128, 76, 24
    mid = bh / 2

    def hline(x1, x2, y):
        d.add(Line(x1, y, x2, y, strokeColor=INK, strokeWidth=0.8))

    def vline(x, y1, y2):
        d.add(Line(x, y1, x, y2, strokeColor=INK, strokeWidth=0.8))

    # client version: monitor column, engine column, socket
    d.add(Rect(cl, 14, side, 160, strokeColor=GREY, fillColor=None, strokeDashArray=[3, 2], strokeWidth=0.6))
    text(d, cl + side / 2, 164, "Sub-peer (client version)", 8.5, ITALIC, color=GREY)
    c1 = cl + 8
    c2 = c1 + bw + gap
    cs = cl + side - 8 - sw
    box(d, c1, ym, bw, bh, "Monitor", "compute.monitor", size=8)
    box(d, c1, yb, bw, bh, "Lookup tables", "storage.register", size=7.6)
    box(d, c2, yt, bw, bh, "Result Pool", "work_engine", size=8)
    box(d, c2, ym, bw, bh, "Work Engine", "work_engine", size=8)
    box(d, c2, yb, bw, bh, "Work Pool", "work_engine", size=8)
    box(d, cs, ym, sw, bh, "Socket", "client", size=8)
    arrow(d, c1 + bw, ym + mid, c2, ym + mid)
    arrow(d, c2 + bw / 2, yb + bh, c2 + bw / 2, ym)
    arrow(d, c2 + bw / 2, ym + bh, c2 + bw / 2, yt)
    hline(c2 + bw, cs + sw / 2, yt + mid)
    arrow(d, cs + sw / 2, yt + mid, cs + sw / 2, ym + bh)
    vline(cs + sw / 2, ym, yb + mid)
    arrow(d, cs + sw / 2, yb + mid, c2 + bw, yb + mid)
    # channel
    chx = side + 6
    box(d, chx, ym, cw, bh, "TCP", "protocol", fill=colors.white, size=8)
    arrow(d, cs + sw, ym + mid, chx, ym + mid)
    arrow(d, chx, ym + mid, cs + sw, ym + mid)
    # server version: socket, engine column, monitor column
    d.add(Rect(sr, 14, side, 160, strokeColor=GREY, fillColor=None, strokeDashArray=[3, 2], strokeWidth=0.6))
    text(d, sr + side / 2, 164, "Super-peer (server version)", 8.5, ITALIC, color=GREY)
    ss = sr + 8
    s1 = ss + sw + gap
    s2 = sr + side - 8 - bw
    box(d, ss, ym, sw, bh, "Socket", "server", size=8)
    arrow(d, chx + cw, ym + mid, ss, ym + mid)
    arrow(d, ss, ym + mid, chx + cw, ym + mid)
    box(d, s1, yt, bw, bh, "Result Pool", "work_engine", size=8)
    box(d, s1, ym, bw, bh, "Work Engine", "work_engine", size=8)
    box(d, s1, yb, bw, bh, "Scheduler", "scheduler", size=8)
    box(d, s2, yt, bw, bh, "Lookup tables", "storage.register", size=7.6)
    box(d, s2, ym, bw, bh, "Monitor", "compute.monitor", size=8)
    box(d, s2, yb, bw, bh, "Work Pool", "scheduler", size=8)
    arrow(d, s2, ym + mid, s1 + bw, ym + mid)
    arrow(d, s2, yb + mid, s1 + bw, yb + mid)
    arrow(d, s1 + bw / 2, yb + bh, s1 + bw / 2, ym)
    arrow(d, s1 + bw / 2, ym + bh, s1 + bw / 2, yt)
    hline(s1, ss + sw / 2, yt + mid)
    arrow(d, ss + sw / 2, yt + mid, ss + sw / 2, ym + bh)
    hline(s1, ss + sw / 2, yb + mid)
    arrow(d, ss + sw / 2, yb + mid, ss + sw / 2, ym)
    text(d, 0, 2, "Work flows from the work pool through the engine to the result pool and out of the socket; "
                  "the scheduler also sends shares to sub-peers.", 7.2, ITALIC, "start", GREY)
    return d


def fig_states():
    d = Drawing(TEXT_W, 162)
    pos = {"Hibernated": (70, 87), "Running": (215, 127), "Pausing": (215, 47), "Terminated": (370, 87)}
    for k, (x, y) in pos.items():
        d.add(Circle(x, y, 30, fillColor=colors.HexColor("#eef2f8") if k != "Hibernated" else
                     colors.HexColor("#dfe7f3"), strokeColor=INK, strokeWidth=0.8))
        text(d, x, y - 3, k, 8.5, ITALIC)
    d.add(Circle(70, 87, 34, fillColor=None, strokeColor=INK, strokeWidth=0.6))
    arrow(d, 8, 87, 36, 87)
    text(d, 8, 92, "start", 7, ITALIC, "start", GREY)
    arrow(d, 98, 102, 186, 130)
    text(d, 138, 124, "job received", 7.5, ITALIC)
    arrow(d, 205, 98, 205, 76)
    text(d, 200, 88, "a < threshold", 7.3, ITALIC, "end")
    arrow(d, 225, 76, 225, 98)
    text(d, 230, 88, "a \u2265 threshold", 7.3, ITALIC, "start")
    arrow(d, 244, 130, 342, 102)
    text(d, 300, 128, "all chunks done", 7.5, ITALIC)
    arrow(d, 244, 44, 342, 72)
    text(d, 310, 46, "busy for 10 min", 7.5, ITALIC)
    d.add(Line(370, 57, 370, 10, strokeColor=INK, strokeWidth=0.8))
    d.add(Line(370, 10, 70, 10, strokeColor=INK, strokeWidth=0.8))
    arrow(d, 70, 10, 70, 53)
    text(d, 220, 0, "result packet handed to the socket (leftover chunks included)", 7.5, ITALIC)
    return d


def fig_sequence():
    d = Drawing(TEXT_W, 245)
    cols = {"Client": 30, "A (root)": 150, "B (super-peer)": 290, "D (leaf)": 420}
    top = 232
    for name, x in cols.items():
        d.add(Rect(x - 40, top - 8, 80, 16, fillColor=LIGHT, strokeColor=INK, strokeWidth=0.6))
        text(d, x, top - 3, name, 8, BOLD)
        ln = Line(x, top - 8, x, 6, strokeColor=GREY, strokeWidth=0.5)
        ln.strokeDashArray = [2, 2]
        d.add(ln)
    X = cols

    def msg(a, b, y, label, dash=None):
        arrow(d, X[a], y, X[b], y, dash=dash)
        text(d, (X[a] + X[b]) / 2, y + 3, label, 7.4, ITALIC)

    def note(x, y, label, anchor="start"):
        text(d, x, y, label, 7.2, SERIF, anchor, GREY)

    msg("Client", "A (root)", 205, "submit(type, params)")
    note(X["A (root)"] + 5, 190, "work pool; Eqs. (1)-(5): shares")
    msg("A (root)", "B (super-peer)", 172, "task(share_B, path=[A])")
    note(X["A (root)"] - 5, 158, "engine runs share_A", "end")
    note(X["B (super-peer)"] + 5, 158, "re-splits share_B")
    msg("B (super-peer)", "D (leaf)", 140, "task(share_D, path=[A,B])")
    note(X["D (leaf)"] - 5, 124, "engine: running/pausing", "end")
    msg("D (leaf)", "B (super-peer)", 106, "result packet", dash=[3, 2])
    note(X["B (super-peer)"] + 5, 92, "aggregate; migrate leftover")
    msg("B (super-peer)", "A (root)", 74, "aggregated result packet", dash=[3, 2])
    note(X["A (root)"] + 5, 58, "migrate leftover; merge results")
    msg("A (root)", "Client", 40, "result, peer times, RSD", dash=[3, 2])
    return d


def fig_failover():
    d = Drawing(TEXT_W, 128)
    def tree(ox, edges, nodes, title, dead=()):
        text(d, ox + 75, 116, title, 8, ITALIC, color=GREY)
        for a, b in edges:
            d.add(Line(nodes[a][0] + ox, nodes[a][1] - 10, nodes[b][0] + ox, nodes[b][1] + 10,
                       strokeColor=INK, strokeWidth=0.8))
        for k, (x, y) in nodes.items():
            node(d, x + ox, y, k, r=10, cross=k in dead,
                 fill=colors.HexColor("#dfe7f3") if k == "A" or (title.startswith("(c)") and k == "C")
                 else colors.white)
    pos = {"A": (75, 92), "B": (40, 56), "C": (110, 56), "D": (40, 18)}
    tree(0, [("A", "B"), ("A", "C"), ("B", "D")], pos, "(a) B fails", dead=("B",))
    pos2 = {"A": (75, 92), "C": (110, 56), "D": (40, 56)}
    tree(165, [("A", "C"), ("A", "D")], pos2, "(b) D rejoins grandparent A")
    pos3 = {"C": (75, 92), "D": (75, 46)}
    tree(330, [("C", "D")], pos3, "(c) root A fails: D joins C")
    arrow(d, 150, 60, 168, 60)
    arrow(d, 315, 60, 333, 60)
    return d


# --- document -----------------------------------------------------------------------

def on_page(canvas, doc):
    canvas.saveState()
    if doc.page > 1:
        canvas.setFont(ITALIC, 8.5)
        canvas.setFillColor(GREY)
        canvas.drawString(MARGIN, PAGE_H - 14 * mm, "A peer-to-peer middleware for volunteer computing")
        canvas.drawRightString(PAGE_W - MARGIN, PAGE_H - 14 * mm, "Technical report")
        canvas.setStrokeColor(GREY)
        canvas.setLineWidth(0.4)
        canvas.line(MARGIN, PAGE_H - 15.5 * mm, PAGE_W - MARGIN, PAGE_H - 15.5 * mm)
    canvas.setFont(SERIF, 9)
    canvas.setFillColor(INK)
    canvas.drawCentredString(PAGE_W / 2, 12 * mm, str(doc.page))
    canvas.restoreState()


def build():
    runs = DATA["runs"]

    P("Design and Implementation of a Peer-to-Peer Middleware for High-Performance Volunteer Computing",
      "title")
    P("Ehab Saleh", "author")
    P("Technical report accompanying the <i>middle-ware</i> software repository, November 2026", "affil")
    P("Abstract", "abs_head")
    P("Most volunteer computing projects run on BOINC, whose client-server architecture makes the project "
      "server a single point of failure. Earlier work proposed a peer-to-peer framework in which every "
      "volunteer acts as both client and server, a structured tree overlay grows through project "
      "invitations, and a global scheduler gives every peer a share of work proportional to its available "
      "FLOPS. That framework was evaluated by simulation. This report describes a working implementation in "
      "Python. We specify its communication protocol, the monitoring routine and work-engine state machine, "
      "the scheduling equations as implemented, and the result-packet format. We also describe four "
      "mechanisms that the original design leaves open: authenticated project membership, prevention of "
      "loops in the overlay, migration of unfinished work, and recovery of the tree when a super-peer or the "
      "root fails. A suite of unit and multi-process integration tests checks each mechanism. A small "
      "experiment on a single host confirms that jobs complete correctly across a two-level tree, and shows "
      "that the execution-time balance depends on how faithfully a task's cost model reflects its real cost.",
      "abstract")
    P("<b>Keywords</b>&nbsp;&nbsp;Volunteer computing · Peer-to-peer overlay · Super-peer networks "
      "· Global scheduling · Fault tolerance · Middleware", "keywords")

    # 1 ---------------------------------------------------------------------------------
    H1("1&nbsp;&nbsp;Introduction")
    P("Volunteer computing (VC) harvests the idle processing power of personal devices for scientific "
      "workloads. The dominant platform, BOINC [3], connects volunteers to a project server that schedules "
      "jobs, collects results and manages accounts. This design is simple and has proven scalable, but it "
      "has two costs. The project server is a single point of failure (SPoF): when it is unavailable the "
      "whole project stops. And anyone who wants to start a project must provision and operate such a "
      "server.")
    P("Saleh and Chandrasekar [1] proposed a framework without a central server. Volunteers form a "
      "structured peer-to-peer overlay shaped like a tree. Any peer can invite others, and the invited peers "
      "become its sub-peers. A peer with sub-peers runs a <i>server version</i> of the middleware, and a "
      "leaf runs a <i>client version</i>. A global scheduler [2] at each super-peer distributes work in "
      "proportion to the available computing power of its subtree. Simulations over 1,500 heterogeneous "
      "hosts driven by real availability traces [7] showed good load balance and speedup [1].")
    P("This report turns that design into running software. Its contributions are:")
    bullets([
        "a complete specification of the wire protocol, message types and result packet as implemented "
        "(Sections 3 and 4);",
        "an implementation of the monitoring routine, the four-state work engine and the global scheduler, "
        "including chunked execution so that unfinished work can be handed back and migrated (Section 4);",
        "mechanisms the original design leaves open: invitation-based authenticated membership, loop "
        "prevention, and recovery of the overlay when a super-peer or the root fails (Section 5);",
        "a validation by automated tests with real peer processes, plus a small measured experiment "
        "(Section 7).",
    ])

    # 2 ---------------------------------------------------------------------------------
    H1("2&nbsp;&nbsp;Background")
    P("<b>Super-peer overlays.</b> Super-peer networks combine the efficiency of centralised search with "
      "the robustness of pure peer-to-peer systems by letting more capable peers serve a set of clients "
      "[10]. Structured overlays further organise peers so that resources can be located without flooding "
      "[9]. The framework studied here is a super-peer overlay in which the hierarchy is a tree. The tree "
      "is grown by invitations rather than built by a distributed hash table, so it mirrors the social "
      "spread of a project.")
    P("<b>Scheduling.</b> BOINC schedules work centrally, and recent work extends this to global scheduling "
      "across projects [4]. Here each super-peer schedules only its direct sub-peers [2]. Scheduling is "
      "therefore distributed, and each peer needs only local knowledge.")
    P("<b>Trust.</b> Volunteer systems must tolerate both failures and dishonest participants. BOINC "
      "replicates jobs and compares results [3], and sabotage-tolerance techniques such as spot-checking "
      "and credibility-based voting are well studied [8]. In decentralised overlays, cheat detection can "
      "itself be distributed [5]. This report addresses membership and message integrity. Result "
      "verification is left as future work (Section 8).")

    # 3 ---------------------------------------------------------------------------------
    H1("3&nbsp;&nbsp;System model and overlay")
    P("A <i>project</i> is created by a single peer, the project owner, which becomes the root of the "
      "overlay. Every peer runs the same program. A peer <i>i</i> that has accepted an invitation from "
      "peer <i>j</i> is a <i>sub-peer</i> of <i>j</i>, and <i>j</i> is its <i>super-peer</i>. Because "
      "invitations can be passed on, the overlay is a rooted tree (Fig. 1) whose shape reflects how the "
      "project spread among volunteers. Following [1], the server version of the middleware is active on "
      "every peer that has sub-peers, and the client version on every leaf. In the implementation both "
      "share one code path: a peer without live sub-peers simply schedules all work onto its own engine.")
    figure(fig_overlay(), "Overlay topology. The root and the super-peers S<sub>k</sub> schedule work for "
                          "their direct sub-peers only, so no peer needs global knowledge of the network.")
    P("Each peer identifies itself by its MAC address, or by a configured identifier when several peers "
      "share a machine. It keeps its view of the overlay in two local lookup tables, as in the original "
      "code base. In <font face='Courier'>network_tree</font>, a row (<i>j</i>, <i>i</i>) records the "
      "addresses and ports of super-peer <i>j</i> and sub-peer <i>i</i>. In "
      "<font face='Courier'>computing_tree</font>, the same row records the available FLOPS and RAM most "
      "recently reported by <i>i</i>, with a timestamp. Rows for a link exist on both end points. "
      "Section 6 lists the full schema.")

    # 4 ---------------------------------------------------------------------------------
    H1("4&nbsp;&nbsp;Architecture")
    P("Fig. 2 shows the components of both versions, following Fig. 4 of [1], with the module that "
      "implements each one. Each component runs concurrently: the monitor and the heartbeat each have "
      "a thread, the server handles every connection on its own thread, and the work engine executes "
      "chunks in a process pool sized to the number of CPU cores.")

    H2("4.1&nbsp;&nbsp;Communication layer")
    P("Peers communicate over TCP. A message is a JSON object prefixed with its length as a 4-byte "
      "big-endian integer. Messages larger than 64 MiB are refused. Every exchange is one request and "
      "one reply on a fresh connection, which keeps the protocol stateless and robust to peers that come "
      "and go. The original prototype serialised messages with Python's <i>pickle</i>. Deserialising a "
      "pickle can execute arbitrary code, which is unacceptable between machines that do not trust each "
      "other, so it was replaced by JSON. Table 1 lists the message types.")
    figure(fig_architecture(), "Components of the client and server versions and the modules that implement "
                               "them (package <font face='Courier'>middleware</font>).")
    table([["Type", "Direction", "Content and effect"],
           ["join", "sub → super", "identity, address, resources; creates the link, reply carries "
                                     "the super-peer's ancestor chain and live siblings"],
           ["register", "sub → super", "periodic heartbeat with fresh resources; refreshes the link"],
           ["enquire", "super → sub", "query for resources (Sect. 3.1 of [1]); sub-peer replies with "
                                     "a register message"],
           ["leave", "sub → super", "deliberate departure; the link is removed immediately"],
           ["task", "super → sub", "task type, task id, a share of parameters or a list of leftover "
                                   "chunks, and the path of peers already visited"],
           ["result", "sub → super", "a result packet (Table 2)"],
           ["submit", "client → any", "a new primary job; the receiving peer schedules it on its subtree"],
           ["status", "client → any", "a summary of the peer, its links, engine state and jobs"],
           ["ack / error", "any", "outcome of join/register, or the reason a request failed"]],
          [52, 66, TEXT_W - 118], "Message types of the wire protocol.")

    H2("4.2&nbsp;&nbsp;Monitoring routine")
    P("The monitoring routine of [1, Sect. 3.6] is a background thread that samples the processor and "
      "memory every <i>T</i><sub>mon</sub> = 60 s. Measuring availability naively as 100 minus total CPU "
      "usage would make a busy work engine pause itself, because its own computation counts as load. The "
      "implementation therefore subtracts the CPU time consumed by the middleware process and its worker "
      "processes over the same sampling interval, and defines the availability <i>a</i> as the share of "
      "the CPU not used by the volunteer's own applications. A peer is <i>available</i> while "
      "<i>a</i> ≥ 50 % and at least 10 % of RAM is free. It declares itself <i>busy</i> once it has "
      "been unavailable without interruption for <i>T</i><sub>busy</sub> = 10 min. Both thresholds follow "
      "[1].")

    H2("4.3&nbsp;&nbsp;Work engine, work pool and result pool")
    P("The work engine implements the state machine of [1, Fig. 5], reproduced in Fig. 3. On a sub-peer the "
      "work pool holds exactly one job: a new job waits until the current one has completed. On a "
      "super-peer the work pool queues the primary jobs submitted for scheduling. Completed packets are "
      "kept in the result pool for inspection.")
    figure(fig_states(), "States of the work engine. The engine starts and ends every job in "
                         "<i>Hibernated</i>; the busy period <i>T</i><sub>busy</sub> of the monitoring routine "
                         "is 10 min.")
    P("To make <i>Pausing</i> and early termination meaningful, the engine never runs a share as a single "
      "unit. It splits the share into <i>c</i> · <i>k</i> chunks, where <i>c</i> is the number of "
      "cores and <i>k</i> = 4, and runs them in batches of <i>c</i>. Between batches it consults the "
      "monitoring routine. If the peer is unavailable, the engine enters <i>Pausing</i> and re-checks "
      "every 5 s. If the peer becomes busy, it terminates and returns the chunks it has not run as "
      "<i>leftover work</i>. The chunk granularity therefore bounds both the reaction time to a "
      "volunteer reclaiming the machine and the amount of work that may need migrating.")
    P("For safety, a volunteer only executes task types from a registry compiled into the middleware. "
      "Each type supplies four functions: a FLOP estimate <i>est</i>(<i>p</i>), <i>split</i>(<i>p</i>, "
      "<b>w</b>) dividing parameters <i>p</i> according to weights <b>w</b>, <i>run</i>(<i>p</i>), and "
      "<i>merge</i>. The prototype ships two types, a Monte-Carlo estimate of π and a prime count "
      "over an integer range. [1] suggests executing received code with <i>exec</i>(); this was "
      "deliberately not done, because without a sandbox it would hand every member full control of every "
      "volunteer's machine.")

    H2("4.4&nbsp;&nbsp;Global scheduling")
    P("The scheduler follows [1, 2]. For peer <i>i</i> with per-core peak speed "
      "FLOPS<super>Peak</super><sub><i>i</i></sub>, availability <i>a</i><sub><i>i</i></sub> between 0 and 1 "
      "and <i>c</i><sub><i>i</i></sub> cores, the locally available speed is")
    EQ("FLOPS<super>Local</super><sub><i>i</i></sub> = FLOPS<super>Peak</super><sub><i>i</i></sub> "
       "× <i>a</i><sub><i>i</i></sub> × <i>c</i><sub><i>i</i></sub> .")
    P("The peak speed is looked up in BOINC's public CPU performance table, with a default of 50 GFLOPS "
      "per core when the processor is unknown. For a super-peer <i>i</i> with live sub-peers <i>j</i> = 1 "
      "… <i>n</i>, the paper defines the accumulated speed as")
    EQ("FLOPS<super>Total</super><sub><i>i</i></sub> = FLOPS<super>Local</super><sub><i>i</i></sub> + "
       "Σ<sub><i>j</i>=1..<i>n</i></sub> FLOPS<sub><i>j</i></sub> .")
    P("In the implementation every sub-peer reports its own FLOPS<super>Total</super> in its heartbeat. "
      "Eq. (2) is therefore applied recursively: the term contributed by <i>j</i> is the available speed "
      "of <i>j</i>'s whole subtree, which is the capacity a share sent to <i>j</i> will actually be "
      "processed with. For a task <i>t</i> with an estimated cost of <i>est</i><sub><i>t</i></sub> "
      "floating-point operations, the expected completion time and the load of peer <i>i</i> are")
    EQ("FLOPS<super>Load′</super> = <i>est</i><sub><i>t</i></sub> / FLOPS<super>Total</super>, ")
    EQ("FLOPS<super>Load</super><sub><i>i</i></sub> = FLOPS<super>Load′</super> × "
       "FLOPS<super>Local</super><sub><i>i</i></sub> ,", "(5)")
    _eq[0] = 5
    P("which is Eq. (4) of [1] written in its compact form, so each peer's share of the parameters is proportional to its (subtree) speed. If the cost model "
      "is accurate, all peers then finish after about FLOPS<super>Load′</super> seconds. Algorithm 1 "
      "summarises one scheduling step, including the migration of leftover work.")
    algorithm("Algorithm 1&nbsp;&nbsp;RunUnits(type, params, path) on peer <i>i</i>", [
        "W <- [i] + { j in live sub-peers of i : j not in path }",
        "f_w <- FLOPS_Local(i) for i, reported FLOPS_Total(j) for j         # Eqs. (1), (2)",
        "shares <- split(params, f)                                          # Eqs. (3)-(5)",
        "for each w in W in parallel:",
        "    packet_w <- engine(share_w)          if w = i",
        "    packet_w <- task(w, share_w, path+[i]) otherwise",
        "    on failure of w: leftover <- leftover + [share_w]",
        "R <- union of results; L <- union of leftover chunks; H <- peers with status 'completed'",
        "repeat at most 3 times while L non-empty and H non-empty:",
        "    split chunks of L over H in proportion to FLOPS; run; collect as above",
        "return packet(results R, leftover L, participants, per-peer times)",
    ])
    P("Leftover work that cannot be placed in the subtree travels up to the next super-peer inside the "
      "result packet. At the peer where the job was submitted, any remaining chunks are executed "
      "locally before the results are merged. Together with the result packet's completion status, this "
      "implements the <i>task migration</i> of [1].")

    H2("4.5&nbsp;&nbsp;Result packet")
    P("Table 2 lists the fields of the result packet. Fields marked † are additions to the structure "
      "proposed in [1, Sect. 3.5].")
    table([["Field", "Meaning"],
           ["task_id", "identifier of the primary job †"],
           ["sub_peer / super_peer", "identifier of the sender and of the peer the packet is routed to"],
           ["participants", "all peers of the subtree that contributed (only the sender for a leaf)"],
           ["execution_time", "wall-clock time of the sender's part"],
           ["status", "<i>completed</i>, <i>partial</i> (leftover remains) or <i>failed</i>"],
           ["leftover", "chunks not executed, ready for migration"],
           ["results", "raw per-chunk results, merged only at the submitting peer †"],
           ["times", "execution time per participating peer, used to evaluate balance †"],
           ["error", "reason for a failure †"]],
          [100, TEXT_W - 100], "Fields of the result packet.")

    H2("4.6&nbsp;&nbsp;Life cycle of a job")
    P("Fig. 4 traces a job through a two-level tree. Any member may submit a job. The receiving peer, "
      "here the root A, places it in its work pool, computes the shares with Eqs. (1)-(5), runs its own "
      "share on its engine and sends the other shares to its sub-peers. Sub-peer B is itself a "
      "super-peer, so it splits its share again between its own engine and D. Result packets travel back "
      "along the same path. Each super-peer aggregates the packets it receives and migrates any leftover "
      "work before replying. Only the submitting peer merges the raw results into the final answer and "
      "reports each peer's execution time together with their relative standard deviation,")
    EQ("RSD = 100 \u00b7 \u03c3(<i>t</i><sub>1</sub>, \u2026, <i>t</i><sub><i>m</i></sub>) / "
       "\u03bc(<i>t</i><sub>1</sub>, \u2026, <i>t</i><sub><i>m</i></sub>) ,")
    P("which is the balance measure used in [1]. A low RSD means that the scheduler met its goal of "
      "letting all peers finish at the same time.")
    figure(fig_sequence(), "Life cycle of a job submitted to the root A of the tree A\u2192B\u2192D. Solid "
                           "arrows carry work; dashed arrows carry result packets.")

    # 5 ---------------------------------------------------------------------------------
    H1("5&nbsp;&nbsp;Membership and fault tolerance")
    H2("5.1&nbsp;&nbsp;Invitations and message authentication")
    P("In [1] a project grows by sharing an invitation, but the format of an invitation and how members "
      "recognise each other are left open. In the implementation the owner's peer generates a random "
      "project identifier and a 256-bit project key when it starts. An invitation is a string containing "
      "the inviting peer's address, the project identifier and the key. Any member can create one, so "
      "invitations spread the way the paper describes. Every message is signed with HMAC-SHA256 [6] over "
      "its canonical JSON form and a timestamp. A receiver accepts a message only if the signature is "
      "valid under the project key and the timestamp is within five minutes, which limits replay. "
      "Unauthenticated peers receive an error and cause no side effects. This closes a gap in the "
      "original prototype, where any host able to reach the port could register as a super-peer, remove "
      "links or submit work.")

    H2("5.2&nbsp;&nbsp;Liveness")
    P("A sub-peer sends a register message to each of its super-peers every <i>T</i><sub>hb</sub> = 30 s. A "
      "super-peer treats a sub-peer as offline after <i>T</i><sub>stale</sub> = 90 s without a report. "
      "Offline sub-peers get no work, and the scheduler's FLOPS<super>Total</super> excludes them. The "
      "link is deleted only after <i>T</i><sub>prune</sub> = 5 <i>T</i><sub>stale</sub>, so a briefly "
      "disconnected volunteer keeps its place. A subtle defect of the original code was corrected here: "
      "its IP-update routine refreshed the timestamps of every row, which made departed peers look alive "
      "indefinitely.")

    H2("5.3&nbsp;&nbsp;Loop prevention")
    P("A tree must remain acyclic. If a peer joined one of its own descendants, tasks would circulate "
      "forever and the FLOPS reports would inflate without bound. Each peer therefore stores its "
      "<i>ancestor chain</i>: its super-peer, that peer's super-peer, and so on up to the root. The chain "
      "is learned from every join or register acknowledgement. A super-peer <i>s</i> refuses a join from "
      "<i>v</i> if <i>v</i> = <i>s</i> or <i>v</i> appears in <i>s</i>'s chain. Accepting a descendant "
      "<i>d</i> of <i>v</i> as a super-peer would require <i>v</i> to appear in <i>d</i>'s chain, so with "
      "up-to-date chains no cycle can form. Chains may be briefly stale during concurrent failovers, so a "
      "second guard is applied: every task carries the path of peers it has visited. A peer refuses a "
      "task whose path contains it and never forwards work to a sub-peer on the path, so the propagation "
      "of any single task terminates.")

    H2("5.4&nbsp;&nbsp;Recovery from super-peer and root failure")
    P("A tree removes the global SPoF of client-server VC, but every super-peer is still a local SPoF for "
      "its subtree. The implementation recovers as shown in Algorithm 2 and Fig. 5. If a sub-peer cannot "
      "reach its super-peer for <i>T</i><sub>fo</sub> = 2 <i>T</i><sub>stale</sub>, it joins the next "
      "reachable ancestor in its chain and keeps its own subtree, which therefore stays connected. If the "
      "failed peer was the root, there is no ancestor. The orphaned sub-peers then use the sibling list "
      "received in their last acknowledgement: each joins the live sibling with the smallest identifier "
      "that is smaller than its own, and a peer with no smaller live sibling becomes the new root. "
      "Because every join points to a strictly smaller identifier, this step cannot create a cycle. A "
      "network partition may leave several roots, and each part continues to operate on its own.")
    algorithm("Algorithm 2&nbsp;&nbsp;Heartbeat and failover on peer <i>v</i>", [
        "for each super-peer s of v:",
        "    if register(s) succeeds: refresh link; update ancestor chain and siblings from reply",
        "    else if s unreachable for longer than T_fo:",
        "        C <- ancestors of v above s  +  sorted{ siblings u of v under s : id(u) < id(v) }",
        "        for c in C: if join(c) succeeds: drop link to s; return",
        "        if v has no ancestor above s: drop link to s; v becomes a root",
        "prune sub-peers silent for longer than T_prune",
    ])
    figure(fig_failover(), "Recovery examples taken from the integration test. (a) Super-peer B fails. "
                           "(b) After <i>T</i><sub>fo</sub>, D rejoins its grandparent A. (c) When the root "
                           "A fails, the orphans C and D reorganise: D joins C, the smaller identifier, and "
                           "C becomes the root.")

    # 6 ---------------------------------------------------------------------------------
    H1("6&nbsp;&nbsp;Implementation")
    P("The middleware is a Python package (<font face='Courier'>middleware</font>) organised into three "
      "subpackages: <i>network</i> (protocol, security, server and client sockets), <i>compute</i> "
      "(monitor, work engine, scheduler, task registry) and <i>storage</i> (database access and lookup "
      "tables). A single command-line entry point starts a peer, prints invitations, submits jobs and "
      "queries status, and an optional Tk interface offers the same operations. Each peer keeps its state "
      "in a local database, MySQL as in the original prototype or SQLite for volunteers without a "
      "database server. Each thread opens its own connection, because the MySQL connector cannot be "
      "shared between threads. Table 3 lists the schema and Table 4 the main parameters, all of which "
      "can be overridden through environment variables.")
    table([["Table", "Content"],
           ["network_tree", "one row per super-peer/sub-peer link: identifiers, addresses, ports, last contact"],
           ["computing_tree", "per link: last reported available FLOPS and RAM of the sub-peer (subtree)"],
           ["tasks", "every work unit handed out or executed: assignee, status, load (Eq. 5), timings"],
           ["project", "project identifier and key of the project the peer belongs to"],
           ["ancestors", "the peer's chain of super-peers up to the root (Sects. 5.3, 5.4)"]],
          [80, TEXT_W - 80], "Local database schema of a peer.")
    table([["Parameter", "Default", "Role"],
           ["T<sub>mon</sub>", "60 s", "sampling period of the monitoring routine"],
           ["availability threshold", "50 %", "below it the engine pauses [1]"],
           ["minimum free RAM", "10 %", "below it the peer counts as unavailable"],
           ["T<sub>busy</sub>", "600 s", "unavailable this long: terminate, return leftover [1]"],
           ["chunks per core <i>k</i>", "4", "granularity of pausing and migration"],
           ["T<sub>hb</sub>", "30 s", "heartbeat period"],
           ["T<sub>stale</sub> / T<sub>fo</sub> / T<sub>prune</sub>", "90 / 180 / 450 s",
            "offline mark / failover / deletion of a link"],
           ["migration rounds", "3", "attempts to place leftover work inside a subtree"],
           ["message validity", "300 s", "maximum age of a signed message"]],
          [118, 70, TEXT_W - 188], "Main parameters and their defaults.")

    # 7 ---------------------------------------------------------------------------------
    H1("7&nbsp;&nbsp;Validation")
    H2("7.1&nbsp;&nbsp;Functional tests")
    P("The test suite has 15 unit tests and 7 integration tests. The unit tests cover proportional "
      "splitting, the correctness of split and merge for both task types, Eqs. (3) and (5), the "
      "relative standard deviation, and the signing and invitation code, including tampered, expired and "
      "foreign messages. The integration tests start five independent peer processes, A to E, that form "
      "the tree A→{B, C}, B→D, C→E purely through invitations. They then check the scenarios "
      "in Table 5. All 22 tests pass.")
    table([["Scenario", "Expected behaviour", "Verified by"],
           ["Tree formation", "links on both sides; B reports the FLOPS of its subtree to A (Eq. 2)",
            "status of A, B and D"],
           ["Job on the tree", "every peer participates; correct result",
            "π(2·10<super>5</super>) = 17,984"],
           ["Busy volunteer", "E (availability 20 %) terminates with leftover; work migrated; no sample lost",
            "task table of C; result"],
           ["Outsider", "requests without the key, or unsigned, are rejected without effect", "error replies"],
           ["Loop", "a join from an ancestor is refused", "ack with ok = false"],
           ["Super-peer failure", "D rejoins its grandparent A; chain becomes [A]", "status of A and D"],
           ["Root failure", "D joins C; C becomes the root; jobs still run",
            "π(5·10<super>4</super>) = 5,133"]],
          [76, 230, TEXT_W - 306], "Integration scenarios (tests/test_network.py).")

    H2("7.2&nbsp;&nbsp;A small measured experiment")
    P("To illustrate the end-to-end behaviour we ran four peers in the tree A→{B, C}, B→D on a single "
      "host (Apple M5, 10 cores, 24 GB RAM) and submitted three jobs to the root A. At submission time "
      "A estimated FLOPS<super>Local</super><sub>A</sub> = %.1f GFLOPS and FLOPS<super>Total</super><sub>A</sub>"
      " = %.1f GFLOPS. B's heartbeat reported %.1f GFLOPS for its subtree {B, D} and C reported %.1f GFLOPS. "
      "These are estimates from Eq. (1) with the default peak speed, because the CPU table lookup was not "
      "installed. Table 6 reports the outcome."
      % (DATA["A_flops"], DATA["A_total"], dict(DATA["subs"])["B"], dict(DATA["subs"])["C"]))
    rows = [["Job", "Result", "Wall time", "Per-peer engine time (s)", "RSD"]]
    names = {"count_primes": "prime count", "monte_carlo_pi": "π (Monte Carlo)"}
    for r in runs:
        if r["task"] == "count_primes":
            job = "%s [0, %s)" % (names[r["task"]], "{:,}".format(r["params"]["end"]))
            res = "{:,}".format(r["result"]["count"])
        else:
            job = "%s, %s samples" % (names[r["task"]], "{:,}".format(r["params"]["samples"]))
            res = "%.5f" % r["result"]["pi"]
        times = ", ".join("%s %.2f" % (k, v) for k, v in sorted(r["peer_times"].items()))
        rows.append([job, res, "%.2f s" % r["wall"], times, "%.1f %%" % r["rsd"]])
    table(rows, [118, 56, 46, TEXT_W - 262, 42],
          "Jobs submitted to A. All completed with all four peers participating. The prime counts equal "
          "the known values π(2·10<super>6</super>) = 148,933 and π(5·10<super>6</super>) = "
          "348,513.")
    P("All results are correct and every job used all four peers. The balance is uneven, however, and "
      "the reasons are instructive. First, all peers share one processor, and each runs a pool with as "
      "many workers as there are cores. Engine times therefore reflect contention between peers rather "
      "than the capacity of independent machines, and the availability, and hence the FLOPS, each peer "
      "reports changes from one moment to the next. Second, and more fundamentally, the scheduler can only "
      "be as fair as the task's cost model. The prime-count task is split by the <i>length</i> of the "
      "integer range, yet trial division of an integer <i>n</i> costs O(√<i>n</i>). The peer that "
      "receives the highest sub-range, D in this tree, gets the most expensive work, and its engine time "
      "grows with the job size (RSD 7.3 % and then 49.3 %). A split that equalises the cumulative cost, "
      "which grows as <i>x</i><super>3/2</super>, rather than the range length would "
      "remove this bias. These measurements are not a performance evaluation. Speedup and efficiency at "
      "scale were studied by simulation in [1], and assessing them on real, distributed volunteers is the "
      "natural next step.")

    # 8 ---------------------------------------------------------------------------------
    H1("8&nbsp;&nbsp;Limitations and future work")
    bullets([
        "<b>Result verification.</b> Every member holds the project key, so a dishonest member can "
        "return wrong results. Replication with voting [3] or spot-checking [8] should be added at the "
        "scheduler.",
        "<b>Confidentiality and sandboxing.</b> Messages are authenticated but not encrypted. Arbitrary "
        "project code requires an isolated execution environment such as a virtual machine or container, "
        "as [1] anticipates. Until then, only built-in task types run.",
        "<b>Cost models.</b> Section 7.2 shows that balance depends on <i>est</i> and <i>split</i> "
        "reflecting the true cost. Cost-aware splitting, or adapting shares from measured per-peer times, "
        "would make the scheduler robust to inaccurate models.",
        "<b>Churn prediction.</b> As suggested in [1], predicting availability would let super-peers "
        "avoid assigning work to volunteers likely to leave, reducing migration.",
        "<b>Overlay quality.</b> The invitation tree is not rebalanced. Very deep or very unbalanced "
        "trees increase latency and concentrate load on a few super-peers.",
        "<b>Heterogeneous devices.</b> GPU and mobile support, discussed in [1], are not yet implemented.",
    ])

    # 9 ---------------------------------------------------------------------------------
    H1("9&nbsp;&nbsp;Conclusion")
    P("We have presented a working implementation of the peer-to-peer volunteer computing framework of "
      "[1]. It realises the monitoring routine, the four-state work engine, the FLOPS-proportional global "
      "scheduler and task migration described there. It adds what a real deployment needs and the design "
      "leaves open: authenticated membership through invitations, loop-free overlay maintenance, and "
      "automatic recovery when a super-peer or the root fails. Integration tests with independent peer "
      "processes show that jobs are completed correctly across a multi-level tree, survive busy and "
      "failing volunteers, and that the overlay heals itself. The prototype thus moves the framework from "
      "simulation towards deployment and provides a basis for evaluating it on real volunteer machines.")

    H1("References")
    refs = [
        "E. Saleh and B. S. Chandrasekar, “Development of a new framework for high performance volunteer "
        "computing,” <i>International Journal of Information Technology</i>, 2024. "
        "doi:10.1007/s41870-024-02278-y.",
        "E. Saleh and C. Shastry, “A new approach for global task scheduling in volunteer computing "
        "systems,” <i>International Journal of Information Technology</i>, 2022. "
        "doi:10.1007/s41870-022-01090-w.",
        "D. P. Anderson, “BOINC: A platform for volunteer computing,” <i>Journal of Grid "
        "Computing</i>, vol. 18, pp. 99–122, 2020.",
        "D. P. Anderson, “Globally scheduling volunteer computing,” <i>Future Internet</i>, vol. 13, "
        "no. 9, 2021.",
        "N. Kopal, <i>Secure Volunteer Computing for Distributed Cryptanalysis</i>, PhD thesis, University "
        "of Kassel, 2018.",
        "H. Krawczyk, M. Bellare and R. Canetti, “HMAC: Keyed-hashing for message authentication,” "
        "RFC 2104, IETF, 1997.",
        "GWA-T-13 Materna workload traces, Grid Workloads Archive, TU Delft.",
        "L. F. G. Sarmenta, “Sabotage-tolerance mechanisms for volunteer computing systems,” "
        "<i>Future Generation Computer Systems</i>, vol. 18, no. 4, pp. 561–572, 2002.",
        "E. K. Lua, J. Crowcroft, M. Pias, R. Sharma and S. Lim, “A survey and comparison of "
        "peer-to-peer overlay network schemes,” <i>IEEE Communications Surveys &amp; Tutorials</i>, "
        "vol. 7, no. 2, pp. 72–93, 2005.",
        "B. Yang and H. Garcia-Molina, “Designing a super-peer network,” in <i>Proc. 19th "
        "International Conference on Data Engineering (ICDE)</i>, pp. 49–60, 2003.",
    ]
    for i, r in enumerate(refs, 1):
        P("[%d]&nbsp;&nbsp;%s" % (i, r), "ref")

    doc = BaseDocTemplate(OUT, pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN, topMargin=22 * mm,
                          bottomMargin=20 * mm, title="Design and Implementation of a Peer-to-Peer Middleware "
                          "for High-Performance Volunteer Computing", author="Ehab Saleh",
                          subject="Technical report", creator="docs/paper/make_pdf.py")
    frame = Frame(MARGIN, 20 * mm, TEXT_W, PAGE_H - 42 * mm, id="f", leftPadding=0, rightPadding=0,
                  topPadding=0, bottomPadding=0)
    doc.addPageTemplates([PageTemplate(id="p", frames=[frame], onPage=on_page)])
    doc.build(story)
    print("wrote", OUT)


if __name__ == "__main__":
    build()
