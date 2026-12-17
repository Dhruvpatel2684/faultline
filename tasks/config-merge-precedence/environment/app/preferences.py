"""Combine studio preferences with the values supplied at print time."""

from collections.abc import Mapping
from copy import deepcopy
from typing import Any

Settings = dict[str, Any]
VARIABLES = {
    "KILN_COPIES": ("layout", "copies"),
    "KILN_LANDSCAPE": ("layout", "landscape"),
    "KILN_LEGEND": ("legend", "enabled"),
    "KILN_TITLE": ("legend", "title"),
}


class InvalidSetting(ValueError):
    """An invalid option supplied by the studio or the operator."""

    def __init__(self, name: str) -> None:
        self.name = name
        super().__init__(name)


def apply(base: Settings, incoming: Settings) -> Settings:
    """Return a complete set of preferences while keeping shared presets reusable."""
    merged = deepcopy(base)
    for key, value in incoming.items():
        if key not in base:
            raise InvalidSetting(key)
        previous = base[key]
        if type(value) is not type(previous):
            raise InvalidSetting(key)
        if isinstance(value, dict):
            merged[key] = apply(previous, value)
        elif isinstance(value, list):
            if not all(isinstance(item, str) for item in value):
                raise InvalidSetting(key)
            merged[key] = previous + value
        else:
            merged[key] = value
    return merged


def parse_value(name: str, sample: object, raw: str) -> str | bool | int:
    """Interpret an operator's input using the type in the printed template."""
    if isinstance(sample, bool):
        return bool(raw)
    if isinstance(sample, int):
        digits = raw.strip()
        if not digits.isascii() or not digits.isdecimal():
            raise InvalidSetting(name)
        return int(digits)
    return raw


def operator_preferences(
    defaults: Settings,
    environment: Mapping[str, str],
) -> Settings:
    """Translate known printer variables into a nested preferences document."""
    values: Settings = {}
    for name, (section, key) in VARIABLES.items():
        if name not in environment:
            continue
        sample = defaults[section][key]
        value = parse_value(name, sample, environment[name])
        values.setdefault(section, {})[key] = value
    return values


def resolve(
    defaults: Settings,
    layers: Settings,
    environment: Mapping[str, str],
) -> Settings:
    """Prepare the settings used by the print preview and the card renderer."""
    studio = layers.get("studio", {})
    recipe = layers.get("recipe", {})
    operator = operator_preferences(defaults, environment)

    settings = defaults
    for overrides in (recipe, studio, operator):
        settings = apply(settings, overrides)

    if not 1 <= settings["layout"]["copies"] <= 99:
        raise InvalidSetting("copies")
    return settings
