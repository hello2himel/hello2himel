"""Regression checks for the production portfolio. Run after ./build.sh."""
import copy
import gzip
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import unittest
import urllib.robotparser
import xml.etree.ElementTree as ET

from render_portfolio import ROOT, render


class Page(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.tags = []
        self.text = []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def handle_data(self, text):
        self.text.append(text)


class PortfolioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / 'public/index.html').read_text()
        cls.page = Page(cls.source)
        cls.data = json.loads((ROOT / 'res/data.json').read_text())
        cls.canonical = next(a['href'] for t, a in cls.page.tags
                             if t == 'link' and a.get('rel') == 'canonical')

    def test_all_content_is_in_initial_html(self):
        text = ' '.join(' '.join(self.page.text).split())
        self.assertIn(self.data['profile']['bio'], text)
        for section in ('projects', 'competitions', 'leadership'):
            for item in self.data[section]:
                self.assertIn(item['title'], text)
                self.assertIn(item['description'], text)
        for paragraph in self.data['vision']['paragraphs']:
            self.assertIn(paragraph, text)
        self.assertEqual(sum(t == 'h1' for t, _ in self.page.tags), 1)
        self.assertEqual(sum(t == 'article' for t, _ in self.page.tags),
                         sum(len(self.data[k]) for k in ('projects', 'competitions', 'leadership')))
        self.assertNotIn('__SITE_URL__', self.source)
        self.assertNotIn('__PROFILE_', self.source)
        self.assertNotIn('<!-- portfolio:', self.source)
        self.assertNotIn('<noscript>', self.source)

    def test_identity_and_metadata_match_visible_content(self):
        graph = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',
                                    self.source, re.S)[1])['@graph']
        nodes = {node['@type']: node for node in graph}
        person = nodes['Person']
        self.assertEqual(person['name'], self.data['profile']['name'])
        self.assertEqual(person['description'], self.data['profile']['bio'])
        self.assertEqual(nodes['ProfilePage']['mainEntity']['@id'], person['@id'])
        self.assertEqual(nodes['ProfilePage']['isPartOf']['@id'], nodes['WebSite']['@id'])
        self.assertEqual(person['url'], self.canonical)
        contacts = [c['url'] for c in self.data['profile']['contacts']]
        self.assertTrue(all(url in contacts for url in person['sameAs']))
        meta = {a.get('name', a.get('property')): a.get('content')
                for t, a in self.page.tags if t == 'meta'}
        self.assertEqual(meta['description'], nodes['ProfilePage']['description'])
        self.assertEqual(meta['og:description'], meta['description'])
        self.assertEqual(meta['twitter:description'], meta['description'])
        self.assertEqual(meta['og:url'], self.canonical)

    def test_canonical_discovery_and_crawler_access(self):
        sitemap = ET.parse(ROOT / 'public/sitemap.xml')
        urls = [e.text for e in sitemap.findall('.//{*}loc')]
        self.assertEqual(urls.count(self.canonical), 1)
        self.assertNotIn(self.canonical + 'index.html', urls)
        robots = urllib.robotparser.RobotFileParser()
        robots.parse((ROOT / 'public/robots.txt').read_text().splitlines())
        for bot in ('Googlebot', 'Bingbot', 'OAI-SearchBot', 'PerplexityBot'):
            self.assertTrue(robots.can_fetch(bot, self.canonical))
        self.assertIn(self.canonical + 'sitemap.xml', robots.site_maps())

    def test_fast_loading_assets_and_budgets(self):
        links = [a for t, a in self.page.tags if t == 'link']
        self.assertFalse(any(a.get('rel') == 'stylesheet' for a in links))
        font = next(a for a in links if a.get('as') == 'font')
        self.assertEqual(font['type'], 'font/woff2')
        self.assertIn('crossorigin', font)
        self.assertIn(font['href'], self.source.split('<style>', 1)[1])
        self.assertLess((ROOT / 'public' / font['href'].lstrip('/')).stat().st_size, 5000)
        scripts = [a for t, a in self.page.tags if t == 'script' and 'src' in a]
        self.assertEqual(len(scripts), 1)
        self.assertIn('defer', scripts[0])
        runtime = (ROOT / 'public' / scripts[0]['src'].lstrip('/')).read_bytes()
        self.assertNotIn(b'function renderProjects', runtime)
        self.assertLess(len(gzip.compress(runtime)), 4000)
        self.assertLess(len(gzip.compress(self.source.encode())), 12000)
        source = next(a for t, a in self.page.tags if t == 'source')
        for candidate in source['srcset'].split(','):
            path, width = candidate.split()
            self.assertRegex(path, r'/res/portrait-\d+\.[a-f0-9]{8}\.webp')
            image = ROOT / 'public' / path.lstrip('/')
            self.assertTrue(image.is_file())
            self.assertLess(image.stat().st_size, 16000)
        image = next(a for t, a in self.page.tags if a.get('class') == 'profile-img')
        self.assertEqual(image['fetchpriority'], 'high')
        self.assertEqual(image['loading'], 'eager')
        self.assertLess((ROOT / 'public' / image['src'].lstrip('/')).stat().st_size, 20000)

    def test_rendering_escapes_text_and_rejects_missing_markers(self):
        template = (ROOT / 'index.html').read_text()
        data = copy.deepcopy(self.data)
        data['profile']['bio'] = '</script><script>alert("test")</script> & text'
        data['projects'][0]['title'] = '<img src=x onerror=alert(1)>'
        result = render(data, template)
        self.assertNotIn('<script>alert(', result)
        self.assertNotIn('<img src=x', result)
        graph = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',
                                    result, re.S)[1])['@graph']
        self.assertEqual(graph[0]['description'], data['profile']['bio'])
        with self.assertRaises(ValueError):
            render(data, template.replace('<!-- portfolio:bio -->', ''))


if __name__ == '__main__':
    unittest.main()
