"""Basic nearest-joint garment weighting for the SLFashion MVP.

This is an initialization heuristic, not a substitute for calibrated cloth
weights or deformation review. It chooses up to four nearest permitted joints
and normalizes inverse-distance weights in SL Z-up metre coordinates.
"""
from __future__ import annotations

from math import isfinite

from core.skeleton.transforms import profile_joint_world_matrices
from core.skeleton.models import SkeletonProfile


def auto_weight_mesh(mesh, profile: SkeletonProfile, *, max_influences: int = 4,
                     power: float = 2.0):
    """Return one normalized joint-weight mapping per mesh position."""
    if max_influences < 1:
        raise ValueError("max_influences must be positive")
    if not isfinite(power) or power <= 0:
        raise ValueError("power must be finite and positive")
    permitted = set(profile.allowed_bones or profile.animation_bones)
    names = tuple(b.name for b in profile.bones if b.name in permitted)
    if not names:
        raise ValueError("skeleton profile has no permitted skinning joints")
    worlds = profile_joint_world_matrices(profile, names)
    centers = {
        name: (worlds[name][3], worlds[name][7], worlds[name][11])
        for name in names
    }
    result = []
    for vertex in mesh.positions:
        point = tuple(float(v) for v in vertex)
        if len(point) != 3 or not all(isfinite(v) for v in point):
            raise ValueError("mesh positions must be finite 3D coordinates")
        distances = sorted(
            ((sum((point[i] - centers[name][i]) ** 2 for i in range(3)) ** 0.5, name)
             for name in names),
            key=lambda item: (item[0], item[1]),
        )[:max_influences]
        exact = [name for distance, name in distances if distance <= 1e-10]
        if exact:
            result.append({exact[0]: 1.0})
            continue
        raw = [(name, 1.0 / (distance ** power)) for distance, name in distances]
        total = sum(weight for _, weight in raw)
        result.append({name: weight / total for name, weight in raw})
    return tuple(result)
