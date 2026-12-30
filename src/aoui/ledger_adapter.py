"""Read-only delivery ledger adapter contract for AOUI (Write = 0, decoupled from runtime internals)."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import pathlib
import re
from typing import Any, Mapping, Protocol, Sequence

from .masking import normalize_logical_role, sanitize_text

_FORBIDDEN_SQL_RE = re.compile(
    r"\b(?:INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|GRANT|REVOKE|MERGE|COPY|CALL|DO)\b",
    re.IGNORECASE,
)


class ReadOnlyViolationError(PermissionError):
    """Raised whenever any write or DDL/DML operation is attempted across the AOUI read boundary."""


def assert_read_only_sql(sql: str) -> str:
    """Fail closed if any SQL query is not strictly SELECT/WITH read-only."""
    cleaned = str(sql or "").strip()
    if not cleaned:
        raise ReadOnlyViolationError("Empty SQL query rejected by read-only guard")
    head = cleaned.split(None, 1)[0].upper()
    if head not in ("SELECT", "WITH") or _FORBIDDEN_SQL_RE.search(cleaned):
        raise ReadOnlyViolationError("Only SELECT read-only queries are permitted on the aoui_ro boundary")
    return cleaned


@dataclass(frozen=True)
class AdapterHealth:
    """Sanitized adapter readiness snapshot."""

    ok: bool
    mode: str
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "mode": self.mode,
            "detail": sanitize_text(self.detail),
        }


@dataclass(frozen=True)
class DeliveryRow:
    """Immutable read-only delivery ledger projection row."""

    card_key: str
    family: str
    stage: str
    gate_a: str
    gate_b: str
    actor: str
    summary: str

    def to_masked_dict(self) -> dict[str, Any]:
        raw = asdict(self)
        return {
            "card_key": sanitize_text(raw["card_key"]),
            "family": sanitize_text(raw["family"]).upper(),
            "stage": sanitize_text(raw["stage"]),
            "gate_a": sanitize_text(raw["gate_a"]).upper(),
            "gate_b": sanitize_text(raw["gate_b"]).upper(),
            "actor": normalize_logical_role(raw["actor"]),
            "summary": sanitize_text(raw["summary"]),
        }


@dataclass(frozen=True)
class FamilySummary:
    """Read-only per-family aggregate summary for the AOUI registry."""

    family: str
    total_cards: int
    gate_a_pass: int
    gate_b_pass: int
    blocked_count: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ReadOnlyLedgerAdapter(Protocol):
    """Strictly read-only anti-corruption adapter contract (zero write methods)."""

    def health(self) -> AdapterHealth: ...

    def list_delivery_rows(self, family: str | None = None) -> list[DeliveryRow]: ...

    def list_families(self) -> list[FamilySummary]: ...


def _summarize_families(rows: Sequence[DeliveryRow]) -> list[FamilySummary]:
    grouped: dict[str, list[DeliveryRow]] = {}
    for row in rows:
        fam = sanitize_text(row.family).upper() or "UNKNOWN"
        grouped.setdefault(fam, []).append(row)
    summaries: list[FamilySummary] = []
    for fam in sorted(grouped):
        items = grouped[fam]
        summaries.append(
            FamilySummary(
                family=fam,
                total_cards=len(items),
                gate_a_pass=sum(1 for r in items if r.gate_a.upper() == "PASS"),
                gate_b_pass=sum(1 for r in items if r.gate_b.upper() == "PASS"),
                blocked_count=sum(1 for r in items if r.gate_a.upper() != "PASS" or r.gate_b.upper() != "PASS"),
            )
        )
    return summaries


def _row_from_mapping(obj: Mapping[str, Any]) -> DeliveryRow:
    return DeliveryRow(
        card_key=str(obj.get("card_key") or ""),
        family=str(obj.get("family") or ""),
        stage=str(obj.get("stage") or "Verify"),
        gate_a=str(obj.get("gate_a") or "UNKNOWN"),
        gate_b=str(obj.get("gate_b") or "UNKNOWN"),
        actor=str(obj.get("actor") or ""),
        summary=str(obj.get("summary") or ""),
    )


class InMemoryReadOnlyLedgerAdapter:
    """Deterministic in-memory read-only ledger adapter for tests and local preview."""

    def __init__(self, rows: Sequence[DeliveryRow] = ()) -> None:
        self._rows = tuple(rows)

    def health(self) -> AdapterHealth:
        return AdapterHealth(ok=True, mode="read-only", detail=f"in-memory rows={len(self._rows)}")

    def list_delivery_rows(self, family: str | None = None) -> list[DeliveryRow]:
        if not family:
            return list(self._rows)
        target = family.strip().upper()
        return [r for r in self._rows if r.family.strip().upper() == target]

    def list_families(self) -> list[FamilySummary]:
        return _summarize_families(self._rows)


class JsonlReadOnlyLedgerAdapter:
    """Read-only JSONL file adapter (never opens files for writing)."""

    def __init__(self, path: str | pathlib.Path) -> None:
        self._path = pathlib.Path(path)

    def _load(self) -> list[DeliveryRow]:
        if not self._path.is_file():
            return []
        rows: list[DeliveryRow] = []
        with self._path.open("r", encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(obj, Mapping):
                    rows.append(_row_from_mapping(obj))
        return rows

    def health(self) -> AdapterHealth:
        exists = self._path.is_file()
        return AdapterHealth(
            ok=True,
            mode="read-only",
            detail="jsonl source ready" if exists else "jsonl source empty",
        )

    def list_delivery_rows(self, family: str | None = None) -> list[DeliveryRow]:
        rows = self._load()
        if not family:
            return rows
        target = family.strip().upper()
        return [r for r in rows if r.family.strip().upper() == target]

    def list_families(self) -> list[FamilySummary]:
        return _summarize_families(self._load())
