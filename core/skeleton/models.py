"""Data models for versioned SL skeleton profiles.

Animation joints and fitted-mesh collision volumes are intentionally distinct.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Bone:
    name: str
    parent: str | None = None
    role: str = "animation"  # animation | helper (legacy fixture may say collision)
    semantic: str | None = None
    aliases: tuple[str, ...] = ()
    position: tuple[float, float, float] | None = None
    rotation: tuple[float, float, float] | None = None
    scale: tuple[float, float, float] | None = None
    pivot: tuple[float, float, float] | None = None
    support: str | None = None
    group: str | None = None
    bind_matrix: tuple[float, ...] | None = None
    joint_position: tuple[float, float, float] | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Bone":
        def vector(key: str, size: int = 3):
            value = data.get(key)
            if value is None:
                return None
            if len(value) != size:
                raise ValueError(f"{key} must contain {size} values")
            return tuple(float(v) for v in value)
        aliases = data.get("aliases", ())
        if isinstance(aliases, str):
            aliases = aliases.split()
        return cls(
            name=str(data["name"]), parent=data.get("parent"),
            role=str(data.get("role", "animation")), semantic=data.get("semantic"),
            aliases=tuple(aliases), position=vector("position"), rotation=vector("rotation"),
            scale=vector("scale"), pivot=vector("pivot"), support=data.get("support"),
            group=data.get("group"), bind_matrix=vector("bind_matrix", 16),
            joint_position=vector("joint_position"),
        )


@dataclass(frozen=True)
class CollisionVolume:
    name: str
    parent_bone: str
    position: tuple[float, float, float] | None = None
    rotation: tuple[float, float, float] | None = None
    scale: tuple[float, float, float] | None = None
    end: tuple[float, float, float] | None = None
    group: str | None = None
    support: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CollisionVolume":
        def vec(key):
            value = data.get(key)
            return tuple(float(v) for v in value) if value is not None else None
        return cls(str(data["name"]), str(data["parent_bone"]), vec("position"),
                   vec("rotation"), vec("scale"), vec("end"), data.get("group"), data.get("support"))


@dataclass(frozen=True)
class SkeletonProfile:
    profile_id: str
    version: str
    label: str
    bones: tuple[Bone, ...]
    profile_kind: str = "standard"
    max_bones_per_mesh: int | None = None
    max_influences_per_vertex: int = 4
    allowed_bones: frozenset[str] = field(default_factory=frozenset)
    collision_bones: frozenset[str] = field(default_factory=frozenset)
    collision_volumes: tuple[CollisionVolume, ...] = ()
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

    @property
    def all_collision_bones(self) -> frozenset[str]:
        return self.collision_bones | frozenset(v.name for v in self.collision_volumes)

    def to_dict(self) -> dict[str, Any]:
        return {
            "profile_id": self.profile_id, "version": self.version, "label": self.label,
            "profile_kind": self.profile_kind, "max_bones_per_mesh": self.max_bones_per_mesh,
            "max_influences_per_vertex": self.max_influences_per_vertex,
            "allowed_bones": sorted(self.allowed_bones), "collision_bones": sorted(self.all_collision_bones),
            "source": self.source, "source_license": self.source_license,
            "bones": [{
                "name": b.name, "parent": b.parent, "role": b.role, "semantic": b.semantic,
                "aliases": list(b.aliases), "position": b.position, "rotation": b.rotation,
                "scale": b.scale, "pivot": b.pivot, "support": b.support, "group": b.group,
                "bind_matrix": b.bind_matrix, "joint_position": b.joint_position,
            } for b in self.bones],
            "collision_volumes": [{
                "name": v.name, "parent_bone": v.parent_bone, "position": v.position,
                "rotation": v.rotation, "scale": v.scale, "end": v.end,
                "group": v.group, "support": v.support,
            } for v in self.collision_volumes],
        }
