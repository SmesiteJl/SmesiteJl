#!/usr/bin/env python3
"""Render language totals for the profile owner's public source repositories."""

import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
from xml.sax.saxutils import escape


def api(endpoint: str):
    payload = subprocess.check_output(
        ["gh", "api", "--paginate", "--slurp", endpoint], text=True
    )
    return json.loads(payload)


def public_languages(owner: str):
    totals = Counter()
    repository_count = 0

    for page in api(f"users/{owner}/repos?type=owner&per_page=100"):
        for repo in page:
            if repo["private"] or repo["fork"] or repo["name"].casefold() == owner.casefold():
                continue
            for languages in api(f'repos/{repo["full_name"]}/languages'):
                totals.update(languages)
            repository_count += 1

    return repository_count, totals


def render(repository_count: int, totals: Counter) -> str:
    top = totals.most_common(5)
    total_bytes = sum(totals.values())
    other_bytes = total_bytes - sum(size for _, size in top)
    rows = top + ([("Other", other_bytes)] if other_bytes else [])
    height = 100 + 32 * len(rows)
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 {height}" role="img" aria-labelledby="title description">',
        '<title id="title">Languages in public repositories</title>',
        f'<desc id="description">Share of source bytes across {repository_count} public source repositories, as reported by GitHub.</desc>',
        '<rect width="100%" height="100%" rx="6" fill="#12111a"/>',
        '<g font-family="system-ui, sans-serif">',
        '<text x="24" y="34" fill="#f3effa" font-size="21" font-weight="650">Languages in public repositories</text>',
        f'<text x="24" y="59" fill="#bcb5ca" font-size="14">{repository_count} repositories · share of source bytes</text>',
    ]
    for index, (language, size) in enumerate(rows):
        percent = size * 100 / total_bytes
        y = 81 + index * 32
        fill = "#c8b3ff" if index == 0 else "#9381ba"
        lines.extend([
            f'<text x="24" y="{y + 13}" fill="#f3effa" font-size="15">{escape(language)}</text>',
            f'<rect x="176" y="{y + 1}" width="368" height="14" rx="2" fill="#302b3e"/>',
            f'<rect x="176" y="{y + 1}" width="{368 * percent / 100:.2f}" height="14" rx="2" fill="{fill}"/>',
            f'<text x="616" y="{y + 13}" fill="#bcb5ca" font-size="14" text-anchor="end">{percent:.1f}%</text>',
        ])
    if not rows:
        lines.append('<text x="24" y="85" fill="#bcb5ca" font-size="14">No language data available</text>')
    return "\n".join([*lines, "</g>", "</svg>", ""])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("owner")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(render(*public_languages(args.owner)), encoding="utf-8")
