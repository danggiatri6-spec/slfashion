"""BVH-accelerated garment-to-body surface clearance diagnostics.

This performs exact nearest-point queries against body triangles using a
bounding-volume hierarchy. Signed penetration estimates still assume a
closed, consistently outward-oriented body surface; this is not yet a
watertight triangle-triangle intersection or inside/outside solver.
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
    nearest_triangle_indices: tuple[int, ...] = ()


@dataclass(frozen=True)
class _Face:
    a: tuple[float, float, float]
    b: tuple[float, float, float]
    c: tuple[float, float, float]
    normal: tuple[float, float, float]
    source_index: int
    bounds_min: tuple[float, float, float]
    bounds_max: tuple[float, float, float]
    centroid: tuple[float, float, float]


@dataclass(frozen=True)
class _BVHNode:
    bounds_min: tuple[float, float, float]
    bounds_max: tuple[float, float, float]
    faces: tuple[_Face, ...] = ()
    left: _BVHNode | None = None
    right: _BVHNode | None = None


def _sub(a, b):
    return (a[0]-b[0], a[1]-b[1], a[2]-b[2])


def _dot(a, b):
    return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]


def _closest_point_triangle(p, a, b, c):
    # Closest point from Ericson, Real-Time Collision Detection.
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


def _bounds_distance_sq(p, lo, hi):
    total = 0.0
    for axis in range(3):
        delta = lo[axis]-p[axis] if p[axis] < lo[axis] else (
            p[axis]-hi[axis] if p[axis] > hi[axis] else 0.0)
        total += delta*delta
    return total


def _build_bvh(faces: tuple[_Face, ...], leaf_size: int) -> _BVHNode:
    lo = tuple(min(f.bounds_min[i] for f in faces) for i in range(3))
    hi = tuple(max(f.bounds_max[i] for f in faces) for i in range(3))
    if len(faces) <= leaf_size:
        return _BVHNode(lo, hi, faces=faces)
    spans = tuple(hi[i]-lo[i] for i in range(3))
    axis = max(range(3), key=lambda i: spans[i])
    ordered = sorted(faces, key=lambda f: f.centroid[axis])
    middle = len(ordered)//2
    return _BVHNode(lo, hi,
                    left=_build_bvh(tuple(ordered[:middle]), leaf_size),
                    right=_build_bvh(tuple(ordered[middle:]), leaf_size))


def _nearest_face(p, node: _BVHNode):
    best_d2 = float("inf")
    best = None

    def visit(current):
        nonlocal best_d2, best
        if _bounds_distance_sq(p, current.bounds_min, current.bounds_max) > best_d2:
            return
        if current.faces:
            for face in current.faces:
                q = _closest_point_triangle(p, face.a, face.b, face.c)
                delta = _sub(p, q)
                d2 = _dot(delta, delta)
                if d2 < best_d2:
                    best_d2 = d2
                    best = (delta, face.normal, face.source_index)
            return
        children = (current.left, current.right)
        children = sorted((child for child in children if child is not None),
                          key=lambda child: _bounds_distance_sq(p, child.bounds_min, child.bounds_max))
        for child in children:
            visit(child)

    visit(node)
    return best_d2, best


def validate_surface_clearance(
    garment_vertices: Sequence[Sequence[float]],
    body_vertices: Sequence[Sequence[float]],
    body_triangles: Sequence[Sequence[int]],
    *,
    min_clearance: float = 0.0,
    penetration_tolerance: float = 1e-6,
    assume_outward_normals: bool = True,
    bvh_leaf_size: int = 8,
) -> SurfaceClearanceReport:
    """Measure garment vertices against the exact nearest body triangle."""
    if not garment_vertices:
        return SurfaceClearanceReport(False, 0, 0.0, 0.0, 0, 0,
                                      ("garment has no vertices",))
    if not body_vertices or not body_triangles:
        return SurfaceClearanceReport(False, 0, 0.0, 0.0, 0, 0,
                                      ("body surface is empty",))
    if min_clearance < 0 or penetration_tolerance < 0:
        raise ValueError("clearance and penetration tolerances must be non-negative")
    if not isinstance(bvh_leaf_size, int) or bvh_leaf_size < 1:
        raise ValueError("bvh_leaf_size must be a positive integer")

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
        normal = (ab[1]*ac[2]-ab[2]*ac[1],
                  ab[2]*ac[0]-ab[0]*ac[2],
                  ab[0]*ac[1]-ab[1]*ac[0])
        length = sqrt(_dot(normal, normal))
        if length <= 1e-15:
            continue
        points = (a, b, c)
        lo = tuple(min(p[i] for p in points) for i in range(3))
        hi = tuple(max(p[i] for p in points) for i in range(3))
        centroid = tuple(sum(p[i] for p in points)/3.0 for i in range(3))
        faces.append(_Face(a, b, c, tuple(v/length for v in normal),
                           index, lo, hi, centroid))
    if not faces:
        raise ValueError("body surface contains no non-degenerate triangles")

    tree = _build_bvh(tuple(faces), bvh_leaf_size)
    min_dist = float("inf")
    max_penetration = 0.0
    penetrating = below = 0
    nearest_indices = []
    for p in garment:
        d2, nearest = _nearest_face(p, tree)
        delta, normal, source_index = nearest
        distance = sqrt(d2)
        nearest_indices.append(source_index)
        min_dist = min(min_dist, distance)
        if distance < min_clearance:
            below += 1
        signed = _dot(delta, normal)
        if assume_outward_normals and signed < -penetration_tolerance:
            penetrating += 1
            max_penetration = max(max_penetration, -signed)

    issues = []
    if below:
        issues.append(f"{below} garment vertices are closer than minimum clearance {min_clearance:.6g}")
    if penetrating:
        issues.append(f"{penetrating} garment vertices are behind the nearest outward body face")
    return SurfaceClearanceReport(not issues, len(garment), min_dist, max_penetration,
                                  penetrating, below, tuple(issues), tuple(nearest_indices))
