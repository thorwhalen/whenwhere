# whenwhere.completeness

### whenwhere.completeness(findings)

The share of items whose date was read rather than proposed (1.0 with no items).

```pycon
>>> completeness([Finding("date-complete", "a", "met"), Finding("date-complete", "b", "unknown")])
0.5
```

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)
