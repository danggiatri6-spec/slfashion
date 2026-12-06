"""Data models for versioned SL skeleton profiles.

The model deliberately separates animation bones from fitted-mesh collision bones.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Bone:
    name: str
    parent: str | None = None
    role: str = "animation"  # animation | collision | helper
    semantic: str | None = None
    bind_matrix: tuple[float, ...] | None = None
    joint_position: tuple[float, float, float] | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Bone":
        matrix = data.get("bind_matrix")
        position = data.get("joint_position")
        return cls(
            name=str(data["name"]),
            parent=data.get("parent"),
            role=str(data.get("role", "animation")),
            semantic=data.get("semantic"),
            bind_matrix=tuple(float(v) for v in matrix) if matrix is not None else None,
            joint_position=tuple(float(v) for v in position) if position is not None else None,
        )


@dataclass(frozen=True)
class SkeletonProfile:
    profile_id: str
    version: str
    label: str
    bones: tuple[Bone, ...]
    profile_kind: str = "standard"  # standard | bento | fitted_mesh
    max_bones_per_mesh: int | None = None
    max_influences_per_vertex: int = 4
    allowed_bones: frozenset[str] = field(default_factory=frozenset)
    collision_bones: frozenset[str] = field(default_factory=frozenset)
    source: str | None = None
    source_license: str | None = None

    @property
    def bone_names(self) -> frozenset[str]:
        return frozenset(b.name for b in self.bones)

    @property
    def parent_map(self) -> dict[str, str | None]:
        return {b.name: b.parent for b in self.bones}

    @property
    def animation_bones(self) -> frozenset[str]:
        return frozenset(b.name for b in self.bones if b.role == "animation")

    def to_dict(self) -> dict[str, Any]:
        return {
            "profile_id": self.profile_id,
            "version": self.version,
            "label": self.label,
            "profile_kind": self.profile_kind,
            "max_bones_per_mesh": self.max_bones_per_mesh,
            "max_influences_per_vertex": self.max_influences_per_vertex,
            "allowed_bones": sorted(self.allowed_bones),
            "collision_bones": sorted(self.collision_bones),
            "source": self.source,
            "source_license": self.source_license,
            "bones": [
                {
                    "name": b.name, "parent": b.parent, "role": b.role,
                    "semantic": b.semantic,
                    "bind_matrix": list(b.bind_matrix) if b.bind_matrix else None,
                    "joint_position": list(b.joint_position) if b.joint_position else None,
                } for b in self.bones
            ],
        }
