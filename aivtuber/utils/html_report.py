from __future__ import annotations

import html
import json
import pathlib
from typing import Iterable, Sequence


def write_table_html(
    path: str,
    headers: Sequence[str],
    rows: Iterable[Sequence[object]],
    title: str = "Report",
) -> str:
    """Write a simple HTML table report and return the written path."""
    target = pathlib.Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)

    head_cells = "".join(f"<th>{html.escape(str(header))}</th>" for header in headers)
    body_rows = []
    for row in rows:
        cells = "".join(f"<td>{html.escape(str(cell))}</td>" for cell in row)
        body_rows.append(f"<tr>{cells}</tr>")

    document = (
        f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{html.escape(title)}</title>"
        "<style>table{border-collapse:collapse}td,th{border:1px solid #ddd;padding:6px}"
        "th{background:#f4f4f4}</style></head>"
        f"<body><h3>{html.escape(title)}</h3><table><thead><tr>{head_cells}</tr></thead>"
        f"<tbody>{''.join(body_rows)}</tbody></table></body></html>"
    )
    target.write_text(document, encoding="utf-8")
    return str(target)


def generate_html(stats_dir: str, out_html: str) -> None:
    """Generate the legacy stats report HTML."""
    stats_path = pathlib.Path(stats_dir) / "by_source.json"
    data = json.loads(stats_path.read_text(encoding="utf-8")) if stats_path.exists() else []
    headers = ["Platform", "Type", "Lines", "Tokens"]
    rows = [
        [row.get("platform", ""), row.get("type", ""), row.get("lines", 0), row.get("tokens", 0)]
        for row in data
    ]
    write_table_html(out_html, headers=headers, rows=rows, title="Corpus Stats")
