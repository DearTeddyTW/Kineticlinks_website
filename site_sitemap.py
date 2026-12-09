"""Write a website sitemap or a sitemap index with bounded XML shards."""

from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from xml.sax.saxutils import escape, quoteattr
import re


URL_LIMIT = 50_000
BYTE_LIMIT = 50 * 1024 * 1024
PART_NAME = re.compile(r'sitemap-\d{5}\.xml')
XML_HEADER = '<?xml version="1.0" encoding="UTF-8"?>\n'
NAMESPACE = 'http://www.sitemaps.org/schemas/sitemap/0.9'
URLSET_START = (XML_HEADER + f'<urlset xmlns="{NAMESPACE}"\n'
                '        xmlns:xhtml="http://www.w3.org/1999/xhtml">\n').encode()
URLSET_END = b'</urlset>\n'


def write_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        temp_path = Path(temporary.name)
        try:
            temporary.write(data)
            temporary.close()
            temp_path.replace(path)
        finally:
            temp_path.unlink(missing_ok=True)


def url_entry(entry, default_lang):
    lines = ['  <url>', f"    <loc>{escape(entry['loc'])}</loc>"]
    alternates = dict(entry.get('alternates', {}))
    if default_lang in alternates:
        alternates.setdefault('x-default', alternates[default_lang])
    for lang, href in alternates.items():
        lines.append(f'    <xhtml:link rel="alternate" hreflang={quoteattr(lang)} href={quoteattr(href)} />')
    if entry.get('lastmod'):
        lines.append(f"    <lastmod>{escape(entry['lastmod'])}</lastmod>")
    if entry.get('priority'):
        lines.append('    <changefreq>monthly</changefreq>')
        lines.append(f"    <priority>{escape(entry['priority'])}</priority>")
    return ('\n'.join([*lines, '  </url>']) + '\n').encode()


def write_sitemaps(entries, output_dir, origin, default_lang, *, max_urls=URL_LIMIT, max_bytes=BYTE_LIMIT):
    """Use sitemap.xml as a URL set until either protocol limit is reached."""
    if not 1 <= max_urls <= URL_LIMIT or not len(URLSET_START) + len(URLSET_END) < max_bytes <= BYTE_LIMIT:
        raise ValueError('Invalid sitemap limits')
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    origin = origin.rstrip('/')
    seen = set()
    parts = []

    with TemporaryDirectory(dir=output_dir) as staging_dir:
        staging = Path(staging_dir)
        chunk = bytearray(URLSET_START)
        url_count = 0

        def flush():
            if len(parts) == URL_LIMIT:
                raise ValueError('Sitemap index would exceed 50,000 entries')
            part = staging / f'sitemap-{len(parts) + 1:05d}.xml'
            part.write_bytes(chunk + URLSET_END)
            parts.append(part)

        for entry in entries:
            loc = entry['loc']
            if not loc.startswith(origin + '/') or loc in seen:
                raise ValueError(f'Invalid or duplicate sitemap URL: {loc}')
            seen.add(loc)
            stanza = url_entry(entry, default_lang)
            if len(URLSET_START) + len(stanza) + len(URLSET_END) > max_bytes:
                raise ValueError(f'Sitemap entry exceeds the byte limit: {loc}')
            if url_count == max_urls or len(chunk) + len(stanza) + len(URLSET_END) > max_bytes:
                flush()
                chunk = bytearray(URLSET_START)
                url_count = 0
            chunk.extend(stanza)
            url_count += 1

        root = output_dir / 'sitemap.xml'
        if not parts:
            write_atomic(root, chunk + URLSET_END)
        else:
            flush()
            rows = ''.join(f'  <sitemap><loc>{escape(origin + "/" + part.name)}</loc></sitemap>\n' for part in parts)
            index = (XML_HEADER + f'<sitemapindex xmlns="{NAMESPACE}">\n' + rows + '</sitemapindex>\n').encode()
            if len(index) > BYTE_LIMIT:
                raise ValueError('Sitemap index exceeds the byte limit')
            for part in parts:
                part.replace(output_dir / part.name)
            write_atomic(root, index)

        published = {part.name for part in parts}
        for path in output_dir.glob('sitemap-*.xml'):
            if PART_NAME.fullmatch(path.name) and path.name not in published:
                path.unlink()
    return [root, *(output_dir / part.name for part in parts)]
