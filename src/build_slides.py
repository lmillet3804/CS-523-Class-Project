"""Build the 10-minute deck on the CS 575 deck's master, in its style.

Usage: python src/build_slides.py <style_deck.pptx> results/figures docs/final_presentation.pptx
Needs python-pptx and Pillow. Figures come from src/make_slide_figures.py."""
import sys
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

REF, FIG, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])

BAND = RGBColor(0xC9, 0xDA, 0xF8)
BORDER = RGBColor(0xA4, 0xC2, 0xF4)
INK = RGBColor(0x21, 0x21, 0x21)
BLACK = RGBColor(0, 0, 0)
MUTED = RGBColor(0x59, 0x59, 0x59)
ORANGE = RGBColor(0xFF, 0x99, 0x00)
RED = RGBColor(0xD9, 0x53, 0x4F)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
TODO_FILL = RGBColor(0xFF, 0xF4, 0xE0)
TODO_LINE = RGBColor(0xE0, 0x8A, 0x00)
RQC = {  # one color per research question, reused on every slide that answers it
    "RQ1": RGBColor(0xC2, 0x5E, 0x00),
    "RQ2": RGBColor(0x1F, 0x5F, 0xA8),
    "RQ3": RGBColor(0x1E, 0x7F, 0x5C),
    "RQ4": RGBColor(0x8E, 0x3B, 0x78),
}
FONT = "Georgia"

prs = Presentation(REF)
layout = prs.slides[1].slide_layout
# drop every slide of the reference deck; keep its masters, layouts and theme
sld = prs.slides._sldIdLst
for sid in list(sld):
    prs.part.drop_rel(sid.rId)
    sld.remove(sid)

n_slide = 0


def text(slide, x, y, w, h, runs, size=15, color=INK, bold=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, italic=False, margin=0.05, spacing=4):
    """runs: str, or list of paragraphs; a paragraph is str or list of (text, opts) tuples.
    A paragraph string starting with '• ' becomes a bullet."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for side in ("left", "right", "top", "bottom"):
        setattr(tf, f"margin_{side}", Inches(margin))
    paras = runs if isinstance(runs, list) else [runs]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(spacing)
        bullet = isinstance(para, str) and para.startswith("• ")
        if bullet:
            para = para[2:]
            pPr = p._p.get_or_add_pPr()
            pPr.set("marL", str(Inches(0.22)))
            pPr.set("indent", str(-Inches(0.2)))
            bu = pPr.makeelement("{http://schemas.openxmlformats.org/drawingml/2006/main}buChar", {"char": "•"})
            pPr.append(bu)
        segs = [(para, {})] if isinstance(para, str) else para
        for t, o in segs:
            r = p.add_run()
            r.text = t
            f = r.font
            f.name = FONT
            f.size = Pt(o.get("size", size))
            f.bold = o.get("bold", bold)
            f.italic = o.get("italic", italic)
            f.color.rgb = o.get("color", color)
    return tb


def box(slide, x, y, w, h, fill=BAND, line=BORDER, shape=MSO_SHAPE.ROUNDED_RECTANGLE, dash=False, lw=1):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = 0.08
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(lw)
        if dash:
            from pptx.enum.dml import MSO_LINE
            s.line.dash_style = MSO_LINE.DASH
    s.shadow.inherit = False
    return s


def todo(slide, x, y, w, h, what):
    box(slide, x, y, w, h, fill=TODO_FILL, line=TODO_LINE, dash=True, lw=1.5)
    text(slide, x + 0.15, y, w - 0.3, h, [[("TODO  ", {"bold": True, "color": TODO_LINE})], what],
         size=13, color=MUTED, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)


def chip(slide, x, y, rq, w=0.62, h=0.32, size=12):
    s = box(slide, x, y, w, h, fill=RQC[rq], line=None)
    s.adjustments[0] = 0.3
    text(slide, x, y, w, h, rq, size=size, color=WHITE, bold=True, align=PP_ALIGN.CENTER,
         anchor=MSO_ANCHOR.MIDDLE, margin=0)


def arrow(slide, x, y, w=0.32, h=0.26):
    a = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x), Inches(y), Inches(w), Inches(h))
    a.fill.solid()
    a.fill.fore_color.rgb = MUTED
    a.line.fill.background()
    a.shadow.inherit = False


def picture(slide, name, x, y, w=None, h=None, alt=""):
    """Fit the image inside a w x h box (either may be None), centered in it."""
    from PIL import Image
    iw, ih = Image.open(FIG / name).size
    ar = iw / ih
    W, H = (w or 99), (h or 99)
    if W / H > ar:
        pw, ph = H * ar, H
    else:
        pw, ph = W, W / ar
    x += (W - pw) / 2 if w else 0
    pic = slide.shapes.add_picture(str(FIG / name), Inches(x), Inches(y), Inches(pw), Inches(ph))
    pic._element.nvPicPr.cNvPr.set("descr", alt)
    return pic


def new_slide(title, notes, rqs=()):
    global n_slide
    n_slide += 1
    s = prs.slides.add_slide(layout)
    for ph in list(s.placeholders):
        ph._element.getparent().remove(ph._element)
    if title:
        box(s, 0, 0, 10, 0.63, shape=MSO_SHAPE.RECTANGLE, line=None)
        text(s, 0.34, 0, 7.6, 0.63, title, size=24, color=BLACK, bold=True, anchor=MSO_ANCHOR.MIDDLE)
        for i, rq in enumerate(reversed(rqs)):
            chip(s, 9.3 - i * 0.7, 0.155, rq)
    text(s, 9.0, 5.15, 0.6, 0.3, str(n_slide), size=10, color=MUTED, align=PP_ALIGN.RIGHT)
    s.notes_slide.notes_text_frame.text = notes
    return s


# 1 Title -----------------------------------------------------------------------------
s = new_slide(None, "~0:20. Presenter: TODO. Introduce the team. One line: we used citizen-science "
              "bird checklists to ask whether winter bird populations at Dauphin Island are changing, "
              "and how to correct the biases in that data.")
box(s, 0.13, 0.14, 9.72, 2.87)
text(s, 0.34, 0.45, 9.32, 1.4, ["Is Dauphin Island Losing Its Sanderlings?"], size=36, color=BLACK,
     bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
text(s, 0.34, 1.85, 9.32, 0.9, "Bias-corrected eBird trends for 14 winter species", size=20, color=INK,
     italic=True, align=PP_ALIGN.CENTER)
text(s, 0.4, 3.35, 5.4, 1.9, ["CS 523 Final Project",
                              "Logan Millet, Nicholas Yeager, TODO: third member"],
     size=18, color=INK, spacing=10)
todo(s, 6.2, 3.2, 3.4, 2.0, "Photo of Sanderlings on a beach (with photo credit)")

# 2 Why Dauphin Island ---------------------------------------------------------------
s = new_slide("Why Dauphin Island",
              "~0:40. Presenter: TODO. Dauphin Island is a barrier island off Mobile Bay. Spring migrants "
              "crossing the Gulf make landfall here, and in winter its beaches hold shorebirds like "
              "Sanderling. It is one of the most-birded places in Alabama, so eBird has a lot of data "
              "here. The catch: that data is collected by volunteers, wherever and whenever they like.")
text(s, 0.45, 0.95, 5.2, 2.3, [
    "• Barrier island on the Gulf coast, off Mobile Bay",
    "• First landfall for migrants crossing the Gulf; winter home for shorebirds",
    "• One of the most-birded places in Alabama",
], size=15)
text(s, 0.45, 3.15, 5.2, 0.5, "The catch:", size=26, color=ORANGE, bold=True)
text(s, 0.45, 3.7, 5.2, 1.3, "Citizen science gives us a lot of data, but nobody plans where, when, "
     "or how hard people look.", size=15)
todo(s, 6.0, 0.95, 3.6, 4.0, "Map of Dauphin Island with the beach, woodland and town zones "
     "(no locality pins). Outline: src/reference/study_area_island_only.geojson")

# 3 Research questions -----------------------------------------------------------------
s = new_slide("Research Questions",
              "~0:30. Presenter: TODO. Four questions. Each has a color tag; you'll see the tag in the "
              "corner of the slide that answers it.")
rqs = [
    ("RQ1", "How are migratory bird populations changing at Dauphin Island, and why?", "slides 9, 12"),
    ("RQ2", "Which methods make a biased citizen-science dataset reliable, and how do we check?", "slides 7, 11"),
    ("RQ3", "Which covariates matter (season, time, place, effort), and how do we correct for them?", "slides 6, 8, 10"),
    ("RQ4", "Does data from further north, on the same birds, support the trends?", "slide 13"),
]
for i, (rq, q, where) in enumerate(rqs):
    y = 0.95 + i * 1.08
    box(s, 0.45, y, 9.1, 0.88)
    chip(s, 0.65, y + 0.25, rq, w=0.8, h=0.38, size=14)
    text(s, 1.65, y, 6.4, 0.88, q, size=15, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 8.05, y, 1.4, 0.88, where, size=12, color=MUTED, italic=True, align=PP_ALIGN.RIGHT,
         anchor=MSO_ANCHOR.MIDDLE)

# 4 Data ------------------------------------------------------------------------------
s = new_slide("The Data: eBird Checklists",
              "~0:50. Presenter: TODO. A checklist is one birding outing: where, when, how long, how far, "
              "how many people, and the birds seen. On a COMPLETE checklist the birder reports every species "
              "they identified, so a missing species means 'not detected'. That is what lets us fill in zeros "
              "(non-detections), which is what makes rates and trends possible. Sources: the eBird Basic "
              "Dataset for Alabama (9.44 M sightings, 52 columns) with its sampling-event file of 708,063 "
              "checklists; the same data for Ontario for RQ4; and the Audubon Christmas Bird Count as an "
              "independent check.", rqs=("RQ3",))
box(s, 0.45, 0.9, 4.1, 4.15, fill=WHITE, line=MUTED)
text(s, 0.6, 0.98, 3.8, 0.4, "One checklist = one outing", size=16, bold=True, color=BLACK)
fields = [("Where", "East End beach"), ("When", "Jan 14, 9:05 am"), ("Effort", "75 min · 1.2 km · 2 people"),
          ("Protocol", "Traveling"), ("Complete?", "Yes: every species reported")]
for i, (k, v) in enumerate(fields):
    y = 1.45 + i * 0.42
    text(s, 0.6, y, 1.25, 0.38, k, size=13, color=MUTED, bold=True)
    text(s, 1.85, y, 2.6, 0.38, v, size=13)
text(s, 0.6, 3.6, 3.8, 1.35, [[("Sanderling 24", {}), ("   Dunlin 6", {})],
                              [("Royal Tern 3", {}), ("   Sanderling? ", {"color": MUTED})],
                              [("Not listed → counted as 0", {"color": RED, "bold": True})]], size=13)
text(s, 4.95, 0.9, 4.6, 0.4, "Sources", size=26, color=ORANGE, bold=True)
src = [("eBird Basic Dataset, Alabama", "9.44 M sightings × 52 columns; 708,063 checklists"),
       ("eBird Basic Dataset, Ontario", "Same format, 5.5 GB: three Lake Ontario/Erie sites (RQ4)"),
       ("Christmas Bird Count", "Audubon's structured winter count: independent check (RQ2)")]
for i, (h, d) in enumerate(src):
    y = 1.45 + i * 1.18
    box(s, 4.95, y, 4.6, 1.02)
    text(s, 5.1, y + 0.06, 4.3, 0.4, h, size=15, bold=True, color=BLACK)
    text(s, 5.1, y + 0.45, 4.3, 0.55, d, size=13)

# 5 Tools + funnel --------------------------------------------------------------------
s = new_slide("From 708k Checklists to 31k",
              "~0:45. Presenter: TODO. DuckDB queries the 9.4 M-row table straight from disk on a laptop. "
              "Filters, one phrase each: inside the Dauphin Island box; complete checklists only, because "
              "only they can show absence; Stationary or Traveling, the two protocols the eBird "
              "best-practices guide keeps; effort recorded, since we use it as a covariate; and one copy of "
              "each shared group checklist, since shared copies duplicate the same birds. Claude Code helped "
              "write and refactor code and gather published trends; we checked its output against the "
              "sources and the CSVs.", rqs=("RQ2",))
picture(s, "filter_funnel.png", 0.35, 0.85, w=5.9, alt="Filter funnel from 708,063 to 31,488 checklists")
tools = [("DuckDB", "SQL on the 9.4 M-row table, no loading into memory"),
         ("Python", "pandas, statsmodels (models), seaborn (figures), Jupyter"),
         ("GitHub", "shared code; only aggregate results in git (eBird terms)"),
         ("Claude Code", "helped write code; output checked against sources")]
for i, (h, d) in enumerate(tools):
    y = 0.9 + i * 1.07
    box(s, 6.6, y, 3.0, 0.92)
    text(s, 6.72, y + 0.04, 2.8, 0.35, h, size=14, bold=True, color=BLACK)
    text(s, 6.72, y + 0.38, 2.8, 0.55, d, size=12)

# 6 Naive trap ------------------------------------------------------------------------
s = new_slide("The Naive Approach Misleads",
              "~0:50. Presenter: TODO. The obvious analysis: add up every Sanderling reported each winter. "
              "That gives +1.8% per year, so the species looks stable. But winter checklists went from 51 "
              "in 2012 to about 315 in 2026, and observers from 10 to 80. More birders find more birds. "
              "Divide by the number of complete checklists and the trend flips to −12.1% per year. The rest "
              "of the pipeline refines that number.", rqs=("RQ3",))
picture(s, "naive_trap.png", 0.4, 0.85, w=9.2, alt="Winter checklists, total Sanderlings and Sanderlings per checklist by year")
text(s, 0.45, 4.15, 9.1, 0.5, "More birders → more birds reported.", size=24, color=ORANGE, bold=True)
text(s, 0.45, 4.6, 9.1, 0.5, "Effort has to be part of the model, not an afterthought.", size=15)

# 7 Model -----------------------------------------------------------------------------
s = new_slide("Methodology: A Hurdle Model",
              "~0:50. Presenter: TODO. Two generalized linear models. A logistic regression answers 'was a "
              "Sanderling seen on this checklist?'. A negative-binomial regression answers 'how many, if "
              "seen?'. Multiply them for the expected count. Covariates: effort, day of season, zone, start "
              "time, weekend, tide, observer skill. Year is a category, so we get one index per year. We "
              "predict each year for one standard checklist, fit a line to log(index), and convert the slope "
              "to annual % change. Repeat 200 times resampling observers to get a 95% interval.",
              rqs=("RQ2",))
row = [("One checklist", "effort, season day, zone, time, tide, observer skill"),
       ("P(seen)", "logistic regression"),
       ("Count if seen", "negative binomial"),
       ("Expected count", "per checklist, per year")]
ops = ["→", "×", "="]
for i, (h, d) in enumerate(row):
    x = 0.45 + i * 2.38
    fill = WHITE if i == 0 else BAND
    box(s, x, 0.95, 1.95, 1.45, fill=fill, line=BORDER if i else MUTED)
    text(s, x + 0.08, 1.02, 1.8, 0.45, h, size=15, bold=True, color=BLACK, align=PP_ALIGN.CENTER)
    text(s, x + 0.08, 1.5, 1.8, 0.85, d, size=12, align=PP_ALIGN.CENTER)
    if i < 3:
        text(s, x + 1.95, 1.3, 0.43, 0.6, ops[i], size=26, bold=True, color=ORANGE, align=PP_ALIGN.CENTER,
             margin=0)
text(s, 0.45, 2.6, 9.1, 0.4, "From yearly index to % per year", size=18, bold=True, color=BLACK)
chain = ["Year as a category: one index per year",
         "Predict a standard checklist: 1 h, 1 km, 1 observer, 9 am, mid-tide",
         "Fit a line to log(index): % per year = 100 × (e^slope − 1)",
         "Repeat 200× resampling observers: 95% interval"]
for i, c in enumerate(chain):
    x = 0.45 + i * 2.38
    box(s, x, 3.1, 1.95, 1.3)
    text(s, x + 0.08, 3.1, 1.8, 1.3, c, size=12, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    if i < 3:
        arrow(s, x + 2.01, 3.62)
text(s, 0.45, 4.6, 9.1, 0.5, [[("Why two parts? ", {"bold": True, "color": ORANGE}),
                               ("Most beach checklists have zero or a few birds, a few have flocks of hundreds.", {})]],
     size=14)

# 8 Bias ladder -----------------------------------------------------------------------
s = new_slide("Building the Pipeline on Sanderling",
              "~0:50. Presenter: TODO. Each row adds one correction. N0 total count: +1.8. N1 per complete "
              "checklist: −12.1, the biggest change. N2 effort caps (over 5 h, 5 km or 10 observers "
              "dropped). N3 beach checklists only: a checklist from the woods that lacks a Sanderling says "
              "nothing about Sanderlings. N4 structured surveys held out for validation. Then the hurdle "
              "model, adding covariates one group at a time. Effort covariates move it most (+2.6 points); "
              "the rest move it less than 1.3 points. Final: −7.9% per year, 95% interval −9.9 to −3.4.",
              rqs=("RQ2", "RQ3"))
picture(s, "sanderling_ladder.png", 0.3, 0.8, w=6.85, h=4.4, alt="Sanderling trend after each pipeline step, N0 to M6")
box(s, 7.35, 0.95, 2.25, 1.55)
text(s, 7.35, 1.0, 2.25, 0.6, "+1.8 → −7.9", size=22, bold=True, color=RED, align=PP_ALIGN.CENTER)
text(s, 7.45, 1.6, 2.05, 0.85, "% per year, naive vs full pipeline", size=12, align=PP_ALIGN.CENTER)
text(s, 7.35, 2.75, 2.25, 0.4, "Biggest moves", size=15, bold=True, color=BLACK)
text(s, 7.35, 3.15, 2.25, 1.9, ["• Per checklist: −13.9 pts", "• Effort covariates: +2.6 pts",
                                "• All other steps: < 1.3 pts each"], size=13)

# 9 Forest ----------------------------------------------------------------------------
s = new_slide("RQ1: 4 of 14 Species Changed",
              "~0:50. Presenter: TODO. Same pipeline on 14 species, one settings profile each: beach species "
              "use beach checklists, others use all habitats or woodland and town. Filled dots have a 95% "
              "interval that excludes zero. Four species changed: Dunlin −22.0, Sanderling −7.9, "
              "Double-crested Cormorant +7.9, Osprey +10.6% per year. Grey diamonds are the Dauphin Island "
              "Christmas Bird Count trend for comparison.", rqs=("RQ1",))
picture(s, "forest_14_species.png", 0.3, 0.75, w=6.65, h=4.5, alt="Forest plot of winter trends for 14 species with CBC trends")
text(s, 7.15, 0.8, 2.5, 0.4, "% per year", size=15, bold=True, color=BLACK)
for i, (v, sp, c) in enumerate([("−22.0", "Dunlin", RED), ("−7.9", "Sanderling", RED),
                                 ("+7.9", "Cormorant", INK), ("+10.6", "Osprey", INK)]):
    y = 1.25 + i * 0.73
    box(s, 7.15, y, 2.45, 0.62)
    text(s, 7.2, y, 0.95, 0.62, v, size=18, bold=True, color=c, anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER)
    text(s, 8.15, y, 1.4, 0.62, sp, size=14, bold=True, anchor=MSO_ANCHOR.MIDDLE)
text(s, 7.15, 4.2, 2.5, 0.9, "Other 10: intervals include zero", size=12, color=MUTED, italic=True)

# 10 Slope ----------------------------------------------------------------------------
s = new_slide("RQ3: Raw Counts Point the Wrong Way",
              "~0:40. Presenter: TODO. Left: naive trend from total counts. Right: the full pipeline. Raw "
              "totals make 13 of 14 species look like they're increasing, by +2 to +32% per year, because "
              "effort grew. After correction, 9 of those 13 are within ±4% of zero. Sanderling flips sign.",
              rqs=("RQ3",))
picture(s, "naive_vs_corrected.png", 0.3, 0.75, w=6.25, h=4.5, alt="Slope chart of naive vs corrected trends for 14 species")
for i, (big, small) in enumerate([("13 / 14", "look like increases in raw totals"),
                                  ("9 of 13", "within ±4% of zero after correction"),
                                  ("Sign flip", "Sanderling: +1.8 → −7.9")]):
    y = 0.95 + i * 1.4
    box(s, 6.75, y, 2.85, 1.2)
    text(s, 6.75, y + 0.05, 2.85, 0.55, big, size=22, bold=True, color=RED if i == 2 else BLACK,
         align=PP_ALIGN.CENTER)
    text(s, 6.85, y + 0.6, 2.65, 0.6, small, size=12, align=PP_ALIGN.CENTER)

# 11 Is it real -----------------------------------------------------------------------
s = new_slide("RQ2: Is It Real?",
              "~0:50. Presenter: TODO. With 14 species and 95% intervals we'd expect 0.7 'significant' results "
              "by chance; we got 4 (P = 0.004). All 4 survive Benjamini-Hochberg false-discovery-rate control "
              "at 5%. 13 of 14 agree in direction with the Dauphin Island Christmas Bird Count. Bottom: our "
              "yearly index (orange) against the CBC count per party-hour (grey), both scaled to their mean. "
              "Sanderling tracks the CBC well. Dunlin's eBird decline is much steeper than the CBC's, which "
              "we treat as an open question.", rqs=("RQ2",))
for i, (big, small) in enumerate([("4 vs 0.7", "significant vs expected by chance (P = 0.004)"),
                                  ("4 / 4", "survive false-discovery-rate control"),
                                  ("13 / 14", "agree in direction with the CBC")]):
    x = 0.45 + i * 3.1
    box(s, x, 0.85, 2.9, 1.15)
    text(s, x, 0.88, 2.9, 0.55, big, size=24, bold=True, color=BLACK, align=PP_ALIGN.CENTER)
    text(s, x + 0.1, 1.42, 2.7, 0.55, small, size=12, align=PP_ALIGN.CENTER)
picture(s, "index_vs_cbc.png", 0.45, 2.15, w=9.1, h=3.0, alt="Yearly index vs Christmas Bird Count for Sanderling and Dunlin")

# 12 Why ------------------------------------------------------------------------------
s = new_slide("Why These Results? (Hypotheses)",
              "~0:30. Presenter: TODO. These are hypotheses, not findings. Sanderling: matches declines across "
              "North America in Smith et al. 2023. Dunlin: the share of beach checklists with Dunlin fell from "
              "about 0.6 to 0.1 and every model step gives −19 to −23, so the eBird signal is real; but the CBC "
              "shows only −2.8, so birds may be moving off the beaches rather than declining. Osprey and "
              "cormorant increases fit known recoveries. TODO: add a source for each.", rqs=("RQ1",))
cards = [("Sanderling ↓", "Matches shorebird declines across North America", "Smith et al. 2023", RED),
         ("Dunlin ↓↓", "Beach signal is real, CBC much flatter: moving off beaches?", "TODO: source / check flats", RED),
         ("Osprey ↑", "Fits the species' long-term recovery", "TODO: source", INK),
         ("Cormorant ↑", "Fits known population increases", "TODO: source", INK)]
for i, (h, d, src_, c) in enumerate(cards):
    x = 0.45 + (i % 2) * 4.65
    y = 0.95 + (i // 2) * 2.1
    box(s, x, y, 4.45, 1.85)
    text(s, x + 0.15, y + 0.1, 4.15, 0.5, h, size=20, bold=True, color=c)
    text(s, x + 0.15, y + 0.65, 4.15, 0.75, d, size=14)
    text(s, x + 0.15, y + 1.4, 4.15, 0.4, src_, size=12, italic=True,
         color=TODO_LINE if src_.startswith("TODO") else MUTED)

# 13 Ontario --------------------------------------------------------------------------
s = new_slide("RQ4: The Same Birds Further North",
              "~0:40. Presenter: TODO. Tracking studies link Ontario birds to the Gulf coast for 5 of our "
              "species. We ran the same pipeline on fall migration at three Ontario sites. Black diamond = "
              "Dauphin Island winter trend. Sanderling declines at Presqu'ile (−4.1) and in the pooled "
              "Ontario Shorebird Survey (−12.0, interval reaches +1.4), which supports the Dauphin Island "
              "decline. Dunlin declines at Presqu'ile and Rondeau. Cormorant and the others are mixed.",
              rqs=("RQ4",))
picture(s, "ontario_comparison.png", 0.3, 0.8, w=7.0, h=4.4, alt="Dot plot of trends by species at Dauphin Island and three Ontario sites")
text(s, 7.5, 0.95, 2.1, 0.5, "Supports", size=22, bold=True, color=ORANGE)
text(s, 7.5, 1.45, 2.1, 1.4, "Sanderling: declines at Presqu'ile and in the pooled Ontario survey", size=13)
text(s, 7.5, 2.85, 2.1, 0.5, "Mixed", size=22, bold=True, color=ORANGE)
text(s, 7.5, 3.35, 2.1, 1.6, "Cormorant rises here but falls at 2 of 3 Ontario sites", size=13)

# 14 Conclusions ----------------------------------------------------------------------
s = new_slide("Conclusions and Limitations",
              "~0:50. Presenter: TODO. One line per research question. Limitations: beach labels come from "
              "location names and a 200 m shoreline rule; a hand-drawn beach polygon would be more exact. "
              "Observer skill is the average species per hour on each observer's other checklists; a "
              "species-accumulation measure would separate skill from site richness. And this is one site "
              "over 14 winters. Thank you, questions?")
concl = [("RQ1", "4 of 14 winter species changed: Sanderling and Dunlin down, Osprey and cormorant up"),
         ("RQ2", "Hurdle model + observer bootstrap; checked against the CBC and chance"),
         ("RQ3", "Effort is the covariate that matters most; raw totals mislead"),
         ("RQ4", "Ontario data supports the Sanderling decline; mixed for others")]
for i, (rq, line) in enumerate(concl):
    y = 0.95 + i * 1.02
    chip(s, 0.45, y + 0.2, rq, w=0.8, h=0.38, size=14)
    text(s, 1.4, y, 4.6, 0.85, line, size=14, anchor=MSO_ANCHOR.MIDDLE)
box(s, 6.35, 0.95, 3.25, 3.0, fill=WHITE, line=MUTED)
text(s, 6.5, 1.0, 3.0, 0.5, "Limitations", size=20, bold=True, color=ORANGE)
text(s, 6.5, 1.55, 3.0, 3.3, ["• Beach labels come from location names; a drawn beach polygon would be exact",
                              "• Observer skill mixes skill with site richness",
                              "• One site, 14 winters"], size=13, spacing=8)

prs.save(OUT)
print("saved", OUT, n_slide, "slides")
