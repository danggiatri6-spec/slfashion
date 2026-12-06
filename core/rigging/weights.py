"""Vertex-weight validation independent of any DCC application."""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import Mapping, Sequence

from core.skeleton.models import SkeletonProfile


@dataclass(frozen=True)
class WeightIssue:
    code: str
    message: str
    vertex_index: int | None = None


def validate_mesh_weights(
    vertices: Sequence[Mapping[str, float]],
    profile: SkeletonProfile,
    *,
    sum_tolerance: float = 1e-4,
    require_normalized: bool = True,
) -> list[WeightIssue]:
    issues: list[WeightIssue] = []
    used_bones: set[str] = set()
    permitted = profile.allowed_bones or profile.animation_bones

    for index, influences in enumerate(vertices):
        nonzero = {name: float(weight) for name, weight in influences.items() if float(weight) != 0.0}
        used_bones.update(nonzero)
        if len(nonzero) > profile.max_influences_per_vertex:
            issues.append(WeightIssue("too_many_influences",
                f"{len(nonzero)} influences; limit is {profile.max_influences_per_vertex}", index))
        for name, weight in influences.items():
            value = float(weight)
            if name not in permitted:
                issues.append(WeightIssue("unknown_or_disallowed_bone", f"bone '{name}' is not allowed for skinning", index))
            if not isfinite(value):
                issues.append(WeightIssue("non_finite_weight", f"weight for '{name}' is not finite", index))
            elif value < 0:
                issues.append(WeightIssue("negative_weight", f"weight for '{name}' is negative", index))
        total = sum(nonzero.values())
        if nonzero and require_normalized and abs(total - 1.0) > sum_tolerance:
            issues.append(WeightIssue("weight_sum", f"vertex weights sum to {total:.6g}, expected 1.0", index))
        if not nonzero:
            issues.append(WeightIssue("zero_weight_vertex", "vertex has no non-zero influences", index))

    if profile.max_bones_per_mesh is not None and len(used_bones) > profile.max_bones_per_mesh:
        issues.append(WeightIssue("too_many_mesh_bones",
            f"mesh uses {len(used_bones)} bones; profile limit is {profile.max_bones_per_mesh}"))
    return issues
