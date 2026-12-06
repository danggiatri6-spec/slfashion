# Phase 1 — Skeleton Foundation

## Implemented

- Versioned JSON skeleton profile model and parser.
- Distinct data models for animation joints and fitted-mesh collision volumes.
- Importer for Linden Lab `avatar_skeleton.xml`, using Python standard-library XML parsing.
- Retains joint names, aliases, hierarchy, support class, groups, local position/rotation/scale/pivot, and collision-volume transforms.
- Structural validation: duplicate names, unknown parents, cycles, malformed transforms, duplicate collision volumes.
- Weight validation: allowed joint names, finite/non-negative values, influence count, normalized sums, zero-weight vertices, and configurable per-mesh joint limit.
- Synthetic and tiny XML fixtures; no avatar body mesh is redistributed.

## Official source and constraints

The importer targets the official Second Life Viewer file:
`indra/newview/character/avatar_skeleton.xml` from `secondlife/viewer`, pinned for the initial integration to revision `dafb28b207a4c0f96235a3789f289d5c843025a2`. The upstream repository is LGPL-2.1; preserve its license/provenance when distributing derived skeleton data.

The fetched upstream XML declares 133 bones and 26 collision volumes. This is why the 110-joint upload limit must be validated per exported mesh, not against the total skeleton. The importer sets 110 as a configurable profile default based on Linden Lab's Bento guidance; keep this setting versioned and re-check uploader behavior.

References:
- https://github.com/secondlife/viewer/blob/dafb28b207a4c0f96235a3789f289d5c843025a2/indra/newview/character/avatar_skeleton.xml
- https://community.secondlife.com/knowledgebase/english/enhanced-skeleton-project-bento-r773/
- https://wiki.secondlife.com/wiki/Mesh/Rigging_Fitted_Mesh

## Remaining Phase 1 work

1. Generate and check in official Standard/Bento/Fitted Mesh profile JSON from a license-reviewed pinned source.
2. Add DAE skin-controller parsing and mesh-level joint aggregation.
3. Validate LOD vertex count and material constraints against current uploader behavior.
4. Add CI, Windows packaging, and golden fixtures from legally distributable test assets.
