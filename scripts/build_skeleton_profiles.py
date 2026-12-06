"""Regenerate checked-in SL skeleton profiles from the pinned viewer XML."""
from __future__ import annotations
import json
from pathlib import Path
from core.skeleton import import_avatar_skeleton_xml, validate_profile
ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "vendor" / "secondlife" / "avatar_skeleton.xml"
OUTPUT = ROOT / "templates" / "skeletons"
REVISION = "dafb28b207a4c0f96235a3789f289d5c843025a2"
SOURCE_URL = "https://github.com/secondlife/viewer/blob/dafb28b207a4c0f96235a3789f289d5c843025a2/indra/newview/character/avatar_skeleton.xml"
def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for profile_id, kind in (("sl-standard", "standard"), ("sl-bento", "bento"), ("sl-fitted-mesh", "fitted_mesh")):
        profile = import_avatar_skeleton_xml(SOURCE, profile_id=profile_id, version=REVISION[:12], profile_kind=kind, source=SOURCE_URL, source_license="LGPL-2.1")
        errors = validate_profile(profile)
        if errors:
            raise SystemExit(f"{profile_id}: " + "; ".join(errors))
        path = OUTPUT / f"{profile_id}.json"
        path.write_text(json.dumps(profile.to_dict(), indent=2, ensure_ascii=False) + "\\n", encoding="utf-8")
        print(f"{path.relative_to(ROOT)}: {len(profile.bones)} nodes, {len(profile.allowed_bones)} skin joints, {len(profile.collision_volumes)} collision volumes")
if __name__ == "__main__":
    main()
