# About this build

This documentation was built on **2026-12-29 17:54 UTC** from commit 69ce68b on branch master, for **whenwhere 0.0.9** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.0.9) is behind the latest release on PyPI (0.0.10): `pip install whenwhere` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 69ce68b705d05596ca5df8b5157efd96088665bf |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/thorwhalen/whenwhere  |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | thorwhalen/whenwhere                                                          |
| Run          | 52579410061                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 69ce68b705d05596ca5df8b5157efd96088665bf (in the history of the built commit) |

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

Latest release: 0.0.10, newer than the documented version (0.0.9).

## Reproduce

```bash
git clone https://github.com/thorwhalen/whenwhere && cd whenwhere
git checkout 69ce68b705d05596ca5df8b5157efd96088665bf
pip install "epythet==0.2.36"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
