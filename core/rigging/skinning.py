"""Small, deterministic Linear Blend Skinning reference implementation.

All matrices are row-major 4x4 and multiply column vectors. This module is
pure Python so a future native accelerator can implement the same contract.
"""
from __future__ import annotations

from math import isfinite
from typing import Mapping, Sequence

Matrix4 = Sequence[float]
Vector3 = Sequence[float]


class SkinningError(ValueError):
    """Invalid mesh, weight, or transform input for skinning."""


def identity_matrix() -> tuple[float, ...]:
    return (1.0, 0.0, 0.0, 0.0,
            0.0, 1.0, 0.0, 0.0,
            0.0, 0.0, 1.0, 0.0,
            0.0, 0.0, 0.0, 1.0)


def _matrix(matrix: Matrix4, label: str) -> tuple[float, ...]:
    values = tuple(float(v) for v in matrix)
    if len(values) != 16 or not all(isfinite(v) for v in values):
        raise SkinningError(f"{label} must contain 16 finite values")
    return values


def multiply_matrix(a: Matrix4, b: Matrix4) -> tuple[float, ...]:
    a, b = _matrix(a, "left matrix"), _matrix(b, "right matrix")
    return tuple(sum(a[r * 4 + k] * b[k * 4 + c] for k in range(4))
                 for r in range(4) for c in range(4))


def transform_point(matrix: Matrix4, point: Vector3) -> tuple[float, float, float]:
    m = _matrix(matrix, "matrix")
    if len(point) != 3 or not all(isfinite(float(v)) for v in point):
        raise SkinningError("point must contain three finite values")
    x, y, z = (float(v) for v in point)
    out = tuple(m[r * 4] * x + m[r * 4 + 1] * y + m[r * 4 + 2] * z + m[r * 4 + 3]
                for r in range(4))
    if abs(out[3]) < 1e-12:
        raise SkinningError("transformed point has zero homogeneous coordinate")
    return (out[0] / out[3], out[1] / out[3], out[2] / out[3])


def skin_vertices(
    vertices: Sequence[Vector3],
    weights: Sequence[Mapping[str, float]],
    joint_global_matrices: Mapping[str, Matrix4],
    inverse_bind_matrices: Mapping[str, Matrix4],
    *,
    bind_shape_matrix: Matrix4 | None = None,
    normalize_weights: bool = False,
    sum_tolerance: float = 1e-4,
) -> tuple[tuple[float, float, float], ...]:
    """Deform vertices with LBS: sum(w * global * inverse_bind * bind_shape * p).

    Weight normalization is opt-in. By default malformed sums are rejected,
    avoiding silent changes to imported rig data.
    """
    if len(vertices) != len(weights):
        raise SkinningError("vertex and weight counts must match")
    bind_shape = _matrix(bind_shape_matrix or identity_matrix(), "bind_shape_matrix")
    joint_matrices: dict[str, tuple[float, ...]] = {}
    for name, global_matrix in joint_global_matrices.items():
        if name not in inverse_bind_matrices:
            continue
        joint_matrices[name] = multiply_matrix(global_matrix, inverse_bind_matrices[name])
    output = []
    for index, (point, influences) in enumerate(zip(vertices, weights)):
        valid: list[tuple[float, tuple[float, ...]]] = []
        for name, raw_weight in influences.items():
            weight = float(raw_weight)
            if not isfinite(weight) or weight < 0:
                raise SkinningError(f"vertex {index}: invalid weight for {name}")
            if weight == 0:
                continue
            if name not in joint_matrices:
                raise SkinningError(f"vertex {index}: missing transform or inverse bind for {name}")
            valid.append((weight, joint_matrices[name]))
        total = sum(weight for weight, _ in valid)
        if not valid or total <= 0:
            raise SkinningError(f"vertex {index}: no positive skin weights")
        if normalize_weights:
            valid = [(weight / total, matrix) for weight, matrix in valid]
        elif abs(total - 1.0) > sum_tolerance:
            raise SkinningError(f"vertex {index}: weights sum to {total:.6g}, expected 1.0")
        blended = [sum(weight * matrix[i] for weight, matrix in valid) for i in range(16)]
        final_matrix = multiply_matrix(tuple(blended), bind_shape)
        output.append(transform_point(final_matrix, point))
    return tuple(output)

def validate_bind_pose(
    vertices: Sequence[Vector3],
    weights: Sequence[Mapping[str, float]],
    joint_global_matrices: Mapping[str, Matrix4],
    inverse_bind_matrices: Mapping[str, Matrix4],
    *,
    bind_shape_matrix: Matrix4 | None = None,
    tolerance: float = 1e-5,
) -> float:
    """Validate that LBS reproduces the bind-space mesh within tolerance.

    The expected result includes bind_shape_matrix, because COLLADA applies
    that transform before joint deformation. Returns the maximum vertex error.
    """
    if not isfinite(float(tolerance)) or tolerance < 0:
        raise SkinningError("tolerance must be finite and non-negative")
    bind_shape = _matrix(bind_shape_matrix or identity_matrix(), "bind_shape_matrix")
    actual = skin_vertices(
        vertices, weights, joint_global_matrices, inverse_bind_matrices,
        bind_shape_matrix=bind_shape,
    )
    maximum = 0.0
    for index, (source, result) in enumerate(zip(vertices, actual)):
        expected = transform_point(bind_shape, source)
        error = sum((float(expected[axis]) - result[axis]) ** 2
                    for axis in range(3)) ** 0.5
        maximum = max(maximum, error)
        if error > tolerance:
            raise SkinningError(
                f"bind pose vertex {index} moved by {error:.9g}; "
                f"tolerance is {tolerance:.9g}"
            )
    return maximum
