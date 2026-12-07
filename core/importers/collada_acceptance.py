"""Import acceptance checks for rigged COLLADA avatars.

A passing result means structural, weight and cross-joint bind-consistency checks
passed. It is deliberately not a claim of absolute bind-pose calibration or
Second Life Viewer upload compatibility.
"""
from __future__ import annotations

from math import isfinite

from .collada_avatar import avatar_bind_pose_report, avatar_validation_report


def validate_collada_avatar_import(avatar, *, bind_tolerance: float = 1e-4) -> dict:
    """Combine structural, skin-weight and bind-consistency diagnostics.

    Returns passed_consistency_checks, inconclusive or failed. Absolute bind-pose
    verification requires an independent reference and is reported separately.
    """
    if not isfinite(bind_tolerance) or bind_tolerance < 0:
        raise ValueError("bind_tolerance must be finite and non-negative")

    structure = avatar_validation_report(avatar)
    bind = avatar_bind_pose_report(avatar, tolerance=bind_tolerance)
    structure_by_id = {item["controller_id"]: item for item in structure["controllers"]}
    bind_by_id = {}
    for item in bind["controllers"]:
        bind_by_id.setdefault(item["controller_id"], []).append(item)

    controller_results = []
    hard_failures = []
    inconclusive_reasons = []

    if not avatar.skins:
        hard_failures.append("no_skin_controllers")
    for controller_id, structural in structure_by_id.items():
        issues = []
        if structural["instance_count"] == 0:
            issues.append("controller_has_no_active_scene_instance")
        if structural["weight_issue_count"]:
            issues.append("invalid_vertex_weights")
        if structural["inverse_bind_matrix_count"] != structural["joint_count"]:
            issues.append("inverse_bind_matrix_count_mismatch")

        bind_items = bind_by_id.get(controller_id, [])
        if not bind_items:
            issues.append("controller_has_no_bind_pose_report")
            bind_state = "failed"
        elif any(
            item["status"] == "bind_pose_inconsistent"
            and not item.get("skeleton_object_space", {}).get("error")
            for item in bind_items
        ):
            issues.append("bind_pose_inconsistent")
            bind_state = "failed"
        elif any(item["status"] == "missing_inverse_bind_matrices" for item in bind_items):
            issues.append("missing_inverse_bind_matrices")
            bind_state = "failed"
        elif any(
            item.get("skeleton_object_space", {}).get("error")
            or item["status"] in {
                "insufficient_joint_palette_for_consistency_check",
                "unresolved_joint_nodes",
            }
            for item in bind_items
        ):
            bind_state = "inconclusive"
            inconclusive_reasons.append(
                f"{controller_id}: bind-space consistency could not be fully evaluated"
            )
        elif all(item["status"].startswith("consistent_") for item in bind_items):
            bind_state = "consistent"
        else:
            bind_state = "inconclusive"
            inconclusive_reasons.append(
                f"{controller_id}: bind-space consistency is inconclusive"
            )

        if issues:
            hard_failures.extend(f"{controller_id}:{issue}" for issue in issues)
        controller_results.append({
            "controller_id": controller_id,
            "instance_count": structural["instance_count"],
            "joint_count": structural["joint_count"],
            "vertex_count": structural["vertex_count"],
            "weight_issue_count": structural["weight_issue_count"],
            "bind_consistency": bind_state,
            "issues": issues,
        })

    if hard_failures:
        status = "failed"
    elif inconclusive_reasons:
        status = "inconclusive"
    else:
        status = "passed_consistency_checks"

    return {
        "status": status,
        "ready_for_preview": status == "passed_consistency_checks",
        "absolute_bind_pose_verified": False,
        "absolute_bind_pose_note": (
            "Cross-joint consistency cannot detect a shared absolute offset; "
            "an independently calibrated reference pose is still required."
        ),
        "structural": structure,
        "bind_pose_consistency": bind,
        "controllers": controller_results,
        "hard_failures": hard_failures,
        "inconclusive_reasons": inconclusive_reasons,
    }
