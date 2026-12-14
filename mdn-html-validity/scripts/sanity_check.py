#!/usr/bin/env python3
"""Static MDN HTML, CSS, ARIA, and Baseline sanity checker.

Zero-dependency Python 3 checker designed to work cleanly alongside:
- modern-web-guidance (respects modern HTML/CSS attributes & Baseline policy)
- htmx-v4 / htmx (supports HTML fragments, <hx-partial>, hx-*, :inherited, :append)
- classless-css (no CSS methodology opinions)
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from dataclasses import dataclass, asdict
from html.parser import HTMLParser


# Complete standard HTML5 elements (MDN HTML Elements Reference)
STANDARD_HTML_ELEMENTS = {
    "a", "abbr", "address", "area", "article", "aside", "audio",
    "b", "base", "bdi", "bdo", "blockquote", "body", "br", "button",
    "canvas", "caption", "cite", "code", "col", "colgroup",
    "data", "datalist", "dd", "del", "details", "dfn", "dialog", "div", "dl", "dt",
    "em", "embed",
    "fencedframe", "fieldset", "figcaption", "figure", "footer", "form",
    "h1", "h2", "h3", "h4", "h5", "h6", "head", "header", "hgroup", "hr", "html",
    "i", "iframe", "img", "input", "ins",
    "kbd",
    "label", "legend", "li", "link",
    "main", "map", "mark", "math", "menu", "meta", "meter",
    "nav", "noscript",
    "object", "ol", "optgroup", "option", "output",
    "p", "picture", "portal", "pre", "progress",
    "q",
    "rp", "rt", "ruby",
    "s", "samp", "script", "search", "section", "select", "selectedcontent",
    "slot", "small", "source", "span", "strong", "style", "sub", "summary", "sup", "svg",
    "table", "tbody", "td", "template", "textarea", "tfoot", "th", "thead", "time", "title", "tr", "track",
    "u", "ul",
    "var", "video",
    "wbr",
}

OBSOLETE_HTML_ELEMENTS = {
    "acronym", "applet", "basefont", "bgsound", "big", "blink", "center",
    "dir", "font", "frame", "frameset", "isindex", "keygen", "listing",
    "marquee", "menuitem", "multicol", "nextid", "nobr", "noembed",
    "noframes", "param", "plaintext", "rb", "rtc", "spacer", "strike",
    "tt", "xmp",
}

VOID_ELEMENTS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}

OPTIONAL_END_TAGS = {
    "html", "head", "body", "p", "dt", "dd", "li", "option",
    "thead", "tbody", "tfoot", "tr", "td", "th", "colgroup", "rt", "rp",
}

OBSOLETE_ATTRS_GLOBAL = {
    "align", "alink", "background", "bgcolor", "border", "cellpadding",
    "cellspacing", "frameborder", "hspace", "marginheight", "marginwidth",
    "scrolling", "valign", "vlink", "vspace",
}

BLOCK_ELEMENTS_BREAKING_P = {
    "address", "article", "aside", "blockquote", "details", "dialog", "dd",
    "div", "dl", "dt", "fieldset", "figcaption", "figure", "footer", "form",
    "h1", "h2", "h3", "h4", "h5", "h6", "header", "hgroup", "hr", "li",
    "main", "menu", "nav", "ol", "p", "pre", "search", "section", "table", "ul",
}

INTERACTIVE_ELEMENTS = {"a", "button", "input", "select", "textarea", "summary"}

# Valid concrete WAI-ARIA 1.2 / 1.3 roles (MDN ARIA Roles Reference)
VALID_ARIA_ROLES = {
    # Landmarks
    "banner", "complementary", "contentinfo", "form", "main", "navigation", "region", "search",
    # Widget roles
    "button", "checkbox", "combobox", "gridcell", "link", "listbox", "menu", "menubar",
    "menuitem", "menuitemcheckbox", "menuitemradio", "option", "progressbar", "radio",
    "radiogroup", "scrollbar", "searchbox", "slider", "spinbutton", "switch", "tab",
    "tablist", "tabpanel", "textbox", "tree", "treegrid", "treeitem",
    # Document structure
    "application", "article", "blockquote", "caption", "cell", "code", "columnheader",
    "comment", "definition", "deletion", "directory", "document", "emphasis", "feed",
    "figure", "generic", "group", "heading", "img", "insertion", "list", "listitem",
    "mark", "math", "meter", "none", "note", "paragraph", "presentation", "row",
    "rowgroup", "rowheader", "separator", "strong", "subscript", "suggestion",
    "superscript", "table", "term", "time", "toolbar", "tooltip",
    # Live regions & windows
    "alert", "alertdialog", "dialog", "log", "marquee", "status", "timer",
    # Graphics / DPUB common roles
    "graphics-document", "graphics-object", "graphics-symbol",
}

ABSTRACT_ARIA_ROLES = {
    "command", "composite", "input", "landmark", "range", "roletype",
    "section", "sectionhead", "select", "structure", "widget", "window",
}

# Native elements where repeating the implicit role adds noise (excludes ul/ol role="list" due to Safari quirk)
REDUNDANT_IMPLICIT_ROLES = {
    "button": "button",
    "main": "main",
    "nav": "navigation",
    "aside": "complementary",
    "form": "form",
    "article": "article",
    "table": "table",
    "search": "search",
}

FRAGMENT_WRAPPERS = {"hx-partial", "template"}

NON_LABELLED_INPUT_TYPES = {"hidden", "submit", "reset", "button", "image"}

CSS_BASELINE_PATTERNS = [
    (re.compile(r"\b(?:anchor-name|position-anchor)\s*:|anchor\s*\("), "CSS Anchor Positioning", "Limited availability — verify fallback/progressive enhancement"),
    (re.compile(r"\b(?:animation-timeline|scroll-timeline|view-timeline)\s*:"), "CSS Scroll-Driven Animations", "Limited availability — ensure content works without animation"),
    (re.compile(r"@view-transition\b|\bview-transition-name\s*:"), "CSS View Transitions", "Newly/Limited availability — treat as progressive enhancement"),
    (re.compile(r"\bfield-sizing\s*:"), "CSS field-sizing", "Limited availability — provide sensible default width/rows"),
    (re.compile(r"\bappearance\s*:\s*base-select\b|::picker\s*\("), "Customizable <select>", "Limited availability — ensure native select remains usable"),
    (re.compile(r"\binterpolate-size\s*:|\bcalc-size\s*\("), "CSS interpolate-size / calc-size()", "Limited availability — verify graceful fallback"),
    (re.compile(r"@starting-style\b|\btransition-behavior\s*:\s*allow-discrete\b"), "CSS @starting-style / allow-discrete", "Newly/Limited availability — progressive enhancement for entry/exit animations"),
    (re.compile(r"\btext-wrap\s*:\s*pretty\b"), "CSS text-wrap: pretty", "Limited availability — safe progressive enhancement"),
    (re.compile(r"\bscrollbar-(?:color|width)\s*:"), "CSS scrollbar-color / scrollbar-width", "Baseline Newly Available — safe progressive enhancement"),
]

CSS_DEPRECATED_PATTERNS = [
    (re.compile(r"(?<![-\w])clip\s*:"), "Deprecated CSS property 'clip'; use 'clip-path' instead."),
    (re.compile(r"(?<![-\w])word-wrap\s*:"), "Legacy CSS alias 'word-wrap'; prefer standard 'overflow-wrap'."),
]

TEMPLATE_EXPR_RE = re.compile(r"(\{\{|\$\{|<%|\{%)")


@dataclass
class Finding:
    file: str
    line: int
    severity: str  # ERROR, WARN, INFO
    category: str  # html, a11y, css, baseline
    message: str


def is_dynamic_value(val: str | None) -> bool:
    return bool(val and TEMPLATE_EXPR_RE.search(val))


def is_htmx_attr(attr_name: str) -> bool:
    return attr_name.startswith(("hx-", "data-hx-"))


def check_css(content: str, filepath: str, base_line: int = 1) -> list[Finding]:
    findings: list[Finding] = []
    lines = content.splitlines()

    # Check unclosed comments and strip comments preserving newlines
    cleaned_chars: list[str] = []
    i = 0
    n = len(content)
    in_comment = False
    comment_start_line = base_line
    cur_line = base_line
    while i < n:
        ch = content[i]
        nxt = content[i + 1] if i + 1 < n else ""
        if not in_comment and ch == "/" and nxt == "*":
            in_comment = True
            comment_start_line = cur_line
            cleaned_chars.extend([" ", " "])
            i += 2
            continue
        if in_comment and ch == "*" and nxt == "/":
            in_comment = False
            cleaned_chars.extend([" ", " "])
            i += 2
            continue
        if ch == "\n":
            cur_line += 1
            cleaned_chars.append("\n")
        else:
            cleaned_chars.append(" " if in_comment else ch)
        i += 1

    if in_comment:
        findings.append(Finding(filepath, comment_start_line, "ERROR", "css", "Unclosed CSS block comment '/*'."))

    cleaned = "".join(cleaned_chars)

    # Check balanced braces (outside quotes)
    brace_stack: list[int] = []
    in_str: str | None = None
    cur_line = base_line
    i = 0
    while i < len(cleaned):
        ch = cleaned[i]
        if ch == "\n":
            cur_line += 1
        if in_str:
            if ch == "\\" and i + 1 < len(cleaned):
                i += 2
                continue
            if ch == in_str:
                in_str = None
        else:
            if ch in ("'", '"'):
                in_str = ch
            elif ch == "{":
                brace_stack.append(cur_line)
            elif ch == "}":
                if not brace_stack:
                    findings.append(Finding(filepath, cur_line, "ERROR", "css", "Unexpected closing '}' in CSS."))
                else:
                    brace_stack.pop()
        i += 1
    for open_line in brace_stack:
        findings.append(Finding(filepath, open_line, "ERROR", "css", "Unclosed '{' block in CSS."))

    # Check deprecated properties and Baseline features line-by-line
    seen_baseline: set[str] = set()
    cleaned_lines = cleaned.splitlines()
    for offset, line in enumerate(cleaned_lines):
        lineno = base_line + offset
        for pat, msg in CSS_DEPRECATED_PATTERNS:
            if pat.search(line):
                findings.append(Finding(filepath, lineno, "WARN", "css", msg))
        for pat, feat, note in CSS_BASELINE_PATTERNS:
            if feat not in seen_baseline and pat.search(line):
                seen_baseline.add(feat)
                findings.append(Finding(filepath, lineno, "INFO", "baseline", f"{feat}: {note}."))

    # Check outline: none / 0 without visible focus indicator in same rule block
    for m in re.finditer(r"([^{}]+)\{([^{}]+)\}", cleaned):
        selector = m.group(1)
        body = m.group(2)
        if re.search(r"\boutline\s*:\s*(?:none|0(?:px)?)\s*(?:!important)?\s*(?:;|$)", body):
            has_focus_replacement = bool(
                re.search(r"\b(?:box-shadow|border|background|outline-color|outline-offset)\s*:", body)
                or ":focus:not(:focus-visible)" in selector
            )
            if not has_focus_replacement:
                lineno = base_line + cleaned[: m.start()].count("\n")
                findings.append(
                    Finding(
                        filepath,
                        lineno,
                        "WARN",
                        "a11y",
                        "CSS removes focus outline ('outline: none/0') without a visible replacement; preserve ':focus-visible' styling.",
                    )
                )

    return findings


class MDNHTMLSanityParser(HTMLParser):
    def __init__(self, filepath: str, is_full_doc: bool) -> None:
        super().__init__(convert_charrefs=True)
        self.filepath = filepath
        self.is_full_doc = is_full_doc
        self.findings: list[Finding] = []
        self.stack: list[dict] = []
        self.foreign_depth = 0  # inside <svg> or <math>
        self.in_style = False
        self.style_start_line = 1
        self.style_chunks: list[str] = []
        self.in_script = False

        # Document-level tracking
        self.has_doctype = False
        self.has_html = False
        self.html_has_lang = False
        self.has_charset = False
        self.has_viewport = False
        self.has_title = False
        self.visible_main_count = 0

        # ID & reference tracking
        self.ids: dict[str, int] = {}
        self.label_fors: set[str] = set()
        self.idrefs: list[tuple[int, str, str]] = []  # (line, attr, idref)
        self.form_controls: list[dict] = []

        # Heading hierarchy
        self.last_heading_level = 0
        self.seen_baseline: set[str] = set()

    def _add(self, line: int, severity: str, category: str, message: str) -> None:
        self.findings.append(Finding(self.filepath, line, severity, category, message))

    def _add_baseline_once(self, line: int, key: str, message: str) -> None:
        if key not in self.seen_baseline:
            self.seen_baseline.add(key)
            self._add(line, "INFO", "baseline", message)

    def _ancestor_tags(self) -> list[str]:
        return [entry["tag"] for entry in self.stack]

    def _parent_tag(self) -> str | None:
        return self.stack[-1]["tag"] if self.stack else None

    def _in_template_or_partial(self) -> bool:
        return any(e["tag"] in FRAGMENT_WRAPPERS for e in self.stack)

    def handle_decl(self, decl: str) -> None:
        if decl.strip().lower().startswith("doctype html"):
            self.has_doctype = True

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._handle_start(tag.lower(), attrs, self_closing=False)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._handle_start(tag.lower(), attrs, self_closing=True)

    def _handle_start(self, tag: str, attrs: list[tuple[str, str | None]], self_closing: bool) -> None:
        line, _ = self.getpos()
        attr_map: dict[str, str | None] = {}
        for k, v in attrs:
            kl = k.lower()
            if kl in attr_map:
                self._add(line, "ERROR", "html", f"Duplicate attribute '{kl}' on <{tag}>.")
            attr_map[kl] = v

        # Handle foreign subtrees (<svg>, <math>)
        if self.foreign_depth > 0:
            if tag == "title" and self.stack:
                for entry in reversed(self.stack):
                    if entry["tag"] in ("button", "a"):
                        entry["has_accessible_child"] = True
                        break
            if not self_closing:
                self.foreign_depth += 1
            return

        if tag in ("svg", "math"):
            if tag == "svg" and (attr_map.get("aria-label") or attr_map.get("aria-labelledby")):
                for entry in reversed(self.stack):
                    if entry["tag"] in ("button", "a"):
                        entry["has_accessible_child"] = True
                        break
            if not self_closing:
                self.foreign_depth = 1
            return

        if tag == "style":
            self.in_style = True
            self.style_start_line = line
            self.style_chunks = []
        elif tag == "script":
            self.in_script = True

        # Element name validity (allow standard HTML5 + custom elements with '-')
        if tag in OBSOLETE_HTML_ELEMENTS:
            self._add(line, "ERROR", "html", f"Obsolete HTML element <{tag}> (deprecated per MDN).")
        elif tag not in STANDARD_HTML_ELEMENTS and "-" not in tag:
            self._add(line, "ERROR", "html", f"Unknown HTML element <{tag}> (not in MDN HTML reference and not a custom element).")

        # Document metadata tracking
        if tag == "html":
            self.has_html = True
            if attr_map.get("lang"):
                self.html_has_lang = True
        elif tag == "meta":
            if "charset" in attr_map:
                self.has_charset = True
            if (attr_map.get("name") or "").lower() == "viewport":
                self.has_viewport = True
                content = (attr_map.get("content") or "").lower()
                if re.search(r"user-scalable\s*=\s*(?:no|0)|maximum-scale\s*=\s*1(?:\.0)?(?:\D|$)", content):
                    self._add(line, "ERROR", "a11y", "Viewport meta disables pinch-to-zoom ('user-scalable=no' or 'maximum-scale=1').")
        elif tag == "title" and self._parent_tag() == "head":
            self.has_title = True
        elif tag == "main" and "hidden" not in attr_map:
            self.visible_main_count += 1

        # Obsolete attributes
        for ak, av in attr_map.items():
            if is_htmx_attr(ak):
                continue
            if ak in OBSOLETE_ATTRS_GLOBAL:
                self._add(line, "ERROR", "html", f"Obsolete presentational attribute '{ak}' on <{tag}>; use CSS instead.")
            if ak == "language" and tag == "script":
                self._add(line, "WARN", "html", "Obsolete 'language' attribute on <script>.")
            if ak == "summary" and tag == "table":
                self._add(line, "WARN", "html", "Obsolete 'summary' attribute on <table>; use <caption> instead.")

        # HTML Baseline compatibility checks (INFO only — never blocks modern-web-guidance)
        if tag == "dialog" and "closedby" in attr_map:
            self._add_baseline_once(line, "closedby", "HTML <dialog closedby>: Limited availability — verify fallback if supporting older browsers.")
        if "command" in attr_map or "commandfor" in attr_map:
            self._add_baseline_once(line, "invoker-commands", "HTML Invoker Commands (command/commandfor): Limited availability — verify fallback per modern-web-guidance.")
        if "interestfor" in attr_map:
            self._add_baseline_once(line, "interestfor", "HTML interestfor attribute: Limited availability — verify fallback.")
        if (attr_map.get("popover") or "").lower() == "hint":
            self._add_baseline_once(line, "popover-hint", 'HTML popover="hint": Limited availability — verify fallback.')
        if "shadowrootmode" in attr_map:
            self._add_baseline_once(line, "shadowrootmode", "Declarative Shadow DOM (shadowrootmode): Baseline Newly Available.")

        # Duplicate ID check (ignore template expressions and <template> contents)
        el_id = attr_map.get("id")
        if el_id is not None:
            if el_id.strip() == "":
                self._add(line, "ERROR", "html", f"Empty 'id' attribute on <{tag}>.")
            elif not is_dynamic_value(el_id) and "template" not in self._ancestor_tags():
                if el_id in self.ids:
                    self._add(line, "ERROR", "html", f"Duplicate id='{el_id}' (first seen on line {self.ids[el_id]}).")
                else:
                    self.ids[el_id] = line

        # Label & ARIA IDREF tracking
        if tag == "label" and attr_map.get("for") and not is_dynamic_value(attr_map["for"]):
            self.label_fors.add(attr_map["for"])
            self.idrefs.append((line, "for", attr_map["for"]))
        for ref_attr in ("aria-labelledby", "aria-describedby", "aria-controls"):
            val = attr_map.get(ref_attr)
            if val and not is_dynamic_value(val):
                for tok in val.split():
                    self.idrefs.append((line, ref_attr, tok))

        # Content-model & permitted-parent checks
        ancestors = self._ancestor_tags()
        parent = self._parent_tag()
        parent_is_fragment_root = parent is None or parent in FRAGMENT_WRAPPERS

        if tag in BLOCK_ELEMENTS_BREAKING_P and "p" in ancestors:
            self._add(line, "ERROR", "html", f"Block element <{tag}> cannot be nested inside <p> (browsers auto-close <p>).")
        if tag == "form" and "form" in ancestors:
            self._add(line, "ERROR", "html", "Nested <form> inside <form> is invalid HTML.")
        if tag in INTERACTIVE_ELEMENTS:
            if "a" in ancestors:
                self._add(line, "ERROR", "html", f"Interactive element <{tag}> cannot be nested inside <a>.")
            if "button" in ancestors:
                self._add(line, "ERROR", "html", f"Interactive element <{tag}> cannot be nested inside <button>.")
        if tag == "main" and any(a in ("article", "aside", "footer", "header", "nav") for a in ancestors):
            self._add(line, "ERROR", "html", "<main> must not be a descendant of <article>, <aside>, <footer>, <header>, or <nav>.")

        if not parent_is_fragment_root:
            if tag == "li" and parent not in ("ul", "ol", "menu"):
                self._add(line, "ERROR", "html", f"<li> must be a direct child of <ul>, <ol>, or <menu> (found inside <{parent}>).")
            elif tag == "tr" and parent not in ("table", "thead", "tbody", "tfoot"):
                self._add(line, "ERROR", "html", f"<tr> must be inside <table>, <thead>, <tbody>, or <tfoot> (found inside <{parent}>).")
            elif tag in ("thead", "tbody", "tfoot", "caption", "colgroup") and parent != "table":
                self._add(line, "ERROR", "html", f"<{tag}> must be a direct child of <table> (found inside <{parent}>).")
            elif tag in ("td", "th") and parent != "tr":
                self._add(line, "ERROR", "html", f"<{tag}> must be a direct child of <tr> (found inside <{parent}>).")
            elif tag in ("dt", "dd") and parent not in ("dl", "div"):
                self._add(line, "ERROR", "html", f"<{tag}> must be inside <dl> (or <div> within <dl>), found inside <{parent}>.")
            elif tag == "figcaption" and parent != "figure":
                self._add(line, "ERROR", "html", f"<figcaption> must be a direct child of <figure> (found inside <{parent}>).")
            elif tag == "legend" and parent != "fieldset":
                self._add(line, "ERROR", "html", f"<legend> must be a direct child of <fieldset> (found inside <{parent}>).")
            elif tag == "summary" and parent != "details":
                self._add(line, "ERROR", "html", f"<summary> must be a direct child of <details> (found inside <{parent}>).")

        # HTMX + HTML button-in-form gotcha
        if tag == "button" and "form" in ancestors and "type" not in attr_map:
            has_non_submit_action = any(
                k.startswith(("hx-get", "hx-delete", "hx-put", "hx-patch", "hx-on:click")) or k == "onclick"
                for k in attr_map
            )
            if has_non_submit_action:
                self._add(
                    line,
                    "WARN",
                    "html",
                    '<button> inside <form> defaults to type="submit"; add type="button" so HTMX/click actions do not also submit the form.',
                )

        # Anchor without href
        if tag == "a" and "href" not in attr_map and "id" not in attr_map and "role" not in attr_map:
            if any(is_htmx_attr(k) or k == "onclick" for k in attr_map):
                self._add(line, "WARN", "a11y", "<a> without 'href' is not keyboard-focusable; use <button type=\"button\"> for actions or add href.")

        # ARIA role checks
        role_val = attr_map.get("role")
        if role_val and not is_dynamic_value(role_val):
            for role in role_val.split():
                if role in ABSTRACT_ARIA_ROLES:
                    self._add(line, "ERROR", "a11y", f'Abstract ARIA role "{role}" must not be used directly on <{tag}>.')
                elif role not in VALID_ARIA_ROLES:
                    self._add(line, "ERROR", "a11y", f'Invalid ARIA role "{role}" on <{tag}> (not in MDN WAI-ARIA roles reference).')
                elif REDUNDANT_IMPLICIT_ROLES.get(tag) == role:
                    self._add(line, "WARN", "a11y", f'Redundant role="{role}" on native <{tag}> element.')

        # Non-semantic clickable elements
        if tag in ("div", "span"):
            has_click = "onclick" in attr_map or any(
                k.startswith(("hx-get", "hx-post", "hx-put", "hx-patch", "hx-delete", "hx-on:click"))
                for k in attr_map
            )
            # Only flag if triggered by default click (skip non-click hx-trigger like load/every/revealed/intersect/custom)
            hx_trig = (attr_map.get("hx-trigger") or "").strip().lower()
            is_non_click_trigger = bool(hx_trig) and not re.search(r"\bclick\b", hx_trig)
            if has_click and not is_non_click_trigger and "role" not in attr_map:
                self._add(line, "WARN", "a11y", f"Interactive <{tag}> without ARIA role/keyboard support; prefer native <button> or <a>.")

        # Positive tabindex
        tabindex = attr_map.get("tabindex")
        if tabindex and not is_dynamic_value(tabindex):
            try:
                if int(tabindex) > 0:
                    self._add(line, "WARN", "a11y", f'Positive tabindex="{tabindex}" disrupts natural keyboard focus order; use "0" or "-1".')
            except ValueError:
                self._add(line, "ERROR", "html", f'Invalid non-integer tabindex="{tabindex}" on <{tag}>.')

        # aria-hidden="true" on focusable element
        if (attr_map.get("aria-hidden") or "").lower() == "true":
            focusable = (
                (tag == "a" and "href" in attr_map)
                or tag in ("button", "select", "textarea")
                or (tag == "input" and (attr_map.get("type") or "text").lower() != "hidden")
                or (tabindex is not None and tabindex not in ("-1",))
            )
            if focusable and "disabled" not in attr_map and "inert" not in attr_map:
                self._add(line, "ERROR", "a11y", f'aria-hidden="true" on focusable <{tag}> hides it from screen readers while keeping it tabbable.')

        # Images & iframes
        if tag == "img":
            if "alt" not in attr_map and (attr_map.get("role") not in ("presentation", "none")) and attr_map.get("aria-hidden") != "true":
                self._add(line, "ERROR", "a11y", '<img> missing required "alt" attribute (use alt="" for decorative images).')
            elif attr_map.get("alt"):
                for entry in reversed(self.stack):
                    if entry["tag"] in ("button", "a"):
                        entry["has_accessible_child"] = True
                        break
        elif tag == "iframe" and not (attr_map.get("title") or attr_map.get("aria-label") or attr_map.get("aria-labelledby")):
            self._add(line, "WARN", "a11y", '<iframe> missing accessible "title" attribute.')

        # Form control labeling check (deferred to close/finalize so <label for> later in file works)
        if tag in ("input", "select", "textarea"):
            input_type = (attr_map.get("type") or "text").lower()
            if tag != "input" or input_type not in NON_LABELLED_INPUT_TYPES:
                self.form_controls.append(
                    {
                        "line": line,
                        "tag": tag,
                        "id": attr_map.get("id"),
                        "in_label": "label" in ancestors,
                        "has_aria_name": bool(
                            attr_map.get("aria-label")
                            or attr_map.get("aria-labelledby")
                            or attr_map.get("title")
                        ),
                    }
                )

        # Heading hierarchy
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            level = int(tag[1])
            if self.last_heading_level and level > self.last_heading_level + 1:
                self._add(line, "WARN", "a11y", f"Skipped heading level: <{tag}> follows <h{self.last_heading_level}>.")
            self.last_heading_level = level

        if not self_closing and tag not in VOID_ELEMENTS:
            self.stack.append(
                {
                    "tag": tag,
                    "line": line,
                    "attrs": attr_map,
                    "text": [],
                    "has_accessible_child": False,
                }
            )

    def handle_data(self, data: str) -> None:
        if self.in_style:
            self.style_chunks.append(data)
            return
        if self.in_script or self.foreign_depth > 0:
            return
        stripped = data.strip()
        if stripped:
            for entry in self.stack:
                if entry["tag"] in ("button", "a", "h1", "h2", "h3", "h4", "h5", "h6"):
                    entry["text"].append(stripped)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        line, _ = self.getpos()

        if self.foreign_depth > 0:
            self.foreign_depth -= 1
            return

        if tag == "style" and self.in_style:
            self.in_style = False
            css_text = "".join(self.style_chunks)
            self.findings.extend(check_css(css_text, self.filepath, base_line=self.style_start_line))
        elif tag == "script":
            self.in_script = False

        if tag in VOID_ELEMENTS:
            self._add(line, "WARN", "html", f"Void element <{tag}> should not have a closing </{tag}> tag.")
            return

        # Find matching open tag on stack
        match_idx = None
        for idx in range(len(self.stack) - 1, -1, -1):
            if self.stack[idx]["tag"] == tag:
                match_idx = idx
                break

        if match_idx is None:
            self._add(line, "ERROR", "html", f"Stray closing tag </{tag}> with no matching opening tag.")
            return

        # Pop intermediate elements; flag non-optional unclosed tags
        while len(self.stack) - 1 > match_idx:
            unclosed = self.stack.pop()
            if unclosed["tag"] not in OPTIONAL_END_TAGS:
                self._add(unclosed["line"], "ERROR", "html", f"Unclosed <{unclosed['tag']}> before </{tag}> on line {line}.")

        closed = self.stack.pop()
        self._check_closed_element(closed)

    def _check_closed_element(self, entry: dict) -> None:
        tag = entry["tag"]
        attrs = entry["attrs"]
        line = entry["line"]
        has_text = bool("".join(entry["text"]).strip())

        if tag in ("h1", "h2", "h3", "h4", "h5", "h6") and not has_text and not attrs.get("aria-label") and not attrs.get("aria-labelledby"):
            self._add(line, "WARN", "a11y", f"Empty heading <{tag}> has no accessible text.")

        if tag == "button" or (tag == "a" and "href" in attrs):
            has_name = (
                has_text
                or entry["has_accessible_child"]
                or bool(attrs.get("aria-label") or attrs.get("aria-labelledby") or attrs.get("title"))
            )
            if not has_name:
                self._add(line, "WARN", "a11y", f"<{tag}> has no accessible name (add text, aria-label, or <img alt>).")

    def finalize(self) -> list[Finding]:
        for unclosed in self.stack:
            if unclosed["tag"] not in OPTIONAL_END_TAGS:
                self._add(unclosed["line"], "ERROR", "html", f"Unclosed <{unclosed['tag']}> element at end of file.")

        # Full-document checks (never emitted on HTMX / partial fragments)
        if self.is_full_doc:
            if self.has_html and not self.has_doctype:
                self._add(1, "ERROR", "html", "Full HTML document missing <!DOCTYPE html> declaration.")
            if self.has_html and not self.html_has_lang:
                self._add(1, "ERROR", "a11y", '<html> element missing "lang" attribute (e.g., <html lang="en">).')
            if not self.has_charset:
                self._add(1, "WARN", "html", 'Full HTML document missing <meta charset="utf-8">.')
            if not self.has_viewport:
                self._add(1, "WARN", "html", 'Full HTML document missing <meta name="viewport" content="width=device-width, initial-scale=1">.')
            if not self.has_title:
                self._add(1, "WARN", "a11y", "Full HTML document missing <title> inside <head>.")
            if self.visible_main_count > 1:
                self._add(1, "ERROR", "a11y", f"Document has {self.visible_main_count} visible <main> landmarks; at most one is permitted.")

            # Cross-check IDREFs inside full documents only
            for line, attr, ref_id in self.idrefs:
                if ref_id not in self.ids:
                    self._add(line, "WARN", "a11y", f'{attr}="{ref_id}" references an id not found in this document.')

        # Form controls without accessible label
        for ctrl in self.form_controls:
            has_for_label = bool(ctrl["id"] and ctrl["id"] in self.label_fors)
            if not (ctrl["in_label"] or has_for_label or ctrl["has_aria_name"]):
                self._add(
                    ctrl["line"],
                    "WARN",
                    "a11y",
                    f"<{ctrl['tag']}> has no associated <label>, aria-label, aria-labelledby, or title.",
                )

        self.findings.sort(key=lambda f: (f.line, f.severity))
        return self.findings


def check_html_file(path: pathlib.Path, force_fragment: bool) -> list[Finding]:
    text = path.read_text(encoding="utf-8", errors="replace")
    is_full_doc = (not force_fragment) and bool(re.search(r"<!doctype\s+html|<html[\s>]", text, re.I))
    parser = MDNHTMLSanityParser(str(path), is_full_doc=is_full_doc)
    parser.feed(text)
    parser.close()
    return parser.finalize()


def check_css_file(path: pathlib.Path) -> list[Finding]:
    text = path.read_text(encoding="utf-8", errors="replace")
    return check_css(text, str(path), base_line=1)


HTML_EXTS = {".html", ".htm", ".njk", ".jinja", ".jinja2", ".hbs", ".erb"}
CSS_EXTS = {".css"}
SKIP_DIRS = {".git", "node_modules", "dist", "build", ".next", ".venv", "__pycache__"}


def collect_files(targets: list[str]) -> list[pathlib.Path]:
    files: list[pathlib.Path] = []
    for raw in targets:
        p = pathlib.Path(raw)
        if not p.exists():
            print(f"Path not found: {raw}", file=sys.stderr)
            sys.exit(2)
        if p.is_file():
            files.append(p)
        else:
            for item in sorted(p.rglob("*")):
                if any(part in SKIP_DIRS for part in item.parts):
                    continue
                if item.is_file() and item.suffix.lower() in (HTML_EXTS | CSS_EXTS):
                    files.append(item)
    return files


def main() -> int:
    ap = argparse.ArgumentParser(description="Static MDN HTML, CSS, ARIA & Baseline sanity checker.")
    ap.add_argument("paths", nargs="+", help="Files or directories to check.")
    ap.add_argument("--fragment", action="store_true", help="Force HTML fragment mode (skip full-document checks).")
    ap.add_argument("--strict", action="store_true", help="Exit non-zero on WARN as well as ERROR.")
    ap.add_argument("--json", action="store_true", help="Output findings as JSON.")
    args = ap.parse_args()

    files = collect_files(args.paths)
    all_findings: list[Finding] = []
    for f in files:
        ext = f.suffix.lower()
        if ext in CSS_EXTS:
            all_findings.extend(check_css_file(f))
        elif ext in HTML_EXTS:
            all_findings.extend(check_html_file(f, force_fragment=args.fragment))

    if args.json:
        print(json.dumps([asdict(x) for x in all_findings], indent=2))
    else:
        for item in all_findings:
            print(f"{item.file}:{item.line}: [{item.severity}] ({item.category}) {item.message}")
        counts = {sev: sum(1 for x in all_findings if x.severity == sev) for sev in ("ERROR", "WARN", "INFO")}
        print(f"\nChecked {len(files)} file(s): {counts['ERROR']} error(s), {counts['WARN']} warning(s), {counts['INFO']} baseline info.")

    has_err = any(x.severity == "ERROR" for x in all_findings)
    has_warn = any(x.severity == "WARN" for x in all_findings)
    if has_err or (args.strict and has_warn):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
