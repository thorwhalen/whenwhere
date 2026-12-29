# About this build

This documentation was built on **2026-12-29 16:49 UTC** from commit 2e5b69d on branch master, for **whenwhere 0.0.6** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.0.6) is behind the latest release on PyPI (0.0.7): `pip install whenwhere` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 2e5b69d7c85c176a1b755fd64de2452d3e8e0f01 |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/thorwhalen/whenwhere  |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | thorwhalen/whenwhere                                                          |
| Run          | 52567595804                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 2e5b69d7c85c176a1b755fd64de2452d3e8e0f01 (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.36  |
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

Latest release: 0.0.7, newer than the documented version (0.0.6).

## Reproduce

```bash
git clone https://github.com/thorwhalen/whenwhere && cd whenwhere
git checkout 2e5b69d7c85c176a1b755fd64de2452d3e8e0f01
pip install "epythet==0.2.36"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
