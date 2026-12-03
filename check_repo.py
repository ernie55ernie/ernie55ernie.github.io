"""Check internal references, http:// loads and math in the HTML of a root-mounted Jekyll site."""

import argparse
from html.parser import HTMLParser
from pathlib import Path
import posixpath
import re
import sys
from urllib.parse import quote, unquote, urljoin, urlsplit


HTTP_SCHEMES = {"http", "https"}
HTML_SUFFIXES = {".html", ".htm"}
REFERENCES = {
    "a": ("href",),
    "area": ("href",),
    "audio": ("src",),
    "embed": ("src",),
    "iframe": ("src",),
    "image": ("href", "xlink:href"),
    "img": ("src",),
    "input": ("src",),
    "link": ("href",),
    "object": ("data",),
    "script": ("src",),
    "source": ("src",),
    "track": ("src",),
    "use": ("href", "xlink:href"),
    "video": ("src", "poster"),
}
# Browsers fetch the references above while loading a page, so on an https site an http://
# one is blocked, or upgraded to https://, which fails when the host has no valid certificate.
# Links (<a>, <area>, and <link> relations other than those below) are only fetched when followed.
NAVIGATION_TAGS = {"a", "area"}
LOADING_LINK_RELATIONS = {"stylesheet", "icon", "apple-touch-icon", "manifest", "preload", "modulepreload"}

# kramdown typesets the $$ math it parses when the site is built. Math it leaves as text, such as
# \[ … \] in a post or $$ in raw HTML, is typeset in the browser by KaTeX 0.17.0's auto-render,
# which skips the elements below. These are its delimiters, in its order of preference; they
# include AMS environments, which it typesets on their own.
MATH_DELIMITERS = {
    "$$": "$$",
    "\\(": "\\)",
    "\\begin{equation}": "\\end{equation}",
    "\\begin{align}": "\\end{align}",
    "\\begin{alignat}": "\\end{alignat}",
    "\\begin{gather}": "\\end{gather}",
    "\\begin{CD}": "\\end{CD}",
    "\\[": "\\]",
}
MATH_OPENING = re.compile("|".join(re.escape(left) for left in MATH_DELIMITERS))
NO_MATH_ELEMENTS = {"script", "noscript", "style", "textarea", "pre", "code", "option"}
VOID_ELEMENTS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
BLOCK_ELEMENTS = {
    "address", "article", "aside", "blockquote", "body", "caption", "dd", "details", "div", "dl", "dt",
    "figcaption", "figure", "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr", "html",
    "li", "main", "nav", "ol", "p", "pre", "section", "summary", "table", "tbody", "td", "tfoot", "th",
    "thead", "tr", "ul",
}
UNESCAPED = r"(?<!\\)(?:\\\\)*"  # an even run of backslashes, so the next character isn't escaped
SINGLE_DOLLAR_MATH = re.compile(r"(?<![\\$])\$(?!\$)[^$\n]{1,60}?(?<![\\$\s])\$(?![$\d])")
TEX_COMMENT = re.compile(UNESCAPED + "%")
TEX_LINE_END_BACKSLASH = re.compile(UNESCAPED + r"\\(?=\r?\n)")
TEX_DOLLAR = re.compile(UNESCAPED + r"\$")
KATEX_ERROR_COLOR = "#cc0000"
# The site's layout links its stylesheet, and loads KaTeX's stylesheet and auto-render only on the
# pages whose math needs them (see _includes/head.html).
SITE_STYLESHEET = "/css/main.css"
KATEX_STYLESHEET = "katex.min.css"


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.references = []
        self.http_loads = []  # (line, tag, attribute, URL) of what the page loads over http://
        self.anchors = set()
        self.base = None
        self.stylesheets = []  # the addresses of the stylesheets the page links

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        line = self.getpos()[0]
        if tag == "base" and self.base is None and values.get("href"):
            self.base = (line, values["href"])
        if values.get("id"):
            self.anchors.add(values["id"])
        if tag == "a" and values.get("name"):
            self.anchors.add(values["name"])
        if tag == "link" and "stylesheet" in (values.get("rel") or "").lower().split() and values.get("href"):
            self.stylesheets.append(values["href"].strip())
        for attribute in REFERENCES.get(tag, ()):
            value = values.get(attribute)
            if value and value.strip():
                self.references.append((line, attribute, value))
                if value.strip().lower().startswith("http://") and loads_with_page(tag, values):
                    self.http_loads.append((line, tag, attribute, value.strip()))


def loads_with_page(tag, values):
    """Whether the browser fetches the element's URL as part of the page, not when it's followed."""
    if tag in NAVIGATION_TAGS:
        return False
    if tag == "link":
        return bool(LOADING_LINK_RELATIONS & set((values.get("rel") or "").lower().split()))
    return True


def excerpt(text, limit=60):
    """Shorten text to one quoted line for a diagnostic."""
    text = " ".join(text.split())
    return repr(text if len(text) <= limit else text[: limit - 1] + "…")


def find_math_end(text, delimiter, index):
    """Find a closing delimiter the way auto-render does, skipping escapes and braced groups."""
    braces = 0
    while index < len(text):
        if braces <= 0 and text.startswith(delimiter, index):
            return index
        if text[index] == "\\":
            index += 1
        elif text[index] == "{":
            braces += 1
        elif text[index] == "}":
            braces -= 1
        index += 1
    return -1


def split_math(text):
    """Split one text node as auto-render does, into (left delimiter or None for prose, offset, piece).

    A formula's piece is the text between its delimiters, and its offset is where its left delimiter
    starts. Auto-render takes the earliest left delimiter, and stops at one that is never closed: the
    rest of the node stays text.
    """
    pieces, start = [], 0
    while opening := MATH_OPENING.search(text, start):
        right = MATH_DELIMITERS[opening.group()]
        closing = find_math_end(text, right, opening.end())
        if closing < 0:
            break
        if opening.start() > start:
            pieces.append((None, start, text[start:opening.start()]))
        pieces.append((opening.group(), opening.start(), text[opening.end():closing]))
        start = closing + len(right)
    if start < len(text):
        pieces.append((None, start, text[start:]))
    return pieces


class PageMath(HTMLParser):
    """Find math that won't render: KaTeX errors in the build, and text that auto-render can't typeset."""

    def __init__(self, auto_render):
        super().__init__()
        self.auto_render = auto_render  # whether auto-render typesets the page's text, or should
        self.built = []  # (line, TeX) of the formulas KaTeX typeset when the site was built
        self.as_text = []  # (line, formula) of the math left as text for auto-render
        self.issues = []
        self.open = []  # (tag, classes) of the open elements, innermost last
        self.formula = None  # the KaTeX output being read
        self.in_tex = False  # inside the annotation that holds its TeX
        self.text = []  # pieces of the current text node
        self.text_line = None
        self.flow = []  # the current block's inline content: text, "br" or a formula's (line, tex)

    def inside(self, tags):
        return any(tag in tags for tag, _ in self.open)

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        classes = set((values.get("class") or "").split())
        if self.formula is not None:
            color = f"{values.get('mathcolor') or ''} {values.get('style') or ''}".lower()
            if KATEX_ERROR_COLOR in color and not self.formula["errors"]:
                self.formula["errors"].append("KaTeX draws an unsupported command in red")
            if tag == "annotation" and values.get("encoding") == "application/x-tex":
                self.in_tex = True
        else:
            self.end_text()
            if tag in BLOCK_ELEMENTS:
                self.end_block()
            elif tag == "br":
                self.flow.append("br")
            if classes & {"katex", "katex-error"}:
                self.formula = {
                    "depth": len(self.open),
                    "line": self.getpos()[0],
                    "tex": [],
                    # A parse error replaces the formula with its TeX source.
                    "source": "katex-error" in classes,
                    "errors": [values.get("title") or "parse error"] if "katex-error" in classes else [],
                    "display": any("katex-display" in open_classes for _, open_classes in self.open),
                }
        if tag not in VOID_ELEMENTS:
            self.open.append((tag, classes))

    def handle_endtag(self, tag):
        if all(open_tag != tag for open_tag, _ in self.open):
            return
        if self.formula is None:
            self.end_text()
            if tag in BLOCK_ELEMENTS:
                self.end_block()
        while self.open.pop()[0] != tag:
            pass
        if tag == "annotation":
            self.in_tex = False
        if self.formula is not None and len(self.open) <= self.formula["depth"]:
            self.end_formula()

    def handle_data(self, data):
        if self.formula is not None:
            if self.in_tex or self.formula["source"]:
                self.formula["tex"].append(data)
        elif data:
            if self.text_line is None:
                self.text_line = self.getpos()[0]
            self.text.append(data)

    def handle_comment(self, data):
        if self.formula is None:
            self.end_text()

    def close(self):
        super().close()
        self.end_text()
        self.end_block()

    def end_text(self):
        if not self.text:
            return
        text, line = "".join(self.text), self.text_line
        self.text, self.text_line = [], None
        self.flow.append(text)
        if self.auto_render and self.inside({"body"}) and not self.inside(NO_MATH_ELEMENTS):
            self.check_text(line, text)

    def end_formula(self):
        formula, self.formula, self.in_tex = self.formula, None, False
        tex = "".join(formula["tex"])
        self.built.append((formula["line"], tex))
        for error in formula["errors"]:
            self.issues.append((formula["line"], f"KaTeX can't render {excerpt(tex)}: {excerpt(error, 100)}"))
        self.check_tex(formula["line"], tex)
        if not formula["display"]:
            self.flow.append((formula["line"], tex))

    def end_block(self):
        # kramdown renders a $$ block without blank lines around it as inline math on a line of its own,
        # so a formula alone on its line is reported. An inline formula that happens to fill a line of a
        # paragraph written over several lines is reported too; reporting only formulas next to a <br>
        # would spare it, but would miss a $$ block typed with neither blank lines nor hard breaks.
        flow, self.flow = self.flow, []
        block = next((tag for tag, _ in reversed(self.open) if tag in BLOCK_ELEMENTS), None)
        formulas = [item for item in flow if isinstance(item, tuple)]
        if block not in {"p", "li"} or not formulas:
            return
        # Lay the block out as text, with "\n" for each <br> and "\0" for each inline formula; a "\0"
        # in the text itself is dropped so it can't pass for a formula.
        layout = "".join(
            "\n" if item == "br" else "\0" if isinstance(item, tuple) else item.replace("\0", "")
            for item in flow
        )
        if layout.strip() == "\0":
            return  # a formula that is the block's whole content
        index = 0
        for text_line in layout.split("\n"):
            if text_line.strip() == "\0":
                line, tex = formulas[index]
                self.issues.append((line, f"{excerpt(tex)} sits on its own line but renders inline; "
                                          "put a blank line before and after its $$ block, "
                                          "or keep text on its line if it's meant to be inline"))
            index += text_line.count("\0")

    def check_text(self, line, text):
        for delimiter, offset, piece in split_math(text):
            where = line + text.count("\n", 0, offset)
            if delimiter is not None:
                self.as_text.append((where, delimiter + piece + MATH_DELIMITERS[delimiter]))
                if len(TEX_DOLLAR.findall(piece)) % 2:
                    self.issues.append((where, f"{excerpt(delimiter + piece)} holds a lone $, so it isn't one "
                                               "formula; look for a stray $$, as in \\$$18.7$"))
                self.check_tex(where, piece)
                continue
            for match in SINGLE_DOLLAR_MATH.finditer(piece):
                self.issues.append((where + piece.count("\n", 0, match.start()),
                                    f"{match.group()!r} isn't math: auto-render ignores single dollars; "
                                    "write $$…$$, or plain text for a number"))
            for mark in ("$$", "\\(", "\\)", "\\[", "\\]"):
                position = piece.find(mark)
                if position >= 0:
                    self.issues.append((where + piece.count("\n", 0, position),
                                        f"unpaired {mark} in {excerpt(piece[max(0, position - 30):position + 30])}: "
                                        "look for a stray $$, a missing delimiter, or a | in inline math, "
                                        "which makes kramdown split the line into table cells"))

    def check_tex(self, line, tex):
        for pattern, problem in (
            (TEX_COMMENT, "% starts a LaTeX comment and hides the rest of the line; write \\%"),
            (TEX_LINE_END_BACKSLASH, "a line ends with a single \\, which KaTeX reads as a space, "
                                     "so the row break is lost; end rows with \\\\"),
        ):
            match = pattern.search(tex)
            if match:
                self.issues.append((line + tex.count("\n", 0, match.start()), f"{excerpt(tex)}: {problem}"))


def validate_http_address(url):
    if not url.hostname:
        raise ValueError("HTTP(S) URL has no hostname")
    if url.port == 0:
        raise ValueError("HTTP(S) port must be positive")


def site_origin(value):
    try:
        url = urlsplit(value)
        if (
            url.scheme not in HTTP_SCHEMES
            or url.path not in ("", "/")
            or url.query or url.fragment or url.username is not None
        ):
            raise ValueError("expected an HTTP(S) site origin, such as https://example.com")
        validate_http_address(url)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from error
    return url._replace(path="")


def decode_url_component(value):
    if re.search(r"%(?![0-9a-fA-F]{2})", value):
        raise ValueError("invalid percent escape")
    return unquote(value, errors="strict")


def document_url(origin, path):
    if path == "index.html" or path.endswith("/index.html"):
        path = path.removesuffix("index.html")
    return origin.geturl() + "/" + quote(path)


def resolve_path(path, files):
    decoded = decode_url_component(path)
    name = posixpath.normpath("/" + decoded.lstrip("/")).lstrip("/")
    if not decoded.endswith("/") and name in files:
        return name
    index = posixpath.join(name, "index.html")
    if index in files:
        return index
    raise ValueError(f"missing output file for {decoded!r}")


def check_site(root, origin):
    # Exact generated names enforce URL case even on case-insensitive filesystems.
    files = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    pages = {}
    formulas = 0
    math_issues = []
    for path in sorted(files):
        if Path(path).suffix.lower() in HTML_SUFFIXES:
            html = (root / path).read_text(encoding="utf-8", errors="replace")
            page = Page()
            page.feed(html)
            page.close()
            pages[path] = page
            # The site's layout loads KaTeX only where a page's math needs it, so the text of every page
            # built with it is checked, as is the text of any other page that runs auto-render. Other
            # pages, such as notebook exports, typeset their own math, so only the KaTeX output built
            # into them is checked, not their text.
            runs_auto_render = "renderMathInElement" in html
            page_math = PageMath(auto_render=runs_auto_render or SITE_STYLESHEET in page.stylesheets)
            page_math.feed(html)
            page_math.close()
            formulas += len(page_math.built) + len(page_math.as_text)
            math_issues += [f"{path}:{line}: {problem}" for line, problem in page_math.issues]
            if page_math.built and not any(
                posixpath.basename(urlsplit(href).path) == KATEX_STYLESHEET for href in page.stylesheets
            ):
                line, tex = page_math.built[0]
                math_issues.append(f"{path}:{line}: {excerpt(tex)} was typeset when the site was built, but the "
                                   "page doesn't load KaTeX's stylesheet, so its formulas show unstyled; "
                                   "see _includes/head.html")
            if page_math.as_text and not runs_auto_render:
                line, formula = page_math.as_text[0]
                math_issues.append(f"{path}:{line}: {excerpt(formula)} is math left as text, but the page "
                                   "doesn't load KaTeX's auto-render, so it shows as raw TeX; "
                                   "see _includes/head.html")

    if not pages:
        print(f"{root}: no generated HTML files found", file=sys.stderr)
        return 1

    checked = 0
    issues = []
    http_loads = []
    for path, page in pages.items():
        http_loads += [
            f"{path}:{line}: {tag} {attribute}={reference!r} loads over http://, which this https site's pages "
            "can't do; use an https:// address, or link to it instead"
            for line, tag, attribute, reference in page.http_loads
        ]
        base = document_url(origin, path)
        if page.base is not None:
            line, value = page.base
            try:
                base_url = urlsplit(urljoin(base, value.strip()))
                if base_url.scheme not in HTTP_SCHEMES:
                    raise ValueError("expected an HTTP(S) document base")
                validate_http_address(base_url)
                base = base_url.geturl()
            except ValueError as error:
                issues.append(f"{path}:{line}: base href={value!r}: {error}")

        for line, attribute, reference in page.references:
            destination = None
            try:
                url = urlsplit(urljoin(base, reference.strip()))
                if url.scheme not in HTTP_SCHEMES:
                    continue
                if url.hostname and url.hostname != origin.hostname:
                    continue
                destination = url.geturl()
                validate_http_address(url)
                checked += 1
                target = resolve_path(url.path, files)
                if target in pages:
                    # Text-fragment directives and the implicit #top link need no anchor.
                    anchor = decode_url_component(url.fragment.partition(":~:")[0])
                    if anchor and anchor.lower() != "top" and anchor not in pages[target].anchors:
                        raise ValueError(f"missing anchor {anchor!r} in {target!r}")
            except ValueError as error:
                link = f"{attribute}={reference!r}"
                if destination is not None:
                    link += f" resolves to {destination!r}"
                issues.append(f"{path}:{line}: {link}: {error}")

    for issue in issues + http_loads + math_issues:
        print(issue, file=sys.stderr)
    print(f"Checked {checked} internal references across {len(pages)} HTML files.")
    print(f"Checked {formulas} formulas and the text around them.")
    if issues:
        print(f"Found {len(issues)} broken internal references.", file=sys.stderr)
    if http_loads:
        print(f"Found {len(http_loads)} resources loaded over http://.", file=sys.stderr)
    if math_issues:
        print(f"Found {len(math_issues)} math problems.", file=sys.stderr)
    return 1 if issues or http_loads or math_issues else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site_dir", type=Path, help="generated site directory")
    parser.add_argument("--site-url", type=site_origin, required=True, help="published site origin")
    args = parser.parse_args()
    return check_site(args.site_dir, args.site_url)


if __name__ == "__main__":
    sys.exit(main())
