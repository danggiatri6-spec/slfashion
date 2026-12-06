"""Load skeleton profiles from the documented JSON interchange format."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import Bone, CollisionVolume, SkeletonProfile


def profile_from_dict(data: dict[str, Any]) -> SkeletonProfile:
    bones = tuple(Bone.from_dict(item) for item in data.get("bones", []))
    collisions = tuple(CollisionVolume.from_dict(item) for item in data.get("collision_volumes", []))
    allowed = data.get("allowed_bones")
    return SkeletonProfile(
        profile_id=str(data["profile_id"]), version=str(data["version"]),
        label=str(data.get("label", data["profile_id"])),
        profile_kind=str(data.get("profile_kind", "standard")), bones=bones,
        max_bones_per_mesh=data.get("max_bones_per_mesh"),
        max_influences_per_vertex=int(data.get("max_influences_per_vertex", 4)),
        allowed_bones=frozenset(allowed if allowed is not None else (b.name for b in bones if b.role == "animation")),
        collision_bones=frozenset(data.get("collision_bones", [])),
        collision_volumes=collisions, source=data.get("source"),
        source_license=data.get("source_license"),
    )


def load_profile(path: str | Path) -> SkeletonProfile:
    with Path(path).open("r", encoding="utf-8") as stream:
        return profile_from_dict(json.load(stream))
