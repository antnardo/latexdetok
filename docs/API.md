# The latexdetok API

A reference for everything the package makes public: every module declares its
names in `__all__`, and `latexdetok` re-exports those one usually needs. The
recipes are in [EXAMPLES.md](EXAMPLES.md); the why of the choices, in the module
docstrings.

The few examples on this page run like those of `EXAMPLES.md`
(`tests/test_docs.py`).

## Contents

- [Conventions](#conventions)
- [The `latexdetok` package](#the-latexdetok-package)
- [`analyse`: `TexFile`](#analyse-texfile)
- [`checks`: checking a document](#checks-checking-a-document)
- [`diagnostics`: what is wrong](#diagnostics-what-is-wrong)
- [`semantics`: meaning](#semantics-meaning)
- [Command line](#command-line)
- [`classes`: the tree](#classes-the-tree)
- [`parser`: the tokeniser](#parser-the-tokeniser)
- [`catcodes`: character categories](#catcodes-character-categories)
- [`signatures`: signatures, bodies, booleans](#signatures-signatures-bodies-booleans)
- [`project`: the signatures a project declares](#project-the-signatures-a-project-declares)
- [`definitions`: what a command defines](#definitions-what-a-command-defines)
- [`binding`: binding the arguments](#binding-binding-the-arguments)
- [`conditions`: TeX's conditionals](#conditions-texs-conditionals)
- [`resolution`: loaded files](#resolution-loaded-files)
- [`expansion`: the expanded view](#expansion-the-expanded-view)
- [`rendering`: the frame of a document](#rendering-the-frame-of-a-document)
- [`text`: the typeset text of a document](#text-the-typeset-text-of-a-document)
- [`export`: editing a source](#export-editing-a-source)
- [`messages`: what is written for a person](#messages-what-is-written-for-a-person)
- [`characters`: characters and names](#characters-characters-and-names)
- [`logger`: the log](#logger-the-log)
- [`compilation`: compiled modules](#compilation-compiled-modules)
- [`server`: the language server](#server-the-language-server)
- [Scripts](#scripts)

## Conventions

- **Positions**: `Position = tuple[int, int]`, `(line, column)`, the line counted
  from 1, the column from 0, end excluded. `start_position` and `end_position`
  cover the whole element, delimiters included (`\begin{x}` through `\end{x}`);
  `inner_start` and `inner_end` bound the inside of a group.
- **Tolerance**: no analysis raises on LaTeX, valid or not. Whatever does not
  match is read flat and reported (`TexDiagnostic`). Exceptions only come from a
  wrong use of the API (an argument type, a node with no position being
  compared, and so on).
- **Command names**: without the backslash; the star of a starred command stays
  on the name (`section*`), `base_name` takes it off.
- **Signatures**: in the format of `\NewDocumentCommand` (ltcmd): `s o m` for
  `\section`. The LaTeX2e kernel comes from the tables `data/kernel*.txt`; the
  common packages, from `data/packages.txt`, written by hand (their `.sty` are
  not read, see `resolution`); those of a project, from its `latexdetok.txt`
  (see `project`). The rest keeps the heuristics.
- **Compiled mode**: if the mypyc extensions match the sources, the thirteen
  modules of the core run compiled (see
  [`compilation`](#compilation-compiled-modules)); the API is the same.

## The `latexdetok` package

```python
from latexdetok import (
    COMPILED,
    CatcodeChange,
    CatcodeTable,
    Category,
    CommandSignature,
    EnvironmentSignature,
    Macro,
    Mode,
    SignatureRegistry,
    Related,
    Severity,
    TexDiagnostic,
    check,
    Condition,
    ExpandedFile,
    Expansion,
    expand,
    TexBranch,
    TexCommand,
    TexComment,
    TexContainer,
    TexContent,
    TexGroup,
    TexVerbatim,
    TexFile,
    TexParser,
    read_lines,
    logger,
)
```

| Name | Defined in | Role |
| --- | --- | --- |
| `TexFile`, `read_lines` | `analyse` | a LaTeX file, its analysis and its queries |
| `TexContainer`, `TexContent`, `TexCommand`, `TexGroup`, `TexBranch`, `TexVerbatim`, `TexComment` | `classes` | the nodes of the tree |
| `TexDiagnostic`, `Severity`, `Related` | `diagnostics` | a diagnostic, a severity, a related place |
| `check` | `checks` | the diagnostics of a document |
| `TexParser` | `parser` | the tokeniser, under `TexFile.analyse` |
| `CatcodeTable`, `Category`, `CatcodeChange` | `catcodes` | character categories |
| `SignatureRegistry`, `CommandSignature`, `EnvironmentSignature`, `Macro`, `Mode` | `signatures` | the signatures and bodies known |
| `expand`, `ExpandedFile`, `Expansion`, `Condition` | `expansion` | the expanded view |
| `to_text`, `TexText`, `Edit`, `corrected`, `rewrite`, `set_language` | `text`, `export`, `messages` | the typeset text; editing the source; the language of the messages |
| `logger` | `logger` | the `latexdetok` log |
| `COMPILED` | `compilation` | are the compiled modules running? |

`semantics`, `rendering`, `resolution`, `project`, `conditions`, `definitions`, `binding`
and `characters` are imported from their module (`from latexdetok.rendering
import outline`).

## `analyse`: `TexFile`

### `TexFile`

```python
TexFile(src, *, encoding=None, name=None, path=None, verbose=False)
```

A LaTeX source, from a path (`str` or `os.PathLike`) or from a list (or tuple)
of lines, line endings included. Any other type raises `TypeError`.

| Parameter | Role |
| --- | --- |
| `src` | the path of the file, or its lines |
| `encoding` | a forced encoding; by default UTF-8, then Latin-1 (see `read_lines`) |
| `name` | the name displayed (diagnostics, outline); by default the file name, or `<List of strings content>` |
| `path` | for lines only: the file they are the content of — its folder is where inclusions are looked for, `% !TEX root` is read from it, and it names the diagnostics. The lines given are kept, never read again from the disk. With a path source, raises `ValueError` |
| `verbose` | traces the analysis on the console (`set_verbose`) |

Attributes:

| Attribute | Type | Contents |
| --- | --- | --- |
| `src_file` | `Path \| None` | the path of the source, or the `path` of lines that come from one; `None` otherwise |
| `encoding` | `str \| None` | the encoding that was used to read, and that writes the file back: `utf-8-sig` only if it starts with a byte order mark |
| `lines` | `list[str]` | the lines of the source as written, line endings included: `\r\n` stays `\r\n` |
| `name` | `str` | the name displayed |
| `container` | `TexGroup` | the root of the tree, the environment `latexfile`; empty before `analyse()` |
| `diagnostics` | `list[TexDiagnostic]` | what could not be matched, in the text as it is written (see `check` for a document) |
| `fragment` | `bool` | no `\documentclass`, no `document`, no `% !TEX root`: a file another one includes |
| `signatures` | `SignatureRegistry` | the kernel, what the project declares, and the definitions learned during the analysis |
| `project` | `ProjectSignatures` | the `latexdetok.txt` the last analysis read (see [`project`](#project-the-signatures-a-project-declares)) |
| `catcode_changes` | `list[CatcodeChange]` | the category changes that were read |
| `root` | `Path \| None` | the master document declared by `% !TEX root`, if the analysis followed it |
| `follow_inputs` | `bool` | the setting of the last analysis |
| `verbose` | `bool` | traces on the console |
| `catcode_regions` | `CatcodeRegions \| None` | tables forced here and there (expanded view) |
| `branch_regions` | `Sequence[BranchRegion]` | decided branches (expanded view) |

Methods:

| Method | Returns | Role |
| --- | --- | --- |
| `analyse(verbose=None, follow_inputs=False, signature_file=True)` | `TexGroup` | analyses (or re-analyses) the lines; the root is also in `container` |
| `content()` | `str` | a rewriting of the source from the tree, multiple spaces collapsed, lines ending in `\n` whatever the file's; for the file as it is written, `rewrite(tex, [])` |
| `raw_text(container)` | `str` | the exact source between the positions of a node of this file, line endings as written; `ValueError` for a node of another file |
| `text_between(start, end)` | `str` | the exact source from `start` to `end` (excluded), line endings as written: any span of the file, a diagnostic's or one `ExpandedFile.source_span` brings back; a column beyond the text of its line designates the end of that line; `ValueError` if `end` comes before `start` |
| `repr_hierarchy(expand=True)` | `str` | the indented tree, for debugging |
| `iter()` | an iterator | a flat walk of the root (see `TexContainer.iter`) |
| `set_verbose(verbose)` | `None` | traces the analysis or not |
| `self[i]` | `TexContainer` | `container[i]` |
| `get_commands_arguments(...)`, `get_commands_to_next(...)`, `get_envs(name)`, `get_preamble()`, `get_sections(starred=True)`, `get_graphics()`, `get_inputs(document=None)` | | the queries of the root (see `TexContainer` and `TexGroup`) |
| `get_lines_to_next(command, starred=False)` | `list[list[str]]` | the source lines of every occurrence of `\command` up to the next one; the last one runs to the line before `\end{document}`, or to the end of the file; a command left bare (`\titleformat{\section}`, see `TexCommand.bare`) starts nothing |

`analyse(follow_inputs=True)` looks for the files the document loads (`\input`,
`\include`, `\InputIfFileExists`, `\usepackage`, `\RequirePackage`,
`\documentclass`, `\LoadClass`) the way TeX does: the document's folder (or its
master's), then the texmf trees through `kpsewhich`. The files of the
distribution are found but not read; the user's are read, for their definitions.
A chapter that declares `% !TEX root = …` is read after the preamble of its
master, and its inclusions are looked for from the master's folder.

`signature_file` is the project's table of signatures: `True` looks for a
`latexdetok.txt`, `False` reads none, a path designates another file (see
[`project`](#project-the-signatures-a-project-declares)).

### `read_lines`

```python
read_lines(path: Path, encoding: str | None = None) -> tuple[str, list[str]]
```

`(encoding, lines)` of a file: the bytes are read, then `decode_lines` does
the rest.

### `decode_lines`

```python
decode_lines(data: bytes, encoding: str | None = None) -> tuple[str, list[str]]
```

`(encoding, lines)` of those bytes, line endings included and not translated:
the lines are cut at `\n`, `\r\n` or a lone `\r`, as TeX cuts them, and keep
their ending — never at a form feed, which `str.splitlines` would cut and which
would shift every line number after it. With no encoding: `utf-8`, then
`latin-1`, which reads any byte at all. The encoding returned writes the lines
back identically: UTF-8, found or forced, gives `utf-8-sig` if the text starts
with a byte order mark, which is then not part of the first line, and `utf-8`
otherwise. A forced encoding that does not fit raises `UnicodeDecodeError`.

A file and a buffer held in memory must give the same lines, or an editor would
be checking another document than the one on disk: that is why both go through
here.

## `checks`: checking a document

### `check`

```python
check(source: TexFile | str | PathLike[str], *, follow_inputs: bool = True, expanded: bool = True, signature_file: bool | str | PathLike[str] = True) -> list[TexDiagnostic]
```

The diagnostics of a document, at source positions, in the order of the text:
structure (`diagnostics`) and meaning (`semantics`). A `TexFile` that is given
is re-analysed with these settings. `follow_inputs` reads the loaded files and
looks for the ones that are missing; `expanded` expands the user's macros and
reads the diagnostics in the view, then brings them back to the source. Without
expansion, a structure a macro closes (`\begin{equation}` … `\eeq`) passes for
unclosed. `signature_file` is that of `TexFile.analyse`.

A diagnostic whose start is written by a macro body is placed on the use, and
its message says so: “written by “\beq””, “written by “\x” inside “\y”” when the
use of `\x` itself comes from a body.

Independent mistakes are all returned at once, but what an opening that never
closes swallows is not judged until that opening is settled: inside a `$` left
open, an `\item` is math, not an `\item` out of place, and reporting it would
be reporting the same mistake twice. In an editor, the next one appears as soon
as the first is corrected.

### `diagnose` and `in_source`

| Function | Returns |
| --- | --- |
| `diagnose(view)` | the structure and meaning diagnostics of an expanded view (`ExpandedFile`), at the positions of its source; the loaded files are looked for if the view followed them |
| `in_source(view, diagnostics)` | diagnostics of the view brought back to the source, with no duplicates (one body expanded several times at the same use) |

### `DocumentFiles`

```python
DocumentFiles(tex: TexFile)
```

The files of a document, looked for the way TeX does (`TexmfResolver.find`) from
the folder of the document or of its master. `exists(extension, name)` returns
`True`, `False`, or `None` when it cannot be known: with no file on disk, or
with no kpsewhich for a `.sty` or a `.cls`. Implements `semantics.FileFinder`.

## `diagnostics`: what is wrong

### `TexDiagnostic`

A frozen dataclass.

| Attribute | Type | Contents |
| --- | --- | --- |
| `code` | `str` | a stable code (see `CATALOGUE` and `SEMANTIC_CATALOGUE`) |
| `severity` | `Severity` | the severity |
| `message` | `str` | what is wrong, in one sentence |
| `start`, `end` | `Position` | the span at fault, end excluded |
| `related` | `tuple[Related, ...]` | the other useful places: the opening, what cut it short, the likely cause |
| `suggestion` | `str \| None` | the fix, when it is known |
| `repairs` | `tuple[Repair, ...]` | the same fix as edits, when writing it down is enough to apply it |

`str()` returns `line:column: severity [code] message`, the column counted from 1.

### `Repair`

```python
Repair(start: Position, end: Position, text: str)
```

A span of the source to replace: `start == end` inserts, an empty `text`
deletes. The same three fields as an [`Edit`](#export-editing-a-source), which
is what applies it — `diagnostics` sits below `export` in the package and does
not import it.

Five codes carry one: `unclosed-math`, `unclosed-brace`, `unclosed-bracket`,
`unclosed-environment` and `extra-brace`. The others describe a mistake whose
repair is anyone's guess, and offer nothing rather than guess — an `\item`
outside a list does not say where the list should open.

Three rules hold everywhere:

- a closing lands at the end of what is written before the cut, never on the
  blank line that cuts a paragraph, which would stop being blank and weld two
  paragraphs into one, and never before the opening it closes;
- an **info** never carries a repair: it reports LaTeX that is valid, and
  `\newcommand{\beq}{\begin{equation}}` is how that kind of macro is written;
- what a **macro body** wrote carries none either: the place to repair is the
  definition, which the document does not own.

```pycon
>>> from latexdetok import Related, Severity, TexDiagnostic
>>> diagnostic = TexDiagnostic("item-outside-list", Severity.ERROR, "“\\item” outside any list", (3, 0), (3, 5))
>>> str(diagnostic), diagnostic.severity.rank
('3:1: error [item-outside-list] “\\item” outside any list', 0)

```

### `Severity` and `Related`

- `Severity`: a `StrEnum`, `ERROR`, `WARNING`, `INFO`; `rank` is 0, 1, 2. The
  value is stable and read by machines; `text` gives the word in the language in
  force, and `counted(n)` puts it at the right number (see `messages`). An error
  is what TeX would refuse whatever the context; a warning is a likely mistake
  an invisible context may make valid; an info reports valid LaTeX.
- `Related`: a frozen dataclass, `start`, `end`, `message`.

### Renderings

| Function | Returns |
| --- | --- |
| `render_text(diagnostics, lines, name, color=False)` | compiler-style: `name:line:column: severity [code] message`, the underlined excerpt, every related place underlined with its message, then `= fix`; a long line is shown around the column; `color` adds the ANSI colours of the severity |
| `to_json(diagnostics, name)` | `list[dict]`: `file`, `line`, `column`, `end_line`, `end_column` (columns from 1), `severity`, `code`, `message`, `related` (the same position keys, and `message`), `suggestion` |
| `dumps(diagnostics, name)` | `to_json` as text |

### `StructureReport`

The structure events of one reading, which the tokeniser notes, and the
diagnostics drawn from them. `finish(document)` returns one diagnostic per
cause, in the order of the text; `document` is false for a fragment.

| Method | Event |
| --- | --- |
| `unclosed(group, cause, context, closer="", at=None, owner=None, known=True)` | an opening dissolved; `cause` (`Cause`) says what cut it short, `closer` and `at` the text and the span of what cut it, `owner` the command it is the argument of, `known` whether the environment is known (or the bracket expected by a signature) |
| `stray_end(name, start, end, context, known, target=None, braces=(), environment=None, environment_known=False)` | an `\end{name}` that closes nothing in its group; `target` and `braces`: the environment `name` opened beyond braces, and those braces; `environment`: otherwise, the nearest open environment |
| `extra_brace(position, previous, context)` | a `}` that closes nothing; `previous`, the last brace closed at the same level |
| `dollar_in_math(start, width, math, context)`, `math_in_math(start, end, control, math, context)`, `stray_math_close(start, end, control, context)` | misplaced math delimiters |
| `unclosed_verbatim(verbatim, context)`, `verb_line_end(verbatim, context)`, `verbatim_braces(verbatim, context)` | a verbatim never closed, a `\verb` stopped at the end of its line, the braces of a verbatim argument |

Groupings: an `\end` that arrives inside an unclosed brace becomes an error on
the brace, and the environment it was closing is no longer reported; an orphan
`\end{y}` and a `\begin{x}` never closed around it become a
`crossed-environment`; an environment cut short by the `\end` of its parent then
closed further on, `crossed-environments`.

| Name | Contents |
| --- | --- |
| `Cause` | `END_OF_FILE`, `BLANK_LINE`, `BRACE`, `END`, `MATH`, `BRANCH` (ignored) |
| `Context` | `NORMAL`; `DEFINITION` (the body of a definition, an argument that is not typeset: infos); `UNKNOWN_ARGUMENT` (the argument of an unknown command: an error becomes a warning) |
| `CATALOGUE` | code → description, for the structure diagnostics |
| `is_fragment(lines, document)` | a file with no `\documentclass`, no `document` (`document` false) and no `% !TEX root` |
| `similar(first, second, most=None)` | two names one typo apart (two beyond six letters; at most `most`), transposition included |

## `semantics`: meaning

```python
read_meaning(tex: TexFile, files: FileFinder | None = None) -> list[TexDiagnostic]
```

The meaning diagnostics of an analysed file (or of a view), in its own
positions; without `files`, the loaded files are not looked for. Every group is
read with what we know of the place — mode, list, alignment — and nothing is
reported where we do not know it: an unknown environment, the argument of an
unknown command or of one that does not typeset it, an unexpanded macro, the
body of a definition, a discarded branch, after a dissolved opening. A fragment
starts with no list and no alignment known.

Every math list is also read the way TeX hangs scripts on a nucleus: one `_`
and one `^` each, a prime counting as a superscript that takes in a `^` written
right after it (`f'^2`, but not `f' ^2`). Anything TeX makes an atom of starts a
new nucleus — a character, a group even empty, a command — except blanks,
comments, `\limits`, `\nolimits` and `\relax`. What cannot be followed (an
unknown command as an argument, a symbol written as several atoms like `\neq`)
starts a new nucleus too, so that a doubt never becomes an error. The same
reading finds a script with nothing to take (`x^` at the end, `x__b`), `\limits`
after what is no operator, a second `\over` in one group.

The rest of what LaTeX refuses is read where it opens or where it is written:
a display environment inside math, a blank line inside one, a math-only
environment in text; the cells of a row against the columns of its table (a
`*{n}{…}` counted, `\multicolumn` spanning), a rule or a `\multicolumn` that
does not start its row or its cell; two `\label` or two `\tag` on one equation,
`\tag` where nothing is numbered; a delimiter after `\left` or `\big`; a length
that is none (`\\[0,1]`, `\hspace{2}`); text before the first `\item`, lists
deeper than LaTeX goes; a preamble command in the body, text in the preamble; a
`#n` beyond the arguments of a definition, a `\newcommand` of a name taken, one
without its backslash; `\verb` in an argument, a float in a box, `\caption`
outside a float, a blank line in an argument that refuses one.

Each rule rests on cases compiled by LuaLaTeX, kept in `tests/fixtures/refused.json`
and checked again by `scripts/oracle.py`. Where a rule depends on what we cannot
read, it is silent: a column type, a list depth from a class or a package beyond
the standard ones; a `\label` twice in `equation` without amsmath loaded.

| Name | Contents |
| --- | --- |
| `SEMANTIC_CATALOGUE` | code → description: `item-outside-list`, `ampersand-outside-alignment`, `script-outside-math`, `double-subscript`, `double-superscript`, `script-without-argument`, `missing-delimiter`, `middle-without-left`, `limits-without-operator`, `ambiguous-fraction`, `too-many-columns`, `display-in-math`, `blank-line-in-math`, `multiple-labels`, `multiple-tags`, `tag-not-allowed`, `invalid-length`, `misplaced-rule`, `misplaced-multicolumn`, `unknown-column`, `text-before-item`, `too-deeply-nested`, `preamble-only`, `text-in-preamble`, `illegal-parameter`, `already-defined`, `not-a-command-name`, `verb-in-argument`, `float-in-box`, `caption-outside-float`, `blank-line-in-argument`, `math-command-in-text` (a command or a math-only environment, `cases`, `aligned`…), `invalid-in-math`, `missing-argument`, `left-without-right`, `right-without-left`, `left-across-cells`, `line-break-without-line`, `file-not-found`, `unknown-command`, `unknown-environment` |
| `LIST_ENVIRONMENTS` | where `\item` is allowed: the kernel lists, and `center`, `quote`… built on `trivlist` |
| `ALIGNMENT_ENVIRONMENTS` | where `&` separates cells: kernel and amsmath |
| `NAME_ARGUMENTS` | commands whose arguments name something (`\label`, `\input`, `\setcounter`…): nothing is checked in them |
| `FileFinder` | a protocol: `exists(extension, name) -> bool \| None` |

## `refusals`: lengths, column types, parameters

What a piece of text may be, wherever it stands, and the lists of commands that
behave apart — each one compiled with LuaLaTeX or read in the kernel.

| Name | Contents |
| --- | --- |
| `is_length(text)` | `True` for a length TeX reads (`2pt`, `-1.5em plus 1fil`, `0.5\linewidth`), `False` for one it refuses, `None` when a command we do not follow is in it |
| `columns(spec, extra=None, array=False)` | `Columns(count, unknown)`: the columns of a `tabular` specification, `None` when they cannot be known, and the offset of every letter that is no column type; `extra`: the letters packages add, `array`: whether the array package is loaded |
| `parameters(text)` | `(offset, digit)` of every `#1`… of a definition body, not `##1` |
| `xparse_count(spec)` | the arguments of an xparse specification, `None` if it cannot be read |
| `PREAMBLE_ONLY`, `SHORT_ARGUMENTS`, `DISPLAY_ENVIRONMENTS`, `INNER_MATH_ENVIRONMENTS`, `KERNEL_ENVIRONMENTS`, `CLASS_ENVIRONMENTS`, `KERNEL_OPERATORS`, `FRACTIONS`… | the lists, each with where it comes from in its comment |

## Command line

```bash
latexdetok check CHEMIN… [--stdin-filename PATH] [--json] [--infos] [--no-inputs] [--no-expand]
                         [--signatures PATH | --no-signatures] [--color auto|always|never]
```

A folder gives all its `.tex`. The path `-` reads the document from the
standard input, goes alone, and takes its name and its folder from
`--stdin-filename` when one is given; without it the diagnostics say `-` and
the inclusions are looked for in the current folder. The rendering of
`render_text`, infos hidden without `--infos`, then a summary
(`2 errors, 1 warning, 0 info`); with `--json`, one single array for every file.
`--signatures` designates the table of signatures, for every document given, and
`--no-signatures` ignores the `latexdetok.txt` beside them; a table designated
and missing is a usage error.
Exit codes: 0 with no error, 1 with at least one error, 2 for an unreadable
file. `main(argv)` (in `latexdetok.__main__`) returns that code.

## `classes`: the tree

```text
TexContainer          a list of elements or a string; query results
├── TexContent        text, or a command (command=True); empty text = paragraph
│   └── TexCommand    a command read by the tokeniser, arguments bound
├── TexGroup          {…}, […], an environment, math, the root
│   └── TexBranch     a branch of a decided conditional (expanded view)
├── TexVerbatim       \verb|…|, \url{…}, a verbatim environment
└── TexComment        % a comment
```

Constants: `Position = tuple[int, int]`; `BRANCH_NAME = "branche"`, the name of
a `TexBranch`.

Nodes have `__slots__`: no attribute can be added to them.

### `TexContainer`

```python
TexContainer(content, position=None, end_position=None, rootfile=None)
```

`content` is a list of nodes, a string, or another `TexContainer` (whose
content, positions and file are taken over). A plain `TexContainer` (not a
subclass) gathers results: its positions are always `None`.

| Attribute | Type | Contents |
| --- | --- | --- |
| `content` | `list[TexContainer] \| str` | children, or text |
| `rootfile` | `TexFile \| None` | the file of the node, for `raw_text()` |
| `start_position`, `end_position` | `Position \| None` | the span |

The container protocol:

| Spelling | Effect |
| --- | --- |
| `len(x)` | the number of children; for a string, 1 if it is not empty, 0 otherwise |
| `x[i]`, `x[a:b]` | a child or a slice (a character for a string) |
| `for y in x` | the children (characters for a string) |
| `str(x)` | the LaTeX rewriting; the blanks between elements come from their positions, and a line ending is written `\n`, whatever the file's |
| `x + y` | a `TexContainer` of the elements of both (a string node counts for itself) |
| `x += y` | adds the elements of `y`; `TypeError` on a string node |
| `x.append(y)` | adds a node; `TypeError` on a string node or for a non-node |
| `x.list_container` | is the content a list? |

Walking and text:

| Method | Returns |
| --- | --- |
| `iter()` | a flat walk; a group adds its delimiters to it, as `TexContent` with no file |
| `raw_text()` | the exact source of the element, line endings as written; with no file and no position, `str()` |

Predicates, all without arguments unless stated:

| Predicate | True for |
| --- | --- |
| `is_command(name=None)` | a command (of that name, star included) |
| `is_command_in(names)` | a command whose name is in the list |
| `is_env(name=None)` | an environment (group or verbatim), of that name; `'$'` for math |
| `is_bracket_group()` | a group `{…}` |
| `is_option_group()` | an optional argument `[…]` |
| `is_math()` | math, whatever the delimiter |
| `is_verbatim()` | a `TexVerbatim` |
| `is_comment()` | a `TexComment` |
| `is_begin()`, `is_end()` | a `\begin` or `\end` command left alone (without its group) |
| `is_pure_text()` | a text |
| `is_par()` | a paragraph: an empty text, written by a blank line |

Order and equality:

- `==`: the same span in the same file; for a node with no position, identity.
  Nodes are not hashable. To compare contents, compare the `str()`.
- `<`, `<=`, `>`, `>=`: document order (the start, then the enclosing before the
  enclosed). `ValueError` between two files, `TypeError` with no position.
- `is_in(other)`: does the element lie inside the span of `other`?

Queries (on a list container, recursive, results in document order):

| Method | Returns |
| --- | --- |
| `get_commands_arguments(commands, nargs=None, nopt=None, starred=True)` | a `TexContainer` of groups: every command found, followed by its arguments |
| `get_commands_to_next(command, close_at_same_level=True, remove_comments=True, starred=True)` | a `TexGroup` of groups: every command and what follows it in its group |
| `get_envs(name)` | a `TexContainer` of the `name` environments, at any depth |
| `get_preamble()` | a `TexContainer` of what comes before `\begin{document}` in this container; empty with no document |

- `commands`: one name or a list of names. With `starred`, the starred variants
  are looked for too.
- Without `nargs` or `nopt`, a command of known signature comes with the
  arguments the tokeniser bound to it (the missing ones are left out), and alone
  if its signature has none (`\maketitle`). Otherwise, or for an unknown
  command: up to `nopt` arguments `[…]` if they are there (0 by default), then
  the next `nargs` elements (1 by default).
- A command left bare (`TexCommand.bare`: `\section` in `\let\titre\section`)
  comes alone, `nargs` or not: what follows it belongs to the command whose
  argument it is.
- `get_commands_to_next`: with `close_at_same_level`, every selection stops at
  the next occurrence; otherwise it goes to the end of the group, and the
  selections overlap. `remove_comments` takes the comments out. A command left
  bare neither starts a selection nor ends one.

Class methods for walking:

| Method | Role |
| --- | --- |
| `map_contents(container, func, found=None)` | calls `func(element, index=i, parent=group)` on every element that is not a group, recursively; gathers the non-empty results into `found` (a `TexGroup`) |
| `map_groups(container, func, found=None)` | calls `func(group)` on every group and verbatim, recursively; flattens the results into `found` |

### `TexContent`

```python
TexContent(content, position=None, end_position=None, rootfile=None, *, command=False)
```

Text, or a command with `command=True` (`content` without the backslash). A
command name written by hand is checked against the letters of the default table
(`ValueError` otherwise: `ab1`, `café`). An empty text is a paragraph.

| Member | Role |
| --- | --- |
| `command` | `bool`: a command or text |
| `name` | the content |
| `arg()` | the content |

### `TexCommand`

```python
TexCommand(content, position=None, end_position=None, rootfile=None, *, signature=None, macro=None)
```

A command read by the tokeniser. Its name is not checked: it was read under the
catcodes in force, which can make any character a letter.

| Attribute | Type | Contents |
| --- | --- | --- |
| `signature` | `CommandSignature \| None` | the signature known at the use; `None` for an unknown command, or for a text-mode one read in math |
| `arguments` | `list[TexContainer \| None] \| None` | the bound arguments, aligned with `signature.arguments`; `None` in the list for an argument that is absent (optional) or missing (mandatory); `None` outright if nothing is bound |
| `bare` | `bool` | the command is the argument of another one, and reads none of its own where it is written |
| `macro` | `Macro \| None` | the body of the user macro in force at the use |
| `role` | `Role \| None` | the role in a primitive conditional: `if`, `else`, `or`, `fi` |
| `value` | `bool \| None` | the value of the conditional an `\if…` opens, when the tokeniser could decide it |
| `star` | `bool` | the name ends with a star |
| `base_name` | `str` | the name without the star |

`typeset_arguments()` returns the arguments found that LaTeX prints where they
are written: the mandatory ones not marked otherwise by the signature, and the
label of an `\item`. `missing_arguments()` returns the mandatory, bindable `ArgumentSpec` that were
not found.

The arguments stay siblings in the tree: `arguments` designates them without
moving them. `arguments` is `None` for an unknown command, for a signature
without arguments, and for a command left bare. `bare` tells that last case
apart, whether the signature is known or not: a command taken as a plain token
(`\section` in `\let\titre\section`, `\demi` in `\frac\demi x`, `\vect` in
`\def\vect#1{…}`) or alone in its braces with no argument
(`\titleformat{\section}`). The queries give it no argument, and the splitting
ones (`get_commands_to_next`, `get_lines_to_next`) do not take it for a call.

### `TexGroup`

```python
TexGroup(name="{", content=None, env=False, displaymath=False, delimiter=None, *,
         position=None, end_position=None, rootfile=None)
```

| Kind | `name` | `env` | `delimiter` |
| --- | --- | --- | --- |
| braces | `{` | `False` | `None` |
| optional argument | `[` | `False` | `None` |
| environment | the name of the environment | `True` | `None` |
| math | `$` | `True` | `$`, `$$`, `\[` or `\(` |
| root | `latexfile` | `True` | `None` |

A group name other than `{` or `[` outside an environment, an empty environment
name or an unknown math delimiter raise `ValueError`.

| Attribute | Type | Contents |
| --- | --- | --- |
| `name`, `env`, `delimiter` | | see the table |
| `displaymath` | `bool` | display math (`$$`, `\[`) |
| `inner_start`, `inner_end` | `Position \| None` | the inside, between the delimiters |
| `signature` | `EnvironmentSignature \| None` | for a known environment |
| `arguments` | `list[TexContainer \| None]` | the bound arguments of a known environment: its first children |
| `macro` | `EnvironmentMacro \| None` | the begin and end code of a user environment |

| Property or method | Returns |
| --- | --- |
| `is_root` | the root of a file |
| `math`, `inlinemath` | math; inline math (`$`, `\(`) |
| `bracket`, `option` | a group `{…}`; an argument `[…]` |
| `first`, `top` | the first and the last child |
| `enclosures()` | `(opening, closing)`: `\begin{x}`/`\end{x}`, `$`/`$`, `{`/`}`…; nothing for the root |
| `closing` | the closing one |
| `arg()` | the rewriting of the inside, without the delimiters |
| `pop()` | takes off and returns the last child |
| `set_positions()` | the span of a selection: from the start of the first child to the end of the last |
| `repr_hierarchy(level=0, expand=True)` | the indented tree |
| `get_sections(starred=True)` | `\section` (and `\section*`) with their bound arguments: the short title `[…]` if there is one, the title last |
| `get_graphics()` | `\includegraphics`, `\includetoolargegraphics`, `\includepdf`, `\includetikz`, with one optional and one argument |
| `get_inputs(document=None)` | `\input` and its argument: inside the document if there is one, otherwise everywhere (`None`); only inside the document (`True`); everywhere (`False`) |

### `TexBranch`

```python
TexBranch(condition, taken, braced=False, *, position=None, end_position=None, rootfile=None)
```

A branch of a decided conditional, in an expanded view. Both branches stay in
the tree.

| Attribute | Contents |
| --- | --- |
| `condition` | the `Condition`, shared by both branches |
| `taken` | does TeX take this branch? |
| `braced` | a branch of a conditional with arguments, written between braces |

`name` is `BRANCH_NAME`, `env` is false. `enclosures()` returns `("{", "}")`
for a branch between braces, `("", "")` otherwise. A discarded branch is read
apart, with no effect on the rest; a taken branch whose structure spills out
melts into the stream (see `ExpandedFile.branches`).

### `TexVerbatim`

```python
TexVerbatim(name, env=False, car=None, content="", *, position=None, end_position=None, rootfile=None)
```

Content read without analysis. `content` is the source between the
delimiters, line endings included and written `\n`, like everything the tree
writes; `raw_text()` has them as the file does. An empty name, or a command
form with no delimiter, raise `ValueError`.

| Member | Contents |
| --- | --- |
| `name` | `verb`, `url`, `verbatim`, `minted`… |
| `env` | an environment (`\begin{verbatim}`) or a command (`\verb\|…\|`) |
| `car` | the opening delimiter of a command: `\|`, `{`… |
| `opening` | `\begin{name}` or `\name` followed by the delimiter |
| `verbatim_exit_phrase` | `\end{name}`, or the closing delimiter (`}` for `{`) |
| `closed` | false for a verbatim that nothing closed (end of file, end of the line of a `\verb`): `str()` adds no end to it |

### `TexComment`

A comment: `content` is the text after `%`, without the line ending; `str()`
rewrites it with its `%`.

## `parser`: the tokeniser

### `TexParser`

```python
TexParser(
    lines,
    rootfile=None,
    name="<source>",
    signatures=None,
    resolver=None,
    catcodes=None,
    preamble_only=False,
    catcode_regions=None,
    branch_regions=(),
)
```

Builds the tree of a sequence of lines; `TexFile.analyse` uses it.

| Parameter | Role |
| --- | --- |
| `lines` | the lines to read |
| `rootfile` | the file given to the nodes |
| `name` | the name in the log |
| `signatures` | a registry to enrich in place; without it, a copy of the kernel |
| `resolver` | the reader of the loaded files (`InputResolver`), for their definitions |
| `catcodes` | the starting table; `CatcodeTable.latex()` by default, `package()` for a `.sty` |
| `preamble_only` | stop at `\begin{document}` |
| `catcode_regions` | tables forced here and there (`CatcodeRegions`) |
| `branch_regions` | branches of decided conditionals (`BranchRegion`) |

`parse()` returns the root. Then: `diagnostics` (see `StructureReport`),
`fragment`, `signatures` (the enriched registry), `catcodes` (the table in force
at the end), `catcode_changes`.

The definitions are learned as they are read, and end with their group as in
TeX: braces that are nobody's argument, an environment, math, `\begingroup`
(see `SignatureRegistry.open_group`). `\gdef`, `\xdef` and a definition after
`\global` outlive every group. The braces of an argument do not undo anything
(`\AtBeginDocument{\renewcommand…}` holds for the document), nor does
`\end{document}`, after which nothing is read. A definition written in the body
of another is not learned there: it is made where that other is used, which the
expanded view reads.

A character written in the `^^` notation (`^^69`, `^^M`, `^^e9`, LuaTeX's
`^^^^00e9`) is read as the one it stands for, which TeX does before it looks at
the category: in a name (`\wr^^69te` is `\write`), in a text (`a^^41` is `aA`),
as a brace, a `$` or a comment. A `^^M` still taken for the line end is a
blank: TeX would drop the rest of the line, but whoever writes it has made it
active, which the tokeniser may not know (`\obeylines`). The positions and
`raw_text()` keep the form as it is written.

### `unknown_command_before` and `UNTYPESET_ARGUMENTS`

`unknown_command_before(content)` returns the unknown command whose arguments
are the last elements of `content` (`\foo[a]{b}` before a `{`), the stream of a
`\write` skipped; `None` otherwise. `UNTYPESET_ARGUMENTS`: the commands whose
argument is not typeset (`\directlua`, `\write`, `\typeout`…), where whatever
does not match is only an info.

### `CatcodeRegions`

`Mapping[int, Sequence[tuple[int, int, CatcodeTable]]]`: per line, the start and
end (excluded) columns where to read under another table, in column order. That
is how the view reads a macro body again under the table of its definition.

### `BranchRegion`

A frozen dataclass: `start`, `inner_start`, `inner_end`, `end` (positions),
`condition`, `taken`, `braced`. A decided branch, in the text to read: from
`start` to `end`, braces included for a `braced` branch.

### `InputResolver`

The protocol of a reader of loaded files:

```python
def include(self, registry, name, extension, catcodes, preamble_only=False) -> CatcodeTable | None
```

Learns into `registry` the definitions of the file `name` (`extension`: `tex`,
`sty`, `cls`) read under `catcodes`, and returns the table in force at the end
of an `\input`, which TeX keeps; `None` otherwise. `TexmfResolver` implements it.

## `catcodes`: character categories

### `Category`

An `IntEnum` of TeX's sixteen categories: `ESCAPE` (0), `BEGIN_GROUP` (1),
`END_GROUP` (2), `MATH_SHIFT` (3), `ALIGNMENT` (4), `END_OF_LINE` (5),
`PARAMETER` (6), `SUPERSCRIPT` (7), `SUBSCRIPT` (8), `IGNORED` (9), `SPACE` (10),
`LETTER` (11), `OTHER` (12), `ACTIVE` (13), `COMMENT` (14), `INVALID` (15).

### `CatcodeTable`

```python
CatcodeTable(categories: Mapping[str, Category])
```

The category of every character; those it does not name are `OTHER`. Immutable
and hashable; two equal tables compare equal.

| Member | Returns |
| --- | --- |
| `CatcodeTable.latex()` | the table of a document: `@` ordinary |
| `CatcodeTable.package()` | the table of a `.sty` or a `.cls`: `@` a letter |
| `category(c)` | the `Category` of the character |
| `is_letter(c)` | is the character a letter? |
| `items()` | the `(character, category)` pairs that are named |
| `with_categories(changes)` | the changed table (a table equal to one already seen is given back as it stands) |
| `differences(other)` | `(character, here, there)` for every category that differs |

```pycon
>>> from latexdetok import CatcodeTable, Category
>>> table = CatcodeTable.latex().with_categories({"@": Category.LETTER})
>>> table == CatcodeTable.package(), table.category("@"), table.is_letter("@")
(True, <Category.LETTER: 11>, True)
>>> list(CatcodeTable.latex().differences(table))
[('@', <Category.OTHER: 12>, <Category.LETTER: 11>)]

```

A limit: a category can take its role away from `%`, `$`, `{`, `\` or make a
character a letter, a blank or an ignored character, but it cannot give a
special role to another character (`\catcode`\|=0`): those characters stay text.

The line end is TeX's, `^^M` (`"\r"`); `"\n"`, which is `^^J`, is other, as in
LaTeX.

### `CatcodeChange`

A frozen dataclass: `position`, `character`, `old`, `new` (`Category`),
`command` (`makeatletter`, `catcode`, `ExplSyntaxOn`…), `local` (false for
`\global\catcode`). `str()` returns a readable line.

### `interpret` et `CATCODE_COMMANDS`

```python
interpret(command: str, following: str) -> dict[str, Category] | None
```

The categories `\command` changes, followed by the rest of its line; `None` if
it changes none. Understands `\makeatletter`, `\makeatother`, `\ExplSyntaxOn`,
`\ExplSyntaxOff`, `\@makeother\X` and `\catcode` in its numeric forms
(`` `\@=11 ``, `64=11`, `"40`, `'100`, `` `\^^M ``, `` `\^^e9 ``, `\active`, `\@letter`,
`\@other`). `CATCODE_COMMANDS` is the set of those commands.

`EXPL_DECLARATIONS` holds the three others: `\ProvidesExplPackage`,
`\ProvidesExplClass` and `\ProvidesExplFile`, which end on `\ExplSyntaxOn` —
a package written in expl3 therefore never writes it, and nothing turns it off
but the end of the file, a package restoring the categories of whoever loaded
it. They are not in `CATCODE_COMMANDS` and `interpret` does not answer for
them: their four arguments are read under the old categories, so the tokeniser
applies `EXPL_SYNTAX` only once it has them.

## `signatures`: signatures, bodies, booleans

### `Mode`

A `StrEnum`: `TEXT`, `MATH`, `ANY`. The mode where a command means something. A
text-mode command read in math passes for redefined: its signature is ignored. A
math-mode command read in text is a meaning diagnostic.

### `ArgumentSpec`

A frozen dataclass: `kind`, `long=False`, `default=None`, `delimiters=""`,
`typeset=True`.

| Type | Signature | Bound in the tree |
| --- | --- | --- |
| `m` | mandatory | yes |
| `o`, `O{default}` | optional, in brackets | yes |
| `d<o><c>`, `D<o><c>{default}` | optional, delimited | yes |
| `r<o><c>`, `R<o><c>{default}` | mandatory, delimited | yes |
| `t<token>` | optional token (`t*`) | yes |
| `v` | verbatim | yes |
| `l` | everything up to the next brace (the parameter text of `\def`) | yes |
| `s` | a leading star: glued to the name, `starred` on the signature; elsewhere, a `t*` | |
| `b`, `g`, `G{default}`, `e{…}`, `E{…}{…}`, `u…` | recognised | no: they stop the binding |

Prefixes: `+` (a long argument, which may hold a blank line), `!`, `>{…}`,
`={…}` (no effect on the reading), and `-`, which is not ltcmd's: LaTeX does not
print this argument where it is written (`typeset` is false) — a name, a file, a
length, a colour, a setting. `\textcolor` is `o -m m`. The mark changes nothing
to the reading nor to the diagnostics, only what `to_text` renders.

| Property | Returns |
| --- | --- |
| `mandatory` | `m`, `v`, `r`, `R` |
| `bound` | the type is bound in the tree |
| `opener`, `closer` | the delimiters: `[` and `]` for `o`/`O` |
| `str()` | the ltcmd spelling (`+m`, `O{1}`, `r()`), without the `-` |

### `parse_spec`

```python
parse_spec(spec: str) -> tuple[bool, tuple[ArgumentSpec, ...]]
```

`(starred, arguments)` of an ltcmd signature; `ValueError` if it cannot be read.

```pycon
>>> from latexdetok.signatures import parse_spec
>>> starred, arguments = parse_spec("s o +m")
>>> starred, [str(argument) for argument in arguments]
(True, ['o', '+m'])

```

### `CommandSignature` and `EnvironmentSignature`

Frozen dataclasses.

- `CommandSignature(name, arguments=(), starred=False, mode=Mode.ANY)`: `name`
  without the backslash and without the star.
- `EnvironmentSignature(name, arguments=(), verbatim=False, mode=Mode.ANY)`: the
  arguments of an environment are its first children; with `verbatim`, its
  content is read without analysis.

| Member | Returns |
| --- | --- |
| `from_spec(name, spec, mode=Mode.ANY)` | the signature from its ltcmd spelling; for an environment, `verbatim` reads it without analysis |
| `spec` | the ltcmd spelling, star included (`s o m`); `verbatim` for an environment read without analysis |
| `CommandSignature.verbatim` | the first argument is a `v` |

### `Delegation`

A frozen dataclass: `name`, `target`, `arguments=()`, `starred=False`. The
signature of a macro that lets another one read its arguments:
`\newcommand{\x}{\@ifstar{A}{\y}}` reads the star, then whatever `\y` reads. The
signature of the target is looked up at the use.

### `Macro` and `EnvironmentMacro`

Frozen dataclasses, what `expansion` expands.

- `Macro(name, parameters, body, catcodes, otherwise=None, starred=False)`:
  `parameters` in `m`, `o`, `O{…}`, `t`; `body`, the text of the body;
  `catcodes`, the table it was read under. For a macro that tests what follows
  (`\@ifstar{A}{B}`), `body` is the branch taken with the star or the bracket,
  `otherwise` the other one.
- `EnvironmentMacro(name, parameters, begin, end, catcodes, end_arguments=False)`:
  the begin and end code; `end_arguments` when the end code receives the
  arguments too (`\NewDocumentEnvironment`).

### `Boolean`

A frozen dataclass: `name` (`prof` for `\ifprof`), `value: bool | None`, `None`
when the value cannot be known.

### `SignatureRegistry`

The signatures, bodies and booleans known by name. Every analysis works on its
own copy of the kernel.

| Method | Returns | Role |
| --- | --- | --- |
| `SignatureRegistry.kernel()` | a registry | a copy of the kernel: the tables `data/kernel-harvested.txt`, `data/kernel.txt`, `data/packages.txt`, `data/verbatim.txt` |
| `copy()` | a registry | an independent copy |
| `command(name)` | `CommandSignature \| None` | the signature of a command, delegations resolved |
| `environment(name)` | `EnvironmentSignature \| None` | the signature of an environment |
| `macro(name)` | `Macro \| None` | the body of a user macro |
| `command_names()`, `environment_names()` | `frozenset[str]` | the names known: signature, delegation or body |
| `environment_macro(name)` | `EnvironmentMacro \| None` | the code of a user environment |
| `is_boolean(name)` | `bool` | is there a `\newif` boolean of that name? |
| `boolean(name)` | `bool \| None` | its value; `None` if unknown or non-existent |
| `booleans()` | `frozenset` | the `(name, value)` pairs |
| `define(definition)` | `None` | records a signature, a delegation, a body or a boolean; the last definition of a name wins, and a new signature forgets its body |
| `forget_command(name)` | `None` | forgets signature, delegation and body |
| `copy_command(target, source, catcodes=None)` | `None` | `\let\target\source`; a source known without a body gives its own name as the body (`Macro.alias`), read under `catcodes` |
| `record()` | a context manager | returns the list where the `("define", definition, global)` and `("forget", name, global)` of the block are noted; not the local ones made in a group the block opened, which that group undoes |
| `replay(journal)` | `None` | replays a journal where the stack stands now: local entries end with the group open, global ones outlive it |
| `globally()` | a context manager | the definitions of the block outlive every group (`\gdef`, `\global\let`) |
| `open_group()` | `None` | a group opens: the local definitions that follow end with it |
| `close_group()` | `None` | the group closes: the names defined in it get back what they stood for |
| `dissolve_group()` | `None` | the group will never close: what it saved goes to the group around it |
| `depth` | `int` | how many groups are open on the save stack |
| `load(lines, origin="<table>")` | `None` | loads a table; `ValueError` with the offending line |
| `len(registry)` | `int` | the number of command and environment signatures |

`read_declaration(line)` reads one line of a table: its signature, `None` for a
comment or a blank line, `ValueError` for a line that cannot be read.

The format of a table: one line per name, `\name mode signature` or
`{environment} mode signature`, `-` for an empty signature, `verbatim` for an
environment read without analysis; `#` starts a comment. A `-` before the type
of an argument says that it is not typeset (`\textcolor any o -m m`); without it,
an argument is, so a table written before the mark existed reads as it did. On an
environment the mark is read, and has no effect: `to_text` renders none of the
arguments of an environment.

```pycon
>>> from latexdetok import SignatureRegistry
>>> registry = SignatureRegistry.kernel()
>>> registry.command("section").spec, registry.environment("verbatim").verbatim
('s o m', True)
>>> registry.load(["\\vect math m\n"])
>>> registry.command("vect")
CommandSignature(name='vect', arguments=(ArgumentSpec(kind='m', long=False, default=None, delimiters='', typeset=True),), starred=False, mode=<Mode.MATH: 'math'>)

```

## `project`: the signatures a project declares

A `latexdetok.txt` declares the commands and environments no reading of the
source finds: those of a package the tables do not cover, those a document
builds while it runs. Its format is that of a table (see
[`SignatureRegistry`](#signatureregistry)).

- **Where**: beside the document, otherwise beside the master its `% !TEX root`
  declares, `follow_inputs` or not. The first one found is the only one read; the
  folders above are not walked. Lines given without a `path` have no folder, and
  only a designated file is read for them.
- **Who wins**: a definition of the source (the document, the preamble of its
  master, a personal `.sty`), then the project's table, then those of the
  package. A `\providecommand` gives way to a declared name, as it does to a
  package's.
- **A line at fault** is skipped, and the others count. It gives a `warning` of
  code `signature-file`, on the first line of the document, whose message names
  the file and the line; so does a designated file that cannot be read. Nothing
  is raised.
- **When**: the file is read again at every analysis. The expanded view keeps
  what its source was read with.

| Name | Contents |
| --- | --- |
| `SIGNATURE_FILE` | `"latexdetok.txt"` |
| `ProjectSignatures` | a frozen dataclass: `path` (`None` if there is no file), `signatures`, `diagnostics` |
| `read_project(setting, source, root, lines)` | the `ProjectSignatures` of the document `source`, whose master is `root` and whose lines are `lines`; `setting` is the `signature_file` of `analyse` |

## `definitions`: what a command defines

```python
learn(command: TexCommand, registry: SignatureRegistry, catcodes: CatcodeTable) -> list[Inclusion]
```

Records in `registry` what a command whose arguments are bound defines, read
under `catcodes`, and returns the files it makes TeX read, `Inclusion =
tuple[str, str]`: `(name, extension)`.

| Definition | What is learned |
| --- | --- |
| `\newcommand{\x}[2][d]{…}`, `\renewcommand`, `\providecommand`, `\DeclareRobustCommand` | `+o +m`, or `+m +m` with no default (short arguments with the star); the body |
| `\newenvironment{x}[1]{…}{…}`, `\renewenvironment` | the signature; the begin and end code |
| `\NewDocumentCommand{\x}{s o m}{…}` and its relatives, `\NewDocumentEnvironment` | the signature as it stands; the body if its parameters are `m`, `o`, `O{…}`, `t` or the leading star |
| `\def\x#1#2{…}`, `\gdef` | `m m` and the body, if the parameters are not delimited; otherwise `\x` is forgotten |
| `\edef`, `\xdef` | the signature, without the body (expanded at definition time) |
| `\let\x\y`, `\NewCommandCopy\x\y` and their relatives | `\x` takes the signature and the body of `\y`; `\y` known without a body (kernel, primitive, package), `\x` expands to `\y` as it was then, never expanded again |
| `\newif\ifprof` | the boolean `prof`, false |
| a parameter the body never typesets (`#1` in `\includegraphics[width=#1]{…}`, or used nowhere) | the argument marked so in the signature (`ArgumentSpec.typeset`) |
| `\input`, `\include`, `\usepackage`, `\RequirePackage`, `\documentclass`, `\LoadClass`, `\InputIfFileExists` | nothing: the file is returned, with its extension |

| Constant | Contents |
| --- | --- |
| `DEFINING_COMMANDS` | the commands whose arguments are definitions: nothing in them is matched or expanded |
| `INCLUDING_COMMANDS` | command → `(extension, index of the name argument)`: `input`, `include`, `InputIfFileExists`, `usepackage`, `RequirePackage`, `documentclass`, `LoadClass` |

## `binding`: binding the arguments

```python
ArgumentBinding(target: TexCommand | TexGroup, specs: tuple[ArgumentSpec, ...])
```

The arguments a command or an environment expects, filled in as reading goes on.
The tokeniser offers it every following element of the same group.

| Member | Role |
| --- | --- |
| `target` | the command or the environment; its `arguments` list fills up |
| `done` | every argument has been found |
| `accepts_opener(char)` | does this character open an expected optional argument in brackets? |
| `wants_character(char)` | what a text character would do: `"token"` (a one-character argument), `"delimited"`, or `None` |
| `wants_command()` | would a command read now be a plain token of the binding? |
| `consume(node)` | keeps the node if it belongs to the binding; `False` when it is over |
| `close()` | whatever is missing becomes `None` |

The rules: blanks, comments and branches without braces do not count; a missing
optional lets the element through; an `m` takes the element whatever it is, one
single character for text; a blank line leaves a non-long `m` missing; an
unbound type stops the binding.

## `conditions`: TeX's conditionals

| Name | Contents |
| --- | --- |
| `Role` | a `StrEnum`: `IF`, `ELSE`, `OR`, `FI` |
| `PRIMITIVE_CONDITIONALS` | the `\if…` of TeX, e-TeX and pdfTeX |
| `ROLE_NAMES` | `else`, `or`, `fi` |
| `ARGUMENT_TESTS` | conditional with arguments → indices of the true and false branches (`None` if absent): `IfBooleanTF`, `IfValueTF`, `IfNoValueTF` and their `T`/`F` variants, `ifstrempty`, `ifblank` |
| `BOOLEAN_TRUE`, `BOOLEAN_FALSE`, `NO_VALUE` | `\BooleanTrue`, `\BooleanFalse`, `-NoValue-`: what the expansion substitutes for a star or a missing optional |
| `MATH_ENVIRONMENTS` | environments whose inside is math (kernel, amsmath) |
| `MATH_ARGUMENT_COMMANDS`, `TEXT_ARGUMENT_COMMANDS` | commands whose argument is math (`\ensuremath`), or text (`\mbox`, `\text`…) |

| Function | Returns |
| --- | --- |
| `conditional_role(name, following, is_boolean, known)` | the role of `\name` in a primitive conditional, `None` otherwise; `following` is the rest of the line, `known` says whether the registry knows the command |
| `ifnum_test(following)` | `(value, length of the test)` for `\ifnum` followed by two written numbers; `None` otherwise, and when a parameter goes on the second (`2#1`) |
| `setter(name, is_boolean)` | `("prof", True)` for the `\proftrue` of a known boolean; `None` otherwise |
| `argument_test_value(name, test)` | the value of a conditional with arguments from the text of its first argument; `None` if undecidable, as a test that holds a parameter is |

## `resolution`: loaded files

### `TexmfResolver`

```python
TexmfResolver(folder: Path, main: Path | None = None, declared: tuple[CommandSignature | EnvironmentSignature, ...] = ())
```

Reads, for one analysis, the definitions of the loaded files. `folder` is the
build folder; `main`, the main document (never re-read if it includes itself);
`declared`, the project's signatures, already in the registry: what a file
teaches is kept from one analysis to the next, separately for each table.
The files of the distribution are found but never read: their signatures are
written by hand in `data/packages.txt` (see the header of `resolution` for the
measurement that settled it).

| Method | Returns |
| --- | --- |
| `find(name, extension)` | `Path \| None`: `name.extension` in the folder, then the name as it stands for a `.tex`, then `kpsewhich` (not for an explicit path `./…`, `../…` or absolute) |
| `include(registry, name, extension, catcodes, preamble_only=False)` | learns the definitions of the file and returns the table it leaves if it is a `.tex` (see `InputResolver`) |

A `.sty` or a `.cls` is read with `@` as a letter, and its catcode changes stay
inside its own reading; an included `.tex` keeps those of the document and
leaves it its own.

### Functions

| Function | Returns |
| --- | --- |
| `read_lines(path, encoding=None)` | see [`analyse`](#read_lines) |
| `decode_lines(data, encoding=None)` | the same, from bytes: what a buffer read from the standard input goes through |
| `split_lines(text)` | the lines of a text as written, endings included: what an editor holds, cut where a file is cut |
| `root_of(path, lines)` | the master document declared by `% !TEX root = …` in the first 20 lines, if it exists and is not the file itself |
| `clear_caches()` | forgets the cached searches and definitions, and closes the interactive `kpsewhich` |

`FALLBACK_ENCODINGS = ("utf-8", "latin-1")`.

Cached, for the process: every search once per kpathsea setting (`TEXMFHOME`,
`TEXMFLOCAL`, `TEXINPUTS`, `TEXMFCNF`); for every file read, its definitions,
replayed as long as the file has not changed (date and size) and the starting
table and the booleans are the same. Searches go through one single
`kpsewhich -interactive` kept open, or through one call each without a
pseudo-terminal.

That session answers one line per name asked, so it is asked one question at a
time: analyses running in parallel threads — which is what a language server
does — queue there for the few milliseconds a search takes, and nowhere else.
Everything else an analysis writes is its own: `SignatureRegistry.kernel()`
hands out a copy, and what a document defines is learned in it alone.

## `expansion`: the expanded view

### `expand`

```python
expand(
    tex: TexFile,
    max_depth: int = MAX_DEPTH,
    keep: Collection[str] = (),
    writable: bool = False,
) -> ExpandedFile
```

Expands the user's macros of an analysed file and decides its conditionals. The
view is analysed like the source (`follow_inputs` included). Every pass expands
the uses and decides the conditionals of the previous one, as long as any are
left, `MAX_PASSES` at most; an expansion deeper than `max_depth` does not
happen. A text that goes beyond sixteen times the source (plus a margin of
100,000 characters) stops the expansion, with a message in the log: the view
keeps the previous pass. With nothing to expand, the view has the text of the
source; otherwise its lines end in `\n`, whatever the source's, and a `\r\n`
source gives the view of its `\n` copy.

What expands: the `Macro` and `EnvironmentMacro` of the registry, at uses whose
mandatory arguments are there. Nothing inside the arguments of a definition, nor
after `\noexpand`, `\string`, `\ifx`, `\expandafter`. Nor the macros and
environments `keep` names, without backslash. With `writable`, nor a body that
TeX would read otherwise in the document: defined under other catcodes
(`\makeatletter`, `\ExplSyntaxOn`), and using them — `\@title` is one command in
the body, `\@` and “title” in the document. Nor an environment that sets
`\ignorespacesafterend` anywhere but at the end of its end code: `compilable`
only puts back the `\ignorespaces` of the one that ends it. Nor an environment
the document hangs a hook on — `\AddToHook{env/x/begin}` and the four of
etoolbox — whose code the name alone calls, and which written out as a brace
would go with it. Nor a use that passes
a missing optional argument on to a command that stays (a package's, expl3's, one
`keep` names): only ltcmd's own marker tells it from a value, and `-NoValue-`
written out is text. The view is then made again without expanding that use —
every use, for an environment, which keeps its `\begin` in the view either way.
That is the view to write back (`ExpandedFile.compilable`).

A body that defines a macro defines it where it is used:
`\newcommand{\setauthor}[1]{\renewcommand{\theauthor}{#1}}` leaves
`\theauthor` as it was until `\setauthor{Alice}`. The uses of `\theauthor` that
follow it in the same pass wait for the next one, where the `\renewcommand`
written by the body has been read; those before keep the old definition.

The junction between a body and the text after the use keeps what TeX reads:
after a use ending on a control word (`\pkg`, or `\twice\LaTeX`), the blanks are
eaten and a `%` written by the body comments out the line ending, which would
otherwise become a space after the body; after a use ending on a brace, a blank
is a space TeX has already read, and a body ending on a control word that reads
nothing after it (`\itshape`, `\textdegree`) writes `{}` so as not to swallow
it. The same after `\begin{name}`, unless `\newenvironment{name}[1][d]` looked
for its optional argument there and skipped the blanks.

What is decided: `\iftrue`, `\iffalse`, the booleans of `\newif`, `\ifnum` on
written numbers, `\ifmmode`, `\IfBooleanTF`, `\IfValueTF`, `\IfNoValueTF`,
`\ifstrempty`, `\ifblank`, and the branches of `\@ifstar`/`\@ifnextchar`. Never
a test that holds a parameter, `#1` or `##1`: the body of a definition the
tokeniser does not recognise (etoolbox's `\csdef`, expl3's `\cs_new:Npn`) reads
like text, and only the use gives the parameter its value.

`MAX_DEPTH = 8`, `MAX_PASSES = 16`.

### `ExpandedFile`

A `TexFile` on the text produced: `lines`, `container`, `diagnostics` and the
queries are the view's.

| Attribute | Contents |
| --- | --- |
| `source` | the `TexFile` that was expanded |
| `source_map` | the `SourceMap` of the text produced |
| `expansions` | `list[Expansion]`, in the order they were made |
| `conditions` | the `list[Condition]` that were decided |
| `writable` | the view was built with `writable=True` |

| Method | Returns |
| --- | --- |
| `source_position(position)` | the position in the source; for a text written by a body, the start of the use |
| `source_span(node)` | `(start, end)` in the source of what produced the node: its text if it is copied, the use otherwise; across several pieces, the smallest span that covers what produced each one, uses whole (see `SourceMap.source_span`) |
| `source_text(node)` | what produced the node, as the source writes it: the text of `source_span`, line endings included, where `raw_text(node)` is the text of the view; `ValueError` for a node of another file |
| `origin(node)` | the `Expansion` whose body wrote the start of the node; `None` if it is copied from the source |
| `branches(node)` | `((Condition, taken?), …)` of the decided branches where the node starts, from the outer to the inner, even when melted into the stream |
| `compilable(edits=())` | the view written back as a source TeX compiles like the original, `edits` applied with it |

`compilable` removes what the view keeps for the analysis only. A user
environment whose code was inserted becomes a group — `{…}`, or
`\begingroup … \endgroup` in math, where a brace would be an Ord atom and TeX
would space it as it spaces none of what `\begin{x}` opens — without its
arguments, which the code took up. Its `\end` ran `\ignorespaces` after the
group if `\ignorespacesafterend` asked for it: one that ends the environment
moves after the brace, as `\ignorespaces` — left inside, the global flag it sets
would make the next `\end{…}` of the document eat its spaces. The `\@doendpe`
of a list or a `center` that ends the environment (no indent after it) crosses
the brace since LaTeX 2024-11-01; with an older kernel, the next paragraph is
indented. A decided conditional with arguments (`\IfValueTF`, `\IfBooleanTF`,
`\ifstrempty`…) gives way to the inside of the branch taken: `-NoValue-` written out is not ltcmd's marker, and
`\IfValueTF{-NoValue-}` would take the other branch; for the same reason, a
`-NoValue-` passed on to a command that stays cannot be written. The branch of
an `\@ifstar` or `\@ifnextchar` the use did not take goes too. Primitive
conditionals stay as written: TeX decides them again, the same way. The text is
in `\n`, like the view; `edits` are drawn from the view's nodes — to remove the
definitions of what was expanded, for instance. A body TeX would not run the
same in the document is written as it stands, with a warning in the log: build
the view with `writable=True`.

```pycon
>>> from latexdetok import TexFile, expand
>>> tex = TexFile(["\\NewDocumentCommand{\\opt}{o m}{\\IfValueTF{#1}{#2 (#1)}{#2}}\n", "\\opt{a} and \\opt[b]{c}.\n"])
>>> _ = tex.analyse()
>>> print(expand(tex, writable=True).compilable(), end="")
\NewDocumentCommand{\opt}{o m}{\IfValueTF{#1}{#2 (#1)}{#2}}
a and c (b).

```

### `Expansion`

A frozen dataclass: `name`, `start`, `end`, `parent=None`, `environment=False`.

- `start`, `end`: the span in the source of the use as written; for a use
  produced by a body, that of the use that produced it.
- `parent`: the expansion whose body wrote this use, or which substituted the
  argument it was written in.
- `environment`: an environment has two expansions, at the `\begin` and at the
  `\end`.
- `depth`: 1 with no parent, otherwise the parent's depth plus one.

### `Condition`

A frozen dataclass, compared by identity: `test` (`ifprof`, `ifnum`,
`IfBooleanTF`, `@ifstar`…), `value` (is the true branch taken?), `start`, `end`
(the span of the test in the source), `parent` (the expansion that wrote it).

### `SourceMap`

Where every piece of the text produced comes from. Built by `expand`.

| Member | Returns |
| --- | --- |
| `SourceMap.identity(lines)` | the map of a text copied as it stands |
| `pieces`, `source`, `target` | pieces, offsets of the source and of the text produced (internal types) |
| `index(offset)`, `piece(offset)` | the index and the piece of an offset in the text produced |
| `expansion_at(offset)` | the expansion that wrote the character; `None` if it is copied |
| `producer(offset)` | the expansion that produced it: written by it, or an argument it substituted |
| `source_start(offset)`, `source_end(offset)` | the start and end (excluded) positions in the source |
| `source_span(start, end)` | the span in the source of the text produced from `start` to `end`: within one piece, its text if it is copied, the use otherwise; across several, the smallest span that covers what produced each one, never ending before it starts. A use whose arguments are copied in place is covered whole where the span would cut it, or where its body writes them out of order (`#2#1`); a piece taken up away from where it is written (an argument in the end code of an environment) counts as the use that took it up, if that use wrote part of the text too |
| `catcode_regions()` | tables to force in order to read the text produced again (`CatcodeRegions`) |
| `branch_regions()` | the branches of the text produced (`BranchRegion`) |

## `rendering`: the frame of a document

| Function | Returns |
| --- | --- |
| `blocks(tex)` | the root `Block` of the frame of an analysed file or of a view |
| `outline(tex, depth=None, min_lines=3, width=110, color=False)` | the outline in text: one block per line, with its lines and what it holds; `depth` limits the depth, neighbours of fewer than `min_lines` lines are grouped, `width` bounds the width, `color` adds the ANSI colours |
| `html_page(tex, view=None)` | a standalone HTML page on the compact view (the source) and the expanded one (the expanded view, computed if `view` is not given): outline and text tied together, uses expanded or folded on a click |

The outline and the page count and mark the diagnostics of the file
(`TexFile.diagnostics`), without the infos.

### `Block`

A dataclass: `kind`, `label`, `start`, `end` (lines), `children`, `stats`
(a `Counter`: words, formulas, commands by name), `level`, `side`.

- `kind`: `root`, `section`, `environment`, `math`, `command` (a box or a
  definition), `branch`, `verbatim`.
- `side`: inside a decided branch, `True` if it is taken, `False` otherwise.
- `lines`: the number of lines; `walk(depth=0)`: `(block, depth)`, depth first.

## `text`: the typeset text of a document

| Function | Returns |
| --- | --- |
| `to_text(source, math="source")` | the `TexText` of an analysed file, of an expanded view or of a node; `math` is `"source"` (the formulas as written, without delimiters) or `"skip"` |

Typeset: the text, the mandatory arguments of the commands that typeset, the
body of the environments, the verbatim, the substitutions (`\og`, `\LaTeX`,
`\ldots`) and the accents (`\'e` becomes “é”, `\"\i` “ï”). Not typeset:
comments, drawings (`SILENT_ENVIRONMENTS`), optional arguments, and the mandatory
ones the signature marks as not typeset — names, files, colours, lengths,
settings, bodies of definitions: `\textcolor{red}{word}` is “word” (see
[`signatures`](#signatures-signatures-bodies-booleans)). A macro of the document
gets the marks from its body, and the arguments of a command the tables do not
know are text until proven otherwise. The blanks of the source are
reduced to one space, and those TeX skips are skipped: after a control word
(`c\oe ur` is “cœur”, `\LaTeX is` “LaTeXis”, as the PDF prints it) and after a
comment, line ending included. The breaks stay (blank line, `\\`, `\item`,
`\bibitem`, titles, environments).

A note (`\footnote`, `\footnotetext`, `\marginpar`, `\marginnote`, `\todo`)
comes out as a paragraph of its own at the next break, not in the sentence that
calls it. A reference gives a stand-in of the kind TeX prints (`REFERENCES`):
`\ref`, `\pageref`, `\vref`, `\cref` “1”, `\eqref` “(1)”, `\cite` and the citations
of natbib and biblatex “[1]”, `\citeyear` “1”; `\footcite`, a note, nothing.
`\ensuremath{…}` is a formula: as written, or skipped with `math="skip"`.

A formula skipped between two words leaves a space: `un$x$deux` gives “un deux”.
It takes its place with it otherwise, and the blanks it parted become one:
`The space $x$\ is.` gives “The space is.”, not two spaces. A blank of the
source merges of itself, being asked for and not written; a control space and a
`~` are written, and are merged here. What no formula parted is left alone —
`The word \ is.` really does print two spaces, and TeX sets both.

### `TexText`

A dataclass: `text` (the typeset string), `marks` (the `Mark`, in order).

| Member | Returns |
| --- | --- |
| `str(t)`, `len(t)`, `sub in t` | the string, its length, membership |
| `t.find(sub)` | the `Found` of a text taken as it stands |
| `t.search(pattern, flags=0)` | the `Found` of a regular expression |
| `t.position(offset)` | the `(line, column)` of the character in the source |
| `t.node(offset)` | the node of the tree that wrote that character |
| `t.at(offset)` | the `Found` of one single character |

### `Found` and `Mark`

`Found`: `start`, `end` (in the text), `text`, `node`, `position`.

`Mark`: `offset`, `length` (the piece in the text), `node`, `faithful` — true
when the piece is the text of the node character for character, save the blanks,
and the position of each one can be computed exactly; false for a substitution,
verbatim or math, where the position of the node is given.

## `export`: editing a source

| Function | Returns |
| --- | --- |
| `corrected(nodes, fix)` | the `Edit` a function asks for: `fix(node)` returns the LaTeX that replaces the node, or `None` to leave it |
| `rewrite(tex, edits)` | the edited source; whatever no edit touches comes out of it byte for byte, line endings included |

`rewrite` applies the edits in the order of the document, whatever order they
arrive in; several insertions at the same place keep the order given. Raise: two
edits that overlap, a position outside the file, a node with no position, a node
that comes from another file — an expanded view (`expand`) has its own
positions, to be brought back to the source by `checks.in_source`.

The result is the source as the file writes it: to put it on disk, write it
with `encoding=tex.encoding` and `newline=""`, without which Python would turn
every `\n` into `\r\n` on Windows. The text of an edit is written as it is
given, its line endings included; a column that goes beyond the text of its
line designates the end of that line, line ending included.

### `Edit`

A dataclass: `start`, `end` (positions, end excluded), `text`, `node` (the node
the edit is drawn from, outside comparison). `start == end` inserts, an empty
`text` deletes; `insertion` says so.

| Constructor | Edits |
| --- | --- |
| `Edit.of(node, text)` | the whole node, delimiters included |
| `Edit.inside(group, text)` | the inside of a group, of an argument, of an environment |
| `Edit.before(node, text)` | an insertion right before |
| `Edit.after(node, text)` | an insertion right after — an optional argument after its command |
| `Edit.opening(group, text)` | the opening delimiter: `\begin{itemize}`, `{`, `$` |
| `Edit.closing(group, text)` | the closing delimiter: `\end{itemize}`, `}`, `$` |

Since the arguments are siblings and not children (`TexCommand.arguments`
designates them), renaming a command does not touch its arguments, and changing
an argument does not touch the command.

## `messages`: what is written for a person

The messages are not in the code: they live in `data/messages-<language>.txt`,
one line per message, `key  template`. The code only knows the key. What a
machine reads — diagnostic codes, values of `Severity`, JSON keys — stays in
English, whatever happens.

| Function | Returns |
| --- | --- |
| `say(key, **fields)` | the message of a key, its `{fields}` filled in; a key missing from the language falls back to English |
| `language()` | the language in force |
| `set_language(name)` | changes it; `""` goes back to the one in `LATEXDETOK_LANG`, else English |
| `languages()` | the languages shipped |
| `catalogue(name=None)` | every template of a language |

`set_language` is also exported by the package. Adding a language means adding
`data/messages-xx.txt`: nothing to rebuild, and the keys that are missing fall
back to English.

## `characters`: characters and names

| Name | Contents |
| --- | --- |
| `ROOT_NAME` | `latexfile`, the name of the root |
| `LETTERS` | ASCII letters |
| `SPACE_CARS` | blanks: space, tab, line endings, form feed, vertical tab |
| `GROUP_CARS` | `{` and `[` |
| `CLOSING_COUPLE` | opening → closing: `{}`, `[]`, `()` |
| `MATHS_MODE_CAR` | `$` |
| `MATH_DELIMITERS` | opening → closing of math: `$`, `$$`, `\[`, `\(` |
| `NOT_VERBATIM_DELIMITERS` | after a verbatim name, these characters make it a name being quoted, not a use |
| `TEX_ROOT`, `TEX_ROOT_LINES` | the `% !TEX root = …` declaration, looked for in the first 20 lines |
| `caret_notation(text)` | the text, its control characters written as TeX prints them (`^^M`, `^^?`) |
| `collapse_spaces(text)` | blanks collapsed the way TeX does, the non-breaking space kept |
| `index_in_line(line, column)` | the index of a column in a line; beyond the text of the line, the index after its line ending, whatever its width |
| `is_control_word(name)` | does TeX skip the blanks after `\name`? After letters, yes; not after a control symbol (`\,`) nor a star |
| `reduce_caret(text, col)` | the character TeX reads for the `^^` form at `col` and the columns it takes (`^^69` → `("i", 4)`, `^^M`, `^^^^00e9`), or `None` |
| `valid_command_name(name)` | letters (ASCII, `@`, `_`, `:`) or a single character, a trailing star allowed |
| `valid_group_start(c)` | does `c` open a group? |

## `logger`: the log

| Name | Role |
| --- | --- |
| `logger` | the `latexdetok` log (`LOGGER_NAME`); analysis diagnostics at `WARNING` level (infos at `DEBUG`), the trace at `DEBUG` |
| `change_logging_level(verbose)` | shows the trace on the console for good, or takes it away |
| `verbose_logging(enabled)` | a context manager: the trace for the length of the block |

## `compilation`: compiled modules

Imported first by the package, `compilation` puts the extensions of `_mypyc/` at
the front of the package path if they match the sources.

| Name | Contents |
| --- | --- |
| `COMPILED` | are the compiled modules running? |
| `ENVIRONMENT` | `LATEXDETOK_PURE`: a non-empty value forces the sources |
| `COMPILED_MODULES` | `analyse`, `binding`, `catcodes`, `characters`, `checks`, `classes`, `conditions`, `definitions`, `diagnostics`, `expansion`, `parser`, `semantics`, `signatures` |
| `PACKAGE`, `BUILD` | the package folder, the extensions folder |
| `GROUP` | `latexdetok.compiled`: the name of the shared library |
| `sources_digest(package=PACKAGE)` | the SHA-256 digest of the `*.py` sources of the package |
| `manifest(package=PACKAGE)` | what `scripts/compile.py` writes: extension suffix, digest, modules, Python version |
| `use_compiled(package_path, package=PACKAGE, build=BUILD)` | puts `build` at the front of `package_path` if the manifest matches (suffix, modules, extensions present, digest); returns `True` if it did |

In compiled mode, a method of a compiled class cannot be replaced at run time,
a compiled class cannot be subclassed outside the package, and an attribute
refuses a value of a type other than the annotated one (`TypeError`).

## `server`: the language server

`pip install "latexdetok[lsp]"` brings `pygls`, the only dependency the package
has ever taken, and only for this module: the core stays on the standard
library. The console script `latexdetok-lsp` speaks the protocol on its
standard input, which is how an editor starts a server.

A command answers about the file that was saved; the server answers about the
buffer, at every keystroke — 14 to 76 ms, against some 600 ms for a fresh
process, which is the whole reason it is a server.

| Name | Role |
| --- | --- |
| `diagnose(text, uri, encoding="utf-16")` | the diagnostics of a buffer as `lsprotocol` writes them, columns counted in `encoding`; the folder of `uri` is where the inclusions are looked for, and an untitled buffer has none |
| `code_actions(text, uri, span, encoding="utf-16")` | the quick fixes offered over `span`: one per diagnostic that carries a `Repair`, with the edit the editor applies, `span` and edits counted in `encoding` |
| `server` | the `LanguageServer`: the four notifications an editor sends — open, change, save, close —, the quick fixes it asks for, and the changes of a `latexdetok.txt`, which it is asked to watch |
| `settings` | what `initializationOptions` may change: `language` (`en`, `fr`), `followInputs`, `expand` |
| `SEVERITIES` | the three severities of the package, in the four of the protocol |
| `main()` | `server.start_io()`, what the console script runs |

What crosses over, and what is converted. A `TexDiagnostic` already carries
what the protocol asks for — a span with its two ends, a severity, a stable
code, a message, the related places, the fix. Two things change on the way:
the column, counted here in characters and there in the unit the client chose
at `initialize`; and the fix, which has no field of its own and becomes the
second line of the message.

The unit is `utf-16` for VS Code, which offers nothing else, `utf-8` for Neovim
and Helix, `utf-32` for Emacs: pygls takes the first the client offers, and the
server passes it to `diagnose` and `code_actions`. It is not a detail. Counted
in UTF-16 for a client that counts bytes, the underline starts a place early
for every `é` before it, and a quick fix edits the wrong place: closing
`Réponse été déjà : $x+1` gave `Réponse été déjà :$ $x+1`.

A document being typed is wrong most of the time, half-written commands and
environments not yet closed: that is what the tolerance of the package is for.

The client for VS Code is in `editors/vscode/`; any other LSP editor points its
client at `latexdetok-lsp`, over stdio, for the `latex` language — the README
gives the lines for Neovim, Emacs and Helix.

## Scripts

In `scripts/`, to be run from the root of the repository.

| Script | Role | Options |
| --- | --- | --- |
| `render.py SOURCE` | outline in text or HTML page | `--format outline\|html`, `-o FILE`, `--inputs`, `--expand` (outline of the view), `--depth N` |
| `corpus.py FOLDER` | non-regression: analysis, rewriting, re-reading of the source, diagnostics by severity and by code; with `--expand`, the view and its correspondence, the diagnostics of `check`, and the errors found in the files that compile (a recent log with no error) | `--inputs`, `--expand` |
| `fingerprints.py FOLDER` | a fingerprint of everything the analysis and the view produce, file by file | `--inputs`, `--expand`, `-o JSON`, `--compare JSON` |
| `bench.py TARGET` | the speed of a file (median) or of a folder | `--inputs`, `--expand`, `--repeat N`, `--profile [N]`, `--memory` |
| `compile.py` | compiles the core with mypyc, for the interpreter that runs it | `--clean` |
| `harvest.py` | harvests the kernel signatures from TeX Live (`data/kernel-harvested.txt`): declarations first, then the plain `\def`, `\let` and registers a document still has | |
| `primitives.py` | asks LuaTeX and pdfTeX for their primitives, and LaTeX which ones it keeps and which are math only (`data/primitives.txt`); some twenty minutes | |
| `oracle.py [RULE…]` | compiles the cases of `tests/fixtures/refused.json` with LuaLaTeX: are the refused ones refused, the others accepted? | |
