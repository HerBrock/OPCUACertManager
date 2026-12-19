"""Tests for the user manual parser and the in-app help window."""

from __future__ import annotations

from pathlib import Path

import pytest

from opcuacertmanager.utils.help_docs import (
    MANUALS,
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
    assert resolve_link("batch_certificates_example.csv", "USER_GUIDE.md") == (
        "file",
        "batch_certificates_example.csv",
        "",
    )


def test_search_ranks_title_matches_first():
    topics = load_manuals()
    results = search(topics, "revoke")
    assert results and results[0].anchor == "certificate-log-and-revocation"
    assert search(topics, "applicationuri kepware")
    assert search(topics, "") == []
    assert search(topics, "zzzz-no-such-word") == []


@pytest.mark.parametrize("language", ["en", "es"])
def test_real_manuals_load_and_every_internal_link_resolves(language):
    topics = load_manuals(language=language)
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
                        assert (topic.folder / value).exists(), f"{topic.manual}: missing file {target}"


@pytest.mark.parametrize("language", ["en", "es"])
def test_every_view_has_a_help_topic(language: str) -> None:
    """Every screen in ``ui.views.__all__`` (so a new screen cannot be forgotten) opens a real topic."""
    from opcuacertmanager.ui import views
    from opcuacertmanager.ui.views.certificate_view import HELP_ANCHOR, USER_HELP_ANCHOR

    topics = load_manuals(language=language)
    screens = [getattr(views, name) for name in views.__all__ if name != "View"]
    assert len(screens) >= 7
    for view in screens:
        anchors = [HELP_ANCHOR, USER_HELP_ANCHOR] if view is views.CertificateView else [view.help_anchor]
        for anchor in anchors:
            assert find_topic(topics, view.help_manual, anchor), f"{language}: {view.__name__} -> {anchor}"


@pytest.mark.parametrize("language", ["en", "es"])
def test_user_guide_documents_every_button(language):
    """Every button label of the interface, in that language, is mentioned in the manual."""
    import json

    guide = "\n".join(topic.markdown for topic in load_manuals(language=language))
    labels = json.loads(Path(f"opcuacertmanager/locales/{language}.json").read_text(encoding="utf-8"))["buttons"]
    ignored = {"browse", "cancel", "ok", "help", "activity_log", "clear_log"}
    missing = sorted(text for key, text in labels.items() if key not in ignored and text.rstrip(".") not in guide)
    assert not missing, f"Buttons not explained in the manual: {missing}"


def test_field_help_anchors_exist():
    """F1 in a field opens a topic that exists in both manuals."""
    from opcuacertmanager.ui.views.batch_view import BatchView
    from opcuacertmanager.ui.views.ca_view import CA_HELP_ANCHOR
    from opcuacertmanager.ui.views.certificate_view import SECTION_ANCHORS

    for language in ("en", "es"):
        topics = load_manuals(language=language)
        for anchor in (*SECTION_ANCHORS.values(), CA_HELP_ANCHOR, "step-by-step", BatchView.help_anchor):
            assert find_topic(topics, "USER_GUIDE.md", anchor), (language, anchor)


def _structure(language):
    return [
        (topic.manual, topic.anchor, [anchor for _title, anchor in topic.subsections])
        for topic in load_manuals(language=language)
    ]


def test_spanish_manual_has_the_same_topics_and_anchors():
    from opcuacertmanager.utils.help_docs import manual_folder

    assert manual_folder("es") == docs_dir() / "es"
    assert manual_folder("fr") == docs_dir()
    assert _structure("es") == _structure("en")
    assert {topic.folder for topic in load_manuals(language="es")} == {docs_dir() / "es"}


def test_spanish_topics_are_translated():
    english = {topic.key: topic.title for topic in load_manuals(language="en")}
    spanish = {topic.key: topic.title for topic in load_manuals(language="es")}
    assert spanish[("USER_GUIDE.md", "issuing-certificates-in-batch")] == "Emitir certificados por lotes"
    assert spanish[("USER_GUIDE.md", "overview")] == "Introducción"
    same = [key for key in english if english[key] == spanish[key]]
    assert not [key for key in same if not key[1].endswith(("hms", "kepserverex", "automation"))], same


@pytest.mark.parametrize("path", ["BATCH_CSV.md", "es/BATCH_CSV.md"])
def test_batch_reference_shows_the_real_sample_file(path):
    sample = (docs_dir() / "batch_certificates_example.csv").read_text(encoding="utf-8").strip()
    reference = (docs_dir() / path).read_text(encoding="utf-8")
    assert f"```text\n{sample}\n```" in reference


def test_html_anchor_sets_heading_anchor():
    topics = split_topics("X.md", '<a id="first"></a>\n## Primero\n\n<a id="sub"></a>\n### Sub parte\n\nTexto.\n')
    assert [(topic.title, topic.anchor) for topic in topics] == [("Primero", "first")]
    assert topics[0].subsections == [("Sub parte", "sub")]
    headings = [block for block in parse_blocks(topics[0].markdown) if block.kind == "heading"]
    assert [(block.text, block.anchor) for block in headings] == [("Sub parte", "sub")]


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
    import gc

    from opcuacertmanager.ui import help_window

    help_window._open_windows.clear()
    window.destroy()
    gc.collect()  # Release Tk variables here, not later in another thread.


def test_help_window_navigates_searches_and_follows_links(root):
    from opcuacertmanager.ui.help_window import open_help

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


def test_help_window_follows_language_setting(root, monkeypatch):
    from opcuacertmanager.ui import help_window

    monkeypatch.setattr(help_window, "load_config", lambda: {"language": "es", "theme": "dark"})
    window = help_window.HelpWindow(root)
    window.show("USER_GUIDE.md", "revoking-a-certificate")
    assert window.window.title().endswith("Manual de usuario")
    assert "Revocar un certificado" in window.text.get("1.0", "end")
    window._follow_link("BATCH_CSV.md#fields")
    assert window.current.title == "Campos"
    window.window.destroy()


def test_f1_opens_topic_of_current_tab(root, project, ca_folder, monkeypatch):
    from tkinter import messagebox

    monkeypatch.setattr(messagebox, "showinfo", lambda *args, **kwargs: None)
    from opcuacertmanager.ui import main_window
    from opcuacertmanager.ui.help_window import _open_windows

    app = main_window.CertApp(root, project)
    app.navigator.select("batch")
    app.open_context_help()
    window = _open_windows[id(root.tk)]
    assert window.current.anchor == "issuing-certificates-in-batch"


def test_image_scale_keeps_pictures_as_large_as_fit() -> None:
    from opcuacertmanager.ui.help_window import image_scale

    assert image_scale(700, 760) == (1, 1)
    assert image_scale(1120, 760) == (2, 3)  # 746 px, sharper than halving to 560
    zoom, subsample = image_scale(3000, 760)
    assert 3000 * zoom // subsample <= 760


def test_manual_images_exist() -> None:
    import re

    docs = Path(__file__).resolve().parent.parent / "docs"
    pattern = re.compile(r"^!\[[^\]]*\]\(([^)]+)\)$", re.MULTILINE)
    for manual in (docs / "USER_GUIDE.md", docs / "es" / "USER_GUIDE.md"):
        sources = pattern.findall(manual.read_text(encoding="utf-8"))
        assert sources, manual
        for source in sources:
            assert (manual.parent / source).is_file(), f"{manual.name}: {source} is missing"
