"""Inspect a Second Life COLLADA avatar against a skeleton profile.

Usage:
    python -m scripts.inspect_collada_avatar avatar.dae templates/skeletons/sl-bento.json
"""
from __future__ import annotations

import argparse
import json

from core.importers.collada_avatar import avatar_validation_report, parse_collada_avatar
from core.skeleton import load_profile


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dae", help="Path to the COLLADA avatar/model")
    parser.add_argument("profile", help="Path to the SL skeleton profile JSON")
    args = parser.parse_args()
    avatar = parse_collada_avatar(args.dae, load_profile(args.profile))
    print(json.dumps(avatar_validation_report(avatar), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
