from html.parser import HTMLParser
import json
from pathlib import Path
import unittest
from urllib.parse import urljoin, urlsplit
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]
PAGES = {"": "en", "zh/": "zh-CN", "guide/": "en", "zh/guide/": "zh-CN"}


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.tags = []
        self.main_text = []
        self.main_images = []
        self.in_main = False
        self.source = path.read_text()
        self.feed(self.source)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append((tag, attrs))
        if tag == "main":
            self.in_main = True
        if self.in_main and tag == "img" and attrs.get("alt"):
            self.main_images.append(attrs)

    def handle_endtag(self, tag):
        if tag == "main":
            self.in_main = False

    def handle_data(self, data):
        if self.in_main:
            self.main_text.append(data.strip())

    def find(self, tag, **attrs):
        return [node for name, node in self.tags
                if name == tag and all(node.get(key) == value for key, value in attrs.items())]


class SiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = {path: Page(ROOT / path / "index.html") for path in PAGES}
        cls.base = "https://" + (ROOT / "CNAME").read_text().strip() + "/"

    def test_homepage_content(self):
        topics = {
            "zh/": [r"浏览器", r"手机", r"临时|应急|偶尔|需要时|随手|出差",
                 r"局域网|同一.{0,12}网络|同一.{0,12}wi-?fi",
                 r"低延迟", r"重连|恢复|重新连|接回|断线|断开"],
            "": [r"browser", r"phone|handset", r"temporar|in a pinch|when(?:ever)? you need|on the go|occasional|on demand",
                    r"local network|\blan\b|same.{0,15}(?:network|wi-?fi)",
                    r"low latency", r"reconnect|resume|restor|disconnect|connect again"],
        }
        for path, patterns in topics.items():
            body = " ".join(self.pages[path].main_text).lower()
            for pattern in patterns:
                with self.subTest(path=path, topic=pattern):
                    self.assertRegex(body, pattern)

    def test_homepage_downloads(self):
        base = "https://github.com/sidescreen/sidescrn.com/releases/"
        downloads = (
            "latest/download/SideScreen-Windows-x86_64.exe",
            "latest/download/SideScreen-Linux-x86_64.tar.gz",
            "download/v0.1.2/SideScreen-macOS-arm64.dmg",
        )
        for path in ("", "zh/"):
            for asset in downloads:
                with self.subTest(path=path, asset=asset):
                    self.assertEqual(len(self.pages[path].find("a", href=base + asset)), 1)

    def test_english_homepage_title(self):
        page = self.pages[""]
        title = "Turn Your Browser into a Second Monitor | SideScreen"
        self.assertIn(f"<title>{title}</title>", page.source)
        self.assertEqual(page.find("meta", property="og:title")[0]["content"], title)

    def test_mac_installer_requirements(self):
        for path, chip in [("guide/", "Apple silicon"), ("zh/guide/", "Apple 芯片")]:
            with self.subTest(path=path):
                self.assertIn(chip, " ".join(self.pages[path].main_text))

    def test_homepage_closing_section(self):
        for path in ("", "zh/"):
            with self.subTest(path=path):
                page = self.pages[path]
                self.assertEqual(len(page.find("footer", id="closing")), 1)
                self.assertEqual(len(page.find("h2", id="closing-title")), 1)
                action, = page.find("a", **{"class": "sc-action"})
                self.assertEqual(urljoin(self.base + path, action["href"]), self.base + path + "guide/")
                feed, = page.find("a", **{"class": "sc-feed"})
                self.assertEqual(feed["href"], "https://github.com/sidescreen/sidescrn.com/releases.atom")
                for side in ("left", "right"):
                    hand, = page.find("img", **{"class": f"sc-hand sc-hand-{side}"})
                    self.assertEqual(hand["alt"], "")
                    self.assertEqual(urlsplit(urljoin(self.base + path, hand["src"])).path,
                                     f"/assets/marble-{side}.png")

    def test_setup_is_in_the_guide(self):
        for path in ("", "zh/"):
            with self.subTest(path=path):
                home = self.pages[path]
                self.assertFalse(home.find("section", id="how"))
                self.assertFalse(home.find("section", id="plans"))
                self.assertTrue(home.find("a", href="guide/"))
                self.assertTrue(self.pages[path + "guide/"].find("section", id="pairing"))

    def test_homepage_phone_images(self):
        for path, phone in [("zh/", "手机"), ("", "phone|handset")]:
            page = self.pages[path]
            with self.subTest(path=path, image="hero"):
                hero = page.main_images[0]
                self.assertTrue(urljoin(self.base + path, hero["src"]).startswith(self.base + "assets/phone-display"))
                self.assertRegex(hero["alt"].lower(), phone)
            with self.subTest(path=path, image="social"):
                image = page.find("meta", property="og:image")[0]["content"]
                self.assertTrue(image.startswith(self.base + "assets/phone-display"))
                self.assertRegex(page.find("meta", property="og:image:alt")[0]["content"].lower(), phone)

    def test_legacy_english_pages(self):
        for path in ("", "guide/"):
            with self.subTest(path=path):
                alias = Page(ROOT / "en" / path / "index.html")
                base, = alias.find("base")
                self.assertEqual(urljoin(self.base + "en/" + path, base["href"]), self.base + path)
                self.assertEqual(alias.source.replace(f'  <base href="{base["href"]}">\n', ""),
                                 self.pages[path].source)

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
                self.assertEqual(alternates, {"zh-CN": self.base + "zh/" + group, "en": self.base + group,
                                              "x-default": self.base + group})
                other = page.find("a", **{"class": "locale"})[0]
                self.assertEqual(urljoin(url, other["href"]), alternates[other["hreflang"]])
                raw_json = page.source.split('<script type="application/ld+json">', 1)[1].split("</script>", 1)[0]
                data = json.loads(raw_json)
                self.assertEqual(data["@context"], "https://schema.org")
                self.assertEqual(data["url"], url)
                if path in ("", "zh/"):
                    self.assertEqual(data["@type"], "SoftwareApplication")
                    self.assertEqual(data["offers"]["@type"], "Offer")
                    self.assertEqual(float(data["offers"]["price"]), 0)
                    self.assertEqual(data["offers"]["priceCurrency"], "USD")
                    free = "免费" if path == "zh/" else "for free"
                    self.assertIn(free, " ".join(page.main_text))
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
