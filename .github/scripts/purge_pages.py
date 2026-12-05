"""Invalidate public HTML after Pages publishes. Never purge the whole zone."""
import json
import os
from pathlib import Path
import re
import subprocess
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

SITE = "https://www.kineticlinks.net/"


def gh_pages(endpoint):
    repo = os.environ["GITHUB_REPOSITORY"]
    output = subprocess.check_output(["gh", "api", "--paginate", "--slurp", f"repos/{repo}/{endpoint}"])
    return json.loads(output)


def published_revision():
    for deployments in gh_pages("deployments?environment=github-pages&per_page=100"):
        for deployment in deployments:
            states = gh_pages(f"deployments/{deployment['id']}/statuses?per_page=100")
            if any(status["state"] == "success" for page in states for status in page):
                return deployment["sha"]
    raise RuntimeError("No successful GitHub Pages deployment found")


def previous_revision():
    # Only trust checkpoints produced by this workflow on the production branch.
    repo = os.environ["GITHUB_REPOSITORY"]
    endpoint = f"repos/{repo}/actions/workflows/purge-pages-cache.yml/runs?branch=main&status=success&per_page=1"
    runs = json.loads(subprocess.check_output(["gh", "api", endpoint]))["workflow_runs"]
    if runs:
        for group in gh_pages(f"actions/runs/{runs[0]['id']}/artifacts"):
            for artifact in group["artifacts"]:
                match = re.fullmatch(r"pages-purge-([0-9a-f]{40})", artifact["name"])
                if match and not artifact["expired"]:
                    return match[1]
    return os.environ["INITIAL_REVISION"]


def page_urls(paths):
    urls = set()
    for path in paths:
        if path == "index.html" or path.endswith("/index.html"):
            urls.add(SITE + quote(path.removesuffix("index.html")))
            urls.add(SITE + quote(path))
        elif path == "404.html":
            urls.add(SITE + path)
    return sorted(urls)


def purge(batch):
    zone = os.environ["CF_ZONE_ID"]
    token = os.environ["CF_PURGE_TOKEN"]
    if not re.fullmatch(r"[0-9a-f]{32}", zone) or not token:
        raise RuntimeError("Set CF_ZONE_ID and the CF_PURGE_TOKEN repository secret")
    req = Request(f"https://api.cloudflare.com/client/v4/zones/{zone}/purge_cache",
                  data=json.dumps({"files": batch}).encode(),
                  headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"})
    for attempt in range(5):
        try:
            with urlopen(req, timeout=30) as response:
                result = json.load(response)
            if not result.get("success"):
                raise RuntimeError(f"Cloudflare rejected purge: {result.get('errors')}")
            return
        except HTTPError as error:
            if (error.code != 429 and error.code < 500) or attempt == 4:
                raise
            delay = error.headers.get("Retry-After", "")
            time.sleep(int(delay) if delay.isdecimal() else 2 ** (attempt + 1))
        except (URLError, TimeoutError):
            if attempt == 4:
                raise
            time.sleep(2 ** (attempt + 1))


def main():
    head = published_revision()
    base = previous_revision()
    if not all(re.fullmatch(r"[0-9a-f]{40}", sha) for sha in (base, head)):
        raise RuntimeError("Missing or invalid published revision or initial purge baseline")
    diff = subprocess.check_output(["git", "diff", "--no-renames", "--name-only", "-z", base, head, "--"])
    urls = page_urls(os.fsdecode(diff).split("\0"))
    print(f"{base[:8]} -> {head[:8]}: {len(urls)} public HTML URLs", flush=True)
    for start in range(0, len(urls), 30):
        purge(urls[start:start + 30])
        print(f"Purged {min(start + 30, len(urls))}/{len(urls)} URLs", flush=True)
    (Path(os.environ["RUNNER_TEMP"]) / "purged-revision").write_text(head)
    with open(os.environ["GITHUB_ENV"], "a") as env:
        print(f"PUBLISHED_SHA={head}", file=env)


if __name__ == "__main__":
    main()
