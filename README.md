# SLFashion MVP

A standalone Python desktop prototype for a basic Second Life garment workflow.
It has no Blender runtime dependency and uses the standard-library Tkinter UI.

## Install and run

```bash
python -m pip install -e .
slfashion
```

From a source checkout, you can also run `python -m scripts.slfashion_mvp`.

## MVP workflow

1. **Open Avatar** — load a COLLADA avatar scene as a visual reference and inspect its scene/joint/controller counts.
2. **Import Garment** — load one or more COLLADA mesh files. Meshes are converted to SL Z-up metre coordinates.
3. **3D Preview** — inspect the combined wireframe; drag to orbit and use the mouse wheel to zoom.
4. **Transform** — select a garment mesh and apply per-axis scale and translation.
5. **Export Skinned DAE** — initialize weights using up to four nearest permitted Bento joints, derive inverse bind matrices from the checked-in Bento profile, and export a skinned COLLADA scene.

## MVP limitations

- Preview is an interactive wireframe renderer, not a production shaded renderer.
- Nearest-joint weights are initialization only; garment-specific weight painting and deformation review are still required.
- Transform controls currently provide scale and translation, not arbitrary rotation or sculpting.
- Import targets COLLADA geometry. Unsupported COLLADA constructs fail explicitly.
- Export is a skinned COLLADA scene, not a guarantee of Second Life Viewer upload acceptance. Validate it independently before use.
- Export derives bind matrices from the pinned SL Bento profile; unusual avatar variants may require calibrated matrices.

## Core validation

```bash
python -m pytest
python -m scripts.inspect_collada_avatar avatar.dae templates/skeletons/sl-bento.json
```
