"""AOUI-2 (UC-AOUI-00 / AOUI-FS-00 / AOUI-F00): Family onboarding registry, allowlist, and dry-run routing preflight."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import re
from typing import Any

from .masking import sanitize_payload

_FAMILY_RE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{1,15}$")
_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_CARD_RE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{1,31}$")
_UC_RE = re.compile(r"^@?UC-[A-Z0-9-]+$")
_VALID_VISIBILITIES = frozenset({"private", "public"})


@dataclass(frozen=True)
class FamilyRegistration:
    """Immutable family onboarding registration record."""

    family_code: str
    repository: str
    visibility: str = "private"
    namespace_mode: str = "current_namespace"
    workflow_id_pattern: str = "orch-onboard-{family_code}-{card_key}"
    allowlisted: bool = True
    app_access_granted: bool = True
    locked_specs_present: bool = True

    def validate(self) -> None:
        if not _FAMILY_RE.match(self.family_code):
            raise ValueError(f"invalid family_code: {self.family_code!r}")
        if not _REPO_RE.match(self.repository):
            raise ValueError(f"invalid repository: {self.repository!r}")
        if self.visibility not in _VALID_VISIBILITIES:
            raise ValueError(f"invalid visibility: {self.visibility!r}")
        if "{family_code}" not in self.workflow_id_pattern or "{card_key}" not in self.workflow_id_pattern:
            raise ValueError("workflow_id_pattern must contain {family_code} and {card_key}")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class OnboardingRegistry:
    """In-memory family registry, dispatch allowlist, and idempotent dry-run intake preflight."""

    def __init__(self) -> None:
        self._families: dict[str, FamilyRegistration] = {}
        self._public_sync_queue: dict[str, dict[str, Any]] = {}

    def register_family(self, registration: FamilyRegistration) -> str:
        """Validate and register a family idempotently ('registered' | 'updated' | 'unchanged')."""
        registration.validate()
        existing = self._families.get(registration.family_code)
        if existing == registration:
            return "unchanged"
        self._families[registration.family_code] = registration
        return "updated" if existing is not None else "registered"

    def get_family(self, family_code: str) -> FamilyRegistration | None:
        return self._families.get(str(family_code or "").strip().upper())

    def list_families(self) -> list[dict[str, Any]]:
        return [self._families[k].to_dict() for k in sorted(self._families)]

    def list_public_sync_queue(self) -> list[dict[str, Any]]:
        return [dict(self._public_sync_queue[k]) for k in sorted(self._public_sync_queue)]

    def evaluate_dry_run_intake(
        self,
        *,
        card_key: str,
        family_code: str,
        use_case_id: str,
        summary: str = "",
    ) -> dict[str, Any]:
        """Evaluate a card in dry-run intake against allowlist and prerequisites."""
        clean_card = str(card_key or "").strip().upper()
        clean_fam = str(family_code or "").strip().upper()
        clean_uc = str(use_case_id or "").strip()
        if not _CARD_RE.match(clean_card):
            raise ValueError(f"invalid card_key: {card_key!r}")
        if not _FAMILY_RE.match(clean_fam):
            raise ValueError(f"invalid family_code: {family_code!r}")
        if not _UC_RE.match(clean_uc):
            raise ValueError(f"invalid use_case_id: {use_case_id!r}")

        reg = self._families.get(clean_fam)
        if reg is None or not reg.allowlisted:
            return {
                "ok": False,
                "status": "DISPATCH_HALTED",
                "reason": "FAMILY_NOT_ALLOWLISTED",
                "card_key": clean_card,
                "family": clean_fam,
                "retries_scheduled": 0,
            }

        if not reg.app_access_granted or not reg.locked_specs_present:
            return {
                "ok": False,
                "status": "PREFLIGHT_BLOCKED",
                "reason": "PREREQUISITES_NOT_MET",
                "card_key": clean_card,
                "family": clean_fam,
                "retries_scheduled": 0,
            }

        wf_id = reg.workflow_id_pattern.format(
            family_code=clean_fam.lower(),
            card_key=clean_card.lower(),
        )
        sync_entry = sanitize_payload(
            {
                "card_key": clean_card,
                "family": clean_fam,
                "use_case_id": clean_uc,
                "status": "PREFLIGHT_READY",
                "workflow_id": wf_id,
                "summary": summary,
            }
        )
        self._public_sync_queue.setdefault(clean_card, sync_entry)
        return {
            "ok": True,
            "status": "PREFLIGHT_READY",
            "card_key": clean_card,
            "family": clean_fam,
            "namespace_mode": reg.namespace_mode,
            "workflow_id": wf_id,
            "retries_scheduled": 0,
        }


def default_aoui_registry() -> OnboardingRegistry:
    """Return an OnboardingRegistry pre-populated with the canonical AOUI family registration."""
    reg = OnboardingRegistry()
    reg.register_family(
        FamilyRegistration(
            family_code="AOUI",
            repository="COPUR/agentive-orchestrator-ui",
            visibility="private",
            namespace_mode="current_namespace",
            workflow_id_pattern="orch-onboard-{family_code}-{card_key}",
            allowlisted=True,
            app_access_granted=True,
            locked_specs_present=True,
        )
    )
    return reg
