"""Tests for the user manual parser and the in-app help window."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from src.utils.help_docs import (
    MANUALS,
    TAB_TOPICS,
    docs_dir,
    find_topic,
    load_manuals,
    parse_blocks,
    parse_inline,
    resolve_link,
    search,
    slugify,
    split_topics,
)

SAMPLE = """# Guide

Intro text.

## Contents

1. [First](#first)

## First topic

Text with `code`, **bold** and a [link](#sub-part).

### Sub part

| Name | Meaning |
|---|---|
| a | the `a` value \\| pipe |

```text
## not a heading
```

## Second

- one
- two
  - nested
"""


def test_slugify_matches_github_anchors():
    assert slugify("Issuing a server or client certificate") == "issuing-a-server-or-client-certificate"
    assert slugify("Menus and global settings") == "menus-and-global-settings"
    assert slugify("The `SAN` field") == "the-san-field"
    assert slugify("Creating a project and its CA") == "creating-a-project-and-its-ca"


def test_split_topics_skips_contents_and_code_headings():
    topics = split_topics("GUIDE.md", SAMPLE)
    assert [topic.title for topic in topics] == ["Introduction", "First topic", "Second"]
    assert topics[1].subsections == [("Sub part", "sub-part")]
    assert "## not a heading" in topics[1].markdown


def test_find_topic_by_section_and_subsection():
    topics = split_topics("GUIDE.md", SAMPLE)
    assert find_topic(topics, "GUIDE.md", "first-topic").title == "First topic"
    assert find_topic(topics, "GUIDE.md", "sub-part").title == "First topic"
    assert find_topic(topics, "GUIDE.md").title == "Introduction"
    assert find_topic(topics, "GUIDE.md", "missing") is None


def test_parse_blocks_kinds():
    topic = split_topics("GUIDE.md", SAMPLE)[1]
    kinds = [block.kind for block in parse_blocks(topic.markdown)]
    assert kinds == ["paragraph", "heading", "table", "code"]
    table = parse_blocks(topic.markdown)[2]
    assert table.rows == [["Name", "Meaning"], ["a", "the `a` value \\| pipe"]]
    second = split_topics("GUIDE.md", SAMPLE)[2]
    (bullets,) = parse_blocks(second.markdown)
    assert bullets.items == ["one", "two\n• nested"]


def test_parse_inline_runs():
    runs = parse_inline("Use `x`, **this** and [the guide](USER_GUIDE.md#concepts) \\| ok")
    assert ("code", "x", "") in runs
    assert ("bold", "this", "") in runs
    assert ("link", "the guide", "USER_GUIDE.md#concepts") in runs
    assert runs[-1] == ("plain", " | ok", "")


def test_resolve_link():
    assert resolve_link("#fields", "BATCH_CSV.md") == ("topic", "BATCH_CSV.md", "fields")
    assert resolve_link("USER_GUIDE.md#concepts", "BATCH_CSV.md") == ("topic", "USER_GUIDE.md", "concepts")
    assert resolve_link("https://example.org", "USER_GUIDE.md") == ("external", "https://example.org", "")
    assert resolve_link("batch_certificates_example.csv", "USER_GUIDE.md") == ("file", "batch_certificates_example.csv", "")


def test_search_ranks_title_matches_first():
    topics = load_manuals()
    results = search(topics, "revoke")
    assert results and results[0].anchor == "certificate-log-and-revocation"
    assert search(topics, "applicationuri kepware")
    assert search(topics, "") == []
    assert search(topics, "zzzz-no-such-word") == []


def test_real_manuals_load_and_every_internal_link_resolves():
    topics = load_manuals()
    assert {topic.manual for topic in topics} == {name for name, _ in MANUALS}
    for topic in topics:
        for block in parse_blocks(topic.markdown):
            texts = [block.text, *block.items, *(cell for row in block.rows for cell in row)]
            for text in texts:
                for style, _value, target in parse_inline(text):
                    if style != "link":
                        continue
                    kind, value, anchor = resolve_link(target, topic.manual)
                    if kind == "topic":
                        assert find_topic(topics, value, anchor), f"{topic.manual}: broken link {target}"
                    elif kind == "file":
                        assert (docs_dir() / value).exists(), f"{topic.manual}: missing file {target}"


def test_every_tab_has_a_help_topic():
    topics = load_manuals()
    assert len(TAB_TOPICS) == 5
    for manual, anchor in TAB_TOPICS:
        assert find_topic(topics, manual, anchor), anchor


def test_user_guide_documents_every_button():
    """Every button label in the UI is mentioned in the user manual."""
    guide = "\n".join(topic.markdown for topic in load_manuals())
    source = "\n".join(path.read_text(encoding="utf-8") for path in Path("src/ui").glob("*.py"))
    labels = set(re.findall(r'ttk\.Button\([^)]*?text="([^"{]+)"', source, re.DOTALL))
    ignored = {"Browse...", "Cancel", "Create", "Clear", "< Back", "Forward >", "OK"}
    missing = sorted(label for label in labels - ignored if label.rstrip(".") not in guide)
    assert not missing, f"Buttons not explained in the manual: {missing}"


# --------------------------------------------------------------------- window
tk = pytest.importorskip("tkinter")


@pytest.fixture
def root():
    try:
        window = tk.Tk()
    except tk.TclError as error:
        pytest.skip(f"No display available: {error}")
    window.withdraw()
    yield window
    window.destroy()


def test_help_window_navigates_searches_and_follows_links(root):
    from src.ui.help_window import open_help

    window = open_help(root, "BATCH_CSV.md", "the-san-field")
    assert window.current.anchor == "the-san-field"
    assert "ApplicationUri" in window.text.get("1.0", "end")

    window._follow_link("USER_GUIDE.md#concepts")
    assert window.current.anchor == "concepts"
    window.go_back()
    assert window.current.anchor == "the-san-field"
    window.go_forward()
    assert window.current.anchor == "concepts"

    window.search_var.set("pfx password")
    root.update()
    assert window.tree.get_children()
    assert window.text.tag_ranges("match")

    assert open_help(root, "USER_GUIDE.md", "no-such-anchor") is window
    assert window.current.manual == "USER_GUIDE.md"


def test_f1_opens_topic_of_current_tab(root, project, ca_folder, monkeypatch):
    from tkinter import messagebox

    monkeypatch.setattr(messagebox, "showinfo", lambda *args, **kwargs: None)
    from src.ui import main_window
    from src.ui.help_window import _open_windows

    app = main_window.CertApp(root, project)
    app.tabs.select(app.batch_tab)
    app._open_context_help()
    window = _open_windows[id(root.tk)]
    assert window.current.anchor == "issuing-certificates-in-batch"
