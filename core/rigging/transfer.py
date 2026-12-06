"""Surface-based skin-weight transfer from a rigged body to a garment.

The target vertex is projected to a nearby source triangle. Its three source
weight maps are blended by the triangle's barycentric coordinates, reduced to
the profile's influence budget, and normalized. SciPy's cKDTree is used when
installed; the pure-Python path remains dependency-free.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite, sqrt
from typing import Mapping, Sequence

from core.skeleton.models import SkeletonProfile

Vec3 = Sequence[float]
Triangle = tuple[int, int, int]
WeightMap = Mapping[str, float]


class WeightTransferError(ValueError):
    """Raised when source geometry or a target projection is invalid."""


@dataclass(frozen=True)
class WeightTransferResult:
    vertices: tuple[dict[str, float], ...]
    distances: tuple[float, ...]
    source_triangles: tuple[int, ...]


def _sub(a: Vec3, b: Vec3) -> tuple[float, float, float]:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _closest_point_triangle(p: Vec3, a: Vec3, b: Vec3, c: Vec3):
    """Return closest point and barycentric coordinates (Ericson's regions)."""
    ab, ac, ap = _sub(b, a), _sub(c, a), _sub(p, a)
    d1, d2 = _dot(ab, ap), _dot(ac, ap)
    if d1 <= 0.0 and d2 <= 0.0:
        return tuple(a), (1.0, 0.0, 0.0)

    bp = _sub(p, b)
    d3, d4 = _dot(ab, bp), _dot(ac, bp)
    if d3 >= 0.0 and d4 <= d3:
        return tuple(b), (0.0, 1.0, 0.0)

    vc = d1 * d4 - d3 * d2
    if vc <= 0.0 and d1 >= 0.0 and d3 <= 0.0:
        v = d1 / (d1 - d3)
        q = tuple(a[i] + v * ab[i] for i in range(3))
        return q, (1.0 - v, v, 0.0)

    cp = _sub(p, c)
    d5, d6 = _dot(ab, cp), _dot(ac, cp)
    if d6 >= 0.0 and d5 <= d6:
        return tuple(c), (0.0, 0.0, 1.0)

    vb = d5 * d2 - d1 * d6
    if vb <= 0.0 and d2 >= 0.0 and d6 <= 0.0:
        w = d2 / (d2 - d6)
        q = tuple(a[i] + w * ac[i] for i in range(3))
        return q, (1.0 - w, 0.0, w)

    va = d3 * d6 - d5 * d4
    if va <= 0.0 and (d4 - d3) >= 0.0 and (d5 - d6) >= 0.0:
        w = (d4 - d3) / ((d4 - d3) + (d5 - d6))
        q = tuple(b[i] + w * (c[i] - b[i]) for i in range(3))
        return q, (0.0, 1.0 - w, w)

    denom = 1.0 / (va + vb + vc)
    v, w = vb * denom, vc * denom
    q = tuple(a[i] + ab[i] * v + ac[i] * w for i in range(3))
    return q, (1.0 - v - w, v, w)


def _distance_sq(a: Vec3, b: Vec3) -> float:
    return sum((a[i] - b[i]) ** 2 for i in range(3))


def _validate_inputs(
    source_vertices: Sequence[Vec3],
    source_triangles: Sequence[Triangle],
    source_weights: Sequence[WeightMap],
    target_vertices: Sequence[Vec3],
    profile: SkeletonProfile,
) -> None:
    if len(source_vertices) != len(source_weights):
        raise WeightTransferError("source vertex and weight counts differ")
    if not source_vertices or not source_triangles:
        raise WeightTransferError("source surface must contain vertices and triangles")
    if not target_vertices:
        raise WeightTransferError("target mesh has no vertices")
    for i, point in enumerate((*source_vertices, *target_vertices)):
        if len(point) != 3 or not all(isfinite(float(x)) for x in point):
            raise WeightTransferError(f"vertex {i} is not a finite 3D point")
    permitted = profile.allowed_bones or profile.animation_bones
    for vi, weights in enumerate(source_weights):
        if not weights:
            raise WeightTransferError(f"source vertex {vi} has no skin weights")
        for bone, weight in weights.items():
            value = float(weight)
            if bone not in permitted:
                raise WeightTransferError(f"source vertex {vi} uses disallowed bone '{bone}'")
            if not isfinite(value) or value < 0.0:
                raise WeightTransferError(f"source vertex {vi} has invalid weight for '{bone}'")
    for ti, tri in enumerate(source_triangles):
        if len(tri) != 3 or any(i < 0 or i >= len(source_vertices) for i in tri):
            raise WeightTransferError(f"source triangle {ti} has an invalid vertex index")


def transfer_skin_weights(
    source_vertices: Sequence[Vec3],
    source_triangles: Sequence[Triangle],
    source_weights: Sequence[WeightMap],
    target_vertices: Sequence[Vec3],
    profile: SkeletonProfile,
    *,
    candidate_triangles: int = 32,
    max_distance: float | None = None,
    min_weight: float = 1e-8,
) -> WeightTransferResult:
    """Transfer weights using closest-triangle barycentric interpolation.

    Vertices must be expressed in the same coordinate space. With SciPy
    installed, nearest triangle centroids provide a fast candidate set. Without
    SciPy, all source triangles are examined (exact but slower).
    """
    _validate_inputs(source_vertices, source_triangles, source_weights, target_vertices, profile)
    if candidate_triangles < 1:
        raise ValueError("candidate_triangles must be >= 1")
    if max_distance is not None and (not isfinite(max_distance) or max_distance < 0):
        raise ValueError("max_distance must be finite and >= 0")

    centroids = [
        tuple(sum(float(source_vertices[v][axis]) for v in tri) / 3.0 for axis in range(3))
        for tri in source_triangles
    ]
    tree = None
    try:
        from scipy.spatial import cKDTree  # optional acceleration
        tree = cKDTree(centroids)
    except ImportError:
        pass

    permitted = profile.allowed_bones or profile.animation_bones
    influence_limit = profile.max_influences_per_vertex
    if influence_limit < 1:
        raise WeightTransferError("profile influence limit must be >= 1")

    output: list[dict[str, float]] = []
    distances: list[float] = []
    selected_triangles: list[int] = []

    for target_index, point in enumerate(target_vertices):
        if tree is None:
            candidates = range(len(source_triangles))
        else:
            k = min(candidate_triangles, len(source_triangles))
            _d, indices = tree.query(point, k=k)
            if k == 1:
                candidates = [int(indices)]
            else:
                candidates = [int(i) for i in indices]

        best = None
        for triangle_index in candidates:
            tri = source_triangles[triangle_index]
            closest, bary = _closest_point_triangle(
                point, source_vertices[tri[0]], source_vertices[tri[1]], source_vertices[tri[2]]
            )
            d2 = _distance_sq(point, closest)
            if best is None or d2 < best[0]:
                best = (d2, triangle_index, tri, bary)

        assert best is not None
        d2, triangle_index, tri, bary = best
        distance = sqrt(d2)
        if max_distance is not None and distance > max_distance:
            raise WeightTransferError(
                f"target vertex {target_index} is {distance:.6g} units from source surface "
                f"(maximum {max_distance:.6g})"
            )

        blended: dict[str, float] = {}
        for source_index, factor in zip(tri, bary):
            if factor <= 0.0:
                continue
            for bone, weight in source_weights[source_index].items():
                blended[bone] = blended.get(bone, 0.0) + float(weight) * factor

        ranked = sorted(
            ((bone, weight) for bone, weight in blended.items()
             if bone in permitted and weight > min_weight),
            key=lambda item: (-item[1], item[0]),
        )[:influence_limit]
        total = sum(weight for _, weight in ranked)
        if total <= 0.0:
            raise WeightTransferError(f"target vertex {target_index} received no valid influences")
        output.append({bone: weight / total for bone, weight in ranked})
        distances.append(distance)
        selected_triangles.append(triangle_index)

    return WeightTransferResult(tuple(output), tuple(distances), tuple(selected_triangles))
