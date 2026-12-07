"""退役予定が近い所有品を抽出し、GitHub Issue向けMarkdownを生成する。"""

import argparse
import calendar
import os
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import yaml


RETIREMENT_PATTERN = re.compile(r"^(?P<year>\d{4})年(?:(?P<month>\d{1,2})月)?$")


def parse_retirement_date(value: int | str) -> date:
    """retirement_yearを退役予定期間の末日に変換する。"""
    if type(value) is int:
        return date(value, 12, 31)

    if isinstance(value, str):
        match = RETIREMENT_PATTERN.fullmatch(value.strip())
        if match:
            year = int(match.group("year"))
            month_text = match.group("month")
            if month_text is None:
                return date(year, 12, 31)
            month = int(month_text)
            last_day = calendar.monthrange(year, month)[1]
            return date(year, month, last_day)

    raise ValueError(f"未対応のretirement_year形式: {value!r}")


def collect_upcoming_retirements(
    closet_data: dict[str, Any],
    base_date: date,
    window_days: int,
) -> list[dict[str, Any]]:
    """期限超過または指定日数以内に退役予定の所有品を返す。"""
    deadline = base_date + timedelta(days=window_days)
    results = []

    for category, category_items in closet_data.get("items", {}).items():
        if not isinstance(category_items, list):
            continue

        for item in category_items:
            value = item.get("retirement_year")
            if value is None or item.get("retirement_exempt") is True:
                continue

            retirement_date = parse_retirement_date(value)
            if retirement_date <= deadline:
                results.append(
                    {
                        "id": item.get("id"),
                        "name": item.get("name"),
                        "brand": item.get("brand"),
                        "category": category,
                        "retirement_year": value,
                        "retirement_date": retirement_date,
                        "days_remaining": (retirement_date - base_date).days,
                    }
                )

    return sorted(
        results,
        key=lambda item: (
            item["retirement_date"],
            item["category"],
            item["name"],
        ),
    )


def format_markdown_report(
    items: list[dict[str, Any]],
    base_date: date,
    window_days: int,
) -> str:
    """抽出結果をGitHub Issue向けMarkdownへ変換する。"""
    lines = [
        "# 退役予定アイテムの定期確認",
        "",
        f"- 基準日は {base_date.isoformat()}",
        f"- 期限超過または{window_days}日以内の退役予定が対象",
        f"- {len(items)}件",
        "",
    ]

    if not items:
        lines.append("対象アイテムはありません。")
        return "\n".join(lines) + "\n"

    lines.extend(
        [
            "| 状態 | 退役予定 | カテゴリ | アイテム | ブランド | ID |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
    )

    for item in items:
        remaining = item["days_remaining"]
        if remaining < 0:
            status = f"期限超過（{-remaining}日）"
        elif remaining == 0:
            status = "本日"
        else:
            status = f"残り{remaining}日"

        values = [
            status,
            str(item["retirement_year"]),
            str(item["category"]),
            str(item["name"]),
            str(item["brand"]),
            str(item["id"]),
        ]
        escaped = [value.replace("|", "\\|") for value in values]
        lines.append("| " + " | ".join(escaped) + " |")

    lines.extend(
        [
            "",
            "所有状況を確認し、継続・退役・退役予定日の変更を判断してください。",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> None:
    """CLIエントリーポイント。"""
    parser = argparse.ArgumentParser()
    parser.add_argument("--closet", type=Path, default=Path("closet.yaml"))
    parser.add_argument("--days", type=int, default=90)
    parser.add_argument("--base-date", type=date.fromisoformat, default=date.today())
    parser.add_argument("--output", type=Path, default=Path("retirement-report.md"))
    args = parser.parse_args()
    if args.days < 0:
        parser.error("--days は0以上で指定してください")

    with args.closet.open(encoding="utf-8") as stream:
        closet_data = yaml.safe_load(stream)

    items = collect_upcoming_retirements(
        closet_data,
        base_date=args.base_date,
        window_days=args.days,
    )
    report = format_markdown_report(items, args.base_date, args.days)
    args.output.write_text(report, encoding="utf-8")

    github_output = os.getenv("GITHUB_OUTPUT")
    if github_output:
        with Path(github_output).open("a", encoding="utf-8") as stream:
            stream.write(f"count={len(items)}\n")

    print(report)


if __name__ == "__main__":
    main()
