#!/usr/bin/env python3

from __future__ import annotations

import argparse
import fcntl
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ALLOWED_SOURCES = {"claude", "codex", "user", "other"}
STAGES = [
    "intake",
    "premise_test",
    "idea_fission",
    "evaluation",
    "structure",
    "outline",
    "prototype",
    "expansion",
    "review",
]


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def slugify(value: str) -> str:
    normalized = re.sub(r"[^A-Za-z0-9._-]+", "-", value.strip().lower())
    normalized = re.sub(r"-{2,}", "-", normalized).strip("-._")
    return normalized or "entry"


def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def project_dir(project_slug: str) -> Path:
    return repo_root() / "output" / project_slug


def ensure_project_exists(project_slug: str) -> Path:
    candidate = project_dir(project_slug)
    if not candidate.is_dir():
        raise SystemExit(f"Error: missing project directory: {candidate}")
    return candidate


def comparisons_root(project_root: Path) -> Path:
    return project_root / "comparisons"


def comparison_sources_dir(project_root: Path) -> Path:
    return comparisons_root(project_root) / "sources"


def comparison_reviews_dir(project_root: Path) -> Path:
    return comparisons_root(project_root) / "reviews"


def comparison_index_path(project_root: Path) -> Path:
    return comparisons_root(project_root) / "index.json"


def comparison_lock_path(project_root: Path) -> Path:
    return comparisons_root(project_root) / ".compare.lock"


def write_text_file(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_name(f".{path.name}.tmp")
    temp_path.write_text(content, encoding="utf-8")
    temp_path.replace(path)


def write_json_file(path: Path, payload: Any) -> None:
    write_text_file(path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def read_json_file(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Error: invalid JSON file: {path}: {exc}") from exc


class ComparisonLock:
    def __init__(self, project_root: Path) -> None:
        self._lock_path = comparison_lock_path(project_root)
        self._handle: Any | None = None

    def __enter__(self) -> "ComparisonLock":
        self._lock_path.parent.mkdir(parents=True, exist_ok=True)
        self._handle = self._lock_path.open("a+", encoding="utf-8")
        fcntl.flock(self._handle.fileno(), fcntl.LOCK_EX)
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        if self._handle is None:
            return
        fcntl.flock(self._handle.fileno(), fcntl.LOCK_UN)
        self._handle.close()
        self._handle = None


def ensure_comparisons_base(project_root: Path) -> None:
    root = comparisons_root(project_root)
    sources = comparison_sources_dir(project_root)
    reviews = comparison_reviews_dir(project_root)
    root.mkdir(parents=True, exist_ok=True)
    sources.mkdir(parents=True, exist_ok=True)
    reviews.mkdir(parents=True, exist_ok=True)

    index_path = comparison_index_path(project_root)
    if not index_path.exists():
        write_json_file(index_path, [])

    readme_path = root / "README.md"
    if not readme_path.exists():
        write_text_file(
            readme_path,
            "# Comparisons\n\n"
            "这里专门存放 Claude、Codex、用户等不同来源的对比材料。\n\n"
            "1. `sources/`：原始回答或原始文本归档。\n"
            "2. `reviews/`：对比评审文档。\n"
            "3. `index.json`：来源、阶段、标题等元数据索引。\n",
        )


def read_records(project_root: Path) -> list[dict[str, Any]]:
    ensure_comparisons_base(project_root)
    raw = read_json_file(comparison_index_path(project_root), [])
    if not isinstance(raw, list):
        raise SystemExit(f"Error: invalid comparison index type: {comparison_index_path(project_root)}")
    return raw


def write_records(project_root: Path, payload: list[dict[str, Any]]) -> None:
    write_json_file(comparison_index_path(project_root), payload)


def next_numeric_id(items: list[dict[str, Any]]) -> int:
    return max((int(item.get("id", 0)) for item in items), default=0) + 1


def validate_project_relative_path(project_root: Path, raw_path: str) -> Path:
    source_path = Path(raw_path)
    if source_path.is_absolute():
        raise SystemExit("Error: file path must be relative to the project root")
    resolved = (project_root / source_path).resolve()
    try:
        resolved.relative_to(project_root.resolve())
    except ValueError as exc:
        raise SystemExit(f"Error: path escapes project root: {raw_path}") from exc
    if not resolved.is_file():
        raise SystemExit(f"Error: missing file: {raw_path}")
    return resolved


def ensure_record(records: list[dict[str, Any]], record_id: int) -> dict[str, Any]:
    for record in records:
        if int(record.get("id", 0)) == record_id:
            return record
    raise SystemExit(f"Error: missing comparison record id: {record_id}")


def format_record_markdown(record: dict[str, Any], content: str) -> str:
    lines = [
        f"# {record['title']}",
        "",
        f"- 对比记录ID: {record['id']}",
        f"- 来源: {record['source']}",
        f"- 阶段: {record['stage']}",
        f"- 创建时间: {record['created_at']}",
        f"- 导入自: `{record['imported_from']}`",
    ]
    if record.get("tags"):
        lines.append(f"- 标签: {', '.join(record['tags'])}")
    if record.get("note"):
        lines.extend(["", "## 备注", "", record["note"]])
    lines.extend(["", "## 原文", "", content.rstrip(), ""])
    return "\n".join(lines)


def command_record(args: argparse.Namespace) -> int:
    project_root = ensure_project_exists(args.project)
    ensure_comparisons_base(project_root)
    source = args.source.lower()
    if source not in ALLOWED_SOURCES:
        raise SystemExit(f"Error: unsupported source: {source}")

    with ComparisonLock(project_root):
        records = read_records(project_root)
        source_path = validate_project_relative_path(project_root, args.file)
        content = source_path.read_text(encoding="utf-8")
        record_id = next_numeric_id(records)
        filename = f"{record_id:03d}_{source}_{slugify(args.title)}.md"
        relative_path = Path("comparisons") / "sources" / filename
        record = {
            "id": record_id,
            "title": args.title,
            "source": source,
            "stage": args.stage,
            "tags": [tag.strip() for tag in (args.tag or []) if tag.strip()],
            "note": args.note.strip() if args.note else "",
            "imported_from": args.file,
            "path": str(relative_path),
            "created_at": utc_now(),
        }
        write_text_file(project_root / relative_path, format_record_markdown(record, content))
        records.append(record)
        write_records(project_root, records)

    print(f"Recorded comparison source #{record_id}: {relative_path}")
    return 0


def command_list(args: argparse.Namespace) -> int:
    project_root = ensure_project_exists(args.project)
    records = sorted(read_records(project_root), key=lambda item: int(item["id"]), reverse=True)
    if args.limit:
        records = records[: args.limit]
    print(f"Project: {args.project}")
    print(f"Comparison records: {len(records)}")
    for item in records:
        print(
            f"  - #{item['id']} | {item['source']} | {item['stage']} | {item['title']} | {item['path']}"
        )
    return 0


def command_review_create(args: argparse.Namespace) -> int:
    project_root = ensure_project_exists(args.project)
    ensure_comparisons_base(project_root)
    with ComparisonLock(project_root):
        records = read_records(project_root)
        left = ensure_record(records, args.left)
        right = ensure_record(records, args.right)

        existing_reviews = sorted(comparison_reviews_dir(project_root).glob("*.md"))
        review_id = 1
        if existing_reviews:
            numeric_ids = []
            for path in existing_reviews:
                match = re.match(r"(\d+)_", path.name)
                if match:
                    numeric_ids.append(int(match.group(1)))
            if numeric_ids:
                review_id = max(numeric_ids) + 1

        filename = f"{review_id:03d}_compare_{left['id']}_vs_{right['id']}.md"
        relative_path = Path("comparisons") / "reviews" / filename
        focus = [item.strip() for item in (args.focus or []) if item.strip()]
        if not focus:
            focus = ["逻辑是否顺", "谁更早拦住问题", "废话比例", "流程启发"]

        lines = [
            f"# 对比评审 {review_id:03d}",
            "",
            "## 对比对象",
            "",
            f"- 左侧: #{left['id']} | {left['source']} | {left['stage']} | {left['title']}",
            f"- 左侧文件: `{left['path']}`",
            f"- 右侧: #{right['id']} | {right['source']} | {right['stage']} | {right['title']}",
            f"- 右侧文件: `{right['path']}`",
            "",
            "## 关注点",
            "",
        ]
        for item in focus:
            lines.append(f"- {item}")
        lines.extend(
            [
                "",
                "## 结论",
                "",
                "- 暂定结论：",
                "- 哪边更稳：",
                "- 哪边更有启发：",
                "- 需要沉淀进流程/知识库的点：",
                "",
                "## 逐项对比",
                "",
                "### 1. 逻辑是否通顺",
                "- 左侧：",
                "- 右侧：",
                "- 判断：",
                "",
                "### 2. 谁更早拦住问题",
                "- 左侧：",
                "- 右侧：",
                "- 判断：",
                "",
                "### 3. 废话和跑偏情况",
                "- 左侧：",
                "- 右侧：",
                "- 判断：",
                "",
                "### 4. 对流程优化的价值",
                "- 左侧：",
                "- 右侧：",
                "- 判断：",
                "",
            ]
        )
        write_text_file(project_root / relative_path, "\n".join(lines) + "\n")

    print(f"Created comparison review: {relative_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Archive and compare Claude/Codex/user outputs without mixing sources."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    record = subparsers.add_parser("record", help="Archive an external or local answer into comparisons/sources")
    record.add_argument("project")
    record.add_argument("source", choices=sorted(ALLOWED_SOURCES))
    record.add_argument("title")
    record.add_argument("--stage", required=True, choices=STAGES)
    record.add_argument("--file", required=True, help="Path relative to the project root")
    record.add_argument("--tag", action="append")
    record.add_argument("--note")
    record.set_defaults(func=command_record)

    list_cmd = subparsers.add_parser("list", help="List comparison records")
    list_cmd.add_argument("project")
    list_cmd.add_argument("--limit", type=int)
    list_cmd.set_defaults(func=command_list)

    review_create = subparsers.add_parser("review-create", help="Generate a manual comparison review doc")
    review_create.add_argument("project")
    review_create.add_argument("--left", required=True, type=int)
    review_create.add_argument("--right", required=True, type=int)
    review_create.add_argument("--focus", action="append")
    review_create.set_defaults(func=command_review_create)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
