# Phase 1 — Skeleton Foundation

## Implemented in this branch

- Versioned, JSON-backed skeleton profile model.
- Explicit separation of animation, collision, and helper bone roles.
- Parent hierarchy, duplicate-name, cycle, bind-matrix, and joint-position validation.
- Per-vertex weight validation: permitted bone names, finite/non-negative weights, influence count, normalized sums, zero-weight vertices.
- Optional per-mesh bone-count limit is profile data, not a hard-coded global assumption.
- Synthetic fixtures only; no third-party avatar/body mesh is redistributed.

## Important accuracy boundary

The checked-in fixture is intentionally synthetic and is **not** presented as an official Second Life skeleton. Official SL Standard/Bento joint definitions, fitted-mesh collision volumes, bind transforms, and upload limits must be imported from a pinned, license-reviewed source before a profile is marked production-ready. In particular, the often-quoted 110-bone and 65,536-vertex limits are not hard-coded here; their exact scope must be verified against current viewer/uploader behavior and authoritative documentation.

## Next Phase 1 tasks

1. Pin authoritative Second Life viewer skeleton source revision and record file-level provenance/license.
2. Add importers for the source skeleton XML and Bento extensions.
3. Add official Standard/Bento/Fitted Mesh profiles generated from that pinned source.
4. Add mesh-level influence aggregation and format/export validation.
5. Add CI and Windows package smoke tests.
