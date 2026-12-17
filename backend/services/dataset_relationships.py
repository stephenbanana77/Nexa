"""Schema-only relationship suggestions for selected datasets."""
from __future__ import annotations

import re
from typing import Any


def _normalized_type(value: str) -> str:
    base = re.sub(r"\(.*\)", "", value or "").strip().upper()
    if any(token in base for token in ("INT", "DECIMAL", "NUMERIC", "FLOAT", "DOUBLE", "REAL")):
        return "numeric"
    if any(token in base for token in ("CHAR", "TEXT", "STRING", "VARCHAR")):
        return "text"
    return base


def _type_compatible(left: str, right: str) -> bool:
    left_type, right_type = _normalized_type(left), _normalized_type(right)
    return left_type == right_type or {left_type, right_type} <= {"numeric"}


def suggest_dataset_relationships(datasets: list[Any]) -> list[dict[str, Any]]:
    """Suggest exact-name, compatible-type join keys without claiming FK truth."""
    relationships = []
    for left_index, left in enumerate(datasets):
        left_columns = {
            str(column.get("name")): str(column.get("type", ""))
            for column in (left.schema_info or [])
            if column.get("name")
        }
        for right in datasets[left_index + 1:]:
            right_columns = {
                str(column.get("name")): str(column.get("type", ""))
                for column in (right.schema_info or [])
                if column.get("name")
            }
            keys = []
            for name in left_columns.keys() & right_columns.keys():
                if not _type_compatible(left_columns[name], right_columns[name]):
                    continue
                normalized = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
                strong = normalized == "id" or normalized.endswith("_id")
                keys.append({"column": name, "strong": strong})
            if not keys:
                continue
            keys.sort(key=lambda item: (not item["strong"], item["column"].lower()))
            relationships.append({
                "left_dataset_id": left.id,
                "left_name": left.name,
                "left_table": _table_name(left.id),
                "right_dataset_id": right.id,
                "right_name": right.name,
                "right_table": _table_name(right.id),
                "keys": keys,
            })
    return relationships


def _table_name(dataset_id: str) -> str:
    from services.dataset_tables import dataset_table_name

    return dataset_table_name(dataset_id)


def format_relationship_context(relationships: list[dict[str, Any]]) -> str:
    if not relationships:
        return ""
    lines = [
        "Potential relationships between selected tables (candidates only; validate row counts and duplication before drawing conclusions):"
    ]
    for relationship in relationships:
        keys = ", ".join(
            f"{key['column']} ({'strong key name' if key['strong'] else 'matching name'})"
            for key in relationship["keys"]
        )
        lines.append(
            f"- {relationship['left_table']} ({relationship['left_name']}) ↔ "
            f"{relationship['right_table']} ({relationship['right_name']}): {keys}"
        )
    lines.append(
        "Use explicit JOIN ... ON with the listed table and column names when the user's question requires multiple tables. "
        "These are name/type matches, not verified foreign keys; report ambiguity and check for join fanout when relevant."
    )
    return "\n".join(lines)
