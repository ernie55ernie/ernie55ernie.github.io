"""Check internal references in the HTML of a root-mounted Jekyll site."""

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


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.references = []
        self.anchors = set()
        self.base = None

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        line = self.getpos()[0]
        if tag == "base" and self.base is None and values.get("href"):
            self.base = (line, values["href"])
        if values.get("id"):
            self.anchors.add(values["id"])
        if tag == "a" and values.get("name"):
            self.anchors.add(values["name"])
        for attribute in REFERENCES.get(tag, ()):
            value = values.get(attribute)
            if value and value.strip():
                self.references.append((line, attribute, value))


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
    for path in sorted(files):
        if Path(path).suffix.lower() in HTML_SUFFIXES:
            page = Page()
            page.feed((root / path).read_text(encoding="utf-8", errors="replace"))
            page.close()
            pages[path] = page

    if not pages:
        print(f"{root}: no generated HTML files found", file=sys.stderr)
        return 1

    checked = 0
    issues = []
    for path, page in pages.items():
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

    for issue in issues:
        print(issue, file=sys.stderr)
    print(f"Checked {checked} internal references across {len(pages)} HTML files.")
    if issues:
        print(f"Found {len(issues)} broken internal references.", file=sys.stderr)
        return 1
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site_dir", type=Path, help="generated site directory")
    parser.add_argument("--site-url", type=site_origin, required=True, help="published site origin")
    args = parser.parse_args()
    return check_site(args.site_dir, args.site_url)


if __name__ == "__main__":
    sys.exit(main())
