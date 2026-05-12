"""Personality → visual form selection."""

from typing import Tuple


VISUAL_FORMS = [
    "breathing_glyph",
    "particle_field",
    "flow_field",
    "topology_graph",
    "typographic_orbit",
    "weather_field",
    "cellular_growth",
    "oscilloscope",
]


def select_form(traits: dict) -> Tuple[str, dict]:
    """Rule-based visual form selection from trait vector.
    Returns (form_name, visual_params).
    """
    v = traits  # shorthand

    calm = v.get("calm_vs_restless", 0.5)
    textual = v.get("visual_vs_textual", 0.5)
    depth = v.get("depth_vs_breadth", 0.5)
    exploratory = v.get("methodical_vs_exploratory", 0.5)

    if calm > 0.6 and textual > 0.6:
        form = "breathing_glyph"
    elif calm > 0.6 and textual <= 0.6:
        form = "weather_field"
    elif textual > 0.6 and calm <= 0.6:
        form = "typographic_orbit"
    elif exploratory > 0.6:
        form = "flow_field"
    elif depth > 0.6:
        form = "topology_graph"
    elif calm > 0.4 and depth > 0.4:
        form = "cellular_growth"
    elif textual <= 0.4:
        form = "particle_field"
    else:
        form = "oscilloscope"

    params = {
        "speed": _map(calm, 1.0, 0.0, 0.2, 0.9),
        "density": _map(depth, 0.0, 1.0, 0.3, 0.9),
        "color_temperature": 0.3 + textual * 0.4,
        "complexity": _map(depth + exploratory * 0.5, 0.0, 1.5, 0.2, 1.0),
    }
    # Clamp params
    for k in params:
        params[k] = round(max(0.1, min(1.0, params[k])), 2)

    return form, params


def _map(value, in_min, in_max, out_min, out_max):
    if in_max == in_min:
        return (out_min + out_max) / 2
    t = (value - in_min) / (in_max - in_min)
    return out_min + t * (out_max - out_min)