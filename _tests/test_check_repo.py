import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


CHECKER = Path(__file__).resolve().parents[1] / "check_repo.py"
SITE_URL = "https://ernie55ernie.github.io"


class GeneratedLinkTests(unittest.TestCase):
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
            '<a href="mailto:author@example.com">Email</a>\n',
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
