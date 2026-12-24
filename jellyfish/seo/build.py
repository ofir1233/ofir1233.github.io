#!/usr/bin/env python3
"""Build Jellyfish's service pages and guides from seo/pages/*.json.

    python3 seo/build.py                      # check every page, then write the HTML
    python3 seo/build.py --check              # check only, write nothing
    python3 seo/build.py --sample FILE.json OUT.html   # one page, written elsewhere, for a preview

The header, menu, closing block and footer are taken from aftercare.html, so a change there reaches the
built pages on the next run. Nothing is written if a check fails. How to add a page, and how the site is
opened to Google once it has its own domain, is in seo/README.md.
"""
import hashlib
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEO = ROOT / "seo"
SITE = json.loads((SEO / "site.json").read_text(encoding="utf-8"))
BASE = SITE["base_url"]
OPEN = SITE["open_to_search"]
SHELL = "aftercare.html"

MIN_WORDS = 350          # words of real copy (lead + summary + sections), FAQ not counted
MIN_FAQ = 4
MAX_SIMILARITY = 0.12    # share of 4-word phrases a page may have in common with another page
TITLE_MAX = 70
DESC_RANGE = (110, 170)
REQUIRED = ["slug", "kind", "primary_keyword", "title", "description", "h1", "kicker", "crumb", "lead", "summary",
            "image", "whatsapp_text", "button", "sections", "faq", "related", "lastmod"]
KINDS = ("service", "guide")

# ---------------------------------------------------------------- text helpers

LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
BOLD = re.compile(r"\*\*([^*]+)\*\*")
HOLE = re.compile(r"\[([^\]]+)\](?!\()")   # [something still missing]: shown marked, and blocks opening to Google


def esc(s):
    return html.escape(s, quote=True)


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


def blocks(body):
    """A section body is a list of strings: a paragraph, or lines starting with "- " (a list)."""
    out = []
    for b in body:
        lines = [l.strip() for l in b.strip().split("\n") if l.strip()]
        if lines and all(l.startswith("- ") for l in lines):
            out.append("      <ul>\n" + "\n".join(f"        <li>{inline(l[2:])}</li>" for l in lines) + "\n      </ul>")
        else:
            out.append(f"      <p>{inline(' '.join(lines))}</p>")
    return "\n".join(out)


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
    graph = [{
        "@type": "WebPage", "@id": url, "url": url, "name": p["title"], "description": p["description"],
        "inLanguage": "he", "about": studio, "primaryImageOfPage": img, "dateModified": p["lastmod"],
        "speakable": {"@type": "SpeakableSpecification", "cssSelector": ["h1", "[data-answer]"]},
        "breadcrumb": {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Jellyfish Tattoo", "item": BASE},
            {"@type": "ListItem", "position": 2, "name": p["crumb"], "item": url}]},
    }]
    if p["kind"] == "guide":
        graph.append({"@type": "Article", "@id": url + "#article", "headline": p["h1"], "description": p["description"],
                      "inLanguage": "he", "image": img, "dateModified": p["lastmod"], "mainEntityOfPage": {"@id": url},
                      "author": studio, "publisher": studio})
    else:
        graph.append({"@type": "Service", "@id": url + "#service", "name": p["service_name"],
                      "description": p["description"], "provider": studio, "image": img, "url": url,
                      "areaServed": [{"@type": "City", "name": n} for n in p.get("area_served", ["באר שבע"])]})
    # an answer with a gap in it is not told to Google
    qs = [f for f in p["faq"] if not HOLE.search(f["a"])]
    if qs:
        graph.append({"@type": "FAQPage", "@id": url + "#faq", "mainEntity": [
            {"@type": "Question", "name": plain(f["q"]), "acceptedAnswer": {"@type": "Answer", "text": plain(f["a"])}} for f in qs]})
    return json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def button(p, big=False):
    icon = re.search(r'<svg class="wa-ico".*?</svg>', (ROOT / SHELL).read_text(encoding="utf-8"), re.S).group(0)
    return (f'<a class="btn btn--book{" btn--lg" if big else ""} js-wa" data-wa="{esc(p.get("whatsapp_kind", "site"))}" '
            f'data-wa-text="{esc(p["whatsapp_text"])}" href="https://wa.me/972525659677">{icon}{esc(p["button"])}</a>')


def main_html(p, names):
    src, w, h = image(p)
    facts = "\n".join(f"          <div><dt>{esc(k)}</dt><dd>{inline(v)}</dd></div>" for k, v in p.get("facts", []))
    facts = f'\n        <dl class="facts facts--he">\n{facts}\n        </dl>' if facts else ""
    sections = "\n".join(f'      <h2>{esc(s["h2"])}</h2>\n{blocks(s["body"])}' for s in p["sections"])
    faq = "\n".join(f'      <details><summary>{esc(plain(f["q"]))}</summary><p>{inline(f["a"])}</p></details>' for f in p["faq"])
    related = "\n".join(f'      <li><a href="{esc(r)}">{esc(names[r])}</a></li>' for r in p["related"])
    cap = p["image"].get("caption", "")
    figcaption = f'\n      <figcaption lang="en"><span>{esc(cap)}</span></figcaption>' if cap else ""
    return f"""<main id="main">
<header class="page-head page-head--artist" id="top">
  <div class="wrap head-grid">
    <div>
      <nav class="crumbs small" aria-label="מיקום באתר"><a href="./">ראשי</a><span aria-hidden="true">/</span><span aria-current="page">{esc(p['crumb'])}</span></nav>
      <div class="kicker"><span lang="en" class="latin muted-on-paper">{esc(p['kicker'])}</span></div>
      <h1 class="display-xl">{esc(p['h1'])}</h1>
      <p class="lead">{inline(p['lead'])}</p>
      <div class="btn-row">
        {button(p, True)}
        <a class="btn btn--ghost btn--lg" href="./#work">לעבודות</a>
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
      <h2>בקצרה.</h2>
      <p data-answer>{inline(p['summary'])}</p>{facts}
    </div>
    <article class="prose">
{sections}
      <p class="small muted-on-paper">עודכן ב-<time datetime="{p['lastmod']}">{'.'.join(str(int(x)) for x in reversed(p['lastmod'].split('-')))}</time></p>
    </article>
  </div>
</section>

<section class="band band--paper" id="faq" aria-labelledby="faq-h" style="padding-top:0">
  <div class="wrap faq-grid">
    <div class="faq-aside">
      <div class="kicker"><span lang="en" class="latin muted-on-paper">You asked. We answered.</span></div>
      <h2 class="display" id="faq-h">שאלתם. ענינו.</h2>
      <p class="lead muted-on-paper" style="margin-top:-8px">לא מצאתם תשובה? כתבו לנו בוואטסאפ.</p>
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
      <h2 class="display" id="more-h">עוד אצלנו.</h2>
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
    s = (ROOT / SHELL).read_text(encoding="utf-8")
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
    return s

# ---------------------------------------------------------------- checks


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
    corpus = {n: shingles(main_copy(s)) for n, s in others.items()}

    for p in pages:
        name = p.get("slug", "?") + ".html"

        def e(msg):
            errors.append(f"{name}: {msg}")
        missing = [k for k in REQUIRED if not p.get(k)]
        if p.get("kind") == "service" and not p.get("service_name"):
            missing.append("service_name")
        if missing:
            e("missing fields: " + ", ".join(missing))
            continue
        if p["kind"] not in KINDS:
            e(f'kind is "{p["kind"]}"; it must be one of {", ".join(KINDS)}')
        kw, copy, summary = p["primary_keyword"], copy_of(p), plain(p["summary"])
        if kw in seen_kw:
            e(f'the search phrase "{kw}" already belongs to {seen_kw[kw]}: two pages on one phrase compete with each other')
        seen_kw[kw] = name
        for field, text in (("title", p["title"]), ("h1", p["h1"]), ("summary", summary), ("lead or first section", p["lead"] + " ".join(p["sections"][0]["body"]))):
            if kw not in text:
                e(f'the search phrase "{kw}" is not in the {field}')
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
        if p["kind"] == "service" and len(p.get("facts", [])) < 3:
            e("add at least 3 facts (place, length, who it suits...)")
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
        for href in [m.group(2) for m in LINK.finditer(text)] + p["related"]:
            if href.startswith(("http", "tel:", "#")):
                continue
            target = href.split("#")[0]
            if target not in ("", "./") and target not in own and not (ROOT / target).exists():
                e(f"link to {href}: no such page")
        if len(p["related"]) < 2:
            e("link to at least 2 related pages")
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
    names.update({"./#mini": "מיני חמישי", "./#prices": "מחירים", "./#work": "עבודות מהסטודיו", "./#piercing": "פירסינג", "./#artists": "האמנים"})
    names.update({p["slug"] + ".html": p["crumb"] for p in pages})
    return names


def update_pages(pages):
    """In every page: the footer row that leads to the built pages, the address, and whether Google may list it."""
    row = ""
    if pages:
        links = "".join(f'<li><a href="{p["slug"]}.html">{esc(p["crumb"])}</a></li>' for p in pages)
        row = f'  <!-- seo:pages --><nav class="wrap footer__pages" aria-label="שירותים ומדריכים"><ul>{links}</ul></nav><!-- /seo:pages -->\n'
    for f in sorted(ROOT.glob("*.html")):
        src = f.read_text(encoding="utf-8")
        new = re.sub(r"  <!-- seo:pages -->.*?<!-- /seo:pages -->\n", "", src, flags=re.S)
        new = new.replace('  <div class="wrap footer__base', row + '  <div class="wrap footer__base', 1)
        new = new.replace(SITE.get("old_base_url") or BASE, BASE)
        new = re.sub(r'<meta name="robots" content="[^"]*">',
                     f'<meta name="robots" content="{"index, follow, max-image-preview:large" if OPEN and f.name != "404.html" else "noindex"}">', new)
        if new != src:
            f.write_text(new, encoding="utf-8")
            print("updated", f.name)


def write_manifest(pages):
    """seo/manifest.json: the pages the studio's dashboard follows one by one."""
    out = [dict(h, secondary=[], src="hand") for h in SITE["handmade_pages"]]
    out += [{"path": p["slug"] + ".html", "name": p["crumb"], "kind": p["kind"], "primary": p["primary_keyword"],
             "secondary": p.get("secondary_keywords", []), "geo_question": p.get("geo_question", ""),
             "lastmod": p["lastmod"], "src": "build"} for p in pages]
    (SEO / "manifest.json").write_text(json.dumps({"site": BASE, "pages": out, "planned": SITE["planned"]}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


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
    pages = [load(f) for f in sorted((SEO / "pages").glob("*.json"))]
    sample = None
    if "--sample" in sys.argv:
        i = sys.argv.index("--sample")
        sample, out = load(Path(sys.argv[i + 1])), Path(sys.argv[i + 2])
        pages = [p for p in pages if p["slug"] != sample["slug"]] + [sample]
    errors = check(pages)
    if errors:
        print("\n".join("error: " + x for x in errors))
        sys.exit(f"\n{len(errors)} problem(s). Nothing was written.")
    print(f"{len(pages)} page(s) passed the checks.")
    if sample:
        out.write_text(render(sample, link_names(pages)), encoding="utf-8")
        return
    if "--check" in sys.argv:
        return
    for p in pages:
        (ROOT / f"{p['slug']}.html").write_text(render(p, link_names(pages)), encoding="utf-8")
        print("wrote", p["slug"] + ".html")
    update_pages(pages)
    write_manifest(pages)
    write_search_files(pages)


if __name__ == "__main__":
    main()
