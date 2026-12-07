# COLLADA avatar import acceptance

The importer CLI now combines scene structure, skin-weight diagnostics, joint
resolution and cross-joint bind-consistency checks:

```bash
python -m scripts.inspect_collada_avatar avatar.dae templates/skeletons/sl-bento.json
```

Use `--strict` in release automation to return exit code 2 when any bind check
is inconclusive. A hard acceptance failure returns exit code 1. A successful
consistency result returns exit code 0.

The report distinguishes three outcomes:

- `passed_consistency_checks`: all evaluated controllers pass structural,
  weight and cross-joint consistency checks and can proceed to preview.
- `inconclusive`: no hard failure was found, but at least one bind-space
  consistency check could not be evaluated (for example, a one-joint palette).
- `failed`: a controller has invalid weights, missing/mismatched inverse-bind
  matrices, no active scene instance, or inconsistent bind transforms.

A pass is not an absolute bind-pose certification. If every joint shares the
same incorrect offset, cross-joint comparisons cannot detect it. Absolute
calibration still requires an independently sourced reference pose and a
comparison in a fully resolved coordinate space. This report also does not
claim Second Life Viewer upload compatibility.
