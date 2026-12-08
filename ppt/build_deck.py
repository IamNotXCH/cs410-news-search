"""Build the CS410 final-project presentation (python-pptx).

Run:  python build_deck.py      (writes CS410_News_Search_Final.pptx next to this file)
Numbers come from the repository's own result files:
  cs410_rec/README.md, data/results/test.json, search_eval/results.json, docs/pens-run-summary.json
Screenshots in ./screenshots were taken from the running Streamlit page (real PENS sample).
"""
import math
from pathlib import Path

from PIL import ImageFont
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt
from PIL import Image

HERE = Path(__file__).resolve().parent
SHOTS = HERE / "screenshots"
OUT = HERE / "CS410_News_Search_Final.pptx"

# ---- palette: ink navy dominates, vermilion accent, slate support ------------
INK = RGBColor(0x14, 0x21, 0x3D)
ACCENT = RGBColor(0xE4, 0x57, 0x2E)
SLATE = RGBColor(0x4A, 0x6F, 0xA5)
TINT = RGBColor(0xEE, 0xF2, 0xF7)
TEXT = RGBColor(0x1F, 0x29, 0x37)
MUTED = RGBColor(0x5B, 0x65, 0x73)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
GREEN = RGBColor(0x1A, 0x7F, 0x5A)
HEAD = "Cambria"
BODY = "Calibri"
MONO = "Courier New"

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]

CHECK = []  # (slide_no, name, w, h, paragraphs[(text,size,bold,font)])
_slide_no = [0]


def new_slide(dark=False):
    s = prs.slides.add_slide(BLANK)
    _slide_no[0] += 1
    bg = s.background.fill
    bg.solid()
    bg.fore_color.rgb = INK if dark else WHITE
    return s


def rect(slide, x, y, w, h, fill, shape=MSO_SHAPE.RECTANGLE, radius=None, line=None, name=None):
    sp = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    sp.shadow.inherit = False
    if fill is None:
        sp.fill.background()
    else:
        sp.fill.solid()
        sp.fill.fore_color.rgb = fill
    if line is None:
        sp.line.fill.background()
    else:
        sp.line.color.rgb = line
        sp.line.width = Pt(1)
    if radius is not None and shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        sp.adjustments[0] = radius
    if name:
        sp.name = name
    return sp


def card(slide, x, y, w, h, fill=TINT, name=None):
    return rect(slide, x, y, w, h, fill, MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.06, name=name)


def tb(slide, x, y, w, h, paras, size=14, color=TEXT, bold=False, font=BODY, align=PP_ALIGN.LEFT,
       anchor=MSO_ANCHOR.TOP, space_after=0, name=None, check=True):
    """paras: list of paragraphs; a paragraph is str or list of (text, opts) runs."""
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        box.name = name
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    if isinstance(paras, str):
        paras = [paras]
    meta = []
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        if space_after:
            p.space_after = Pt(space_after)
        runs = [(para, {})] if isinstance(para, str) else para
        ptxt, psize, pbold, pfont = "", size, bold, font
        for text, o in runs:
            r = p.add_run()
            r.text = text
            f = r.font
            f.name = o.get("font", font)
            f.size = Pt(o.get("size", size))
            f.bold = o.get("bold", bold)
            f.italic = o.get("italic", False)
            f.color.rgb = o.get("color", color)
            ptxt += text
            psize = max(psize, o.get("size", size)) if o.get("size") else psize
            pfont = o.get("font", font)
            pbold = o.get("bold", bold)
        meta.append((ptxt, psize, pbold, pfont))
    if check:
        CHECK.append((_slide_no[0], (name or meta[0][0][:30]), w, h, meta, space_after))
    return box


def title(slide, text, dark=False):
    tb(slide, 0.6, 0.4, 12.1, 0.8, text, size=30, bold=True, font=HEAD,
       color=WHITE if dark else INK, anchor=MSO_ANCHOR.MIDDLE, name="Title")


def badge(slide, x, y, d, label, fill=ACCENT, color=WHITE, size=16):
    c = rect(slide, x, y, d, d, fill, MSO_SHAPE.OVAL)
    tf = c.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = label
    r.font.size = Pt(size)
    r.font.bold = True
    r.font.name = BODY
    r.font.color.rgb = color
    return c


def picture(slide, path, x, y, w=None, h=None, name=None, border=True):
    im = Image.open(path)
    ar = im.size[0] / im.size[1]
    if w is not None:
        h = w / ar
    else:
        w = h * ar
    pic = slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w), Inches(h))
    if border:
        pic.line.color.rgb = RGBColor(0xC9, 0xD1, 0xDC)
        pic.line.width = Pt(1)
    if name:
        pic.name = name
        pic._element.nvPicPr.cNvPr.set("descr", name)
    return pic, w, h


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def style_chart_text(chart, size=12):
    chart.font.size = Pt(size)
    chart.font.name = BODY
    chart.font.color.rgb = TEXT


# =============================================================================
# 1. Title
# =============================================================================
s = new_slide(dark=True)
tb(s, 0.8, 1.4, 7.2, 2.3, "Explainable Personalized News Search", size=44, bold=True, font=HEAD,
   color=WHITE, name="Title")
tb(s, 0.8, 3.75, 6.8, 1.1,
   "Keyword search that reorders results by what each reader has already read, and says why.",
   size=20, color=RGBColor(0xCA, 0xD6, 0xEA), name="Subtitle")
tb(s, 0.8, 5.05, 7.2, 0.45, "Chenhao Xu · Zhongjie Dai · Chengyu Yin", size=20, bold=True,
   color=WHITE, name="Team names")
tb(s, 0.8, 5.65, 7.0, 0.8,
   ["CS 410 Text Information Systems · Final Project",
    "Built on the Microsoft PENS news dataset"],
   size=16, color=RGBColor(0x9F, 0xB3, 0xD1), space_after=4, name="Course line")
# decorative "result cards" mock (motif of the deck)
for i, (yy, chip) in enumerate([(1.55, None), (3.05, "▲ 2"), (4.55, "▼ 1")]):
    c = rect(s, 8.5, yy, 4.1, 1.25, RGBColor(0x22, 0x33, 0x58), MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08)
    rect(s, 8.8, yy + 0.25, 2.5 if i != 1 else 2.2, 0.16, RGBColor(0xCA, 0xD6, 0xEA), MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.5)
    rect(s, 8.8, yy + 0.6, 3.4, 0.1, RGBColor(0x5B, 0x72, 0x9C), MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.5)
    rect(s, 8.8, yy + 0.82, 2.9, 0.1, RGBColor(0x5B, 0x72, 0x9C), MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.5)
    if chip:
        col = ACCENT if "▲" in chip else RGBColor(0x5B, 0x72, 0x9C)
        pill = rect(s, 11.65, yy + 0.2, 0.75, 0.34, col, MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.5)
        tf = pill.text_frame
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = chip
        r.font.size = Pt(13)
        r.font.bold = True
        r.font.name = BODY
        r.font.color.rgb = WHITE
notes(s, "大家好，我们这个项目是一个『可解释的个性化新闻搜索』。右边的示意图是最终页面的缩影：用户搜一个关键词，先看到普通搜索结果；选一个读者之后，系统根据他的阅读历史把部分结果往前排（▲），并且告诉他为什么。接下来我会按这个顺序讲：数据怎么来的、系统怎么设计、用了哪些方法、怎么评估、结果如何，最后现场看一下页面。")

# =============================================================================
# 2. What the system does
# =============================================================================
s = new_slide()
title(s, "What the system does")
steps = [
    ("1", "Search",
     "The user types a keyword. BM25 ranks news articles by how well their title and body match it, "
     "like an ordinary search engine. Every reader sees this order first."),
    ("2", "Personalize",
     "Pick a reader (an anonymous PENS user) and the same results are reranked using that person's "
     "reading history: which articles they clicked and how long they stayed. With no history, the BM25 order stays."),
    ("3", "Explain",
     "A result that moves up gets a ▲ marker and a one-line reason, for example "
     "“Similar to an article you read”. Results are only reordered, never removed, so personalization cannot hide what was searched for."),
]
x0, cw, gap = 0.6, 3.9, 0.2
for i, (n, head, body) in enumerate(steps):
    x = x0 + i * (cw + gap)
    card(s, x, 1.5, cw, 3.65)
    badge(s, x + 0.3, 1.8, 0.6, n)
    tb(s, x + 1.1, 1.8, cw - 1.4, 0.6, head, size=22, bold=True, font=HEAD, color=INK,
       anchor=MSO_ANCHOR.MIDDLE)
    tb(s, x + 0.3, 2.7, cw - 0.6, 2.3, body, size=16, name=f"Step {n} text")
card(s, 0.6, 5.45, 12.1, 1.45, fill=INK)
tb(s, 0.95, 5.65, 11.4, 1.1,
   [[("Why PENS? ", {"bold": True, "color": WHITE}),
     ("PENS is a real news-reading log with every user's click history and dwell time, "
      "so personalization can be measured offline instead of guessed. It has no search queries, "
      "so the search side is evaluated separately with queries we wrote ourselves.",
      {"color": RGBColor(0xDD, 0xE6, 0xF3)})]],
   size=15, name="Why PENS")
notes(s, "先讲系统做什么，三步。第一步是普通的关键词搜索，用 BM25。第二步，选一个读者，系统用他的阅读历史（点了哪些文章、每篇读了多久）把同一批结果重新排序。第三步是解释：往前排的结果会带一个 ▲ 标记和一句理由。注意我们只是重排，不会把结果删掉，所以不会因为个性化而看不到用户搜的东西。下面这块说明为什么用 PENS：它有真实的阅读历史和停留时长，可以离线评估个性化；但它没有搜索查询，所以搜索部分我们自己写了查询来评估。")

# =============================================================================
# 3. Architecture
# =============================================================================
s = new_slide()
title(s, "System architecture: five modules, two fixed interfaces")
mods = [
    ("1", "Data preparation", "cs410_data",
     "Samples whole impressions by time (train / tune / test) and writes articles, inputs and labels as JSONL files."),
    ("2", "Search index", "cs410_search",
     "Loads all 20,439 articles into one SQLite file that serves both BM25 and TF-IDF search."),
    ("3", "Retrieve", "retrieve(query, k, method)",
     "Takes a keyword query and returns the top-k articles with a relevance score."),
    ("4", "Rank", "rank(candidates, history, method)",
     "Scores those same articles for one reader from their reading history, using one of three methods."),
    ("5", "Fuse and show", "cs410_app · Streamlit",
     "Merges the two rankings, adds ▲ / ▼ markers and reasons, and draws the web page."),
]
bw, bg = 2.16, 0.32
for i, (n, head, mod, desc) in enumerate(mods):
    x = 0.6 + i * (bw + bg)
    card(s, x, 1.5, bw, 3.75)
    badge(s, x + 0.2, 1.7, 0.5, n, size=15)
    tb(s, x + 0.2, 2.35, bw - 0.4, 0.6, head, size=17, bold=True, font=HEAD, color=INK)
    tb(s, x + 0.2, 2.95, bw - 0.4, 0.5, mod, size=11, font=MONO, color=SLATE)
    tb(s, x + 0.2, 3.5, bw - 0.4, 1.7, desc, size=14, name=f"Module {n} text")
    if i < 4:
        a = rect(s, x + bw + 0.05, 3.2, 0.22, 0.4, ACCENT, MSO_SHAPE.ISOSCELES_TRIANGLE)
        a.rotation = 90
card(s, 0.6, 5.55, 5.95, 1.3, fill=TINT)
tb(s, 0.85, 5.7, 5.5, 1.0,
   [[("Offline evaluation. ", {"bold": True, "color": INK}),
     ("Reuses the same prepared data and index to score ranking quality: cs410_rec.evaluate for recommendation, search_eval for search.", {})]],
   size=14, name="Eval strip")
card(s, 6.75, 5.55, 5.95, 1.3, fill=TINT)
tb(s, 7.0, 5.7, 5.5, 1.0,
   [[("Fixed interfaces. ", {"bold": True, "color": INK}),
     ("retrieve() and rank() were agreed on day one, so data, recommendation and the web page could be built in parallel and plugged together.", {})]],
   size=14, name="Interface strip")
notes(s, "这是整体架构，五个模块从左到右。1) 数据准备：从 PENS 原始文件抽样，输出 JSONL。2) 搜索索引：把 20,439 篇文章放进一个 SQLite 文件，BM25 和 TF-IDF 都从它读。3) retrieve：输入关键词，返回前 k 篇和相关度分数。4) rank：给定候选文章和读者的历史，输出个性化分数。5) 融合与页面：把两个排名合并，加上 ▲▼ 和理由，用 Streamlit 画出来。下面一条是离线评估，复用同一份数据和索引；另一条强调 retrieve 和 rank 两个接口一开始就约定好了，所以三个人可以并行开发。")

# =============================================================================
# 4. Data
# =============================================================================
s = new_slide()
title(s, "Data: how the PENS sample was built")
tb(s, 0.6, 1.45, 5.8, 1.9,
   ["PENS is a Microsoft news-reading log. One impression is the list of about 30 articles shown to one user at one moment, "
    "with a label for each article: clicked or not.",
    "Each user also carries a history of earlier clicks and how many seconds they stayed on each article."],
   size=15, space_after=8, name="PENS intro")
tb(s, 0.6, 3.55, 5.8, 0.4, "What our preparation script does", size=17, bold=True, font=HEAD, color=INK)
tb(s, 0.6, 4.0, 5.8, 3.0,
   [[("Split by time, not at random. ", {"bold": True}), ("Later days are never used to train for earlier ones.", {})],
    [("Sample whole impressions ", {"bold": True}), ("with a fixed seed (410), keeping every candidate, so metrics are computed on real shown lists.", {})],
    [("No leakage. ", {"bold": True}), ("A ranking may only use history from before the impression. The current click and its dwell time live only in the label files.", {})]],
   size=14, space_after=7, name="Prep rules")

# table (right)
rows = [("Split", "Dates (2019)", "Raw impressions", "Sampled", "Used for"),
        ("Train", "Jun 14 – 30", "308,883", "5,000", "Fit the models"),
        ("Tune", "Jul 1 – 4", "91,117", "1,000", "Choose regularization"),
        ("Test", "Jul 5 – 12", "100,000", "1,000", "Final one-time test")]
colw = [0.75, 1.4, 1.3, 0.95, 1.5]
tx, ty = 6.8, 1.5
tbl = s.shapes.add_table(len(rows), len(colw), Inches(tx), Inches(ty), Inches(sum(colw)), Inches(2.3)).table
tbl.first_row = True
for j, wv in enumerate(colw):
    tbl.columns[j].width = Inches(wv)
for i, row in enumerate(rows):
    tbl.rows[i].height = Inches(0.5 if i == 0 else 0.62)
    for j, val in enumerate(row):
        cell = tbl.cell(i, j)
        cell.margin_left = cell.margin_right = Inches(0.08)
        cell.margin_top = cell.margin_bottom = Inches(0.04)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.fill.solid()
        cell.fill.fore_color.rgb = INK if i == 0 else (TINT if i % 2 else WHITE)
        tf = cell.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.RIGHT if j in (2, 3) else PP_ALIGN.LEFT
        r = p.add_run()
        r.text = val
        r.font.size = Pt(13 if i else 13)
        r.font.name = BODY
        r.font.bold = (i == 0) or j == 0
        r.font.color.rgb = WHITE if i == 0 else TEXT
CHECK.append((_slide_no[0], "table", sum(colw), 2.3, [("x", 13, False, BODY)], 0))
# stat callouts
stats = [("20,439", "articles in the search corpus"), ("0", "candidates missing from the article table"),
         ("7,000", "impressions delivered (5,000 + 1,000 + 1,000)"), ("≤ 30", "history clicks kept per impression")]
for i, (big, small) in enumerate(stats):
    cx = 6.8 + (i % 2) * 3.05
    cy = 4.2 + (i // 2) * 1.4
    card(s, cx, cy, 2.85, 1.25)
    tb(s, cx + 0.2, cy + 0.1, 2.6, 0.55, big, size=28, bold=True, font=HEAD, color=ACCENT)
    tb(s, cx + 0.2, cy + 0.65, 2.5, 0.55, small, size=12, color=MUTED, name=f"stat {big}")
notes(s, "数据部分。PENS 是微软的新闻阅读日志。一个 impression 就是某个用户在某一时刻看到的约 30 篇候选文章列表，每篇标了点没点；每个用户还带着之前的点击历史和每次停留的秒数。我们的处理脚本做了三件事：第一，按时间切分，6 月 14–30 日训练，7 月 1–4 日调参，7 月 5–12 日做最终评估，这样不会用未来的数据去预测过去。第二，用固定随机种子 410 抽整条 impression，不丢候选，所以指标是在真实的展示列表上算的。第三，防泄漏：排序只能用展示之前的历史，当次点击和当次停留时长只放在标签文件里。右边表格是每个切分的原始数量和抽样数量，下面是几个关键数字：语料 20,439 篇文章，没有候选找不到对应文章，一共交付 7,000 条 impression。")

# =============================================================================
# 5. Search methods
# =============================================================================
s = new_slide()
title(s, "Search: BM25 and TF-IDF over the same corpus")
cols = [
    ("B", "BM25", "SQLite FTS5 inverted index",
     "Scores an article by how often the query words appear in it, but with diminishing returns for repeats "
     "and a correction so that long articles are not favored. Title and body are indexed separately: a title match counts 2x, a body match 1x.",
     "Default method on the web page"),
    ("T", "TF-IDF + cosine", "Sparse word vectors",
     "Turns every article into a weighted word vector: words that are rare in the corpus get a high weight (IDF), "
     "repeated words get a log-scaled weight (TF). Articles are ranked by cosine similarity to the query. Title and body are merged, with no title boost.",
     "Also reused to build user profiles"),
]
for i, (letter, head, sub, body, foot) in enumerate(cols):
    x = 0.6 + i * 6.2
    card(s, x, 1.5, 5.9, 4.15)
    badge(s, x + 0.3, 1.8, 0.62, letter, fill=ACCENT if i == 0 else SLATE, size=20)
    tb(s, x + 1.1, 1.75, 4.6, 0.45, head, size=22, bold=True, font=HEAD, color=INK)
    tb(s, x + 1.1, 2.2, 4.6, 0.35, sub, size=12, font=MONO, color=MUTED)
    tb(s, x + 0.3, 2.85, 5.3, 2.2, body, size=16, name=f"{head} body")
    tb(s, x + 0.3, 5.1, 5.3, 0.4, foot, size=13, bold=True, color=ACCENT if i == 0 else SLATE)
card(s, 0.6, 5.9, 12.1, 1.05, fill=INK)
tb(s, 0.95, 6.05, 11.4, 0.8,
   [[("Same interface for both: ", {"bold": True, "color": WHITE}),
     ("retrieve(query, k, method) returns the top-k article IDs with scores. Having two methods lets us measure which one ranks better on the same labeled queries.",
      {"color": RGBColor(0xDD, 0xE6, 0xF3)})]], size=15, name="Interface line")
notes(s, "搜索部分我们实现了两种方法，用同一份语料。BM25：基于 SQLite 的 FTS5 倒排索引，直观地说就是看查询词在文章里出现多少次，但重复出现的收益递减，并且对长文章做长度修正；标题和正文分开建索引，标题命中算 2 倍权重。TF-IDF：把每篇文章变成加权词向量，稀有词权重高，词频取对数，然后用余弦相似度排序，标题和正文合在一起，没有标题加权。两者都封装在 retrieve(query, k, method) 里。做两种的原因是可以在同一批人工标注的查询上比较谁更好，另外 TF-IDF 向量后面还会用来构造用户画像。网页默认用 BM25。")

# =============================================================================
# 6. Recommendation methods
# =============================================================================
s = new_slide()
title(s, "Recommendation: three ways to score for one reader")
recs = [
    ("Popularity", "Baseline",
     "Ranks an article by how many times it was clicked in the training split. It ignores who is reading, so it shows what a personal signal has to beat."),
    ("TF-IDF user profile", "Content-based",
     "Averages the TF-IDF vectors of the reader's last 30 clicked articles, weighting each by reading time, then ranks candidates by cosine similarity to that profile."),
    ("Logistic regression", "Learned",
     "Learns from past clicks with three features: profile similarity, the share of the reader's clicks in the candidate's category, and log popularity. Regularization was chosen on the tune split."),
]
for i, (head, tag, body) in enumerate(recs):
    y = 1.45 + i * 1.85
    card(s, 0.6, y, 7.2, 1.7)
    tb(s, 0.85, y + 0.15, 4.0, 0.4, head, size=18, bold=True, font=HEAD, color=INK)
    pill = rect(s, 6.3, y + 0.17, 1.30, 0.32, SLATE, MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.5)
    tf = pill.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = tag
    r.font.size = Pt(12)
    r.font.bold = True
    r.font.name = BODY
    r.font.color.rgb = WHITE
    tb(s, 0.85, y + 0.6, 6.7, 1.05, body, size=14, name=f"{head} text")

# right: dwell weight panel
card(s, 8.0, 1.45, 4.7, 5.5, fill=WHITE)
rect(s, 8.0, 1.45, 4.7, 5.5, None, MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.03, line=RGBColor(0xC9, 0xD1, 0xDC))
tb(s, 8.25, 1.6, 4.2, 0.4, "Longer reading counts more", size=18, bold=True, font=HEAD, color=INK)
tb(s, 8.25, 2.05, 4.2, 1.0,
   "Each history click gets a weight between 1 and 2 from its dwell time t (seconds), capped at 180 s so one very long stay cannot dominate.",
   size=14, name="Dwell text")
tb(s, 8.25, 3.1, 4.3, 0.4, "w(t) = 1 + ln(1 + min(t, 180)) / ln(181)", size=12, font=MONO, color=ACCENT, bold=True)
ts = [0, 10, 30, 60, 90, 120, 180]
cd = CategoryChartData()
cd.categories = [str(t) for t in ts]
cd.add_series("Weight", [round(1 + math.log1p(min(t, 180)) / math.log1p(180), 3) for t in ts])
gf = s.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, Inches(8.2), Inches(3.55), Inches(4.35), Inches(3.3), cd)
gf.name = "Dwell weight chart"
ch = gf.chart
style_chart_text(ch, 12)
ch.has_legend = False
ch.has_title = False
ser = ch.plots[0].series[0]
ser.format.line.color.rgb = ACCENT
ser.format.line.width = Pt(2.5)
ser.smooth = False
ser.marker.format.fill.solid()
ser.marker.format.fill.fore_color.rgb = ACCENT
ser.marker.format.line.color.rgb = ACCENT
va = ch.value_axis
va.minimum_scale, va.maximum_scale, va.major_unit = 1.0, 2.0, 0.25
va.major_gridlines.format.line.color.rgb = RGBColor(0xDD, 0xE3, 0xEA)
va.format.line.fill.background()
va.tick_labels.font.size = Pt(12)
va.tick_labels.number_format = "0.00"
va.tick_labels.number_format_is_linked = False
va.has_title = True
va.axis_title.text_frame.text = "weight"
va.axis_title.text_frame.paragraphs[0].runs[0].font.size = Pt(12)
va.axis_title.text_frame.paragraphs[0].runs[0].font.bold = False
ca = ch.category_axis
ca.tick_labels.font.size = Pt(12)
ca.has_title = True
ca.axis_title.text_frame.text = "dwell time t (seconds)"
ca.axis_title.text_frame.paragraphs[0].runs[0].font.size = Pt(12)
ca.axis_title.text_frame.paragraphs[0].runs[0].font.bold = False
notes(s, "推荐部分有三种方法，都是对同一批候选文章打分。第一个是热门度，按训练集里被点击的次数排，它完全不看读者是谁，作为基线。第二个是 TF-IDF 用户画像：把读者最近 30 篇点击过的文章的 TF-IDF 向量按阅读时长加权平均，得到一个兴趣向量，再和每篇候选算余弦相似度。第三个是逻辑回归，用三个特征：候选和画像的相似度、候选所属类别在读者点击里占的比例、候选的热门度，用训练段的点击标签学习，正则强度在调参段上选。右边是停留时长权重：每次历史点击权重在 1 到 2 之间，读得越久权重越大，超过 180 秒封顶，避免某一次异常长的停留主导整个画像。图上是这个公式的曲线。")

# =============================================================================
# 7. Fusion and explanations
# =============================================================================
s = new_slide()
title(s, "Combining relevance and personalization, with reasons")
tb(s, 0.6, 1.4, 6.2, 0.4, "Rank fusion", size=19, bold=True, font=HEAD, color=INK)
tb(s, 0.6, 1.85, 6.3, 0.5, "score = 0.7 × relevance rank + 0.3 × recommendation rank", size=13, font=MONO, bold=True, color=ACCENT,
   name="Fusion formula")
tb(s, 0.6, 2.5, 6.2, 1.3,
   "Each retrieved article has a rank from BM25 and a rank from the recommender. We blend the two ranks and sort, lowest score first. "
   "The 0.7 weight favors what was searched, so personalization nudges the order instead of overriding it.",
   size=14, name="Fusion text")
# worked example table
ex_rows = [("Article", "Relevance rank", "Rec. rank", "Score", "Final"),
           ("A", "1", "5", "0.7×1 + 0.3×5 = 2.2", "2nd"),
           ("B", "2", "1", "0.7×2 + 0.3×1 = 1.7", "1st  ▲1"),
           ("C", "3", "2", "0.7×3 + 0.3×2 = 2.7", "3rd")]
ecw = [0.8, 1.25, 1.0, 2.05, 1.1]
et = s.shapes.add_table(4, 5, Inches(0.6), Inches(4.0), Inches(sum(ecw)), Inches(2.0)).table
for j, wv in enumerate(ecw):
    et.columns[j].width = Inches(wv)
for i, row in enumerate(ex_rows):
    et.rows[i].height = Inches(0.5)
    for j, val in enumerate(row):
        c = et.cell(i, j)
        c.margin_left = c.margin_right = Inches(0.06)
        c.vertical_anchor = MSO_ANCHOR.MIDDLE
        c.fill.solid()
        c.fill.fore_color.rgb = INK if i == 0 else (ACCENT if (i == 2) else TINT)
        p = c.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT
        r = p.add_run()
        r.text = val
        r.font.size = Pt(13)
        r.font.name = BODY
        r.font.bold = i == 0 or i == 2
        r.font.color.rgb = WHITE if (i == 0 or i == 2) else TEXT
CHECK.append((_slide_no[0], "example table", sum(ecw), 2.0, [("x", 13, False, BODY)], 0))
tb(s, 0.6, 6.2, 6.2, 0.7, "Worked example: B is ranked 2nd by relevance but 1st by the recommender, so it moves up one place.",
   size=13, color=MUTED, name="Example caption")

tb(s, 7.2, 1.4, 5.5, 0.4, "Three kinds of reasons", size=19, bold=True, font=HEAD, color=INK)
reasons = [
    ("Content similarity", "The article is close (cosine ≥ 0.10) to one the reader read.",
     "Similar to “<article title>”, which you read"),
    ("Category", "The article's category covers at least 20% of recent clicks, and at least 3 articles.",
     "8 of your last 20 articles were in Sports"),
    ("Popularity", "Other readers clicked it at least twice in the training split.",
     "Clicked 11 times by other readers"),
]
for i, (h, cond, ex) in enumerate(reasons):
    y = 1.9 + i * 1.5
    card(s, 7.2, y, 5.5, 1.38)
    tb(s, 7.45, y + 0.1, 5.0, 0.35, h, size=16, bold=True, color=INK)
    tb(s, 7.45, y + 0.46, 5.0, 0.5, cond, size=13, color=TEXT, name=f"reason cond {h}")
    tb(s, 7.45, y + 0.98, 5.0, 0.35, ex, size=12, color=GREEN, name=f"reason ex {h}")
tb(s, 7.2, 6.45, 5.5, 0.55, "A reason is shown only on results that moved up, and only when the evidence exists.",
   size=13, bold=True, color=ACCENT, name="Reason rule")
notes(s, "这一页讲怎么把搜索和推荐合起来，以及理由怎么来的。融合用的是『排名加权』：每篇检索到的文章有一个 BM25 相关度排名，一个推荐排名，分数 = 0.7×相关度排名 + 0.3×推荐排名，分数越小越靠前。0.7 偏向用户搜的内容，所以个性化只是微调，不会盖过查询本身。左下角是一个小例子：文章 B 相关度第 2、推荐第 1，得分 1.7，最终升到第 1。右边是三类理由：内容相似（和读过的某篇文章余弦相似度≥0.10）、类别（该类别占最近点击至少 20% 且至少 3 篇）、热门（训练段被其他人点击至少 2 次）。有两条规则：只有排名上升的结果才显示理由；没有依据就不写。0.10 这个阈值是我们看了 220 次搜索的结果后定的，因为候选和读者的余弦相似度本来就偏低，中位数只有 0.11 左右。")

# =============================================================================
# 8. Evaluation design
# =============================================================================
s = new_slide()
title(s, "How we evaluate: two separate experiments")
evals = [
    ("Recommendation", "offline, on PENS",
     [[("Data. ", {"bold": True}), ("1,000 held-out test impressions: 31,240 candidates, 1,875 clicks (about 6%).", {})],
      [("Procedure. ", {"bold": True}), ("For each impression, rank all candidates using only history from before it, then compare with what was actually clicked.", {})],
      [("Metrics. ", {"bold": True}), ("NDCG@10 (main) and MRR@10, averaged over impressions. A random order is the reference, and paired differences come with standard errors.", {})]]),
    ("Search", "manual, 10 queries",
     [[("Data. ", {"bold": True}), ("PENS has no search queries, so we wrote 10, each with a one-sentence intent that defines “relevant”.", {})],
      [("Procedure. ", {"bold": True}), ("The top 5 of BM25 and TF-IDF were pooled, deduplicated and shuffled so the judge could not tell the method, then graded 0 / 1 / 2 (85 articles).", {})],
      [("Metric. ", {"bold": True}), ("NDCG@5 for both methods against the same ideal ordering of all graded articles.", {})]]),
]
for i, (head, sub, paras) in enumerate(evals):
    x = 0.6 + i * 6.2
    card(s, x, 1.45, 5.9, 3.95)
    tb(s, x + 0.3, 1.6, 3.3, 0.45, head, size=22, bold=True, font=HEAD, color=INK)
    tb(s, x + 3.2, 1.7, 2.5, 0.35, sub, size=13, color=ACCENT, bold=True, align=PP_ALIGN.RIGHT)
    tb(s, x + 0.3, 2.25, 5.35, 3.1, paras, size=16, space_after=8, name=f"{head} eval")
card(s, 0.6, 5.65, 12.1, 1.3, fill=INK)
tb(s, 0.95, 5.8, 5.6, 1.1,
   [[("NDCG ", {"bold": True, "color": WHITE}),
     ("rewards putting relevant items near the top; 1.0 is a perfect order.", {"color": RGBColor(0xDD, 0xE6, 0xF3)})]],
   size=15, name="NDCG def")
tb(s, 6.9, 5.8, 5.5, 1.1,
   [[("MRR ", {"bold": True, "color": WHITE}),
     ("is 1 divided by the rank of the first clicked article, so it asks how fast a reader finds something they want.", {"color": RGBColor(0xDD, 0xE6, 0xF3)})]],
   size=15, name="MRR def")
notes(s, "评估分两套。推荐部分是离线评估：用 1,000 条留出的测试 impression，共 31,240 个候选、1,875 次点击，点击率大约 6%。对每条 impression，只用展示之前的历史给所有候选排序，然后和真实点击比较。主指标 NDCG@10，辅助指标 MRR@10，对所有 impression 取平均，并且和随机排序对照，对比两个方法时用逐条配对差值加标准误。搜索部分：PENS 没有查询日志，所以我们自己写了 10 条查询，每条配一句话说明什么算相关。把 BM25 和 TF-IDF 各自前 5 条合并、去重、打乱顺序，让标注的人看不出是哪个方法找的，然后按 0/1/2 打分，一共标了 85 篇，最后算 NDCG@5。下面两个指标的直观解释：NDCG 看相关的是否排得靠前，1.0 是完美；MRR 看第一个被点击的文章排在第几，取倒数。")

# =============================================================================
# 9. Recommendation results
# =============================================================================
s = new_slide()
title(s, "Results: personalization clearly beats a random order")
cd = CategoryChartData()
cd.categories = ["Random", "Popularity", "Profile (equal weights)", "Profile (dwell-weighted)", "Logistic regression"]
cd.add_series("NDCG@10", [0.2149, 0.2157, 0.2891, 0.2892, 0.3102])
cd.add_series("MRR@10", [0.1786, 0.1801, 0.2601, 0.2613, 0.2831])
gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.5), Inches(1.4), Inches(7.6), Inches(5.5), cd)
gf.name = "Recommendation results chart"
ch = gf.chart
style_chart_text(ch, 12)
ch.has_legend = True
ch.legend.position = XL_LEGEND_POSITION.TOP
ch.legend.include_in_layout = False
ch.legend.font.size = Pt(13)
ch.has_title = False
plot = ch.plots[0]
plot.gap_width = 60
plot.overlap = -5
plot.has_data_labels = True
dl = plot.data_labels
dl.number_format = "0.000"
dl.number_format_is_linked = False
dl.position = XL_LABEL_POSITION.OUTSIDE_END
dl.font.size = Pt(11)
for ser, col in zip(plot.series, (INK, ACCENT)):
    ser.format.fill.solid()
    ser.format.fill.fore_color.rgb = col
va = ch.value_axis
va.minimum_scale, va.maximum_scale, va.major_unit = 0, 0.4, 0.1
va.major_gridlines.format.line.color.rgb = RGBColor(0xDD, 0xE3, 0xEA)
va.format.line.fill.background()
va.tick_labels.font.size = Pt(12)
va.tick_labels.number_format = "0.0"
va.tick_labels.number_format_is_linked = False
ch.category_axis.tick_labels.font.size = Pt(12)
callouts = [
    ("+0.021", "Logistic regression over the profile, NDCG@10 (standard error 0.006): about 3.4 standard errors, so unlikely to be noise."),
    ("+0.0001", "Dwell-time weighting over equal weights (standard error 0.0012). On this data, reading time did not help."),
    ("≈ random", "Popularity (0.216 vs 0.215): only 5,000 training impressions, so most candidates have zero clicks."),
]
for i, (big, small) in enumerate(callouts):
    y = 1.45 + i * 1.85
    card(s, 8.4, y, 4.3, 1.7)
    tb(s, 8.65, y + 0.1, 3.9, 0.55, big, size=26, bold=True, font=HEAD, color=ACCENT)
    tb(s, 8.65, y + 0.68, 3.85, 1.0, small, size=14, name=f"callout {big}")
notes(s, "推荐结果。图里是 1,000 条测试 impression 上的 NDCG@10（深色）和 MRR@10（橙色）。随机是 0.215，热门度几乎一样 0.216，因为我们只用了 5,000 条训练 impression 统计热门度，大部分候选文章一次点击都没有。个性化的两种画像方法到 0.289，逻辑回归到 0.310，相对随机提升大约 35% 到 44%。右边三个结论：第一，逻辑回归比画像高 0.021，标准误 0.006，大约 3.4 个标准误，不太可能是噪声；第二，停留时长加权和等权几乎没有差别，差值 0.0001、标准误 0.0012，所以在这批数据上看不出阅读时长带来提升；第三，热门度基本等于随机，原因就是训练数据太少。")

# =============================================================================
# 10. Search results
# =============================================================================
s = new_slide()
title(s, "Results: BM25 finds more relevant articles than TF-IDF")
queries = ["women's world cup", "heart attack symptoms", "trade war tariffs", "hurricane", "nba free agency",
           "iran", "measles outbreak", "democratic debate", "chicken recipes", "electric cars"]
bm = [0.9026, 0.9806, 1.0, 0.90, 1.0, 1.0, 1.0, 1.0, 0.80, 0.84]
tf = [1.0, 0.5459, 0.7021, 0.77, 0.68, 0.90, 1.0, 1.0, 0.70, 0.22]
# exact per-query values from search_eval/results.json
import json
res = json.load(open("/work/nvme/bhrm/zhongjie/cs410/cs410-news-search/search_eval/results.json"))
bm = [round(q["bm25"]["ndcg@5"], 3) for q in res["queries"]]
tf = [round(q["tfidf"]["ndcg@5"], 3) for q in res["queries"]]
queries = [q["query"] for q in res["queries"]]
cd = CategoryChartData()
cd.categories = queries
cd.add_series("BM25", bm)
cd.add_series("TF-IDF", tf)
gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(0.5), Inches(1.4), Inches(7.7), Inches(5.55), cd)
gf.name = "Search NDCG@5 per query"
ch = gf.chart
style_chart_text(ch, 12)
ch.has_legend = True
ch.legend.position = XL_LEGEND_POSITION.TOP
ch.legend.include_in_layout = False
ch.legend.font.size = Pt(13)
ch.has_title = False
plot = ch.plots[0]
plot.gap_width = 45
plot.overlap = -5
plot.has_data_labels = True
plot.data_labels.number_format = "0.00"
plot.data_labels.number_format_is_linked = False
plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
plot.data_labels.font.size = Pt(10)
for ser, col in zip(plot.series, (INK, ACCENT)):
    ser.format.fill.solid()
    ser.format.fill.fore_color.rgb = col
ch.category_axis.reverse_order = True
ch.category_axis.tick_labels.font.size = Pt(12)
va = ch.value_axis
va.minimum_scale, va.maximum_scale, va.major_unit = 0, 1.1, 0.25
va.major_gridlines.format.line.color.rgb = RGBColor(0xDD, 0xE3, 0xEA)
va.format.line.fill.background()
va.tick_labels.font.size = Pt(12)
va.tick_labels.number_format = "0.0"
va.tick_labels.number_format_is_linked = False
va.visible = False
card(s, 8.5, 1.45, 4.2, 1.9)
tb(s, 8.75, 1.55, 3.8, 0.4, "Mean NDCG@5, 10 queries", size=15, bold=True, color=INK)
tb(s, 8.75, 2.0, 1.8, 0.7, "0.943", size=34, bold=True, font=HEAD, color=INK)
tb(s, 10.65, 2.0, 1.9, 0.7, "0.753", size=34, bold=True, font=HEAD, color=ACCENT)
tb(s, 8.75, 2.75, 1.8, 0.4, "BM25", size=14, color=MUTED)
tb(s, 10.65, 2.75, 1.9, 0.4, "TF-IDF", size=14, color=MUTED)
card(s, 8.5, 3.55, 4.2, 3.4)
tb(s, 8.75, 3.7, 3.8, 3.2,
   [[("Relevant results in the top 5: ", {"bold": True}), ("4.9 for BM25 against 4.2 for TF-IDF.", {})],
    [("BM25 wins 7 queries, ties 2, and loses 1 ", {"bold": True}), ("(“women's world cup”).", {})],
    [("Largest gaps: ", {"bold": True}), ("“electric cars” (0.84 vs 0.22) and “heart attack symptoms” (0.98 vs 0.55).", {})],
    [("Likely reason: ", {"bold": True}), ("BM25 boosts title matches and corrects for article length.", {})]],
   size=14, space_after=7, name="Search findings")
notes(s, "搜索结果。10 条查询上每个查询的 NDCG@5，深色是 BM25，橙色是 TF-IDF。平均 NDCG@5：BM25 是 0.943，TF-IDF 是 0.753；前 5 条里相关文章的平均数量 BM25 是 4.9，TF-IDF 是 4.2。BM25 在 7 条查询上更好，2 条打平，只有『women's world cup』这一条 TF-IDF 略好。差距最大的是『electric cars』（0.84 对 0.22）和『heart attack symptoms』（0.98 对 0.55）。可能的原因是 BM25 对标题命中加权，并且做了长度修正，而 TF-IDF 没有标题加权。需要说明的是这只是 10 条查询的小规模人工评估，所以我们网页默认使用 BM25。")

# =============================================================================
# 11. Demo 1
# =============================================================================
s = new_slide()
title(s, "Demo: the same query, with and without personalization")
pw = 5.8
p1, _, ph = picture(s, SHOTS / "c_plain.png", 0.6, 1.4, w=pw, name="Plain BM25 results for game", border=False)
p2, _, _ = picture(s, SHOTS / "c_sports.png", 0.6 + pw + 0.5, 1.4, w=pw, name="Personalized results for game", border=False)
yc = 1.4 + ph + 0.12
tb(s, 0.6, yc, pw, 1.2, [[("Plain BM25 for “game”. ", {"bold": True, "color": INK}),
                          ("Every reader sees this order: College World Series first, the MLB All-Star article second.", {})]],
   size=14, name="cap plain")
tb(s, 0.6 + pw + 0.5, yc, pw, 1.2, [[("Personalized for reader U100145 ", {"bold": True, "color": ACCENT}),
                           ("(30 articles read, mostly sports). The All-Star article moves to first (▲1) with a reason; College World Series drops one place (▼1) and shows none.", {})]],
   size=14, name="cap pers")
notes(s, "现场演示的第一部分。用 query『game』。左边是不个性化的 BM25 结果，所有人看到的都一样：College World Series 第一，MLB All-Star 第二。右边是给 demo 读者 U100145（读过 30 篇文章，主要是体育和新闻）个性化之后的结果：MLB All-Star 那篇升到第一，标题旁边有 ▲1，下面绿色一行是理由——和他读过的『NBA 选秀』文章相似；College World Series 下降一位，标 ▼1，并且下降的结果不显示理由。侧边栏里的 Reading history 会显示这个读者读过什么。启动方式：pip install -r requirements.txt，然后 streamlit run app.py，浏览器打开 localhost:8501；如果没有 PENS 数据可以加 -- --example 使用自带的虚构样例。")

# =============================================================================
# 12. Demo 2
# =============================================================================
s = new_slide()
title(s, "Demo: compare mode, article page and how to run it")
cmp_p, cw_, ch_ = picture(s, SHOTS / "c_compare.png", 0.6, 1.4, w=7.6, name="Compare mode: unpersonalized next to personalized")
tb(s, 0.6, 1.4 + ch_ + 0.15, 7.6, 0.8,
   [[("Advanced → Compare with unpersonalized results ", {"bold": True, "color": INK}),
     ("puts the BM25 order on the left and the personalized order on the right, so you can see exactly what moved and why.", {})]],
   size=14, name="cap compare")
card(s, 0.6, 6.05, 7.6, 0.95, fill=TINT)
tb(s, 0.85, 6.15, 7.1, 0.8,
   [[("Sidebar settings: ", {"bold": True, "color": INK}),
     ("demo reader, search method (BM25 or TF-IDF), recommendation method (profile, logistic regression, popularity) and number of results.", {})]],
   size=13, name="sidebar options")
ar_p, aw, ah = picture(s, SHOTS / "c_article.png", 8.5, 1.4, w=4.2, name="Article page")
tb(s, 8.5, 1.4 + ah + 0.12, 4.2, 1.0,
   [[("Click a result ", {"bold": True, "color": INK}),
     ("to read the full article. “Back to results” returns to the same search; the query and settings live in the URL.", {})]],
   size=13, name="cap article")
card(s, 8.5, 5.05, 4.2, 1.95, fill=INK)
tb(s, 8.75, 5.2, 3.8, 0.35, "Run it", size=16, bold=True, font=HEAD, color=WHITE)
tb(s, 8.75, 5.6, 3.75, 1.3,
   ["pip install -r requirements.txt", "streamlit run app.py", "→ http://localhost:8501"],
   size=13, font=MONO, color=RGBColor(0xDD, 0xE6, 0xF3), space_after=4, name="run commands")
notes(s, "演示第二部分。左边是 Advanced 里的『Compare with unpersonalized results』：左列是原始 BM25 顺序，右列是个性化顺序，一眼能看出哪些文章动了、为什么动。右上是点开某个结果后的文章页，『Back to results』能回到同一个搜索，查询和设置都保存在网址里，所以可以直接分享链接，比如 ?q=game&user=U100145。侧边栏里可以选 demo 用户、搜索方法（BM25 或 TF-IDF）、推荐方法（画像、逻辑回归、热门度）和结果条数。右下是运行方法：pip install -r requirements.txt，streamlit run app.py，打开 localhost:8501。")

# =============================================================================
# 13. Team
# =============================================================================
s = new_slide()
title(s, "Team: who built what")
team = [
    ("A", "Chenhao Xu", "Data and search",
     ["Wrote the PENS preprocessing script: time split, seeded sampling of whole impressions, history and dwell-time alignment, leakage checks.",
      "Built the SQLite BM25 index and the TF-IDF article vectors behind retrieve() and article_vectors()."],
     "Preprocessing script, field description, data statistics, reproducible small sample, retrieval module."),
    ("B", "Zhongjie Dai", "Recommendation and evaluation",
     ["Implemented the popularity, TF-IDF profile and logistic-regression rankers, with dwell-time weighting and the reason generator.",
      "Wrote the training, scoring and offline evaluation scripts (NDCG@10, MRR@10) and the dwell-weight comparison."],
     "rank() module, reproducible train and evaluate commands, metrics for all three methods."),
    ("C", "Chengyu Yin", "Interface, search evaluation, tutorial",
     ["Built the Streamlit page: keyword search, personalization switch, ▲ markers with reasons, compare mode.",
      "Organized the manual relevance labels for the search queries, integrated all modules, and wrote the README and tutorial."],
     "Web page, query and label table, search evaluation, install guide, tutorial video."),
]
cw, gap = 3.9, 0.2
for i, (letter, name, role, built, delivered) in enumerate(team):
    x = 0.6 + i * (cw + gap)
    card(s, x, 1.4, cw, 4.55)
    badge(s, x + 0.3, 1.6, 0.6, letter, fill=[ACCENT, SLATE, INK][i], size=20)
    tb(s, x + 1.1, 1.58, cw - 1.3, 0.4, name, size=20, bold=True, font=HEAD, color=INK)
    tb(s, x + 1.1, 2.0, cw - 1.3, 0.5, role, size=13, bold=True, color=[ACCENT, SLATE, INK][i], name=f"role {letter}")
    tb(s, x + 0.3, 2.75, cw - 0.6, 2.1, built, size=14, space_after=6, name=f"built {letter}")
    tb(s, x + 0.3, 4.85, cw - 0.6, 0.3, "Delivered", size=13, bold=True, color=INK)
    tb(s, x + 0.3, 5.15, cw - 0.6, 0.75, delivered, size=12, color=MUTED, name=f"delivered {letter}")
card(s, 0.6, 6.15, 12.1, 0.85, fill=INK)
tb(s, 0.95, 6.25, 11.4, 0.7,
   [[("Shared work: ", {"bold": True, "color": WHITE}),
     ("A and C wrote and graded the search queries together; A and B each wrote an implementation note that C merged; the whole team walked through the demo before submission.",
      {"color": RGBColor(0xDD, 0xE6, 0xF3)})]],
   size=14, anchor=MSO_ANCHOR.MIDDLE, name="Shared work")
notes(s, "最后是分工。A 是 Chenhao Xu，负责数据和搜索：写 PENS 预处理脚本（按时间切分、固定种子抽整条 impression、对齐历史和停留时长、防泄漏检查），并建了 SQLite 的 BM25 索引和 TF-IDF 文章向量，提供 retrieve 和 article_vectors 两个接口。B 是 Zhongjie Dai，负责推荐和评估：实现热门度、TF-IDF 用户画像、逻辑回归三种排序，以及停留时长加权和推荐理由生成；写训练、打分和离线评估脚本，算 NDCG@10 和 MRR@10，并做停留时长的对照实验。C 是 Chengyu Yin，负责界面、搜索评估和教程：做了 Streamlit 页面（搜索、个性化开关、▲ 标记和理由、对比模式），组织搜索查询的人工相关性标注，负责整体联调、README 和教程视频。共同的部分：A 和 C 一起写查询并标注；A、B 各写一份实现说明由 C 汇总；演示前全组一起走了一遍流程。谢谢大家，欢迎提问。")

prs.save(OUT)
print("saved", OUT)

# ---- text-fit check (DejaVu Sans is ~15% wider than Calibri/Cambria; scale to compensate) ----
FONT_DIR = "/usr/share/fonts/dejavu-sans-fonts/"
_cache = {}


def font_for(size, bold, mono):
    key = (round(size * 4), bold, mono)
    if key not in _cache:
        name = "DejaVuSansMono.ttf" if mono else ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")
        path = FONT_DIR + name
        if not Path(path).exists():
            path = "/work/nvme/bhrm/zhongjie/Routerfactory/env/routerfactory/lib/python3.11/site-packages/matplotlib/mpl-data/fonts/ttf/" + name
        _cache[key] = ImageFont.truetype(path, int(size * 10))  # 10 px per pt for precision
    return _cache[key]


def lines_needed(text, width_in, size, bold, fontname):
    mono = fontname == MONO
    scale = 1.0 if mono else 0.86  # conservative Calibri/Cambria vs DejaVu
    f = font_for(size, bold, mono)
    maxw = width_in * 72 * 10 / scale
    n = 0
    for para in text.split("\n"):
        words = para.split(" ")
        cur = ""
        cnt = 1
        for wd in words:
            t = (cur + " " + wd).strip()
            if f.getlength(t) <= maxw:
                cur = t
            else:
                cnt += 1
                cur = wd
        n += cnt
    return n


bad = 0
for sn, name, w, h, meta, sa in CHECK:
    total = 0.0
    for txt, size, bold, fontname in meta:
        n = lines_needed(txt, w, size, bold, fontname)
        total += n * size * 1.2 / 72 + sa / 72
    if total > h + 0.02:
        bad += 1
        print(f"OVERFLOW slide {sn} '{name}': needs {total:.2f}in, has {h:.2f}in")
print("fit check done, flagged:", bad)
