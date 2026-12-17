"""Optional e-book keys added for lesson 32 (2026-12-16): callpanel "code_layout", claim "lang", paragraph "keep",
table "nowrap_cols" / "keep_parts_cols", code-block "keep_options". Each is opt-in:
- without the key a block renders exactly as before (the expected strings below were produced by the renderer
  committed before lesson 32 and compared with the current one on 2026-12-17);
- with the key the visible text is unchanged (only spans, classes or a lang attribute are added);
- an invalid value is refused."""
from pathlib import Path
import re
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
BOOK_DIR = ROOT / "docs/whiteboard/ebook"
sys.path.insert(0, str(BOOK_DIR))
import blocks  # noqa: E402

CLAIMS = {"Q1": {"statement": "Agents can’t stop “alone”.", "scope": "范围甲", "archive": ["A1"]}}
URLS = {"A1": {"url": "https://example.invalid/a", "date": "2026-12-16"}}
PANEL = {"request": {"label": "请求", "lang": "python", "code": "x = 1  # 注释", "marks": []},
         "result": {"label": "结果", "fields": [{"name": "a", "value": "b"}]}, "note": "注"}

P = {"t": "p", "x": "算式 21-9 等于十二，--live 不加。"}
TABLE = {"t": "table", "head": ["题", "圈数"], "rows": [["温差", "三圈：九遍；四圈：三遍"], ["带伞", "十四遍"]], "caption": "说明"}
CODE = {"t": "code", "lang": "sh", "x": "python3 -B tool_loop.py --model ds --question 3"}
FACT = {"t": "fact", "id": "Q1", "src": "做克劳德模型的那家公司写"}

BEFORE = {
    "p": "<p>算式 21-9 等于十二，--live 不加。</p>",
    "table": '<div class="scroll"><table class="t"><tr><th>题</th><th>圈数</th></tr><tr><td>温差</td><td>三圈：九遍；四圈：三遍</td></tr>'
             '<tr><td>带伞</td><td>十四遍</td></tr></table></div><p class="muted small">说明</p>',
    "code": '<pre class="code" data-lang="sh"><code>python3 -B tool_loop.py --model ds --question 3</code></pre>',
    "fact": '<aside class="fact" data-claim="Q1"><span class="tag tag-source">来源说</span> <span class="src">做克劳德模型的那家公司写</span>'
            '<p>Agents can’t stop “alone”.</p><p class="scope">适用范围：范围甲</p><p class="srcline">原页（2026-12-16 存档）：'
            '<a class="src-link" href="https://example.invalid/a" target="_blank" rel="noopener noreferrer">example.invalid/a</a></p></aside>',
    "callpanel": '<div class="cp-panel"><div class="cp-columns"><section class="cp-request"><h4>请求</h4>'
                 '<pre class="cp-code cp-lang-python" aria-label="代码（语言：python）"><code>x = 1  # 注释</code></pre>'
                 '<div class="cp-legend" aria-label="代码标记图例"></div></section><section class="cp-result"><h4>结果</h4>'
                 '<dl class="cp-fields"><div class="cp-field"><dt>a</dt><dd>b</dd></div></dl></section></div><p class="cp-note">注</p></div>',
}


def render(block):
    return blocks.render_block(block, blocks.Ctx({}, CLAIMS, URLS))


def text(html):
    return re.sub(r"<[^>]+>", "", html)


def test_without_the_keys_output_is_unchanged():
    assert render(P) == BEFORE["p"]
    assert render(TABLE) == BEFORE["table"]
    assert render(CODE) == BEFORE["code"]
    assert render(FACT) == BEFORE["fact"]
    assert blocks.callpanel(PANEL) == BEFORE["callpanel"]


def test_empty_or_false_values_are_the_same_as_no_key():
    assert render(dict(P, keep=[])) == BEFORE["p"]
    assert render(dict(TABLE, nowrap_cols=[], keep_parts_cols=[])) == BEFORE["table"]
    assert render(dict(CODE, keep_options=False)) == BEFORE["code"]
    assert blocks.callpanel(dict(PANEL, code_layout=None)) == BEFORE["callpanel"]


def test_callpanel_wide_adds_only_the_class():
    html = blocks.callpanel(dict(PANEL, code_layout="wide"))
    assert html.startswith('<div class="cp-panel cp-wide">')
    assert html.replace(' cp-wide', '', 1) == BEFORE["callpanel"]


def test_callpanel_unknown_layout_is_refused():
    with pytest.raises(ValueError):
        blocks.callpanel(dict(PANEL, code_layout="narrow"))


def test_claim_lang_en_marks_the_statement_and_keeps_text():
    claims = {"Q1": dict(CLAIMS["Q1"], lang="en")}
    html = blocks.render_block(FACT, blocks.Ctx({}, claims, URLS))
    assert '<p lang="en">Agents can’t stop “alone”.</p>' in html
    assert html.replace(' lang="en"', '', 1) == BEFORE["fact"]


def test_claim_lang_other_than_en_is_the_same_as_no_key():
    claims = {"Q1": dict(CLAIMS["Q1"], lang="zh")}
    assert blocks.render_block(FACT, blocks.Ctx({}, claims, URLS)) == BEFORE["fact"]


def test_paragraph_keep_wraps_the_piece_and_keeps_text():
    html = render(dict(P, keep=["21-9"]))
    assert '<span class="keep-opt">21-9</span>' in html
    assert text(html) == text(BEFORE["p"])


def test_paragraph_keep_missing_piece_is_refused():
    with pytest.raises(ValueError):
        render(dict(P, keep=["22-9"]))


def test_table_nowrap_cols_marks_only_that_column_and_keeps_text():
    html = render(dict(TABLE, nowrap_cols=[1]))
    assert html.count('class="nw"') == 3       # the head cell and both body cells of column 1
    assert '<td class="nw">十四遍</td>' in html and "<td>温差</td>" in html
    assert text(html) == text(BEFORE["table"])


def test_table_keep_parts_cols_keeps_each_part_and_text():
    html = render(dict(TABLE, keep_parts_cols=[1]))
    assert '<span class="keep-opt">三圈：九遍</span>；<span class="keep-opt">四圈：三遍</span>' in html
    assert text(html) == text(BEFORE["table"])


@pytest.mark.parametrize("key", ["nowrap_cols", "keep_parts_cols"])
def test_table_columns_outside_the_head_are_refused(key):
    with pytest.raises(ValueError):
        render(dict(TABLE, **{key: [2]}))


def test_code_keep_options_wraps_options_and_keeps_text():
    html = render(dict(CODE, keep_options=True))
    assert html.count('<span class="keep-opt">') == 2
    assert '<span class="keep-opt">--model</span>' in html and '<span class="keep-opt">--question</span>' in html
    assert text(html) == text(BEFORE["code"])


def test_stylesheet_rules_for_the_new_keys_are_scoped():
    css = (BOOK_DIR / "book.css").read_text(encoding="utf-8").splitlines()
    assert any(line.startswith(".t .nw { white-space: nowrap; }") for line in css)
    assert any(line.startswith(".cp-wide .cp-columns {") for line in css)
    assert any(line.startswith(".cp-wide .cp-code { white-space: pre; }") for line in css)
    assert any(line.startswith('.fact p[lang="en"], li > span[lang="en"] {') for line in css)


def test_source_list_marks_english_statements_only_when_asked():
    src = (BOOK_DIR / "build_site.py").read_text(encoding="utf-8")
    # build_site renders the chapter's source list inside a larger function; check the one switch is the claim key
    assert "return f'<span lang=\"en\">{text}</span>' if ctx.claims[k].get(\"lang\") == \"en\" else text" in src
