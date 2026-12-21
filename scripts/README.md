# Portfolio rendering and discovery

Run `./build.sh` with Python 3 and Hugo 0.123.7 available, then run
`python3 scripts/test_portfolio.py`. Output is in `public/`.

`res/data.json` remains the source of portfolio content. The build renders its
English text into the existing HTML layout and generates matching Person,
ProfilePage and WebSite JSON-LD. Edit that data and rebuild to publish updates.
Production pages do not fetch the data at runtime. Direct source previews still
use the existing JavaScript renderer. If changing card markup, keep
`render_portfolio.py` and the rendering functions in `js/scripts.js` aligned.

The homepage title describes existing interests, and descriptions come from the
visible biography. Identity links use existing GitHub and Telegram contacts.
No new credentials, awards, affiliations or content claims are introduced.
The root sitemap uses `/`, matching the canonical URL and `/index.html` redirect.
Homepage modification dates follow Git history of the template, data and renderer.
Blog sources and generated blog files are unchanged by this work.

AI search visibility depends on discoverable, indexable content and accurate
identity information. Existing `User-agent: *` access includes search crawlers;
no extra allow groups, training-policy changes or `llms.txt` are needed here.
These changes do not guarantee ranking for “Himel” or citations in AI answers.

After deployment, the site owner can submit `/sitemap.xml` and request homepage
indexing through Google Search Console and Bing Webmaster Tools. Review indexing
and search performance there. No verification tokens are invented by the build.

Official guidance reviewed:
- https://developers.google.com/search/docs/fundamentals/ai-optimization-guide
- https://www.bing.com/webmasters/help/webmaster-guidelines-30fba23a
- https://developers.openai.com/api/docs/bots
- https://developers.google.com/search/docs/appearance/structured-data/profile-page
