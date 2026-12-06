# External pipeline research for SL-RAG

Research snapshot: 2026-12-06. This document records implementation patterns inspected
for SL-RAG. We are borrowing engineering ideas, not importing third-party source
files wholesale.

## 1. Automatic skinning and garment weight transfer

### 3d-gen-TU

Repository: https://github.com/gustavtk/3d-gen-TU

Relevant files:
- `src/core/rig/rig.ts`
- `src/core/geometry.ts`
- `src/core/rig/skeletons.ts`

Observed techniques:
- A source skeleton is mapped to a target skeleton by explicit source-bone groups.
  Source weights are accumulated onto target bones; unmapped source bones walk
  upward through the hierarchy until a mapped ancestor is found.
- A uniform spatial grid accelerates nearest-body-vertex lookup.
- Garment parts first use known source-vertex references; otherwise weights are
  blended from nearby body vertices with distance-based falloff.
- Proxy vertices can inherit weights from three reference vertices using
  barycentric coefficients.
- Subdivision propagates skin weights by blending the weights of source vertices
  that created each new vertex, followed by top-influence reduction and normalization.
- Bind-pose changes are applied to skinned geometry, not only to joint transforms.

The SL-RAG implementation takes the surface-transfer idea further: project each
garment vertex onto a nearby body triangle, interpolate the three vertex weight
maps barycentrically, reduce to the target profile's influence budget, and
normalize. An optional SciPy KD-tree accelerates candidate-triangle lookup;
the pure-Python fallback is deterministic and dependency-free.

License inspected: MIT for repository source. The repository's MakeHuman input
assets are separately identified as CC0. If any source code is copied in a
future change, retain its copyright and MIT notice. We have not copied source
files into SL-RAG.

## 2. Garment construction and fitting

### OpenSew 2

Repository: https://github.com/MarcelloMorettoni/opensew-2

Relevant files:
- `clothing_design/avatar.py`
- `clothing_design/build.py`
- `clothing_design/patterns.py`
- `clothing_design/sim.py`

Observed techniques:
- Build a body measurement profile from dense surface samples and horizontal
  cross-sections rather than relying only on named joint positions.
- Classify body regions using rig vertex-group weights so arms, hands and head
  do not contaminate torso measurements.
- Represent torso cross-sections as angular sectors, preserving elliptical
  body shape instead of assuming circular sections.
- Wrap flat pattern pieces onto torso sections or limb chains using arc-length
  mappings; seams are then stitched by a cloth simulation.

SL-RAG should reuse the body-profile concept as an optional fitting reference.
It is not a direct dependency because the implementation is Blender-bound.

License inspected: GPL-3.0. No source files have been copied.

### CharacterCreator

Repository: https://github.com/kblood/CharacterCreator

Relevant files:
- `blender/cc_clothing.py`
- `docs/CLOTHING_GUIDE.md`
- `docs/CLOTH_SPEC.md`
- `experiments/cloth/lib/solvers/xpbd.mjs`

Observed techniques:
- Garments are modular parts with slots, layer ordering and body-zone coverage.
- Body regions covered by garments can be hidden to prevent skin pokethrough.
- Garments are skinned to the same rig as the body.
- Cloth simulation uses XPBD and body colliders; cloth data is separated from
  the static garment mesh and skinning data.

SL-RAG should keep garment semantic parts, mesh chunks, skin clusters, body
coverage masks and optional cloth simulation as separate data models.

License inspected: GPL-3.0. No source files have been copied.

## 3. Human base mesh and reusable asset data

### MakeHuman / MPFB

Repositories:
- https://github.com/makehumancommunity/makehuman
- https://github.com/makehumancommunity/mpfb2

Observed techniques:
- Proxy meshes map garment/body parts to a common base body.
- Morph targets and proxy relationships let clothes follow body-shape changes.
- Rig and weight data are asset data and can be separated from application code.

The MakeHuman project's licensing documentation distinguishes AGPL application
source from CC0 bundled character assets. Treat code and data as separate inputs;
verify each downloaded community asset independently.

## 4. SL-RAG architecture decisions derived from the research

1. Use triangle-surface barycentric transfer as the default garment weight
   transfer method; nearest-vertex blending is a fallback, not the preferred
   accuracy path.
2. Preserve explicit source-to-target bone maps and ancestor fallback for
   skeleton retargeting.
3. Carry skin weights through subdivision by blending the exact source vertices
   that generated each new vertex.
4. Keep body fitting measurements, garment semantic zones, mesh chunks,
   skin-cluster palettes, coverage masks and cloth simulation independent.
5. Add deformation tests: neutral pose, arms raised, shoulder spread, hip bend,
   knee bend and seated pose. Validate garment-to-body clearance and weight
   continuity around seams.
6. Do not make Blender a runtime dependency. Blender-specific workflows may
   inform algorithms, but SL-RAG's geometry core remains standalone Python/C++.

## Source and license note

Non-commercial intent does not itself waive upstream license conditions. SL-RAG
may inspect and learn from all projects, but source reuse still needs per-file
license review. This research pass has not copied code from GPL/AGPL projects.
