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


def _inverse4(matrix: tuple[float, ...]) -> tuple[float, ...]:
    """Invert a finite 4x4 matrix using pivoted Gauss-Jordan elimination."""
    if len(matrix) != 16 or not all(isfinite(float(v)) for v in matrix):
        raise ValueError("matrix must contain 16 finite values")
    rows = [
        [float(matrix[r * 4 + c]) for c in range(4)] +
        [1.0 if r == c else 0.0 for c in range(4)]
        for r in range(4)
    ]
    for column in range(4):
        pivot = max(range(column, 4), key=lambda row: abs(rows[row][column]))
        if abs(rows[pivot][column]) <= 1e-12:
            raise ValueError("joint world bind matrix is singular and cannot be inverted")
        rows[column], rows[pivot] = rows[pivot], rows[column]
        divisor = rows[column][column]
        rows[column] = [value / divisor for value in rows[column]]
        for row in range(4):
            if row == column:
                continue
            factor = rows[row][column]
            rows[row] = [
                rows[row][index] - factor * rows[column][index]
                for index in range(8)
            ]
    return tuple(rows[r][c + 4] for r in range(4) for c in range(4))


def profile_joint_world_matrices(
    profile: SkeletonProfile, joint_names=None, local_matrices=None
) -> dict[str, tuple[float, ...]]:
    """Compose parent-to-child world bind matrices for requested joints."""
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
            included.add(current)
            current = bones[current].parent
    local = local_matrices or profile_joint_local_matrices(profile, requested)
    missing = included - set(local)
    if missing:
        raise ValueError(f"missing local matrices for joints/ancestors: {sorted(missing)}")
    world = {}
    pending = set(included)
    while pending:
        progressed = False
        for name in sorted(tuple(pending)):
            parent = bones[name].parent
            if parent is not None and parent in included and parent not in world:
                continue
            local_matrix = tuple(float(v) for v in local[name])
            _inverse4(local_matrix)  # Validate invertibility before composing.
            world[name] = (
                _mul4(world[parent], local_matrix)
                if parent is not None and parent in included
                else local_matrix
            )
            pending.remove(name)
            progressed = True
        if not progressed:
            raise ValueError("skeleton hierarchy contains a parent cycle")
    return {name: world[name] for name in sorted(requested)}


def profile_inverse_bind_matrices(
    profile: SkeletonProfile, joint_names, local_matrices=None
) -> tuple[tuple[float, ...], ...]:
    """Return inverse world bind matrices in the exact requested joint order."""
    names = tuple(joint_names)
    if len(names) != len(set(names)):
        raise ValueError("joint names for inverse bind matrices must be unique")
    worlds = profile_joint_world_matrices(profile, names, local_matrices)
    return tuple(_inverse4(worlds[name]) for name in names)
