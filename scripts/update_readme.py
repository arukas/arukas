#!/usr/bin/env python3
"""Automatically sync GitHub Stats (with Kaiti '区' badge) and Featured Projects SVG cards."""

from __future__ import annotations

import html
import json
import os
import pathlib
import re
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
README_PATH = ROOT / "README.md"
ASSETS_DIR = ROOT / "assets"

GITHUB_USER = "arukas"
FEATURED_COUNT = 5
EXCLUDE_REPOS = {GITHUB_USER.lower()}

# Fallback descriptions when a repository's GitHub description field is empty.
# Once you fill in a description on GitHub, the live GitHub description takes priority.
DESCRIPTION_FALLBACKS: dict[str, str] = {
    "arukas/ClashTray": "轻量原生 Windows Mihomo 托盘客户端，基于 C# / .NET 10 / WinUI 3 构建。",
    "arukas/nanmonee": "基于 Laravel 13 与 Horizon 的节点共享与流量配额管理面板，支持多协议订阅。",
    "arukas/nanmonee-node": "nanmonee 的 Go 节点 Agent，内嵌 sing-box 内核并支持多协议流量上报。",
    "arukas/Javi": "聊天悬浮窗助手（macOS）：屏幕感知 + 本地小模型判断意图与风险，按话术生成回复候选。",
    "arukas/scheer": "隐私优先的 Chrome 扩展（MV3），多平台电商商品信息采集并规范化推送至自有后端。",
}

THEMES = {
    "light": {
        "bg": "#FAF8FF",
        "border": "#E6DCF8",
        "title": "#7C5CBF",
        "text": "#464250",
        "icon": "#9E82D9",
        "ring": "#A98EE0",
    },
    "dark": {
        "bg": "#14131A",
        "border": "#302944",
        "title": "#C8B2F7",
        "text": "#E4E0EE",
        "icon": "#B99EF2",
        "ring": "#C8B2F7",
    },
}

LANGUAGE_COLORS = {
    "C#": "#178600",
    "PHP": "#4F5D95",
    "Go": "#00ADD8",
    "Python": "#3572A5",
    "TypeScript": "#3178c6",
    "JavaScript": "#f1e05a",
    "Rust": "#dea584",
    "Swift": "#F05138",
    "C++": "#f34b7d",
    "C": "#555555",
    "Shell": "#89e051",
    "PowerShell": "#012456",
    "Vue": "#41b883",
    "Svelte": "#ff3e00",
    "HTML": "#e34c26",
    "CSS": "#563d7c",
    "Java": "#b07219",
    "Kotlin": "#A97BFF",
    "Ruby": "#701516",
    "Dart": "#00B4AB",
    "Zig": "#ec915c",
    "Lua": "#000080",
}

REPO_OCTICON_PATH = (
    "M2 2.5A2.5 2.5 0 014.5 0h8.75a.75.75 0 01.75.75v12.5a.75.75 0 01-.75.75h-2.5"
    "a.75.75 0 110-1.5h1.75v-2h-8a1 1 0 00-.714 1.7.75.75 0 01-1.072 1.05A2.495 "
    "2.495 0 012 11.5v-9zm10.5-1V9h-8c-.356 0-.694.074-1 .208V2.5a1 1 0 011-1h8z"
    "M5 12.25v3.25a.25.25 0 00.4.2l1.45-1.087a.25.25 0 01.3 0L8.6 15.7a.25.25 0 "
    "00.4-.2v-3.25a.25.25 0 00-.25-.25h-3.5a.25.25 0 00-.25.25z"
)
STAR_OCTICON_PATH = (
    "M8 .25a.75.75 0 01.673.418l1.882 3.815 4.21.612a.75.75 0 01.416 1.279l-3.046 "
    "2.97.719 4.192a.75.75 0 01-1.088.791L8 12.347l-3.766 1.98a.75.75 0 01-1.088-"
    ".79l.72-4.194L.818 6.374a.75.75 0 01.416-1.28l4.21-.611L7.327.668A.75.75 0 "
    "018 .25zm0 2.445L6.615 5.5a.75.75 0 01-.564.41l-3.097.45 2.24 2.184a.75.75 0 "
    "01.216.664l-.528 3.084 2.769-1.456a.75.75 0 01.698 0l2.77 1.456-.53-3.084a.75"
    ".75 0 01.216-.664l2.24-2.183-3.096-.45a.75.75 0 01-.564-.41L8 2.694v.001z"
)
FORK_OCTICON_PATH = (
    "M5 3.25a.75.75 0 11-1.5 0 .75.75 0 011.5 0zm0 2.122a2.25 2.25 0 10-1.5 0v.878"
    "A2.25 2.25 0 005.75 8.5h1.5v2.128a2.251 2.251 0 101.5 0V8.5h1.5a2.25 2.25 0 "
    "002.25-2.25v-.878a2.25 2.25 0 10-1.5 0v.878a.75.75 0 01-.75.75h-4.5A.75.75 0 "
    "015 6.25v-.878zm3.75 7.378a.75.75 0 11-1.5 0 .75.75 0 011.5 0zm3-8.75a.75.75 "
    "0 100-1.5.75.75 0 000 1.5z"
)
COMMIT_OCTICON_PATH = (
    "M10.5 7.75a2.5 2.5 0 11-5 0 2.5 2.5 0 015 0zm1.43.75a4.002 4.002 0 01-7.86 "
    "0H.75a.75.75 0 110-1.5h3.32a4.001 4.001 0 017.86 0h3.32a.75.75 0 110 1.5h-3.32z"
)
HISTORY_OCTICON_PATH = (
    "M1.643 3.143L.427 1.927A.25.25 0 000 2.104V5.75c0 .138.112.25.25.25h3.646a.25.25 "
    "0 00.177-.427L2.715 4.215a6.5 6.5 0 11-1.18 4.458.75.75 0 10-1.493.154 8.001 8.001 "
    "0 101.6-5.684zM7.75 4a.75.75 0 01.75.75v2.992l2.028.812a.75.75 0 01-.557 "
    "1.392l-2.5-1A.75.75 0 017 8.25v-3.5A.75.75 0 017.75 4z"
)
PR_OCTICON_PATH = (
    "M7.177 3.073L9.573.677A.25.25 0 0110 .854v4.792a.25.25 0 01-.427.177L7.177 "
    "3.427a.25.25 0 010-.354zM3.75 2.5a.75.75 0 100 1.5.75.75 0 000-1.5zm-2.25.75a2.25 "
    "2.25 0 113 2.122v5.256a2.251 2.251 0 11-1.5 0V5.372A2.25 2.25 0 011.5 3.25zM11 "
    "2.5h-1V4h1a1 1 0 011 1v5.628a2.251 2.251 0 101.5 0V5A2.5 2.5 0 0011 2.5zm1 "
    "10.25a.75.75 0 111.5 0 .75.75 0 01-1.5 0zM3.75 12a.75.75 0 100 1.5.75.75 0 000-1.5z"
)
ISSUE_OCTICON_PATH = (
    "M8 1.5a6.5 6.5 0 100 13 6.5 6.5 0 000-13zM0 8a8 8 0 1116 0A8 8 0 010 8zm9 3a1 1 "
    "0 11-2 0 1 1 0 012 0zm-.25-6.25a.75.75 0 00-1.5 0v3.5a.75.75 0 001.5 0v-3.5z"
)

# Exact Kaiti SC Bold (华文楷体 简体粗体) vector glyph outline for '区', centered at (0, 0).
KAITI_QU_PATH = (
    "M2.02 1.58 Q0.12 4.05 -2.58 6.05 Q-5.28 8.05 -8.07 9.12 Q-9.33 9.63 -9.61 9.28 "
    "Q-9.88 8.93 -8.72 8.09 Q-7.51 7.21 -6.39 6.33 Q-5.28 5.44 -4.24 4.42 Q-3.19 3.4 "
    "-2.19 2.14 Q-1.19 0.88 -0.16 -0.74 Q-1.0 -1.58 -1.76 -2.25 Q-2.53 -2.93 -3.3 -3.58 "
    "Q-4.07 -4.23 -4.83 -4.88 Q-5.6 -5.53 -6.44 -6.33 Q-7.79 -7.67 -7.54 -8.04 "
    "Q-7.28 -8.42 -5.51 -7.58 Q-4.86 -7.26 -4.0 -6.77 Q-3.14 -6.28 -2.24 -5.7 "
    "Q-1.33 -5.12 -0.42 -4.52 Q0.49 -3.91 1.23 -3.35 Q2.67 -6.0 3.09 -7.93 "
    "Q3.51 -9.86 3.14 -10.93 Q2.58 -12.47 3.25 -12.82 Q3.93 -13.16 6.07 -11.81 "
    "Q7.09 -11.16 7.62 -10.65 Q8.16 -10.14 8.3 -9.72 Q8.44 -9.3 8.23 -8.93 "
    "Q8.02 -8.56 7.6 -8.19 Q7.28 -7.91 6.79 -7.14 Q6.3 -6.37 5.51 -4.74 "
    "Q5.09 -3.91 4.67 -3.14 Q4.26 -2.37 3.74 -1.44 Q5.42 -0.09 6.58 0.95 "
    "Q7.74 2.0 8.44 2.91 Q9.14 3.81 9.49 4.7 Q9.84 5.58 9.93 6.6 Q10.12 9.12 9.21 9.38 "
    "Q8.3 9.63 6.81 7.44 Q5.79 6.0 4.65 4.61 Q3.51 3.21 2.76 2.4 Z "
    "M-10.3 -15.21 Q-7.51 -15.35 -3.93 -15.89 Q-0.35 -16.42 4.02 -17.35 "
    "Q7.09 -18.0 8.97 -17.93 Q10.86 -17.86 12.02 -16.93 Q12.86 -16.23 12.77 -15.75 "
    "Q12.67 -15.26 11.47 -15.07 Q10.53 -14.93 9.44 -14.79 Q8.35 -14.65 6.93 -14.51 "
    "Q5.51 -14.37 3.67 -14.21 Q1.84 -14.05 -0.67 -13.86 Q-2.77 -13.72 -4.35 -13.61 "
    "Q-5.93 -13.49 -7.07 -13.42 Q-8.21 -13.35 -9.05 -13.35 Q-9.88 -13.35 -10.49 -13.4 "
    "Q-10.49 -11.53 -10.54 -9.39 Q-10.58 -7.26 -10.68 -4.19 Q-10.77 -1.12 -10.93 3.16 "
    "Q-11.09 7.44 -11.33 13.53 Q-8.26 13.3 -5.38 13.07 Q-2.49 12.84 0.04 12.61 "
    "Q2.58 12.37 4.67 12.11 Q6.77 11.86 8.26 11.58 Q10.53 11.21 12.13 11.39 "
    "Q13.74 11.58 14.86 12.51 Q16.77 14.09 16.35 14.88 Q15.93 15.67 12.53 15.21 "
    "Q9.33 14.84 4.21 14.91 Q-0.91 14.98 -6.95 15.53 Q-8.07 15.63 -8.86 15.75 "
    "Q-9.65 15.86 -10.28 16.05 Q-10.91 16.23 -11.46 16.54 Q-12.02 16.84 -12.63 17.26 "
    "Q-13.19 17.67 -13.59 17.84 Q-13.98 18.0 -14.32 17.88 Q-14.67 17.77 -15.02 17.32 "
    "Q-15.37 16.88 -15.88 16.09 Q-16.35 15.35 -16.56 14.88 Q-16.77 14.42 -16.74 14.12 "
    "Q-16.72 13.81 -16.42 13.54 Q-16.12 13.26 -15.6 12.88 Q-15.33 12.7 -15.09 12.25 "
    "Q-14.86 11.81 -14.68 10.74 Q-14.49 9.67 -14.35 7.77 Q-14.21 5.86 -14.07 2.7 "
    "Q-13.88 -1.77 -13.84 -4.7 Q-13.79 -7.63 -13.9 -9.52 Q-14.02 -11.4 -14.25 -12.42 "
    "Q-14.49 -13.44 -14.86 -14.09 Q-15.37 -14.93 -15.44 -15.46 Q-15.51 -16.0 -15.0 -16.16 "
    "Q-14.49 -16.33 -13.35 -16.09 Q-12.21 -15.86 -11.26 -15.54 Z"
)


def github_headers() -> dict[str, str]:
    headers = {
        "User-Agent": f"{GITHUB_USER}-profile-sync/1.0 (+https://github.com/{GITHUB_USER})",
        "Accept": "application/vnd.github+json",
    }
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def http_get_with_headers(url: str, headers: dict[str, str]) -> tuple[bytes, dict[str, str]]:
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=25) as resp:
        resp_headers = {k.lower(): v for k, v in resp.headers.items()}
        return resp.read(), resp_headers


def graphql_query(query: str, variables: dict) -> dict:
    payload_bytes = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload_bytes,
        headers={
            **github_headers(),
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_user_stats(username: str, owned_repos: list[dict]) -> dict[str, int]:
    """Fetch Total Stars, Total Commits, Total PRs, Total Issues, and Contributed To (last year)."""
    headers = github_headers()
    total_stars = sum(int(r.get("stargazers_count", 0)) for r in owned_repos)
    total_commits = 0
    total_prs = 0
    total_issues = 0
    contributed_to = 0

    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        gql = graphql_query(
            """
            query($login: String!) {
              user(login: $login) {
                pullRequests { totalCount }
                issues { totalCount }
                repositoriesContributedTo(
                  first: 1,
                  contributionTypes: [COMMIT, ISSUE, PULL_REQUEST, REPOSITORY]
                ) { totalCount }
                contributionsCollection {
                  totalCommitContributions
                  restrictedContributionsCount
                }
              }
            }
            """,
            {"login": username},
        )
        user_data = (gql.get("data") or {}).get("user") or {}
        total_prs = int((user_data.get("pullRequests") or {}).get("totalCount", 0))
        total_issues = int((user_data.get("issues") or {}).get("totalCount", 0))
        contributed_to = int(
            (user_data.get("repositoriesContributedTo") or {}).get("totalCount", 0)
        )
        cc = user_data.get("contributionsCollection") or {}
        year_commits = int(cc.get("totalCommitContributions", 0)) + int(
            cc.get("restrictedContributionsCount", 0)
        )
        total_commits = year_commits

    # Total all-time public commits via Search Commits API (falls back to year_commits if unavailable)
    try:
        q = urllib.parse.quote(f"author:{username}")
        body, _ = http_get_with_headers(
            f"https://api.github.com/search/commits?q={q}&per_page=1", headers
        )
        search_commits = int(json.loads(body.decode("utf-8")).get("total_count", 0))
        if search_commits > total_commits:
            total_commits = search_commits
    except (urllib.error.URLError, TimeoutError, ValueError):
        pass

    # Fallback for PRs / Issues when running locally without GITHUB_TOKEN
    if not token:
        try:
            q_pr = urllib.parse.quote(f"author:{username} type:pr")
            body, _ = http_get_with_headers(
                f"https://api.github.com/search/issues?q={q_pr}&per_page=1", headers
            )
            total_prs = int(json.loads(body.decode("utf-8")).get("total_count", 0))
        except (urllib.error.URLError, TimeoutError, ValueError):
            pass
        try:
            q_issue = urllib.parse.quote(f"author:{username} type:issue")
            body, _ = http_get_with_headers(
                f"https://api.github.com/search/issues?q={q_issue}&per_page=1", headers
            )
            total_issues = int(json.loads(body.decode("utf-8")).get("total_count", 0))
        except (urllib.error.URLError, TimeoutError, ValueError):
            pass
        contributed_to = sum(1 for r in owned_repos if not r.get("fork"))

    return {
        "stars": total_stars,
        "commits": total_commits,
        "prs": total_prs,
        "issues": total_issues,
        "contributed_to": contributed_to,
    }


def render_stats_svg(stats: dict[str, int], mode: str) -> str:
    palette = THEMES[mode]
    rows = [
        (STAR_OCTICON_PATH, "Total Stars Earned:", format_compact_count(stats["stars"]), "stars"),
        (HISTORY_OCTICON_PATH, "Total Commits:", format_compact_count(stats["commits"]), "commits"),
        (PR_OCTICON_PATH, "Total PRs:", format_compact_count(stats["prs"]), "prs"),
        (ISSUE_OCTICON_PATH, "Total Issues:", format_compact_count(stats["issues"]), "issues"),
        (
            REPO_OCTICON_PATH,
            "Contributed to (last year):",
            format_compact_count(stats["contributed_to"]),
            "contribs",
        ),
    ]

    stat_rows_svg: list[str] = []
    for idx, (icon_path, label, value, testid) in enumerate(rows):
        y_off = idx * 25
        stat_rows_svg.append(
            f'      <g transform="translate(0, {y_off})">\n'
            f'        <g transform="translate(25, 0)">\n'
            f'          <svg data-testid="icon" class="icon" viewBox="0 0 16 16" version="1.1" width="16" height="16">\n'
            f'            <path fill-rule="evenodd" d="{icon_path}"/>\n'
            f"          </svg>\n"
            f'          <text class="stat bold" x="25" y="12.5">{html.escape(label)}</text>\n'
            f'          <text class="stat bold" x="224" y="12.5" data-testid="{testid}">{html.escape(value)}</text>\n'
            f"        </g>\n"
            f"      </g>"
        )

    rows_block = "\n".join(stat_rows_svg)
    aria_desc = (
        f"Total Stars Earned: {stats['stars']}, Total Commits: {stats['commits']}, "
        f"Total PRs: {stats['prs']}, Total Issues: {stats['issues']}, "
        f"Contributed to (last year): {stats['contributed_to']}, Grade: 区"
    )

    return f"""<svg width="467" height="195" viewBox="0 0 467 195" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="descId">
  <title id="titleId">GitHub Stats · 区</title>
  <desc id="descId">{html.escape(aria_desc)}</desc>
  <style>
    .header {{
      font: 600 18px 'Segoe UI', Ubuntu, -apple-system, BlinkMacSystemFont, Sans-Serif;
      fill: {palette['title']};
    }}
    @supports(-moz-appearance: auto) {{
      .header {{ font-size: 15.5px; }}
    }}
    .stat {{
      font: 600 14px 'Segoe UI', Ubuntu, "Helvetica Neue", -apple-system, BlinkMacSystemFont, Sans-Serif;
      fill: {palette['text']};
    }}
    @supports(-moz-appearance: auto) {{
      .stat {{ font-size: 12px; }}
    }}
    .bold {{ font-weight: 700; }}
    .icon {{
      fill: {palette['icon']};
      display: block;
    }}
    .rank-circle-rim {{
      stroke: {palette['ring']};
      fill: none;
      stroke-width: 6;
      opacity: 0.22;
    }}
    .rank-circle {{
      stroke: {palette['ring']};
      fill: none;
      stroke-width: 6;
      stroke-linecap: round;
      opacity: 0.88;
    }}
    .rank-glyph {{
      fill: {palette['text']};
    }}
  </style>
  <rect x="0.5" y="0.5" rx="12" width="466" height="194" fill="{palette['bg']}" stroke="{palette['border']}" stroke-opacity="1" />
  <g transform="translate(25, 35)">
    <text x="0" y="0" class="header">GitHub Stats</text>
  </g>
  <g transform="translate(0, 55)">
    <g data-testid="rank-circle" transform="translate(380.5, 55.5)">
      <circle class="rank-circle-rim" cx="0" cy="0" r="40" />
      <circle class="rank-circle" cx="0" cy="0" r="40" />
      <path class="rank-glyph" d="{KAITI_QU_PATH}" />
    </g>
    <svg x="0" y="0">
{rows_block}
    </svg>
  </g>
</svg>
"""


def generate_stats_cards(stats: dict[str, int]) -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    for mode in ("light", "dark"):
        svg_content = render_stats_svg(stats, mode)
        (ASSETS_DIR / f"stats-{mode}.svg").write_text(svg_content, encoding="utf-8")


def fetch_repo_commit_count(full_name: str, default_branch: str) -> int:
    """Get total commit count on the default branch using the REST Link header."""
    headers = github_headers()
    branch_q = urllib.parse.quote(default_branch or "main")
    url = f"https://api.github.com/repos/{full_name}/commits?sha={branch_q}&per_page=1"
    try:
        body, resp_headers = http_get_with_headers(url, headers)
        link_header = resp_headers.get("link", "")
        match = re.search(r'[?&]page=(\d+)>;\s*rel="last"', link_header)
        if match:
            return int(match.group(1))
        items = json.loads(body.decode("utf-8"))
        if isinstance(items, list):
            return len(items)
    except (urllib.error.URLError, TimeoutError, ValueError):
        pass
    return 0


def fetch_language_color(full_name: str, lang_name: str | None) -> str:
    if not lang_name:
        return "#9E82D9"
    if lang_name in LANGUAGE_COLORS:
        return LANGUAGE_COLORS[lang_name]
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not token or "/" not in full_name:
        return "#9E82D9"
    owner, name = full_name.split("/", 1)
    try:
        payload = graphql_query(
            """
            query($owner: String!, $name: String!) {
              repository(owner: $owner, name: $name) {
                primaryLanguage { color }
              }
            }
            """,
            {"owner": owner, "name": name},
        )
        color = (
            (((payload.get("data") or {}).get("repository") or {}).get("primaryLanguage"))
            or {}
        ).get("color")
        if color:
            return color
    except (urllib.error.URLError, TimeoutError, ValueError):
        pass
    return "#9E82D9"


def fetch_owned_repos(username: str) -> list[dict]:
    headers = github_headers()
    url = f"https://api.github.com/users/{username}/repos?type=owner&sort=pushed&per_page=100"
    body, _ = http_get_with_headers(url, headers)
    return json.loads(body.decode("utf-8"))


def fetch_featured_projects(raw_repos: list[dict], limit: int) -> list[dict]:
    candidates: list[dict] = []
    for repo in raw_repos:
        if repo.get("private") or repo.get("fork") or repo.get("archived"):
            continue
        if (repo.get("name") or "").lower() in EXCLUDE_REPOS:
            continue
        full_name = repo["full_name"]
        repo["_commits"] = fetch_repo_commit_count(
            full_name, repo.get("default_branch") or "main"
        )
        candidates.append(repo)

    candidates.sort(
        key=lambda r: (
            int(r.get("stargazers_count", 0)),
            int(r.get("_commits", 0)),
            r.get("pushed_at") or "",
        ),
        reverse=True,
    )

    featured = candidates[:limit]
    for repo in featured:
        full_name = repo["full_name"]
        repo["_lang_color"] = fetch_language_color(full_name, repo.get("language"))
        if not (repo.get("description") or "").strip():
            repo["description"] = DESCRIPTION_FALLBACKS.get(full_name, "")
    return featured


def format_compact_count(count: int) -> str:
    if count < 1000:
        return str(count)
    formatted = f"{count / 1000:.1f}k"
    return formatted.replace(".0k", "k")


def estimate_text_width(text: str, font_px: float) -> float:
    total = 0.0
    for ch in text:
        if unicodedata.east_asian_width(ch) in ("W", "F"):
            total += font_px * 1.04
        elif ch in "ilI.,:;'!| ":
            total += font_px * 0.34
        elif ch in "mwMW@%":
            total += font_px * 0.82
        else:
            total += font_px * 0.56
    return total


def truncate_description(desc: str, max_px: float = 676.0) -> str:
    cleaned = re.sub(r"\s+", " ", (desc or "").strip())
    if not cleaned:
        return "No description provided."
    if estimate_text_width(cleaned, 13.0) <= max_px:
        return cleaned

    acc: list[str] = []
    width = 0.0
    budget = max_px - estimate_text_width("...", 13.0)
    for ch in cleaned:
        ch_w = estimate_text_width(ch, 13.0)
        if width + ch_w > budget:
            break
        acc.append(ch)
        width += ch_w

    truncated = "".join(acc).rstrip()
    if " " in truncated and all(ord(c) < 128 for c in truncated[-12:]):
        last_space = truncated.rfind(" ")
        if last_space > len(truncated) - 14:
            truncated = truncated[:last_space].rstrip(" ,;:-")
    return f"{truncated}..."


def render_project_svg(repo: dict, mode: str) -> str:
    palette = THEMES[mode]
    full_name = html.escape(repo["full_name"])
    description = html.escape(truncate_description(repo.get("description") or ""))
    lang = repo.get("language")
    lang_color = repo.get("_lang_color") or palette["icon"]
    stars = int(repo.get("stargazers_count", 0))
    forks = int(repo.get("forks_count", 0))
    commits = int(repo.get("_commits", 0))

    meta_groups: list[str] = []
    cursor_x = 0.0

    if lang:
        escaped_lang = html.escape(lang)
        meta_groups.append(
            f'<g transform="translate({cursor_x:.1f}, 0)">'
            f'<g data-testid="primary-lang">'
            f'<circle data-testid="lang-color" cx="0" cy="-5" r="6" fill="{lang_color}" />'
            f'<text data-testid="lang-name" class="gray" x="15">{escaped_lang}</text>'
            f"</g>"
            f"</g>"
        )
        cursor_x += 15.0 + estimate_text_width(lang, 12.0) + 18.0

    if stars > 0:
        stars_str = format_compact_count(stars)
        meta_groups.append(
            f'<g transform="translate({cursor_x:.1f}, 0)">'
            f'<svg class="icon" y="-12" viewBox="0 0 16 16" version="1.1" width="16" height="16">'
            f'<path fill-rule="evenodd" d="{STAR_OCTICON_PATH}"/>'
            f"</svg>"
            f'<g transform="translate(20, 0)">'
            f'<text data-testid="stargazers" class="gray">{stars_str}</text>'
            f"</g>"
            f"</g>"
        )
        cursor_x += 20.0 + estimate_text_width(stars_str, 12.0) + 18.0

    if forks > 0:
        forks_str = format_compact_count(forks)
        meta_groups.append(
            f'<g transform="translate({cursor_x:.1f}, 0)">'
            f'<svg class="icon" y="-12" viewBox="0 0 16 16" version="1.1" width="16" height="16">'
            f'<path fill-rule="evenodd" d="{FORK_OCTICON_PATH}"/>'
            f"</svg>"
            f'<g transform="translate(20, 0)">'
            f'<text data-testid="forkcount" class="gray">{forks_str}</text>'
            f"</g>"
            f"</g>"
        )
        cursor_x += 20.0 + estimate_text_width(forks_str, 12.0) + 18.0

    if commits > 0:
        commit_label = f"{commits:,} commit" if commits == 1 else f"{commits:,} commits"
        meta_groups.append(
            f'<g transform="translate({cursor_x:.1f}, 0)">'
            f'<svg class="icon" y="-12" viewBox="0 0 16 16" version="1.1" width="16" height="16">'
            f'<path fill-rule="evenodd" d="{COMMIT_OCTICON_PATH}"/>'
            f"</svg>"
            f'<g transform="translate(20, 0)">'
            f'<text data-testid="commitcount" class="gray">{commit_label}</text>'
            f"</g>"
            f"</g>"
        )

    meta_svg = "\n      ".join(meta_groups)
    aria_desc = f"{full_name} — {stars:,} stars, {commits:,} commits"

    return f"""<svg width="738" height="120" viewBox="0 0 738 120" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{aria_desc}">
  <title>{full_name}</title>
  <style>
    .header {{
      font: 600 18px 'Segoe UI', Ubuntu, -apple-system, BlinkMacSystemFont, 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', Sans-Serif;
      fill: {palette['title']};
    }}
    @supports(-moz-appearance: auto) {{
      .header {{ font-size: 15.5px; }}
    }}
    .description {{
      font: 400 13px 'Segoe UI', Ubuntu, -apple-system, BlinkMacSystemFont, 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', Sans-Serif;
      fill: {palette['text']};
    }}
    .gray {{
      font: 400 12px 'Segoe UI', Ubuntu, -apple-system, BlinkMacSystemFont, Sans-Serif;
      fill: {palette['text']};
    }}
    .icon {{
      fill: {palette['icon']};
      display: block;
    }}
  </style>
  <rect x="0.5" y="0.5" rx="12" width="737" height="119" fill="{palette['bg']}" stroke="{palette['border']}" stroke-opacity="1" />
  <g transform="translate(25, 35)">
    <svg class="icon" x="0" y="-13" viewBox="0 0 16 16" version="1.1" width="16" height="16">
      <path fill-rule="evenodd" d="{REPO_OCTICON_PATH}"/>
    </svg>
    <g transform="translate(25, 0)">
      <text x="0" y="0" class="header">{full_name}</text>
    </g>
  </g>
  <g transform="translate(0, 55)">
    <text class="description" x="25" y="-5">
      <tspan dy="1.2em" x="25">{description}</tspan>
    </text>
    <g transform="translate(30, 45)">
      {meta_svg}
    </g>
  </g>
</svg>
"""


def generate_project_cards(repos: list[dict]) -> str:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    expected_prefixes = {f"project-{idx}-" for idx in range(1, len(repos) + 1)}
    for old_svg in ASSETS_DIR.glob("project-*.svg"):
        if not any(old_svg.name.startswith(prefix) for prefix in expected_prefixes):
            old_svg.unlink()

    rows: list[str] = []
    for idx, repo in enumerate(repos, start=1):
        full_name = repo["full_name"]
        commits = int(repo.get("_commits", 0))
        commit_word = "commit" if commits == 1 else "commits"
        for mode in ("light", "dark"):
            svg_content = render_project_svg(repo, mode)
            (ASSETS_DIR / f"project-{idx}-{mode}.svg").write_text(
                svg_content, encoding="utf-8"
            )

        repo_url = f"https://github.com/{full_name}"
        alt_suffix = f" ({commits:,} {commit_word})" if commits > 0 else ""
        rows.append(
            f'<p align="left">\n'
            f'  <a href="{repo_url}">'
            f"<picture>"
            f'<source media="(prefers-color-scheme: dark)" srcset="./assets/project-{idx}-dark.svg" />'
            f'<source media="(prefers-color-scheme: light)" srcset="./assets/project-{idx}-light.svg" />'
            f'<img align="center" alt="{html.escape(full_name)}{alt_suffix}" src="./assets/project-{idx}-light.svg" />'
            f"</picture>"
            f"</a>\n"
            f"</p>"
        )
    return "\n".join(rows)


def replace_section(content: str, marker: str, body: str) -> str:
    pattern = re.compile(
        rf"(<!-- {re.escape(marker)}:START -->).*?(<!-- {re.escape(marker)}:END -->)",
        re.DOTALL,
    )
    replacement = f"<!-- {marker}:START -->\n{body}\n<!-- {marker}:END -->"
    new_content, count = pattern.subn(lambda _: replacement, content)
    if count == 0:
        raise RuntimeError(f"Marker {marker} not found in README.md")
    return new_content


def main() -> int:
    readme = README_PATH.read_text(encoding="utf-8")

    try:
        owned_repos = fetch_owned_repos(GITHUB_USER)
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        print(f"Error: failed to fetch repositories ({exc})", file=sys.stderr)
        return 1

    try:
        stats = fetch_user_stats(GITHUB_USER, owned_repos)
        generate_stats_cards(stats)
        print(
            f"Synced stats card (区): {stats['stars']} ★, {stats['commits']} commits, "
            f"{stats['prs']} PRs, {stats['issues']} issues, {stats['contributed_to']} repos"
        )
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as exc:
        print(f"Warning: failed to update stats card ({exc})", file=sys.stderr)

    try:
        featured = fetch_featured_projects(owned_repos, FEATURED_COUNT)
        if featured:
            readme = replace_section(
                readme, "PROJECTS", generate_project_cards(featured)
            )
            summary = ", ".join(
                f"{r['full_name']} ({r['stargazers_count']} ★, {r['_commits']} commits)"
                for r in featured
            )
            print(f"Synced top {len(featured)} featured projects: {summary}")
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as exc:
        print(
            f"Warning: failed to fetch featured projects ({exc}); keeping existing section.",
            file=sys.stderr,
        )
        return 1

    README_PATH.write_text(readme, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
