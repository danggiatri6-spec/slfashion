"""Build local joint matrices from the pinned Linden avatar skeleton metadata.

The composition follows LLAvatarBoneInfo::getJointMatrix in the Viewer:
scale, then X/Y/Z Euler rotations (degrees), then position.
Matrices are row-major and act on column vectors.
"""
from __future__ import annotations

from math import cos, isfinite, radians, sin

from .models import SkeletonProfile


def _mul4(a: tuple[float, ...], b: tuple[float, ...]) -> tuple[float, ...]:
    return tuple(
        sum(a[row * 4 + k] * b[k * 4 + col] for k in range(4))
        for row in range(4) for col in range(4)
    )


def _translation(x: float, y: float, z: float) -> tuple[float, ...]:
    return (1., 0., 0., x, 0., 1., 0., y,
            0., 0., 1., z, 0., 0., 0., 1.)


def _scale(x: float, y: float, z: float) -> tuple[float, ...]:
    return (x, 0., 0., 0., 0., y, 0., 0.,
            0., 0., z, 0., 0., 0., 0., 1.)


def _rotation_x(angle: float) -> tuple[float, ...]:
    c, s = cos(angle), sin(angle)
    return (1., 0., 0., 0., 0., c, -s, 0.,
            0., s, c, 0., 0., 0., 0., 1.)


def _rotation_y(angle: float) -> tuple[float, ...]:
    c, s = cos(angle), sin(angle)
    return (c, 0., s, 0., 0., 1., 0., 0.,
            -s, 0., c, 0., 0., 0., 0., 1.)


def _rotation_z(angle: float) -> tuple[float, ...]:
    c, s = cos(angle), sin(angle)
    return (c, -s, 0., 0., s, c, 0., 0.,
            0., 0., 1., 0., 0., 0., 0., 1.)


def joint_local_matrix_from_bone(bone) -> tuple[float, ...]:
    """Return one Viewer-compatible local joint matrix.

    Explicit bind_matrix metadata takes precedence. Otherwise all three
    source vectors (position, rotation, scale) are mandatory. The XML pivot
    is retained as metadata but is not part of getJointMatrix().
    """
    if bone.bind_matrix is not None:
        matrix = tuple(float(value) for value in bone.bind_matrix)
        if len(matrix) != 16 or not all(isfinite(value) for value in matrix):
            raise ValueError(f"{bone.name}: bind_matrix must contain 16 finite values")
        return matrix
    if bone.position is None or bone.rotation is None or bone.scale is None:
        raise ValueError(
            f"{bone.name}: position, rotation, and scale are required "
            "to derive a Viewer joint matrix"
        )
    vectors = (bone.position, bone.rotation, bone.scale)
    if any(len(vector) != 3 or not all(isfinite(float(v)) for v in vector)
           for vector in vectors):
        raise ValueError(f"{bone.name}: position/rotation/scale must be finite 3D vectors")
    px, py, pz = map(float, bone.position)
    rx, ry, rz = (radians(float(value)) for value in bone.rotation)
    sx, sy, sz = map(float, bone.scale)

    # Matches the Viewer GLM sequence: S * Rx * Ry * Rz * T.
    result = _scale(sx, sy, sz)
    for rotation in (_rotation_x(rx), _rotation_y(ry), _rotation_z(rz)):
        result = _mul4(result, rotation)
    return _mul4(result, _translation(px, py, pz))


def profile_joint_local_matrices(
    profile: SkeletonProfile, joint_names=None
) -> dict[str, tuple[float, ...]]:
    """Build matrices for requested joints and every ancestor in the profile."""
    bones = {bone.name: bone for bone in profile.bones}
    if len(bones) != len(profile.bones):
        raise ValueError("skeleton profile contains duplicate bone names")
    requested = set(joint_names) if joint_names is not None else set(bones)
    unknown = requested - set(bones)
    if unknown:
        raise ValueError(f"unknown profile joints: {sorted(unknown)}")

    included = set()
    for name in requested:
        current = name
        while current is not None:
            if current not in bones:
                raise ValueError(f"{name}: unknown ancestor joint {current}")
            if current in included:
                break
            included.add(current)
            current = bones[current].parent

    return {name: joint_local_matrix_from_bone(bones[name])
            for name in sorted(included)}
