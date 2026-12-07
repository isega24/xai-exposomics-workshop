#!/usr/bin/env python3
"""Build slides/xai_exposomics.pptx from slides/template.pptx and slides/figures/.

Idempotent: every run starts from the untouched template, so a change to the guion, a
figure or this file is applied by running the script again. The template's own slides
only lend their decoration (title rule, corner circles, footer rules, text styles) and
are dropped from the output.

Design rules (guion.md, section 1): one idea per slide, a figure carries it, and the
talking points go to the speaker notes, each note opening with the minutes of the slide
and the Part 1 clock. Every text box is checked against its box size with the deck font
metrics, and text boxes may not overlap each other or a figure. Every number the deck
quotes from the simulation is read from numbers.json; the deck records a digest of the
figures and numbers it was built from, and the saved file is reopened to check that each
registered number reached the slides or the notes.

Run:  python scripts/make_figures.py && python scripts/build_deck.py
Check: python scripts/build_deck.py --check   (the deck on disk still quotes numbers.json)
"""
import copy
import hashlib
import json
import pathlib
import sys

from matplotlib import font_manager
from PIL import Image, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt
from lxml import etree

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from figures.explain import MODELS, NAME_Y, SPECTRUM  # noqa: E402  (where the spectrum draws its names)

ROOT = pathlib.Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "slides" / "template.pptx"
FIGURES = ROOT / "slides" / "figures"
DECK = ROOT / "slides" / "xai_exposomics.pptx"
NUM = json.loads((FIGURES / "numbers.json").read_text())

NAVY, TEAL, TERRA, SAND, GREY = "192F44", "497B77", "C4674C", "D3C7B5", "5B6C7C"
SAND_LIGHT, WHITE = "F1ECE3", "FFFFFF"
BODY_FONT, HEAD_FONT = "Aptos", "Aptos Display"
DECOR = ("Rectangle 1", "Oval 2", "Oval 3", "Rectangle 4", "Rectangle 5", "TextBox 6")
BODY = (0.62, 1.95, 12.1, 4.95)          # x, y, w, h of the content area under the subtitle
FORMULA_TOP = 5.85                       # where the formula strip of a toolbox slide starts
TITLE_W = 10.9                           # titles stop before the corner circles
PART_MINUTES = {"Part 1 · Theory": 45, "Part 2 · Applied": 45, "Q&A": 15}

# (number, roadmap name, roadmap descriptor, section-break title, section-break subtitle)
BLOCKS = [
    ("01", "ML basics", "imbalance and missing values",
     "Machine-learning basics", "Two tasks, two headaches: imbalance and missing values."),
    ("02", "Metrics", "what accuracy hides",
     "Metrics beyond accuracy", "One number hides the cases you care about."),
    ("03", "Explainability", "boxes and families",
     "Explainability", "Why we explain, and how to place any method."),
    ("04", "Toolbox", "one picture per method",
     "The toolbox", "Five methods, one picture and one formula each."),
    ("05", "Exposomics", "where defaults break",
     "Exposomics specialisation", "Where the default assumptions break."),
    ("06", "Trust", "checks before believing",
     "Trustworthy explanations", "The checks to run before you believe one."),
]


# ---------------------------------------------------------------------------
# Text metrics. Where Aptos is missing (LibreOffice on Linux, Google Slides), it falls back
# to a wider sans, Noto Sans here, so text is measured with Noto Sans when it is installed:
# whatever fits with it also fits with Aptos. Otherwise Carlito (Calibri metrics) plus 15%.
# ---------------------------------------------------------------------------
_NOTO = font_manager.findfont(font_manager.FontProperties(family="Noto Sans"), fallback_to_default=False) \
    if any(f.name == "Noto Sans" for f in font_manager.fontManager.ttflist) else None
_CARLITO = {bold: font_manager.findfont(font_manager.FontProperties(family=["Carlito", "DejaVu Sans"],
                                                                    weight="bold" if bold else "normal"))
            for bold in (False, True)}
_LINE = 1.2                              # line height as a multiple of the font size


def _font(size, bold):
    if _NOTO:
        font = ImageFont.truetype(_NOTO, size=int(size * 10))
        if "wght" in _NOTO:
            font.set_variation_by_name("Bold" if bold else "Regular")
        return font, 1.0
    return ImageFont.truetype(_CARLITO[bold], size=int(size * 10)), 1.15


def text_width(text, size, bold=False):
    font, factor = _font(size, bold)
    return font.getlength(text) / 10 / 72 * factor


def line_count(text, size, bold, width):
    lines = 0
    for paragraph in text.split("\n"):
        words, current = paragraph.split(" "), ""
        lines += 1
        for word in words:
            trial = f"{current} {word}".strip()
            if text_width(trial, size, bold) <= width or not current:
                current = trial
            else:
                lines, current = lines + 1, word
    return lines


def check_fit(where, text, size, bold, w, h, max_lines=None):
    lines = line_count(text, size, bold, w)
    need = lines * size * _LINE / 72
    if need > h + 1e-6 or (max_lines and lines > max_lines):
        raise ValueError(f"{where}: {text!r} needs {lines} line(s), {need:.2f} in, box is {w:.2f} x {h:.2f} in")


# ---------------------------------------------------------------------------
# Shape helpers
# ---------------------------------------------------------------------------
def by_name(slide, name):
    return next(sh for sh in slide.shapes if sh.name == name)


def style(run, size, color, bold=False, font=BODY_FONT):
    run.font.size, run.font.bold, run.font.name = Pt(size), bold, font
    run.font.color.rgb = RGBColor.from_string(color)


def set_text(shape, text, size=None, w=None, h=None, max_lines=1):
    """Replace a template box's text, keeping the formatting of its first run."""
    if w is not None:
        shape.width = Inches(w)
    if h is not None:
        shape.height = Inches(h)
    tf = shape.text_frame
    first = tf.paragraphs[0]
    for p in tf.paragraphs[1:]:
        p._p.getparent().remove(p._p)
    for r in first.runs[1:]:
        r._r.getparent().remove(r._r)
    run = first.runs[0]
    lines = text.split("\n")
    run.text = lines[0]
    if size:
        run.font.size = Pt(size)
    for extra in lines[1:]:
        p = copy.deepcopy(first._p)
        tf._txBody.append(p)
        p.findall(".//{http://schemas.openxmlformats.org/drawingml/2006/main}t")[0].text = extra
    # Template boxes are sized to one tight line and grow with their text, so only the line
    # count is checked, unless the caller sets a height for a multi-line box.
    height = Emu(shape.height).inches if h is not None else 99
    width = Emu(shape.width - tf.margin_left - tf.margin_right).inches
    check_fit(shape.name, text, run.font.size.pt, bool(run.font.bold), width, height,
              max_lines=max_lines * len(lines))


def add_text(slide, x, y, w, h, text, size, color, bold=False, font=BODY_FONT, align=PP_ALIGN.LEFT,
             anchor=MSO_ANCHOR.TOP):
    check_fit(f"text at ({x}, {y})", text, size, bold, w, h)
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    for i, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        style(p.add_run(), size, color, bold, font)
        p.runs[0].text = line
    return tb


def add_shape(slide, kind, x, y, w, h, fill, line=None, text=None, size=14, color=WHITE, bold=True):
    sh = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.shadow.inherit = False
    if fill:
        sh.fill.solid()
        sh.fill.fore_color.rgb = RGBColor.from_string(fill)
    else:
        sh.fill.background()
    if line:
        sh.line.color.rgb = RGBColor.from_string(line)
        sh.line.width = Pt(1.25)
    else:
        sh.line.fill.background()
    if text is not None:
        check_fit(f"shape at ({x}, {y})", text, size, bold, w - 0.1, h)
        tf = sh.text_frame
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        style(p.add_run(), size, color, bold)
        p.runs[0].text = text
    return sh


def add_picture(slide, name, x, y, w, h, valign="middle"):
    path = FIGURES / name
    pw, ph = Image.open(path).size
    k = min(w / pw, h / ph)
    fw, fh = pw * k, ph * k
    top = y + (h - fh) / 2 if valign == "middle" else y
    return slide.shapes.add_picture(str(path), Inches(x + (w - fw) / 2), Inches(top), Inches(fw), Inches(fh))


def add_check(slide, x, y, d):
    """A white check mark drawn as a polyline inside a d x d square at (x, y)."""
    pts = [(x + 0.24 * d, y + 0.52 * d), (x + 0.43 * d, y + 0.70 * d), (x + 0.76 * d, y + 0.32 * d)]
    builder = slide.shapes.build_freeform(Inches(pts[0][0]), Inches(pts[0][1]), scale=1.0)
    builder.add_line_segments([(Inches(px), Inches(py)) for px, py in pts[1:]], close=False)
    sh = builder.convert_to_shape()
    sh.fill.background()
    sh.line.color.rgb = RGBColor.from_string(WHITE)
    sh.line.width = Pt(3.5)
    sh.shadow.inherit = False


_P = "http://schemas.openxmlformats.org/presentationml/2006/main"


def click_steps(slide, steps):
    """Animate a slide click by click: steps is a list of (show, hide) shape lists.

    Each click makes its `show` shapes appear and its `hide` shapes disappear, at once. A
    shape shown by some step starts hidden. Written as plain PresentationML appear/disappear
    effects, which PowerPoint, OnlyOffice and LibreOffice play.
    """
    ids = iter(range(3, 10_000))

    def effect(shape, show, first):
        cls, val = ("entr", "visible") if show else ("exit", "hidden")
        node = "clickEffect" if first else "withEffect"
        return (f'<p:par><p:cTn id="{next(ids)}" presetID="1" presetClass="{cls}" presetSubtype="0" '
                f'fill="hold" grpId="0" nodeType="{node}"><p:stCondLst><p:cond delay="0"/></p:stCondLst>'
                f'<p:childTnLst><p:set><p:cBhvr><p:cTn id="{next(ids)}" dur="1" fill="hold"><p:stCondLst>'
                f'<p:cond delay="0"/></p:stCondLst></p:cTn><p:tgtEl><p:spTgt spid="{shape.shape_id}"/>'
                f'</p:tgtEl><p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst>'
                f'</p:cBhvr><p:to><p:strVal val="{val}"/></p:to></p:set></p:childTnLst></p:cTn></p:par>')

    clicks = []
    for show, hide in steps:
        effects = [effect(sh, True, i == 0) for i, sh in enumerate(show)]
        effects += [effect(sh, False, not effects and i == 0) for i, sh in enumerate(hide)]
        clicks.append(f'<p:par><p:cTn id="{next(ids)}" fill="hold"><p:stCondLst><p:cond delay="indefinite"/>'
                      f'</p:stCondLst><p:childTnLst><p:par><p:cTn id="{next(ids)}" fill="hold"><p:stCondLst>'
                      f'<p:cond delay="0"/></p:stCondLst><p:childTnLst>{"".join(effects)}</p:childTnLst>'
                      f'</p:cTn></p:par></p:childTnLst></p:cTn></p:par>')
    xml = (f'<p:timing xmlns:p="{_P}"><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" '
           f'nodeType="tmRoot"><p:childTnLst><p:seq concurrent="1" nextAc="seek"><p:cTn id="2" '
           f'dur="indefinite" nodeType="mainSeq"><p:childTnLst>{"".join(clicks)}</p:childTnLst></p:cTn>'
           f'<p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond>'
           f'</p:prevCondLst><p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl>'
           f'</p:cond></p:nextCondLst></p:seq></p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>')
    timing = etree.fromstring(xml)
    sld = slide._element
    anchor = sld.find(qn("p:clrMapOvr"))
    (anchor if anchor is not None else sld.find(qn("p:cSld"))).addnext(timing)


def check_overlaps(slide, index):
    """Text boxes may not overlap each other or a picture (decoration is exempt)."""
    boxes = []
    for sh in slide.shapes:
        if sh.name in DECOR:
            continue
        kind = "pic" if sh.shape_type == 13 else ("text" if sh.shape_type == 17 else None)
        if kind:
            l, t = Emu(sh.left).inches, Emu(sh.top).inches
            boxes.append((kind, sh.name, l, t, l + Emu(sh.width).inches, t + Emu(sh.height).inches))
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            if a[0] == "pic" and b[0] == "pic":
                continue
            if a[2] < b[4] - 0.01 and b[2] < a[4] - 0.01 and a[3] < b[5] - 0.01 and b[3] < a[5] - 0.01:
                raise ValueError(f"slide {index}: {a[1]} overlaps {b[1]}")


def inputs_digest():
    """sha256 over numbers.json and every figure, in name order: what the deck is built from."""
    digest = hashlib.sha256()
    for path in [FIGURES / "numbers.json"] + sorted(FIGURES.glob("*.png")):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return f"sha256:{digest.hexdigest()}"


def check_inputs(path):
    """Fail when the deck was built from other figures or numbers than the ones on disk.

    The digest covers every figure and numbers.json, including the numbers printed inside a
    figure, which no text scan can read: whatever changed, the deck that quotes it is stale.
    """
    stored = (Presentation(str(path)).core_properties.keywords or "").strip()
    if stored != f"deck-inputs: {inputs_digest()}":
        raise SystemExit(f"{path.relative_to(ROOT)} was built from other figures or numbers; "
                         f"run python scripts/build_deck.py")


def deck_text(path):
    """Every text frame of a saved deck: slide text and speaker notes."""
    prs = Presentation(str(path))
    parts = []
    for slide in prs.slides:
        parts += [sh.text_frame.text for sh in slide.shapes if sh.has_text_frame]
        if slide.has_notes_slide:
            parts.append(slide.notes_slide.notes_text_frame.text)
    return "\n".join(parts)


def check_claims(path, claims):
    """Fail when the deck does not quote the numbers that numbers.json holds.

    Each claim is a fragment built from numbers.json that the slides or the notes must
    contain verbatim. A rebuild derives the prose from the same file, so this fires when the
    deck on disk predates the figures (the --check path), or when the prose stops printing a
    derived number; either way the build refuses to call the deck consistent.
    """
    text = deck_text(path)
    missing = [(label, value) for label, value in claims if value not in text]
    if missing:
        detail = "\n".join(f"  {label}: {value!r} is not in the deck" for label, value in missing)
        raise SystemExit(f"{path.relative_to(ROOT)} disagrees with slides/figures/numbers.json:\n{detail}")


# ---------------------------------------------------------------------------
# The deck
# ---------------------------------------------------------------------------
class Deck:
    def __init__(self):
        self.prs = Presentation(str(TEMPLATE))
        self.src = list(self.prs.slides)
        self.layout = self.src[0].slide_layout
        self.clock = 0.0
        self.block = 0
        self.sub = None                  # the subsection shown next to the block in the label

    def _new(self, source, names):
        slide = self.prs.slides.add_slide(self.layout)
        for sh in list(slide.shapes):
            sh._element.getparent().remove(sh._element)
        for name in names:
            slide.shapes._spTree.append(copy.deepcopy(by_name(self.src[source], name)._element))
        return slide

    def _notes(self, slide, minutes, text):
        if minutes is None:
            head = "[Part 2 and close]"
        else:
            self.clock += minutes
            m, s = divmod(round(self.clock * 60), 60)
            head = f"[{minutes:g} min · Part 1 clock {m}:{s:02d} of {PART_MINUTES['Part 1 · Theory']}:00]"
        slide.notes_slide.notes_text_frame.text = f"{head}\n{text}"

    def section(self, sub):
        """Name the subsection the next content slides belong to (None for none)."""
        self.sub = sub

    def _content(self, title, subtitle):
        slide = self._new(4, DECOR + ("TextBox 7", "TextBox 8"))
        set_text(by_name(slide, "TextBox 7"), title, w=TITLE_W)
        set_text(by_name(slide, "TextBox 8"), subtitle, w=TITLE_W)
        if self.block:
            # Where we are: the block, and the subsection when there is one, beside the title rule.
            num, name = BLOCKS[self.block - 1][0], BLOCKS[self.block - 1][3]
            label = f"{num} · {name.upper()}" + (f"  ›  {self.sub}" if self.sub else "")
            add_text(slide, 1.85, 0.3, 9.5, 0.27, label, 12, TEAL, bold=True)
        return slide

    # -- slide kinds -----------------------------------------------------------
    def title(self, minutes, notes):
        slide = self._new(0, [sh.name for sh in self.src[0].shapes])
        set_text(by_name(slide, "TextBox 7"),
                 "eXplainable Artificial Intelligence (XAI)\nfor making predictions in exposomics",
                 size=36, w=11.0, h=1.35)
        by_name(slide, "TextBox 8").top = Inches(3.35)
        set_text(by_name(slide, "TextBox 8"),
                 "Session 10 · Multi-Omics Data Integration in Human Exposome Studies Workshop Series (ISGlobal)",
                 size=16, w=11.0)
        by_name(slide, "TextBox 12").top = Inches(5.15)
        set_text(by_name(slide, "TextBox 12"), "María Arteaga Jover\nIván Sevillano", w=4.5, h=0.7)
        by_name(slide, "TextBox 13").top = Inches(5.95)
        set_text(by_name(slide, "TextBox 13"),
                 "Dept. of Computer Science and AI, University of Granada · ISGlobal\n"
                 "DaSCI, University of Granada · isevillano@go.ugr.es",
                 size=15, w=7.4, h=0.62)
        by_name(slide, "TextBox 14").top = Inches(6.7)
        set_text(by_name(slide, "TextBox 14"), "2 December 2026 · 16:00–18:00 CET · Google Meet", w=6.9)
        self._notes(slide, minutes, notes)

    def roadmap(self, minutes, notes):
        slide = self._content("Two hours, two parts",
                              "From ML basics to reading an explanation critically, on simulated cohorts.")
        x0, y0, total_w = BODY[0], 2.25, BODY[2]
        total = sum(PART_MINUTES.values())
        fills = {"Part 1 · Theory": TEAL, "Part 2 · Applied": TERRA, "Q&A": SAND}
        who = {"Part 1 · Theory": "Iván Sevillano", "Part 2 · Applied": "María Arteaga Jover", "Q&A": "everyone"}
        x = x0
        for label, mins in PART_MINUTES.items():
            w = total_w * mins / total - 0.08
            add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y0, w, 0.7, fills[label],
                      text=f"{label} · {mins} min", size=17, color=NAVY if label == "Q&A" else WHITE)
            add_text(slide, x, y0 + 0.8, w, 0.3, who[label], 14, GREY, align=PP_ALIGN.CENTER)
            x += w + 0.08
        add_text(slide, x0, 3.75, 6.0, 0.35, "Part 1 in six blocks", 16, TEAL, bold=True)
        col = total_w / len(BLOCKS)
        for i, (num, name, desc, *_rest) in enumerate(BLOCKS):
            cx = x0 + i * col + col / 2
            add_shape(slide, MSO_SHAPE.OVAL, cx - 0.4, 4.3, 0.8, 0.8, TERRA if i % 2 else TEAL,
                      text=num, size=17)
            add_text(slide, x0 + i * col + 0.05, 5.25, col - 0.1, 0.38, name, 19, NAVY, bold=True,
                     align=PP_ALIGN.CENTER)
            add_text(slide, x0 + i * col + 0.05, 5.68, col - 0.1, 0.6, desc, 15, GREY, align=PP_ALIGN.CENTER)
        self._notes(slide, minutes, notes)

    def divider(self, minutes, notes):
        num, _, _, title, subtitle = BLOCKS[self.block]
        slide = self._new(2, DECOR + ("TextBox 7", "TextBox 8", "TextBox 9"))
        set_text(by_name(slide, "TextBox 7"), num, w=1.25)
        set_text(by_name(slide, "TextBox 8"), title, w=9.6)
        set_text(by_name(slide, "TextBox 9"), subtitle, w=9.6)
        for i in range(len(BLOCKS)):
            done, now = i < self.block, i == self.block
            add_shape(slide, MSO_SHAPE.OVAL, 2.05 + i * 0.62, 4.55, 0.44, 0.44,
                      TERRA if now else (TEAL if done else None), line=None if (now or done) else SAND,
                      text=BLOCKS[i][0], size=11, color=WHITE if (now or done) else GREY)
        self.block += 1
        self.sub = None
        self._notes(slide, minutes, notes)

    def figure(self, title, subtitle, fig, minutes, notes, box=BODY, side=(), formula=None, reveal=None,
               reveal_text=None):
        """A figure slide. reveal=(png, box) adds a second picture that appears on the first click;
        reveal_text=(x, y, w, h, text, size, color, bold) does the same with a line of text."""
        slide = self._content(title, subtitle)
        if formula:
            # The figure gives up the bottom of the content area to one formula strip.
            box = (*box[:3], FORMULA_TOP - 0.1 - box[1])
            add_picture(slide, f"formula_{formula}.png", BODY[0], FORMULA_TOP, BODY[2],
                        BODY[1] + BODY[3] - FORMULA_TOP, valign="top")
        add_picture(slide, fig, *box)
        for x, y, w, h, text, size, color, bold in side:
            add_text(slide, x, y, w, h, text, size, color, bold=bold, font=HEAD_FONT if size >= 40 else BODY_FONT)
        if reveal:
            click_steps(slide, [([add_picture(slide, reveal[0], *reveal[1])], [])])
        if reveal_text:
            x, y, w, h, text, size, color, bold = reveal_text
            click_steps(slide, [([add_text(slide, x, y, w, h, text, size, color, bold=bold)], [])])
        self._notes(slide, minutes, notes)
        return slide

    def spectrum(self, title, subtitle, minutes, notes):
        """The white-to-black spectrum; each click bolds one model and shows its example."""
        slide = self._content(title, subtitle)
        top, k = 1.95, BODY[2] / SPECTRUM[0]
        add_picture(slide, "explain_spectrum.png", BODY[0], top, BODY[2], SPECTRUM[1] * k)
        steps, previous = [], []
        for name, x in MODELS:
            cx, base = BODY[0] + x * k, top + (SPECTRUM[1] - NAME_Y) * k
            w = text_width(name, 17, bold=True) + 0.3
            chip = add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, cx - w / 2, base - 0.33, w, 0.42, SAND_LIGHT,
                             line=TERRA, text=name, size=17, color=TERRA)
            example = add_picture(slide, f"explain_model_{name.replace(' ', '_')}.png", 2.6, 4.6, 8.1, 2.3)
            steps.append(([chip, example], previous))
            previous = [chip, example]
        click_steps(slide, steps)
        self._notes(slide, minutes, notes)

    def checklist(self, title, subtitle, items, minutes, notes):
        slide = self._content(title, subtitle)
        col_w, row_h = 5.75, 1.45
        for i, item in enumerate(items):
            x = BODY[0] + 0.1 + (i % 2) * (col_w + 0.4)
            y = 2.25 + (i // 2) * row_h
            add_shape(slide, MSO_SHAPE.OVAL, x, y, 0.62, 0.62, TEAL)
            add_check(slide, x, y, 0.62)
            add_text(slide, x + 0.85, y - 0.04, col_w - 0.95, 0.75, item, 20, NAVY, bold=True,
                     anchor=MSO_ANCHOR.MIDDLE)
        self._notes(slide, minutes, notes)

    def steps(self, title, subtitle, steps, footer, link, minutes, notes):
        slide = self._content(title, subtitle)
        col = BODY[2] / len(steps)
        for i, (head, body) in enumerate(steps):
            cx = BODY[0] + i * col + col / 2
            add_shape(slide, MSO_SHAPE.OVAL, cx - 0.4, 2.45, 0.8, 0.8, TEAL if i % 2 == 0 else TERRA,
                      text=str(i + 1), size=22)
            if i < len(steps) - 1:
                conn = slide.shapes.add_connector(1, Inches(cx + 0.55), Inches(2.85), Inches(cx + col - 0.55), Inches(2.85))
                conn.line.color.rgb = RGBColor.from_string(SAND)
                conn.line.width = Pt(2)
            add_text(slide, BODY[0] + i * col + 0.1, 3.5, col - 0.2, 0.4, head, 20, NAVY, bold=True,
                     align=PP_ALIGN.CENTER)
            add_text(slide, BODY[0] + i * col + 0.1, 3.95, col - 0.2, 0.75, body, 16, GREY, align=PP_ALIGN.CENTER)
        add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, BODY[0] + 1.0, 5.15, BODY[2] - 2.0, 0.85, SAND_LIGHT,
                  text=footer, size=19, color=NAVY)
        add_text(slide, BODY[0], 6.35, BODY[2], 0.35, link, 14, GREY, align=PP_ALIGN.CENTER)
        self._notes(slide, minutes, notes)

    def part2(self, notes):
        slide = self._new(2, DECOR + ("TextBox 8", "TextBox 9"))
        for name in ("TextBox 8", "TextBox 9"):
            by_name(slide, name).left = Inches(0.72)
        set_text(by_name(slide, "TextBox 8"), "Part 2 · Applied", w=10.5)
        set_text(by_name(slide, "TextBox 9"), "María Arteaga Jover", w=10.5)
        add_text(slide, 0.74, 3.42, 10.5, 0.3,
                 "University of Granada / ISGlobal", 16, GREY)
        add_text(slide, 0.74, 3.95, 10.5, 0.3,
                 "https://github.com/isega24/xai-exposomics-workshop", 14, GREY)
        add_text(slide, 0.74, 4.55, 10.5, 0.75,
                 "Imbalanced regression, relevance-aware metrics, missing data,\nand an applied example on exposome data.",
                 17, GREY)
        self._notes(slide, None, notes)

    def takeaways(self, messages, notes):
        slide = self._content("Take-home messages", "If it does not change how you read an explanation, cut it.")
        n, gap = len(messages), 0.2
        w = (BODY[2] - gap * (n - 1)) / n
        for i, msg in enumerate(messages):
            x = BODY[0] + i * (w + gap)
            add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, 2.2, w, 2.75, SAND_LIGHT)
            add_shape(slide, MSO_SHAPE.OVAL, x + 0.25, 2.45, 0.62, 0.62, TERRA if i % 2 else TEAL,
                      text=str(i + 1), size=18)
            add_text(slide, x + 0.25, 3.35, w - 0.45, 1.4, msg, 19, NAVY, bold=True)
        self._notes(slide, None, notes)

    def thanks(self, notes):
        slide = self._new(10, DECOR + ("TextBox 7", "TextBox 8", "TextBox 9", "TextBox 10"))
        by_name(slide, "TextBox 9").top = Inches(4.3)
        set_text(by_name(slide, "TextBox 9"),
                 "Iván Sevillano · isevillano@go.ugr.es\n"
                 "María Arteaga Jover",
                 w=8.0, h=0.62)
        by_name(slide, "TextBox 10").top = Inches(5.05)
        set_text(by_name(slide, "TextBox 10"),
                 "University of Granada · DaSCI · ISGlobal · Session 10 of the Exposome Workshop Series", w=10.0)
        self._notes(slide, None, notes)

    def save(self):
        lst = self.prs.slides._sldIdLst
        for sid in list(lst)[:len(self.src)]:
            self.prs.part.drop_rel(sid.rId)
            lst.remove(sid)
        for i, slide in enumerate(self.prs.slides, start=1):
            number = by_name(slide, "TextBox 6")
            number.left, number.width = Inches(12.43), Inches(0.6)
            number.text_frame.paragraphs[0].alignment = PP_ALIGN.RIGHT
            number.text_frame.paragraphs[0].runs[0].text = str(i)
            check_overlaps(slide, i)
        self.prs.core_properties.keywords = f"deck-inputs: {inputs_digest()}"
        self.prs.save(str(DECK))
        return len(self.prs.slides), self.clock


def euro(x):
    """Euros with a real minus sign, as the game figure prints them: €24, −€4."""
    return f"−€{abs(x):.0f}" if x < 0 else f"€{x:.0f}"


def pct(x):
    return f"{x:.0%}"


def and_list(names):
    return ", ".join(names[:-1]) + " and " + names[-1]


def claims():
    """Every simulation number the deck prints, as the fragment its prose or notes use.

    check_claims fails when one of these does not appear verbatim in the saved deck, so a
    formatter that drifts from the text, or a sentence that stops printing a derived number,
    fails the build instead of leaving a slide that contradicts its own figure.
    """
    toy = NUM["metrics"]["toy"]
    cohort, trivial = NUM["metrics"]["cohort"], NUM["metrics"]["trivial"]
    rare, reg = NUM["metrics"]["rarity"], NUM["metrics"]["regression"]
    miss = NUM["basics"]["missing"]
    game = NUM["toolbox"]["game"]
    shap = NUM["toolbox"]["shap"]
    phi = shap["phi"]
    inst, corr = NUM["exposomics"]["instability"], NUM["exposomics"]["correlated"]
    blocks, sanity = NUM["exposomics"]["blocks"], NUM["trust"]
    out = [
        ("toy cohort", f"{cohort['n']} participants"),
        ("toy cases", f"{cohort['cases']} cases"),
        ("toy non-cases", f"among the other {cohort['non_cases']}"),
        ("trivial rule", f"right {cohort['non_cases']} times out of {cohort['n']}"),
        ("trivial accuracy", pct(trivial["accuracy"])),
        ("trivial recall", pct(trivial["recall"])),
        ("trivial recall text", f"none of the {cohort['cases']} real cases"),
        ("missing blocks", f"only {miss['both_blocks']} of {miss['rows']} participants"),
        ("complete cases", f"{miss['complete']} is complete"),
        ("rare prevalence", f"affects {pct(rare['prevalence'])} of participants"),
        ("roc point share", f"only {pct(rare['point']['fpr'])} of non-cases flagged"),
        ("roc point counts", f"{rare['point']['fp']} false alarms for {rare['point']['tp']} cases"),
        ("roc auc", f"AUC {rare['auc']:.2f}"),
        ("pr average precision", f"average precision {rare['ap']:.2f}"),
        ("top decile", f"top {pct(reg['top_share'])}"),
        ("error ratio", f"{reg['mae_top'] / reg['mae_all']:.1f} times"),
        ("mean absolute error", f"MAE {reg['mae_all']:.2f} overall, {reg['mae_top']:.2f}"),
        ("pfas points", f"PFAS +{phi['P'] * 100:.0f} points"),
        ("pfas share", f"+{phi['P'] * 100:.0f}."),
        ("shap gain range", f"between {shap['gain_min'] * 100:.0f} and {shap['gain_max'] * 100:.0f} points"),
        ("shap base and prediction", f"from the {pct(shap['base'])} average to X's {pct(shap['prediction'])}"),
        ("running example", f"predicted {pct(shap['prediction'])} risk against a {pct(shap['base'])} average"),
        ("instability size", f"{inst['n']} participants, {inst['p']} exposures, {inst['resamples']} bootstrap"),
        ("instability spread", f"{inst['distinct_rest']} different exposures"),
        ("instability signals", f"only {and_list(inst['signals'])} have an effect"),
        ("instability noise", f"yet {inst['noise_rest']} numbered exposures"),
        ("trivial accuracy title", f"{pct(trivial['accuracy'])} accurate, and it never finds a case"),
        ("confusion cases", f"it finds {toy['0.5']['tp']} of the {cohort['cases']} cases"),
        ("confusion accuracy", f"its accuracy, {pct(toy['0.5']['accuracy'])}, is lower than the trivial "
                               f"rule's {pct(trivial['accuracy'])}"),
        ("top share notes", f"{reg['mae_top']:.2f} in the top {pct(reg['top_share'])}"),
        ("correlated refits", f"{corr['resamples']} refits"),
        ("correlated share range", f"from {pct(corr['share_range'][0])} to {pct(corr['share_range'][1])} of the credit"),
        ("metabolite block", f"{blocks['n_metabolites']} redundant metabolites"),
        ("block r-squared", f"{blocks['blocks']['metabolome']:.2f} of R-squared"),
        ("best metabolite", f"{blocks['best_metabolite']:.2f}."),
        ("sanity auc", f"AUC {sanity['auc']:.2f}"),
        ("sanity null auc", f"AUC {sanity['auc_null']:.2f}"),
        ("quiz prize", f"win €{game['prize']} at a pub quiz"),
        ("quiz orders", f"all {game['orders']} orders of arrival"),
        ("quiz synergy", f"€{game['synergy']} more than their two solo prizes"),
        ("quiz shares", f"Ana gets {euro(game['phi']['A'])}, Ben {euro(game['phi']['B'])}, "
                        f"Carla {euro(game['phi']['C'])}"),
        ("quiz penalty", f"every team she joins loses €{game['penalty']}"),
        ("shap interaction", f"a {(shap['gain_max'] - shap['gain_min']) * 100:.0f}-point interaction"),
        ("part 1 clock", f"of {PART_MINUTES['Part 1 · Theory']}:00"),
    ]
    out += [(f"threshold {t} rates", f"recall {pct(toy[t]['recall'])} · precision {pct(toy[t]['precision'])}")
            for t in ("0.7", "0.5", "0.3")]
    return out


def build():
    d = Deck()
    toy, reg = NUM["metrics"]["toy"], NUM["metrics"]["regression"]
    rare = NUM["metrics"]["rarity"]
    cohort, trivial = NUM["metrics"]["cohort"], NUM["metrics"]["trivial"]
    miss = NUM["basics"]["missing"]
    inst, corr = NUM["exposomics"]["instability"], NUM["exposomics"]["correlated"]
    blocks, sanity = NUM["exposomics"]["blocks"], NUM["trust"]
    game = NUM["toolbox"]["game"]
    shap = NUM["toolbox"]["shap"]
    phi = shap["phi"]
    mid = toy["0.5"]
    # The confusion-slide notes say the real model scores lower accuracy than the trivial rule.
    if mid["accuracy"] >= trivial["accuracy"]:
        raise SystemExit("numbers.json: the threshold-0.5 model no longer loses accuracy to the trivial "
                         "rule; rewrite the notes of the confusion-matrix slide")

    pt = rare["point"]
    d.title(1, f"Hi everyone, and thanks for having us. Quick plan: I take the first 45 minutes, the "
               f"theory; María takes the next 45 with the applied part; then we open it up for questions. "
               f"One thing I want to say up front, once: I work on AI and explainable AI, not on "
               f"exposomics. You know these data far better than I do. What I can bring is where the "
               f"default assumptions of these methods run into what you know about your data. And one "
               f"character will follow us all afternoon: participant X, predicted {pct(shap['prediction'])} "
               f"risk against a {pct(shap['base'])} average. Keep X in mind.")
    d.roadmap(1, "Here is the route for my part. Six short blocks. I start with ML basics and metrics, "
                 "because every explanation inherits whatever the model and its metric got wrong. Then "
                 "explainability, the toolbox, what breaks when we bring these tools to exposomics, and "
                 "the checks to run before believing an explanation. María then picks up imbalanced "
                 "regression and missing data on real problems. One honest note: every figure in my part "
                 "is simulated, or a hand-built example like the SHAP coalition game, and that is on "
                 "purpose. When we simulate, we know which exposures really matter and which are noise, "
                 "so we can check whether a method finds the truth. Real data comes with the hands-on "
                 "pointer and with María.")

    # 01 machine-learning basics
    d.divider(0.25, "This is a quick refresher, not a lecture. Two tasks, and two data problems that "
                    "show up in both.")
    d.section("Tasks")
    d.figure("Two tasks, one pipeline",
             "In short, machine learning comes down to two tasks, really one: predict a number or a class.",
             "basics_tasks.png", 1.25,
             "Very briefly: almost everything we do in supervised learning is one of two tasks. On the "
             "left, regression: predict a number, say HOMA-IR or a BMI z-score. On the right, "
             "classification: case or no case. And I say 'really one' because a classifier first "
             "predicts a probability, which is a number, and only then a threshold turns it into a "
             "label. Keep that threshold in mind: it is a choice someone made, and we will come back to "
             "it. [click] Whatever the task, the recipe is the same: split the data, fit, tune, and "
             "judge the model on data it has never seen. One rule I insist on: imputation and scaling "
             "happen inside the folds, after the split, never before.",
             box=(BODY[0], 1.95, BODY[2], 4.0), reveal=("basics_tasks_strip.png", (BODY[0], 6.1, BODY[2], 0.75)))
    d.section("Imbalance")
    d.figure("The average serves the majority", "Rare is not irrelevant: the minority is often the clinical target.",
             "basics_imbalance.png", 1.5,
             "First headache: imbalance. In a cohort, 3 to 5% incident cases is completely normal. On "
             "the right, the regression version: the high HOMA-IR values sit in a thin tail. The "
             "mechanism is the same in both. The model minimises an average error, and the average is "
             "dominated by the people who are common. So the model isn't broken; it is doing exactly "
             "what we asked. [click] There are three families of levers, and I show how each works on "
             "the next slide. One warning that applies to all of them: always evaluate on the real "
             "distribution, never on the resampled one.",
             box=(BODY[0], 1.95, BODY[2], 4.0), reveal=("basics_imbalance_strip.png", (BODY[0], 6.1, BODY[2], 0.75)))
    d.figure("How the levers work", "Reweight the loss, or reshape the data the model sees.",
             "basics_levers.png", 1.25,
             "Four pictures, one idea each. Class weights: we don't touch the data; each case simply "
             "counts more in the loss, so missing one hurts more. Undersampling: we throw away part of "
             "the majority. Cheap, but we lose information. SMOTE: we invent new cases on the line "
             "between two real neighbouring cases. Plausible in low dimension, much less so with "
             "hundreds of correlated exposures. And for regression: we define a relevance function that "
             "says which values matter, the tail here, and we make errors there cost more. SMOTER and "
             "SMOGN are the regression cousins of SMOTE. María goes deep into this in her part.")
    d.section("Missing values")
    d.figure("Missing values: a gap is an assumption", "Single values, whole blocks, and why they are missing.",
             "basics_missing.png", 1.5,
             f"Second headache: missing values, at two sizes. A single value, for example below the "
             f"detection limit. Or a whole block: nobody wore the accelerometer, no PGS was computed. "
             f"Look at the toy matrix: only {miss['both_blocks']} of {miss['rows']} participants have "
             f"both blocks, and just {miss['complete']} is complete. Complete-case analysis would throw "
             f"most of the cohort away, and not at random. [click] So the first question is always why "
             f"it is missing. By chance, MCAR, the benign case. Explained by things we did observe, MAR, "
             f"where imputation helps. Or because of the missing value itself, MNAR, where imputation "
             f"misleads the most.",
             box=(BODY[0], 1.95, BODY[2], 4.0), reveal=("basics_missing_strip.png", (BODY[0], 6.1, BODY[2], 0.75)))
    d.figure("How the gap gets filled", "Each imputer is an assumption about the value we never saw.",
             "basics_imputers.png", 1.25,
             "Four ways to fill the same gaps. The mean: every gap gets the same value. Easy, but look "
             "how the spread collapses and the relationship weakens. Nearest neighbours: borrow the "
             "value from the participants who look most alike. Chained equations, MICE: predict each gap "
             "from the other variables, add noise, and do it several times, so the uncertainty survives "
             "into the analysis. And the missingness flag: a 0/1 column that lets the model see the gap "
             "itself, which is useful when the fact that a value is missing carries information. Whatever "
             "you choose, do it inside the cross-validation folds. Imputation adds information the data "
             "never had.")

    # 02 metrics
    d.divider(0.25, f"Now metrics, and this is where imbalance becomes visible. We use the same "
                    f"simulated cohort throughout: {cohort['n']} participants, {cohort['cases']} cases, "
                    f"and we know who is who because we built it.")
    d.section("Classification")
    d.figure(f"{pct(trivial['accuracy'])} accurate, and it never finds a case",
             f"A model that always answers “no case” is right {cohort['non_cases']} times out of {cohort['n']}.",
             "metrics_dots.png", 1, box=(0.9, 1.95, 5.0, 4.75),
             side=[(6.9, 2.3, 5.6, 0.95, pct(trivial["accuracy"]), 54, TEAL, True),
                   (6.9, 3.3, 5.6, 0.4, "Accuracy: the share of correct answers.", 17, GREY, False),
                   (6.9, 4.3, 5.6, 0.95, pct(trivial["recall"]), 54, TERRA, True),
                   (6.9, 5.3, 5.6, 0.4, f"Recall: none of the {cohort['cases']} real cases is found.", 17, GREY, False)],
             notes="Here is the laziest model you can imagine: it says 'no case' to everyone. And it scores "
                   f"{pct(trivial['accuracy'])} accuracy. Impressive, until you ask how many cases it found: "
                   "zero. So whenever you see an accuracy, put it next to the base rate. And remember that "
                   "accuracy moves with prevalence: the same model scores differently in another cohort.")
    d.figure("One confusion matrix, three questions",
             "Recall, precision and accuracy use the same four cells; only the question changes.",
             "metrics_confusion.png", 1.75,
             f"Now a real model, at threshold 0.5, on the same cohort: it finds {mid['tp']} of the "
             f"{cohort['cases']} cases, and yet its accuracy, {pct(mid['accuracy'])}, is lower than the "
             f"trivial rule's {pct(trivial['accuracy'])}. If we ranked by accuracy, the useless rule would "
             "win. So let's ask better questions of the same four cells. Recall: of the real cases, how "
             "many did we catch? That's the one to watch when missing a case is expensive, as in "
             "screening. Precision: of the people we flagged, how many are real? Watch that one when a "
             "false alarm is expensive. F1 combines both and punishes a lopsided pair. And with five "
             "cases, please, a 0.01 difference in F1 is not a result.")
    d.figure("Move the threshold and the answer changes",
             f"Catching more of the {cohort['cases']} cases means more false alarms among the other "
             f"{cohort['non_cases']}.",
             "metrics_threshold.png", 1.5, box=(0.62, 2.0, 8.0, 3.75),
             side=[row for i, (t, tag) in enumerate((("0.3", "Lenient"), ("0.5", "Middle"), ("0.7", "Strict")))
                   for row in ((9.0, 2.2 + i * 1.2, 3.8, 0.4, f"{tag} · threshold {t}", 18, NAVY, True),
                               (9.0, 2.62 + i * 1.2, 3.8, 0.4,
                                f"recall {pct(toy[t]['recall'])} · precision {pct(toy[t]['precision'])}",
                                17, GREY, False))]
             + [(0.62, 6.0, 12.1, 0.8, "Where to put it is your judgement, not the model's: in screening a false "
                 "alarm costs a second test; before radiotherapy, you want to be very sure.", 18, TERRA, True)],
             notes="Same scores, three thresholds. Lower the bar and you catch more cases, but you also "
                   "flag more healthy people. And here is the important part: nothing in the data tells "
                   "you where to put the bar. That is the judgement of whoever designs the model. What is "
                   "worse in your setting? If it is a screening, where a flag only means a second, closer "
                   "look, extra false alarms are a fair price for prevention. If a flag means 'this is a "
                   "cancer, start radiotherapy', with everything that implies, you want to be very, very "
                   "sure before you flag. The threshold follows from that answer. So report the operating "
                   "point you chose, and the whole curve, not one pair of numbers.")
    d.figure("Rare cases: ROC flatters, PR does not",
             f"Same model, same point: only {pct(pt['fpr'])} of non-cases flagged, yet "
             f"{pt['fp']} false alarms for {pt['tp']} cases.",
             "metrics_roc_pr.png", 1.5,
             f"One model, a condition that affects {pct(rare['prevalence'])} of participants, two ways to "
             f"draw it. The ROC curve on the left asks: of the people without the condition, what share "
             f"do we flag by mistake? At the dark point it is only {pct(pt['fpr'])}, which sounds great, "
             f"and the AUC {rare['auc']:.2f} looks good. But {pct(pt['fpr'])} of a big healthy majority "
             f"is a lot of people. The precision-recall curve on the right reads the same point "
             f"differently. Along the bottom, recall: what share of the cases we catch. Up the side, "
             f"precision: of everyone we flag, what share really has the condition. To catch half the "
             f"cases we raise {pt['fp']} false alarms for {pt['tp']} real cases, so most flags are wrong. "
             f"The dashed line is guessing, which here equals the prevalence, and the area under the "
             f"curve is the average precision {rare['ap']:.2f}. Take-home: when the condition is rare, "
             f"show the PR curve.")
    d.section("Regression")
    d.figure("A good average error can hide a bad tail",
             f"Same model: the error in the top {pct(reg['top_share'])} is "
             f"{reg['mae_top'] / reg['mae_all']:.1f} times the "
             "average. Part 2 starts here.",
             "metrics_regression.png", 1.25,
             f"Regression has the same problem. Overall the error looks fine: MAE {reg['mae_all']:.2f} "
             f"overall, {reg['mae_top']:.2f} in the top {pct(reg['top_share'])} of the values, the people "
             "we probably care most about. Look at the scatter: predictions shrink toward the mean, so "
             "the highest values are underestimated. MAE, RMSE and R-squared are all averages. Report a "
             "global metric and one for the region that matters, side by side, and say how you defined "
             "that region. María formalises this with relevance functions, SERA and friends.")
    d.figure("Pooled and apart can disagree",
             "Simpson's paradox: the trend in the pooled data reverses within each cohort.",
             "metrics_simpson.png", 1.25,
             "One more trap with averages, and it is a classic. Two cohorts. Within each one, more "
             "exposure goes with lower HOMA-IR. Pool them, and the line flips: exposure looks harmful. "
             "Nothing is miscalculated; cohort B simply has more exposure and higher HOMA-IR for other "
             "reasons, and pooling mixes the two differences. Analysed apart, one story; analysed "
             "together, the opposite one. Two lessons for us. For metrics: always look at the subgroups, "
             "centres, cohorts, the tail, not only the pooled number. For explanations: a model trained "
             "on pooled data learns the pooled story, and its explanation will tell it faithfully. We "
             "come back to that in block 05.")

    # 03 explainability
    d.divider(0.25, "So far we asked how well the model works. Now we ask what it learned.")
    d.section("Why explain")
    d.figure("A good score is not a reason to trust", "Metrics say how often the model is right, not what it learned.",
             "explain_bridge.png", 0.75,
             "Let's take stock. The metrics gave us a lot: how often the model is right, where it "
             "fails, which of two models is better. But they cannot tell us what the model learned. "
             "A model can score well because it found a real signal, or because it leans on a proxy: "
             "age, the lab batch, the recruitment centre, like the cohorts we just saw. And no metric "
             "says why it flagged this participant. That gap is the job of explainability.")
    d.figure("Same prediction, three questions", "A prediction is the start of a conversation, not the end of one.",
             "explain_why.png", 1.25,
             "Back to participant X, at 32%. Three people look at that number and ask three different "
             "things. The regulator wants to know which exposures drove it: that is a local attribution, "
             "SHAP or LIME. The cohort scientist wants to know whether it is a real signal or a proxy "
             "for age or batch: that is a global question, permutation importance and partial dependence. "
             "The clinician asks what this person could change: that is a counterfactual. Same "
             "prediction, three tools, and we will see each of them in the toolbox. One caveat I will "
             "repeat: all of these answers are about the model, not about the world.")
    d.section("Typology")
    d.spectrum("White box versus black box", "Readability against capacity: a spectrum, not a binary.", 1.25,
               "Models sit on a spectrum. On the left, readable by design; on the right, so much capacity "
               "that we need an explainer after training. Let me walk along it. [click] A rule list: you "
               "read it top to bottom, the first rule that fires is the answer. [click] A linear model: "
               "one coefficient per exposure. [click] A small tree: every path can be read aloud. [click] "
               "A random forest: hundreds of deep trees voting, no single path to read. [click] Boosting: "
               "small trees in a chain, each fixing the previous one's errors. [click] A deep network: "
               "thousands of weights, no rule at all. Two warnings. A logistic model with 200 correlated "
               "exposures is readable only in theory. And readable does not mean correct: a transparent "
               "model built on a confounded feature is still wrong.")
    d.figure("Three ways to explain the same participant",
             "Features, rules and prototypes answer different questions.",
             "explain_families.png", 1.5,
             f"Explanations come in three flavours. By features: one number per variable, here PFAS "
             f"+{phi['P'] * 100:.0f} points for X; that is permutation, SHAP, LIME. By rules: the model "
             "itself is the explanation, like trees, rule lists, or the fuzzy rule systems María builds; "
             "auditable, but limited in capacity. By prototypes: which participants does X resemble? "
             "Clinicians love this one, but distances get unreliable in high dimension. A talk that only "
             "shows one family answers only one of three questions.")
    d.figure("Where each method sits", "Pick a cell, then a method: the cell tells you what you can claim.",
             "explain_map.png", 1,
             "This map is the one thing to keep from this block. Columns: global, what matters on "
             "average across the cohort, against local, why this prediction for this participant. They "
             "can disagree, and that disagreement is informative. Rows: intrinsic, readable by design, "
             "against post-hoc, added on top. And one more axis I will just say aloud: model-specific "
             "methods read the internals and are fast but not portable; model-agnostic ones only need "
             "inputs and outputs, so they let you compare different models fairly.")

    # 04 toolbox
    d.divider(0.25, "Five methods. For each one: the idea, one picture, one formula, one caveat. "
                    "Read each formula in words; the strip under it defines every symbol.")
    d.section("Global")
    d.figure("Permutation importance: break a column", "If the model needs a feature, shuffling it hurts.",
             "tool_permutation.png", 1.75,
             "The simplest idea in the toolbox. Take one column, shuffle it, keep everything else, and "
             "see how much worse the model gets on held-out data. Do it many times to get a spread. In "
             "words, the formula says: the score with the data as it is, minus the average score after "
             "K shuffles of column j. Two caveats. With correlated exposures, shuffling one creates "
             "people who could not exist, and the importance gets shared or hidden between partners. "
             "And it measures importance to the model, not importance to health.",
             formula="permutation")
    d.section("Local")
    d.figure("LIME: a straight line, locally", "Fit a simple model around one prediction, and read its slopes.",
             "tool_lime.png", 1.75,
             "LIME zooms in on one participant. Picture the model's surface as wavy. Close enough to X, "
             "any curve looks straight, so we sample points around X, weight them by how close they are, "
             "fit a simple linear model, and read its slopes. The formula: the explanation g is the "
             "simple model that best copies f near x, with sigma setting how near. Caveat: that "
             "neighbourhood is a choice, and different settings give different answers. The line is only "
             "true near X, never a global summary. Always state the settings you used.",
             formula="lime")
    d.section("Local and global")
    d.figure("Game theory first: split a quiz prize",
             f"Shapley's rule: average what each player adds over all {game['orders']} orders of arrival.",
             "tool_game.png", 1.5, box=(BODY[0], BODY[1], BODY[2], 4.25),
             reveal_text=(BODY[0], 6.3, BODY[2], 0.45,
                          f"Carla kept chatting and distracting her teammates: every team she "
                          f"joins loses €{game['penalty']}.", 18, TERRA, True),
             notes=f"Before SHAP, a game, no model at all. Ana, Ben and Carla win €{game['prize']} at a pub "
                   f"quiz. How do they split it fairly? On the left, what each possible team would have won. "
                   f"Ana and Ben together earn €{game['synergy']} more than their two solo prizes: they cover "
                   f"each other's gaps. And Carla? Alone she wins nothing, and look at the striped bits: every "
                   f"team with Carla wins less. [click] Here is why: Carla kept chatting and distracting her "
                   f"teammates, so every team she joins loses €{game['penalty']}. Shapley's answer to the "
                   f"split: imagine the friends arriving in every possible order, note what each one adds "
                   f"when they walk in, and average. Ana gets {euro(game['phi']['A'])}, Ben "
                   f"{euro(game['phi']['B'])}, Carla {euro(game['phi']['C'])}. Yes, minus: a negative share "
                   "means she pulled the prize down, and that is exactly how fibre will pull X's risk down "
                   "on the next slide. Two more things to notice. The shares still add up to the prize. And "
                   "the bonus Ana and Ben create together is split in half; even Carla's damage is partly "
                   "shared, because it only happens when she has teammates, so Ana and Ben each absorb €1 "
                   "of it. Shapley proved in 1953 that this is the only fair rule with those properties. "
                   "Now swap the players for exposures and the prize for a prediction.")
    d.figure("SHAP: a fair share for each exposure", "Shapley values from game theory: the average gain over every order.",
             "tool_shap.png", 2,
             "Same game, now the players are exposures and the prize is X's predicted risk. This is a "
             "hand-built example, not a fit, so we can follow the arithmetic. "
             f"PFAS adds between {shap['gain_min'] * 100:.0f} and {shap['gain_max'] * 100:.0f} points "
             f"depending on who joined first; its fair share is the average, +{phi['P'] * 100:.0f}. "
             f"And the shares add up exactly, from the {pct(shap['base'])} average to X's "
             f"{pct(shap['prediction'])}. The formula, in its order form, is the left panel in symbols: "
             "average the gain of j over all p factorial orders. And notice what the average hides: "
             f"PFAS gains +{shap['gain_max'] * 100:.0f} when green space came first and "
             f"+{shap['gain_min'] * 100:.0f} otherwise, a {(shap['gain_max'] - shap['gain_min']) * 100:.0f}-point "
             "interaction split in half, exactly like Ana and Ben's bonus. In practice: a waterfall like "
             "this per participant, and averages of absolute values for the global view. Two caveats. How "
             "the 'absent' exposures are filled in changes the answer when exposures are correlated. And "
             "exact values are expensive, so libraries approximate: say which one you used.",
             formula="shap")
    d.section("Global")
    d.figure("PDP and ICE: sweep one exposure", "And why correlated exposures make the sweep imaginary.",
             "tool_pdp.png", 1.5,
             "A toy picture first. An ice-cream shop's model predicts sales from temperature and month. "
             "The partial dependence plot asks: what if every day were 30 degrees? Set every day in the "
             "data to 30, predict, average. ICE keeps one curve per day, so weekdays and weekends can "
             "rise differently. But 30 degrees in January never happens, and that is the right panel. "
             "Now with PFAS: set everyone to each value, average the predictions; one curve per "
             "participant shows the differences the average hides. In the formula, ICE fixes exposure j "
             "at v for one participant, and the PDP averages those curves. With correlated exposures the "
             "sweep invents profiles never seen in the data; ALE stays inside the observed range. And a "
             "flat PDP does not prove there is no effect: interactions can cancel out.",
             formula="pdp")
    d.section("Local")
    d.figure("Counterfactuals: what would flip it?", "Several changes work; the algorithm picks one.",
             "tool_counterfactual.png", 1.5, box=(0.62, 1.95, 7.2, 4.85), formula="counterfactual",
             side=[(8.4, 2.4, 4.3, 0.85, "Every arrow is a valid counterfactual.", 22, NAVY, True),
                   (8.4, 3.8, 4.3, 0.85, "It describes the model, not the world.", 22, GREY, False)],
             notes="The clinician's question: what is the smallest change that would bring X below the "
                   "threshold? The formula says exactly that: the closest profile x-prime whose prediction "
                   "falls below t. But look, there are many arrows, all valid, and the algorithm just "
                   "picks one. It may pick something unrealistic, or something nobody can change, like age "
                   "or genetics. And it is not a causal lever. It tells you how the model works, not what "
                   "would happen if this person changed their life.")

    # 05 exposomics
    d.divider(0.25, "This is the heart of the session. Every method we just saw has default "
                    "assumptions, and exposome data break them.")
    d.figure("Small n: the ranking reshuffles",
             f"{inst['n']} participants, {inst['p']} exposures, {inst['resamples']} bootstrap resamples of the same "
             "simulated cohort.",
             "expo_instability.png", 1.5,
             f"Same cohort, resampled again and again, top 5 exposures each time. Only {inst['lead']}, the "
             f"strongest signal, keeps its place; {inst['distinct_rest']} different exposures take turns in "
             f"ranks 2 to 5. And remember, we simulated it: only {and_list(inst['signals'])} have an "
             f"effect, every numbered exposure is pure noise, yet {inst['noise_rest']} numbered exposures "
             "make it into the top 5 at some point. With many more exposures than people, an unstable "
             "model gives unstable explanations. So report the explanation across seeds, folds and "
             "resamples, show the spread, and don't read meaning into the order of close ranks. With "
             "small n, a stable simple model can beat an unstable complex one.")
    d.figure("Correlated exposures blur the credit",
             f"They share one effect 50:50, yet over {corr['resamples']} refits, PFOS took "
             f"from {pct(corr['share_range'][0])} to {pct(corr['share_range'][1])} of the credit.",
             "expo_correlated.png", 2,
             "Let me unpack this one slowly, because it is the problem I see most often. 'Credit' just "
             "means how much of the prediction the explanation attributes to each exposure. On the left, "
             "PFOA and PFOS: in this simulated cohort they rise and fall together, almost perfectly. We "
             "built the data so that both matter, exactly half and half; that is the striped bar on the "
             "right, the truth. Now we fit the same model again and again on resamples of the same "
             "cohort. Every refit predicts equally well, look at the R-squared, but the credit lands "
             "differently each time. In one refit PFOA takes everything and PFOS gets nothing. In "
             f"another, PFOS takes most of it. Across {corr['resamples']} refits PFOS ranged "
             f"from {pct(corr['share_range'][0])} to {pct(corr['share_range'][1])} of the credit. Why? "
             "Because when two exposures carry the same information, the model only needs one of them, "
             "and which one it picks is close to a coin flip. So if a paper says 'PFOS is the top "
             "exposure', the honest reading is 'the model happened to use PFOS'; PFOA might matter just "
             "as much. What to do: group correlated exposures and explain the group, or work at the "
             "mixture level, and say which you did. Mixture methods like WQS, quantile g-computation or "
             "BKMR are built for exactly this. And a bridge to what you already do: an ExWAS asks "
             "'which exposures?' one regression at a time; these methods ask it of one joint model, and "
             "the correlation that makes mixtures hard is what breaks SHAP and PDP.")
    d.figure("Explain at the level of the block",
             f"{blocks['n_metabolites']} redundant metabolites carry one signal: shuffled one by one, none looks important.",
             "expo_blocks.png", 1.5,
             f"Here the signal is spread across a whole block of metabolites. Shuffle the whole "
             f"metabolome and the model loses {blocks['blocks']['metabolome']:.2f} of R-squared; the best "
             f"single metabolite costs only {blocks['best_metabolite']:.2f}. One by one, none of them "
             "looks important, because its neighbours cover for it. So with omics layers, explain by "
             "block: grouped permutation, grouped SHAP, RGCCA block weights. Two more traps: compositional "
             "data need a log-ratio transform first, and a marker the model credits may be a consequence "
             "of the exposure rather than a mediator.")
    d.figure("An explanation describes the model",
             "Not the world: confounding and reverse causation pass straight into it.",
             "expo_causal.png", 1.75,
             "If you remember one slide from today, make it this one. The model learned from "
             "observational data, with all its biases: confounding, reverse causation, who got into the "
             "cohort. The explanation reports what the model learned, faithfully, biases included, just "
             "like the pooled line in Simpson's paradox. So use explanations to generate hypotheses. For "
             "a causal claim, use a design built for it, such as target trial emulation, instrumental "
             "variables or g-methods, and state its assumptions.")

    # 06 trust
    d.divider(0.25, "Even a method applied correctly can tell a confident story. These checks tell a "
                    "real story from a confident one.")
    d.figure("Sanity check: explain a model of noise", "Shuffle the labels and retrain: the explanation must go flat.",
             "trust_sanity.png", 1.5,
             f"My favourite check, because it is so cheap. Train on the real labels: AUC "
             f"{sanity['auc']:.2f} and PFAS dominates. Now shuffle the labels and train again: AUC "
             f"{sanity['auc_null']:.2f}, and the explanation should go flat. If a model of pure noise "
             "still gives you a meaningful-looking explanation, something in your pipeline leaks. Also "
             "check that the explanation reproduces the model, that it is stable across resamples, and "
             "that it recovers a simulated truth. And show two methods, especially where they disagree.")
    d.checklist("Before you publish an explanation", "What to state, report and share.",
                ["Model, data and method stated, with its assumptions",
                 "Global and local explanations, side by side",
                 "Spread across seeds and resamples reported",
                 "Correlated features grouped, or the choice stated",
                 "Model claims and causal claims in separate sentences",
                 "Code and explanations published with the model"], 1.25,
                "If you want something to paste into your next paper, here it is. Six lines; each one is "
                "a slide we just saw. And when the question allows, prefer a simple, readable model.")
    d.steps("Try it on public data",
            "ISGlobal Exposome Data Challenge 2021: a flow to reproduce after the session.",
            [("Fit", "a model, and the baseline it must beat"),
             ("Explain globally", "permutation and SHAP"),
             ("Explain locally", "a few participants"),
             ("Re-run", "new seeds; report the spread")],
            "Find one case where the explanation misleads. That is the lesson.",
            "github.com/isglobal-exposomeHub/ExposomeDataChallenge2021", 1,
            "If you want to try this yourselves, this dataset is public, cohort-sized, and has exposure "
            "and omics blocks with a clear prediction task. Four steps. And the real exercise is the "
            "last line: find one case where the explanation misleads you. Read the results with your "
            "domain knowledge; you will spot what is implausible much faster than I would. And with "
            "that, over to María.")

    # Part 2 and close
    d.part2("María's part: beyond explainability, imbalanced regression and relevance functions, "
            "relevance-aware evaluation, rule-based multi-objective models, missing data in multi-omics "
            "integration, and the applied example.")
    d.takeaways(["Averages hide the rare cases",
                 "Explanations describe the model, not the world",
                 "Correlated exposures blur the credit",
                 "Global and local, with their spread",
                 "Sanity-check first; causal claims need a design"],
                "Let's close the loop we opened. First, measure where it matters, not only on average. "
                "Then four habits for reading any explanation. If you take only one: an explanation tells "
                "you about the model, not about the world.")
    d.thanks("Thank you. We are both happy to take questions now.")
    n, minutes = d.save()
    check_claims(DECK, claims())
    check_inputs(DECK)
    return n, minutes


if __name__ == "__main__":
    if "--check" in sys.argv[1:]:
        check_claims(DECK, claims())
        check_inputs(DECK)
        print(f"{DECK.relative_to(ROOT)} matches slides/figures/numbers.json and its figures")
    else:
        n, minutes = build()
        print(f"saved {DECK.relative_to(ROOT)}: {n} slides, Part 1 material {minutes:g} "
              f"min of {PART_MINUTES['Part 1 · Theory']}")
