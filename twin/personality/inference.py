"""Signal → trait scoring for personality inference."""

from collections import Counter
from typing import Any


def infer_personality(signals: dict[str, Any]) -> dict[str, float]:
    """Map collected signals to trait scores (0.0–1.0)."""
    traits = {
        "visual_vs_textual": _visual_vs_textual(signals),
        "calm_vs_restless": _calm_vs_restless(signals),
        "depth_vs_breadth": _depth_vs_breadth(signals),
        "methodical_vs_exploratory": _methodical_vs_exploratory(signals),
        "abstract_vs_concrete": _abstract_vs_concrete(signals),
        "solitary_vs_collaborative": _solitary_vs_collaborative(signals),
    }

    # Normalize and clamp
    for key in traits:
        v = traits[key]
        if v is None:
            v = 0.5
        traits[key] = round(max(0.0, min(1.0, v)), 2)

    return traits


def _get_nested(d: dict, *keys, default=None):
    for k in keys:
        if isinstance(d, dict):
            d = d.get(k, {})
        else:
            return default
    return d if d else default


def _visual_vs_textual(signals: dict) -> float | None:
    obs = _get_nested(signals, "obsidian", default={})
    browser = _get_nested(signals, "browser", default={})

    image_ratio = obs.get("image_ratio", 0)
    visual_domain_ratio = _visual_domains(browser)

    if image_ratio == 0 and visual_domain_ratio is None:
        return 0.5

    score = 0.0
    weight = 0.0

    if image_ratio > 0:
        score += image_ratio
        weight += 1.0
    if visual_domain_ratio is not None:
        score += visual_domain_ratio
        weight += 1.0

    return score / weight if weight > 0 else 0.5


def _calm_vs_restless(signals: dict) -> float | None:
    obs = _get_nested(signals, "obsidian", default={})
    browser = _get_nested(signals, "browser", default={})
    git = _get_nested(signals, "git", default={})

    sessions = browser.get("peak_hours", [])
    if not sessions:
        return 0.5

    score = 0.5
    weights = 0.0

    avg_session = obs.get("avg_words_per_note", 300)
    if avg_session > 0:
        score += min(0.5, avg_session / 1000)
        weights += 1.0

    commit_freq = git.get("commits_per_week", 0)
    if commit_freq > 0:
        score += min(0.3, commit_freq / 20)
        weights += 1.0

    return score / max(weights, 1) if weights > 0 else 0.5


def _depth_vs_breadth(signals: dict) -> float | None:
    obs = _get_nested(signals, "obsidian", default={})
    browser = _get_nested(signals, "browser", default={})

    domain_count = len(browser.get("domains", []))
    note_count = obs.get("note_count", 0)
    avg_words = obs.get("avg_words_per_note", 0)

    if domain_count == 0 or note_count == 0:
        return 0.5

    # High domain diversity = breadth
    breadth_score = min(1.0, domain_count / 50)
    depth_score = min(1.0, avg_words / 1000)

    return round(depth_score / (depth_score + breadth_score + 0.1), 2)


def _methodical_vs_exploratory(signals: dict) -> float | None:
    obs = _get_nested(signals, "obsidian", default={})
    git = _get_nested(signals, "git", default={})
    conv = _get_nested(signals, "conversations", default={})

    completion = obs.get("task_completion_ratio", 0.5)
    commit_msg = git.get("commit_message_styles", [])
    coding_ratio = conv.get("question_patterns", {}).get("coding_ratio", 0.5)

    regular = sum(1 for m in commit_msg if m.get("style") in ("conventional",))
    total = max(len(commit_msg), 1)
    conventionality = regular / total

    score = completion * 0.4 + conventionality * 0.3 + (1 - coding_ratio) * 0.3
    return round(score, 2)


def _abstract_vs_concrete(signals: dict) -> float | None:
    obs = _get_nested(signals, "obsidian", default={})
    git = _get_nested(signals, "git", default={})
    conv = _get_nested(signals, "conversations", default={})

    vocab_richness = obs.get("vocabulary_richness", 0.5)
    languages = git.get("languages", {})

    concrete_langs = sum(languages.get(l, 0) for l in ("Python", "Java", "C", "C++", "SQL"))
    total_langs = max(sum(languages.values()), 1)
    tech_ratio = concrete_langs / total_langs

    abstract_terms = conv.get("question_patterns", {}).get("creative_ratio", 0.5)

    score = vocab_richness * 0.4 + (1 - tech_ratio) * 0.3 + abstract_terms * 0.3
    return round(score, 2)


def _solitary_vs_collaborative(signals: dict) -> float | None:
    git = _get_nested(signals, "git", default={})
    conv = _get_nested(signals, "conversations", default={})

    total_commits = git.get("total_commits_analyzed", 0)
    if total_commits == 0:
        return 0.5

    # Solo = high single-author commits
    contributors = git.get("top_contributors", [])
    unique_contributors = max(len(set(contributors)), 1)
    collab_ratio = unique_contributors / min(total_commits, 100)

    return round(min(1.0, collab_ratio * 5), 2)


def _visual_domains(browser_signals: dict) -> float | None:
    """Estimate visual interest from browser domains."""
    visual_domains = {"youtube", "instagram", "pinterest", "dribbble", "behance",
                      "flickr", "vimeo", "twitch", "netflix", "spotify"}
    domains = browser_signals.get("top_domains", [])
    if not domains:
        return None
    visual_count = sum(1 for d in domains
                       if any(v in d.get("domain", "").lower() for v in visual_domains))
    return visual_count / max(len(domains), 1)