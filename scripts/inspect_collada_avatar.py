"""Inspect and run acceptance checks on a COLLADA avatar.

Usage:
    python -m scripts.inspect_collada_avatar avatar.dae templates/skeletons/sl-bento.json
"""
from __future__ import annotations

import argparse
import json

from core.importers.collada_acceptance import validate_collada_avatar_import
from core.importers.collada_avatar import parse_collada_avatar
from core.skeleton import load_profile


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dae", help="Path to the COLLADA avatar/model")
    parser.add_argument("profile", help="Path to the SL skeleton profile JSON")
    parser.add_argument("--bind-tolerance", type=float, default=1e-4,
                        help="Maximum bind consistency residual in source units (default: 1e-4)")
    parser.add_argument(
        "--strict", action="store_true",
        help="Return exit code 2 when checks are inconclusive (for CI/release gates)",
    )
    args = parser.parse_args()
    avatar = parse_collada_avatar(args.dae, load_profile(args.profile))
    report = validate_collada_avatar_import(avatar, bind_tolerance=args.bind_tolerance)
    print(json.dumps(report, indent=2, sort_keys=True))
    if report["status"] == "failed":
        return 1
    if args.strict and report["status"] == "inconclusive":
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
