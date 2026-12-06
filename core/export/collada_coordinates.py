"""Explicit COLLADA-to-Second-Life coordinate conversion helpers.

The importer preserves source-space data. Call these helpers at the pipeline
boundary when converting asset coordinates to SL's Z-up, metre-based space.
Matrices are row-major 4x4 and act on column vectors.
"""
from __future__ import annotations
from math import isfinite

def _basis(up_axis: str):
    if up_axis == "Z_UP":
        return ((1.,0.,0.),(0.,1.,0.),(0.,0.,1.))
    if up_axis == "Y_UP":
        return ((1.,0.,0.),(0.,0.,-1.),(0.,1.,0.))
    if up_axis == "X_UP":
        return ((0.,0.,-1.),(0.,1.,0.),(1.,0.,0.))
    raise ValueError(f"Unsupported COLLADA up_axis {up_axis!r}")

def collada_position_to_sl(point, *, unit_meter: float = 1.0, up_axis: str = "Y_UP"):
    if len(point) != 3 or not all(isfinite(float(v)) for v in point):
        raise ValueError("position must contain three finite values")
    if not isfinite(unit_meter) or unit_meter <= 0:
        raise ValueError("unit_meter must be finite and positive")
    b=_basis(up_axis)
    return tuple(unit_meter*sum(b[i][j]*float(point[j]) for j in range(3)) for i in range(3))

def _mul4(a,b):
    return tuple(sum(a[r*4+k]*b[k*4+c] for k in range(4)) for r in range(4) for c in range(4))

def collada_matrix_to_sl(matrix, *, unit_meter: float = 1.0, up_axis: str = "Y_UP"):
    """Convert an affine source-space matrix by C*M*C^-1."""
    if len(matrix)!=16 or not all(isfinite(float(v)) for v in matrix):
        raise ValueError("matrix must contain 16 finite values")
    if not isfinite(unit_meter) or unit_meter<=0:
        raise ValueError("unit_meter must be finite and positive")
    b=_basis(up_axis)
    c=tuple(unit_meter*b[r][col] if r<3 and col<3 else (1.0 if r==col==3 else 0.0)
            for r in range(4) for col in range(4))
    inv=tuple((b[col][r]/unit_meter) if r<3 and col<3 else (1.0 if r==col==3 else 0.0)
              for r in range(4) for col in range(4))
    return _mul4(_mul4(c,tuple(float(v) for v in matrix)),inv)
