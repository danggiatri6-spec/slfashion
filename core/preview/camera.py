"""Dependency-free 3D wireframe camera helpers for the desktop preview."""
from __future__ import annotations

from math import cos, sin
from typing import Iterable


def project_wireframe(points: Iterable[tuple[float, float, float]], width: float,
                      height: float, *, yaw: float = 0.65, pitch: float = 0.18,
                      zoom: float = 1.0, margin: float = 36.0):
    """Project SL Z-up points to screen coordinates using an orbitable camera.

    Returns (screen_points, depth_values). Coordinates are centered on the
    input bounds and scaled to fit before applying the user zoom factor.
    """
    points = tuple(tuple(float(v) for v in point) for point in points)
    if not points:
        return (), ()
    if any(len(point) != 3 for point in points):
        raise ValueError("preview points must be 3D")
    if width <= 2 * margin or height <= 2 * margin:
        raise ValueError("preview viewport is too small")
    if zoom <= 0:
        raise ValueError("zoom must be positive")
    center = tuple((min(p[i] for p in points) + max(p[i] for p in points)) / 2
                   for i in range(3))
    radius = max((sum((p[i] - center[i]) ** 2 for i in range(3)) ** 0.5
                  for p in points), default=0.0)
    radius = max(radius, 1e-6)
    fit = min(width - 2 * margin, height - 2 * margin) / (2.0 * radius)
    cyaw, syaw = cos(yaw), sin(yaw)
    cpitch, spitch = cos(pitch), sin(pitch)
    projected, depths = [], []
    for point in points:
        x, y, z = (point[i] - center[i] for i in range(3))
        rx = cyaw * x - syaw * y
        ry = syaw * x + cyaw * y
        screen_y = cpitch * ry - spitch * z
        depth = spitch * ry + cpitch * z
        projected.append((width / 2 + rx * fit * zoom,
                          height / 2 - screen_y * fit * zoom))
        depths.append(depth)
    return tuple(projected), tuple(depths)
