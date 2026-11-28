"""作品集の静的な点検。ブラウザなしで確認できる決まりごとを検査する。"""
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKS = sorted(p.name for p in (ROOT / "works").iterdir() if p.is_dir())
SITE_JS = (ROOT / "assets" / "site.js").read_text(encoding="utf-8")
# \u8A55\u4FA1\u306E\u2605\u2606\uFF08U+2605/2606\uFF09\u306F\u8868\u793A\u306B\u4F7F\u3046\u305F\u3081\u9664\u5916\u3059\u308B
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u2604\u2607-\u27BF\U0001F000-\U0001F2FF]")
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr", "path", "circle", "rect", "line", "polyline", "ellipse", "stop"}


class Balance(HTMLParser):
    """script/style の外側で、開始タグと終了タグの対応を調べる。"""

    def __init__(self):
        super().__init__()
        self.stack, self.errors = [], []

    def handle_starttag(self, tag, attrs):
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if tag in self.stack:
            while self.stack and self.stack[-1] != tag:
                implicit = self.stack.pop()
                if implicit not in {"p", "li", "td", "th", "tr", "option", "dt", "dd"}:
                    self.errors.append(f"<{implicit}> が閉じられていません（</{tag}> の前）")
            self.stack.pop()
        else:
            self.errors.append(f"対応する開始タグのない </{tag}>")


def read(path):
    return path.read_text(encoding="utf-8")


class SiteTest(unittest.TestCase):
    def test_every_work_is_registered(self):
        slugs = set(re.findall(r'slug:\s*"([a-z0-9-]+)"', SITE_JS))
        self.assertEqual(set(WORKS), slugs)

    def test_every_work_has_screenshot(self):
        for slug in WORKS:
            self.assertTrue((ROOT / "assets" / "shots" / f"{slug}.png").exists(), slug)

    def test_work_pages_use_shared_parts(self):
        for slug in WORKS:
            html = read(ROOT / "works" / slug / "index.html")
            with self.subTest(slug=slug):
                self.assertIn(f'data-work="{slug}"', html)
                self.assertIn("../../assets/site.js", html)
                self.assertIn("../../assets/ui.js", html)
                self.assertIn("../../assets/ui.css", html)
                self.assertIn('<html lang="ja">', html)
                self.assertIn('name="viewport"', html)

    def test_no_emoji(self):
        for path in [ROOT / "index.html", ROOT / "case.html", *(ROOT / "works").glob("*/index.html")]:
            with self.subTest(path=path.relative_to(ROOT)):
                self.assertIsNone(EMOJI.search(read(path)))

    def test_only_allowed_external_resources(self):
        allowed = ("https://fonts.googleapis.com", "https://fonts.gstatic.com", "https://cdnjs.cloudflare.com/ajax/libs/qrcode-generator/")
        for path in [ROOT / "index.html", ROOT / "case.html", *(ROOT / "works").glob("*/index.html")]:
            for url in re.findall(r'(?:src|href)="(https?://[^"]+)"', read(path)):
                with self.subTest(path=path.relative_to(ROOT), url=url):
                    self.assertTrue(url.startswith(allowed))

    def test_no_personal_info(self):
        pattern = re.compile(r"kobayashiki85@|@gmail\.com|msyxo", re.I)
        for path in ROOT.rglob("*"):
            if path.suffix in {".html", ".js", ".css", ".md"} and ".git" not in path.parts:
                with self.subTest(path=path.relative_to(ROOT)):
                    self.assertIsNone(pattern.search(read(path)))

    def test_tags_are_balanced(self):
        for path in [ROOT / "index.html", ROOT / "case.html", *(ROOT / "works").glob("*/index.html")]:
            text = re.sub(r"<(script|style)\b[^>]*>.*?</\1>", "", read(path), flags=re.S)
            checker = Balance()
            checker.feed(text)
            with self.subTest(path=path.relative_to(ROOT)):
                self.assertEqual([], checker.errors)


if __name__ == "__main__":
    unittest.main()
