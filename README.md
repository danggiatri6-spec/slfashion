# SLFashion

A standalone AI-first Second Life garment studio prototype. It has no Blender
runtime dependency and uses the standard-library Tkinter UI.

## Install and run

```bash
python -m pip install -e .
slfashion
```

From a source checkout, you can also run `python -m scripts.slfashion_mvp`.

## MVP workflow

1. **Built-in Avatar** — the app loads native Linden Lab head, upper-body and
   lower-body meshes at startup. Choose Female or Male; the male preset applies
   the viewer's built-in male shape morph targets. No avatar import is required.
2. **Import Garment** — load one or more COLLADA mesh files. Meshes are converted
   to SL Z-up metre coordinates.
3. **3D Preview** — inspect the avatar and garment together; drag to orbit and
   use the mouse wheel to zoom.
4. **Transform** — select a garment mesh and apply per-axis scale and translation.
5. **Export Skinned DAE** — initialize weights using up to four nearest permitted
   Bento joints, derive inverse bind matrices from the checked-in Bento profile,
   and export a skinned COLLADA scene.

## Built-in avatar assets

The bundled native Linden avatar mesh assets are pinned to Second Life Viewer
revision `dafb28b207a4c0f96235a3789f289d5c843025a2`. They include head, upper
body and lower body LLM meshes, plus the avatar definition XML. The original
viewer skeleton XML and the upstream LGPL-2.1 license are retained in
`vendor/secondlife`. See [the asset notice](vendor/secondlife/NOTICE.md) and
[the avatar implementation notes](docs/BUILTIN_AVATARS.md).

The current male/female selector provides default base-shape presets, not the
full Second Life appearance slider/morph system. Body shape sliders, collision
volume display, morph preview controls and calibrated joint-shape deformation
remain future work.

## MVP limitations

- Preview is an interactive wireframe renderer, not a production shaded renderer.
- Nearest-joint weights are initialization only; garment-specific weight painting
  and deformation review are still required.
- Transform controls currently provide scale and translation, not arbitrary
  rotation or sculpting.
- Import currently targets COLLADA geometry. Unsupported constructs fail explicitly.
- Export is a skinned COLLADA scene, not a guarantee of Second Life Viewer upload
  acceptance. Validate it independently before use.
- Export derives bind matrices from the pinned SL Bento profile; unusual avatar
  variants may require calibrated matrices.

## Core validation

```bash
python -m pytest
python -m scripts.inspect_collada_avatar avatar.dae templates/skeletons/sl-bento.json
```
