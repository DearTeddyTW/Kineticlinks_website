"""Track meaningful page edits independently of the generated site's shared chrome."""
import hashlib
import json
import re
from html.parser import HTMLParser


class ContentText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.extend(data.split())

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'a' and 'href' in attrs:
            self.parts.append(attrs['href'])
        if tag == 'img':
            self.parts.extend([attrs.get('src', ''), attrs.get('alt', '')])


def content_digest(html, slug):
    # An article's publication/byline controls and decorative header are shared.
    # Keep its headline, lead, body, source links and pricing call to action.
    article_body = re.search(r'<div\b[^>]*class="article-body"[^>]*>', html)
    if slug.startswith('blog/') and article_body:
        header = html[:article_body.start()].split('<header class="article-header">')[-1]
        # Ignore category, publication date and reading-time labels.
        header = re.sub(r'<div class="article-meta">.*?</div>', '', header, flags=re.S)
        content = header + html[article_body.end():].split('</article>', 1)[0]
    else:
        main = re.search(r'<main\b[^>]*>(.*?)</main>', html, re.S)
        content = main.group(1) if main else html.split('<footer', 1)[0].rsplit('</nav>', 1)[-1]
    content = re.sub(r'<(script|style)\b[^>]*>.*?</\1>', '', content, flags=re.S)
    parser = ContentText()
    parser.feed(content)
    parser.close()
    return hashlib.sha256(json.dumps(parser.parts, ensure_ascii=False).encode()).hexdigest()


def page_revision(records, path, html, slug, edit_date):
    digest = content_digest(html, slug)
    previous = records.get(path, {})
    if previous.get('digest') == digest:
        return previous['date']
    records[path] = {'date': edit_date, 'digest': digest}
    return edit_date
