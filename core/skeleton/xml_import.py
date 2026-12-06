"""Importer for Linden Lab's avatar_skeleton.xml (stdlib only).

Animation joints and nested fitted-mesh collision volumes remain separate.
Collision volumes are metadata for fitted-mesh shape adaptation, never skin
influences in the ordinary animation-joint palette.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from .models import Bone, CollisionVolume, SkeletonProfile


def _vec(value: str | None):
    return tuple(float(part) for part in value.split()) if value else None


def import_avatar_skeleton_xml(path: str | Path, *, profile_id: str, version: str,
                               profile_kind: str = "bento", source: str | None = None,
                               source_license: str | None = "LGPL-2.1",
                               include_extended: bool | None = None,
                               include_collision_volumes: bool | None = None) -> SkeletonProfile:
    if profile_kind not in {"standard", "bento", "fitted_mesh"}:
        raise ValueError(f"Unsupported profile_kind: {profile_kind}")
    if include_extended is None:
        include_extended = profile_kind != "standard"
    if include_collision_volumes is None:
        include_collision_volumes = profile_kind == "fitted_mesh"

    root = ET.parse(path).getroot()
    if root.tag.rsplit("}", 1)[-1] != "linden_skeleton":
        raise ValueError("Expected <linden_skeleton> root element")

    all_bones: list[Bone] = []
    all_collisions: list[CollisionVolume] = []

    def visit_bone(element: ET.Element, parent: str | None):
        name = element.attrib["name"]
        support = element.attrib.get("support", "base")
        all_bones.append(Bone(
            name=name, parent=parent, role="animation",
            aliases=tuple(element.attrib.get("aliases", "").split()),
            position=_vec(element.attrib.get("pos")), rotation=_vec(element.attrib.get("rot")),
            scale=_vec(element.attrib.get("scale")), pivot=_vec(element.attrib.get("pivot")),
            support=support, group=element.attrib.get("group"),
        ))
        for child in element:
            tag = child.tag.rsplit("}", 1)[-1]
            if tag == "collision_volume":
                attrs = child.attrib
                all_collisions.append(CollisionVolume(
                    name=attrs["name"], parent_bone=name, position=_vec(attrs.get("pos")),
                    rotation=_vec(attrs.get("rot")), scale=_vec(attrs.get("scale")),
                    end=_vec(attrs.get("end")), group=attrs.get("group"),
                    support=attrs.get("support", support),
                ))
            elif tag == "bone":
                visit_bone(child, name)

    for child in root:
        if child.tag.rsplit("}", 1)[-1] == "bone":
            visit_bone(child, None)

    selected_bones = [b for b in all_bones if include_extended or b.support != "extended"]
    selected_names = {b.name for b in selected_bones}
    selected_bones = [b for b in selected_bones if b.parent is None or b.parent in selected_names]
    selected_names = {b.name for b in selected_bones}

    selected_collisions = [
        v for v in all_collisions
        if include_collision_volumes and v.parent_bone in selected_names
        and (include_extended or v.support != "extended")
    ]

    return SkeletonProfile(
        profile_id=profile_id, version=version, label=f"Imported SL skeleton ({profile_kind})",
        bones=tuple(selected_bones), profile_kind=profile_kind,
        max_bones_per_mesh=110, max_influences_per_vertex=4,
        # Only animation joints may receive skin weights. Collision volumes
        # remain separate Fitted Mesh metadata.
        allowed_bones=frozenset(selected_names),
        collision_volumes=tuple(selected_collisions),
        source=source, source_license=source_license,
    )
