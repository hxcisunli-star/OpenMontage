"""Build the ebook platform of 智能体拆拆装装 into projects/_ebook/site/: a shelf (8 books) -> a book (table of contents by stage) -> a chapter (one outline unit).
A chapter with a source file projects/_ebook/chapters/<unit>.json gets its full text (and its video when it has one); every other unit gets a placeholder page made of the outline's
goal, the plain-language summary and the prerequisites, and says plainly that its text is still being made.
All links are relative and name their file (index.html), so the same build works over http and when index.html is opened from a folder.
Run: PYTHONPATH=. .venv/bin/python docs/whiteboard/ebook/build_site.py [--link-media]"""
import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

import yaml
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from blocks import Ctx, esc, inline, lat, render_block, sentence_plain  # noqa: E402
from labs import copy_lab_assets, lab_config, lab_script_tags, validate_lab, write_lab_config  # noqa: E402
import fig3d_build  # noqa: E402

ROOT = HERE.parents[2]
EB = ROOT / "projects" / "_ebook"
SITE = EB / "site"
CHAPTERS = None                     # None = EB/"chapters"; SITE and CHAPTERS can be redirected with --site-dir / --chapters-dir (a trial build must never touch the real site or the published chapters)
ARCHIVE = ROOT / "projects/roadmap-agent-engineer/evidence/archive/MANIFEST.tsv"
FONT = ROOT / "remotion-composer/public/fonts/ZCOOLKuaiLe-Regular.ttf"
PATH_TAG = {"核心": "core", "加速": "fast", "选修": "opt", "进阶": "adv"}
BOOK_HUES = [212, 4, 150, 36, 280, 190, 330, 100]       # one accent per book (degrees), so the shelf reads at a glance


def mmss(s):
    s = int(round(s))
    return f"{s // 60}:{s % 60:02d}"


def load():
    outline = json.loads((EB / "outline.json").read_text(encoding="utf-8"))
    books = yaml.safe_load((EB / "books.yaml").read_text(encoding="utf-8"))
    stages = {s["id"]: s for s in outline["stages"]}
    units = {}
    for s in outline["stages"]:
        for u in s["units"]:
            units[u["id"]] = dict(u, stage=s["id"], stage_title=s["title"])
    # every unit belongs to exactly one book, in outline order
    seen = {}
    for bi, b in enumerate(books["books"]):
        b["n"] = bi + 1
        b["units"] = []
        for sid in b["stages"]:
            assert sid in stages, f"books.yaml: unknown stage {sid}"
            for u in stages[sid]["units"]:
                assert u["id"] not in seen, f"unit {u['id']} is in two books ({seen[u['id']]} and {b['id']})"
                seen[u["id"]] = b["id"]
                b["units"].append(u["id"])
        for k, uid in enumerate(b["units"], 1):
            units[uid]["book"], units[uid]["no"] = b["id"], k
    assert set(seen) == set(units), f"books.yaml leaves out units: {sorted(set(units) - set(seen))[:5]}"
    assert len(seen) == outline["unit_count"] == 293
    chapters = {}
    for f in sorted((CHAPTERS or EB / "chapters").glob("*.json")):
        c = json.loads(f.read_text(encoding="utf-8"))
        assert c["id"] in units, f"{f.name}: unit {c['id']} is not in the outline"
        chapters[c["id"]] = c
    return outline, books, stages, units, chapters


def archive_urls():
    out = {}
    for line in ARCHIVE.read_text(encoding="utf-8").splitlines():
        cols = line.split("\t")
        if len(cols) >= 5 and re.fullmatch(r"A\d+", cols[0]):
            out[cols[0]] = {"url": cols[3], "date": cols[4]}
    return out


# ------------------------------------------------------------------ page frame
def page(title, depth, body, body_class="", scripts=""):
    up = "../" * depth
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>{esc(title)}</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<link rel="stylesheet" href="{up}assets/book.css">
</head>
<body class="{body_class}" data-root="{up}">
<div class="bar"><div class="bar-fill" id="progress"></div></div>
{body}
<script src="{up}assets/search-index.js"></script>
<script src="{up}assets/book.js"></script>
{scripts}</body>
</html>
"""


def topbar(depth, crumbs):
    up = "../" * depth
    cr = " › ".join(f'<a href="{esc(h)}">{esc(t)}</a>' if h else f"<span>{esc(t)}</span>" for t, h in crumbs)
    return (f'<div class="topbar"><nav class="crumbs" aria-label="位置">{cr}</nav>'
            f'<form class="search" role="search" onsubmit="return false"><input id="q" type="search" placeholder="搜章节" aria-label="搜章节" autocomplete="off"><div id="hits" class="hits" hidden></div></form>'
            f'<button class="theme" id="theme" type="button" aria-label="切换浅色或深色">◐</button></div>')


def status_chips(u, ch):
    chips = [f'<span class="chip-path {PATH_TAG.get(u["path"], "opt")}">{esc(u["path"])}</span>']
    if ch:
        chips.append('<span class="chip-st on">有正文</span>')
        if ch.get("video"):
            chips.append('<span class="chip-st vid">有视频</span>')
    else:
        chips.append('<span class="chip-st off">正文制作中</span>')
    return "".join(chips)


# ------------------------------------------------------------------ shelf and book pages
def cover_asset(b):
    """projects/_ebook/covers/<book id>.png -> site/assets/covers/<book id>.jpg, 3:4 and 900x1200 (too wide: centred crop; too tall: keep the bottom, the top third is the title space)"""
    src = EB / "covers" / f"{b['id']}.png"
    assert src.is_file(), f"no cover for {b['id']}: run docs/whiteboard/ebook/make_covers.py"
    assert b.get("cover_alt", "").strip(), f"books.yaml: {b['id']} needs a cover_alt (what the picture shows)"
    im = Image.open(src).convert("RGB")
    w, h = im.size
    if w * 4 > h * 3:
        nw = round(h * 3 / 4)
        im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
    elif w * 4 < h * 3:
        nh = round(w * 4 / 3)
        im = im.crop((0, h - nh, w, h))
    dst = SITE / "assets/covers" / f"{b['id']}.jpg"
    im.resize((900, 1200), Image.LANCZOS).save(dst, "JPEG", quality=86, optimize=True, progressive=True)


def thumb_source(ch):
    """the picture for a written chapter on the shelf and in its book's catalog: the lesson's 16:9 cover (exports/thumbnails/cover_1280x720.jpg), else the video poster"""
    cover = ROOT / Path(ch["video"]["file"]).parents[1] / "thumbnails/cover_1280x720.jpg"
    return cover if cover.is_file() else ROOT / ch["video"]["poster"]


def thumb_asset(ch, uid):
    """site/assets/thumbs/<unit>.jpg, 640x360: small enough that the shelf can show every written chapter"""
    im = Image.open(thumb_source(ch)).convert("RGB")
    w, h = im.size
    if w * 9 != h * 16:      # centre crop to 16:9
        nw, nh = (w, round(w * 9 / 16)) if w * 9 < h * 16 else (round(h * 16 / 9), h)
        im = im.crop(((w - nw) // 2, (h - nh) // 2, (w - nw) // 2 + nw, (h - nh) // 2 + nh))
    im.resize((640, 360), Image.LANCZOS).save(SITE / "assets/thumbs" / f"{uid}.jpg", "JPEG", quality=84, optimize=True, progressive=True)


def book_object(b, series, up, mini=False):
    """the picture of one book: cover (illustration, plate with the real-text title), spine, page edge. `up` is the path back to the site root."""
    plate = ""
    if not mini:
        latin = " latin" if re.search(r"[A-Za-z0-9]", b["title"]) else ""
        title = esc(b["title"]).replace("、", "、<br>", 1)             # a long title breaks after its first 、, not in the middle of a word
        plate = f'<div class="plate"><div class="bk-n"><span class="ser">{esc(series)} · </span>第 {b["n"]} 册</div><div class="bk-t{latin}">{title}</div></div>'
    return (f'<div class="book{" mini" if mini else ""}"><div class="cover"><img class="cover-art" src="{up}assets/covers/{esc(b["id"])}.jpg" alt="{esc(b["cover_alt"])}" width="900" height="1200">{plate}</div>'
            f'<span class="spine" aria-hidden="true"></span><span class="edge" aria-hidden="true"></span></div>')


def shelf_html(meta, books, units, chapters):
    cards = []
    book_n = {b["id"]: b["n"] for b in books["books"]}
    for b in books["books"]:
        n = len(b["units"])
        written = sum(1 for u in b["units"] if u in chapters)
        vids = sum(1 for u in b["units"] if u in chapters and chapters[u].get("video"))
        stages = "、".join(sorted({units[u]["stage_title"] for u in b["units"]}, key=lambda t: [units[x]["stage_title"] for x in b["units"]].index(t)))
        ids = ",".join(b["units"])
        cards.append(
            f'<a class="book-card" href="books/{esc(b["id"])}/index.html" style="--bk:{BOOK_HUES[b["n"] - 1]}" data-units="{esc(ids)}">'
            f'<div class="book-wrap">{book_object(b, meta["name"], "")}</div>'
            f'<div class="info"><p class="bk-b">{esc(b["blurb"])}</p><div class="bk-s">{esc(stages)}</div>'
            # a count of 0 is not shown (seven of the eight books would read "0 章有正文 0 章有视频"); a book with nothing written yet says so once
            f'<div class="bk-c"><span><b>{n}</b> 章</span>'
            + (f'<span class="live"><b>{written}</b> 章有正文</span>' if written else '<span class="soon">正文制作中</span>')
            + (f'<span><b>{vids}</b> 章有视频</span>' if vids else "")
            + '<span class="rd"><b class="rd-n">0</b> 章读过</span></div></div></a>')
    total = sum(len(b["units"]) for b in books["books"])
    written_ids = [uid for b in books["books"] for uid in b["units"] if uid in chapters]

    def now_item(uid, lead=False):      # 2026-11-18 redesign: what a reader can open today comes first; the newest chapter is the big one
        u, ch = units[uid], chapters[uid]
        img = ""
        if ch.get("video"):
            img = (f'<span class="thumb"><img src="assets/thumbs/{esc(uid)}.jpg" alt="第 {u["no"]} 章的视频封面" width="640" height="360"{"" if lead else " loading=\"lazy\""}>'
                   f'<span class="dur">{mmss(ch["video"]["duration"])}</span></span>')
        return (f'<li><a class="now-item{" lead" if lead else ""}" href="books/{esc(u["book"])}/{esc(uid)}.html">{img}<span class="now-t">'
                f'<span class="now-n">第 {book_n[u["book"]]} 册 · 第 {u["no"]} 章</span><b>{esc(ch["lesson_title"])}</b><span class="now-u">{esc(u["title"])}</span></span></a></li>')
    now = ""
    if written_ids:
        now = ('<section class="now" aria-labelledby="now-h"><h2 class="shelf-h" id="now-h">现在能读</h2>'
               f'<ol class="now-lead-list">{now_item(written_ids[-1], lead=True)}</ol>'
               + (f'<ol class="now-list">{"".join(now_item(x) for x in reversed(written_ids[:-1]))}</ol>' if len(written_ids) > 1 else "") + "</section>")
    body = f"""<div class="page home">
{topbar(0, [("书架", None)])}
<header class="top"><div class="titles"><div class="eyebrow">{esc(meta['subtitle'])}</div><h1{lat(meta['name'])}>{esc(meta['name'])}</h1><p class="muted">{esc(meta['tagline'])}</p>
<p class="progress-line">全部 {total} 章，已写完 {len(chapters)} 章，其余章节显示大纲目标和人话版提要</p></div>
<div class="cast"><img src="assets/img/teacher.png" alt="老师"><img src="assets/img/robot.png" alt="AI 小搭档"></div></header>
{now}
<section class="books" aria-labelledby="books-h"><h2 class="shelf-h" id="books-h">书架上的 8 册</h2>
<div class="shelf">{''.join(cards)}</div></section>
<footer class="foot muted small">旁白为 AI 合成语音；画面里的插画、角色姿势和书封插画为 AI 生成。字体 ZCOOL KuaiLe 采用 SIL Open Font License 1.1，见 assets/fonts/FONT-LICENSE.txt。</footer>
</div>"""
    return page(meta["name"], 0, body, "home")


def book_html(b, books, units, chapters, stages):
    rows, last_stage = [], None
    for uid in b["units"]:
        u = units[uid]
        if u["stage"] != last_stage:
            if last_stage is not None:
                rows.append("</ol></section>")
            st = stages[u["stage"]]
            note = next((n for n in st["notes"] if n.startswith("**阶段目标**")), "")
            rows.append(f'<section class="stage"><h2{lat(st["title"])}>{esc(st["title"])}</h2>' + (f'<p class="muted small">{esc(re.sub(r"[*]", "", note))}</p>' if note else "") + '<ol class="toc">')
            last_stage = u["stage"]
        ch = chapters.get(uid)
        sub = ch["lesson_title"] if ch else u["plain"].get("plain_title", "")
        thumb = (f'<img class="thumb" src="../../assets/thumbs/{esc(uid)}.jpg" alt="第 {u["no"]} 章的视频封面" width="640" height="360" loading="lazy">' if ch and ch.get("video") else "")
        rows.append(f'<li data-unit="{esc(uid)}"{" class=\"written\"" if ch else ""}><a href="{esc(uid)}.html"><span class="no">{u["no"]}</span>{thumb}<span class="tt"><b>{esc(u["title"])}</b>'
                    + (f'<span class="sub">{esc(sub)}</span>' if sub else "") + f'</span><span class="chips">{status_chips(u, ch)}<span class="rd-mark" aria-hidden="true"></span></span></a></li>')
    rows.append("</ol></section>")
    n = len(b["units"])
    written = sum(1 for x in b["units"] if x in chapters)
    body = f"""<div class="page narrow catalog" style="--bk:{BOOK_HUES[b['n'] - 1]}">
{topbar(2, [("书架", "../../index.html"), (f"第 {b['n']} 册 {b['title']}", None)])}
<header class="top"><div class="titles"><div class="eyebrow">第 {b['n']} 册 · 共 {n} 章，{written} 章有正文</div><h1{lat(b['title'])}>{esc(b['title'])}</h1><p class="muted">{esc(b['blurb'])}</p></div>{book_object(b, books['series']['name'], '../../', mini=True)}</header>
<div class="legend muted small"><span class="chip-path core">核心</span> 主线必学　<span class="chip-path fast">加速</span> 想快的人走　<span class="chip-path opt">选修</span> 按需　<span class="chip-path adv">进阶</span> 中级工程能力</div>
{''.join(rows)}
<footer class="foot muted small"><a href="../../index.html">← 回书架</a></footer>
</div>"""
    return page(f"第 {b['n']} 册 {b['title']}", 2, body)


# ------------------------------------------------------------------ chapter pages
def collect_lab_ids(chapters):
    seen = set()
    for ch in chapters.values():
        for section in ch["sections"]:
            for block in section["blocks"]:
                if block.get("t") == "lab":
                    ident = validate_lab(block)["id"]
                    if ident in seen:
                        raise ValueError(f"lab {ident}: 全站练习 id 重复")
                    seen.add(ident)
    return seen


def pager(b, uid, units, chapters):
    i = b["units"].index(uid)
    def link(j, label):
        if j < 0 or j >= len(b["units"]):
            return f'<span class="muted">{label}：没有了</span>'
        v = b["units"][j]
        return f'<a href="{esc(v)}.html">{label}：{esc(units[v]["title"])}</a>'
    return f'<nav class="chapter-nav" aria-label="章节导航">{link(i - 1, "← 上一章")}<a href="index.html">本册目录</a>{link(i + 1, "下一章 →")}</nav>'


def prereq_html(u, units):
    out = []
    for pid in u["prereq"]:
        if pid in units:
            v = units[pid]
            out.append(f'<a class="pre" href="../{esc(v["book"])}/{esc(pid)}.html" title="{esc(v["title"])}"><b>{esc(pid)}</b> {esc(v["title"])}</a>')
        else:
            out.append(f'<span class="pre">{esc(pid)}</span>')
    return "".join(out) or '<span class="muted">没有（可以直接学）</span>'


def placeholder_html(u, b, books, units, chapters, stages):
    p = u["plain"]
    terms = "".join(f'<li><b>{esc(t["term"])}</b>：{esc(t["plain"])}</li>' for t in p.get("terms", []))
    body = f"""<div class="page narrow stub" style="--bk:{BOOK_HUES[b['n'] - 1]}">
{topbar(2, [("书架", "../../index.html"), (f"第 {b['n']} 册 {b['title']}", "index.html"), (f"第 {u['no']} 章", None)])}
<header class="top"><div class="titles"><div class="eyebrow">第 {b['n']} 册 · 第 {u['no']} 章 · {esc(u['id'])} · {esc(u['stage_title'])}</div><h1{lat(u['title'])}>{esc(u['title'])}</h1><p class="muted">{esc(p.get('plain_title', ''))}</p><div class="chips">{status_chips(u, None)}</div></div></header>
<div class="callout warn"><b>这一章的正文还在制作中</b><p>下面是大纲里这个单元的目标和一份人话版提要，让你知道它讲什么、该在什么时候学。完整的正文会按“大纲要点逐条写透＋真实实测＋来源核对＋动手做＋自测”来写，写完才会换掉这一页。</p></div>
<section class="blk"><h2>这一章要做到什么</h2><p>{inline(u['goal'])}</p></section>
<section class="blk"><h2>人话版提要</h2><p>{esc(p.get('what', ''))}</p><p><b>为什么要学：</b>{esc(p.get('why', ''))}</p><p><b>打个比方：</b>{esc(p.get('analogy', ''))}</p>{('<h3 class="sub">本章新词</h3><ul>' + terms + '</ul>') if terms else ''}</section>
<section class="blk"><h2>先学哪些章</h2><div class="pres">{prereq_html(u, units)}</div></section>
<section class="blk"><h2>怎么检验自己学会了</h2><p>{inline(u['check'])}</p></section>
<details class="evidence"><summary>大纲里这个单元的原文要点（给想对照大纲的人）</summary><p class="muted small">这是大纲的原文，没有改成人话；方括号里的 S-编号是来源编号。</p><p>{inline(u['points'])}</p><p><b>实践：</b>{inline(u['practice'])}</p></details>
{pager(b, u['id'], units, chapters)}
</div>"""
    return page(f"{u['id']} {u['title']}", 2, body)


# ---- a small Markdown for the exercise text (2026-11-24, handoff-l21 §6: tables showed as bars, code as backticks).
# Only what the exercise files use: fenced code (``` or longer, also opened at the end of a line, "签名（构造）：```python"), pipe tables, "- " lists, "#" headings, `code`, **bold**.
# A line with none of these is rendered exactly as before (<p>line</p>, empty lines included); "1. " lines stay paragraphs (their numbers are text).
EX_FENCE = re.compile(r"^(.*?)(`{3,})([A-Za-z0-9_+-]*)\s*$")      # three or more backticks; the closing fence is a line of at least as many (lesson 8 uses four, to show ``` inside)
EX_TABLE_SEP = re.compile(r"\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?")


def ex_inline(text):
    """`code` and **bold**; bold is only looked for outside code spans (Codex review F16)"""
    if "`" not in text and "**" not in text:
        return esc(text)
    parts = re.split(r"(`[^`]+`)", text)
    out = []
    for k, part in enumerate(parts):
        if k % 2:
            out.append(f"<code>{esc(part[1:-1])}</code>")
        else:
            out.append(re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", esc(part)))
    return "".join(out)


def ex_cells(row):
    """split one table row on | (not inside `code`, not an escaped \\|)"""
    s = row.strip()
    s = s[1:] if s.startswith("|") else s
    s = s[:-1] if s.endswith("|") and not s.endswith("\\|") else s
    cells, cur, tick, i = [], "", False, 0
    while i < len(s):
        ch = s[i]
        if ch == "\\" and s[i + 1:i + 2] == "|":
            cur, i = cur + "|", i + 2
            continue
        if ch == "`":
            tick = not tick
        if ch == "|" and not tick:
            cells.append(cur.strip())
            cur = ""
        else:
            cur += ch
        i += 1
    return cells + [cur.strip()]


def ex_table(rows):
    sep = next((k for k, r in enumerate(rows) if EX_TABLE_SEP.fullmatch(r.strip())), None)
    head = rows[:sep] if sep == 1 else []
    body = rows[sep + 1:] if sep == 1 else [r for k, r in enumerate(rows) if k != sep]
    th = "".join("<tr>" + "".join(f"<th>{ex_inline(c)}</th>" for c in ex_cells(r)) + "</tr>" for r in head)
    td = "".join("<tr>" + "".join(f"<td>{ex_inline(c)}</td>" for c in ex_cells(r)) + "</tr>" for r in body)
    return f'<div class="scroll ex-table"><table class="t">{th}{td}</table></div>'


def ex_lines_html(lines, wrap_text=False):      # wrap_text (2026-12-31, lesson 35): ```text blocks (replies, records) wrap on a phone; code keeps its own lines
    out, i, n = [], 0, len(lines)
    while i < n:
        line = lines[i]
        s = line.strip()
        m = EX_FENCE.match(s) if "```" in s else None
        close = next((j for j in range(i + 1, n) if re.fullmatch(r"`{%d,}" % len(m.group(2)), lines[j].strip())), None) if m else None
        if m and close is not None:          # a fence that never closes is left as plain lines, as before
            lead, lang = m.group(1).strip(), m.group(3)
            if lead:
                out.append(f"<p>{ex_inline(lead)}</p>")
            cls = "code wrap ex-code" if wrap_text and lang == "text" else "code ex-code"
            out.append(f'<pre class="{cls}" data-lang="{esc(lang)}"><code>{esc(chr(10).join(lines[i + 1:close]))}</code></pre>')
            i = close + 1
            continue
        if s.startswith("|") and s.endswith("|") and len(s) > 1:
            j = i
            while j < n and lines[j].strip().startswith("|") and lines[j].strip().endswith("|"):
                j += 1
            if j - i >= 2 and any(EX_TABLE_SEP.fullmatch(x.strip()) for x in lines[i:j]):          # a real table has a |---| row; "|x|" alone stays text (Codex review F17)
                out.append(ex_table(lines[i:j]))
                i = j
                continue
        if s.startswith("- "):
            j = i
            while j < n and lines[j].strip().startswith("- "):
                j += 1
            out.append('<ul class="ex-list">' + "".join(f"<li>{ex_inline(x.strip()[2:])}</li>" for x in lines[i:j]) + "</ul>")
            i = j
            continue
        h = re.fullmatch(r"(#{1,6})\s+(.+)", s)
        if h:
            out.append(f'<h4 class="ex-h">{ex_inline(h.group(2))}</h4>')
        else:
            out.append(f"<p>{ex_inline(line)}</p>")
        i += 1
    return "".join(out)


def exercises_html(ex):
    wt = bool(ex.get("wrap_text"))
    arts = []
    for n, e in enumerate(ex["items"], 1):
        arts.append(f'<article class="exercise" data-ex="{n}"><div class="q"><h3>{esc(e["title"])}</h3>{ex_lines_html(e["q"], wt)}</div>'
                    f'<details class="answer"><summary>{esc(e["a_head"])}</summary>{ex_lines_html(e["a"], wt)}</details></article>')
    return ('<section id="exercises" class="exsec"><header class="sec-head"><span class="no">★</span><h2>课后练习</h2></header>'
            f'<div class="intro">{ex_lines_html(ex["intro"], wt)}</div>{"".join(arts)}'
            f'<div class="record"><h3>{esc(ex["record"][0])}</h3>{ex_lines_html(ex["record"][1:], wt)}</div></section>')


GROUPED = {"fact": "facts", "term": "terms"}


def grouped_blocks(blocks, ctx):
    """render a section's blocks; two or more source cards (or term cards) in a row are wrapped in one group, so they read as one list instead of a wall of cards (2026-11-18 redesign)"""
    out, i = [], 0
    while i < len(blocks):
        t = blocks[i].get("t")
        j = i
        while t in GROUPED and j + 1 < len(blocks) and blocks[j + 1].get("t") == t:
            j += 1
        html = "".join(render_block(blk, ctx) for blk in blocks[i:j + 1])
        out.append(f'<div class="{GROUPED[t]}">{html}</div>' if j > i else html)
        i = j + 1
    return "".join(out)


def download_names(uid, downloads):
    """The file names a chapter offers for download, in order. Two downloads of one chapter may not share a file name: they would land on the same
    file in downloads/<unit>/ and the later one would silently replace the earlier (review of the per-chapter folders, 2026-11-21)."""
    names = [Path(d["file"]).name for d in downloads]
    dup = sorted({n for n in names if names.count(n) > 1})
    if dup:
        raise SystemExit(f"{uid}: two downloads share a file name: {', '.join(dup)} (a chapter's downloads all go into downloads/{uid}/)")
    return names


def download_href(uid, name):
    """Link from a chapter page to one of its downloads; each path segment URL-encoded, so a name with # or ? stays a file name (plain ASCII names are unchanged)."""
    return f"../../downloads/{quote(uid, safe='')}/{quote(name, safe='')}"


def chapter_html(u, b, books, units, chapters, stages, ctx_data, site_media):
    ch = chapters[u["id"]]
    assets_root = "../" * 2 + "assets/"
    ctx = Ctx(ctx_data["records"], ctx_data["claims"], ctx_data["urls"], assets_root)
    vid = ch.get("video")
    secs, toc = [], []
    first_seek = {}
    frames_by_sec = {}
    for f in ch.get("frames", []):
        frames_by_sec.setdefault(f["sec"], []).append(f)
        first_seek.setdefault(f["sec"], f["seek"])
    for no, s in enumerate(ch["sections"], 1):
        fr = frames_by_sec.get(s["id"], [])
        watch = ""
        if vid and s.get("watch_seek") is not None:      # optional section key (lesson 15; older chapters have none): the section's own start in the video, not its first frame (a frame is taken after the board is drawn, E193)
            _ws = float(s["watch_seek"])
            assert 0 <= _ws <= float(vid["duration"]), (s["id"], _ws)
            watch = f'<a class="watch" data-seek="{_ws:g}" href="#lesson-video">▶ 看视频这一段（{mmss(_ws)} 起）</a>'
        elif vid and s["id"] in first_seek:
            watch = f'<a class="watch" data-seek="{first_seek[s["id"]]}" href="#lesson-video">▶ 看视频这一段（{mmss(first_seek[s["id"]])} 起）</a>'
        elif s.get("only_book"):
            watch = f'<span class="only-book">{esc(s["only_book"])}</span>'
        strip = ""
        if fr:
            strip = '<div class="frames">' + "".join(
                f'<figure class="frame-fig"><a class="frame" data-seek="{f["seek"]}" href="#lesson-video"><img src="{esc(site_media[f["src"]])}" alt="{esc(f["alt"])}"><span class="at">▶ {mmss(f["seek"])}</span></a>'
                f'<figcaption>视频里这一刻，{esc(f.get("who", "老师"))}说：<q class="narr">{esc(f["narr"])}</q></figcaption></figure>' for f in fr) + "</div>"
        blocks = grouped_blocks(s["blocks"], ctx)
        secs.append(f'<section class="sec" id="sec-{esc(s["id"])}"><header class="sec-head"><span class="no">{no}</span><h2{lat(s["title"])}>{esc(s["title"])}</h2>{watch}</header>{strip}{blocks}</section>')
        toc.append(f'<li><a href="#sec-{esc(s["id"])}">{esc(s["title"])}</a></li>')
    toc.append('<li><a href="#exercises">课后练习</a></li>')
    # coverage of the outline's points
    cov = ""
    if ch.get("points"):
        ids = {s["id"] for s in ch["sections"]}
        for p in ch["points"]:
            assert p["sections"] and all(x in ids or x == "exercises" for x in p["sections"]), f"{u['id']}: point {p['id']} points at a section that does not exist"
        cov = ('<details id="coverage" class="evidence"><summary>这一章对照大纲逐条讲了什么</summary><p class="muted small">大纲给这个单元列的每一个要点，在本章哪一节讲：</p><ul>' +
               "".join(f'<li><b>{esc(p["id"])}</b> {esc(p["text"])} → ' + "、".join((f'<a href="#sec-{esc(x)}">{esc(next(s["title"] for s in ch["sections"] if s["id"] == x))}</a>' if x != "exercises" else '<a href="#exercises">课后练习</a>') for x in p["sections"]) + "</li>" for p in ch["points"]) + "</ul></details>")
    glossary = ""
    if ch.get("glossary"):
        glossary = '<details id="glossary" class="evidence"><summary>几个词的大白话</summary><ul>' + "".join(f'<li><b>{esc(w)}</b>：{esc(d)}</li>' for w, d in ch["glossary"]) + "</ul></details>"
    def model_names(r):      # one model, or (the bars record of lesson 2) the list of models it compares
        if r.get("model"):
            return esc(r["model"].split("/")[-1])
        ms = r["models"].values() if isinstance(r["models"], dict) else r["models"]          # a list of {"model": …} (lesson 2) or a {label: model name} map (lesson 4)
        return esc("、".join((m["model"] if isinstance(m, dict) else m).split("/")[-1] for m in ms))
    # each row names its figure by the figure's title; the record id moved into data-record (2026-11-24, handoff-l21 §6: the ids are our internal labels, readers saw "H1_open_ds")
    rec_rows = "".join(f'<li data-record="{esc(i)}"><b>{esc(ctx.records[i]["title"])}</b>' +(f'　<span class="mono">{model_names(ctx.records[i])} · {esc(ctx.records[i]["date"])} · {esc(ctx.records[i]["mode"])} · {ctx.records[i]["n"]} 遍</span>' if ctx.records[i].get("n") else "") + "</li>"
                       for i in dict.fromkeys(ctx.used_records))
    _used = set(ctx.used_records)
    for _u in set(ctx.records) - _used - {"_meta"}:
        assert not any(_u in _v for _v in _used), f"{u['id']}: record id {_u!r} is not shown but is a substring of a shown record id: the evidence drawer test would list it as shown; rename one of them (lesson 3)"
    used_claims = list(dict.fromkeys(ctx.used_claims))
    LEAK = re.compile(r"Codex|WebFetch|Antigravity|Gemini Flash|提案|评审|读者测试|\bN[0-9]\b|脚本阶段|托管|研究笔记|决策日志")      # lesson 3: the claim list's working notes (tool names, review numbers) rendered on a reader's page
    for k in used_claims:
        assert not LEAK.search(ctx.claims[k]["scope"] + ctx.claims[k]["statement"]), f"{u['id']}: claim {k} carries a working note into the reader's page: give the chapter a book copy of the claims file with a reader-facing scope (lesson 3: code/assemble_chapter.py SCOPE_READER)"
    def src_statement(k):      # claim key "lang": "en" (2026-12-16, lesson 32): same Latin-first font as the fact card; claims without the key render exactly as before
        text = esc(ctx.claims[k]["statement"])
        return f'<span lang="en">{text}</span>' if ctx.claims[k].get("lang") == "en" else text
    src_rows = "".join(f'<li><b>{esc(k)}</b>：{src_statement(k)} <span class="muted">适用范围：{esc(ctx.claims[k]["scope"])}</span></li>' for k in used_claims)
    mixed = any(ctx.records[i].get("kind") in ("cuts", "docs") for i in ctx.used_records)      # lesson 2: a local reproduction of two public cutting rules and quotes from archived pages are records too
    evidence_lead = ("这一章的“实测”里，模型调用的记录都是经模型网关调用的；切法示意是在本机用公开规则复现的；文档摘引取自存档页面（日期见各自的来源）。" if mixed else "这一章的“实测”都是经模型网关调用的记录，")
    kinds = [ctx.records[i].get("kind") for i in dict.fromkeys(ctx.used_records)]
    used_records = [ctx.records[i] for i in dict.fromkeys(ctx.used_records)]
    n_sk = kinds.count("sketch") + kinds.count("sequence") + sum(1 for r in used_records if r.get("kind") in ("callpanel", "window", "turnbars", "classgrid") and r.get("honest") == "shiyi")
    if n_sk or "quotes" in kinds or "cards" in kinds:      # lesson 3: made-up sketches and official quotes are in the drawer too; lesson 4: its quote cards (kind cards) count as official quotes; lesson 5: sequence diagrams and callpanel records marked 示意 are made-up sketches
        n_qt = kinds.count("quotes") + kinds.count("cards")
        sk_part = f"、示意 {n_sk} 条" if (n_sk or "quotes" in kinds) else ""
        rec_head = f"图和记录（共 {len(kinds)} 条：实测 {len(kinds) - n_sk - n_qt} 条{sk_part}、官方引文 {n_qt} 条）"
        evidence_lead = ("这一章标“实测”的图，都是经模型网关调用的记录；标“示意”的图，数是我们自编的，不是任何一次返回；官方引文取自存档页面（日期见各自的来源）。" if sk_part else
                         "这一章标“实测”的图，都是经模型网关调用的记录；官方引文取自存档页面（日期见各自的来源）。")
    else:
        rec_head = f"实测记录（{len(set(ctx.used_records))} 条）"
    if any(kind in ("window", "turnbars", "classgrid") for kind in kinds) or ch.get("evidence_style") == "figure_scope":      # a chapter may ask for the same wording without using those figure kinds (lesson 11; older chapters have no such key)
        # A window sketch explains positions; it need not invent measurements.
        # Keep the established drawer text byte-identical in all older chapters.
        n_qt = kinds.count("quotes") + kinds.count("cards")
        rec_head = f"图和记录（共 {len(kinds)} 条：实测 {len(kinds) - n_sk - n_qt} 条、示意 {n_sk} 条、官方引文 {n_qt} 条）"
        evidence_lead = "这一章标“实测”的图，适用范围见各图图注；标“示意”的图只解释结构和位置；官方引文取自存档页面（日期见各自的来源）。"
    # The recording dates of the drawer sentence: in every older chapter all dates of the used records (unchanged, byte-identical pages); in a chapter with the lesson-6 figure kinds the date of a quote card
    # is the day the page was fetched, not a recording date, so it is left out of this list (the pre-release review of lesson 6 found the two being mixed up).
    _l6 = any(kind in ("window", "turnbars", "classgrid") for kind in kinds) or ch.get("evidence_style") == "figure_scope"
    record_dates = sorted({ctx.records[i]["date"] for i in ctx.used_records if ctx.records[i].get("date") and not (_l6 and ctx.records[i].get("kind") in ("quotes", "cards"))})
    if ch.get("evidence_lead_text"):      # optional chapter key (lesson 15; older chapters have none): a chapter with no model calls replaces the drawer's opening sentence (its "实测" is not a gateway call)
        evidence_lead = esc(str(ch["evidence_lead_text"]))
    _tail = str(ch["evidence_tail_text"]) if ch.get("evidence_tail_text") else "模型名是网关标称名，无法独立验证；这是我们自己设计的小测试，不是评测；模型会更新，表现以录制那天为准。"      # optional chapter key (lesson 15)
    if any("本机实验" in str(r.get("caption", "")) for r in used_records) and not ch.get("evidence_lead_text"):      # lesson 5: some "实测" records are local experiments with a fake server, not calls through the gateway
        evidence_lead = evidence_lead.replace("都是经模型网关调用的记录", "有的是经模型网关（本章里叫“我们用的中转服务”）调用的记录，有的是在本机上做的小实验（不联网，图上标了“本机实验”）", 1)
    evidence = ('<details id="evidence" class="evidence"><summary>证据抽屉：这一章的数字和说法从哪里来</summary>'
                f'<h4>{rec_head}</h4><ul>{rec_rows}</ul>'
                f"<p>{evidence_lead}录制日期是 {'、'.join(record_dates)}（{'每条实测记录上都标了' if _l6 else '每条记录上都标了'}）。{esc(_tail) if ch.get("evidence_tail_text") else _tail}</p>"
                + (f"<p>{esc(ch['evidence_extra'])}</p>" if ch.get("evidence_extra") else "") +
                f'<h4>来源说（{len(used_claims)} 条）</h4><ul>{src_rows}</ul></details>')
    side = ""
    cast_html = '<div class="cast"><img src="../../assets/img/teacher.png" alt="老师，手里拿着白板笔"><img src="../../assets/img/robot.png" alt="AI 小搭档，一个会聊天的机器人，在挥手"></div>'
    if vid:
        chap_btns = "".join(f'<button class="seek" type="button" data-seek="{c["start"]}" data-t="{mmss(c["start"])}">{esc(c["title"])}</button>' for c in vid["chapters"])
        media_html = (f'<div class="player" id="player"><video id="lesson-video" controls preload="metadata" playsinline poster="{esc(site_media[vid["poster"]])}" data-duration="{vid["duration"]:.2f}">'
                      f'<source src="{esc(site_media[vid["file"]])}" type="video/mp4"><p>你的浏览器不能播放这个视频。</p></video></div>'
                      '<p class="muted small player-note">点正文里的小图或“▶ 看视频这一段”，视频会跳到那一刻。</p>')
        side = (f'<aside class="side" aria-label="视频与本章目录"><div class="pip-slot" aria-hidden="true"></div><div class="side-scroll">'      # the slot never scrolls with the column (a short window), so the small video cannot cover the list
                f'<nav class="chapters" aria-label="视频章节"><h2>视频章节</h2><div class="seeks">{chap_btns}</div></nav>'
                f'<nav class="toc-side" aria-label="本章目录"><details class="toc-fold" open><summary><h2>本章目录</h2></summary><ol>{"".join(toc)}</ol></details></nav></div></aside>')
    else:
        media_html = cast_html
        side = f'<aside class="side" aria-label="本章目录"><div class="side-scroll"><nav class="toc-side"><details class="toc-fold" open><summary><h2>本章目录</h2></summary><ol>{"".join(toc)}</ol></details></nav></div></aside>'
    take = "".join(f"<li>{esc(x)}</li>" for x in ch["takeaway"])
    exercises = exercises_html(ch["exercises"])
    closing = ch.get("closing", "")
    readings = ""
    if ch.get("readings"):
        readings = ('<details id="readings" class="evidence"><summary>延伸阅读（想多看一点的人）</summary><p class="muted small">这些是大纲里列的延伸资料，不是本章说法的证据。标“没通读”的，我们只确认过页面存在，请你先自己看一眼再决定读不读。</p><ul>' +
                    "".join(f'<li><a class="src-link" href="{esc(r["url"])}" target="_blank" rel="noopener noreferrer">{esc(r["title"])}</a>　<span class="muted">{esc(r["by"])} · {esc(r["level"])} · {esc(r["note"])}</span></li>' for r in ch["readings"]) + "</ul></details>")
    downloads = ""
    if ch.get("downloads"):
        downloads = ('<section class="blk" id="downloads"><h2>下载</h2><ul>' + "".join(f'<li><a href="{esc(download_href(u["id"], name))}" download>{esc(name)}</a>　<span class="muted">{esc(d["what"])}</span></li>' for d, name in zip(ch["downloads"], download_names(u["id"], ch["downloads"]))) + "</ul></section>")
    meta_line = f'对应岗位大纲 {esc(u["id"])}' + (f' · 视频 {mmss(vid["duration"])}（含 2 秒片头）· 视频自带字幕' if vid else "") + (f' · 时效：{esc(ch["timeliness"])}' if ch.get("timeliness") else "")
    lesson_cls = "lesson-title" + (" latin" if re.search(r"[A-Za-z0-9]", ch["lesson_title"]) else "")
    appendix = "".join(x for x in (cov, readings, glossary, evidence) if x)
    # 2026-11-18 redesign: the lesson's question is the big title and the video sits beside it; the outline line, the status chips and the prerequisites fold into "关于这一章";
    # the four end drawers sit together under "附录". Every reviewed sentence stays word for word; only where it sits changed.
    body = f"""<div class="page chapter" id="root" style="--bk:{BOOK_HUES[b['n'] - 1]}">
{topbar(2, [("书架", "../../index.html"), (f"第 {b['n']} 册 {b['title']}", "index.html"), (f"第 {u['no']} 章", None)])}
<header class="hero">
  <div class="titles">
    <div class="eyebrow">第 {b['n']} 册 · 第 {u['no']} 章 · {esc(u['stage_title'])}</div>
    <p class="{lesson_cls}">{esc(ch['lesson_title'])}</p>
    <h1{lat(u['title'])}>{esc(u['title'])}</h1>
    <div class="basic"><div class="k">基本问题</div>{esc(ch['basic_question'])}</div>
    <details class="about"><summary>关于这一章</summary><div class="about-body"><p class="muted">{meta_line}</p><div class="chips">{status_chips(u, ch)}</div>
    <div class="pre-row"><span class="muted small">先学：</span>{prereq_html(u, units)}</div></div></details>
  </div>
  <div class="hero-media">{media_html}</div>
</header>
<div class="take-band"><div class="takeaway"><h2>读完你会带走什么</h2><ul>{take}</ul></div>{cast_html if vid else ""}</div>
<div class="layout">
{side}
<main class="main" data-unit="{esc(u['id'])}">
{''.join(secs)}
{exercises}
{downloads}
{('<section class="closing"><h2>留给下一课的问题</h2><p>' + closing + '</p></section>') if closing else ''}
{('<section class="appendix" id="appendix"><h2>附录</h2>' + appendix + '</section>') if appendix else ''}
{pager(b, u['id'], units, chapters)}
<footer class="foot muted small">旁白为 AI 合成语音；画面里的插画和角色姿势为 AI 生成；视频字幕时间为估计；音效来自 Pixabay（Pixabay Content License）。</footer>
</main>
</div>
</div>"""
    has_labs = any(blk.get("t") == "lab" for s in ch["sections"] for blk in s["blocks"])
    scripts = lab_script_tags(assets_root) + "\n" if has_labs else ""
    if fig3d_build.has_fig3d(ch):      # 3D figures (2026-11-24): only pages that have one load the bundle; a record a figure refers to must be shown on the page
        missing = [r for r in getattr(ctx, "fig3d_refs", []) if r not in ctx.used_records]
        assert not missing, f"{u['id']}: a 3D figure refers to records not shown on the page: {missing}"
        scripts += fig3d_build.script_tag(assets_root) + "\n"
    return page(f"{u['id']} {u['title']}", 2, body, scripts=scripts), ctx


# ------------------------------------------------------------------ assets
def avatar(name, h, out):
    img = Image.open(ROOT / "projects/_cast/agent" / name).convert("RGBA")
    img = img.resize((round(img.width * h / img.height), h), Image.LANCZOS)
    img.save(out, optimize=True)


def copy_media(ch, uid, link):
    """Copy (or link) a chapter's media into site/media/<unit>/ and return {source path: site path relative to the site root}."""
    out = {}
    base = SITE / "media" / uid
    base.mkdir(parents=True, exist_ok=True)
    items = []
    if ch.get("video"):
        items += [ch["video"]["file"], ch["video"]["poster"]]
    items += [f["src"] for f in ch.get("frames", [])]
    for src in items:
        s = ROOT / src
        assert s.is_file(), f"{uid}: media file missing: {src}"
        d = base / (f"frames/{s.name}" if src in [f["src"] for f in ch.get("frames", [])] else s.name)
        d.parent.mkdir(parents=True, exist_ok=True)
        if d.exists() or d.is_symlink():
            d.unlink()
        if link and s.stat().st_size > 5e6:      # a hard link: no second copy of the video, and the file really lies inside the site folder (the server refuses symlinks that leave it)
            try:
                os.link(s, d)
            except OSError:
                shutil.copy2(s, d)
        else:
            shutil.copy2(s, d)
        out[src] = f"../../media/{uid}/{d.relative_to(base).as_posix()}"
    return out


def plain_text(html_text):
    t = re.sub(r"<(script|style|button)[^>]*>.*?</\1>", "", html_text, flags=re.S)       # buttons are interface, not reading text
    t = re.sub(r'<a class="watch"[^>]*>.*?</a>|<span class="at">.*?</span>', "", t, flags=re.S)       # "watch this part" links and the time on a frame
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", "", re.sub(r"▶[\d:]+", "", t)).strip()               # whitespace is dropped so a term split by an inline tag still matches (the search drops it from the term too)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--link-media", action="store_true", help="hard-link the big media files instead of copying them (same file system)")
    ap.add_argument("--export", help="after the build, replace this folder by a copy of the site (the offline copy that goes into the lesson's release pack)")
    ap.add_argument("--site-dir", help="build into this folder instead of projects/_ebook/site (it is deleted first, so name a scratch folder)")
    ap.add_argument("--chapters-dir", help="read the chapter sources from this folder instead of projects/_ebook/chapters")
    a = ap.parse_args()
    global SITE, CHAPTERS
    if a.site_dir:
        SITE = Path(a.site_dir).resolve()
        assert SITE != (EB / "site").resolve(), "--site-dir names the real site: leave the option out to rebuild it"
    if a.chapters_dir:
        CHAPTERS = Path(a.chapters_dir).resolve()
    outline, books, stages, units, chapters = load()
    lab_ids = collect_lab_ids(chapters)
    lab_config(books)
    if SITE.exists():
        shutil.rmtree(SITE)
    for d in ("assets/img", "assets/covers", "assets/thumbs", "assets/fonts", "books", "media", "downloads"):
        (SITE / d).mkdir(parents=True)
    shutil.copy2(HERE / "book.css", SITE / "assets/book.css")
    shutil.copy2(HERE / "book.js", SITE / "assets/book.js")
    if lab_ids:
        copy_lab_assets(SITE, ROOT)
        write_lab_config(SITE, books)
    used_scenes = sorted({blk["scene"] for c in chapters.values() for sec in c["sections"] for blk in sec["blocks"] if blk.get("t") == "fig3d"})
    if used_scenes:      # the bundle holds only the scenes the book uses
        fig3d_build.build_bundle(SITE / "assets/fig3d.js", used_scenes)
    shutil.copy2(FONT, SITE / "assets/fonts/ZCOOLKuaiLe-Regular.ttf")
    (SITE / "assets/fonts/FONT-LICENSE.txt").write_text(
        "ZCOOLKuaiLe-Regular.ttf\nCopyright 2018 The ZCOOL KuaiLe Project Authors (https://github.com/googlefonts/zcool-kuaile)\n\n"
        "This Font Software is licensed under the SIL Open Font License, Version 1.1.\nThis license is available with a FAQ at: https://openfontlicense.org\n"
        "(The notice above is the one written inside the font file itself.)\n", encoding="utf-8")
    avatar("teacher_hold.png", 280, SITE / "assets/img/teacher.png")
    avatar("robot_wave.png", 280, SITE / "assets/img/robot.png")
    for b in books["books"]:
        cover_asset(b)
    (SITE / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    meta = books["series"]
    urls = archive_urls()
    index = []
    for uid, ch in chapters.items():
        if ch.get("video"):
            thumb_asset(ch, uid)
    (SITE / "index.html").write_text(shelf_html(meta, books, units, chapters), encoding="utf-8")
    book_by_id = {b["id"]: b for b in books["books"]}
    for b in books["books"]:
        d = SITE / "books" / b["id"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(book_html(b, books, units, chapters, stages), encoding="utf-8")
        for uid in b["units"]:
            u = units[uid]
            if uid in chapters:
                ch = chapters[uid]
                records = json.loads((ROOT / ch["records"]).read_text(encoding="utf-8"))
                used = json.loads((ROOT / ch["claims_file"]).read_text(encoding="utf-8"))
                claims = {c["id"]: c for c in used["sourced"]}
                media = copy_media(ch, uid, a.link_media)
                html_text, ctx = chapter_html(u, b, books, units, chapters, stages, {"records": records, "claims": claims, "urls": urls}, media)
                # each chapter's downloads live in their own folder downloads/<unit>/ (2026-11-21, lesson 17): with one flat folder, chapters that offer a file
                # under the same name (exercises.txt, lab_section.json) overwrote each other and chapters 14 and 15 served lesson 16's files; check_site ch-extras compares bytes
                for dl, name in zip(ch.get("downloads", []), download_names(uid, ch.get("downloads", []))):
                    (SITE / "downloads" / uid).mkdir(parents=True, exist_ok=True)
                    shutil.copy2(ROOT / dl["file"], SITE / "downloads" / uid / name)
                text = plain_text(re.search(r'<main class="main".*?</main>', html_text, re.S).group(0))
            else:
                html_text = placeholder_html(u, b, books, units, chapters, stages)
                text = ""
            (d / f"{uid}.html").write_text(html_text, encoding="utf-8")
            index.append({"id": uid, "t": u["title"], "p": u["plain"].get("plain_title", ""), "g": u["goal"], "b": b["id"], "bt": b["title"], "n": u["no"], "w": uid in chapters, "x": text[:40000]})
    blob = "window.SEARCH_INDEX = " + json.dumps(index, ensure_ascii=False, separators=(",", ":")) + ";\n"
    assert len(blob.encode("utf-8")) < 8e6, "the search index is over 8 MB and every page loads it: split it by book and load the book's part on demand"
    (SITE / "assets/search-index.js").write_text(blob, encoding="utf-8")
    pages = len(list((SITE / "books").rglob("*.html"))) + 1
    size = sum(f.stat().st_size for f in SITE.rglob("*") if f.is_file() and not f.is_symlink()) / 1e6
    if a.export:
        dst = Path(a.export).resolve()
        assert dst.parent.is_dir() and dst != SITE and "exports" in dst.parts, f"--export must name a folder under some lesson's exports/: {dst}"
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(SITE, dst, copy_function=lambda s, d, **kw: (os.link(s, d) if Path(s).stat().st_size > 5e6 else shutil.copy2(s, d)))
        print(f"exported a copy to {dst.relative_to(ROOT)}")
    print(f"built {SITE.relative_to(ROOT) if SITE.is_relative_to(ROOT) else SITE}: {len(books['books'])} books, {len(units)} chapter pages ({len(chapters)} with text), {pages} html files, {size:.1f} MB (links not counted)")


if __name__ == "__main__":
    main()
