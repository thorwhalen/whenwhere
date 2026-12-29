# whenwhere.words

Month and weekday names in several languages, as numbers.

[`month_number()`](#whenwhere.words.month_number) and [`weekday_number()`](#whenwhere.words.weekday_number) read full names and the usual abbreviations
(with or without a final dot) in English, German, French, Italian, Spanish and Portuguese,
ignoring case and accents. A word that means two different things across the supported
languages is not guessed: it returns `None` (see [`ambiguous_words()`](#whenwhere.words.ambiguous_words)). One that is a
month in some languages and a weekday in others (“mar”: March, or the short form of mardi,
martedì, martes) is in both tables, and only the words around it settle which it is
([`MONTH_OR_WEEKDAY`](#whenwhere.words.MONTH_OR_WEEKDAY)).

```pycon
>>> month_number("März"), month_number("août"), month_number("Sept."), month_number("dic")
(3, 8, 9, 12)
>>> weekday_number("Donnerstag"), weekday_number("mercredi"), weekday_number("sáb.")
(3, 2, 5)
>>> month_number("Marigold") is None
True
```

### Module Attributes

| [`MONTHS`](#whenwhere.words.MONTHS)           | full name, then abbreviations.                                               |
|-------------------------------------------------------------------|------------------------------------------------------------------------------|
| [`WEEKDAYS`](#whenwhere.words.WEEKDAYS)         | too many are ordinary words ("do", "so", "mi").                              |
| [`MONTH_OR_WEEKDAY`](#whenwhere.words.MONTH_OR_WEEKDAY) | Normalized words that name a month in one language and a weekday in another. |

### Functions

| [`ambiguous_words`](#whenwhere.words.ambiguous_words)()                     | Words that mean different months, or different weekdays, across the languages.    |
|----------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------|
| [`month_number`](#whenwhere.words.month_number)(word, \*[, languages])   | The month (1-12) a name or abbreviation means, or None when unknown or ambiguous. |
| [`month_words`](#whenwhere.words.month_words)()                         | Every normalized month word, longest first (for building a regex).                |
| [`normalize`](#whenwhere.words.normalize)(word)                       | Lowercase, accents stripped, a final dot dropped: the key names are looked up by. |
| [`weekday_number`](#whenwhere.words.weekday_number)(word, \*[, languages]) | The weekday (0 = Monday) a name or abbreviation means, or None.                   |
| [`weekday_words`](#whenwhere.words.weekday_words)()                       | Every normalized weekday word, longest first.                                     |

### whenwhere.words.MONTHS *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), ...], ...]]* *= {'de': (('januar', 'jan', 'jänner', 'jän'), ('februar', 'feb'), ('märz', 'mär', 'mrz'), ('april', 'apr'), ('mai',), ('juni', 'jun'), ('juli', 'jul'), ('august', 'aug'), ('september', 'sep', 'sept'), ('oktober', 'okt'), ('november', 'nov'), ('dezember', 'dez')), 'en': (('january', 'jan'), ('february', 'feb'), ('march', 'mar'), ('april', 'apr'), ('may',), ('june', 'jun'), ('july', 'jul'), ('august', 'aug'), ('september', 'sep', 'sept'), ('october', 'oct'), ('november', 'nov'), ('december', 'dec')), 'es': (('enero', 'ene'), ('febrero', 'feb'), ('marzo', 'mar'), ('abril', 'abr'), ('mayo', 'may'), ('junio', 'jun'), ('julio', 'jul'), ('agosto', 'ago'), ('septiembre', 'setiembre', 'sep', 'sept'), ('octubre', 'oct'), ('noviembre', 'nov'), ('diciembre', 'dic')), 'fr': (('janvier', 'janv'), ('février', 'févr', 'fév'), ('mars',), ('avril', 'avr'), ('mai',), ('juin',), ('juillet', 'juil'), ('août',), ('septembre', 'sept'), ('octobre', 'oct'), ('novembre', 'nov'), ('décembre', 'déc')), 'it': (('gennaio', 'gen'), ('febbraio', 'feb'), ('marzo', 'mar'), ('aprile', 'apr'), ('maggio', 'mag'), ('giugno', 'giu'), ('luglio', 'lug'), ('agosto', 'ago'), ('settembre', 'set'), ('ottobre', 'ott'), ('novembre', 'nov'), ('dicembre', 'dic')), 'pt': (('janeiro', 'jan'), ('fevereiro', 'fev'), ('março', 'mar'), ('abril', 'abr'), ('maio', 'mai'), ('junho', 'jun'), ('julho', 'jul'), ('agosto', 'ago'), ('setembro', 'set'), ('outubro', 'out'), ('novembro', 'nov'), ('dezembro', 'dez'))}*

full name, then abbreviations.

* **Type:**
  Month names per language, January first. Each entry

### whenwhere.words.MONTH_OR_WEEKDAY *= frozenset({'mar'})*

Normalized words that name a month in one language and a weekday in another.

### whenwhere.words.WEEKDAYS *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), ...], ...]]* *= {'de': (('montag',), ('dienstag',), ('mittwoch',), ('donnerstag',), ('freitag',), ('samstag', 'sonnabend'), ('sonntag',)), 'en': (('monday', 'mon'), ('tuesday', 'tue', 'tues'), ('wednesday', 'wed'), ('thursday', 'thu', 'thur', 'thurs'), ('friday', 'fri'), ('saturday', 'sat'), ('sunday', 'sun')), 'es': (('lunes', 'lun'), ('martes', 'mar'), ('miércoles', 'mié'), ('jueves', 'jue'), ('viernes', 'vie'), ('sábado', 'sáb'), ('domingo', 'dom')), 'fr': (('lundi', 'lun'), ('mardi', 'mar'), ('mercredi', 'mer'), ('jeudi', 'jeu'), ('vendredi', 'ven'), ('samedi', 'sam'), ('dimanche', 'dim')), 'it': (('lunedì', 'lun'), ('martedì', 'mar'), ('mercoledì', 'mer'), ('giovedì', 'gio'), ('venerdì', 'ven'), ('sabato', 'sab'), ('domenica', 'dom')), 'pt': (('segunda-feira', 'segunda', 'seg'), ('terça-feira', 'terça', 'ter'), ('quarta-feira', 'quarta', 'qua'), ('quinta-feira', 'quinta', 'qui'), ('sexta-feira', 'sexta', 'sex'), ('sábado', 'sáb'), ('domingo', 'dom'))}*

too
many are ordinary words (“do”, “so”, “mi”).

* **Type:**
  Weekday names per language, Monday first. Two-letter abbreviations are left out

### whenwhere.words.ambiguous_words()

Words that mean different months, or different weekdays, across the languages.

```pycon
>>> ambiguous_words()["months"] == set()
True
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`set`](https://docs.python.org/3/builtins/stdtypes.html#set)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]]

### whenwhere.words.month_number(word, `*`, languages=None)

The month (1-12) a name or abbreviation means, or None when unknown or ambiguous.

```pycon
>>> month_number("ottobre"), month_number("Dez."), month_number("mayo")
(10, 12, 5)
```

* **Return type:**
  [`int`](https://docs.python.org/3/builtins/functions.html#int) | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### whenwhere.words.month_words()

Every normalized month word, longest first (for building a regex).

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### whenwhere.words.normalize(word)

Lowercase, accents stripped, a final dot dropped: the key names are looked up by.

```pycon
>>> normalize(" Févr. "), normalize("MÄRZ")
('fevr', 'marz')
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### whenwhere.words.weekday_number(word, `*`, languages=None)

The weekday (0 = Monday) a name or abbreviation means, or None.

```pycon
>>> weekday_number("Tues"), weekday_number("domingo"), weekday_number("quinta-feira")
(1, 6, 3)
```

* **Return type:**
  [`int`](https://docs.python.org/3/builtins/functions.html#int) | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### whenwhere.words.weekday_words()

Every normalized weekday word, longest first.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]
