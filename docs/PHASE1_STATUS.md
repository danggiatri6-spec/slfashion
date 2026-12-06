# SL-RAG Phase 1 status

## Implemented

- Versioned skeleton profile models and JSON loading.
- Structural profile validation, including parent cycles, collision-volume name conflicts, and vector/matrix dimensions.
- Linden Lab avatar skeleton XML importer (Python standard library only).
- Official Standard, Bento, and Fitted Mesh profiles generated from a pinned upstream source.
- Standard profile retains all 133 structural nodes; 107 extended nodes are helpers and only 26 base joints are weight-eligible.
- Bento profile exposes all 133 joints as weight-eligible.
- Fitted Mesh profile exposes 133 animation joints and 26 separate collision volumes; collision volumes cannot receive skin weights.
- COLLADA skin-controller parser with declared joint-palette checks and offset-aware vertex-weight decoding.
- COLLADA geometry reader that obtains per-LOD vertex counts from POSITION accessors and enforces the configured vertex ceiling.
- GitHub Actions regenerates official profiles and runs the full test suite.

## Source data

The official skeleton XML is vendored at `vendor/secondlife/avatar_skeleton.xml`,
pinned to Second Life Viewer revision `dafb28b207a4c0f96235a3789f289d5c843025a2`.
See `vendor/secondlife/NOTICE.md` for source and license attribution.

Regenerate profiles with `python scripts/build_skeleton_profiles.py`.

The 110-joint per-mesh limit, four influences per vertex, and 65,536-vertex
per-LOD ceiling are profile/validation constraints. A 133-joint Bento palette
does not mean all 133 joints may be included in one mesh controller.

## Verification

GitHub Actions passed on commit `9b06678306279823931e95da2d0a6dd55620b11f`:
profile regeneration succeeded and **13 tests passed**.
