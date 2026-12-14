"""Conservative citation resolution. No target is invented."""
from __future__ import annotations

from dataclasses import replace
from typing import Iterable

from .domain import LegalCitation, UncertaintyStatus


class CitationResolutionEngine:
    def __init__(self, known_provision_ids: Iterable[str] = (), known_instrument_ids: Iterable[str] = ()) -> None:
        self.known_provision_ids = set(known_provision_ids)
        self.known_instrument_ids = set(known_instrument_ids)

    def resolve(self, citation: LegalCitation) -> LegalCitation:
        if citation.resolution_status == UncertaintyStatus.CONFLICTING_SOURCES:
            return citation
        if citation.target_provision_id is None and citation.target_instrument_id is None:
            return replace(citation, resolution_status=UncertaintyStatus.UNRESOLVED_AMENDMENT)
        if citation.target_provision_id is not None and citation.target_provision_id not in self.known_provision_ids:
            return replace(citation, resolution_status=UncertaintyStatus.UNRESOLVED_AMENDMENT)
        if citation.target_instrument_id is not None and citation.target_instrument_id not in self.known_instrument_ids and citation.target_instrument_id not in self.known_provision_ids:
            return replace(citation, resolution_status=UncertaintyStatus.UNRESOLVED_AMENDMENT)
        return replace(citation, resolution_status=UncertaintyStatus.EXACT)

    def resolve_many(self, citations: Iterable[LegalCitation]) -> tuple[LegalCitation, ...]:
        return tuple(self.resolve(c) for c in citations)
