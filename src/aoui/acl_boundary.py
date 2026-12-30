"""AOUI-3 / AOUI-C1 (UC-AOUI-01 / AOUI-FS-01 / AOUI-F01): `aoui_ro` SELECT-only DB session boundary, four Anti-Corruption Layer read-only adapters, and zero-leak fault sanitizer."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol, Sequence

from .config import ALLOWED_READONLY_ROLES, MAX_STATEMENT_TIMEOUT_MS
from .ledger_adapter import ReadOnlyViolationError, assert_read_only_sql
from .masking import normalize_logical_role, sanitize_payload, sanitize_text


class ReadOnlyDbBoundary:
    """Enforces `aoui_ro` role, `<= 2000 ms` statement timeout, and single-statement SELECT-only execution (`Write = 0`)."""

    def __init__(self, connection: Any, *, role: str = "aoui_ro", statement_timeout_ms: int = 2000) -> None:
        norm_role = str(role or "").strip().lower()
        if norm_role not in ALLOWED_READONLY_ROLES:
            raise ValueError(f"DB boundary role must be read-only ({sorted(ALLOWED_READONLY_ROLES)}), got {role!r}")
        if int(statement_timeout_ms) <= 0 or int(statement_timeout_ms) > MAX_STATEMENT_TIMEOUT_MS:
            raise ValueError(f"statement_timeout_ms must be within 1..{MAX_STATEMENT_TIMEOUT_MS}")
        self.role = norm_role
        self.statement_timeout_ms = int(statement_timeout_ms)
        self._conn = connection

    def query_all(self, sql: str, params: Sequence[Any] = ()) -> list[Any]:
        cleaned = assert_read_only_sql(sql).rstrip()
        if ";" in cleaned.rstrip(";"):
            raise ReadOnlyViolationError("Stacked multi-statement SQL is forbidden on the aoui_ro boundary")
        cur = self._conn.execute(cleaned, tuple(params))
        return list(cur.fetchall())


def sanitize_adapter_fault(
    raw_error: Any,
    *,
    run_id: str = "",
    family: str = "",
    correlation_id: str = "CORR-000",
    fault_category: str = "STORE_UNAVAILABLE",
) -> dict[str, Any]:
    """Scrub raw adapter errors/tracebacks into deterministic fault category + correlation ID (`0` leaks)."""
    return sanitize_payload(
        {
            "read_only": True,
            "fault_category": sanitize_text(fault_category.strip() or "STORE_UNAVAILABLE").upper(),
            "correlation_id": sanitize_text(correlation_id.strip() or "CORR-000"),
            "run_id": sanitize_text(run_id.strip()),
            "family": sanitize_text(family.strip()).upper(),
            "summary": "Read-only adapter fault; sensitive infrastructure and credential details redacted.",
            "detail": sanitize_text(str(raw_error or "")),
        }
    )


@dataclass(frozen=True)
class WorkCardView:
    card_key: str
    family: str
    status: str
    band: str
    owning_role: str

    def to_masked_dict(self) -> dict[str, Any]:
        return {
            "card_key": sanitize_text(self.card_key),
            "family": sanitize_text(self.family).upper(),
            "status": sanitize_text(self.status),
            "band": sanitize_text(self.band).upper(),
            "owning_role": normalize_logical_role(self.owning_role),
        }


@dataclass(frozen=True)
class PullRequestView:
    pr_id: str
    card_key: str
    family: str
    state: str
    checks_green: bool

    def to_masked_dict(self) -> dict[str, Any]:
        return {
            "pr_id": sanitize_text(self.pr_id),
            "card_key": sanitize_text(self.card_key),
            "family": sanitize_text(self.family).upper(),
            "state": sanitize_text(self.state).upper(),
            "checks_green": bool(self.checks_green),
        }


@dataclass(frozen=True)
class WorkflowRunView:
    run_id: str
    family: str
    status: str
    raw_failure: str = ""
    correlation_id: str = "CORR-000"

    def to_masked_dict(self) -> dict[str, Any]:
        return {
            "run_id": sanitize_text(self.run_id),
            "family": sanitize_text(self.family).upper(),
            "status": sanitize_text(self.status).upper(),
            "correlation_id": sanitize_text(self.correlation_id),
        }


@dataclass(frozen=True)
class ReleaseEventView:
    release_id: str
    family: str
    pr_id: str
    verdict: str

    def to_masked_dict(self) -> dict[str, Any]:
        return {
            "release_id": sanitize_text(self.release_id),
            "family": sanitize_text(self.family).upper(),
            "pr_id": sanitize_text(self.pr_id),
            "verdict": sanitize_text(self.verdict).upper(),
        }


class WorkTrackerReadAdapter(Protocol):
    def list_cards(self, family: str | None = None) -> list[dict[str, Any]]: ...


class CodeHostingReadAdapter(Protocol):
    def list_pull_requests(self, family: str | None = None) -> list[dict[str, Any]]: ...


class WorkflowVisibilityReadAdapter(Protocol):
    def list_runs(self, family: str | None = None) -> list[dict[str, Any]]: ...
    def inspect_run_fault(self, run_id: str) -> dict[str, Any] | None: ...


class ReleaseEventStoreReadAdapter(Protocol):
    def list_release_events(self, family: str | None = None) -> list[dict[str, Any]]: ...


def _match_family(item_family: str, target: str | None) -> bool:
    return not target or item_family.strip().upper() == target.strip().upper()


class InMemoryWorkTrackerReadAdapter:
    """Read-only Anti-Corruption Layer work-tracker adapter (`Write = 0`)."""

    def __init__(self, *, cards: Sequence[WorkCardView] = ()) -> None:
        self._cards = tuple(cards)

    def list_cards(self, family: str | None = None) -> list[dict[str, Any]]:
        return [c.to_masked_dict() for c in self._cards if _match_family(c.family, family)]


class InMemoryCodeHostingReadAdapter:
    """Read-only Anti-Corruption Layer code-hosting adapter (`Write = 0`)."""

    def __init__(self, *, pull_requests: Sequence[PullRequestView] = ()) -> None:
        self._prs = tuple(pull_requests)

    def list_pull_requests(self, family: str | None = None) -> list[dict[str, Any]]:
        return [pr.to_masked_dict() for pr in self._prs if _match_family(pr.family, family)]


class InMemoryWorkflowVisibilityReadAdapter:
    """Read-only Anti-Corruption Layer workflow-visibility adapter (`Write = 0`)."""

    def __init__(self, *, runs: Sequence[WorkflowRunView] = ()) -> None:
        self._runs = tuple(runs)

    def list_runs(self, family: str | None = None) -> list[dict[str, Any]]:
        return [r.to_masked_dict() for r in self._runs if _match_family(r.family, family)]

    def inspect_run_fault(self, run_id: str) -> dict[str, Any] | None:
        key = str(run_id or "").strip()
        for r in self._runs:
            if r.run_id.strip() == key:
                return sanitize_adapter_fault(
                    r.raw_failure,
                    run_id=r.run_id,
                    family=r.family,
                    correlation_id=r.correlation_id,
                )
        return None


class InMemoryReleaseEventStoreReadAdapter:
    """Read-only Anti-Corruption Layer release-event store adapter (`Write = 0`)."""

    def __init__(self, *, events: Sequence[ReleaseEventView] = ()) -> None:
        self._events = tuple(events)

    def list_release_events(self, family: str | None = None) -> list[dict[str, Any]]:
        return [ev.to_masked_dict() for ev in self._events if _match_family(ev.family, family)]
