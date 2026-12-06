# SL-RAG Phase 1 status

## Implemented

- Versioned skeleton profile models and JSON loading.
- Structural profile validation, including parent cycles and collision-volume separation.
- Linden Lab avatar skeleton XML importer (Python standard library only).
- Standard, Bento, and Fitted Mesh profile generation from a pinned upstream source.
- COLLADA skin-controller parser with declared joint-palette checks and offset-aware vertex-weight decoding.
- GitHub Actions pytest workflow.

## Source data

The official skeleton XML is vendored at `vendor/secondlife/avatar_skeleton.xml`,
pinned to Second Life Viewer revision `dafb28b207a4c0f96235a3789f289d5c843025a2`. See
`vendor/secondlife/NOTICE.md` for source and license attribution.

Regenerate profiles with `python scripts/build_skeleton_profiles.py`.

Generated profiles still require upload-time validation against the exact
Second Life viewer/uploader version.

## Verification status

Tests cover profile validation, XML import, weight validation, and COLLADA
controller parsing. The test suite has not yet been observed running in
GitHub Actions; do not treat it as passed until a workflow run succeeds.
