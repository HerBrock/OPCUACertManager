"""In-app user manual: contents tree, search, and a Markdown viewer."""

from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
import webbrowser
from functools import partial
from tkinter import ttk

from opcuacertmanager.ui import theme
from opcuacertmanager.utils.config import load_config
from opcuacertmanager.utils.help_docs import (
    DEFAULT_LANGUAGE,
    DEFAULT_MANUAL,
    MANUALS,
    Block,
    Topic,
    docs_dir,
    find_topic,
    load_manuals,
    parse_blocks,
    parse_inline,
    resolve_link,
    search,
    slugify,
    snippet,
    text,
)

IMAGE_MAX_WIDTH = 760


def image_scale(width: int, max_width: int) -> tuple[int, int]:
    """Return ``(zoom, subsample)`` for the largest size up to ``max_width``.

    Tk can only scale a picture by whole numbers, so a ratio such as 2/3 is
    a zoom by 2 followed by a subsample by 3: much sharper than halving it.
    """
    if width <= max_width:
        return 1, 1
    best = (1, -(-width // max_width))
    for subsample in range(2, 6):
        for zoom in range(1, subsample):
            if width * zoom // subsample <= max_width and zoom / subsample > best[0] / best[1]:
                best = (zoom, subsample)
    return best


class HelpWindow:
    """A window that shows the user manual from ``docs/``."""

    def __init__(self, parent: tk.Misc) -> None:
        self.parent = parent
        config = load_config()
        self.language = config.get("language", DEFAULT_LANGUAGE)
        self.topics: list[Topic] = load_manuals(language=self.language)
        self.current: Topic | None = None
        self.history: list[tuple[str, str]] = []
        self.position = -1
        self._images: list[tk.PhotoImage] = []
        self._link_targets: dict[str, str] = {}
        self._tree_keys: dict[str, tuple[str, str]] = {}

        self.window = tk.Toplevel(parent)
        self.window.title(self._text("window_title"))
        self.window.geometry("1080x720")
        self.window.minsize(720, 420)
        self.window.bind("<Escape>", lambda _event: self.window.destroy())
        self.window.bind("<Alt-Left>", lambda _event: self.go_back())
        self.window.bind("<Alt-Right>", lambda _event: self.go_forward())
        self.window.bind("<Control-f>", lambda _event: self.search_entry.focus_set())

        p = theme.PALETTES[theme.resolve_mode(config.get("theme", theme.DEFAULT_MODE))]
        self.colors = {
            "bg": p.surface,
            "fg": p.text,
            "muted": p.muted,
            "code_bg": p.background,
            "link": p.accent,
            "rule": p.border,
        }
        self._build()
        if not self.topics:
            self._show_missing()

    # ------------------------------------------------------------------ layout
    def _build(self) -> None:
        toolbar = ttk.Frame(self.window, padding=(8, 6))
        toolbar.pack(fill="x")
        self.back_button = ttk.Button(toolbar, text=self._text("back"), width=8, command=self.go_back, state="disabled")
        self.back_button.pack(side="left")
        self.forward_button = ttk.Button(
            toolbar, text=self._text("forward"), width=10, command=self.go_forward, state="disabled"
        )
        self.forward_button.pack(side="left", padx=(4, 12))
        ttk.Label(toolbar, text=self._text("search")).pack(side="left")
        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(toolbar, textvariable=self.search_var, width=40)
        self.search_entry.pack(side="left", padx=4)
        self.search_var.trace_add("write", lambda *_args: self._on_search())
        ttk.Button(toolbar, text=self._text("clear"), command=lambda: self.search_var.set("")).pack(side="left")
        self.result_label = ttk.Label(toolbar, text="", style=theme.MUTED)
        self.result_label.pack(side="left", padx=10)

        panes = ttk.PanedWindow(self.window, orient="horizontal")
        panes.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        left = ttk.Frame(panes)
        self.tree = ttk.Treeview(left, show="tree", selectmode="browse")
        tree_scroll = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=tree_scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        tree_scroll.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)
        panes.add(left, weight=1)

        right = ttk.Frame(panes)
        base = tkfont.nametofont("TkDefaultFont").copy()
        base.configure(size=max(10, abs(base.cget("size")) + 1))
        self.fonts = {"base": base}
        for name, size in (("h1", 6), ("h2", 4), ("h3", 2), ("bold", 0)):
            font = base.copy()
            font.configure(size=base.cget("size") + size, weight="bold")
            self.fonts[name] = font
        mono = tkfont.nametofont("TkFixedFont").copy()
        mono.configure(size=max(9, abs(base.cget("size")) - 1))
        self.fonts["mono"] = mono

        c = self.colors
        self.text = tk.Text(
            right,
            wrap="word",
            padx=22,
            pady=16,
            borderwidth=0,
            highlightthickness=0,
            font=base,
            background=c["bg"],
            foreground=c["fg"],
            insertbackground=c["fg"],
            cursor="arrow",
            spacing1=2,
            spacing3=2,
        )
        text_scroll = ttk.Scrollbar(right, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=text_scroll.set)
        self.text.pack(side="left", fill="both", expand=True)
        text_scroll.pack(side="right", fill="y")
        panes.add(right, weight=4)

        t = self.text
        t.tag_configure("h1", font=self.fonts["h1"], spacing1=4, spacing3=10)
        t.tag_configure("h2", font=self.fonts["h2"], spacing1=14, spacing3=8)
        t.tag_configure("h3", font=self.fonts["h3"], spacing1=12, spacing3=6)
        t.tag_configure("bold", font=self.fonts["bold"])
        t.tag_configure("code", font=self.fonts["mono"], background=c["code_bg"])
        t.tag_configure(
            "codeblock",
            font=self.fonts["mono"],
            background=c["code_bg"],
            lmargin1=14,
            lmargin2=14,
            rmargin=14,
            spacing1=0,
            spacing3=0,
        )
        t.tag_configure("card_title", font=self.fonts["bold"], lmargin1=6, lmargin2=6, spacing1=4)
        t.tag_configure("card", lmargin1=26, lmargin2=26, spacing1=1, spacing3=1)
        t.tag_configure("card_gap", spacing1=0, spacing3=0, font=self.fonts["mono"])
        t.tag_configure("muted", foreground=c["muted"])
        t.tag_configure("rule", foreground=c["rule"])
        t.tag_configure("list", lmargin1=14, lmargin2=34)
        t.tag_configure("link", foreground=c["link"], underline=True)
        t.tag_bind("link", "<Enter>", lambda _e: t.configure(cursor="hand2"))
        t.tag_bind("link", "<Leave>", lambda _e: t.configure(cursor="arrow"))
        t.configure(state="disabled")

        self._fill_tree()

    def _fill_tree(self, results: list[Topic] | None = None) -> None:
        self.tree.delete(*self.tree.get_children())
        self._tree_keys.clear()
        if results is not None:
            for topic in results:
                item = self.tree.insert("", "end", text=f"{topic.title}  ({self._manual_title(topic.manual)})")
                self._tree_keys[item] = topic.key
            return
        for manual, _title in MANUALS:
            title = self._manual_title(manual)
            manual_topics = [topic for topic in self.topics if topic.manual == manual]
            if not manual_topics:
                continue
            parent = self.tree.insert("", "end", text=title, open=True)
            self._tree_keys[parent] = (manual, "")
            for topic in manual_topics:
                item = self.tree.insert(parent, "end", text=topic.title)
                self._tree_keys[item] = topic.key
                for sub_title, sub_anchor in topic.subsections:
                    sub = self.tree.insert(item, "end", text=sub_title)
                    self._tree_keys[sub] = (manual, sub_anchor)

    def _text(self, key: str) -> str:
        return text(key, self.language)

    def _manual_title(self, manual: str) -> str:
        return self._text(manual) if manual in dict(MANUALS) else manual

    # -------------------------------------------------------------- navigation
    def show(self, manual: str = DEFAULT_MANUAL, anchor: str = "", record: bool = True) -> bool:
        """Show the topic holding ``anchor`` in ``manual``; return False if not found."""
        topic = find_topic(self.topics, manual, anchor)
        if topic is None:
            return False
        if record:
            del self.history[self.position + 1 :]
            self.history.append((manual, anchor))
            self.position = len(self.history) - 1
        if topic is not self.current:
            self._render(topic)
        target = f"anchor-{anchor}" if anchor and anchor != topic.anchor else "1.0"
        try:
            self.text.yview(target)
        except tk.TclError:
            self.text.yview("1.0")
        self._update_buttons()
        self.window.deiconify()
        self.window.lift()
        return True

    def go_back(self) -> None:
        if self.position > 0:
            self.position -= 1
            self.show(*self.history[self.position], record=False)

    def go_forward(self) -> None:
        if self.position < len(self.history) - 1:
            self.position += 1
            self.show(*self.history[self.position], record=False)

    def _update_buttons(self) -> None:
        self.back_button.configure(state="normal" if self.position > 0 else "disabled")
        self.forward_button.configure(state="normal" if self.position < len(self.history) - 1 else "disabled")

    def _on_tree_select(self, _event: object = None) -> None:
        selection = self.tree.selection()
        if selection and selection[0] in self._tree_keys:
            manual, anchor = self._tree_keys[selection[0]]
            self.show(manual, anchor)

    def _on_search(self) -> None:
        query = self.search_var.get().strip()
        if not query:
            self.result_label.configure(text="")
            self._fill_tree()
            return
        results = search(self.topics, query)
        self.result_label.configure(
            text=self._text("results").format(count=len(results)) if results else self._text("no_results")
        )
        self._fill_tree(results)
        if results:
            self.show(*results[0].key)
            self._highlight(query)

    def _on_link_click(self, target: str, _event: tk.Event) -> None:
        self._follow_link(target)

    def _follow_link(self, target: str) -> None:
        resolved = resolve_link(target, self.current.manual if self.current else DEFAULT_MANUAL)
        if resolved is None:
            return
        kind, value, anchor = resolved
        if kind == "topic":
            if not self.show(value, anchor):
                self.show(value)
        elif kind == "external":
            webbrowser.open(value)
        else:
            folder = self.current.folder if self.current else docs_dir()
            path = (folder / value).resolve()
            if path.exists():
                webbrowser.open(path.as_uri())

    # --------------------------------------------------------------- rendering
    def _render(self, topic: Topic) -> None:
        self.current = topic
        self._images.clear()
        self._link_targets.clear()
        t = self.text
        t.configure(state="normal")
        t.delete("1.0", "end")
        for mark in [m for m in t.mark_names() if m.startswith("anchor-")]:
            t.mark_unset(mark)
        t.insert("end", f"{self._manual_title(topic.manual)}\n", "muted")
        t.insert("end", topic.title + "\n", "h1")
        for block in parse_blocks(topic.markdown):
            self._render_block(block)
        t.configure(state="disabled")

    def _render_block(self, block: Block) -> None:
        t = self.text
        if block.kind == "heading":
            level = "h2" if block.level <= 2 else "h3"
            mark = f"anchor-{block.anchor or slugify(block.text)}"
            t.mark_set(mark, "end-1c")
            t.mark_gravity(mark, "left")
            self._insert_inline(block.text, (level,))
            t.insert("end", "\n", level)
        elif block.kind == "paragraph":
            self._insert_inline(block.text, ())
            t.insert("end", "\n\n")
        elif block.kind == "list":
            for number, item in enumerate(block.items, start=1):
                bullet = f"{number}. " if block.ordered else "•  "
                first, *rest = item.split("\n")
                t.insert("end", bullet, ("list",))
                self._insert_inline(first, ("list",))
                t.insert("end", "\n", ("list",))
                for line in rest:
                    t.insert("end", "      ", ("list",))
                    self._insert_inline(line, ("list",))
                    t.insert("end", "\n", ("list",))
            t.insert("end", "\n")
        elif block.kind == "code":
            t.insert("end", block.text + "\n", ("codeblock",))
            t.insert("end", "\n")
        elif block.kind == "table":
            self._render_table(block.rows)
        elif block.kind == "image":
            self._render_image(block.text, block.items[0] if block.items else "")
        elif block.kind == "rule":
            t.insert("end", "-" * 60 + "\n\n", ("rule",))

    def _insert_inline(self, text: str, tags: tuple[str, ...]) -> None:
        for style, value, link in parse_inline(text):
            if style == "link":
                tag = f"link-{len(self._link_targets)}"
                self._link_targets[tag] = link
                self.text.tag_bind(tag, "<Button-1>", partial(self._on_link_click, link))
                self.text.insert("end", value, (*tags, "link", tag))
            elif style == "plain":
                self.text.insert("end", value, tags)
            else:
                self.text.insert("end", value, (*tags, style))

    def _render_table(self, rows: list[list[str]]) -> None:
        """Render a table as one card per row, which reads well in any font.

        The first cell is the card title; the other cells follow, indented,
        each labelled with its column header when the table has more than two
        columns.
        """
        header, *body = rows
        for row in body:
            cells = row + [""] * (len(header) - len(row))
            self._insert_inline(cells[0], ("card_title",))
            self.text.insert("end", "\n", ("card_title",))
            for title, cell in zip(header[1:], cells[1:], strict=False):
                if not cell:
                    continue
                if len(header) > 2:
                    self.text.insert("end", f"{self._plain(title)}: ", ("card", "muted"))
                self._insert_inline(cell, ("card",))
                self.text.insert("end", "\n", ("card",))
            self.text.insert("end", "\n", ("card_gap",))
        self.text.insert("end", "\n")

    @staticmethod
    def _plain(cell: str) -> str:
        return "".join(value for _style, value, _link in parse_inline(cell))

    def _render_image(self, source: str, alt: str) -> None:
        folder = self.current.folder if self.current else docs_dir()
        path = (folder / source).resolve()
        try:
            full = tk.PhotoImage(master=self.window, file=str(path))
        except (tk.TclError, OSError):
            self.text.insert("end", f"[{alt or source}]\n\n", ("muted",))
            return
        zoom, subsample = image_scale(full.width(), IMAGE_MAX_WIDTH)
        image = full.zoom(zoom, zoom).subsample(subsample, subsample) if subsample > 1 else full
        self._images.append(image)
        label = tk.Label(self.text, image=image, borderwidth=0, highlightthickness=0, background=self.colors["bg"])
        if image is not full:  # a smaller copy: a click shows the picture at full size
            self._images.append(full)
            label.configure(cursor="hand2")
            label.bind("<Button-1>", lambda _event: self._show_full_image(full, alt or source))
        self.text.window_create("end", window=label)
        self.text.insert("end", "\n")
        if alt:
            self.text.insert("end", alt + "\n", ("muted",))
        self.text.insert("end", "\n")

    def _show_full_image(self, image: tk.PhotoImage, title: str) -> None:
        viewer = tk.Toplevel(self.window)
        viewer.title(title)
        viewer.transient(self.window)
        label = tk.Label(viewer, image=image, borderwidth=0, cursor="hand2")
        label.pack()
        for widget in (viewer, label):
            widget.bind("<Escape>", lambda _event: viewer.destroy())
            widget.bind("<Button-1>", lambda _event: viewer.destroy())
        viewer.focus_set()

    def _highlight(self, query: str) -> None:
        t = self.text
        t.tag_configure("match", background=theme.palette().highlight, foreground=theme.palette().highlight_text)
        t.tag_remove("match", "1.0", "end")
        for word in query.split():
            start = "1.0"
            while True:
                start = t.search(word, start, nocase=True, stopindex="end")
                if not start:
                    break
                end = f"{start}+{len(word)}c"
                t.tag_add("match", start, end)
                start = end
        first = t.tag_nextrange("match", "1.0")
        if first:
            t.see(first[0])

    def _show_missing(self) -> None:
        self.text.configure(state="normal")
        self.text.insert("end", self._text("missing") + "\n\n", ("h2",))
        self.text.insert("end", f"Expected the files {', '.join(name for name, _ in MANUALS)} in:\n{docs_dir()}\n")
        self.text.configure(state="disabled")

    def search_snippets(self, query: str) -> list[str]:
        """Return result excerpts for ``query`` (used by tests and tooltips)."""
        return [snippet(topic, query) for topic in search(self.topics, query)]


_open_windows: dict[int, HelpWindow] = {}


def open_help(parent: tk.Misc, manual: str = DEFAULT_MANUAL, anchor: str = "") -> HelpWindow:
    """Open the manual at a topic, reusing the help window if it is already open."""
    key = id(parent.tk)  # one help window per Tk application
    window = _open_windows.get(key)
    try:
        alive = window is not None and bool(window.window.winfo_exists())
    except tk.TclError:
        alive = False
    if window is None or not alive:
        window = HelpWindow(parent)
        _open_windows[key] = window
    if window.topics and not window.show(manual, anchor):
        window.show(manual)
    return window
