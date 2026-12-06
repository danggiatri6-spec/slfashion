"""Sampled garment-to-body surface clearance diagnostics.

This is a vertex-to-triangle proximity test, not a watertight mesh collision
solver. Signed penetration estimates assume consistently outward body winding.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite, sqrt
from typing import Sequence


@dataclass(frozen=True)
class SurfaceClearanceReport:
    passed: bool
    sampled_vertex_count: int
    min_clearance: float
    max_penetration_depth: float
    penetrating_vertex_count: int
    below_min_clearance_count: int
    issues: tuple[str, ...]


def _sub(a, b):
    return (a[0]-b[0], a[1]-b[1], a[2]-b[2])


def _dot(a, b):
    return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]


def _closest_point_triangle(p, a, b, c):
    # Ericson, Real-Time Collision Detection, triangle Voronoi regions.
    ab, ac, ap = _sub(b, a), _sub(c, a), _sub(p, a)
    d1, d2 = _dot(ab, ap), _dot(ac, ap)
    if d1 <= 0 and d2 <= 0:
        return a
    bp = _sub(p, b)
    d3, d4 = _dot(ab, bp), _dot(ac, bp)
    if d3 >= 0 and d4 <= d3:
        return b
    vc = d1*d4 - d3*d2
    if vc <= 0 and d1 >= 0 and d3 <= 0:
        v = d1 / (d1-d3)
        return tuple(a[i] + v*ab[i] for i in range(3))
    cp = _sub(p, c)
    d5, d6 = _dot(ab, cp), _dot(ac, cp)
    if d6 >= 0 and d5 <= d6:
        return c
    vb = d5*d2 - d1*d6
    if vb <= 0 and d2 >= 0 and d6 <= 0:
        w = d2 / (d2-d6)
        return tuple(a[i] + w*ac[i] for i in range(3))
    va = d3*d6 - d5*d4
    if va <= 0 and d4-d3 >= 0 and d5-d6 >= 0:
        w = (d4-d3) / ((d4-d3)+(d5-d6))
        return tuple(b[i] + w*(c[i]-b[i]) for i in range(3))
    denom = 1.0 / (va+vb+vc)
    v, w = vb*denom, vc*denom
    return tuple(a[i] + ab[i]*v + ac[i]*w for i in range(3))


def validate_surface_clearance(
    garment_vertices: Sequence[Sequence[float]],
    body_vertices: Sequence[Sequence[float]],
    body_triangles: Sequence[Sequence[int]],
    *,
    min_clearance: float = 0.0,
    penetration_tolerance: float = 1e-6,
    assume_outward_normals: bool = True,
) -> SurfaceClearanceReport:
    """Measure each garment vertex against the nearest body triangle.

    A point behind the nearest triangle's oriented normal is counted as
    penetration when assume_outward_normals=True. Body triangle winding must
    therefore be consistent and outward; otherwise use unsigned-only mode.
    """
    if not garment_vertices:
        return SurfaceClearanceReport(False, 0, 0.0, 0.0, 0, 0, ("garment has no vertices",))
    if not body_vertices or not body_triangles:
        return SurfaceClearanceReport(False, 0, 0.0, 0.0, 0, 0, ("body surface is empty",))
    if min_clearance < 0 or penetration_tolerance < 0:
        raise ValueError("clearance and penetration tolerances must be non-negative")
    def point3(p, label):
        q = tuple(float(v) for v in p)
        if len(q) != 3 or not all(isfinite(v) for v in q):
            raise ValueError(f"{label} must contain finite 3D points")
        return q
    garment = tuple(point3(p, "garment vertex") for p in garment_vertices)
    body = tuple(point3(p, "body vertex") for p in body_vertices)
    faces = []
    for index, tri in enumerate(body_triangles):
        if len(tri) != 3 or any(not isinstance(i, int) or i < 0 or i >= len(body) for i in tri):
            raise ValueError(f"body triangle {index} has invalid indices")
        a, b, c = (body[i] for i in tri)
        ab, ac = _sub(b, a), _sub(c, a)
        normal = (ab[1]*ac[2]-ab[2]*ac[1], ab[2]*ac[0]-ab[0]*ac[2], ab[0]*ac[1]-ab[1]*ac[0])
        length = sqrt(_dot(normal, normal))
        if length <= 1e-15:
            continue
        faces.append((a, b, c, tuple(v/length for v in normal)))
    if not faces:
        raise ValueError("body surface contains no non-degenerate triangles")
    min_dist = float("inf")
    max_penetration = 0.0
    penetrating = below = 0
    for p in garment:
        best = None
        for a, b, c, normal in faces:
            q = _closest_point_triangle(p, a, b, c)
            delta = _sub(p, q)
            d2 = _dot(delta, delta)
            if best is None or d2 < best[0]:
                best = (d2, delta, normal)
        distance = sqrt(best[0])
        min_dist = min(min_dist, distance)
        if distance < min_clearance:
            below += 1
        signed = _dot(best[1], best[2])
        if assume_outward_normals and signed < -penetration_tolerance:
            penetrating += 1
            max_penetration = max(max_penetration, -signed)
    issues = []
    if below:
        issues.append(f"{below} garment vertices are closer than minimum clearance {min_clearance:.6g}")
    if penetrating:
        issues.append(f"{penetrating} garment vertices are behind the nearest outward body face")
    return SurfaceClearanceReport(not issues, len(garment), min_dist, max_penetration,
                                  penetrating, below, tuple(issues))
