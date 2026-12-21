#!/usr/bin/env python3
"""Remove stylesheet round trips on the portfolio only; preserve the exact CSS."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent
PUB = ROOT / 'public'
page = PUB / 'index.html'
source = page.read_text()


def inline_style(match):
    path = match[1]
    css = (PUB / path.lstrip('/')).read_text()
    # Relative font paths previously resolved against /res/fonts/, not the page.
    css = re.sub(r"url\(['\"]?(remixicon-subset\.[\w.]+)['\"]?\)",
                 lambda m: f'url("/res/fonts/{m[1]}")', css)
    return f'<style>\n{css}\n</style>'

source, count = re.subn(r'<link href="(/res/fonts/portfolio-icons\.[\w]+\.css)" rel="stylesheet">',
                        inline_style, source)
if count != 1:
    raise ValueError('Expected the fingerprinted portfolio icon stylesheet')
source, count = re.subn(r'<link rel="stylesheet" href="(/css/style\.[\w]+\.css)">',
                        inline_style, source)
if count != 1:
    raise ValueError('Expected the fingerprinted portfolio stylesheet')
page.write_text(source)
print('portfolio: inlined critical styles; font URLs remain fingerprinted and cacheable')
