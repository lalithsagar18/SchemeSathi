"""Writes the scheme pages and the sitemap from the catalog.

    python tools/build_pages.py

Run it after changing backend/catalog.json or backend/rules.py (tests/test_site.py fails until
you do). It writes
frontend/schemes/index.html, one page for each scheme, and frontend/sitemap.xml. The pages are
plain English HTML, so a shared link shows the scheme's name and a search engine can read it;
frontend/js/pages.js redraws them in the visitor's language. Needs Node, to read the site's
own English wording from frontend/js/i18n.js.
"""

import json
import subprocess
import sys
from datetime import date
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.rules import evaluate  # noqa: E402

FRONTEND = ROOT / "frontend"
SITE = "https://scheme-sathi-ashen-tau.vercel.app"

BRAND = (
    '<span class="brand-mark" aria-hidden="true">\n'
    '        <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20V10"/><path d="M12 12C12 8 9 5 4 5c0 5 3 7 8 7Z"/><path d="M12 10c0-3.5 2.5-6 8-6 0 4.5-3 6-8 6Z"/></svg>\n'
    '      </span>\n'
    '      <span>SchemeSathi</span>')
GLOBE = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">'
         '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.6 2.6 3.8 5.6 3.8 9S14.6 18.4 12 21c-2.6-2.6-3.8-5.6-3.8-9S9.4 5.6 12 3Z"/></svg>')


def english():
    script = "global.window={};require(process.argv[1]);process.stdout.write(JSON.stringify(window.SS.strings.en))"
    out = subprocess.run(["node", "-e", script, str(FRONTEND / "js" / "i18n.js")],
                         capture_output=True, check=True, encoding="utf-8").stdout
    return json.loads(out)


def e(text):
    return escape(text, quote=True)


def day(iso):
    when = date.fromisoformat(iso)
    return f"{when.day} {when:%b} {when.year}"


def page(t, *, title, description, path, body, main_class, attributes=""):
    url = SITE + path
    return f"""<!doctype html>
<html lang="en-IN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <meta name="theme-color" content="#11163f">
  <!-- Written by tools/build_pages.py from backend/catalog.json: change those, not this file. -->
  <title>{e(title)} - SchemeSathi</title>
  <meta name="description" content="{e(description)}">
  <link rel="canonical" href="{url}">
  <meta property="og:type" content="article">
  <meta property="og:site_name" content="SchemeSathi">
  <meta property="og:title" content="{e(title)}">
  <meta property="og:description" content="{e(description)}">
  <meta property="og:url" content="{url}">
  <meta property="og:image" content="{SITE}/preview.png">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta name="twitter:card" content="summary_large_image">
  <link rel="icon" href="/favicon.svg" type="image/svg+xml">
  <link rel="apple-touch-icon" href="/apple-touch-icon.png">
  <link rel="manifest" href="/manifest.webmanifest">
  <link rel="preload" href="/fonts/anek-latin-latin.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="stylesheet" href="/css/fonts.css">
  <link rel="stylesheet" href="/css/styles.css">
</head>
<body class="pages"{attributes}>
  <header class="topbar">
    <a class="brand" href="/" data-home>
      {BRAND}
    </a>
    <span class="preview-flag" data-i18n="not_official">{e(t['not_official'])}</span>
    <label class="lang-pick">
      {GLOBE}
      <span class="visually-hidden" data-i18n="language">{e(t['language'])}</span>
      <select id="lang-select"></select>
    </label>
  </header>

  <main class="{main_class}">
{body}
  </main>

  <p id="offline-note" class="offline-note" role="status"></p>

  <footer class="footer">
    <p data-i18n="disclaimer">{e(t['disclaimer'])}</p>
    <p><a class="report" href="/schemes/" data-list data-i18n="all_schemes">{e(t['all_schemes'])}</a></p>
    <p><a class="report" href="/privacy.html" hreflang="en" data-i18n="privacy">{e(t['privacy'])}</a></p>
  </footer>

  <script src="/js/i18n.js" charset="utf-8"></script>
  <script src="/js/config.js" charset="utf-8"></script>
  <script src="/js/ui.js" charset="utf-8"></script>
  <script src="/js/api.js" charset="utf-8"></script>
  <script src="/js/voice.js" charset="utf-8"></script>
  <script src="/js/pages.js" charset="utf-8"></script>
</body>
</html>
"""


def state_of(scheme, states):
    code = next((rule[6:].upper() for rule in scheme["rules"] if rule.startswith("state_")), None)
    return states[code] if code else None


def in_words(t, check):
    """One condition in English, as ui.js words it."""
    line = t["rule_" + (check.get("words") or check["id"])]
    for name in ("min", "max", "acres", "wife", "single"):
        line = line.replace("{%s}" % name, str(check.get(name, "")))
    return line


def items(lines, indent="        "):
    return "".join(f"\n{indent}<li>{e(line)}</li>" for line in lines)


def paper(t, doc, code, data):
    """A paper, and where it is got: in the scheme's state, else the place that serves every state."""
    words = e(data["documents"][doc]["en"])
    where = data.get("getting", {}).get(doc, {})
    entry = where.get(code) or where.get("IN") or {}
    place = data.get("places", {}).get(entry.get("at"))
    if not place:
        return f"<li>{words}</li>"
    get = e(t["get_at"].replace("{place}", place["name"]["en"]))
    if place.get("url"):
        get = f'<a class="get-at" href="{e(place["url"])}" target="_blank" rel="noopener noreferrer">{get}</a>'
    else:
        get = f'<span class="get-at">{get}</span>'
    return f"<li>{words}{get}</li>"


def scheme_page(t, scheme, checks, data, states):
    name, line = scheme["name"]["en"], scheme["line"]["en"]
    code = next((rule[6:].upper() for rule in scheme["rules"] if rule.startswith("state_")), None)
    papers = "".join(f"\n            {paper(t, doc, code, data)}" for doc in scheme["docs"])
    big, small = (part["en"] for part in scheme["stub"])
    where = state_of(scheme, states) or t["all_india"]
    apply = scheme.get("apply") or {}
    href = apply.get("url") or (apply.get("forms") or {}).get("en")
    words = t["apply_now"] if apply.get("url") else t["apply_form"]

    body = [f'    <p class="crumb"><a href="/schemes/">{e(t["all_schemes"])}</a></p>',
            '    <article class="scheme-sheet">',
            f'      <div class="detail-head cat-{scheme["cat"]}">',
            f'        <h1>{e(name)}</h1>',
            '        <div class="detail-amount">',
            f'          <p><strong>{e(big)}</strong> {e(small)}</p>',
            f'          <span class="where">{e(where)}</span>',
            '        </div>']
    if scheme.get("payment_note"):
        body.append(f'        <p class="pay-note">{e(scheme["payment_note"]["en"])}</p>')
    body += ['      </div>',
             '      <div class="detail-body">',
             '        <div class="apply-panel">']
    if href:
        body.append(f'          <a class="apply big" href="{e(href)}" target="_blank" rel="noopener noreferrer">{e(words)}</a>')
    body += [f'          <div class="actions"><a class="primary" href="/">{e(t["page_check"])}</a></div>',
             '        </div>',
             f'        <section><p>{e(line)}</p></section>',
             '        <section>',
             f'          <h3>{e(t["d_benefit"])}</h3>',
             f'          <ul>{items(scheme["benefit"]["en"], " " * 12)}',
             '          </ul>',
             f'          <p class="note">{e(scheme["note"]["en"])}</p>',
             '        </section>',
             '        <section>',
             f'          <h3>{e(t["page_who"])}</h3>',
             f'          <ul>{items([in_words(t, check) for check in checks], " " * 12)}',
             '          </ul>',
             '        </section>',
             '        <section>',
             f'          <h3>{e(t["d_docs"])}</h3>',
             f'          <ul>{papers}',
             '          </ul>',
             '        </section>',
             '        <section>',
             f'          <h3>{e(t["d_steps"])}</h3>',
             f'          <ol class="steps">{items(scheme["steps"]["en"], " " * 12)}',
             '          </ol>',
             '        </section>',
             '        <div class="actions">']
    if scheme.get("url"):
        body.append(f'          <a class="primary" href="{e(scheme["url"])}" target="_blank" rel="noopener noreferrer">{e(t["d_official"])}</a>')
    if scheme.get("helpline"):
        number = t["d_helpline"].replace("{n}", scheme["helpline"])
        body.append(f'          <a class="secondary" href="tel:{e(scheme["helpline"])}">{e(number)}</a>')
    if scheme.get("statusUrl"):
        body.append(f'          <a class="secondary" href="{e(scheme["statusUrl"])}" target="_blank" rel="noopener noreferrer">{e(t["d_status"])}</a>')
    checked = (t["d_checked"].replace("{date}", day(scheme["lastChecked"])) if scheme.get("lastChecked")
               else t["d_not_checked"])
    source = t["official_source"] if scheme.get("official") else t["d_source"]
    unofficial = "" if scheme.get("official") else f' <strong>{e(t["d_unofficial"])}</strong>'
    body += ['        </div>',
             f'        <p class="checked">{e(checked)} <a class="source" href="{e(scheme["sourceUrl"])}" target="_blank" rel="noopener noreferrer">{e(source)}</a>{unofficial}</p>']
    if scheme.get("certExpired"):
        body.append(f'        <p class="note cert-note">{e(t["cert_expired"])}</p>')
    body += ['      </div>', '    </article>']

    return page(t, title=name, description=f"{big} {small}. {line}", path=f"/schemes/{scheme['id']}.html",
                body="\n".join(body), main_class="scheme-page", attributes=f' data-scheme="{scheme["id"]}"')


def list_page(t, schemes, states):
    rows = "".join(
        f'\n      <li><a href="/schemes/{s["id"]}.html">{e(s["name"]["en"])}</a>: {e(s["line"]["en"])}'
        f' ({e(state_of(s, states) or t["all_india"])})</li>'
        for s in schemes)
    intro = t["browse_intro"].replace("{n}", str(len(schemes)))
    body = f"""    <div class="browse-head">
      <h1>{e(t["browse_title"])}</h1>
      <p>{e(intro)}</p>
    </div>
    <ul class="plain-list">{rows}
    </ul>"""
    return page(t, title=t["browse_title"], path="/schemes/", body=body, main_class="browse",
                description=f"{len(schemes)} central and state government schemes: what each one gives, the papers needed and how to apply.")


def sitemap(schemes):
    urls = [f"  <url><loc>{SITE}/</loc></url>", f"  <url><loc>{SITE}/schemes/</loc></url>"]
    for scheme in schemes:
        changed = f"<lastmod>{scheme['lastChecked']}</lastmod>" if scheme.get("lastChecked") else ""
        urls.append(f"  <url><loc>{SITE}/schemes/{scheme['id']}.html</loc>{changed}</url>")
    urls.append(f"  <url><loc>{SITE}/privacy.html</loc></url>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(urls) + "\n</urlset>\n")


def build():
    """{path inside frontend/: contents} for every file this tool writes."""
    t = english()
    data = json.loads((ROOT / "backend" / "catalog.json").read_text(encoding="utf-8"))
    schemes = data["schemes"]
    states = {state["id"]: state["en"] for state in data["states"]}
    checks = {result["id"]: result["checks"] for result in evaluate(schemes, {})["results"]}
    files = {f"schemes/{s['id']}.html": scheme_page(t, s, checks[s["id"]], data, states) for s in schemes}
    files["schemes/index.html"] = list_page(t, schemes, states)
    files["sitemap.xml"] = sitemap(schemes)
    return files


def main():
    files = build()
    (FRONTEND / "schemes").mkdir(exist_ok=True)
    for old in (FRONTEND / "schemes").glob("*.html"):
        if f"schemes/{old.name}" not in files:  # a scheme that has left the catalog
            old.unlink()
    for name, text in files.items():
        (FRONTEND / name).write_text(text, encoding="utf-8", newline="\n")
    print(f"Wrote {len(files)} files.")


if __name__ == "__main__":
    main()
