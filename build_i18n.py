import datetime
import hashlib
import json
import re
import os
from pathlib import Path
from pseo_ssl import REPORT_PATH, build_ssl_reports
from sitemap_dates import page_revision
from site_sitemap import write_sitemaps
import unicodedata

BASE_URL = "https://www.kineticlinks.net"

# GA4 評估 ID。留空字串則完全不輸出追蹤腳本——沒有 ID 時不該讓
# 空的 gtag 呼叫散落在頁面上。填入後所有頁面自動帶上。
GA_MEASUREMENT_ID = "G-1E2X03M831"


def asset_version(path):
    """Short content hash, appended to CSS/JS URLs.

    Without it a deploy leaves visitors on the cached copy until their
    browser decides otherwise — new markup with old styles and old
    behaviour, which is worse than either.
    """
    try:
        with open(path, 'rb') as f:
            return hashlib.sha256(f.read()).hexdigest()[:8]
    except OSError:
        return ''


def build_analytics_snippet():
    if not GA_MEASUREMENT_ID:
        return ""
    return (
        '    <!-- Analytics -->\n'
        f'    <script async src="https://www.googletagmanager.com/gtag/js?id={GA_MEASUREMENT_ID}"></script>\n'
        '    <script>\n'
        '        // 本機預覽與測試不送資料——同一份建置會在 localhost 執行，\n'
        '        // 不擋掉的話每次開發都會在正式資源裡多出假的工作階段。\n'
        "        if (!/^(localhost|127\\.0\\.0\\.1|\\[::1\\])$/.test(location.hostname)) {\n"
        '            window.dataLayer = window.dataLayer || [];\n'
        '            function gtag(){dataLayer.push(arguments);}\n'
        "            gtag('js', new Date());\n"
        f"            gtag('config', '{GA_MEASUREMENT_ID}');\n"
        '        }\n'
        '    </script>\n'
    )

TODAY = datetime.date.today().isoformat()

LANGS = [
    {'file': 'zh-tw.json', 'lang_code': 'zh-TW', 'lang_path': '/', 'current_lang_name': '繁體中文'},
    {'file': 'en.json', 'lang_code': 'en', 'lang_path': '/en/', 'current_lang_name': 'English'},
    {'file': 'zh-cn.json', 'lang_code': 'zh-CN', 'lang_path': '/zh-cn/', 'current_lang_name': '简体中文'},
    {'file': 'ja.json', 'lang_code': 'ja', 'lang_path': '/ja/', 'current_lang_name': '日本語'},
    {'file': 'ko.json', 'lang_code': 'ko', 'lang_path': '/ko/', 'current_lang_name': '한국어'},
    {'file': 'th.json', 'lang_code': 'th', 'lang_path': '/th/', 'current_lang_name': 'ไทย'},
    {'file': 'vi.json', 'lang_code': 'vi', 'lang_path': '/vi/', 'current_lang_name': 'Tiếng Việt'},
    {'file': 'ms-my.json', 'lang_code': 'ms-MY', 'lang_path': '/ms-my/', 'current_lang_name': 'Bahasa Melayu (Malaysia)'},
]
DEFAULT_LANG = LANGS[0]['lang_code']

# Blog articles, newest first. Each becomes /blog/<slug>/ per language and is
# listed on the blog index. content_key is looked up in the locale JSON.
ARTICLES = [
    {'slug': 'bulk-icp-filing-lookup', 'content_key': 'article_bulk_filing_lookup', 'pic': 'china'},
    {'slug': 'buying-a-pre-filed-domain', 'content_key': 'article_prefiled_domain_checks', 'pic': 'domain'},
    {'slug': 'icp-lookup-api-accuracy', 'content_key': 'article_icp_lookup_accuracy', 'pic': 'china'},
    {'slug': 'icp-filing-cancelled', 'content_key': 'article_filing_cancelled', 'pic': 'china'},
    {'slug': 'hong-kong-server-icp-filing', 'content_key': 'article_hk_filing', 'pic': 'china'},
    {'slug': 'http-caching-headers', 'content_key': 'article_http_caching', 'pic': 'quality'},
    {'slug': 'geodns-resolver-location', 'content_key': 'article_geodns', 'pic': 'domain'},
    {'slug': 'free-vs-paid-ssl-certificates', 'content_key': 'article_free_vs_paid', 'pic': 'cert'},
    {'slug': 'nginx-certificate-configuration', 'content_key': 'article_nginx_cert', 'pic': 'cert'},
    {'slug': 'ocsp-stapling-deprecated', 'content_key': 'article_ocsp_stapling', 'pic': 'cert'},
    {'slug': 'incomplete-certificate-chain', 'content_key': 'article_cert_chain', 'pic': 'cert'},
    {'slug': 'icp-filing-explained', 'content_key': 'article_icp_filing', 'pic': 'china'},
    {'slug': 'dns-record-types', 'content_key': 'article_dns_records', 'pic': 'domain'},
    {'slug': 'domain-hijacking-protection', 'content_key': 'article_domain_hijacking', 'pic': 'domain'},
    {'slug': 'connection-quality-monitoring', 'content_key': 'article_quality_monitoring', 'pic': 'quality'},
    {'slug': 'reading-speed-test-results', 'content_key': 'article_reading_speedtest', 'pic': 'quality'},
    {'slug': 'acme-challenge-types', 'content_key': 'article_acme_challenges', 'pic': 'cert'},
    {'slug': 'certificate-expiry-monitoring', 'content_key': 'article_cert_monitoring', 'pic': 'cert'},
    {'slug': 'domain-transfer-guide', 'content_key': 'article_domain_transfer', 'pic': 'domain'},
    {'slug': 'domain-name-guide', 'content_key': 'article_domain_guide', 'pic': 'domain'},
    {'slug': 'china-network-latency', 'content_key': 'article_china_latency', 'pic': 'china'},
    {'slug': 'vps-buying-guide', 'content_key': 'article_vps_guide', 'pic': 'host'},
    {'slug': 'idc-explained', 'content_key': 'article_idc_explained', 'pic': 'room'},
    {'slug': 'ssl-certificate-validity-200-days', 'content_key': 'article_ssl_validity', 'pic': 'cert'},
]

# Each article leads with a fragment of something this site actually
# produces, matched to what the article is about: a certificate chain, an ICP
# lookup response, a three-network reading, a record set, a header exchange.
# Built in HTML so it stays sharp, translates, and carries no customer data —
# every value here is an example, and says so.
ARTICLE_FRAGS = {
    'cert':    'chain',
    'china':   'icp',
    'quality': 'net3',
    'domain':  'dns',
    'host':    'http',
    'room':    'http',
}

# slug: '' means the language's home page. content_key is looked up in the
# locale JSON and flattened under the "page.*" namespace for service.html.
PAGES = [
    {'template': 'src/service.html', 'slug': 'cdn', 'content_key': 'cdn_page'},
    {'template': 'src/service.html', 'slug': 'vps', 'content_key': 'vps_page'},
    {'template': 'src/service.html', 'slug': 'idc', 'content_key': 'idc_page'},
    {'template': 'src/service.html', 'slug': 'cloud', 'content_key': 'cloud_page'},
    # 自營的平台放自己真的會回傳的東西；代理的四項服務沒有自家介面，
    # 所以不放，免得看起來像我們做的產品。
    {'template': 'src/ssl.html', 'slug': 'ssl', 'content_key': 'ssl_page', 'pic': 'cert'},
    {'template': 'src/platform.html', 'slug': 'speedtest', 'content_key': 'speedtest_page', 'pic': 'quality'},
    {'template': 'src/platform.html', 'slug': 'icp-check', 'content_key': 'icp_check_page', 'pic': 'china'},
    {'template': 'src/platform.html', 'slug': 'easm', 'content_key': 'easm_page'},
    {'template': 'src/blog.html', 'slug': 'blog', 'content_key': None},
] + [
    {
        'template': 'src/article.html',
        'slug': f"blog/{article['slug']}",
        'content_key': article['content_key'],
        'pic': article['pic'],
    }
    for article in ARTICLES
]

COMPANY_PAGES = [
    {'slug': '', 'main': 'src/company-home.html'},
    {'slug': 'products', 'main': 'src/company-products.html'},
    {'slug': 'about', 'main': 'src/company-about.html'},
    {'slug': 'contact', 'main': 'src/company-contact.html'},
]


def site_pages():
    return [
        {'template': 'src/company-site.html', 'content_key': None, **page}
        for page in COMPANY_PAGES
    ] + PAGES


def company_page_seo(translations, slug):
    return {
        'title': f"{translations['nav'][slug]} - Kineticlinks",
        'description': translations['company_pages'][slug]['intro'],
    }


def convert_emphasis(value, key, lang_path):
    """Turn **text** into <strong> and `text` into <code>, for HTML fields.

    Writing content in JSON invites markdown habits, and a literal ** or `
    ships as a visible character. Converting at build time removes the
    chance of missing one. seo.* and the sources feed meta tags and JSON-LD,
    where markup would be wrong, so they are left alone and checked instead.
    """
    if not isinstance(value, str) or not any(mark in value for mark in ('**', '`', '](/')):
        return value
    meta_field = (key.startswith('seo.') or '.seo.' in key
                  or key.endswith(('.title', '.name')))
    if meta_field:
        for mark, label in (('**', '**'), ('`', '`'), ('](/', '[]()')):
            if mark in value:
                raise ValueError(
                    f"'{key}' 含 {label} 但會輸出到 meta 或 JSON-LD，請改寫純文字")
        return value
    value = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', value)
    value = re.sub(r'`([^`]+)`', r'<code>\1</code>', value)
    # English is the content source for the additional locale editions.
    if lang_path not in ('/', '/en/', '/zh-cn/'):
        value = value.replace('](/en/', f']({lang_path}')
    return re.sub(r'\[([^\]]+)\]\((/[^)\s]*)\)', r'<a href="\2">\1</a>', value)


def build_webapp_jsonld(page_content, lang_path, slug_path):
    """Describe the tool a platform page sends people to, as WebApplication.

    The tools live on their own subdomains, which Google treats as separate
    sites: icp-check.kineticlinks.net is indexed but has almost no text, so
    it never surfaces on its own. This states that the subdomain is the
    application this page is about, so the ranking page and the tool are not
    two unrelated things competing for the same query.
    """
    url = (page_content.get('platform_url') or '').strip()
    if not url:
        return ''
    page_url = f"{BASE_URL}{lang_path}{slug_path}"
    data = {
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": page_content.get('hero', {}).get('title', ''),
        "url": url,
        "applicationCategory": "BusinessApplication",
        "operatingSystem": "Any",
        "browserRequirements": "Requires JavaScript",
        "description": page_content.get('seo', {}).get('description', ''),
        "publisher": {
            "@type": "Organization",
            "name": "Kineticlinks",
            "url": f"{BASE_URL}/",
        },
        "mainEntityOfPage": page_url,
    }
    body = json.dumps(data, ensure_ascii=False, indent=6)
    body = '\n'.join(('    ' + ln) if i else ln for i, ln in enumerate(body.split('\n')))
    return ('    <!-- Structured Data (JSON-LD): WebApplication -->\n'
            '    <script type="application/ld+json">\n'
            f'    {body}\n'
            '    </script>\n')


def table_col2_class(table):
    """Decide whether the table's middle column is a figure or prose.

    The column is styled monospace and nowrap, which suits "10 / 10" or
    "398 天" and actively hurts a sentence: CJK renders unevenly in
    monospace, and nowrap forces the cell to one line, widening the table
    until it scrolls on a phone. Articles write whichever suits them, so
    this measures the content instead of asking each one to declare it.
    """
    values = [v for k, v in table.items()
              if re.fullmatch(r'r\d+c2', k) and isinstance(v, str)]
    if not values:
        return 'num'
    if max(display_width(v) for v in values) > 14:
        return ''
    # Short is not the same as numeric: "完全相同" and "免費也有" fit in the
    # width but are words, and setting words in monospace is the tell this
    # whole restyle removes. The column has to actually carry figures.
    return 'num' if all(re.search(r'\d', v) for v in values) else ''


def html_escape(value):
    """Escape a content string for use inside an HTML attribute."""
    return (str(value).replace('&', '&amp;').replace('"', '&quot;')
            .replace('<', '&lt;').replace('>', '&gt;'))


def build_inline_tool(page_content):
    """Render the lookup form that a platform page can carry inline.

    The tool lives on its own subdomain, so a visitor who searched for a
    lookup currently has to click through to use one. This puts the form on
    the page that can actually rank for the query.

    It ships hidden and is revealed by main.js only after a probe confirms
    the API answers cross-origin requests. Without that header the browser
    blocks the call, so showing the form would replace a working button with
    one that fails; this way the page behaves exactly as before until the
    header exists, then upgrades itself with no redeploy.
    """
    tool = page_content.get('inline_tool')
    if not tool:
        return ''
    e = lambda k: html_escape(tool.get(k, ''))
    return f"""                <div class="inline-tool" data-inline-tool hidden
                     data-api="{e('api')}"
                     data-checking="{e('checking')}"
                     data-registered="{e('registered')}"
                     data-registered-detail="{e('registered_detail')}"
                     data-not-registered="{e('not_registered')}"
                     data-not-registered-detail="{e('not_registered_detail')}"
                     data-error="{e('error')}"
                     data-cta-text="{e('cta_text')}">
                    <form class="inline-tool-form" novalidate>
                        <label class="sr-only" for="inline-tool-input">{e('label')}</label>
                        <input id="inline-tool-input" type="text" inputmode="url"
                               autocomplete="off" spellcheck="false"
                               placeholder="{e('placeholder')}" required>
                        <button type="submit" class="btn btn-primary">{e('submit')}</button>
                    </form>
                    <div class="inline-tool-result" role="status" aria-live="polite"></div>
                    <div class="inline-tool-cta" hidden>
                        <p></p>
                        <a href="{e('cta_href')}" target="_blank" rel="noopener">{e('cta_link')}</a>
                    </div>
                    <p class="inline-tool-note">{e('note')}</p>
                </div>
"""


def build_lead(flat):
    """Render the lead, which may be several paragraphs.

    Content writes paragraph breaks as a blank line, the way it reads in
    the JSON. HTML collapses that to a single space, so a three-paragraph
    lead silently renders as one run-on block. Emitting a <p> per paragraph
    keeps the markup saying what the content means.
    """
    lead = (flat.get('page.lead') or '').strip()
    if not lead:
        return ''
    paras = [p.strip() for p in re.split(r'\n\s*\n', lead) if p.strip()]
    return '\n                '.join(
        f'<p class="article-lead">{p}</p>' for p in paras)


def flatten_dict(d, parent_key='', sep='.', lang_path='/'):
    items = []
    for k, v in d.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k
        if isinstance(v, dict):
            items.extend(flatten_dict(v, new_key, sep=sep, lang_path=lang_path).items())
        else:
            items.append((new_key, convert_emphasis(v, new_key, lang_path)))
    return dict(items)


def build_article_list(translations, lang_path, limit=None):
    """Render the blog index as rows, in listed order.

    A row, not a card: the whole row is the link, so the "read more" line the
    cards carried is gone, and the category is a word at the head of the meta
    column instead of a pill above the title.
    """
    rows = []
    for article in (ARTICLES[:limit] if limit else ARTICLES):
        content = translations.get(article['content_key'], {})
        url = f"{lang_path}blog/{article['slug']}/"
        rows.append(f"""<a href="{url}" class="g-row g-enter">
                    <div class="g-row-meta">
                        <span class="g-row-cat">{html_escape(content.get('category', ''))}</span>
                        <time datetime="{html_escape(content.get('date', ''))}">{html_escape(content.get('date_display', ''))}</time>
                        · {html_escape(content.get('reading_time', ''))}
                    </div>
                    <h2>{content.get('title', '')}</h2>
                    <p>{content.get('excerpt', '')}</p>
                </a>""")
    return '\n                '.join(rows)


def build_subject_frag(pic_key, translations):
    """The readout an article leads with: the thing itself, not a picture of
    something that resembles it.

    Every value is an example. The fragment says so in its own caption rather
    than leaving a reader to wonder whose certificate or whose domain this is.
    """
    kind = ARTICLE_FRAGS.get(pic_key)
    if not kind:
        return ''
    t = ((translations.get('blog', {}) or {}).get('frags', {}) or {}).get(kind, {})
    if not t:
        return ''
    body = '\n'.join(
        '            <div class="f-row"><span class="f-k">%s</span>'
        '<span class="f-v"><code>%s</code></span></div>' % (html_escape(r[0]), html_escape(r[1]))
        for r in (t.get('rows') or []))
    return (
        '    <figure class="a-frag g-enter" data-ui>\n'
        '        <div class="f-panel">\n'
        '            <div class="f-head">%s</div>\n'
        '%s\n'
        '        </div>\n'
        '        <figcaption>%s</figcaption>\n'
        '    </figure>\n'
        % (html_escape(t.get('head', '')), body, html_escape(t.get('cap', ''))))


def build_homepage_articles(translations, lang_path, limit=3):
    """Newest few article cards for the homepage."""
    return build_article_list(translations, lang_path, limit=limit)


def build_blog_itemlist(translations, lang_path):
    """ItemList structured data describing the articles on the blog index."""
    items = []
    for i, article in enumerate(ARTICLES, start=1):
        content = translations.get(article['content_key'], {})
        items.append({
            "@type": "ListItem",
            "position": i,
            "url": f"{BASE_URL}{lang_path}blog/{article['slug']}/",
            "name": content.get('title', ''),
        })
    return json.dumps({
        "@context": "https://schema.org",
        "@type": "ItemList",
        "itemListElement": items,
    }, ensure_ascii=False, indent=2)


def collect_faq(page_content):
    """All Q&A pairs defined for a page, in order."""
    faq = page_content.get('faq') or {}
    out, n = [], 1
    while f'q{n}' in faq:
        out.append((faq[f'q{n}'], faq.get(f'a{n}', '')))
        n += 1
    return out


def build_faq_items(page_content):
    """Visible FAQ list, driven by the content rather than a fixed count."""
    return '\n'.join(
        f'                <details class="faq-item glass-panel">\n'
        f'                    <summary>{q}</summary>\n'
        f'                    <p>{a}</p>\n'
        f'                </details>'
        for q, a in collect_faq(page_content)
    )


def build_faq_jsonld(page_content):
    """FAQPage data matching what the page actually shows.

    Hand-written entries capped the list at five, so extra questions were
    dropped from both the page and the structured data without warning.
    """
    pairs = collect_faq(page_content)
    if not pairs:
        return ''
    return json.dumps({
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q,
             "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in pairs
        ],
    }, ensure_ascii=False, indent=2)


def build_keymodes_section(page_content):
    """Render the key-custody comparison for pages that define one.

    This is the page's actual argument, so it gets a table rather than
    another row of cards: the reader is comparing three options on the same
    two questions, and a table is what that shape reads as. It also breaks
    a page that would otherwise be four identical card bands.
    """
    km = page_content.get('key_modes')
    if not km:
        return ''
    rows = []
    n = 1
    while f'r{n}c1' in km:
        cls = km.get(f'r{n}_class', '')
        cls = f' class="{cls}"' if cls else ''
        rows.append(
            f'                                <tr{cls}>\n'
            f'                                    <td>{km[f"r{n}c1"]}</td>\n'
            f'                                    <td>{km[f"r{n}c2"]}</td>\n'
            f'                                    <td>{km[f"r{n}c3"]}</td>\n'
            f'                                </tr>')
        n += 1
    body = '\n'.join(rows)
    return f"""
    <!-- Key custody -->
    <section class="section">
        <div class="container">
            <div class="section-header">
                <h2>{km['title']}</h2>
                <p>{km['desc']}</p>
            </div>
            <figure class="data-table-wrap">
                <div class="data-table-scroll">
                    <table class="data-table">
                        <thead>
                            <tr>
                                <th>{km['col1']}</th>
                                <th>{km['col2']}</th>
                                <th>{km['col3']}</th>
                            </tr>
                        </thead>
                        <tbody>
{body}
                        </tbody>
                    </table>
                </div>
                <figcaption>{km['caption']}</figcaption>
            </figure>
        </div>
    </section>
"""


def build_customers_section(page_content):
    """Render the audience block only for pages that define one.

    /ssl/ folds its audience into the use-cases section, so this stays out
    of its markup instead of repeating the same four readers twice.

    Four names with a line each, read across and unboxed: this is an index
    of who the page is for, not four things to weigh against one another.
    It is also the third section in a row on /speedtest/ and /icp-check/,
    and a third card grid is where a page stops being read.
    """
    c = page_content.get('customers')
    if not c:
        return ''
    cards = []
    n = 1
    while f'item{n}' in c:
        it = c[f'item{n}']
        cards.append(
            f'<li>\n'
            f'                    <h3>{it["title"]}</h3>\n'
            f'                    <p>{it["desc"]}</p>\n'
            f'                </li>')
        n += 1
    joined = ('\n                ').join(cards)
    return f"""
    <!-- Customer Types -->
    <section class="section">
        <div class="container">
            <div class="section-header">
                <h2>{c['title']}</h2>
                <p>{c['desc']}</p>
            </div>
            <ul class="p-who">
                {joined}
            </ul>
        </div>
    </section>
"""


def build_board(translations, lang_path):
    """Render the homepage hero, in-house tools and infrastructure services."""
    b = translations.get('board')
    if not b:
        return ''
    svc = translations.get('services', {})
    e = html_escape

    def ui_rows(rows):
        return '\n'.join(
            '                    <li><span>%s</span><span>%s</span>'
            '<span class="b-ok">%s</span></li>' % (e(a), e(c), e(d))
            for a, c, d in rows)

    def run_tile(href, name, line, ui_label, body):
        return (
            '<a class="b-tile b-run b-w3" href="%s">\n'
            '                <p class="b-kicker">%s</p>\n'
            '                <p class="b-line">%s</p>\n'
            '                <div class="b-ui" data-ui>\n'
            '                    <p class="b-ui-label">%s</p>\n%s\n'
            '                </div>\n'
            '            </a>' % (e(href), e(name), e(line), e(ui_label), body))

    def result_preview(domain, result, note):
        return (
            f'                    <p class="b-ui-dom">{e(domain)}</p>\n'
            f'                    <p class="b-ui-verdict">{e(result)}</p>\n'
            f'                    <p class="b-ui-note">{e(note)}</p>'
        )

    listed = lambda rows: ('                    <ul class="b-ui-list">\n%s\n'
                           '                    </ul>' % ui_rows(rows))

    ssl_t = run_tile(f'{lang_path}ssl/', b['ssl_name'], b['ssl_line'],
                     b['ssl_ui_label'], listed(b['ssl_ui_rows']))
    spd_t = run_tile(f'{lang_path}speedtest/', b['spd_name'], b['spd_line'],
                     b['spd_ui_label'], listed(b['spd_ui_rows']))
    icp_t = run_tile(f'{lang_path}icp-check/', b['icp_name'], b['icp_line'], b['icp_ui_label'],
                     result_preview(b['icp_ui_domain'], b['icp_ui_verdict'], b['icp_ui_note']))
    audit_t = run_tile(f'{lang_path}easm/', b['audit_name'], b['audit_line'], b['audit_ui_label'],
                       result_preview('example.com', b['audit_ui_result'], b['audit_ui_note']))

    resold = []
    for key in ('cdn', 'vps', 'idc', 'cloud'):
        s = svc.get(key, {})
        resold.append(
            '<a class="b-tile b-resell b-w3" href="%s%s/">\n'
            '                <p class="b-kicker">%s</p>\n'
            '                <p class="b-line b-line-sm">%s</p>\n'
            '            </a>' % (lang_path, key, e(s.get('title', key.upper())), e(s.get('desc', ''))))

    parts = [
        '\n    <section class="b-board" id="home" aria-labelledby="b-h1">',
        '        <div class="b-hero">',
        '            <div class="b-tile b-hero-copy">',
        f'                <h1 id="b-h1">{e(b["hero_title"])}</h1>',
        f'                <p>{e(b["hero_desc"])}</p>',
        '                <div class="b-hero-actions">',
        f'                    <a class="btn btn-primary" href="{lang_path}ssl/">{e(b["hero_ssl"])}</a>',
        f'                    <a class="btn btn-secondary" href="{lang_path}contact/">{e(translations["nav"]["contact"])}</a>',
        '                </div>',
        '            </div>',
        '            <figure class="b-tile b-pic">',
        '                <img src="/assets/kddi-chikura-cable-landing-station.jpg" width="1920" height="1440"',
        '                     alt="%s" decoding="async">' % e(b['map_alt']),
        '                <figcaption>%s</figcaption>' % e(b['map_cap']),
        '            </figure>',
        '        </div>',
        '        <div class="b-field b-field-run" id="platforms">',
        '            <div class="b-grid">',
        '                <div class="b-tile b-label b-w12">',
        '                    <h2>%s</h2>' % e(b['run_label']),
        '                    <p>%s</p>' % e(b['run_note']),
        '                </div>',
        '                ' + ssl_t,
        '                ' + icp_t,
        '                ' + audit_t,
        '                ' + spd_t,
        '            </div>',
        '        </div>',
        '        <div class="b-field b-field-resell" id="services">',
        '            <div class="b-grid">',
        '                <div class="b-tile b-label b-w12">',
        '                    <h2>%s</h2>' % e(b['resell_label']),
        '                    <p>%s</p>' % e(b['resell_note']),
        '                </div>',
        '                ' + '\n                '.join(resold),
        '            </div>',
        '        </div>',
        '    </section>\n',
    ]
    return '\n'.join(parts)


def build_hero_pic(page_content):
    """The first screen's picture: the one dominant thing on it."""
    pics = page_content.get('pics') or {}
    img = pics.get('hero_img')
    if not img:
        return ''
    return (
        '            <figure class="p-hero-pic">\n'
        '                <img src="/assets/%s" width="%s" height="%s" decoding="async"\n'
        '                     alt="%s">\n'
        '            </figure>\n'
        % (html_escape(img), html_escape(pics.get('hero_w', '')),
           html_escape(pics.get('hero_h', '')), html_escape(pics.get('hero_alt', ''))))


def build_page_pics(page_content):
    """Render the picture bands a page declares.

    Each band is a real picture of the world this service works in, with a
    caption that says what it is and why it is here. None of them is this
    company's own equipment, and each is credited in the footer.
    """
    pics = page_content.get('pics')
    if not pics:
        return ''
    out = []
    n = 1
    while ('p%d_img' % n) in pics:
        img = pics['p%d_img' % n]
        out.append(
            '    <figure class="p-band">\n'
            '        <img src="/assets/%s" width="%s" height="%s" loading="lazy"\n'
            '             decoding="async" alt="%s">\n'
            '        <figcaption>%s</figcaption>\n'
            '    </figure>\n'
            % (html_escape(img), html_escape(pics['p%d_w' % n]),
               html_escape(pics['p%d_h' % n]), html_escape(pics['p%d_alt' % n]),
               html_escape(pics['p%d_cap' % n])))
        n += 1
    return '\n'.join(out)


# 全形冒號本身就含後方留白，再補一個半形空白會多出一格。
CREDIT_LABELS = {
    'zh-TW': '圖片來源：',
    'zh-CN': '图片来源：',
    'en': 'Pictures: ',
    'ja': '画像出典：',
    'ko': '이미지 출처: ',
    'th': 'ที่มาของภาพ: ',
    'vi': 'Nguồn ảnh: ',
    'ms-MY': 'Sumber imej: ',
}

# llms.txt 的區塊標題。這個檔案是寫給語言模型讀的，不是頁面文案，所以
# 標籤跟 CREDIT_LABELS 一樣留在建置腳本裡——翻譯檔不必為五個結構性
# 字串多開欄位，而且這些字永遠不會出現在任何人看得到的頁面上。
LLMS_LABELS = {
    'zh-TW': {'platforms': '自營平台', 'services': '代理服務',
              'articles': '技術文章', 'other': '其他語言',
              'intro': '以下為本站主要頁面。'},
    'en':    {'platforms': 'Platforms we operate', 'services': 'Services we resell',
              'articles': 'Articles', 'other': 'Other languages',
              'intro': 'The main pages of this site.'},
    'zh-CN': {'platforms': '自营平台', 'services': '代理服务',
              'articles': '技术文章', 'other': '其他语言',
              'intro': '以下为本站主要页面。'},
    'ja': {'platforms': '自社運営プラットフォーム', 'services': '提供サービス',
           'articles': '技術記事', 'other': '他の言語', 'intro': 'このサイトの主なページです。'},
    'ko': {'platforms': '자체 운영 플랫폼', 'services': '제공 서비스',
           'articles': '기술 문서', 'other': '다른 언어', 'intro': '이 사이트의 주요 페이지입니다.'},
    'th': {'platforms': 'แพลตฟอร์มที่เราดูแล', 'services': 'บริการ',
           'articles': 'บทความเทคนิค', 'other': 'ภาษาอื่น', 'intro': 'หน้าหลักของเว็บไซต์นี้'},
    'vi': {'platforms': 'Nền tảng do chúng tôi vận hành', 'services': 'Dịch vụ',
           'articles': 'Bài viết kỹ thuật', 'other': 'Ngôn ngữ khác', 'intro': 'Các trang chính của website.'},
    'ms-MY': {'platforms': 'Platform kendalian kami', 'services': 'Perkhidmatan',
              'articles': 'Artikel teknikal', 'other': 'Bahasa lain', 'intro': 'Halaman utama laman ini.'},
}

_CREDITS_INDEX = None


def _credits_index():
    """assets/credits.json, keyed by the file each entry describes.

    assets.mjs writes this file when a picture is downloaded; it is the only
    record of who made each one and under what licence, so the credit line is
    generated from it rather than typed out per page and per language.
    """
    global _CREDITS_INDEX
    if _CREDITS_INDEX is None:
        try:
            with open('assets/credits.json', encoding='utf-8') as f:
                entries = json.load(f)
        except FileNotFoundError:
            entries = []
        _CREDITS_INDEX = {e['file']: e for e in entries}
    return _CREDITS_INDEX


def build_credits(page_html, lang_code):
    """The footer's picture credits, for the pictures this page actually shows.

    CC BY and CC BY-SA oblige us to name the author, the licence and where the
    picture came from; a page that drops one is using the picture without its
    licence. So the list is read off the finished page instead of being kept by
    hand: add or remove a picture and the credit follows it.

    Public-domain and CC0 pictures are listed too. They do not have to be, but
    a reader cannot tell the licences apart by looking, and a half-filled list
    reads as if the others were ours.
    """
    index = _credits_index()
    seen = []
    for name in re.findall(r'/assets/([A-Za-z0-9._-]+\.(?:jpg|jpeg|png|webp|avif|gif|svg))',
                           page_html):
        key = 'assets/' + name
        if key not in seen:
            seen.append(key)

    # 沒登記出處的圖就讓建置停住。CC BY／BY-SA 漏標就是沒照授權用，
    # 事後沒人會發現，所以要在這裡擋，不能只是略過。
    missing = [k for k in seen if k not in index]
    if missing:
        raise ValueError('assets/credits.json 沒有 %s 的出處' % missing[0])

    if not seen:
        return ''

    parts = []
    for key in seen:
        e = index[key]
        title = html_escape(e['title'])
        if e.get('page'):
            title = '<a href="%s">&ldquo;%s&rdquo;</a>' % (html_escape(e['page']), title)
        else:
            title = '&ldquo;%s&rdquo;' % title
        lic = html_escape(e['license'])
        if e.get('licenseUrl'):
            lic = '<a href="%s">%s</a>' % (html_escape(e['licenseUrl']), lic)
        bit = '%s by %s, %s' % (title, html_escape(e['creator']), lic)
        if e.get('via'):
            bit += ', via %s' % html_escape(e['via'])
        parts.append(bit)

    label = CREDIT_LABELS.get(lang_code, CREDIT_LABELS['en'])
    return '<p class="credits">%s%s.</p>' % (label, '; '.join(parts))


def build_picker_modes(page_content):
    """The hero's live control: three modes, each carrying its own readout.

    The data sits in data- attributes so the page works with no script: the
    fallback stylesheet shows the first mode's readout, and main.js only swaps
    which one is shown. Each mode is a real radio, so it is reachable by
    keyboard and announced as a group.
    """
    p = page_content.get('picker')
    if not p:
        return ''
    out = []
    for n in (1, 2, 3):
        m = p.get(f'm{n}')
        if not m:
            break
        e = lambda k: html_escape(m.get(k, ''))
        checked = ' checked' if n == 1 else ''
        out.append(
            f'                    <label class="s-key-mode">\n'
            f'                        <input type="radio" name="keymode" value="m{n}"{checked}\n'
            f'                               data-where="{e("where")}" data-path="{e("path")}"\n'
            f'                               data-reach="{e("reach")}" data-verdict="{e("verdict")}">\n'
            f'                        <span>{m.get("name", "")}</span>\n'
            f'                    </label>')
    return '\n'.join(out)


def build_integration_tiles(page_content):
    """The provider names as large type on filled tiles.

    No logo files exist for seventeen providers, and the blueprint is explicit
    that a tile then carries the name set large rather than a drawn mark.
    """
    it = page_content.get('integrations')
    if not it:
        return ''
    blocks = []
    for key in ('dns', 'cdn', 'agent'):
        names = it.get(key) or []
        if not names:
            continue
        tiles = '\n'.join(
            f'                    <li class="s-tile">{html_escape(n)}</li>' for n in names)
        blocks.append(
            f'            <div class="s-int-set">\n'
            f'                <h3 class="s-int-label">{it[f"{key}_label"]} '
            f'<span class="s-int-count">{len(names)}</span></h3>\n'
            f'                <ul class="s-tiles">\n{tiles}\n                </ul>\n'
            f'            </div>')
    return '\n'.join(blocks)


def build_flow_edges(page_content):
    """The edge-check readout: the nodes the platform actually verifies from."""
    if not page_content.get('flow'):
        return ''
    nodes = [('\u53f0\u5317', 'TW'), ('\u6771\u4eac', 'JP'), ('\u6cd5\u862d\u514b\u798f', 'DE'),
             ('\u5f17\u5409\u5c3c\u4e9e', 'US'), ('\u65b0\u52a0\u5761', 'SG')]
    rows = '\n'.join(
        f'                        <li><span class="s-edge-cc">{cc}</span>'
        f'<span class="s-edge-n">{name}</span><span class="s-edge-ok">OK</span></li>'
        for name, cc in nodes)
    return f'                    <ul class="s-edges">\n{rows}\n                    </ul>'


def build_faq_index(page_content):
    """Questions on the left, the selected answer on the right.

    Every answer ships in the markup inside its own <details>, so with no
    script the page is a plain, readable list of questions and answers; the
    script turns it into the index the blueprint describes.
    """
    faq = page_content.get('faq')
    if not faq:
        return ''
    items = []
    n = 1
    while f'q{n}' in faq:
        items.append(
            f'                <details class="s-q"{" open" if n == 1 else ""}>\n'
            f'                    <summary>{faq[f"q{n}"]}</summary>\n'
            f'                    <div class="s-a"><p>{faq[f"a{n}"]}</p></div>\n'
            f'                </details>')
        n += 1
    return '\n'.join(items)


def build_security_section(page_content):
    """Render the security block only for pages that define one.

    platform.html is shared by /ssl/, /speedtest/ and /icp-check/, so an
    unconditional section would leave unresolved placeholders on the pages
    without one -- same reason build_pricing_section is conditional.
    """
    sec = page_content.get('security')
    if not sec:
        return ''
    items = []
    n = 1
    while f'item{n}' in sec:
        it = sec[f'item{n}']
        items.append(
            f'<div class="service-card glass-panel interactive">\n'
            f'                    <h3>{it["title"]}</h3>\n'
            f'                    <p>{it["desc"]}</p>\n'
            f'                </div>')
        n += 1
    joined = ('\n                ').join(items)
    return f"""
    <!-- Security -->
    <section class="section">
        <div class="container">
            <div class="section-header">
                <h2>{sec['title']}</h2>
                <p>{sec['desc']}</p>
            </div>
            <div class="services-grid">
                {joined}
            </div>
        </div>
    </section>
"""


def ssl_twd_prices(pricing):
    """Render both product-page locales from one snapshot of the public SSL price list."""
    amounts = json.loads(Path('src/ssl-prices-twd.json').read_text(encoding='utf-8'))
    prices = {key: f'NT${amount:,}' for key, amount in amounts.items()}
    formatted = dict(pricing)
    for key in ('p2', 'p3'):
        plan = pricing[key]
        formatted[key] = {**plan, 'price': plan['price'].format_map(prices),
                          'desc': plan['desc'].format_map(prices)}
    formatted['i1'] = pricing['i1'].format_map(prices)
    return formatted


def build_pricing_section(page_content, lang_path):
    """Render the pricing block only for pages that define prices.

    platform.html is shared by /ssl/ and /speedtest/, so an unconditional
    section would leave unresolved placeholders on the page without one.
    """
    pricing = page_content.get('pricing')
    if not pricing:
        return ''
    plans = []
    n = 1
    while f'p{n}' in pricing:
        p = pricing[f'p{n}']
        plans.append(f"""<div class="service-card glass-panel interactive price-card">
                    <h3>{p['name']}</h3>
                    <p class="price"><span class="price-amount">{p['price']}</span> <span class="price-unit">{p['unit']}</span></p>
                    <p>{p['desc']}</p>
                </div>""")
        n += 1
    items = []
    m = 1
    while f'i{m}' in pricing:
        items.append(f'<li>{pricing[f"i{m}"]}</li>')
        m += 1
    catalog_label = pricing.get('catalog_label')
    section_id = ' id="pricing"' if catalog_label else ''
    catalog_link = (
        '<p class="tls-catalog"><a href="https://app.kineticlinks.net/pricing">'
        f'{html_escape(catalog_label)} <span aria-hidden="true">↗</span></a></p>'
        if catalog_label else ''
    )
    return f"""
    <!-- Pricing -->
    <section class="section"{section_id}>
        <div class="container">
            <div class="section-header">
                <h2>{pricing['title']}</h2>
                <p>{pricing['desc']}</p>
            </div>
            <div class="services-grid pricing-grid">
                {chr(10).join('                ' + p for p in plans).strip()}
            </div>
            <div class="glass-panel price-includes">
                <h3>{pricing['includes_title']}</h3>
                <ul class="feature-list">
                    {chr(10).join('                    ' + i for i in items).strip()}
                </ul>
                <p class="price-note">{pricing['note']}</p>{catalog_link}
            </div>
        </div>
    </section>
"""


def display_width(text):
    """Width as a SERP renders it: CJK glyphs take two columns, latin one."""
    return sum(2 if unicodedata.east_asian_width(c) in 'WF' else 1 for c in text)


def check_meta_lengths(flat, page_label):
    """Fail the build when a title or description would be truncated.

    Guidance written for English ("50-60 characters") doesn't transfer to
    Chinese, where each glyph occupies two columns, so the limits here are
    in display width against where Google actually cuts.
    """
    for key, limit in (('seo.title', 70), ('page.seo.title', 70),
                       ('seo.description', 160), ('page.seo.description', 160)):
        value = flat.get(key)
        if isinstance(value, str) and display_width(value) > limit:
            raise ValueError(
                f"{page_label} 的 {key} 顯示寬度 {display_width(value)} 超過 {limit}，"
                f"會在搜尋結果被截斷")


def render(template, flat_translations):
    out_html = template
    # Replace longer keys first so e.g. "page.faq.q1" doesn't get clobbered
    # by a shorter key that happens to be a prefix of it.
    for key in sorted(flat_translations, key=len, reverse=True):
        value = str(flat_translations[key])
        out_html = out_html.replace(f"{{{{ {key} }}}}", value)
        out_html = out_html.replace(f"{{{{{key}}}}}", value)
    return out_html


def load_locale(file_name):
    with open(f"locales/{file_name}", encoding='utf-8') as source:
        return json.load(source)


def merge_locale(base, overrides):
    merged = dict(base)
    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = merge_locale(merged[key], value)
        else:
            merged[key] = value
    return merged


def language_links(slug_path, current_lang, alternates=None, fallback=''):
    return '\n'.join(
        '                        <a href="%s%s" lang="%s" hreflang="%s"%s>%s</a>' % (
            lang['lang_path'],
            slug_path if alternates is None or lang['lang_code'] in alternates else fallback,
            lang['lang_code'], lang['lang_code'],
            ' aria-current="page"' if lang['lang_code'] == current_lang else '',
            html_escape(lang['current_lang_name']),
        )
        for lang in LANGS
    )


def hreflang_links(alternates):
    return '\n'.join(
        f'    <link rel="alternate" hreflang="{code}" href="{url}" />'
        for code, url in {**alternates, 'x-default': alternates[DEFAULT_LANG]}.items()
    )


def company_navigation(slug, lang_path, navigation, *, section=None):
    pages = (('', 'home'), ('products', 'products'), ('blog', 'blog'),
             ('about', 'about'), ('contact', 'contact'))
    current = section or ('blog' if slug.startswith('blog/') else slug)
    current_value = 'page' if slug == current else 'location'
    links = []
    for key, label in pages:
        target = f'{key}/' if key else ''
        active = f' aria-current="{current_value}"' if key == current else ''
        links.append(f'                <a href="{lang_path}{target}"{active}>{html_escape(navigation[label])}</a>')
    return '\n'.join(links)


def build():
    revision_file = Path("src/sitemap-lastmod.json")
    revisions = json.loads(revision_file.read_text(encoding="utf-8"))
    locales = []
    for lang in LANGS:
        translations = load_locale(lang['file'])
        if lang.get('base_file'):
            translations = merge_locale(load_locale(lang['base_file']), translations)
        locales.append((lang, translations))

    pages = site_pages()
    template_paths = {page['template'] for page in pages} | {page['main'] for page in COMPANY_PAGES}
    template_paths.update(('src/home-recommendations.html', 'src/contact-form.html', 'src/ssl-tools.html', 'src/ssl-report.html',
                           'src/company-structured-data.html', 'src/company-header.html', 'src/404.html',
                           'src/ssl-opening.html', 'src/ssl-product-opening.html', 'src/ssl-key-picker.html'))
    templates = {}
    for path in template_paths:
        with open(path, encoding='utf-8') as source:
            templates[path] = source.read()

    theme_css = asset_version('css/site-theme.css')
    theme_js = asset_version('js/company-site.js')
    ssl_product_version = asset_version('css/ssl-product.css')
    site_theme_assets = (
        f'    <script src="/js/company-site.js?v={theme_js}"></script>\n'
        f'    <link rel="stylesheet" href="/css/site-theme.css?v={theme_css}">\n'
    )
    company_css = asset_version('css/company-site.css')
    site_header_css = f'    <link rel="stylesheet" href="/css/company-site.css?v={company_css}">\n'
    favicon = asset_version('favicon.ico')
    favicon_png = asset_version('assets/images/favicon-32.png')
    touch_icon = asset_version('assets/images/apple-touch-icon.png')
    site_icons = (
        f'    <link rel="icon" href="/favicon.ico?v={favicon}" sizes="16x16 32x32 48x48">\n'
        f'    <link rel="icon" href="/assets/images/favicon-32.png?v={favicon_png}" type="image/png" sizes="32x32">\n'
        f'    <link rel="apple-touch-icon" href="/assets/images/apple-touch-icon.png?v={touch_icon}" sizes="180x180">'
    )
    header_template = templates['src/company-header.html']

    sitemap_urls = []  # (loc, alternates: {lang_code: href})

    # Collect URLs per page-slug across all languages first so the sitemap
    # can emit hreflang alternates for every URL in one pass.
    page_urls = {}

    for lang in LANGS:
        for page in pages:
            slug_path = f"{page['slug']}/" if page['slug'] else ''
            loc = f"{BASE_URL}{lang['lang_path']}{slug_path}"
            page_urls.setdefault(page['slug'], {})[lang['lang_code']] = loc

    for lang, translations in locales:
        is_default = lang['lang_code'] == DEFAULT_LANG
        build_llms_txt(lang, translations, page_urls)

        base_flat = flatten_dict(translations, lang_path=lang['lang_path'])
        base_flat['lang_code'] = lang['lang_code']
        base_flat['lang_path'] = lang['lang_path']
        base_flat['current_lang_name'] = lang['current_lang_name']
        base_flat['article_list'] = build_article_list(translations, lang['lang_path'])
        recommendations = (
            render(templates['src/home-recommendations.html'], base_flat).rstrip() + '\n\n'
            if 'recommendations' in translations else ''
        )
        base_flat['homepage_recommendations'] = recommendations
        base_flat['blog_recommendation_link'] = ''
        base_flat['recommendations_css'] = ''
        base_flat['robots_meta'] = ''
        base_flat['page_script'] = ''
        base_flat['ssl_tools_link'] = (
            f'                            <a class="site-text-link" href="{REPORT_PATH}">免費 SSL 憑證檢測</a>\n'
            if is_default else ''
        )
        base_flat['site_theme_assets'] = site_theme_assets
        base_flat['site_header_css'] = site_header_css
        base_flat['site_icons'] = site_icons
        nav_targets = {'services': 'products/#enterprise-services', 'platforms': 'products/',
                       'about': 'about/', 'contact': 'contact/'}
        for key, target in nav_targets.items():
            base_flat[f'nav_{key}_url'] = lang['lang_path'] + target
        alternate_name = translations['company'].get('alt_name')
        base_flat['company_alternate_name'] = (
            f'      "alternateName": {json.dumps(alternate_name, ensure_ascii=False)},\n'
            if alternate_name else ''
        )
        base_flat['site_structured_data'] = render(
            templates['src/company-structured-data.html'], base_flat).rstrip()
        base_flat['blog_itemlist'] = build_blog_itemlist(translations, lang['lang_path'])
        base_flat['analytics'] = build_analytics_snippet()
        base_flat['css_v'] = asset_version('css/style.css')
        base_flat['js_v'] = asset_version('js/main.js')

        for page in pages:
            flat = dict(base_flat)
            slug_path = f"{page['slug']}/" if page['slug'] else ''
            flat['article_slug'] = page['slug'].removeprefix('blog/')
            flat['service_slug'] = page['slug']
            flat['service_slug_path'] = slug_path
            alternates = page_urls[page['slug']]
            flat['hreflang_links'] = hreflang_links(alternates)
            flat['language_links'] = language_links(slug_path, lang['lang_code'],
                                                    alternates, page.get('fallback', ''))
            is_product_detail = page['template'] in ('src/ssl.html', 'src/platform.html', 'src/service.html')
            flat['site_navigation'] = company_navigation(
                page['slug'], lang['lang_path'], translations['nav'],
                section='products' if is_product_detail else None)
            flat['site_header'] = render(header_template, flat).rstrip()
            if not page['slug'] and recommendations:
                version = asset_version('css/recommendations.css')
                flat['recommendations_css'] = (
                    f'    <link rel="stylesheet" href="/css/recommendations.css?v={version}">\n'
                )
            if is_default and page['slug'] == 'blog' and recommendations:
                flat['blog_recommendation_link'] = (
                    '            <a class="g-tools-link" id="recommended-tools" href="/#recommended-tools">'
                    f"{flat['recommendations.title']} <span aria-hidden=\"true\">→</span></a>\n"
                )
            flat['webapp_jsonld'] = ''
            flat['inline_tool'] = ''
            flat['table_col2_class'] = ' class="num"'
            flat['article_lead'] = ''
            flat['pages_css_v'] = asset_version('css/pages.css')
            flat['page_pics'] = ''
            flat['hero_pic'] = ''
            flat['security_section'] = ''
            flat['keymodes_section'] = ''
            flat['customers_section'] = ''
            flat['picker_modes'] = ''
            flat['integration_tiles'] = ''
            flat['flow_edges'] = ''
            flat['faq_index'] = ''
            flat['ssl_css_v'] = asset_version('css/ssl.css')
            flat['blog_css_v'] = asset_version('css/blog.css')
            flat['frag_css_v'] = asset_version('css/frag.css')
            flat['page_frag'] = (build_subject_frag(page['pic'], translations)
                                 if page.get('pic') and page['template'] != 'src/article.html'
                                 else '')
            # 表格的引言排在表格前面，對表格的評論排在後面。兩者都可缺。
            flat['table_intro'] = ''
            flat['table_note'] = ''
            flat['blog_frag'] = (build_subject_frag('quality', translations)
                                 if page['template'] == 'src/blog.html' else '')
            flat['article_frag'] = (build_subject_frag(page['pic'], translations)
                                    if page.get('pic') else '')

            if page['content_key']:
                page_content = translations.get(page['content_key'], {})
                ssl_product = page['slug'] == 'ssl' and 'tls' in page_content
                if ssl_product:
                    page_content = {**page_content, 'pricing': ssl_twd_prices(page_content['pricing'])}
                flat.update(flatten_dict(page_content, parent_key='page', lang_path=lang['lang_path']))
                for slot, key in (('table_intro', 'intro'), ('table_note', 'p3')):
                    text = flat.get('page.s1.%s' % key)
                    if text:
                        flat[slot] = '                <p>%s</p>\n' % text

                # 聯盟連結必須標 rel="sponsored"，否則 Google 視為未揭露的付費連結
                cta_href = (page_content.get('cta') or {}).get('href', '')
                if cta_href.startswith('http'):
                    flat['cta_href_full'] = cta_href
                    flat['cta_attrs'] = ' target="_blank" rel="sponsored noopener"'
                elif cta_href in ('#contact', '#about', '#platforms', '#services'):
                    flat['cta_href_full'] = flat[f'nav_{cta_href[1:]}_url']
                    flat['cta_attrs'] = ''
                else:
                    flat['cta_href_full'] = f"{lang['lang_path']}{cta_href}"
                    flat['cta_attrs'] = ''

                # 表格列數依內容而定：模板固定四列，其餘由此產生，
                # 否則多寫的列會被靜默丟棄。
                extra = []
                table = page_content.get('table') or {}
                col2 = table_col2_class(table)
                flat['table_col2_class'] = f' class="{col2}"' if col2 else ''
                n = 5
                while f'r{n}c1' in table:
                    cls = table.get(f'r{n}_class', '')
                    cls = f' class="{cls}"' if cls else ''
                    c2 = f' class="{col2}"' if col2 else ''
                    extra.append(
                        f'                                <tr{cls}>\n'
                        f'                                    <td>{table[f"r{n}c1"]}</td>\n'
                        f'                                    <td{c2}>{table[f"r{n}c2"]}</td>\n'
                        f'                                    <td>{table[f"r{n}c3"]}</td>\n'
                        f'                                </tr>'
                    )
                    n += 1
                flat['table_extra_rows'] = ('\n' + '\n'.join(extra)) if extra else ''

                flat['pricing_section'] = build_pricing_section(page_content, lang['lang_path'])
                flat['security_section'] = build_security_section(page_content)
                flat['keymodes_section'] = build_keymodes_section(page_content)
                flat['customers_section'] = build_customers_section(page_content)
                flat['picker_modes'] = build_picker_modes(page_content)
                flat['integration_tiles'] = build_integration_tiles(page_content)
                flat['flow_edges'] = build_flow_edges(page_content)
                flat['faq_index'] = build_faq_index(page_content)
                if page['slug'] == 'ssl':
                    flat['ssl_product_css'] = (
                        f'    <link rel="stylesheet" href="/css/ssl-product.css?v={ssl_product_version}">\n'
                        if ssl_product else ''
                    )
                    flat['ssl_product_class'] = ' tls-product' if ssl_product else ''
                    flat['ssl_main_open'] = '    <main>\n' if ssl_product else ''
                    flat['ssl_main_close'] = '    </main>\n\n' if ssl_product else ''
                    flat['ssl_integrations_id'] = ' id="integrations"' if ssl_product else ''
                    flat['ssl_key_picker'] = render(templates['src/ssl-key-picker.html'], flat).rstrip()
                    opening = 'src/ssl-product-opening.html' if ssl_product else 'src/ssl-opening.html'
                    flat['ssl_opening'] = render(templates[opening], flat)
                flat['page_pics'] = build_page_pics(page_content)
                flat['hero_pic'] = build_hero_pic(page_content)
                flat['faq_items'] = build_faq_items(page_content)
                flat['faq_jsonld'] = build_faq_jsonld(page_content)
                flat['webapp_jsonld'] = build_webapp_jsonld(
                    page_content, lang['lang_path'], slug_path)
                flat['inline_tool'] = build_inline_tool(page_content)
                flat['article_lead'] = build_lead(flat)

                disclosure = (page_content.get('disclosure') or '').strip()
                flat['affiliate_disclosure'] = (
                    f'                <aside class="affiliate-note">{disclosure}</aside>\n'
                    if disclosure else ''
                )

            if 'main' in page:
                if page['slug']:
                    flat.update(flatten_dict(company_page_seo(translations, page['slug']), parent_key='seo'))
                flat['paopao_css'] = ''
                if page['slug'] in ('', 'about', 'contact'):
                    version = asset_version('css/paopao.css')
                    flat['paopao_css'] = f'    <link rel="stylesheet" href="/css/paopao.css?v={version}">\n'
                if page['slug']:
                    page_schema = {
                        '@context': 'https://schema.org',
                        '@type': {'about': 'AboutPage', 'contact': 'ContactPage', 'products': 'CollectionPage'}[page['slug']],
                        'url': BASE_URL + lang['lang_path'] + slug_path,
                        'name': flat['seo.title'],
                        'description': flat['seo.description'],
                        'inLanguage': lang['lang_code'],
                        'publisher': {'@type': 'Organization', 'name': translations['company']['legal_name'], 'url': BASE_URL + '/'},
                    }
                    schema_json = json.dumps(page_schema, ensure_ascii=False).replace('<', '\\u003c')
                    flat['site_structured_data'] = f'<script type="application/ld+json">{schema_json}</script>'
                if page['slug'] == 'contact':
                    flat['contact_form'] = render(templates['src/contact-form.html'], flat).rstrip()
                flat['site_main'] = render(templates[page['main']], flat).rstrip()

            check_meta_lengths(flat, out_label := f"{lang['lang_code']} /{slug_path}")

            out_html = render(templates[page['template']], flat)

            # 要等整頁組好才知道這頁實際放了哪幾張圖，所以出處在這裡補，
            # 不走一般的翻譯鍵。
            out_html = out_html.replace(
                '{{ credits }}', build_credits(out_html, lang['lang_code']))

            out_path = f"{lang['lang_path'].lstrip('/')}{slug_path}index.html"
            lastmod = page_revision(revisions, out_path, out_html, page['slug'], TODAY)
            out_html = out_html.replace('{{ article_lastmod }}', lastmod)

            # 未被取代的佔位符代表該語言少了對應內容。頁面仍會產生、仍回
            # 200，只是滿版的 {{ }}——所以必須在這裡擋下，而不是靠事後檢查。
            leftover = re.findall(r'\{\{\s*[\w.]+\s*\}\}', out_html)
            if leftover:
                raise ValueError(
                    f"{out_label} 有 {len(leftover)} 個未取代的佔位符，"
                    f"例如 {leftover[0]}——該語言可能缺少 '{page['content_key']}'")

            out_dir = os.path.dirname(out_path)
            if out_dir:
                os.makedirs(out_dir, exist_ok=True)

            with open(out_path, 'w', encoding='utf-8') as f:
                f.write(out_html)

            print(f"Generated {out_path}  (lastmod {lastmod})")

            if page['slug'] == '':
                priority = '1.0'
            elif page['slug'].startswith('blog'):
                priority = '0.7'
            else:
                priority = '0.8'

            alternates = page_urls[page['slug']]
            sitemap_urls.append({
                'loc': alternates[lang['lang_code']],
                'alternates': alternates,
                'priority': priority,
                'lastmod': lastmod,
            })

    default_lang, default_translations = locales[0]
    default_navigation = default_translations['nav']
    tool_header = render(header_template, {
        **flatten_dict(default_navigation, parent_key='nav'),
        'lang_path': default_lang['lang_path'],
        'current_lang_name': default_lang['current_lang_name'],
        'site_navigation': company_navigation('tools/ssl-check', default_lang['lang_path'], default_navigation, section='products'),
        'language_links': language_links('products/', None),
    }).rstrip()

    ssl_tracking_script = (
        f'    <script src="/js/ssl-check.js?v={asset_version("js/ssl-check.js")}" defer></script>\n'
    )

    def render_ssl_page(path, template, title, description, robots, schema, values):
        shell_values = {
            **flatten_dict(default_translations['company'], parent_key='company'),
            **flatten_dict(default_navigation, parent_key='nav'),
            **flatten_dict(default_translations['company_pages'], parent_key='company_pages'),
            'lang_code': DEFAULT_LANG, 'lang_path': default_lang['lang_path'],
            'service_slug_path': path.lstrip('/'),
            'seo.title': html_escape(title), 'seo.description': html_escape(description),
            'robots_meta': f'    <meta name="robots" content="{robots}">\n',
            'hreflang_links': '', 'site_structured_data': schema, 'site_icons': site_icons,
            'site_theme_assets': site_theme_assets, 'site_header_css': site_header_css,
            'site_header': tool_header, 'css_v': asset_version('css/style.css'), 'js_v': asset_version('js/main.js'),
            'analytics': build_analytics_snippet(), 'paopao_css': '', 'recommendations_css': '',
            'page_script': ssl_tracking_script,
            'site_main': render(templates[template], values).rstrip(),
        }
        return render(templates['src/company-site.html'], shell_values)

    sitemap_urls.extend(build_ssl_reports(Path('.'), BASE_URL, render_ssl_page))
    build_sitemap(sitemap_urls)
    revision_file.write_text(json.dumps(revisions, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    not_found_header = render(header_template, {
        **flatten_dict(default_navigation, parent_key='nav'),
        'lang_path': default_lang['lang_path'],
        'current_lang_name': default_lang['current_lang_name'],
        'site_navigation': company_navigation('404', default_lang['lang_path'], default_navigation),
        'language_links': language_links('', None),
    }).rstrip()
    not_found = render(templates['src/404.html'], {
        'site_header': not_found_header,
        'site_header_css': site_header_css,
        'site_theme_assets': site_theme_assets,
        'site_icons': site_icons,
    })
    with open('404.html', 'w', encoding='utf-8') as output:
        output.write(not_found)


def _llms_title(seo_title):
    """The page's own title, without the SEO tail.

    seo.title is written for a search result: a name, a separator, a second
    phrase of keywords, then the brand. A model reading llms.txt wants the
    name; the keywords are already in the description on the same line.
    """
    head = re.split(r'[｜|]', seo_title)[0]
    return re.sub(r'\s*[-–]\s*Kineticlinks\s*$', '', head).strip()


def build_llms_txt(lang, translations, page_urls):
    """A map of the site for language models, built from the same lists as
    the sitemap.

    A hand-written llms.txt goes stale the first time an article is added.
    This one is generated from PAGES and ARTICLES, so it cannot disagree with
    sitemap.xml, and every title and description comes from the locale file
    the page itself is built from. One file per language, each listing that
    language's own URLs — a model answering in English should be given the
    English pages, not asked to guess the prefix.
    """
    code = lang['lang_code']
    lab = LLMS_LABELS.get(code, LLMS_LABELS['en'])
    t = translations

    def url(slug):
        return page_urls[slug][code]

    def entry(title, href, desc):
        desc = ' '.join(str(desc).split())
        return f'- [{title}]({href}): {desc}' if desc else f'- [{title}]({href})'

    out = ['# Kineticlinks', '']
    out += ['> ' + ' '.join(t['seo']['description'].split()), '']

    c = t['company']
    company_names = ' / '.join(filter(None, (c['legal_name'], c.get('alt_name'))))
    out += [company_names,
            c['tax_id'],
            c['address'],
            'sales@kineticlinks.net',
            f"{BASE_URL}{lang['lang_path']}",
            '']
    out += [lab['intro'], '']

    out += [f"## {t['nav']['primary']}", '']
    for page in COMPANY_PAGES[1:]:
        slug = page['slug']
        seo = company_page_seo(t, slug)
        out.append(entry(_llms_title(seo['title']), url(slug), seo['description']))
    out.append('')

    out += [f"## {lab['platforms']}", '']
    for slug, key in (('ssl', 'ssl_page'),
                      ('icp-check', 'icp_check_page'),
                      ('easm', 'easm_page'),
                      ('speedtest', 'speedtest_page')):
        seo = t[key]['seo']
        out.append(entry(_llms_title(seo['title']), url(slug), seo['description']))
    out.append('')

    out += [f"## {lab['services']}", '']
    for slug, key in (('cdn', 'cdn_page'), ('vps', 'vps_page'),
                      ('idc', 'idc_page'), ('cloud', 'cloud_page')):
        seo = t[key]['seo']
        out.append(entry(_llms_title(seo['title']), url(slug), seo['description']))
    out.append('')

    out += [f"## {lab['articles']}", '']
    blog_seo = t['blog']['seo']
    out.append(entry(_llms_title(blog_seo['title']), url('blog'), blog_seo['description']))
    for article in ARTICLES:
        a = t[article['content_key']]
        out.append(entry(a['title'], url(f"blog/{article['slug']}"), a.get('excerpt', '')))
    out.append('')

    out += [f"## {lab['other']}", '']
    for other in LANGS:
        if other['lang_code'] == code:
            continue
        out.append(f"- {other['current_lang_name']}: "
                   f"{BASE_URL}{other['lang_path']}llms.txt")

    path = f"{lang['lang_path'].lstrip('/')}llms.txt"
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(out).rstrip('\n') + '\n')
    print(f'Generated {path}')


def build_sitemap(urls):
    for path in write_sitemaps(urls, Path('.'), BASE_URL, DEFAULT_LANG):
        print(f'Generated {path}')


if __name__ == '__main__':
    build()
