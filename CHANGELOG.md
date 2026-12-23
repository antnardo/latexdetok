# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.8.1] — 2026-12-23

### Changed

- A reading that defines nothing no longer copies the tables of signatures:
  `SignatureRegistry.copy()`, and so `kernel()`, shares them until one of the two
  registries is written to. Every `TexFile` made two copies of some 2,500 names,
  one when built and one when analysed. A one-line formula is analysed in about
  two thirds of the time.

## [0.8.0] — 2026-12-22

### Added

- A project declares its own signatures, in a `latexdetok.txt` beside the
  document or beside the master its `% !TEX root` declares, in the format of
  `data/packages.txt` (`\badge any o m`, `{framed} text o m`). It wins over the
  tables of the package, and what the source defines wins over it. The API, the
  command line and the language server read it; `signature_file=` of `analyse`
  and `check`, `--signatures PATH` and `--no-signatures` designate another file
  or ignore it. A line that cannot be read is skipped and reported as a warning,
  `signature-file`, with its number. The language server has the editor watch the
  file, and reads the open documents again when it changes (#1).
- A signature says which arguments are typeset: a `-` before the type, in the
  tables and in `SignatureRegistry.load`, marks one that LaTeX does not print
  where it is written — `\textcolor any o -m m`. It is read into
  `ArgumentSpec.typeset`; `spec` and the messages leave it out, and an older
  table reads as it did. A macro of the document gets the marks from its body:
  after `\newcommand{\hot}[2]{\textcolor{#1}{#2}}`, the first argument of `\hot`
  is a colour too. `TexCommand.typeset_arguments()` lists those that are printed,
  and `TexVerbatim.typeset` says it of a `\href` address.
- Signatures for `\foreignlanguage`, `\selectlanguage`, `\tikzset`,
  `\usetikzlibrary`, `\pgfplotsset`, `\usepgfplotslibrary`, `\setmainfont`,
  `\setsansfont`, `\setmonofont`, `\newfontfamily` and `\includepdf`.

### Changed

- The constants `SETTINGS` and `SILENT_COMMANDS` of `text` are gone: the tables
  hold what they said.

### Fixed

- `to_text` printed every mandatory argument of a known command:
  `\textcolor{red!80!black}{word}` gave “red!80!blackword”, and so did
  `\colorbox`, `\fcolorbox`, `\color`, `\multicolumn`, `\multirow`, `\parbox`,
  `\raisebox`, `\resizebox`, `\scalebox`, `\rotatebox`, `\href`, `\fontsize`…
  Colours, lengths, names, files and settings are now left out, over the whole
  of the tables. Conversely, `\hypertarget{name}{text}` and `\hyperlink` lost
  their text, and `\IfFileExists` its branches: they are printed.
- `to_text(math="skip")` ran together the two words a formula parted: `un$x$deux`
  gave “undeux”. It leaves a space there.

## [0.7.4] — 2026-12-15

### Fixed

- The language server could hold a core at 100 % for as long as one typed in a
  long document, and fall minutes behind the editor. Three causes, each fixed:
  a keystroke that cancelled the pending analysis also, a moment later, removed
  its successor from the queue, so every other keystroke ran a full analysis;
  a cancelled analysis kept running in its thread while the next one started,
  side by side; and every request for quick fixes — the editor sends one at
  each move of the cursor — analysed the whole buffer again, on the thread that
  reads the protocol. The server now runs one analysis at a time, waits after
  a keystroke at least as long as the last analysis of the document took, and
  draws the quick fixes from that analysis. Typing for 15 s in a 90 kB
  chapter cost 18 s of processor, with 20 requests out of 30 left unanswered;
  it now costs 4 s, every request answered within 0.2 s.

## [0.7.3] — 2026-11-19

### Fixed

- Loaded from a zip archive — a zipapp such as a `.pyz` that carries the
  package — latexdetok could not read its own data: the signature tables and
  the messages were opened as files on disk, which they are not there
  (`NotADirectoryError` on the first analysis). They are now read through the
  package. And `follow_inputs` waited ten seconds on every search in the
  distribution: the path that closes each answer of `kpsewhich` was this
  module's, which is not on disk either; it is now one that is.

## [0.7.2] — 2026-11-15

### Fixed

- A character written in TeX's `^^` notation was read as two superscripts and
  what follows them, where TeX reduces the form to the one character it stands
  for before it looks at its category, in a command name as in the text. Hence
  valid LaTeX reported: `\catcode`\^^M=13` and `\newlinechar`\^^J` as
  superscripts outside math, `$x^^2$` (TeX's `$xr$`) as a superscript with no
  argument. And command names read wrong: `\wr^^69te18` was `\wr` followed by
  text, `^^5cinput` no command at all, so that a filter on names let through a
  `\write18` or an `\input`. Every form is now read as TeX reads it — `^^M`,
  `^^e9`, and LuaTeX's `^^^^00e9` and `^^^^^^0000e9` — wherever the character
  may be: a name (`\wr^^69te` is `\write`), a text (`a^^41` is `aA`), a brace,
  a `$`, a comment (`^^25`), a superscript (`$x^a^^5eb$` is a double
  superscript), and the character of a `\catcode`. The positions and
  `raw_text()` keep the form as it is written; `str()` writes a control
  character as TeX prints it (`\^^M`). One exception: a `^^M` still taken for
  the line end is read as a blank, where TeX would drop the rest of the line,
  for whoever writes it has made it active — by `\obeylines`, or a `\catcode`
  the tokeniser does not follow — and a `}` lost with the line would be an
  error TeX does not make. Found by the audit of texformules, which reads the
  names of the commands a formula runs.
- `` \catcode`\X `` takes any character after the backslash, a blank too:
  `` `\ =10 `` changed the category of `\` itself, and `` `\<U+00A0> `` too.

### Changed

- The line end of the catcode tables is TeX's, `^^M` (`"\r"`): `"\n"`, which is
  `^^J`, is now `OTHER`, as in LaTeX, in `CatcodeTable.latex()` and in
  `EXPL_SYNTAX`. A `\catcode`\^^J` no longer changes how lines end.

## [0.7.1] — 2026-10-25

### Fixed

- `\let\A\B` with `\B` a command of the kernel, a primitive or a package's
  left `\A` unexpanded: `\let\ldotsORIG\ldots` then
  `\renewcommand{\ldots}{\ldotsORIG\xspace}` gave `\ldotsORIG\xspace`, a name
  defined nowhere for whoever reads the expanded text. `\A` now expands to `\B`
  as it was then — its name alone, its arguments left in place
  (`\let\foo\textbf`, `\foo{x}` gives `\textbf{x}`) — and that `\B` is never
  expanded again, where the new `\ldots` would call itself. The same for
  `\NewCommandCopy`. A `\let` from a macro of the author still copies its body;
  one from a name nobody defines leaves `\A` as it is written. Found by the
  cahier de texte, whose section titles showed `\ldotsORIG`.

## [0.7.0] — 2026-10-16

### Added

- `double-subscript` and `double-superscript`: two scripts of the same kind on
  one symbol, which TeX refuses with “Double subscript” without saying where —
  `\Sigma_G_1`, `x^a^b`, `f^2'` (a prime is a superscript), `\int\limits_{S}_{T}`
  (`\limits` starts no new nucleus). The error points at the second script, the
  first one comes as the related place, and the fix gives the three ways to
  write it (`x_{a,b}`, `x_{a_b}`, `{x_a}_b`). Read the way TeX hangs scripts:
  a group, even empty, or a command starts a new nucleus, `f'^2` takes the
  superscript in but `f' ^2` does not. Checked against LuaLaTeX on 62 cases,
  each one agreeing.
- Twenty-six more refusals of LaTeX, each one an error where TeX stops, and
  said where TeX does not:
  - in math: a script with nothing to take (`x^`, `x__b`, “Missing {
    inserted”); `\left{`, `\big a` (“Missing delimiter”: one diagnostic per
    brace, no longer three); `\middle` without `\left`; `\limits` after what
    is no operator; two `\over` in one group; a display environment inside
    math (`align` in `\[ \]`, `equation` in `$`); a blank line inside one;
    `cases`, `aligned`, `pmatrix`… in text (under `math-command-in-text`);
    two `\label` or two `\tag` on one equation, `\tag` where nothing is
    numbered;
  - in tables: a cell beyond the columns (`*{n}{…}` counted, `\multicolumn`
    spanning, `cases`, `matrix` and `alignat` too); `\hline` in the middle of
    a row, `\multicolumn` after the start of its cell; a letter that is no
    column type;
  - lengths that are none: `\\[0,1]` — an interval at the start of a row read
    as the spacing of `\\` —, `\hspace{2}`, `\vspace{}`; text before the first
    `\item`; lists deeper than LaTeX goes; a preamble command in the body,
    text in the preamble; `#2` in a definition that takes one argument; a
    `\newcommand` of a name the kernel or the document has; `\newcommand{foo}`;
    `\verb` in an argument; a float in a box; `\caption` outside a float; a
    blank line in an argument that refuses one (`\section`, `\textbf`).

  Each rule rests on cases compiled by LuaLaTeX — 124 refused, 115 accepted —
  kept in `tests/fixtures/refused.json`; `scripts/oracle.py` compiles them
  again, and TeX agrees with all 239. A rule that depends on what is not read keeps quiet: a column type or
  a list depth from a class or a package beyond the standard ones.
- The 825 primitives of TeX, e-TeX, pdfTeX and LuaTeX (`data/primitives.txt`),
  asked of the engines themselves by `scripts/primitives.py`, with the 59 that
  TeX refuses outside math; and the 489 commands the kernel defines in plain
  TeX (`\def`, `\let`, the registers), which `scripts/harvest.py` now reads too.
- `refusals`: `is_length`, `columns`, `parameters`, `xparse_count`, and the
  lists the rules rest on.

### Fixed

- `\relax`, `\hskip`, `\kern`, `\leavevmode`, `\strut`… were unknown commands:
  after one of them, an `\item` outside a list was no longer reported, for the
  rest of its group. 95 of 142 everyday primitives and kernel commands were
  missing from the tables; the 26 left unknown are so on purpose — the
  conditionals, which `conditions` reads, and those whose braces come after
  other tokens (`\write\@auxout{…}`, `\toks0={…}`, `\csname`).

## [0.6.4] — 2026-09-30

### Fixed

- A package that declares itself with `\ProvidesExplPackage` is read in expl3.
  That declaration ends on `\ExplSyntaxOn`, so a package written in expl3 never
  writes it; read without it, `\l__pkg_volume_fp` in the body of one of its
  macros is `\l` followed by subscripts, and every document using that macro
  reported a `_` outside math — on a file that compiles. `\ProvidesExplClass`
  and `\ProvidesExplFile` do the same, and the three have their signature
  (four mandatory arguments), read before the switch: their own description
  keeps its spaces.

## [0.6.3] — 2026-09-27

### Fixed

- An escaped character no longer stops `\item` outside a list from being
  reported. The guard behind it is right — an unknown command may have opened
  one — but `\%` is not a command: a backslash and one character that is not a
  letter is that character. One `40\%` in a paper and the rest of the document
  went unchecked.
- `\%`, `\&`, `\#`, `\{` and `\}` join the kernel table, where `\_`, `\$`, `\,`
  and `\;` already were: the harvest does not catch the way `latex.ltx` defines
  them.
- The symbols of gensymb — `\degree`, `\celsius`, `\ohm`, `\micro`,
  `\perthousand` — are known.

## [0.6.2] — 2026-09-27

### Fixed

- `to_text(math="skip")` left two spaces where a skipped formula parted a blank
  from a control space or a `~`: `The space $x$\ is.` gave “The space  is.”,
  which a spelling checker reads as a mistake. The blanks the formula parted
  become one; what no formula parted is left alone, `The word \ is.` printing
  two spaces in TeX as well.
- `compilable()` wrote an environment out as `{…}` in math, where a brace is an
  Ord atom: `$a{-}b$` sets the sign tight where the source set it as a binary
  operator, and the page changed. In math the group is now
  `\begingroup … \endgroup`, which is what `\begin{x}` opens.
- An environment the document hangs a hook on (`\AddToHook{env/x/begin}`, and
  the four of etoolbox) is no longer expanded under `writable=True`: written
  out as a brace it took the hook's code away with it, silently.

Both `compilable()` fixes were measured against pdflatex, before and after,
pixel for pixel.

## [0.6.1] — 2026-09-27

### Fixed

- A conditional on a parameter was decided in the body of a definition the
  tokeniser does not recognise. The bodies of `\csdef` and `\newrobustcmd`
  (etoolbox), `\cs_new:Npn` and `\cs_new_protected:Npn` (expl3) or
  `\newtcolorbox` read like text, where `\ifstrempty{#1}` was false and
  `\IfValueTF{#1}` true whatever the use passes, and `compilable()` wrote the
  branch it had chosen: `\csdef{Fill}#1{\ifstrempty{#1}{(empty)}{#1}}` became
  `\csdef{Fill}#1{#1}`, and the document lost its “(empty)”. A test that holds a
  parameter, `#1` or `##1`, is no longer decided, in any body; nor is an
  `\ifnum` whose second number a parameter goes on (`\ifnum 1<2#1`). Found by
  the bench of the Stack Overflow question 1509799.
- `compilable()` lost the `\ignorespacesafterend` of an environment. Written as
  `}`, its `\end` no longer ignored the spaces after it —
  `\newenvironment{tag}{[}{]\ignorespacesafterend}` gave “A [x] b.” for
  `A \begin{tag}x\end{tag} b.`, where LaTeX prints “A [x]b.” — and the global
  flag it sets, left in the braces, made the next `\end{…}` of the document eat
  the spaces after it. An `\ignorespacesafterend` that ends the environment
  moves after the brace, as `\ignorespaces`; `expand(tex, writable=True)` leaves
  unexpanded an environment that sets it anywhere else, and `compilable()` warns
  about one in a view not built so. The `\@doendpe` the same rewriting was
  thought to lose — no indent after an environment that ends on a list or a
  `center` — crosses the braces since LaTeX 2024-11-01; it is only lost with an
  older kernel.
- `compilable()` wrote out the `-NoValue-` of a missing optional argument passed
  on to a command that stays — of a package, of expl3, or kept by `keep`. It is
  text there, not ltcmd's marker: with
  `\NewDocumentCommand{\opt}{o m}{#2 \ShowOpt{#1}}`, `\opt{a}` became
  `a \ShowOpt{-NoValue-}`, and the `\tl_if_novalue:nTF` of `\ShowOpt` printed
  “[-NoValue-]” instead of “[none]”. `expand(tex, writable=True)` now leaves such
  a use unexpanded, with its macro — `\opt[b]{c}` still expands. For an
  environment, every use stays: its `\begin` is in the view whether expanded or
  not, and a script that removes the definitions of what was expanded (the
  answer to question 1509799) must keep the definition of any `\begin` left.
  A `-NoValue-` that a decided `\IfValueTF` tests, or that sits in a branch it
  discards, still expands. `compilable()` warns about such uses in a view not
  built so.

## [0.6.0] — 2026-09-27

### Added

- `invalid-in-math`: a command LaTeX refuses in math mode, `\item` and
  `\circle` — the two it guards with `\@inmatherr` in `latex.ltx`, so an error
  of its own and not a matter of taste. A `$` is an opening and a closing at
  once: a forgotten one does not leave math open where it was forgotten, it
  pairs with the next `$`. Forget two and the count is even again, the prose
  between them is read as math, and nothing was reported although the file does
  not compile — `Command \item invalid in math mode`. The diagnostic lands on
  the `\item`, as TeX's does, and points at the `$` that opened the math, which
  TeX never says.
- `ExpandedFile.compilable(edits=())`: the expanded view written back as a
  source TeX compiles into the same document. The view keeps, for the analysis,
  what TeX would run twice or read otherwise: `\begin{env}` around the code it
  inserted, both branches of the conditionals it decided, `-NoValue-` written
  out — which is not ltcmd's marker, so that `\IfValueTF{-NoValue-}` took the
  other branch. Written back, a user environment becomes a group, a decided
  conditional with arguments the inside of its branch taken, and the branch of
  an `\@ifstar` the use did not take goes. `edits` apply with it, to remove the
  definitions of what was expanded for instance. Checked by compiling: the
  documents of the Stack Overflow question 1509799, and TeX Live's
  `scalerel.tex` (17 pages) and `section-doc.tex` (9 pages), give the same PDF,
  text and pixels.
- `expand(tex, keep=…)` leaves the macros and environments it names as they
  are, and `expand(tex, writable=True)` the bodies TeX would read otherwise in
  the document: under `\makeatletter`, `\@title` is one command in the body,
  `\@` and “title” once written out. `compilable()` warns in the log when a view
  not built so writes one.
- `SignatureRegistry.open_group()`, `close_group()`, `dissolve_group()`,
  `globally()` and `depth`: the save stack of TeX's groups (see below).
- `characters.is_control_word(name)`: does TeX skip the blanks after `\name`?

### Fixed

- A definition in the body of a macro was learned when that macro was
  defined. `\newcommand{\setauthor}[1]{\renewcommand{\theauthor}{#1}}` turned
  every `\theauthor` of the document into `#1`, before `\setauthor{Alice}` as
  after, and the view no longer compiled; `\newcommand{\inner}[1]{#1 ##1}` in the
  body of `\makeinner` gave `B #1` for `\inner{B}`. It is learned where the
  body is used, by the expanded view, and a use that follows `\setauthor{Alice}`
  waits for the pass where the `\renewcommand` has been read: “After: Alice.”,
  as TeX prints. On the corpus, the same cause had `\xdef\@devoirdate{#4}` in
  `\devoirlibre` erase the default of `\@devoirdate`, and `\let\par\relax` in a
  helper strip `\par` of its signature for the whole document.
- A definition outlived its group. `{\renewcommand{\x}{B}\x}\x` read `B` twice
  where TeX prints “BA”. It ends with its braces, its environment, its math or
  its `\begingroup`, and a file included there defines inside the group;
  `\gdef`, `\xdef` and `\global` outlive them all. The braces of an argument
  undo nothing — TeX strips them before running the code, and
  `\AtBeginDocument{\renewcommand…}` holds for the document —, nor does
  `\end{document}`.
- The view lost the space after a use whose body ends on a control word:
  `\degree{20} C` printed “20°C”, `\shout{loud} words` “loudwords”, and a
  `\begin{remark}` at the end of its line, with a begin code ending on
  `\itshape`, “Remark.Words”. TeX had read that blank as a space before the
  body ran; the body now writes `{}` after a control word that reads nothing
  after it. Not after one that looks ahead (`\item`, `\ignorespaces`), nor after
  `\begin{env}` when `\newenvironment{env}[1][d]` looked for its optional
  argument there and skipped the blanks.
- The view turned into a space the line ending TeX drops after a use without
  argument: `\pkg` at the end of a line, then `C.`, printed “scalerel C.” for
  “scalerelC.”, and changed 2 pages of TeX Live's `scalerel.tex`. The body
  writes a `%` before that line ending, which keeps the lines of the source. The
  same after a use that ends on an argument written without braces, `\twice\LaTeX`.
- A boolean set in the second argument of an unknown command was taken as set
  for sure, then undone at its brace: `\DeclareOptionX{bloc}{\AMC@qbloctrue}`
  left `\ifAMC@qbloc` false, where TeX has it true when the option is given. Its
  value is now unknown, as it already was in the first argument. On the corpus,
  59 conditionals of automultiplechoice are no longer decided.
- `to_text` glued a footnote to the word before it: `point.\footnote{See…}`
  gave “point.See”, one spelling mistake and one broken sentence per note. A
  note (`\footnote`, `\footnotetext`, `\marginpar`, `\marginnote`, `\todo`) now
  comes out as a paragraph of its own at the next break, where it keeps its
  positions.
- `to_text` printed the keys of `\eqref`, `\vref`, `\citeauthor`, `\citeyear`,
  `\footcite` and `\bibitem` (“As in eq:rest”). They are declared (varioref,
  natbib and biblatex citations, with their star) and their keys are names, not
  text: `check` no longer takes the `_` of `\eqref{eq_a}` or `\bibitem{k_84}`
  for a subscript outside math.
- `to_text` kept the formula of `\ensuremath{…}` with `math="skip"`.
- `to_text` kept the blank after a control word, which TeX skips: `c\oe ur`
  gave “cœ ur”, `Stra\ss e` “Straß e”, and `\LaTeX is` hid the “LaTeXis” the
  PDF shows. The same after a comment, which takes its line ending with it.
  `\og` and `\fg` bring their no-break space, as babel-french does, and
  `\hfill`, `\hspace` still part the words around them.
- `\"\i` and `\'\i` gave a dotless ı and a combining accent, not “ï” and “í”.

### Changed

- `to_text` gives a reference a stand-in of the kind TeX prints, rather than
  nothing: `\ref`, `\pageref`, `\vref`, `\cref` “1”, `\eqref` “(1)”, the
  citations “[1]”, `\citeyear` “1”. “Figure~\ref{fig:a} and” read “Figure  and”,
  and “Einstein~\cite{e05}.” “Einstein .”: two false positives for a grammar
  checker in every such sentence.

## [0.5.1] — 2026-09-27

### Fixed

- The server counts columns in the unit the client chose when it started, not
  always in UTF-16. pygls takes the client's first choice: UTF-16 for VS Code,
  which offers nothing else, but UTF-8 for Neovim and Helix, and UTF-32 for
  Emacs. In Neovim the underline started a place early for every `é` before it
  on the line, and the quick fixes of 0.5.0 edited the wrong place: closing
  `Réponse été déjà : $x+1` gave `Réponse été déjà :$ $x+1`. Emacs was wrong
  only past the basic plane, on a `𝔸` or an emoji. VS Code was never affected.
  `diagnose` and `code_actions` take the unit as `encoding`, UTF-16 by default.
- Searches through the interactive `kpsewhich` are asked one question at a
  time. That session answers one line per name, so two threads asking at once
  read each other's answers: one gave the session up, the other wrote to a pipe
  that had just been closed, and `ValueError: write to closed file` — which is
  not an `OSError` and so was caught nowhere — stopped the analysis. A language
  server analyses several open documents in parallel threads, which is where it
  showed. `ValueError` is caught too, and the plain call answers instead.

### Changed

- The README gives the lines that start the server in Neovim, Emacs (Eglot)
  and Helix, instead of saying there was nothing to configure. They were tried
  as written, quick fixes included, in Neovim 0.12, Emacs 30 and 31 with and
  without AUCTeX, and Helix 25.07. The Emacs lines hook both `LaTeX-mode`,
  AUCTeX's, and `latex-mode`, the one Emacs comes with: hooked on the first
  alone, an Emacs without AUCTeX never started the server.

## [0.5.0] — 2026-09-27

### Added

- **Quick fixes.** A diagnostic that knows how to repair itself carries the
  repair as edits, `repairs`, and not only as a sentence. In an editor, ⌥⌘. on
  the place at fault closes the `$`, the brace, the bracket or the environment,
  or removes the brace too many — `textDocument/codeAction` on the server side,
  `code_actions(text, uri, span)` for whoever wants it in Python.
- `Repair(start, end, text)`, the same three fields as an `Edit`, which is what
  applies it.

Five codes carry a repair: `unclosed-math`, `unclosed-brace`,
`unclosed-bracket`, `unclosed-environment` and `extra-brace`. The others
describe a mistake whose repair is anyone's guess — an `\item` outside a list
does not say where the list should open — and offer nothing rather than guess.

Three rules, each one a way of not making the source worse than it was. A
closing lands at the end of what is written before the cut: never on the blank
line that cuts a paragraph, which would stop being blank and weld two
paragraphs into one, and never before the opening it closes. An info never
carries a repair, because it reports LaTeX that is valid —
`\newcommand{\beq}{\begin{equation}}` is how that kind of macro is written, and
closing it inside the definition would break it. And what a macro body wrote
carries none either: the place to repair is the definition, which the document
does not own.

A test applies every repair and checks the diagnostic is gone.

## [0.4.3] — 2026-09-27

### Changed

- The client's README says where the extension applies: installed for the user,
  every window has it, but one already open keeps the extension host it started
  with, profiles carry their own extensions, and in a dev container or on a
  remote it runs on that side — where the files it reads live, so the server
  has to be installed there too. A release is what carries a README to PyPI.

## [0.4.2] — 2026-09-27

### Fixed

- The server logs the traceback of what it could not analyse, not only the name
  of the document: a server that swallows the reason is a server nobody can
  fix. The editor shows it in its output channel.
- The VS Code client declares what it does in an untrusted workspace. Without
  that declaration VS Code disabled it there and nothing was underlined, with
  no message. The command that starts the server is now taken from the user
  settings only, never from a workspace one has not approved.
- The client restarts even when the previous server never started: stopping a
  client in that state raises, and the restart stopped there.

### Changed

- The README no longer promises “every mistake at once” without a word on what
  an unmatched opening swallows. Independent mistakes are all reported; inside
  a `$` left open, an `\item` is math, not an `\item` out of place, and
  reporting it would be reporting the same mistake twice. In an editor the next
  one appears as soon as the first is corrected.

## [0.4.1] — 2026-09-27

### Fixed

- `latexdetok-lsp` without the `lsp` extra says what to install instead of
  showing a traceback about `lsprotocol`. An entry point cannot depend on an
  extra: `pip install latexdetok` installs the command all the same, and an
  editor that finds that one on its `PATH` — before the environment the server
  really lives in — failed with a stack trace naming a module nobody had asked
  for.

## [0.4.0] — 2026-09-27

### Added

- A **language server**: `pip install "latexdetok[lsp]"` installs
  `latexdetok-lsp`, which speaks the protocol on its standard input and
  underlines the buffer as it is typed. A command answers about the file that
  was saved; the server answers about what is being written — 14 to 76 ms a
  check, against some 600 ms for a fresh process, which is the whole reason it
  is a server. Settings travel in `initializationOptions`: `language`,
  `followInputs`, `expand`.
- A client for VS Code, in `editors/vscode/`: it starts the server and hands it
  the buffer, and does nothing else. Not on the marketplace — `npm install`,
  `npx @vscode/vsce package`, `code --install-extension`. Any other LSP editor
  points its own client at `latexdetok-lsp`, over stdio.
- `split_lines(text)`, beside `decode_lines(data)`: the lines of a text as
  written, cut where a file is cut. An editor holds a string, not bytes.

`pygls` is the only dependency the package has ever taken, and only for the
server: the core stays on the standard library, and whoever does not want a
server does not carry it.

## [0.3.0] — 2026-09-27

### Added

- `latexdetok check -` reads the document from the standard input, and
  `--stdin-filename PATH` says which file those bytes are the content of: its
  folder is where the inclusions are looked for, and its name is what the
  diagnostics carry. An editor can now have the buffer checked — what is being
  typed, before it is saved — through any linter bridge, without an extension
  of its own.
- `TexFile(lines, path=…)`: lines held in memory that say which file they are
  the content of. Same thing in the process: the lines given are the ones read,
  and the path only says where the neighbours are.
- `decode_lines(data, encoding=None)`, the reading of bytes that `read_lines`
  now goes through. A file and a buffer give the same lines, endings included,
  or an editor would be checking another document than the one on disk.

## [0.2.0] — 2026-09-26

### Added

- `TexFile.text_between(start, end)`: the exact source of any span, line
  endings as written — a diagnostic's, an `Expansion`'s, or one that
  `source_span` brings back from the expanded view. `raw_text(node)` is that
  text between the positions of the node.
- `ExpandedFile.source_text(node)`: what produced a node of the expanded view,
  as the user typed it, where `raw_text(node)` is the text of the view.
- `TexCommand.bare`: the command is the argument of another one — taken as a
  plain token (`\section` in `\let\titre\section`, `\demi` in `\frac\demi x`)
  or alone in its braces (`\titleformat{\section}`) — and reads none of its own
  where it is written.

### Fixed

- `get_commands_arguments` gave a command left bare the element that follows
  it, as it does for an unknown command: `\let\titre\section` followed by
  `\newcommand` gave `\section` the `\newcommand`, `\def\vect#1{…}` gave `\vect`
  the parameter text `#1`, and `\let\mm\marginpar` before a blank line gave
  `\marginpar` the paragraph. Such a command now comes alone, `nargs` or not.
- `get_commands_to_next` and `get_lines_to_next` took a command left bare for a
  call: `\titleformat{\section}` in a preamble started a piece. It now neither
  starts one nor ends one.
- `ExpandedFile.source_span` placed the two ends of a node apart. A text that
  starts or ends on an argument cut its use in two (`x\id{ab` without its brace,
  `p_i}{p_j` without its command); for a macro that writes its arguments back in
  another order (`#2#1`), the span ended before it started; for an argument
  that the end code of an environment writes again, it ran from the `\begin` to
  the `\end`. It now covers what produced each piece of the node, uses whole:
  on 1.1 million nodes of expanded views, 2,114 spans grow to their whole use,
  and nothing else changes.

### Changed

- `get_commands_arguments` gives a known command whose signature has no
  argument (`\maketitle`, `\omega`, a `\newcommand{\R}{x}`) alone, as its
  documentation said: it came with the next element, as if it were unknown.
  `nargs` still takes the following elements on demand.

## [0.1.2] — 2026-09-26

### Fixed

- `TexFile.encoding` and `read_lines` said `utf-8-sig` for every UTF-8 file:
  writing the source back with it, as the README does, added a byte order mark
  the file never had. They now say `utf-8`, and `utf-8-sig` only for a file that
  starts with the mark, whether UTF-8 was found or forced.
- `\r\n` line endings came back as `\n`: `rewrite` gave a Windows file back with
  Unix line endings. `TexFile.lines` and `read_lines` now keep the line endings
  as written — `\r\n`, a lone `\r`, even mixed — so that `rewrite` and
  `raw_text()` give the source byte for byte. The tree, the positions, the
  diagnostics, `check`, `to_text` and the expanded view are those of the same
  file in `\n`, checked on 1,181 files and their copies in each ending.
- Lines given as a list with `\r\n` endings: a verbatim kept its `\r`, and the
  expanded view could differ from that of the same lines in `\n`.
- A column beyond the text of a line no longer cuts a `\r\n` in two in `rewrite`
  and `raw_text()`: it designates the end of the line.
- The expanded view was cut into lines where `str.splitlines` cuts: also at a
  form feed, at `\x85` — a cp1252 `…` read as Latin-1 — and at `\x0b`,
  `\x1c`–`\x1e`, `\u2028` and `\u2029`, which TeX and `read_lines` read inside
  the line. Every position after one of them led to the wrong place in the
  source, and one at the end of a line gave the view a blank line: `check` could
  report a `$` never closed in a file that compiles. The view is now cut at its
  line endings alone, like the source.
- The README and the examples write the edited source with `newline=""`, without
  which Windows turns every `\n` into `\r\n`.

### Changed

- `str()`, `content()`, the content of a verbatim and the expanded view end
  their lines in `\n` whatever the file's: they are what the package writes,
  where `lines`, `raw_text()` and `rewrite` are what the file holds.
- `FALLBACK_ENCODINGS` is `("utf-8", "latin-1")`; `characters.index_in_line`
  places a column in a line whatever its ending.

## [0.1.1] — 2026-09-26

### Added

- The `latexdetok` command, installed with the package: `latexdetok check
  cours.tex` does what `python -m latexdetok check` does, and `uvx latexdetok`
  or `pipx install latexdetok` now work.
- The README sets the message of `pdflatex` against the one of `latexdetok
  check`, on the same faulty file; a test reruns the latter.

## [0.1.0] — 2026-09-23

First public release. The tokeniser was rewritten from a private 2018 module,
keeping the tree model and the public API.

### Added

- `TexFile`: a `.tex` file read into a tree of groups, environments, math,
  verbatim and comments, every element carrying its exact position. `str()`
  rewrites the source byte for byte.
- Tolerance: whatever does not match is read flat and reported in
  `diagnostics`, never refused.
- `check` and `python -m latexdetok check`: 26 diagnostics of structure and of
  meaning, with the opening at fault, the fix, and every mistake at once.
  Compiler-style output, `--json`, exit code 1 on an error.
- Signatures: the LaTeX2e kernel binds its arguments, a hand-written table
  covers the common packages, and the definitions of the file (`\newcommand`,
  `\def`, `\NewDocumentCommand`, `\newenvironment`…) are learned while reading.
- Catcodes followed group by group (`\makeatletter`, `\catcode`,
  `\ExplSyntaxOn`), and inclusions looked for the way TeX does (the folder,
  then `kpsewhich`).
- `expand`: a view where the user's macros are replaced by their bodies, every
  node tied to what produced it in the source; the conditionals that can be
  decided without compiling keep both their branches.
- `to_text`: the typeset prose of a document, accents included, every character
  keeping its node and its position.
- `Edit`, `corrected`, `rewrite`: a modified output drawn from the analysis,
  the rest of the source identical byte for byte.
- `outline` and `html_page`: the frame of a long document.
- Translatable messages (`set_language`, `LATEXDETOK_LANG`), English and
  French; the diagnostic codes stay in English and do not move.
- A mypyc build of the core (`scripts/compile.py`), twice as fast, used only
  when it matches the sources.
