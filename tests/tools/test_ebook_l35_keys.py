"""Two optional switches added for lesson 35 (2026-12-31): exercises "wrap_text" and callpanel "keep_options".
Without the switch the HTML is byte-for-byte what earlier lessons get."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "docs/whiteboard/ebook"))
import blocks  # noqa: E402
import build_site  # noqa: E402

LINES = ["```text", "很长的一句", "```", "```python", "x = 1", "```"]


def panel(**extra):
    return {"kind": "callpanel", "request": {"label": "a", "lang": "text", "code": "用 --demo 看"}, "result": {"fields": []}, **extra}


def test_wrap_text_only_touches_text_blocks():
    plain, wrapped = build_site.ex_lines_html(LINES), build_site.ex_lines_html(LINES, True)
    assert "code wrap" not in plain
    assert wrapped == plain.replace('class="code ex-code" data-lang="text"', 'class="code wrap ex-code" data-lang="text"')
    assert 'class="code ex-code" data-lang="python"' in wrapped


def test_callpanel_keep_options():
    assert "keep-opt" not in blocks.callpanel(panel())
    assert '<span class="keep-opt">--demo</span>' in blocks.callpanel(panel(keep_options=True))
    bad = panel(keep_options=True)
    bad["request"]["marks"] = [{"text": "demo", "role": "key"}]
    with pytest.raises(ValueError):
        blocks.callpanel(bad)
