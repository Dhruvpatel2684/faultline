"""Filter the candidate catalog and choose the installation sequence."""

from dataclasses import dataclass
from typing import TypedDict

from release import Core, Release


class Plan(TypedDict):
    selected: str | None
    eligible: list[str]


@dataclass(frozen=True)
class Requirement:
    """A lower release plus the operator from the plugin's manifest."""

    operator: str
    lower: Release

    @classmethod
    def parse(cls, text: str) -> "Requirement":
        if not text or text[0] not in "=^~":
            raise ValueError("expected a range operator")
        return cls(text[0], Release.parse(text[1:]))

    def ceiling(self) -> Core:
        """Compute the first core outside the requested upgrade family."""
        major, minor, _patch = self.lower.core
        if self.operator == "~":
            return major, minor + 1, 0
        return major + 1, 0, 0

    def accepts(self, candidate: Release) -> bool:
        if self.operator == "=":
            return candidate.precedence() == self.lower.precedence()

        if candidate.preview and (not self.lower.preview or candidate.core != self.lower.core):
            return False
        if candidate.core >= self.ceiling():
            return False
        return candidate.precedence() >= self.lower.precedence()


def install_order(candidates: list[Release]) -> list[str]:
    """Map compatible records back to downloadable mirror names."""
    ranked = sorted(
        candidates,
        key=lambda item: (item.precedence(), item.build),
        reverse=True,
    )
    return [record.raw for record in ranked]


def resolve(requirement: str, available: list[str]) -> Plan:
    """Return the preferred plugin and all acceptable fallbacks."""
    rule = Requirement.parse(requirement)
    catalog = [Release.parse(raw) for raw in available]
    choices = install_order([item for item in catalog if rule.accepts(item)])
    return Plan(selected=choices[0] if choices else None, eligible=choices)
