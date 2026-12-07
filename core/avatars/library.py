"""Bundled Linden Lab avatar body meshes and gender presets."""
from __future__ import annotations

from core.resources import resource_path
from .llm import parse_linden_mesh

_AVATAR_PARTS = (
    ("head", "avatar_head.llm"),
    ("upper_body", "avatar_upper_body.llm"),
    ("lower_body", "avatar_lower_body.llm"),
)

_PROFILES = {
    "female": {
        "label": "Female",
        "morphs": {},
    },
    "male": {
        "label": "Male",
        "morphs": {
            "avatar_head": {"Male_Head": 1.0},
            "avatar_upper_body": {"Male_Torso": 1.0},
            "avatar_lower_body": {"Male_Legs": 1.0, "Male_Package": 1.0},
        },
    },
}


def available_avatar_profiles() -> tuple[dict[str, str], ...]:
    return tuple({"id": key, "label": value["label"]} for key, value in _PROFILES.items())


def load_builtin_avatar(profile_id: str = "female"):
    """Load native SL head/upper/lower body meshes with a sex-specific base shape."""
    if profile_id not in _PROFILES:
        raise ValueError(f"Unknown built-in avatar profile {profile_id!r}")
    profile = _PROFILES[profile_id]
    result = []
    for _part, filename in _AVATAR_PARTS:
        path = resource_path(f"templates/avatars/{filename}")
        if not path.is_file():
            raise FileNotFoundError(f"Built-in Linden avatar asset is missing: {path}")
        mesh = parse_linden_mesh(path)
        weights = profile["morphs"].get(mesh.geometry_id, {})
        result.append(mesh.to_collada_mesh(weights))
    return tuple(result)
