from html.parser import HTMLParser
import json
from pathlib import Path
import unittest
from urllib.parse import urljoin, urlsplit
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]
PAGES = {"": "zh-CN", "en/": "en", "guide/": "zh-CN", "en/guide/": "en"}


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.tags = []
        self.source = path.read_text()
        self.feed(self.source)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def find(self, tag, **attrs):
        return [node for name, node in self.tags
                if name == tag and all(node.get(key) == value for key, value in attrs.items())]


class SiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = {path: Page(ROOT / path / "index.html") for path in PAGES}
        cls.base = cls.pages[""].find("link", rel="canonical")[0]["href"]

    def test_sitemap(self):
        self.assertTrue(self.base.startswith("https://") and self.base.endswith("/"))
        sitemap = ET.parse(ROOT / "sitemap.xml")
        urls = {e.text for e in sitemap.findall(".//{http://www.sitemaps.org/schemas/sitemap/0.9}loc")}
        self.assertEqual(urls, {self.base + path for path in PAGES})
        self.assertIn(f"Sitemap: {self.base}sitemap.xml", (ROOT / "robots.txt").read_text())

    def test_search_and_sharing_metadata(self):
        for path, page in self.pages.items():
            with self.subTest(path=path):
                url = self.base + path
                self.assertEqual(page.find("html")[0]["lang"], PAGES[path])
                self.assertEqual(len(page.find("h1")), 1)
                self.assertEqual([a["href"] for a in page.find("link", rel="canonical")], [url])
                self.assertEqual(page.find("meta", property="og:url")[0]["content"], url)
                self.assertTrue(page.find("meta", name="description")[0]["content"])
                group = "guide/" if path.endswith("guide/") else ""
                alternates = {a["hreflang"]: a["href"] for a in page.find("link", rel="alternate")}
                self.assertEqual(alternates, {"zh-CN": self.base + group, "en": self.base + "en/" + group,
                                              "x-default": self.base + group})
                other = page.find("a", **{"class": "locale"})[0]
                self.assertEqual(urljoin(url, other["href"]), alternates[other["hreflang"]])
                raw_json = page.source.split('<script type="application/ld+json">', 1)[1].split("</script>", 1)[0]
                data = json.loads(raw_json)
                self.assertEqual(data["@context"], "https://schema.org")
                self.assertEqual(data["url"], url)
                image = page.find("meta", property="og:image")[0]["content"]
                self.assertTrue(image.startswith(self.base))
                self.assertTrue((ROOT / image[len(self.base):]).is_file())

    def test_links_and_assets(self):
        for path, page in self.pages.items():
            for tag, attr in [("a", "href"), ("img", "src"), ("link", "href")]:
                for node in page.find(tag):
                    url = urljoin(self.base + path, node[attr])
                    with self.subTest(page=path, target=url):
                        if urlsplit(url).netloc != urlsplit(self.base).netloc:
                            continue
                        self.assertTrue(url.startswith(self.base))
                        parts = urlsplit(url[len(self.base):])
                        self.assertTrue((ROOT / parts.path).exists())
                        if parts.fragment:
                            self.assertIn(parts.fragment, {n.get("id") for _, n in self.pages[parts.path].tags})


if __name__ == "__main__":
    unittest.main()
