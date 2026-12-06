"""Importer for Linden Lab's avatar_skeleton.xml (stdlib only).

The XML contains animation joints and nested collision_volume elements. They are
parsed into separate collections; collision volumes are not inserted into the
animation joint hierarchy.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from .models import Bone, CollisionVolume, SkeletonProfile


def _vec(value: str | None):
    return tuple(float(part) for part in value.split()) if value else None


def import_avatar_skeleton_xml(path: str | Path, *, profile_id: str, version: str,
                               profile_kind: str = "bento", source: str | None = None,
                               source_license: str | None = "LGPL-2.1") -> SkeletonProfile:
    root = ET.parse(path).getroot()
    if root.tag != "linden_skeleton":
        raise ValueError("Expected <linden_skeleton> root element")

    bones: list[Bone] = []
    collisions: list[CollisionVolume] = []

    def visit_bone(element: ET.Element, parent: str | None):
        name = element.attrib["name"]
        support = element.attrib.get("support", "base")
        bones.append(Bone(
            name=name, parent=parent, role="animation",
            aliases=tuple(element.attrib.get("aliases", "").split()),
            position=_vec(element.attrib.get("pos")), rotation=_vec(element.attrib.get("rot")),
            scale=_vec(element.attrib.get("scale")), pivot=_vec(element.attrib.get("pivot")),
            support=support, group=element.attrib.get("group"),
        ))
        for child in element:
            if child.tag == "collision_volume":
                attrs = child.attrib
                collisions.append(CollisionVolume(
                    name=attrs["name"], parent_bone=name, position=_vec(attrs.get("pos")),
                    rotation=_vec(attrs.get("rot")), scale=_vec(attrs.get("scale")),
                    end=_vec(attrs.get("end")), group=attrs.get("group"),
                    support=attrs.get("support", support),
                ))
            elif child.tag == "bone":
                visit_bone(child, name)

    for child in root.findall("bone"):
        visit_bone(child, None)

    names = {bone.name for bone in bones}
    collision_names = {volume.name for volume in collisions}
    allowed = frozenset(names | collision_names)
    return SkeletonProfile(
        profile_id=profile_id, version=version, label=f"Imported SL skeleton ({profile_kind})",
        bones=tuple(bones), profile_kind=profile_kind,
        max_bones_per_mesh=110, max_influences_per_vertex=4,
        allowed_bones=allowed, collision_volumes=tuple(collisions),
        source=source, source_license=source_license,
    )
