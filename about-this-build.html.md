# About this build

This documentation was built on **2026-12-19 12:08 UTC** from commit a27bcbb on branch master, for **whenwhere 0.0.3** (from pyproject.toml).

#### NOTE
Nothing suggests a mismatch: the tree was clean at the commit above, and the documented version is the one on PyPI.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | a27bcbbc88e8075a2427914cfa526bf0615507a6 |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/thorwhalen/whenwhere  |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | thorwhalen/whenwhere                                                          |
| Run          | 50485331646                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | a27bcbbc88e8075a2427914cfa526bf0615507a6 (in the history of the built commit) |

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

Latest release: 0.0.3, the same as the documented version.

## Reproduce

```bash
git clone https://github.com/thorwhalen/whenwhere && cd whenwhere
git checkout a27bcbbc88e8075a2427914cfa526bf0615507a6
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
