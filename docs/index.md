# MATRIUN Documentation Hub

MATRIUN is a pure-Python matrix utility library with a CLI demo. Python 3.9+, no runtime dependencies.

## Guides

## Navigation

| Document | Description |
|---|---|
| [Plate71 Renderer Specification](./plate71_renderer_spec.md) | Technical specification for rendering MATRIUN matrices as interactive SVG/HTML visual plates (feature preview). |

## Installation

## Install

```bash
pip install .            # library + CLI
pip install -e ".[dev]"  # editable, with pytest
```

## CLI

```bash
matriun                 # 3x3 demo
matriun demo --size 4   # 4x4 demo
matriun --help
```

## Library example

```python
from matriun import add_matrices, create_identity_matrix, multiply_matrices

identity = create_identity_matrix(2)
data = [[2, 1], [0, 3]]
print(multiply_matrices(identity, data))   # [[2, 1], [0, 3]]
print(add_matrices(data, identity))        # [[3, 1], [0, 4]]
```
