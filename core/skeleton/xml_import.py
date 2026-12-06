"""Importer for Linden Lab's avatar_skeleton.xml (stdlib only)."""
from __future__ import annotations
from pathlib import Path
from core.xml_safe import parse_xml_file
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
    root = parse_xml_file(path)
    if root.tag.rsplit("}", 1)[-1] != "linden_skeleton":
        raise ValueError("Expected <linden_skeleton> root element")
    all_bones, all_collisions = [], []
    def visit_bone(element, parent):
        name = element.attrib["name"]
        support = element.attrib.get("support", "base")
        role = "animation" if include_extended or support != "extended" else "helper"
        all_bones.append(Bone(name=name, parent=parent, role=role,
            aliases=tuple(element.attrib.get("aliases", "").split()),
            position=_vec(element.attrib.get("pos")), rotation=_vec(element.attrib.get("rot")),
            scale=_vec(element.attrib.get("scale")), pivot=_vec(element.attrib.get("pivot")),
            support=support, group=element.attrib.get("group")))
        for child in element:
            tag = child.tag.rsplit("}", 1)[-1]
            if tag == "collision_volume":
                a = child.attrib
                all_collisions.append(CollisionVolume(name=a["name"], parent_bone=name,
                    position=_vec(a.get("pos")), rotation=_vec(a.get("rot")), scale=_vec(a.get("scale")),
                    end=_vec(a.get("end")), group=a.get("group"), support=a.get("support", support)))
            elif tag == "bone":
                visit_bone(child, name)
    for child in root:
        if child.tag.rsplit("}", 1)[-1] == "bone":
            visit_bone(child, None)
    names = {b.name for b in all_bones}
    collisions = [v for v in all_collisions if include_collision_volumes and v.parent_bone in names
                  and (include_extended or v.support != "extended")]
    allowed = frozenset(b.name for b in all_bones if b.role == "animation")
    return SkeletonProfile(profile_id=profile_id, version=version,
        label=f"Imported SL skeleton ({profile_kind})", bones=tuple(all_bones),
        profile_kind=profile_kind, max_bones_per_mesh=110, max_influences_per_vertex=4,
        allowed_bones=allowed, collision_volumes=tuple(collisions),
        source=source, source_license=source_license)
