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
- GitHub Actions workflow regenerates official profiles and runs tests against the pinned source.

## Source data

The official skeleton XML is vendored at `vendor/secondlife/avatar_skeleton.xml`,
pinned to Second Life Viewer revision `dafb28b207a4c0f96235a3789f289d5c843025a2`.
See `vendor/secondlife/NOTICE.md` for source and license attribution.

Regenerate profiles with `python scripts/build_skeleton_profiles.py`.

The 110-joint per-mesh limit and four influences per vertex are profile-level
constraints. The 133-joint Bento palette is not a claim that all 133 joints may
be included in one mesh controller.

## Verification

GitHub Actions run for commit `fd258431caea6eb4c4a84a8176f072a830fe46a1`
completed successfully: **10 tests passed**. The latest CI sequence also
checks that checked-in official profiles match a fresh import from the pinned
XML source.
