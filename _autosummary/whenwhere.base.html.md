# whenwhere.base

The one record every check returns: a [`Finding`](#whenwhere.base.Finding).

A check never answers with a bare `bool`. It says what it checked, on what, whether the
constraint is `met`, `violated` or `unknown` (could not tell: missing data, an
unparsable value), how bad a violation is, the evidence it used, and a `margin`: how far
inside (positive) or outside (negative) the constraint the value sits, in the check’s unit.
The margin is what lets a caller rank findings and tune thresholds instead of arguing with a
yes/no.

```pycon
>>> f = Finding("within-trip", "item 3", VIOLATED, margin=-2, unit="days",
...             message="2 days after the trip ends")
>>> f.ok, f.to_dict()["outcome"]
(False, 'violated')
```

### Functions

| [`problems`](#whenwhere.base.problems)(findings, \*[, include_unknown])   | The findings worth showing a person: violations, and optionally the unknowns.   |
|----------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------|

### Classes

| [`Finding`](#whenwhere.base.Finding)(check, subject, outcome[, severity, ...])   | The result of one check on one subject (an item, a day, a leg).   |
|------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------|

### *class* whenwhere.base.Finding(check, subject, outcome, severity='error', message='', margin=None, unit='', evidence=dict())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

The result of one check on one subject (an item, a day, a leg).

#### *property* ok *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

True unless the constraint is violated (`unknown` is not a failure).

#### to_dict()

A JSON-ready dict.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)]

### whenwhere.base.problems(findings, `*`, include_unknown=False)

The findings worth showing a person: violations, and optionally the unknowns.

```pycon
>>> fs = [Finding("a", "x", MET), Finding("b", "x", VIOLATED), Finding("c", "x", UNKNOWN)]
>>> [f.check for f in problems(fs)], [f.check for f in problems(fs, include_unknown=True)]
(['b'], ['b', 'c'])
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](#whenwhere.base.Finding)]
