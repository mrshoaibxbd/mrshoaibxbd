"""Refresh the public GitHub snapshot. Run from the repo root with gh authenticated."""
import json
import subprocess
import time
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
from xml.etree import ElementTree

USER = "mrshoaibxbd"
PROJECTS = {
    "scompress": "scompress",
    "appsweep": "AppSweep",
    "sysmon-linux": "SysMon Linux",
    "lenovo-power-control-linux": "Lenovo Power Control",
    "ubuntu-setup-engine": "Ubuntu Setup Engine",
}


def api(endpoint, paginate=False):
    args = ["gh", "api", endpoint]
    if paginate:
        args.extend(["--paginate", "--jq", ".[] | @json"])
    for attempt in range(3):
        try:
            result = subprocess.check_output(args, timeout=60)
            return [json.loads(line) for line in result.splitlines()] if paginate else json.loads(result)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def snapshot(now):
    repos = api(f"users/{USER}/repos?type=owner&per_page=100", paginate=True)
    public = {r["name"]: r for r in repos if not r["private"]}
    if not PROJECTS.keys() <= public.keys():
        raise ValueError("A featured repository is no longer public")
    since = (now - timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    commits = 0
    releases = []
    for slug, name in PROJECTS.items():
        base = f"repos/{USER}/{slug}"
        release = api(f"{base}/releases/latest")
        releases.append((release["published_at"], name, release["tag_name"]))
        commits += len(api(f"{base}/commits?author={USER}&since={since}&per_page=100",
                           paginate=True))
    return (len(public), sum(r["stargazers_count"] for r in public.values()),
            commits, sorted(releases, reverse=True))


def render(day, repos, stars, commits, releases):
    rows = []
    for index, (published, name, tag) in enumerate(releases):
        y = 198 + index * 38
        label = escape(tag if len(tag) <= 15 else tag[:14] + "…")
        rows.append(f'''    <text x="26" y="{y}">{escape(name)}</text>
    <text x="320" y="{y}" fill="#67e8f9">{label}</text>
    <text x="614" y="{y}" text-anchor="end" fill="#c7c8e5">{published[:10]}</text>''')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="640" height="380" viewBox="0 0 640 380">
  <title>GitHub activity and latest releases as of {day} UTC</title>
  <style>
    @keyframes pulse {{ 50% {{ opacity: .35 }} }}
    @media (prefers-reduced-motion: no-preference) {{ circle {{ animation: pulse 3s infinite }} }}
  </style>
  <rect width="640" height="380" rx="18" fill="#101328"/>
  <g font-family="system-ui,sans-serif" fill="#f0f6fc" font-size="18">
    <circle cx="32" cy="29" r="5" fill="#4ade80"/>
    <text x="47" y="35">GitHub snapshot</text>
    <text x="614" y="35" text-anchor="end" fill="#c7c8e5">{day} UTC</text>
    <g font-size="30" font-weight="bold" fill="#c4adff">
      <text x="26" y="80">{repos}</text>
      <text x="223" y="80">{stars}</text>
      <text x="385" y="80">{commits}</text>
    </g>
    <text x="26" y="106">Public repos</text>
    <text x="223" y="106">Total stars</text>
    <text x="385" y="106">My commits · 30 days</text>
    <path d="M26 126H614" stroke="#464369"/>
    <g fill="#baa6fb" font-weight="bold">
      <text x="26" y="158">Featured projects</text>
      <text x="320" y="158">Latest release</text>
      <text x="614" y="158" text-anchor="end">Published</text>
    </g>
{chr(10).join(rows)}
  </g>
</svg>
'''


if __name__ == "__main__":
    now = datetime.now(timezone.utc)
    svg = render(now.date(), *snapshot(now))
    ElementTree.fromstring(svg)
    Path("assets/dashboard.svg").write_text(svg, encoding="utf-8")
