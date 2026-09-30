"""Prowler result-file validation and immutable import services.

This package deliberately has no live-cloud connector.  It accepts only bytes
from a user-supplied Prowler result file that has already entered the evidence
workflow, then records the normalized, evidence-linked test results.
"""

from typing import Any

from gapzero.prowler.parser import ImportBatch, NormalizedFinding, parse_result_file

__all__ = [
    "ImportBatch",
    "NormalizedFinding",
    "import_evidence_version",
    "list_import_findings",
    "parse_result_file",
]


def __getattr__(name: str) -> Any:
    """Keep parser-only validation usable without opening a database dependency."""

    if name in {"import_evidence_version", "list_import_findings"}:
        from gapzero.prowler import service

        return getattr(service, name)
    raise AttributeError(name)
