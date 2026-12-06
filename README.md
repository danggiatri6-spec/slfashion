# SL-RAG

Standalone **SL Rig-Aware Garment Generator** for creating, segmenting, rigging, validating, and exporting Second Life garments.

## Phase 1: Skeleton Foundation

The initial foundation is a Python 3.10+ library with no Blender dependency and no third-party runtime dependency. It provides versioned skeleton profile models, structural validation, and vertex-weight validation.

### Development

```bash
python -m pip install -e ".[dev]"
python -m pytest
```

The synthetic fixture under `examples/fixtures` is test data only. It is not an official Second Life avatar skeleton. Production SL Standard/Bento/Fitted Mesh profiles will be added only after source provenance and licensing are verified.

See [Phase 1 status](docs/PHASE1_STATUS.md).
