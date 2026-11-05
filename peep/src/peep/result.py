from __future__ import annotations

from dataclasses import dataclass

__all__ = ["BuilderResult"]


@dataclass(frozen=True, slots=True)
class BuilderResult:
    exit_code: int
    completed: bool
    blocked: bool
    report: str


def _first_line(report: str) -> str:
    index = report.find("\n")
    if index == -1:
        return report
    return report[:index]


def is_completed_report(report: str) -> bool:
    return _first_line(report).startswith("PEEP-OCME-") and (
        "complete." in report
    )


def is_blocked_report(report: str) -> bool:
    return _first_line(report).startswith("BLOCKED:")
