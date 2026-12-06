"""Pose-suite deformation diagnostics for skinned garment meshes.

This validates numerical deformation and reports displacement/bounds. It does
not claim collision or cloth-quality validation; those require body surface
geometry and garment semantic/collision data.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite, sqrt
from typing import Mapping, Sequence

from core.rigging.poses import deform_with_pose
from core.skeleton.models import SkeletonProfile


@dataclass(frozen=True)
class PoseDeformationStats:
    pose_name: str
    vertex_count: int
    moved_vertex_count: int
    max_displacement: float
    mean_displacement: float
    bounds_min: tuple[float, float, float]
    bounds_max: tuple[float, float, float]


@dataclass(frozen=True)
class DeformationReport:
    passed: bool
    poses: tuple[PoseDeformationStats, ...]
    issues: tuple[str, ...]


def _bounds(vertices):
    return (
        tuple(min(point[axis] for point in vertices) for axis in range(3)),
        tuple(max(point[axis] for point in vertices) for axis in range(3)),
    )


def validate_deformation_suite(
    vertices: Sequence[Sequence[float]],
    weights: Sequence[Mapping[str, float]],
    profile: SkeletonProfile,
    inverse_bind_matrices: Mapping[str, Sequence[float]],
    *,
    pose_names: Sequence[str] = ("neutral", "arms_up", "shoulder_spread", "hip_bend", "knee_bend", "seated"),
    bind_shape_matrix: Sequence[float] | None = None,
    max_displacement_limit: float | None = None,
    moved_epsilon: float = 1e-7,
) -> DeformationReport:
    if len(vertices) != len(weights):
        return DeformationReport(False, (), ("vertex and weight counts must match",))
    if not vertices:
        return DeformationReport(False, (), ("mesh has no vertices",))
    original = tuple(tuple(float(v) for v in point) for point in vertices)
    if any(len(p) != 3 or not all(isfinite(v) for v in p) for p in original):
        return DeformationReport(False, (), ("source vertices must be finite 3D points",))
    original_bounds = _bounds(original)
    issues: list[str] = []
    stats: list[PoseDeformationStats] = []
    for pose_name in pose_names:
        try:
            deformed, _ = deform_with_pose(profile, original, weights, inverse_bind_matrices,
                                           pose_name, bind_shape_matrix=bind_shape_matrix)
        except (ValueError, KeyError) as exc:
            issues.append(f"{pose_name}: {exc}")
            continue
        if any(not all(isfinite(v) for v in point) for point in deformed):
            issues.append(f"{pose_name}: deformation produced non-finite coordinates")
            continue
        distances = [sqrt(sum((deformed[i][axis] - original[i][axis]) ** 2 for axis in range(3)))
                     for i in range(len(original))]
        maximum = max(distances, default=0.0)
        mean = sum(distances) / len(distances)
        if max_displacement_limit is not None and maximum > max_displacement_limit:
            issues.append(f"{pose_name}: max displacement {maximum:.6g} exceeds limit {max_displacement_limit:.6g}")
        lo, hi = _bounds(deformed)
        stats.append(PoseDeformationStats(
            pose_name, len(deformed), sum(d > moved_epsilon for d in distances),
            maximum, mean, lo, hi,
        ))
    if not stats and not issues:
        issues.append("no poses were evaluated")
    return DeformationReport(not issues, tuple(stats), tuple(issues))
