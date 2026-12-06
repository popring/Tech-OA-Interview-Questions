#!/usr/bin/env python3
"""Render the Chinese question bank from an English upstream checkout.

The upstream repository (perixtar/Tech-OA-Interview-Questions) regenerates its
English README.md, question-bank/ and formats/ every hour. This fork does not
merge those generated files. Instead it reads them from an upstream checkout,
translates the fixed UI text, looks up every question title in
translations/titles.json, and writes the Chinese pages here.

Titles without a translation stay in English, so new upstream questions show
up immediately and can be translated later:

    python3 scripts/translate-zh.py --source ../upstream
    python3 scripts/translate-zh.py --source ../upstream --check
    python3 scripts/translate-zh.py --source ../upstream --missing missing.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Sequence

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from question_bank_pages import (  # noqa: E402
    BOTTOM_ANCHOR,
    PAGE_HARD_LIMIT_BYTES,
    PAGE_NAV_END,
    PAGE_NAV_START,
    PAGE_TARGET_BYTES,
    ROOT,
    load_question_bank,
    paginate_rows,
)

UPSTREAM_REPO = "https://github.com/perixtar/Tech-OA-Interview-Questions"
TITLES_FILE = ROOT / "translations" / "titles.json"
FORMATS_DIR = ROOT / "formats"
QUESTION_BANK_DIR = ROOT / "question-bank"

TABLE_HEADER = "| 公司 | OA / 面试题 | 题型 | 练习 | 更新日期 |"
TABLE_DIVIDER = "| :-- | :-- | :-- | :-: | :-- |"
FORMAT_TABLE_HEADER = "| 公司 | OA / 面试题 | 练习 | 更新日期 |"
FORMAT_TABLE_DIVIDER = "| :-- | :-- | :-: | :-- |"
LEGEND = "<sub>按时间倒序 · 🔥 两周内 · 🆕 45 天内 · 题目标题为中文翻译，下方小字为英文原题名</sub>"

# Upstream format label → (Chinese label, format page slug), in display order.
FORMATS = {
    "Coding": ("算法", "coding"),
    "SQL": ("SQL", "sql"),
    "System design": ("系统设计", "system-design"),
    "Low-level design": ("低层设计", "low-level-design"),
    "AI coding": ("AI 编程", "ai-coding"),
}
MONTHS = {
    name: index
    for index, name in enumerate(
        "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), start=1
    )
}

ROW = re.compile(
    r"^\|(?P<company>\*\*.*?\*\*)"
    r"\|\[(?P<title>.*?)\]\((?P<url>https://www\.fastprep\.io/[^)\s]+)\)"
    r"\|(?P<label>[^|]+)"
    r"\|\[!\[Practice\]\[p\]\]\((?P=url)\)"
    r"\|(?P<marker>🔥 |🆕 )?(?P<mon>[A-Z][a-z]{2}) (?P<day>\d{2}), (?P<year>\d{4})\|$"
)
COMPANY_SUMMARY = re.compile(
    r"^<summary><b>🏢 Full company list \((?P<count>\d+)\+\) — click to expand</b></summary>$"
)
SUBMIT_LINE = re.compile(
    r"^\[Submit an OA\]\((?P<submit>[^)]+)\) · \[Discord\]\((?P<discord>[^)]+)\) · \[Guide\]\(CONTRIBUTING\.md\)$"
)

# Prefix lines rewritten verbatim. Lines not listed here and not matched by a
# rule below pass through unchanged and are reported as untranslated.
PREFIX_LINES = {
    "# 2026 & 2027 Tech OA & Interview Questions": (
        "# 2026 & 2027 科技公司 OA 与面试题\n\n"
        f"> 本仓库是 [{UPSTREAM_REPO.removeprefix('https://github.com/')}]({UPSTREAM_REPO}) "
        "的中文翻译版，题目数据每小时从原仓库同步。题目链接指向 FastPrep 的英文练习页。"
    ),
    "## 🗂️ Question Bank": "## 🗂️ 题库",
    "[⬇ bottom](#bottom)": "[⬇ 跳到底部](#bottom)",
    "<sub>Newest first · 🔥 2 weeks · 🆕 45 days</sub>": LEGEND,
}
PASSTHROUGH = re.compile(
    r"^(|<a id=\"[\w-]+\"></a>|</?details>|<br/>|\[p\]: .*|<!-- [\w-]+:(start|end) -->)$"
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source",
        type=Path,
        required=True,
        help="Checkout of the English upstream repository.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Exit nonzero if the Chinese pages are not current.",
    )
    parser.add_argument(
        "--missing",
        type=Path,
        help="Write the titles that have no translation to this JSON file.",
    )
    return parser.parse_args()


def load_titles(path: Path = TITLES_FILE) -> dict[str, str]:
    titles = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if not isinstance(titles, dict) or not all(
        isinstance(key, str) and isinstance(value, str) for key, value in titles.items()
    ):
        raise ValueError(f"{path} must be a JSON object of strings")
    return titles


def markdown_text(value: str) -> str:
    return value.replace("|", "&#124;").replace("[", "&#91;").replace("]", "&#93;")


class Translator:
    def __init__(self, titles: dict[str, str]):
        self.titles = titles
        self.missing: dict[str, None] = {}
        self.untranslated_lines: dict[str, None] = {}

    def title_cell(self, title: str, url: str) -> str:
        chinese = self.titles.get(title, "").strip()
        if not chinese:
            self.missing.setdefault(title)
            return f"[{title}]({url})"
        if chinese == title:
            # Proper names such as "Camel Cards" are kept as-is on purpose.
            return f"[{title}]({url})"
        return f"[{markdown_text(chinese)}]({url})<br><sub>{title}</sub>"

    def row(self, line: str) -> tuple[str, str]:
        """Translate one question-bank row; return (format label, row)."""
        match = ROW.fullmatch(line)
        if not match:
            raise ValueError(f"unrecognized question row: {line[:160]}")
        label = match["label"].strip()
        if label not in FORMATS:
            raise ValueError(f"unknown format {label!r} in row: {line[:160]}")
        updated = (
            f"{match['marker'] or ''}{match['year']}-"
            f"{MONTHS[match['mon']]:02d}-{match['day']}"
        )
        cells = [
            match["company"],
            self.title_cell(match["title"], match["url"]),
            FORMATS[label][0],
            f"[![练习][p]]({match['url']})",
            updated,
        ]
        return label, "|" + "|".join(cells) + "|"

    def prefix_line(self, line: str, format_links: str) -> str:
        if line in PREFIX_LINES:
            return PREFIX_LINES[line]
        if match := COMPANY_SUMMARY.fullmatch(line):
            return f"<summary><b>🏢 完整公司列表（{match['count']}+）— 点击展开</b></summary>"
        if match := SUBMIT_LINE.fullmatch(line):
            return (
                f"[提交 OA（英文，提交到原仓库）]({match['submit']}) · "
                f"[Discord]({match['discord']}) · [贡献指南](CONTRIBUTING.md)"
            )
        if line.startswith("<sub><b>Formats:</b>"):
            return format_links
        if PASSTHROUGH.fullmatch(line) or line.endswith("."):
            # The company list is one long line of names ending in a period.
            return line
        self.untranslated_lines.setdefault(line)
        return line


def format_links(counts: Counter) -> str:
    links = [
        f"[{zh} ({counts[label]:,})](formats/{slug}.md)"
        for label, (zh, slug) in FORMATS.items()
        if counts[label]
    ]
    return "<sub><b>题型：</b>" + " · ".join(links) + "</sub>"


def nav(page_number: int, previous_href: str | None, next_href: str | None) -> str:
    links = []
    if previous_href:
        links.append(f"[← 上一页]({previous_href})")
    links.append(f"第 {page_number} 页")
    if next_href:
        links.append(f"[下一页 →]({next_href})")
    return "\n".join([PAGE_NAV_START, "<sub>" + " · ".join(links) + "</sub>", PAGE_NAV_END])


def table(header: str, divider: str, rows: Sequence[str]) -> str:
    # Blank lines around the table: GitHub Pages (kramdown) drops the whole
    # table when another block touches it; github.com renders either way.
    return "\n".join([header, divider, *rows, "", BOTTOM_ANCHOR]) + "\n"


def render_question_pages(prefix: str, rows: list[str]) -> dict[Path, str]:
    def render(page_number: int, page_rows: Sequence[str], has_next: bool) -> str:
        if page_number == 1:
            head = prefix
            if has_next:
                head += "\n\n" + nav(1, None, "question-bank/page-2.md")
        else:
            previous = "../README.md#question-bank" if page_number == 2 else f"page-{page_number - 1}.md"
            following = f"page-{page_number + 1}.md" if has_next else None
            head = "\n\n".join(
                [
                    f"# 题库 — 第 {page_number} 页",
                    nav(page_number, previous, following),
                    LEGEND,
                    "[p]: ../assets/practice-button.svg",
                ]
            )
        return head + "\n\n" + table(TABLE_HEADER, TABLE_DIVIDER, page_rows)

    pages = paginate_rows(
        rows, render, target_bytes=PAGE_TARGET_BYTES, hard_limit_bytes=PAGE_HARD_LIMIT_BYTES
    )
    output: dict[Path, str] = {}
    for number, page_rows in enumerate(pages, start=1):
        path = ROOT / "README.md" if number == 1 else QUESTION_BANK_DIR / f"page-{number}.md"
        output[path] = render(number, page_rows, number < len(pages))
    return output


def render_format_pages(rows_by_label: dict[str, list[str]]) -> dict[Path, str]:
    output: dict[Path, str] = {}
    for label, rows in rows_by_label.items():
        zh, slug = FORMATS[label]

        def page_path(number: int) -> Path:
            return FORMATS_DIR / (f"{slug}.md" if number == 1 else f"{slug}-page-{number}.md")

        def render(number: int, page_rows: Sequence[str], has_next: bool) -> str:
            links = ["[← 返回全部题目](../README.md#question-bank)"]
            if number > 1:
                links.append(f"[← 上一页]({page_path(number - 1).name})")
            if has_next:
                links.append(f"[下一页 →]({page_path(number + 1).name})")
            suffix = "" if number == 1 else f" — 第 {number} 页"
            return (
                f"# {zh} OA 与面试题{suffix}\n\n"
                + " · ".join(links)
                + f"\n\n**共 {len(rows):,} 题**\n\n"
                + "[p]: ../assets/practice-button.svg\n\n"
                + table(FORMAT_TABLE_HEADER, FORMAT_TABLE_DIVIDER, page_rows)
            )

        pages = paginate_rows(
            rows, render, target_bytes=PAGE_TARGET_BYTES, hard_limit_bytes=PAGE_HARD_LIMIT_BYTES
        )
        for number, page_rows in enumerate(pages, start=1):
            output[page_path(number)] = render(number, page_rows, number < len(pages))
    return output


def build(source: Path, translator: Translator) -> dict[Path, str]:
    bank = load_question_bank(source)
    counts: Counter[str] = Counter()
    rows: list[str] = []
    rows_by_label: dict[str, list[str]] = {label: [] for label in FORMATS}
    for line in bank.rows:
        label, row = translator.row(line)
        counts[label] += 1
        rows.append(row)
        # Format pages drop the format column, like upstream.
        cells = row.split("|")
        rows_by_label[label].append("|".join(cells[:3] + cells[4:]))
    if bank.suffix.strip():
        raise ValueError("upstream README has content after the table; teach the translator about it")

    links = format_links(counts)
    prefix = "\n".join(
        translator.prefix_line(line, links) for line in bank.prefix.splitlines()
    ).rstrip()
    pages = render_question_pages(prefix, rows)
    pages.update(render_format_pages({k: v for k, v in rows_by_label.items() if v}))
    return pages


def existing_generated() -> list[Path]:
    return [
        ROOT / "README.md",
        *sorted(QUESTION_BANK_DIR.glob("*.md")),
        *sorted(FORMATS_DIR.glob("*.md")),
    ]


def main() -> int:
    args = parse_args()
    translator = Translator(load_titles())
    try:
        pages = build(args.source.resolve(), translator)
    except (OSError, ValueError) as error:
        print(f"translate-zh failed: {error}", file=sys.stderr)
        return 2

    existing = [path for path in existing_generated() if path.exists()]
    stale = sorted(
        path
        for path in set(existing) | set(pages)
        if path not in pages or not path.exists() or path.read_text(encoding="utf-8") != pages[path]
    )
    largest = max(len(content.encode("utf-8")) for content in pages.values())
    print(
        f"pages={len(pages)}; largest={largest:,} bytes; "
        f"untranslated-titles={len(translator.missing)}; stale={len(stale)}"
    )
    for line in translator.untranslated_lines:
        print(f"untranslated UI line: {line[:160]}", file=sys.stderr)
    if args.missing:
        args.missing.write_text(
            json.dumps(list(translator.missing), ensure_ascii=False, indent=0) + "\n",
            encoding="utf-8",
        )

    if args.check:
        return 1 if stale else 0
    for path, content in pages.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    for path in set(existing) - set(pages):
        path.unlink()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
