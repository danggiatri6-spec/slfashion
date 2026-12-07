# COLLADA avatar fixture research

## Candidate: Second-Life-Skeleton / deform-bones DAE

The Second Life Wiki's Project Bento resource page links to the public
[LittleBitwise/Second-Life-Skeleton repository](https://github.com/LittleBitwise/Second-Life-Skeleton)
as its modern female COLLADA model. The repository README says the DAE is
intended for Blender 4.5's `sl+open sim rigged` export preset, with global
orientation applied using Forward `-X` and Up `Z`.

Candidate file:
- `default-blender-deform-bones.dae`
- Source: https://github.com/LittleBitwise/Second-Life-Skeleton/blob/main/default-blender-deform-bones.dae
- Observed Git blob SHA: `d788842cb360613dfb541cc587697b82efbd8c26`
- Observed size: 1,175,378 bytes
- COLLADA asset: `Z_UP`, unit `1 meter`
- 8 geometries and 8 skin controllers (skirt, eyes, lower/upper body, eyelash,
  head, hair)
- 142 scene nodes; node transforms are serialized as matrices
- All eight controller instances reference `#SL_Reference_Model_mPelvis`
  as their skeleton root
- The file contains no `instance_node` elements

This is a substantially better integration target than a generic robot fixture:
it exercises multiple real avatar body regions, partial joint sets, Bento-era
joint names, scene transforms, and multiple controller instances.

## Licensing and fixture policy

The upstream repository tree currently has no `LICENSE` file. Do not copy the
1.1 MB DAE into this repository or redistribute it as a checked-in test fixture
until its license/redistribution permission is established. Keep this source
reference and observed blob SHA so a developer can obtain and inspect the exact
candidate independently.

## Importer compatibility notes

- The current importer supports the file's matrix-only scene transform style.
- The current importer validates each controller's skeleton root and resolves
  each weighted joint against the active visual scene.
- `instance_node` is now rejected explicitly rather than silently ignored;
  this candidate does not use it.
- A real integration test still needs to run the importer against the DAE with
  the matching checked-in Second Life skeleton profile and verify all eight
  controllers, geometry links, joint mappings, bind-pose invariance, and
  exported round-trip behavior.
- Passing unit tests against synthetic COLLADA files is not equivalent to
  passing this real-avatar integration test or a Second Life Viewer upload.

## Upstream references

- Second Life Wiki, Project Bento resources:
  https://wiki.secondlife.com/wiki/Project_Bento_Resources_and_Information
- Upstream repository and README:
  https://github.com/LittleBitwise/Second-Life-Skeleton
- Candidate DAE:
  https://github.com/LittleBitwise/Second-Life-Skeleton/blob/main/default-blender-deform-bones.dae


## Bind-pose consistency inspection

The avatar inspector now emits a separate `bind_pose_consistency` section. It
compares each controller's joint-world × inverse-bind products across its joint
palette and measures the resulting per-vertex influence disagreement. It
reports both world-space and skeleton-root-relative interpretations because
COLLADA 1.4.1 permits both; the controller instance transform is retained in
the report for downstream scene composition.

This is a consistency diagnostic, not proof of the original authoring bind
pose: if every inverse-bind matrix shares the same erroneous common transform,
cross-joint consistency alone cannot detect that absolute offset. A palette
with fewer than two joints is therefore reported as insufficient rather than
being declared valid. The external candidate DAE remains unvendored because
its repository does not currently provide a clear redistribution license.

Run:

```bash
python -m scripts.inspect_collada_avatar avatar.dae templates/skeletons/sl-bento.json
```
