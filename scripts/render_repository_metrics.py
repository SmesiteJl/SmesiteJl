#!/usr/bin/env python3
"""Render language totals for the profile owner's owned repositories."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
from xml.sax.saxutils import escape


def api(endpoint: str):
    response = subprocess.run(
        ["gh", "api", "--paginate", "--slurp", endpoint],
        capture_output=True,
        text=True,
    )
    if response.returncode:
        # Workflow logs are public. Keep repository paths out of API errors.
        raise SystemExit("GitHub API request failed. Check the token and repository access.")
    return json.loads(response.stdout)


def repository_languages(repo: dict) -> Counter:
    totals = Counter()
    for languages in api(f'repos/{repo["full_name"]}/languages'):
        totals.update(languages)
    return totals


def account_languages(owner: str):
    repositories = [
        repo
        for page in api("user/repos?affiliation=owner&visibility=all&per_page=100")
        for repo in page
        if repo["owner"]["login"].casefold() == owner.casefold()
    ]
    private_count = sum(repo["private"] for repo in repositories)
    if not private_count:
        raise SystemExit("The token returned no private repositories. Keeping the last full card.")

    totals = Counter()
    with ThreadPoolExecutor(max_workers=4) as executor:
        for languages in executor.map(repository_languages, repositories):
            totals.update(languages)

    return len(repositories) - private_count, private_count, totals


PALETTES = {
    "dark": ("#12111a", "#f3effa", "#bcb5ca", "#302b3e", "#c8b3ff", "#9381ba"),
    "light": ("#f5f2f9", "#211a2f", "#534962", "#e4dcef", "#5934ab", "#8a74b2"),
}


def render(public_count: int, private_count: int, totals: Counter, theme: str) -> str:
    background, text, muted, track, accent, secondary = PALETTES[theme]
    top = sorted(totals.items(), key=lambda item: (-item[1], item[0]))[:5]
    total_bytes = sum(totals.values())
    other_bytes = total_bytes - sum(size for _, size in top)
    rows = top + ([("Other", other_bytes)] if other_bytes else [])
    height = 100 + 32 * len(rows)
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 {height}" role="img" aria-labelledby="title description">',
        '<title id="title">Languages across GitHub repositories</title>',
        f'<desc id="description">Share of source bytes across {public_count} public and {private_count} private repositories, as reported by GitHub.</desc>',
        f'<rect width="100%" height="100%" rx="6" fill="{background}"/>',
        '<g font-family="system-ui, sans-serif">',
        f'<text x="24" y="34" fill="{text}" font-size="21" font-weight="650">Public and private repositories</text>',
        f'<text x="24" y="59" fill="{muted}" font-size="14">{public_count} public · {private_count} private · {total_bytes / (1024 ** 2):.1f} MiB across all languages</text>',
    ]
    for index, (language, size) in enumerate(rows):
        percent = size * 100 / total_bytes
        y = 81 + index * 32
        fill = accent if index == 0 else secondary
        lines.extend([
            f'<text x="24" y="{y + 13}" fill="{text}" font-size="15">{escape(language)}</text>',
            f'<rect x="176" y="{y + 1}" width="368" height="14" rx="2" fill="{track}"/>',
            f'<rect x="176" y="{y + 1}" width="{368 * percent / 100:.2f}" height="14" rx="2" fill="{fill}"/>',
            f'<text x="616" y="{y + 13}" fill="{muted}" font-size="14" text-anchor="end">{percent:.1f}%</text>',
        ])
    if not rows:
        lines.append(f'<text x="24" y="85" fill="{muted}" font-size="14">No language data available</text>')
    return "\n".join([*lines, "</g>", "</svg>", ""])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("owner")
    parser.add_argument("output", type=Path)
    parser.add_argument("--light-output", type=Path)
    args = parser.parse_args()
    data = account_languages(args.owner)
    args.output.write_text(render(*data, theme="dark"), encoding="utf-8")
    if args.light_output:
        args.light_output.write_text(render(*data, theme="light"), encoding="utf-8")
