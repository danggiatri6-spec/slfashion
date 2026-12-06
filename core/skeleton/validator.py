"""Structural validation for skeleton profiles."""
from __future__ import annotations
from math import isfinite
from .models import SkeletonProfile

VALID_KINDS = {"standard", "bento", "fitted_mesh"}
VALID_ROLES = {"animation", "collision", "helper"}

def validate_profile(profile: SkeletonProfile) -> list[str]:
    errors = []
    if not profile.profile_id.strip(): errors.append("profile_id must not be empty")
    if not profile.version.strip(): errors.append("version must not be empty")
    if profile.profile_kind not in VALID_KINDS: errors.append(f"unsupported profile_kind: {profile.profile_kind}")
    names = [b.name for b in profile.bones]
    if len(names) != len(set(names)): errors.append("bone names must be unique")
    name_set = set(names)
    for bone in profile.bones:
        if not bone.name.strip(): errors.append("bone name must not be empty")
        if bone.role not in VALID_ROLES: errors.append(f"{bone.name}: invalid role {bone.role}")
        if bone.parent and bone.parent not in name_set: errors.append(f"{bone.name}: unknown parent {bone.parent}")
        if bone.parent == bone.name: errors.append(f"{bone.name}: bone cannot parent itself")
        for key in ("bind_matrix",):
            value = getattr(bone, key)
            if value is not None and len(value) != 16: errors.append(f"{bone.name}: {key} must contain 16 values")
        for key in ("position", "rotation", "scale", "pivot", "joint_position"):
            value = getattr(bone, key)
            if value is not None:
                if len(value) != 3: errors.append(f"{bone.name}: {key} must contain 3 values")
                elif not all(isfinite(v) for v in value): errors.append(f"{bone.name}: {key} must contain finite values")
        if bone.bind_matrix is not None and not all(isfinite(v) for v in bone.bind_matrix):
            errors.append(f"{bone.name}: bind_matrix must contain finite values")
    parent_map = {b.name: b.parent for b in profile.bones}
    for start in name_set:
        seen, node = set(), start
        while node is not None and node in parent_map:
            if node in seen:
                errors.append(f"parent cycle detected at {node}")
                break
            seen.add(node); node = parent_map[node]
    collision_names = [v.name for v in profile.collision_volumes]
    if len(collision_names) != len(set(collision_names)): errors.append("collision volume names must be unique")
    overlap = name_set.intersection(collision_names)
    if overlap: errors.append(f"collision volume names overlap animation/helper bones: {sorted(overlap)}")
    for volume in profile.collision_volumes:
        if not volume.name.strip(): errors.append("collision volume name must not be empty")
        if volume.parent_bone not in name_set: errors.append(f"{volume.name}: unknown parent bone {volume.parent_bone}")
        for key in ("position", "rotation", "scale", "end"):
            value = getattr(volume, key)
            if value is not None:
                if len(value) != 3: errors.append(f"{volume.name}: {key} must contain 3 values")
                elif not all(isfinite(v) for v in value): errors.append(f"{volume.name}: {key} must contain finite values")
    allowed = set(profile.allowed_bones)
    unknown = allowed - name_set
    if unknown: errors.append(f"allowed_bones contains unknown names: {sorted(unknown)}")
    forbidden = allowed - set(profile.animation_bones)
    if forbidden: errors.append(f"allowed_bones contains non-animation bones: {sorted(forbidden)}")
    if allowed & set(profile.all_collision_bones):
        errors.append(f"allowed_bones contains collision volumes: {sorted(allowed & set(profile.all_collision_bones))}")
    if profile.max_influences_per_vertex < 1: errors.append("max_influences_per_vertex must be >= 1")
    if profile.max_bones_per_mesh is not None and profile.max_bones_per_mesh < 1: errors.append("max_bones_per_mesh must be >= 1")
    return sorted(set(errors))
