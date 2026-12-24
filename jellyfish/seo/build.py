#!/usr/bin/env python3
"""Build Jellyfish's service pages and guides from seo/pages/*.json.

    python3 seo/build.py                      # check every page, then write the HTML
    python3 seo/build.py --check              # check only, write nothing
    python3 seo/build.py --sample FILE.json OUT.html   # one page, written elsewhere, for a preview
    python3 seo/build.py --preview DIR        # a copy of the whole site in DIR, with the held pages in it too

Pages are in seo/pages/, the parts added to index, aftercare and gift are in seo/extend/, and the studio's
facts (prices, hours, ages) are in seo/facts.json: [[mini_price]] in a text takes its value from there, and a
fact with no value yet shows as a marked gap. A page with "hold", or with a fact in "needs_before_live" that is
still empty, is not published, and links to it are written as plain words until it is.

The header, menu, closing block and footer are taken from aftercare.html, so a change there reaches the
built pages on the next run. Nothing is written if a check fails. How to add a page, and how the site is
opened to Google once it has its own domain, is in seo/README.md.
"""
import hashlib
import html
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEO = ROOT / "seo"
SITE = json.loads((SEO / "site.json").read_text(encoding="utf-8"))
BASE = SITE["base_url"]
OPEN = SITE["open_to_search"]
SHELL = "aftercare.html"
FACTS = json.loads((SEO / "facts.json").read_text(encoding="utf-8"))
UNPUBLISHED = set()       # files of the pages held back in this run

MIN_WORDS = 250          # words of real copy (lead + summary + sections), FAQ not counted; Hebrew says in 250 what English says in 350
MIN_FAQ = 4
MAX_SIMILARITY = 0.12    # share of 4-word phrases a page may have in common with another page
TITLE_MAX = 70
DESC_RANGE = (110, 170)
REQUIRED = ["slug", "kind", "primary_keyword", "title", "description", "h1", "kicker", "crumb", "lead", "summary",
            "image", "whatsapp_text", "button", "sections", "faq", "lastmod"]
KINDS = ("service", "guide")
# GitHub Pages still serves this folder at the old address: whoever comes there is sent to the same page at the new one.
MOVED = '<script>location.hostname==="ofir1233.github.io"&&location.replace("%s"+location.pathname.replace(/^\\/jellyfish\\/?/,"")+location.search+location.hash)</script><!-- moved -->\n' % BASE

# ---------------------------------------------------------------- text helpers

LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
BOLD = re.compile(r"\*\*([^*]+)\*\*")
TOKEN = re.compile(r"\[\[(\w+)\]\]")
HOLE = re.compile(r"\[([^\]]+)\](?!\()")   # [something still missing]: shown marked, and blocks opening to Google


def esc(s):
    return html.escape(s, quote=True)


def fact(name, lang):
    if name not in FACTS:
        sys.exit(f"[[{name}]] is not in seo/facts.json")
    f, tail = FACTS[name], "_en" if lang == "en" else ""
    if tail and f["value"] and not f.get("value_en"):
        sys.exit(f"seo/facts.json: {name} has a value but no value_en, and the English page uses it")
    return f["value" + tail] or f'[{f["label" + tail]}]'


def fill(x, lang="he"):
    """Put the studio's facts in place of their tokens, and take out links to pages that are held back."""
    if isinstance(x, str):
        x = TOKEN.sub(lambda m: fact(m.group(1), lang), x)
        return LINK.sub(lambda m: m.group(1) if m.group(2).split("#")[0] in UNPUBLISHED else m.group(0), x)
    if isinstance(x, dict):
        return {k: fill(v, lang) for k, v in x.items()}
    return [fill(v, lang) for v in x] if isinstance(x, list) else x


def held(p):
    """Why a page is not published yet, or an empty string."""
    missing = [FACTS[t]["label"] for t in p.get("needs_before_live", []) if not FACTS[t]["value"]]
    return p.get("hold") or (("missing: " + ", ".join(missing)) if missing else "")


def inline(text):
    """Escape text; [words](href) becomes a link, **words** bold, [missing fact] a marked gap."""
    links = []

    def keep(m):
        label, href = m.group(1), m.group(2)
        attrs = ' target="_blank" rel="noopener"' if href.startswith("http") else ""
        links.append(f'<a href="{esc(href)}"{attrs}>{esc(label)}</a>')
        return f"\x00{len(links) - 1}\x00"

    out = BOLD.sub(r"<strong>\1</strong>", esc(LINK.sub(keep, text)))
    out = HOLE.sub(r'<span class="ph">[\1]</span>', out)
    return re.sub("\x00(\\d+)\x00", lambda m: links[int(m.group(1))], out)


def plain(text):
    return BOLD.sub(r"\1", LINK.sub(r"\1", text))


def table(lines):
    rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in lines]
    head, body = rows[0], rows[2:]
    out = ['      <div class="tbl" tabindex="0" role="region" aria-label="%s"><table>' % esc(plain(" / ".join(c for c in head if c))),
           "        <thead><tr>" + "".join(f'<th scope="col">{inline(c)}</th>' if c else "<td></td>" for c in head) + "</tr></thead>", "        <tbody>"]
    for r in body:
        out.append("          <tr>" + "".join(f'<th scope="row">{inline(c)}</th>' if i == 0 and c else f"<td>{inline(c)}</td>" for i, c in enumerate(r)) + "</tr>")
    return "\n".join(out + ["        </tbody>", "      </table></div>"])


def blocks(body):
    """A section body is a list of strings: a paragraph, "- " lines (a list), "1. " lines (a numbered list) or "| " lines (a table)."""
    out = []
    for b in body:
        lines = [l.strip() for l in b.strip().split("\n") if l.strip()]
        numbered = [re.match(r"(\d+)\. (.*)", l) for l in lines]
        if lines and all(l.startswith("- ") for l in lines):
            out.append("      <ul>\n" + "\n".join(f"        <li>{inline(l[2:])}</li>" for l in lines) + "\n      </ul>")
        elif lines and all(numbered):
            first = int(numbered[0].group(1))
            start = f' start="{first}"' if first != 1 else ""
            out.append(f"      <ol{start}>\n" + "\n".join(f"        <li>{inline(m.group(2))}</li>" for m in numbered) + "\n      </ol>")
        elif len(lines) > 2 and all(l.startswith("|") for l in lines):
            out.append(table(lines))
        else:
            out.append(f"      <p>{inline(' '.join(lines))}</p>")
    return "\n".join(out)


def section_html(s, level="h2"):
    return f'      <{level}>{esc(s["h2"])}</{level}>\n{blocks(s["body"])}'


def faq_html(faq):
    return "\n".join(f'      <details><summary>{esc(plain(f["q"]))}</summary><p>{inline(f["a"])}</p></details>' for f in faq)


def words(text):
    return re.findall(r"[\w֐-׿'\"׳״-]+", text)


def shingles(text, n=4):
    w = [x.lower() for x in words(text)]
    return {" ".join(w[i:i + n]) for i in range(len(w) - n + 1)}


def strip_tags(s):
    return html.unescape(re.sub(r"<[^>]+>", " ", s))


def main_copy(src):
    m = re.search(r"<main[^>]*>(.*?)</main>", src, re.S)
    return strip_tags(re.sub(r'<div class="faq">.*?</div>', " ", m.group(1), flags=re.S)) if m else ""


def copy_of(p):
    return " ".join([p["lead"], plain(p["summary"])] + [plain(b) for s in p["sections"] for b in [s["h2"]] + s["body"]])


def image(p):
    """(path with its version, width, height) of the page's photograph."""
    from PIL import Image
    f = ROOT / p["image"]["src"]
    with Image.open(f) as im:
        w, h = im.size
    return f'{p["image"]["src"]}?v={hashlib.md5(f.read_bytes()).hexdigest()[:8]}', w, h

# ---------------------------------------------------------------- rendering


def ld_json(p):
    url = BASE + p["slug"] + ".html"
    img = BASE + p["image"]["src"]
    studio = {"@id": BASE + "#studio"}
    lang = p.get("lang", "he")
    graph = [{
        "@type": "WebPage", "@id": url, "url": url, "name": p["title"], "description": p["description"],
        "inLanguage": lang, "about": studio, "primaryImageOfPage": img, "dateModified": p["lastmod"],
        "speakable": {"@type": "SpeakableSpecification", "cssSelector": ["h1", "[data-answer]"]},
        "breadcrumb": {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Jellyfish Tattoo", "item": BASE},
            {"@type": "ListItem", "position": 2, "name": p["crumb"], "item": url}]},
    }]
    if p["kind"] == "guide":
        graph.append({"@type": "Article", "@id": url + "#article", "headline": p["h1"], "description": p["description"],
                      "inLanguage": lang, "image": img, "dateModified": p["lastmod"], "mainEntityOfPage": {"@id": url},
                      "author": studio, "publisher": studio})
    else:
        graph.append({"@type": "Service", "@id": url + "#service", "name": p.get("service_name") or p["crumb"],
                      "description": p["description"], "provider": studio, "image": img, "url": url,
                      "areaServed": [{"@type": "City", "name": n} for n in p.get("area_served", ["Be'er Sheva" if lang == "en" else "באר שבע"])]})
    graph += faq_ld(p["faq"], url)
    return as_ld(graph)


def as_ld(graph):
    return json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def faq_ld(faq, url):
    """An answer with a gap in it is not told to Google."""
    qs = [f for f in faq if not HOLE.search(f["a"])]
    return [{"@type": "FAQPage", "@id": url + "#faq", "mainEntity": [
        {"@type": "Question", "name": plain(f["q"]), "acceptedAnswer": {"@type": "Answer", "text": plain(f["a"])}} for f in qs]}] if qs else []


def button(p, big=False):
    icon = re.search(r'<svg class="wa-ico".*?</svg>', (ROOT / SHELL).read_text(encoding="utf-8"), re.S).group(0)
    return (f'<a class="btn btn--book{" btn--lg" if big else ""} js-wa" data-wa="{esc(p.get("whatsapp_kind", "site"))}" '
            f'data-wa-text="{esc(p["whatsapp_text"])}" href="https://wa.me/972525659677">{icon}{esc(p["button"])}</a>')


WORDS = {
    "he": {"where": "מיקום באתר", "home": "ראשי", "work": "לעבודות", "short": "בקצרה.", "updated": "עודכן ב-", "sources": "מקורות:",
           "faq": "שאלתם. ענינו.", "ask": "לא מצאתם תשובה? כתבו לנו בוואטסאפ.", "more": "עוד אצלנו."},
    "en": {"where": "Breadcrumb", "home": "Home", "work": "See our work", "short": "In short.", "updated": "Updated ", "sources": "Sources:",
           "faq": "Questions.", "ask": "Something missing? Write to us on WhatsApp.", "more": "More from us."},
}


def link_of(r, names=None):
    """A related page is its address, or [address, its own words]."""
    return tuple(r) if isinstance(r, list) else (r, (names or {}).get(r, r))


def related_of(p, names):
    """The pages to offer at the end: the ones named in the JSON, else the first ones the text itself links to."""
    if p.get("related"):
        return [r for r in p["related"] if link_of(r)[0] not in UNPUBLISHED]
    seen = []
    for t in strings([p["summary"], p["sections"], p["faq"]]):
        for m in LINK.finditer(t):
            h = m.group(2)
            if h in names and h not in seen and h != p["slug"] + ".html":
                seen.append(h)
    return (seen + [h for h in ("gift.html", "aftercare.html") if h not in seen])[:5]


def main_html(p, names):
    w_ = WORDS[p.get("lang", "he")]
    src, w, h = image(p)
    facts = "\n".join(f"          <div><dt>{esc(k)}</dt><dd>{inline(v)}</dd></div>" for k, v in p.get("facts", []))
    facts = f'\n        <dl class="facts facts--he">\n{facts}\n        </dl>' if facts else ""
    sections = "\n".join(section_html(s) for s in p["sections"])
    faq = faq_html(p["faq"])
    related = "\n".join(f'      <li><a href="{esc(h)}">{esc(n)}</a></li>' for h, n in (link_of(r, names) for r in related_of(p, names)))
    sources = f'\n      <p class="small muted-on-paper"><bdi>{w_["sources"]}</bdi> {esc(p["sources"])}</p>' if p.get("sources") else ""
    cap = p["image"].get("caption", "")
    figcaption = f'\n      <figcaption lang="en"><span>{esc(cap)}</span></figcaption>' if cap else ""
    return f"""<main id="main">
<header class="page-head page-head--artist" id="top">
  <div class="wrap head-grid">
    <div>
      <nav class="crumbs small" aria-label="{w_['where']}"><a href="./">{w_['home']}</a><span aria-hidden="true">/</span><span aria-current="page">{esc(p['crumb'])}</span></nav>
      <div class="kicker"><span lang="en" class="latin muted-on-paper">{esc(p['kicker'])}</span></div>
      <h1 class="display-xl">{esc(p['h1'])}</h1>
      <p class="lead">{inline(p['lead'])}</p>
      <div class="btn-row">
        {button(p, True)}
        <a class="btn btn--ghost btn--lg" href="./#work">{w_['work']}</a>
      </div>
    </div>
    <figure class="portrait">
      <img src="{src}" alt="{esc(p['image']['alt'])}" width="{w}" height="{h}" fetchpriority="high">{figcaption}
    </figure>
  </div>
</header>

<section class="band band--paper" aria-label="{esc(p['crumb'])}">
  <div class="wrap guide">
    <div class="guide__short">
      <h2>{w_['short']}</h2>
      <p data-answer>{inline(p['summary'])}</p>{facts}
    </div>
    <article class="prose">
{sections}{sources}
      <p class="small muted-on-paper">{w_['updated']}<time datetime="{p['lastmod']}">{'.'.join(str(int(x)) for x in reversed(p['lastmod'].split('-')))}</time></p>
    </article>
  </div>
</section>

<section class="band band--paper" id="faq" aria-labelledby="faq-h" style="padding-top:0">
  <div class="wrap faq-grid">
    <div class="faq-aside">
      <div class="kicker"><span lang="en" class="latin muted-on-paper">You asked. We answered.</span></div>
      <h2 class="display" id="faq-h">{w_['faq']}</h2>
      <p class="lead muted-on-paper" style="margin-top:-8px">{w_['ask']}</p>
      <div class="section-cta" style="margin-top:32px">{button(p)}</div>
    </div>
    <div class="faq">
{faq}
    </div>
  </div>
</section>

<section class="band band--blush" aria-labelledby="more-h">
  <div class="wrap split2">
    <div>
      <div class="kicker"><span lang="en" class="latin muted-on-paper">Read on</span></div>
      <h2 class="display" id="more-h">{w_['more']}</h2>
    </div>
    <ul class="guide__more">
{related}
    </ul>
  </div>
</section>
</main>"""


def set_one(src, pattern, new, what):
    out, n = re.subn(pattern, lambda m: new, src, count=1, flags=re.S)
    if not n:
        sys.exit(f"{SHELL}: could not find its {what}; the build reads the page's frame from there")
    return out


def render(p, names):
    s = re.sub(r"<!-- seo:head -->.*?<!-- /seo:head -->\n", "", (ROOT / SHELL).read_text(encoding="utf-8"), flags=re.S)
    url, t, d = BASE + p["slug"] + ".html", esc(p["title"]), esc(p["description"])
    s = set_one(s, r"<title>.*?</title>", f"<title>{t}</title>", "title")
    s = set_one(s, r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{d}">\n<link rel="canonical" href="{url}">', "description")
    s = set_one(s, r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{t}">', "og:title")
    s = set_one(s, r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{d}">', "og:description")
    s = set_one(s, r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{url}">', "og:url")
    s = s.replace("<head>", f'<head>\n<!-- Built by seo/build.py from seo/pages/{p["slug"]}.json. Edit the JSON, not this file. -->', 1)
    s = set_one(s, r"</head>", f'<script type="application/ld+json">{ld_json(p)}</script>\n</head>', "head")
    s = set_one(s, r'<div class="site site--page"', '<div class="site site--page site--guide"', "wrapper")
    s = s.replace('<a href="aftercare.html" aria-current="page">', '<a href="aftercare.html">')
    s = set_one(s, r"<main id=\"main\">.*?</main>", main_html(p, names), "main part")
    return english(s, p) if p.get("lang") == "en" else s


def english(s, p):
    """The English page: the frame's words from seo/english.json, left to right, without the Hebrew mailing list."""
    s = re.sub(r'<div class="nlbar".*?</div>\n\n?', "", s, flags=re.S)
    s = re.sub(r'<dialog class="nl".*?</dialog>\n\n?', "", s, flags=re.S)
    s = re.sub(r'  <!-- seo:pages -->.*?<!-- /seo:pages -->\n', "", s, flags=re.S)
    for he, en in json.loads((SEO / "english.json").read_text(encoding="utf-8")):
        if he not in s:
            sys.exit(f"seo/english.json: {he!r} is no longer in the page's frame")
        s = s.replace(he, en)
    s = s.replace('<html lang="he" dir="rtl">', '<html lang="en" dir="ltr">').replace('dir="rtl" lang="he">', 'dir="ltr" lang="en">', 1)
    # every booking button opens an English message
    s = re.sub(r'(<a class="[^"]*\bjs-wa\b[^"]*")(?![^>]*data-wa-text)', lambda m: f'{m.group(1)} data-wa-text="{esc(p["whatsapp_text"])}"', s)
    visible = re.sub(r"<!--.*?-->|<script.*?</script>", "", s, flags=re.S)
    left = {x for x in re.findall(r"[֐-׿][֐-׿ ]*", visible)} - {"עברית"}
    if left:
        sys.exit(f"{p['slug']}.html: Hebrew left in the English page: {sorted(left)[:12]}")
    return s

# ---------------------------------------------------------------- parts added to the hand made pages


def put(src, name, new, before, what):
    """Write a marked part, before the given text the first time and in its place afterwards."""
    part = f"<!-- seo:{name} -->{new}<!-- /seo:{name} -->\n"
    out, n = re.subn(rf"<!-- seo:{name} -->.*?<!-- /seo:{name} -->\n", lambda m: part, src, count=1, flags=re.S)
    if n:
        return out
    if before not in src:
        sys.exit(f"{what}: could not find where to add its {name} part")
    i = src.index(before)
    return src[:i] + part + src[i:]


def extend(x):
    """index, aftercare and gift keep their design; the search title, the description and the marked parts come from seo/extend/."""
    f = ROOT / x["file"]
    s = f.read_text(encoding="utf-8")
    t, d = esc(x["title"]), esc(x["description"])
    s = set_one(s, r"<title>.*?</title>", f"<title>{t}</title>", "title")
    s = set_one(s, r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{d}">', "description")
    s = set_one(s, r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{t}">', "og:title")
    s = set_one(s, r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{d}">', "og:description")
    url = BASE + ("" if x["file"] == "index.html" else x["file"])
    s = put(s, "head", f'<link rel="canonical" href="{url}"><script type="application/ld+json">{as_ld(faq_ld(x["faq"], url))}</script>', "</head>", x["file"])
    short = f'\n    <div class="guide__short">\n      <h2>בקצרה.</h2>\n      <p data-answer>{inline(x["summary"])}</p>\n    </div>' if x.get("summary") else ""
    sections = "\n".join(section_html(c) for c in x["sections"])
    sources = f'\n      <p class="small muted-on-paper"><bdi>מקורות:</bdi> {esc(x["sources"])}</p>' if x.get("sources") else ""
    if x["file"] == "index.html":
        links, about = x["sections"]
        rows = []
        for line in links["body"][0].split("\n"):
            m = re.match(r"- \*\*(.+?):\*\* (.*)", line)
            if m:
                items = [f'<a href="{esc(h)}">{esc(l)}</a>' for l, h in LINK.findall(m.group(2))]
                if items:
                    rows.append(f'      <div><dt>{esc(m.group(1))}</dt><dd>{"".join(items)}</dd></div>')
        if (ROOT / "en.html").exists():
            rows.append('      <div lang="en"><dt>English</dt><dd><a href="en.html"><bdi>Tattoo and piercing in Be\'er Sheva</bdi></a></dd></div>')
        body = f"""
<section class="band band--blush" id="find" aria-labelledby="find-h">
  <div class="wrap">
    <div class="kicker"><span lang="en" class="latin muted-on-paper">Find yours</span></div>
    <h2 class="display" id="find-h">{esc(links["h2"])}.</h2>
    <dl class="find">
{chr(10).join(rows)}
    </dl>
  </div>
</section>

<section class="band band--paper" aria-labelledby="city-h">
  <div class="wrap split2">
    <h2 class="display" id="city-h">{esc(about["h2"])}.</h2>
    <div class="prose">
{blocks(about["body"])}
    </div>
  </div>
</section>

"""
        s = put(s, "body", body, "<!-- FAQ -->", x["file"])
        s = put(s, "faq", "\n" + faq_html(x["faq"]) + "\n", "    </div>\n  </div>\n</section>\n\n<section class=\"statement statement--mark\"", x["file"])
    else:
        body = f"""
<section class="band band--paper" aria-label="{esc(x["label"])}">
  <div class="wrap guide">{short}
    <article class="prose">
{sections}{sources}
    </article>
  </div>
</section>

<section class="band band--paper" id="faq" aria-labelledby="faq-h" style="padding-top:0">
  <div class="wrap faq-grid">
    <div class="faq-aside">
      <div class="kicker"><span lang="en" class="latin muted-on-paper">You asked. We answered.</span></div>
      <h2 class="display" id="faq-h">שאלתם. ענינו.</h2>
    </div>
    <div class="faq">
{faq_html(x["faq"])}
    </div>
  </div>
</section>

"""
        s = put(s, "body", body, x["before"], x["file"])
    if s != f.read_text(encoding="utf-8"):
        f.write_text(s, encoding="utf-8")
        print("extended", x["file"])

# ---------------------------------------------------------------- checks


def said(word, text):
    """Is the word in the text, also with a Hebrew prefix (ב, ה, ל...)?"""
    return re.search(rf"(?<![\w])[בהלוכמש]{{0,2}}{re.escape(word)}(?![\w])", text, re.I) is not None


def check(pages):
    errors = []
    own = {p.get("slug", "?") + ".html" for p in pages}
    others = {f.name: f.read_text(encoding="utf-8") for f in ROOT.glob("*.html") if f.name not in own and f.name != "404.html"}
    seen_kw = {h["primary"]: h["path"] for h in SITE["handmade_pages"] if h["primary"]}
    seen_meta = {}
    for name, src in others.items():
        for tag in (r"<title>(.*?)</title>", r"<h1[^>]*>(.*?)</h1>", r'name="description" content="(.*?)"'):
            m = re.search(tag, src, re.S)
            if m:
                seen_meta[strip_tags(m.group(1)).strip()] = name
    corpus = {n: shingles(main_copy(re.sub(r"<!-- seo:body -->.*?<!-- /seo:body -->", "", s, flags=re.S))) for n, s in others.items()}

    for p in pages:
        name = p.get("slug", "?") + ".html"

        def e(msg):
            errors.append(f"{name}: {msg}")
        missing = [k for k in REQUIRED if not p.get(k)]
        if missing:
            e("missing fields: " + ", ".join(missing))
            continue
        if p["kind"] not in KINDS:
            e(f'kind is "{p["kind"]}"; it must be one of {", ".join(KINDS)}')
        kw, copy, summary = p["primary_keyword"], copy_of(p), plain(p["summary"])
        if kw in seen_kw:
            e(f'the search phrase "{kw}" already belongs to {seen_kw[kw]}: two pages on one phrase compete with each other')
        seen_kw[kw] = name
        for field, text in (("title or main heading", p["title"] + " " + p["h1"]), ("text", copy + " " + " ".join(f["q"] for f in p["faq"]))):
            absent = [w for w in kw.split() if not said(w, text)]
            if absent:
                print(f'note: {name}: "{" ".join(absent)}" of the search phrase "{kw}" is not in the {field}')
        if len(p["title"]) > TITLE_MAX:
            e(f"title is {len(p['title'])} characters; Google cuts it after about {TITLE_MAX}")
        if not DESC_RANGE[0] <= len(p["description"]) <= DESC_RANGE[1]:
            e(f"description is {len(p['description'])} characters; keep it {DESC_RANGE[0]}-{DESC_RANGE[1]}")
        for field in ("title", "h1", "description"):
            if p[field] in seen_meta:
                e(f"{field} is the same as on {seen_meta[p[field]]}")
            seen_meta[p[field]] = name
        n = len(words(copy))
        if n < MIN_WORDS:
            e(f"only {n} words of copy (lead, summary, sections); write at least {MIN_WORDS} so the page is not thin")
        sw = len(words(summary))
        if not 25 <= sw <= 90:
            e(f"summary is {sw} words; keep it 25-90, a direct answer an AI assistant can quote")
        if len(p["faq"]) < MIN_FAQ:
            e(f"only {len(p['faq'])} questions; add at least {MIN_FAQ}")
        sh = shingles(copy)
        for other, osh in corpus.items():
            if sh and osh:
                common = len(sh & osh) / min(len(sh), len(osh))
                if common > MAX_SIMILARITY:
                    e(f"{common:.0%} of its phrases also appear on {other}; rewrite it in its own words")
        corpus[name] = sh
        if not (ROOT / p["image"]["src"]).exists():
            e(f"image {p['image']['src']} not found")
        text = json.dumps(p, ensure_ascii=False)
        for href in [m.group(2) for m in LINK.finditer(text)] + [link_of(r)[0] for r in p.get("related", [])]:
            if href.startswith(("http", "tel:", "#")):
                continue
            target = href.split("#")[0]
            if target not in ("", "./") and target not in own and not (ROOT / target).exists():
                e(f"link to {href}: no such page")
        if OPEN and any(HOLE.search(x) for x in strings(p)):
            e("still has a [missing fact]; the site is open to Google, so fill it or take it out")
    if OPEN:
        for name, src in others.items():
            if 'class="ph"' in src or 'class="draft-note"' in src:
                errors.append(f"{name}: still shows a [missing fact] or a draft note; fill them before the site opens to Google")
    return errors


def strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from strings(v)

# ---------------------------------------------------------------- the whole site


def link_names(pages):
    names = {h["path"]: h["name"] for h in SITE["handmade_pages"]}
    names.update({"./#styles": "סגנונות", "./#book": "איך קובעים", "./#work": "עבודות מהסטודיו", "./#piercing": "פירסינג", "./#artists": "האמנים"})
    names.update({p["slug"] + ".html": p["crumb"] for p in pages})
    return names


def update_pages(pages):
    """In every page: the footer row that leads to the built pages, the address, and whether Google may list it."""
    row = ""
    if pages:
        links = "".join(f'<li><a href="{p["slug"]}.html">{esc(p["crumb"])}</a></li>' for p in pages if p.get("lang") != "en")
        links += "".join(f'<li><a href="{p["slug"]}.html" lang="en" dir="ltr">{esc(p["crumb"])}</a></li>' for p in pages if p.get("lang") == "en")
        row = f'  <!-- seo:pages --><nav class="wrap footer__pages" aria-label="שירותים ומדריכים"><ul>{links}</ul></nav><!-- /seo:pages -->\n'
    for f in sorted(ROOT.glob("*.html")):
        if f.name in {p["slug"] + ".html" for p in pages if p.get("lang") == "en"}:
            continue
        src = f.read_text(encoding="utf-8")
        new = re.sub(r"  <!-- seo:pages -->.*?<!-- /seo:pages -->\n", "", src, flags=re.S)
        new = new.replace('  <div class="wrap footer__base', row + '  <div class="wrap footer__base', 1)
        new = new.replace(SITE.get("old_base_url") or BASE, BASE)
        new = re.sub(r"<script>[^\n]*</script><!-- moved -->\n", "", new)
        if SITE.get("old_base_url"):
            new = new.replace('<meta charset="utf-8">\n', '<meta charset="utf-8">\n' + MOVED, 1)
        new = re.sub(r'<meta name="robots" content="[^"]*">',
                     f'<meta name="robots" content="{"index, follow, max-image-preview:large" if OPEN and f.name != "404.html" else "noindex"}">', new)
        if new != src:
            f.write_text(new, encoding="utf-8")
            print("updated", f.name)


def write_manifest(pages, planned):
    """seo/manifest.json: the pages the studio's dashboard follows one by one."""
    out = [dict(h, secondary=[], src="hand") for h in SITE["handmade_pages"]]
    out += [{"path": p["slug"] + ".html", "name": p["crumb"], "kind": p["kind"], "primary": p["primary_keyword"],
             "secondary": p.get("secondary_keywords", []), "geo_question": p.get("geo_question", ""),
             "lastmod": p["lastmod"], "src": "build"} for p in pages]
    (ROOT / "seo" / "manifest.json").write_text(json.dumps({"site": BASE, "pages": out, "planned": planned}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def write_search_files(pages):
    """sitemap.xml, robots.txt and llms.txt exist only while the site is open to Google."""
    files = [ROOT / n for n in ("sitemap.xml", "robots.txt", "llms.txt")]
    if not OPEN:
        for f in files:
            f.unlink(missing_ok=True)
        return
    rows = [f"  <url><loc>{BASE}</loc></url>"] + [f"  <url><loc>{BASE}{h['path']}</loc></url>" for h in SITE["handmade_pages"]]
    rows += [f"  <url><loc>{BASE}{p['slug']}.html</loc><lastmod>{p['lastmod']}</lastmod></url>" for p in pages]
    files[0].write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(rows) + "\n</urlset>\n", encoding="utf-8")
    files[1].write_text(f"User-agent: *\nAllow: /\n\nSitemap: {BASE}sitemap.xml\n", encoding="utf-8")
    home = re.search(r'name="description" content="(.*?)"', (ROOT / "index.html").read_text(encoding="utf-8")).group(1)
    lines = [f"- [{h['name']}]({BASE}{h['path']})" for h in SITE["handmade_pages"]]
    lines += [f"- [{p['crumb']}]({BASE}{p['slug']}.html): {plain(p['summary'])}" for p in pages]
    files[2].write_text(f"# Jellyfish Tattoo\n\n> {html.unescape(home)}\n\n## דפים\n\n" + "\n".join(lines) + "\n", encoding="utf-8")


def load(f):
    p = json.loads(f.read_text(encoding="utf-8"))
    if p.get("slug") != f.stem.lstrip("_"):
        sys.exit(f'{f.name}: slug must be "{f.stem}" (the file name)')
    return p


def main():
    global ROOT
    preview = Path(sys.argv[sys.argv.index("--preview") + 1]) if "--preview" in sys.argv else None
    if preview:
        shutil.copytree(ROOT, preview, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".git"))
        ROOT = preview
    pages = [load(f) for f in sorted((SEO / "pages").glob("*.json"))]
    sample = None
    if "--sample" in sys.argv:
        i = sys.argv.index("--sample")
        sample, out = load(Path(sys.argv[i + 1])), Path(sys.argv[i + 2])
        pages = [p for p in pages if p["slug"] != sample["slug"]] + [sample]
    waiting = [] if preview or sample else [p for p in pages if held(p)]
    for p in waiting:
        UNPUBLISHED.add(p["slug"] + ".html")
        print(f"held: {p['slug']}.html ({held(p)})")
    pages = [fill(p, p.get("lang", "he")) for p in pages if p not in waiting]
    pages.sort(key=lambda p: (p.get("order", 99), p["slug"]))
    parts = [fill(json.loads(f.read_text(encoding="utf-8"))) for f in sorted((SEO / "extend").glob("*.json"))]
    errors = check(pages)
    if OPEN:
        errors += [f"{x['file']}: still has a [missing fact]" for x in parts if any(HOLE.search(t) for t in strings(x))]
    if errors:
        print("\n".join("error: " + x for x in errors))
        sys.exit(f"\n{len(errors)} problem(s). Nothing was written.")
    print(f"{len(pages)} page(s) passed the checks.")
    if sample:
        out.write_text(render(pages[-1] if pages[-1]["slug"] == sample["slug"] else next(p for p in pages if p["slug"] == sample["slug"]), link_names(pages)), encoding="utf-8")
        return
    if "--check" in sys.argv:
        return
    for name in UNPUBLISHED:                     # held back after it was already written: take the file down
        (ROOT / name).unlink(missing_ok=True)
    for p in pages:                              # first, so that links between the pages are found
        (ROOT / f"{p['slug']}.html").touch()
    for x in parts:
        extend(x)
    update_pages(pages)                          # the frame gets its footer row before the pages are drawn from it
    for p in pages:
        (ROOT / f"{p['slug']}.html").write_text(render(p, link_names(pages)), encoding="utf-8")
        print("wrote", p["slug"] + ".html")
    update_pages(pages)
    write_manifest(pages, SITE["planned"] + [{"path": p["slug"] + ".html", "name": p["crumb"], "primary": p["primary_keyword"], "why": held(p)} for p in waiting])
    write_search_files(pages)


if __name__ == "__main__":
    main()
