#!/bin/bash
set -euo pipefail

# Public origin, in one place. Netlify injects URL (production) and
# DEPLOY_PRIME_URL (previews); the literal is only a local-build fallback.
SITE_URL="${URL:-${DEPLOY_PRIME_URL:-https://hello2himel.netlify.app}}"
SITE_URL="${SITE_URL%/}"
export SITE_URL
# Clean previous output so failed builds never leave stale files
rm -rf public
mkdir -p public

# Copy portfolio files to public
cp -r css js res *.html public/
cp -f robots.txt favicon.ico public/ 2>/dev/null || true

# Render portfolio content before publishing so crawlers and no-JS readers get it.
python3 scripts/render_portfolio.py

# Build Hugo blog and copy output into public/blog
cd blog
rm -rf blog/public
hugo --minify --cleanDestinationDir --baseURL "$SITE_URL/blog/"
cd ..
cp -r blog/public public/blog

# Fill the origin into static pages (canonical, og:url, og:image, JSON-LD,
# robots.txt). The blog gets absolute URLs from Hugo's baseURL above.
python3 - "$SITE_URL" <<'PYEOF'
import os, sys
url = sys.argv[1]
exts = ('.html', '.txt', '.xml', '.json')
filled = 0
for root, _dirs, files in os.walk('public'):
    for fn in files:
        if not fn.endswith(exts):
            continue
        path = os.path.join(root, fn)
        with open(path, encoding='utf-8', errors='ignore') as f:
            s = f.read()
        if '__SITE_URL__' not in s:
            continue
        with open(path, 'w', encoding='utf-8') as f:
            f.write(s.replace('__SITE_URL__', url))
        filled += 1
print(f'site url filled into {filled} files')
PYEOF

# Regenerate a complete sitemap (all pages incl. blog posts) with lastmod
python3 - <<'PYEOF'
import os, re, subprocess, datetime

BASE = os.environ['SITE_URL'].rstrip('/')
PUB = 'public'

def git_date(path):
    try:
        out = subprocess.run(['git', 'log', '-1', '--format=%cI', '--', path],
                             capture_output=True, text=True).stdout.strip()
        if out:
            return out.split('T')[0]
    except Exception:
        pass
    return None

def lastmod(public_path, url):
    cands = []
    rel = os.path.relpath(public_path, PUB)
    if rel == 'index.html':
        # Profile edits live in data.json; never use the rebuild time as freshness.
        dates = [git_date(p) for p in ('index.html', 'res/data.json', 'scripts/render_portfolio.py')]
        return max((d for d in dates if d), default=None)
    if rel in ('donate.html', 'cv.html', 'robots.txt'):
        cands.append(rel)
    m = re.match(r'blog/posts/([^/]+)/', rel)
    if m:
        slug = m.group(1)
        cands += [f'blog/content/posts/{slug}.bn.md',
                  f'blog/content/posts/{slug}.en.md']
    for c in cands:
        if os.path.exists(c):
            d = git_date(c)
            if d:
                return d
    ts = os.path.getmtime(public_path)
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).date().isoformat()

urls = []
for root, _dirs, files in os.walk(PUB):
    for fn in files:
        if not fn.endswith('.html'):
            continue
        full = os.path.join(root, fn)
        rel = os.path.relpath(full, PUB).replace(os.sep, '/')
        if fn == '404.html':
            continue
        if rel == 'index.html':
            loc = BASE + '/'
        elif rel.endswith('/index.html'):
            loc = BASE + '/' + rel[:-len('index.html')]
        else:
            loc = BASE + '/' + rel
        if loc.endswith('/blog/page/1/'):
            continue  # duplicate of section root
        urls.append((loc, lastmod(full, loc)))

urls.sort()
lines = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
for loc, lm in urls:
    lines += ['  <url>', f'    <loc>{loc}</loc>', *([f'    <lastmod>{lm}</lastmod>'] if lm else []), '  </url>']
lines.append('</urlset>')
with open(os.path.join(PUB, 'sitemap.xml'), 'w') as f:
    f.write('\n'.join(lines) + '\n')
print(f'sitemap: {len(urls)} urls')
PYEOF

# Fingerprint cacheable assets (css/js/fonts) so browsers never go stale.
# Content hash in filename -> safe to serve immutable. Rewrites refs in built HTML.
python3 - <<'PYEOF'
import glob, hashlib, os, re

PUB = 'public'
targets = (glob.glob(f'{PUB}/css/*.css') + glob.glob(f'{PUB}/js/*.js')
           + glob.glob(f'{PUB}/res/fonts/*.css') + glob.glob(f'{PUB}/res/fonts/*.ttf')
           + glob.glob(f'{PUB}/res/fonts/*.woff2')
           + glob.glob(f'{PUB}/res/portrait-*.*')
           + glob.glob(f'{PUB}/blog/css/*.css'))
mapping = {}
for path in targets:
    with open(path, 'rb') as f:
        digest = hashlib.sha1(f.read()).hexdigest()[:8]
    rel = os.path.relpath(path, PUB).replace(os.sep, '/')
    base, ext = rel.rsplit('.', 1)
    hashed = f'{base}.{digest}.{ext}'
    os.rename(path, os.path.join(PUB, hashed))
    mapping['/' + rel] = '/' + hashed

count = 0
for html in glob.glob(f'{PUB}/**/*.html', recursive=True):
    with open(html, encoding='utf-8') as f:
        s = f.read()
    orig = s
    for old, new in mapping.items():
        # Also rewrite responsive image candidates (srcset) and preload URLs.
        s = re.sub(re.escape(old) + r'(?=[\s,\"\'])', lambda _: new, s)
        bare = old.lstrip('/')
        for pat, rep in [(f'href="{old}"', f'href="{new}"'),
                         (f"href='{old}'", f"href='{new}'"),
                         (f'src="{old}"', f'src="{new}"'),
                         (f'href={old}', f'href={new}'),
                         (f'src={old}', f'src={new}'),
                         (f'href={bare}', f'href={new}'),
                         (f'src={bare}', f'src={new}')]:
            s = s.replace(pat, rep)
    if s != orig:
        with open(html, 'w', encoding='utf-8') as f:
            f.write(s)
        count += 1
print(f'fingerprinted {len(mapping)} assets in {count} pages')

# Rewrite url() references inside built CSS (e.g. icon font path)
csscount = 0
for cssfile in glob.glob(f'{PUB}/**/*.css', recursive=True):
    with open(cssfile, encoding='utf-8') as f:
        s = f.read()
    orig = s
    for old, new in mapping.items():
        oldfile = old.rsplit('/', 1)[-1]
        newfile = new.rsplit('/', 1)[-1]
        s = s.replace(f"url('{oldfile}')", f"url('{newfile}')")
        s = s.replace(f'url("{oldfile}")', f'url("{newfile}")')
        s = s.replace(f'url({oldfile})', f'url({newfile})')
    if s != orig:
        with open(cssfile, 'w', encoding='utf-8') as f:
            f.write(s)
        csscount += 1
print(f'rewrote font paths in {csscount} css files')
PYEOF

# Inline the small portfolio styles after fingerprinting their font references.
python3 scripts/optimize_portfolio.py

# Fail the deployment if portfolio content or discovery metadata regresses.
PYTHONDONTWRITEBYTECODE=1 python3 scripts/test_portfolio.py
