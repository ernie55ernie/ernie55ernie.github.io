import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


CHECKER = Path(__file__).resolve().parents[1] / "check_repo.py"
SITE_URL = "https://ernie55ernie.github.io"


def math_page(body, head=""):
    """A page that loads KaTeX's stylesheet and auto-render, as the site's layout does for math."""
    return (
        f"<html><head>\n{head}"
        '<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.17.0/dist/katex.min.css">\n'
        '<script defer src="https://cdn.jsdelivr.net/npm/katex@0.17.0/dist/contrib/auto-render.min.js"'
        " onload=\"renderMathInElement(document.body, {ignoredClasses: ['katex']});\"></script>\n"
        f"</head><body>\n{body}\n</body></html>\n"
    )


def katex(tex, display=False, error_color=False):
    """Markup shaped like kramdown-math-katex output, which keeps the TeX in a MathML annotation."""
    color = ' mathcolor="#cc0000"' if error_color else ""
    span = (
        '<span class="katex"><span class="katex-mathml"><math><semantics><mrow>'
        f'<mstyle{color}><mi>x</mi></mstyle></mrow><annotation encoding="application/x-tex">{tex}</annotation>'
        '</semantics></math></span><span class="katex-html" aria-hidden="true">'
        '<span class="mord mathnormal">x</span></span></span>'
    )
    return f'<span class="katex-display">{span}</span>' if display else span


class GeneratedSiteTestCase(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.site = Path(directory.name)

    def write(self, relative_path, content):
        output = self.site / relative_path
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(content, encoding="utf-8")

    def run_checker(self):
        return subprocess.run(
            [sys.executable, str(CHECKER), str(self.site), "--site-url", SITE_URL],
            capture_output=True,
            text=True,
        )


class GeneratedLinkTests(GeneratedSiteTestCase):
    def test_resolves_generated_site_references(self):
        self.write("about/index.html", '<h1 id="details">About</h1>')
        self.write("assets/plot one.png", "")
        self.write(
            "posts/demo/index.html",
            '<h1 id="intro">Demo</h1>\n'
            '<a href="#intro">Introduction</a>\n'
            '<a href="/about">About</a>\n'
            '<a href="https://ernie55ernie.github.io/about/#details">Details</a>\n'
            '<img src="../../assets/plot%20one.png?width=600">\n'
            '<a href="https://example.com/absent.html">External site</a>\n'
            '<a href="mailto:author@example.com">Email</a>\n'
            # Links are only fetched when followed, so http:// is fine in them.
            '<a href="http://example.com/">Plain http site</a>\n'
            '<link rel="alternate" type="application/rss+xml" href="http://example.com/feed.xml">\n'
            '<script src="https://cdn.example.com/lib.js"></script>\n'
            '<img src="//cdn.example.com/plot.png">\n'
            '<map name="m"><area href="http://example.com/" alt="Plain http area"></map>\n',
        )

        result = self.run_checker()

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_reports_broken_references_and_exits_nonzero(self):
        self.write("about/index.html", '<h1 id="details">About</h1>')
        self.write("assets/chart.png", "")
        references = (
            "http://ernie55ernie.github.io/missing/",
            "../../assets/Chart.png",
            "/about/#missing",
        )
        self.write(
            "posts/demo/index.html",
            f'<a href="{references[0]}">Missing page</a>\n'
            f'<img src="{references[1]}">\n'
            f'<a href="{references[2]}">Missing anchor</a>\n',
        )

        result = self.run_checker()

        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 1, output)
        for line, reference in enumerate(references, start=1):
            with self.subTest(reference=reference):
                self.assertTrue(
                    any(
                        f"posts/demo/index.html:{line}:" in diagnostic
                        and reference in diagnostic
                        for diagnostic in output.splitlines()
                    ),
                    output,
                )

    def test_reports_resources_loaded_over_http(self):
        loads = (
            '<script src="http://cdn.example.com/lib.js"></script>',
            '<img src="HTTP://cdn.example.com/plot.png">',
            '<link rel="stylesheet" href="http://cdn.example.com/site.css">',
            '<link rel="Shortcut Icon" href="http://cdn.example.com/favicon.ico">',
            '<iframe src="http://example.com/demo"></iframe>',
            '<video src="https://example.com/clip.mp4" poster="http://example.com/still.png"></video>',
        )
        self.write("posts/demo/index.html", "\n".join(loads) + "\n")

        result = self.run_checker()

        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 1, output)
        for line, load in enumerate(loads, start=1):
            with self.subTest(load=load):
                self.assertTrue(
                    any(
                        diagnostic.startswith(f"posts/demo/index.html:{line}:")
                        and "loads over http://" in diagnostic
                        for diagnostic in output.splitlines()
                    ),
                    output,
                )


class GeneratedMathTests(GeneratedSiteTestCase):
    def test_accepts_math_that_renders(self):
        self.write("posts/demo/index.html", math_page("\n".join([
            "<p>Inline " + katex("x^2") + " and prices from $95k to $100k, $5–$10 or $18.7 billion.</p>",
            katex("\\begin{bmatrix} a \\\\\n b \\end{bmatrix}", display=True),
            r"<p>Auto-render typesets \( \lvert X - Y \rvert \leq 5 \) and $$\text{10\%}$$ in text.</p>",
            r"<p>An escaped brace opens no group: \( f(x) = \left\{ x \right. \)</p>",
            r"<p>Auto-render typesets an AMS environment too: \begin{align} a &= b \\ c &= d \end{align}</p>",
            "<select><option>$$ in an option is never math</option></select>",
            '<div class="math-display">\n$$\n\\boxed{E = mc^2}\n$$\n</div>',
            r"<pre><code>echo $$ $HOME/$USER $x$ \(</code></pre>",
            "<table><tbody><tr><td>" + katex(r"\lvert t \rvert") + "</td></tr></tbody></table>",
            # Only paragraphs and list items are checked for a formula alone on its line.
            "<table><tbody><tr><td>Total:<br>\n" + katex("x") + "</td></tr></tbody></table>",
            "<ul><li>" + katex("E") + "</li></ul>",
            # A display formula is never inline, even alone on its line.
            "<ul><li>The rule is\n" + katex("x^2", display=True) + "\nfor every x.</li></ul>",
            "<p>" + katex("E = mc^2") + " holds, where\n" + katex("m") + " is the mass.</p>",
        ]), head="<title>Why $x$ matters</title>\n"))  # auto-render reads only the body
        # Pages that don't run auto-render, such as notebook exports, typeset their own math.
        self.write("assets/notebook.html", r"<html><body><p>MathJax typesets $x$ and \( here.</p></body></html>")

        result = self.run_checker()

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_reports_math_that_will_not_render(self):
        cases = [  # (problem, markup, text on the line the problem is reported at)
            ("single-dollar math", r"<p>Musk owns $42\%$ of the company.</p>", "$42"),
            ("a stray $$", "<p>Revenue was $$18.7$ billion.</p>", "$$18.7"),
            ("$$ paired across prose", "<p>It raised $$75$ billion at a valuation of $$1.75$ trillion.</p>", "$$75"),
            (
                "a formula split into table cells",
                r"<table><tbody><tr><td>where \( </td><td>X - Y</td><td> \leq 5 \)</td></tr></tbody></table>",
                "where",
            ),
            # Auto-render reads each text node on its own, so a comment splits the formula in two.
            ("a formula split by an HTML comment", "<p>$$x<!-- note -->y$$</p>", "$$x<!--"),
            (
                "a KaTeX parse error",
                '<p><span class="katex-error" title="ParseError: Undefined control sequence: \\foo" '
                'style="color:#cc0000">\\foo</span></p>',
                "katex-error",
            ),
            ("an unsupported command", "<p>" + katex(r"\mbox{-}", error_color=True) + "</p>", r"\mbox"),
            ("a LaTeX comment", "<p>" + katex("2% + x") + "</p>", "2% + x"),
            ("a LaTeX comment in an AMS environment", r"<p>\begin{gather} y = 10% \end{gather}</p>", "y = 10%"),
            # Auto-render takes the earliest left delimiter and stops at one that is never closed,
            # so the formula on the next line of the same text stays text.
            ("math after an unclosed delimiter", "<p>Here \\[ opens, so\n$$z$$ stays text.</p>", "$$z$$"),
            (
                "a row ending in a single backslash",
                katex("\\begin{cases} 1 \\\n 0 \\end{cases}", display=True),
                r"\begin{cases}",
            ),
            (
                "a $$ block without blank lines",
                "<p>Before:<br />\n" + katex("E = mc^2") + "<br />\nAfter.</p>",
                "E = mc^2",
            ),
        ]
        page = math_page("\n".join(markup for _, markup, _ in cases))
        self.write("posts/demo/index.html", page)

        result = self.run_checker()

        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 1, output)
        for problem, _, anchor in cases:
            line = page[: page.index(anchor)].count("\n") + 1
            with self.subTest(problem=problem):
                self.assertIn(f"posts/demo/index.html:{line}:", output)

    def test_reports_math_whose_page_does_not_load_katex(self):
        # The site's layout loads KaTeX's stylesheet and auto-render only where a page's math needs
        # them, so a page built with it, which links the site's stylesheet, is reported if its math
        # lacks either.
        def site_page(body):
            return f'<html><head>\n<link rel="stylesheet" href="/css/main.css">\n</head><body>\n{body}\n</body></html>\n'

        self.write("css/main.css", "")
        self.write("built/index.html", site_page("<p>" + katex("x^2") + "</p>"))
        self.write("text/index.html", site_page(r"<p>\( y^2 \)</p>"))
        self.write("none/index.html", site_page("<p>No math here, and $5 isn't any.</p>"))
        # Pages without the site's layout, such as notebook exports, typeset their own math.
        self.write("assets/notebook.html", r"<html><body><p>MathJax typesets \( z \) here.</p></body></html>")

        result = self.run_checker()

        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 1, output)
        reports = {line.partition(" ")[0]: line for line in output.splitlines() if ".html:" in line}
        self.assertEqual(sorted(reports), ["built/index.html:4:", "text/index.html:4:"], output)
        self.assertIn("doesn't load KaTeX's stylesheet", reports["built/index.html:4:"])
        self.assertIn("doesn't load KaTeX's auto-render", reports["text/index.html:4:"])
