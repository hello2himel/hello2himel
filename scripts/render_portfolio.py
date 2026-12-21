#!/usr/bin/env python3
"""Render the existing portfolio data into production HTML (stdlib only).

Keep card markup aligned with js/portfolio-preview.js, the direct-source preview fallback.
No data, wording, styles, or blog pages are modified by this step.
"""
import html
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent


def esc(value):
    return html.escape(str(value), quote=True)


def safe_href(value):
    value = str(value or '')
    return value if re.match(r'^(https?:|mailto:|tel:|/|#)', value, re.I) else '#'


def badges(item):
    return ''.join(f'<span class="card-badge">{esc(item[key])}</span>'
                   for key in ('result', 'status') if item.get(key))


def cards(items, kind):
    if not items:
        return '<p class="muted-text">Nothing here yet.</p>'
    result = []
    for item in items:
        cls = 'project-card bottom-align' if kind == 'project' else 'competition-card'
        card = f'<article class="{cls}"><h3 class="{kind}-title">{esc(item["title"])}</h3>'
        if item.get('organization'):
            card += f'<div class="card-meta">{esc(item["organization"])}</div>'
        card += f'<p>{esc(item["description"])}</p><div>{badges(item)}</div>'
        if item.get('link'):
            label = item.get('linkText', '') or ('Learn More' if kind == 'competition' else '')
            card += f'''<a class="learn-more-btn" href="{esc(safe_href(item['link']))}" target="_blank" rel="noopener noreferrer" aria-label="Learn more about {esc(item['title'])} (opens in a new tab)">
            {esc(label)}
            <svg class="arrow-icon" aria-hidden="true" xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24">
              <line x1="5" y1="12" x2="19" y2="12" />
              <polyline points="12 5 19 12 12 19" />
            </svg>
          </a>'''
        result.append(card + '</article>')
    return '\n'.join(result)


def render(data, template):
    profile = data['profile']
    contacts = []
    for contact in profile['contacts']:
        if not (contact.get('url') or contact.get('label')):
            continue
        href = safe_href(contact.get('url'))
        external = bool(re.match(r'^https?:', href, re.I))
        attrs = ' target="_blank" rel="noopener noreferrer"' if external else ''
        label = esc(contact.get('label') or 'Link')
        contacts.append(f'''<a href="{esc(href)}" class="contact-button" aria-label="{label}"{attrs}>
          <i class="ri-lg {esc(contact.get('icon') or 'ri-link')}" aria-hidden="true"></i> {label} <span class="contact-arrow" aria-hidden="true"><i class="ri-lg ri-arrow-right-s-line" aria-hidden="true"></i></span>
        </a>''')
    leadership = '\n'.join(
        f'<article class="leadership-item"><h3 class="leadership-title">{esc(item["title"])}</h3>'
        f'<div class="leadership-org">{esc(item["organization"])}</div>'
        f'<p>{esc(item["description"])}</p><div>{badges(item)}</div></article>'
        for item in data['leadership']
    ) or '<p class="muted-text">Nothing here yet.</p>'
    sections = {
        'tags': ''.join(f'<span class="tag">{esc(tag)}</span>' for tag in profile['tags']),
        'bio': esc(profile['bio']),
        'contacts': '\n'.join(contacts),
        'projects': cards(data['projects'], 'project'),
        'competitions': cards(data['competitions'], 'competition'),
        'leadership': leadership,
        'vision': '\n'.join(f'<p>{esc(text)}</p>' for text in data['vision']['paragraphs']),
    }
    for name, markup in sections.items():
        marker = f'<!-- portfolio:{name} -->'
        if template.count(marker) != 1:
            raise ValueError(f'Expected exactly one {marker}')
        template = template.replace(marker, markup)
    for name, heading in data.get('sectionHeadings', {}).items():
        if name not in ('projects', 'competitions', 'leadership', 'vision'):
            continue
        template, count = re.subn(
            rf'(<section class="section" id="{name}">\s*<h2>).*?(</h2>)',
            lambda m: m[1] + esc(heading) + m[2], template, count=1,
        )
        if count != 1:
            raise ValueError(f'Missing section heading: {name}')

    origin = '__SITE_URL__'
    person_id = f'{origin}/#person'
    site_id = f'{origin}/#website'
    page_id = f'{origin}/#profile'
    description = f'{profile["name"]}: {profile["bio"]}'
    graph = {
        '@context': 'https://schema.org',
        '@graph': [
            {
                '@type': 'Person', '@id': person_id,
                'name': profile['name'], 'alternateName': ['Himel', 'hello2himel'],
                'description': profile['bio'], 'url': f'{origin}/',
                'image': f'{origin}/res/og-image.jpg',
                'mainEntityOfPage': {'@id': page_id},
                'knowsAbout': profile['tags'],
                'sameAs': [c['url'] for c in profile['contacts']
                           if c.get('type') in ('github', 'telegram')],
            },
            {
                '@type': 'WebSite', '@id': site_id,
                'name': profile['name'], 'alternateName': 'hello2himel',
                'url': f'{origin}/', 'inLanguage': 'en',
                'author': {'@id': person_id},
            },
            {
                '@type': 'ProfilePage', '@id': page_id,
                'name': f'{profile["name"]} | Astrophysics & Open-Source Projects',
                'url': f'{origin}/', 'description': description, 'inLanguage': 'en',
                'mainEntity': {'@id': person_id}, 'isPartOf': {'@id': site_id},
            },
        ],
    }
    # Escaping '<' prevents data containing '</script>' from ending JSON-LD.
    schema = json.dumps(graph, ensure_ascii=False, indent=2).replace('<', r'\u003c')
    template = template.replace('__PROFILE_SCHEMA__', schema)
    template = template.replace('__PROFILE_DESCRIPTION__', esc(description))
    template = template.replace('<h1>Himel Das</h1>', f'<h1>{esc(profile["name"])}</h1>')
    template = re.sub(r'  <noscript>.*?</noscript>\n', '', template)
    template = template.replace('  <script src="/js/portfolio-preview.js" defer></script>\n', '')
    return template.replace('id="main-content"', 'id="main-content" data-portfolio-rendered="true"', 1)


if __name__ == '__main__':
    data = json.loads((ROOT / 'res/data.json').read_text())
    target = ROOT / 'public/index.html'
    target.write_text(render(data, target.read_text()))
    print('portfolio: rendered profile, projects, competitions, leadership, vision and JSON-LD')
