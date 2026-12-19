# About this build

This documentation was built on **2026-12-19 11:52 UTC** from commit 23f947e on branch master, for **whenwhere 0.0.1** (from pyproject.toml).

#### NOTE
Nothing suggests a mismatch: the tree was clean at the commit above, and the documented version is the one on PyPI.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 23f947ea149a6f2d9183294ede6d8e50e5e5c45d |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/thorwhalen/whenwhere  |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | thorwhalen/whenwhere                                                          |
| Run          | 50483793197                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 23f947ea149a6f2d9183294ede6d8e50e5e5c45d (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.26  |
| Sphinx   | 9.1.1   |
| docutils | 0.22.4  |
| Python   | 3.12.16 |

## Configuration as resolved

|               |                                         |
|---------------|-----------------------------------------|
| theme         | auto (Sphinx theme pydata_sphinx_theme) |
| accent        | #684192                                 |
| api_generator | autosummary                             |
| ignore        | tests/, scrap/, examples/               |
| agent_outputs | true                                    |
| aggregates    | md                                      |
| ai_artifacts  | true                                    |

## Package on PyPI

whenwhere is not on PyPI.

## Reproduce

```bash
git clone https://github.com/thorwhalen/whenwhere && cd whenwhere
git checkout 23f947ea149a6f2d9183294ede6d8e50e5e5c45d
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
