"""Mesh validation utilities."""

from .clearance import SurfaceClearanceReport, validate_surface_clearance
from .deformation import DeformationReport, PoseDeformationStats, validate_deformation_suite
from .intersection import TriangleIntersectionReport, validate_triangle_intersections

__all__ = [
    "DeformationReport", "PoseDeformationStats", "validate_deformation_suite",
    "SurfaceClearanceReport", "validate_surface_clearance",
    "TriangleIntersectionReport", "validate_triangle_intersections",
]
