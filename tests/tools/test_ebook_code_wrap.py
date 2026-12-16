"""The optional "wrap" key of an e-book code block (2026-12-15, lesson 31): only a block that asks for it gets the wrapping class; every other code block renders exactly as before."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
BOOK_DIR = ROOT / "docs/whiteboard/ebook"
sys.path.insert(0, str(BOOK_DIR))
import blocks  # noqa: E402


def render(block):
    return blocks.render_block(block, blocks.Ctx({}, {}, {}))


def test_code_block_without_wrap_is_unchanged():
    assert render({"t": "code", "lang": "sh", "x": "python3 -B a.py --list"}) == '<pre class="code" data-lang="sh"><code>python3 -B a.py --list</code></pre>'


def test_code_block_with_wrap_gets_the_class_and_keeps_text():
    html = render({"t": "code", "lang": "sh", "x": "python3 -B a.py --question 3\n\npython3 -B a.py <x>", "wrap": True})
    assert html.startswith('<pre class="code wrap" data-lang="sh"><code>')
    assert "python3 -B a.py --question 3\n\npython3 -B a.py &lt;x&gt;" in html


def test_wrap_false_is_the_same_as_no_wrap():
    block = {"t": "code", "lang": "sh", "x": "ls"}
    assert render(dict(block, wrap=False)) == render(block)


def test_stylesheet_wraps_only_the_marked_blocks():
    css = (BOOK_DIR / "book.css").read_text(encoding="utf-8")
    rule = next(line for line in css.splitlines() if line.startswith("pre.code.wrap"))
    assert "white-space: pre-wrap" in rule and "overflow-x" not in rule
    assert "word-break: keep-all" in rule      # a command breaks at its spaces, not inside a Chinese word such as 平常叫法


def test_paragraph_keep_options_wraps_only_options_and_keeps_text():
    text = "若你决定加 --live，才会发请求。--list 列出题；a-b 和 x--1 不算。"
    plain = render({"t": "p", "x": text})
    kept = render({"t": "p", "x": text, "keep_options": True})
    assert plain == "<p>" + blocks.esc(text) + "</p>"
    assert kept.count('<span class="keep-opt">') == 2
    assert '<span class="keep-opt">--live</span>' in kept and '<span class="keep-opt">--list</span>' in kept
    assert __import__("re").sub(r"<[^>]+>", "", kept) == plain.replace("<p>", "").replace("</p>", "")      # same text once the tags are gone


def test_stylesheet_keeps_options_on_one_line():
    css = (BOOK_DIR / "book.css").read_text(encoding="utf-8")
    assert any(line.startswith(".keep-opt { white-space: nowrap; }") for line in css.splitlines())
