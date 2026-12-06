"""Starter SL articulation poses for deterministic garment deformation tests.

Angles are experimental local Euler degrees (XYZ convention from pose.py).
They are engineering stress poses, not a claim to reproduce viewer animation
clips. Calibrate against viewer-exported joint transforms before production use.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from core.skeleton.models import SkeletonProfile
from .pose import build_joint_global_matrices
from .skinning import skin_vertices


@dataclass(frozen=True)
class PosePreset:
    name: str
    description: str
    rotations: Mapping[str, tuple[float, float, float]]


POSE_PRESETS: dict[str, PosePreset] = {
    "neutral": PosePreset("neutral", "Skeleton rest pose", {}),
    "arms_up": PosePreset("arms_up", "Raise both upper arms overhead", {
        "mShoulderLeft": (75.0, 0.0, 0.0),
        "mShoulderRight": (-75.0, 0.0, 0.0),
    }),
    "shoulder_spread": PosePreset("shoulder_spread", "Spread both arms outward", {
        "mShoulderLeft": (0.0, 0.0, -35.0),
        "mShoulderRight": (0.0, 0.0, 35.0),
    }),
    "hip_bend": PosePreset("hip_bend", "Forward torso flexion stress pose", {
        "mTorso": (0.0, 25.0, 0.0),
        "mChest": (0.0, 15.0, 0.0),
    }),
    "knee_bend": PosePreset("knee_bend", "Bend both knees", {
        "mKneeLeft": (0.0, -65.0, 0.0),
        "mKneeRight": (0.0, -65.0, 0.0),
    }),
    "seated": PosePreset("seated", "Approximate seated articulation stress pose", {
        "mHipLeft": (0.0, 70.0, 0.0),
        "mHipRight": (0.0, 70.0, 0.0),
        "mKneeLeft": (0.0, -85.0, 0.0),
        "mKneeRight": (0.0, -85.0, 0.0),
        "mTorso": (0.0, -5.0, 0.0),
    }),
}


def get_pose_preset(name: str) -> PosePreset:
    try:
        return POSE_PRESETS[name]
    except KeyError as exc:
        raise ValueError(f"Unknown pose preset: {name}") from exc


def deform_with_pose(profile: SkeletonProfile, vertices, weights,
                     inverse_bind_matrices, pose_name: str = "neutral",
                     *, bind_shape_matrix=None):
    """Skin a mesh against one named pose; returns (deformed vertices, joint matrices)."""
    preset = get_pose_preset(pose_name)
    missing = set(preset.rotations) - profile.bone_names
    if missing:
        raise ValueError(f"Profile is missing bones required by pose {pose_name}: {sorted(missing)}")
    globals_ = build_joint_global_matrices(profile, rotation_overrides=preset.rotations)
    deformed = skin_vertices(vertices, weights, globals_, inverse_bind_matrices,
                             bind_shape_matrix=bind_shape_matrix)
    return deformed, globals_
