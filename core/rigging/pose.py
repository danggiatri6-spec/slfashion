"""SL skeleton hierarchy pose evaluation.

Skeleton XML stores local position and Euler rotation values in degrees.
This module adopts XYZ Euler application for column vectors (Rz @ Ry @ Rx),
and composes local transforms as T @ R @ S. All public matrices are row-major.
Pose rotation overrides are absolute local Euler angles, not additive deltas.
"""
from __future__ import annotations

from math import cos, radians, sin, isfinite
from typing import Mapping, Sequence

from core.skeleton.models import SkeletonProfile
from .skinning import identity_matrix, multiply_matrix, SkinningError

Vector3 = Sequence[float]


def _vec3(value: Vector3 | None, default: tuple[float, float, float], label: str):
    result = tuple(float(v) for v in (value if value is not None else default))
    if len(result) != 3 or not all(isfinite(v) for v in result):
        raise SkinningError(f"{label} must contain three finite values")
    return result


def _translation(x: float, y: float, z: float):
    return (1.,0.,0.,x, 0.,1.,0.,y, 0.,0.,1.,z, 0.,0.,0.,1.)


def _scale(x: float, y: float, z: float):
    return (x,0.,0.,0., 0.,y,0.,0., 0.,0.,z,0., 0.,0.,0.,1.)


def _rotation_xyz_degrees(rotation: Vector3):
    x, y, z = (radians(v) for v in rotation)
    cx, sx, cy, sy, cz, sz = cos(x), sin(x), cos(y), sin(y), cos(z), sin(z)
    rx = (1.,0.,0.,0., 0.,cx,-sx,0., 0.,sx,cx,0., 0.,0.,0.,1.)
    ry = (cy,0.,sy,0., 0.,1.,0.,0., -sy,0.,cy,0., 0.,0.,0.,1.)
    rz = (cz,-sz,0.,0., sz,cz,0.,0., 0.,0.,1.,0., 0.,0.,0.,1.)
    return multiply_matrix(multiply_matrix(rz, ry), rx)


def local_bone_matrix(position: Vector3 | None, rotation: Vector3 | None,
                      scale: Vector3 | None) -> tuple[float, ...]:
    p = _vec3(position, (0.,0.,0.), "position")
    r = _vec3(rotation, (0.,0.,0.), "rotation")
    s = _vec3(scale, (1.,1.,1.), "scale")
    return multiply_matrix(multiply_matrix(_translation(*p), _rotation_xyz_degrees(r)), _scale(*s))


def build_joint_global_matrices(
    profile: SkeletonProfile,
    *,
    rotation_overrides: Mapping[str, Vector3] | None = None,
    position_overrides: Mapping[str, Vector3] | None = None,
    scale_overrides: Mapping[str, Vector3] | None = None,
) -> dict[str, tuple[float, ...]]:
    """Return each bone's world matrix by evaluating the profile hierarchy."""
    bones = {bone.name: bone for bone in profile.bones}
    overrides = (rotation_overrides or {}, position_overrides or {}, scale_overrides or {})
    for label, mapping in zip(("rotation", "position", "scale"), overrides):
        unknown = set(mapping) - set(bones)
        if unknown:
            raise SkinningError(f"{label} overrides reference unknown bones: {sorted(unknown)}")

    result: dict[str, tuple[float, ...]] = {}
    visiting: set[str] = set()

    def evaluate(name: str):
        if name in result:
            return result[name]
        if name in visiting:
            raise SkinningError(f"parent cycle detected at {name}")
        visiting.add(name)
        bone = bones[name]
        position = position_overrides.get(name, bone.position) if position_overrides else bone.position
        rotation = rotation_overrides.get(name, bone.rotation) if rotation_overrides else bone.rotation
        scale = scale_overrides.get(name, bone.scale) if scale_overrides else bone.scale
        local = local_bone_matrix(position, rotation, scale)
        if bone.parent is None:
            world = local
        else:
            if bone.parent not in bones:
                raise SkinningError(f"{name}: missing parent bone {bone.parent}")
            world = multiply_matrix(evaluate(bone.parent), local)
        visiting.remove(name)
        result[name] = world
        return world

    for bone in profile.bones:
        evaluate(bone.name)
    return result


def build_bind_pose_matrices(profile: SkeletonProfile) -> dict[str, tuple[float, ...]]:
    """Return global matrices from the neutral transforms stored in the SL profile."""
    return build_joint_global_matrices(profile)
