# Built-in Linden Avatar Resources

## What is bundled

SLFashion now includes the native Second Life Viewer LLM base meshes for:
- Head: 1,132 vertices / 1,844 triangles
- Upper body: 2,211 vertices / 3,688 triangles
- Lower body: 977 vertices / 1,654 triangles

The assets are pinned to viewer revision
`dafb28b207a4c0f96235a3789f289d5c843025a2`. Source files are kept under
`templates/avatars`; the matching `avatar_lad.xml` is included for future
shape-slider support. The skeleton XML is kept under `vendor/secondlife`.

## Male and female base shapes

The Viewer uses shared base mesh files and applies shape morph targets. The
current bundled presets therefore use the actual native base meshes:
- Female: base mesh with no male-specific morphs.
- Male: applies `Male_Head`, `Male_Torso`, `Male_Legs`, and
  `Male_Package` morph targets where present.

This is a useful default fitting reference, but it is not a complete recreation
of the Viewer appearance engine. In particular, it does not yet evaluate all
shape parameters, sex-driven skeleton scaling, volume morphs, wearable masks,
or user-specific shape slider values.

## Runtime

`core.avatars.llm` parses the Viewer LLM binary format directly, extracting
base positions, normals, UV coordinates, triangle indices and sparse morph
deltas. It does not require Blender or an external mesh importer. The desktop
app loads these resources at startup and exposes a Female/Male selector.

## Licensing and provenance

The source revision, file list and license are recorded in
`vendor/secondlife/NOTICE.md`. The upstream Viewer repository's LGPL-2.1
license is included as `vendor/secondlife/LICENSE`. Preserve the notices and
license when redistributing the sourced assets.
