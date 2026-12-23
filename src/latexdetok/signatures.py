"""Signatures of commands and environments, in the format of `\\NewDocumentCommand`.

Why that format: it is the kernel's own since 2020 (ltcmd, the former xparse).
Signatures declared by the kernel and by the user therefore read as they stand,
with no translation table. `\\section` is written `s o m`: a possible star, one
optional argument, one mandatory.

Argument types. Every ltcmd type is recognised when reading, but only
`m o O t v r R d D` serve to bind arguments in the tree. The others
(`e E u l b g G`) stop the binding: better to bind nothing than to bind wrong.
The star `s` is only understood at the head, where the tokeniser glues it to the
name (`\\section*`).

Tables, loaded in this order, the last one winning:

- `data/kernel-harvested.txt`: produced by `scripts/harvest.py` from the TeX
  Live sources (math symbols and accents, commands declared with their
  signature);
- `data/kernel.txt`: written by hand — the LaTeX2e kernel and the standard
  classes, wherever the harvest cannot see the signature (`\\@ifstar`,
  `\\@ifnextchar` do not read);
- `data/packages.txt`: outside the kernel, the signatures of the common
  packages, written by hand. The `.sty` of the distribution are not read: their
  interfaces are declared through code, and reading them invents names and loses
  kernel signatures (see `resolution`);
- `data/verbatim.txt`: outside the kernel, the commands and environments of
  packages whose content must be read without analysis (`\\url`, `minted`…),
  failing which one `%` or one `{` of code breaks the structure of the whole
  file.

The format of a line: name, mode, signature (`-` if empty; `verbatim` for an
environment read without analysis). `\\name` for a command, `{name}` for an
environment; a line starting with `#` is a comment.

Not every argument is typeset. `\\textcolor{red}{word}` prints “word”, and which
argument is a colour, a length, a name or a file is known argument by argument,
not command by command. A `-` before the type says it: `\\textcolor` is
`o -m m`. The mark is ours, not ltcmd's: it changes nothing to the reading, only
what `text` renders, and `spec` leaves it out, so that a signature shown to the
user stays one `\\NewDocumentCommand` accepts. Without it an argument is typeset,
which is how a table written before the mark reads. The macros of the document
get it from their body (see `definitions`).

The registry also keeps the bodies of the user's macros (`Macro`) and the code
of environments (`EnvironmentMacro`), which `expansion` expands: a signature
says how to read a use, a body what it becomes. It also follows the value of
the booleans of `\\newif` (`Boolean`), which the tokeniser keeps up to date as
reading goes on.

Groups. TeX undoes a definition at the end of the group that made it, unless it
is global: `{\\renewcommand{\\x}{B}\\x}\\x` prints “BA”. The registry keeps a save
stack, as TeX does: the tokeniser opens a level for every group that TeX closes
by restoring (`open_group`), and at its end the names defined there get back
what they stood for (`close_group`); a definition made in `globally()` outlives
every level. A group that never closes (`dissolve_group`) hands its saved names
to the one around it, where TeX leaves them.
"""

from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from enum import StrEnum
from functools import cache
from importlib.resources import files
from typing import Self

from latexdetok.catcodes import CatcodeTable

__all__ = [
    "ArgumentSpec",
    "Boolean",
    "CommandSignature",
    "Delegation",
    "EnvironmentMacro",
    "EnvironmentSignature",
    "Macro",
    "Mode",
    "SignatureRegistry",
    "parse_spec",
    "read_declaration",
]

# Through the package, not through `__file__`: compiled, this module lives in `_mypyc/` (see `compilation`).
DATA = files("latexdetok") / "data"  # a Traversable: in a zip archive, the files are not on disk
# The last definition wins: the primitives first, which LaTeX redefines (`\input`, `\end`).
TABLES = ("primitives.txt", "kernel-harvested.txt", "kernel.txt", "packages.txt", "verbatim.txt")

# Types whose binding is understood; the others stop it.
BOUND_KINDS = frozenset("mOotvrRdDl")
MANDATORY_KINDS = frozenset("mvrR")


class Mode(StrEnum):
    """The mode where a command means something: the meaning diagnostics use it (see `semantics`)."""

    TEXT = "text"
    MATH = "math"
    ANY = "any"


@dataclass(frozen=True, slots=True)
class ArgumentSpec:
    """One argument: its ltcmd type, and what makes it precise."""

    kind: str
    long: bool = False
    default: str | None = None  # O{…}, R()…{…}, D()…{…}
    delimiters: str = ""  # r() → "()", t= → "="
    typeset: bool = True  # False for `-m`: a name, a length, a colour… (see the module header)

    @property
    def mandatory(self) -> bool:
        return self.kind in MANDATORY_KINDS

    @property
    def bound(self) -> bool:
        return self.kind in BOUND_KINDS

    @property
    def opener(self) -> str:
        """The character that announces the argument: `[` for `o`, `(` for `r()`…"""
        if self.kind in "oO":
            return "["
        return self.delimiters[:1]

    @property
    def closer(self) -> str:
        if self.kind in "oO":
            return "]"
        return self.delimiters[1:2]

    def __str__(self) -> str:
        delimiters = f"{{{self.delimiters}}}" if self.kind in "eEu" else self.delimiters
        text = ("+" if self.long else "") + self.kind + delimiters
        return text if self.default is None else f"{text}{{{self.default}}}"


def _skip_spaces(spec: str, index: int) -> int:
    # ltcmd allows spaces between a type and its parameters: `O { \\@currname }`.
    while index < len(spec) and spec[index].isspace():
        index += 1
    return index


def _braced(spec: str, index: int) -> tuple[str, int]:
    """The content of the group `{…}` starting at `index`, and the index that follows it."""
    index = _skip_spaces(spec, index)
    if index >= len(spec) or spec[index] != "{":
        raise ValueError(f"signature {spec!r}: a brace was expected at {index}")
    depth = 0
    for position in range(index, len(spec)):
        if spec[position] == "{":
            depth += 1
        elif spec[position] == "}":
            depth -= 1
            if depth == 0:
                return spec[index + 1 : position], position + 1
    raise ValueError(f"signature {spec!r}: unclosed brace")


def _token(spec: str, index: int) -> tuple[str, int]:
    """One token: a character, or a control sequence `\\name`."""
    index = _skip_spaces(spec, index)
    if index >= len(spec):
        raise ValueError(f"signature {spec!r}: a token was expected at the end")
    if spec[index] == "\\":
        end = index + 1
        while end < len(spec) and spec[end].isalpha():
            end += 1
        return spec[index : max(end, index + 2)], max(end, index + 2)
    return spec[index], index + 1


def parse_spec(spec: str) -> tuple[bool, tuple[ArgumentSpec, ...]]:
    """`(starred, arguments)` of an ltcmd signature; raises `ValueError` if unreadable."""
    arguments: list[ArgumentSpec] = []
    unprinted: set[int] = set()
    starred = False
    index = 0
    while index < len(spec):
        char = spec[index]
        if char.isspace():
            index += 1
            continue
        long, typeset = False, True
        while char in "+-!>=":
            if char == "+":
                long = True
            elif char == "-":
                typeset = False
            index += 1
            if char in ">=":
                # Processor (`>{\SplitList{,}}`) or key (`={name}`): no effect on the reading.
                _, index = _braced(spec, index)
            if index >= len(spec):
                raise ValueError(f"signature {spec!r}: a type was expected after a prefix")
            char = spec[index]
        if not typeset:
            unprinted.add(len(arguments))
        kind = char
        index += 1
        if kind in "mvlbog":
            arguments.append(ArgumentSpec(kind, long))
        elif kind == "s":
            if arguments or starred:
                arguments.append(ArgumentSpec("t", long, delimiters="*"))
            else:
                starred = True
        elif kind in "OG":
            default, index = _braced(spec, index)
            arguments.append(ArgumentSpec(kind, long, default=default))
        elif kind == "t":
            token, index = _token(spec, index)
            arguments.append(ArgumentSpec(kind, long, delimiters=token))
        elif kind in "rRdD":
            opener, index = _token(spec, index)
            closer, index = _token(spec, index)
            default = None
            if kind in "RD":
                default, index = _braced(spec, index)
            arguments.append(ArgumentSpec(kind, long, default=default, delimiters=opener + closer))
        elif kind in "eE":
            tokens, index = _braced(spec, index)
            if kind == "E":
                _, index = _braced(spec, index)
            arguments.append(ArgumentSpec(kind, long, delimiters=tokens))
        elif kind == "u":
            index = _skip_spaces(spec, index)
            tokens, index = _braced(spec, index) if spec[index : index + 1] == "{" else _token(spec, index)
            arguments.append(ArgumentSpec(kind, long, delimiters=tokens))
        else:
            raise ValueError(f"signature {spec!r}: unknown argument type {kind!r}")
    if unprinted:
        arguments = [
            replace(argument, typeset=position not in unprinted)
            for position, argument in enumerate(arguments)
        ]
    return starred, tuple(arguments)


@dataclass(frozen=True, slots=True)
class CommandSignature:
    """The signature of a command; `name` without backslash or star."""

    name: str
    arguments: tuple[ArgumentSpec, ...] = ()
    starred: bool = False
    mode: Mode = Mode.ANY

    @classmethod
    def from_spec(cls, name: str, spec: str, mode: Mode = Mode.ANY) -> Self:
        starred, arguments = parse_spec(spec)
        return cls(name, arguments, starred, mode)

    @property
    def spec(self) -> str:
        return " ".join((["s"] if self.starred else []) + [str(argument) for argument in self.arguments])

    @property
    def verbatim(self) -> bool:
        """The first argument is read without analysis (`\\verb|…|`, `\\url{…}`)."""
        return bool(self.arguments) and self.arguments[0].kind == "v"


@dataclass(frozen=True, slots=True)
class EnvironmentSignature:
    """The signature of an environment: its arguments are its first children."""

    name: str
    arguments: tuple[ArgumentSpec, ...] = ()
    verbatim: bool = False
    mode: Mode = Mode.ANY

    @classmethod
    def from_spec(cls, name: str, spec: str, mode: Mode = Mode.ANY) -> Self:
        if spec == "verbatim":
            return cls(name, (), verbatim=True, mode=mode)
        _, arguments = parse_spec(spec)
        return cls(name, arguments, mode=mode)

    @property
    def spec(self) -> str:
        return "verbatim" if self.verbatim else " ".join(str(argument) for argument in self.arguments)


def read_declaration(line: str) -> CommandSignature | EnvironmentSignature | None:
    """The signature a line of a table declares; None for a comment or a blank line.

    Raises `ValueError` for a line that cannot be read.
    """
    text = line.strip()
    if not text or text.startswith("#"):
        return None
    parts = text.split(None, 2)
    if len(parts) < 2:
        raise ValueError(f"“name mode signature” expected, read {text!r}")
    name, mode_name = parts[0], parts[1]
    spec = parts[2] if len(parts) == 3 and parts[2] != "-" else ""
    if mode_name not in Mode:
        raise ValueError(f"mode {mode_name!r}: one of {', '.join(Mode)} expected")
    mode = Mode(mode_name)
    if name.startswith("{") and name.endswith("}") and len(name) > 2:
        return EnvironmentSignature.from_spec(name[1:-1], spec, mode)
    if name.startswith("\\") and len(name) > 1:
        return CommandSignature.from_spec(name[1:], spec, mode)
    raise ValueError(f"name {name!r}: `\\name` or `{{name}}` expected")


@dataclass(frozen=True, slots=True)
class Delegation:
    """The signature of a macro that lets another one read its arguments.

    `\\newcommand{\\rmqphys}{\\@ifstar{…}{\\@rmqphys}}`: `\\rmqphys` reads the star
    (`starred`) or a `[` (`arguments`), then whatever `\\@rmqphys` reads
    (`target`). The target's signature is looked up at the use, not at the
    definition: a helper is often defined after the macro that calls it.
    """

    name: str
    target: str
    arguments: tuple[ArgumentSpec, ...] = ()
    starred: bool = False


@dataclass(frozen=True, slots=True)
class Macro:
    """The body of a user macro, so that it can be expanded (see `expansion`).

    `parameters` only holds `m`, `o`, `O{default}` and `t`: what substituting
    `#1`…`#9` can render. A missing `o` becomes `-NoValue-`, a `t` or the leading
    star (`starred`, then `#1`) becomes `\\BooleanTrue` or `\\BooleanFalse`, which
    `\\IfValueTF` and `\\IfBooleanTF` can then decide (see `conditions`). `body` is
    the text of the body; `catcodes`, the table it was read under. TeX cuts a
    body into tokens at definition time: written under `\\makeatletter`,
    `\\@titre` is one single command there, even when used where `@` is not a
    letter. The expanded view therefore re-reads the body under that table.

    A macro that tests what follows (`\\@ifstar{A}{B}`, see `Delegation`) has two
    branches: `body` is `A`, taken with the star or the optional argument,
    `otherwise` is `B`. The use says which one, since its signature read the star
    or the bracket.

    `alias`: `\\let\\A\\B` with `\\B` a command known without a body — the
    kernel's, a primitive, a package's. TeX gives `\\A` the meaning `\\B` has at
    that moment, which no later redefinition of `\\B` changes. The body is then
    `\\B`, which replaces the name `\\A` alone, its arguments left where they are,
    and is never expanded again: after `\\let\\ldotsORIG\\ldots`,
    `\\renewcommand{\\ldots}{\\ldotsORIG\\xspace}` writes the kernel's `\\ldots`,
    where expanding it once more would make the new one call itself.
    """

    name: str
    parameters: tuple[ArgumentSpec, ...]
    body: str
    catcodes: CatcodeTable
    otherwise: str | None = None
    starred: bool = False
    alias: bool = False


@dataclass(frozen=True, slots=True)
class EnvironmentMacro:
    """The begin and end code of a user environment (see `Macro`).

    `\\newenvironment` only gives its arguments to the begin code;
    `\\NewDocumentEnvironment` gives them to the end code too (`end_arguments`).
    """

    name: str
    parameters: tuple[ArgumentSpec, ...]
    begin: str
    end: str
    catcodes: CatcodeTable
    end_arguments: bool = False


@dataclass(frozen=True, slots=True)
class Boolean:
    """A boolean of `\\newif` (`prof` for `\\ifprof`) and its value; None when it cannot be known."""

    name: str
    value: bool | None


# Depth of delegation beyond which we give up (and which stops loops).
MAX_DELEGATION_DEPTH = 8

Definition = CommandSignature | EnvironmentSignature | Delegation | Macro | EnvironmentMacro | Boolean
# ("define", definition) or ("forget", command name), and whether it was made globally.
JournalEntry = tuple[str, Definition | str, bool]
# What a definition saves on the stack: a command, an environment or a boolean, by name.
SavedKey = tuple[str, str]


@dataclass(frozen=True, slots=True)
class _Saved:
    """What a name stood for before a local definition changed it: the end of the group puts it back.

    A command has a signature or a delegation (`signature`), and perhaps a body
    (`macro`); an environment a signature and perhaps its code; a boolean exists
    or not (`boolean`, its value in a 1-tuple).
    """

    kind: str
    name: str
    signature: CommandSignature | Delegation | EnvironmentSignature | None = None
    macro: Macro | EnvironmentMacro | None = None
    boolean: tuple[bool | None] | None = None


def _kind(definition: Definition) -> str:
    if isinstance(definition, CommandSignature | Delegation | Macro):
        return "command"
    if isinstance(definition, Boolean):
        return "boolean"
    return "environment"


class SignatureRegistry:
    """Signatures known by name.

    Every analysis works on its own copy (`SignatureRegistry.kernel()`), which
    the definitions read in the file enrich without touching the tables. A
    command has a signature or a delegation, and sometimes a body (`macro`): any
    new signature for a name forgets its body, which the definition then gives
    back if it has one. `record()` notes what changes during a block, so that it
    can be replayed without re-reading the file that defined it (see
    `resolution`).

    The save stack (see the module header) holds, per open group, the names
    defined there and what they stood for before; nothing else pays for it.

    A copy shares the tables of its original until one of the two writes, and
    only then copies them (`_own`): most of the time spent on a short formula
    went to copying 2,500 names it never redefined. One copy at the first write,
    rather than a layer looked up before the kernel's: a layer would need marks
    for the names forgotten, and every lookup would pay for it. Whatever writes
    in a table therefore calls `_own` first.
    """

    def __init__(self) -> None:
        self._commands: dict[str, CommandSignature] = {}
        self._delegations: dict[str, Delegation] = {}
        self._macros: dict[str, Macro] = {}
        self._environments: dict[str, EnvironmentSignature] = {}
        self._environment_macros: dict[str, EnvironmentMacro] = {}
        self._booleans: dict[str, bool | None] = {}
        # A journal, and the depth of the stack when it started.
        self._journals: list[tuple[list[JournalEntry], int]] = []
        self._saves: list[dict[SavedKey, _Saved]] = []
        # Inside `globally()`: the definitions outlive every group.
        self._global = 0
        # The tables may be another registry's too: to be copied before writing.
        self._shared = False

    @classmethod
    def kernel(cls) -> "SignatureRegistry":
        return _kernel_registry().copy()

    def copy(self) -> "SignatureRegistry":
        """An independent registry: what one defines, the other never sees."""
        registry = SignatureRegistry()
        registry._commands = self._commands
        registry._delegations = self._delegations
        registry._macros = self._macros
        registry._environments = self._environments
        registry._environment_macros = self._environment_macros
        registry._booleans = self._booleans
        registry._shared = self._shared = True
        return registry

    def _own(self) -> None:
        """Before any write: tables of its own, if they are still shared."""
        if not self._shared:
            return
        self._commands = dict(self._commands)
        self._delegations = dict(self._delegations)
        self._macros = dict(self._macros)
        self._environments = dict(self._environments)
        self._environment_macros = dict(self._environment_macros)
        self._booleans = dict(self._booleans)
        self._shared = False

    def command(self, name: str) -> CommandSignature | None:
        return self._resolve(name, MAX_DELEGATION_DEPTH)

    def _resolve(self, name: str, depth: int) -> CommandSignature | None:
        signature = self._commands.get(name)
        if signature is not None:
            return signature
        delegation = self._delegations.get(name)
        if delegation is None or depth == 0:
            return None
        target = self._resolve(delegation.target, depth - 1)
        if target is None:
            return None
        # A star the target reads after what the macro has already read is no longer at the head: `t*`.
        star = (ArgumentSpec("t", delimiters="*"),) if target.starred else ()
        return CommandSignature(
            name,
            delegation.arguments + star + target.arguments,
            starred=delegation.starred,
            mode=target.mode,
        )

    def environment(self, name: str) -> EnvironmentSignature | None:
        return self._environments.get(name)

    def macro(self, name: str) -> Macro | None:
        return self._macros.get(name)

    def environment_macro(self, name: str) -> EnvironmentMacro | None:
        return self._environment_macros.get(name)

    def command_names(self) -> frozenset[str]:
        """The known commands: signature, delegation or body."""
        return frozenset(self._commands) | frozenset(self._delegations) | frozenset(self._macros)

    def environment_names(self) -> frozenset[str]:
        return frozenset(self._environments) | frozenset(self._environment_macros)

    def is_boolean(self, name: str) -> bool:
        return name in self._booleans

    def boolean(self, name: str) -> bool | None:
        """The value of the boolean `name`; None if it is unknown, or if there is no such boolean."""
        return self._booleans.get(name)

    def booleans(self) -> frozenset[tuple[str, bool | None]]:
        """The booleans and their values: what the reading of a file that tests them depends on."""
        return frozenset(self._booleans.items())

    def define(self, signature: Definition) -> None:
        """The last definition of a name wins, signature or delegation.

        A body (`Macro`, `EnvironmentMacro`) completes the signature defined just
        before it.
        """
        self._own()
        self._save(_kind(signature), signature.name)
        if isinstance(signature, CommandSignature):
            self._delegations.pop(signature.name, None)
            self._macros.pop(signature.name, None)
            self._commands[signature.name] = signature
        elif isinstance(signature, Delegation):
            self._commands.pop(signature.name, None)
            self._macros.pop(signature.name, None)
            self._delegations[signature.name] = signature
        elif isinstance(signature, Macro):
            self._macros[signature.name] = signature
        elif isinstance(signature, EnvironmentMacro):
            self._environment_macros[signature.name] = signature
        elif isinstance(signature, Boolean):
            self._booleans[signature.name] = signature.value
        else:
            self._environment_macros.pop(signature.name, None)
            self._environments[signature.name] = signature
        self._note("define", signature)

    def forget_command(self, name: str) -> None:
        self._own()
        self._save("command", name)
        self._commands.pop(name, None)
        self._delegations.pop(name, None)
        self._macros.pop(name, None)
        self._note("forget", name)

    def copy_command(self, target: str, source: str, catcodes: CatcodeTable | None = None) -> None:
        """`\\let\\target\\source`: the target takes the signature and body of the source, or forgets them.

        A source known without a body gives its own name as the body (`Macro.alias`),
        read under `catcodes`, those of the `\\let`. An unknown source makes the
        target forgotten: TeX would make it undefined, or what a package we do not
        read defines; the target is then left as it is written.
        """
        signature = self._commands.get(source)
        delegation = self._delegations.get(source)
        macro = self._macros.get(source)
        if signature is not None:
            self.define(replace(signature, name=target))
        elif delegation is not None:
            self.define(replace(delegation, name=target))
        else:
            self.forget_command(target)
        if macro is not None and (signature is not None or delegation is not None):
            self.define(replace(macro, name=target))
        elif signature is not None and catcodes is not None:
            self.define(Macro(target, (), f"\\{source}", catcodes, alias=True))

    @contextmanager
    def record(self) -> Iterator[list[JournalEntry]]:
        """Note the definitions and forgettings of the block, nested blocks included.

        Not the local ones made in a group the block opened: that group undid
        them before the end of the block, or will undo them — their effect on
        whoever replays the block is nil.
        """
        journal: list[JournalEntry] = []
        self._journals.append((journal, len(self._saves)))
        try:
            yield journal
        finally:
            self._journals.pop()

    def replay(self, journal: Iterable[JournalEntry]) -> None:
        """Make the changes of a journal again, where the stack stands now."""
        for _, value, is_global in journal:
            self._global += is_global
            try:
                if isinstance(value, str):
                    self.forget_command(value)
                else:
                    self.define(value)
            finally:
                self._global -= is_global

    @contextmanager
    def globally(self) -> Iterator[None]:
        """The definitions of the block outlive every open group: `\\gdef`, `\\global\\let`."""
        self._global += 1
        try:
            yield
        finally:
            self._global -= 1

    def open_group(self) -> None:
        """A group opens: the local definitions that follow end with it."""
        self._saves.append({})

    def close_group(self) -> None:
        """The group closes: the names defined in it get back what they stood for."""
        if not self._saves:
            return
        for saved in self._saves.pop().values():
            self._restore(saved)

    def dissolve_group(self) -> None:
        """The group will never close: what it saved goes to the group around it, which TeX closes instead."""
        if not self._saves:
            return
        saved = self._saves.pop()
        if self._saves:
            outer = self._saves[-1]
            for key, value in saved.items():
                outer.setdefault(key, value)

    @property
    def depth(self) -> int:
        """How many groups are open on the save stack."""
        return len(self._saves)

    def _save(self, kind: str, name: str) -> None:
        """Before a change: what the name stood for, if the group has not saved it yet."""
        if not self._saves:
            return
        key = (kind, name)
        if self._global:
            # TeX keeps a global value at the end of every group: nothing will put the old one back.
            for level in self._saves:
                level.pop(key, None)
            return
        level = self._saves[-1]
        if key in level:
            return
        if kind == "command":
            level[key] = _Saved(
                kind,
                name,
                self._commands.get(name) or self._delegations.get(name),
                self._macros.get(name),
            )
        elif kind == "environment":
            level[key] = _Saved(kind, name, self._environments.get(name), self._environment_macros.get(name))
        else:
            level[key] = _Saved(
                kind, name, boolean=(self._booleans[name],) if name in self._booleans else None
            )

    def _restore(self, saved: _Saved) -> None:
        """Put a name back as it stood; no journal notes it (see `record`)."""
        self._own()
        name = saved.name
        if saved.kind == "command":
            for table in (self._commands, self._delegations, self._macros):
                table.pop(name, None)
            if isinstance(saved.signature, CommandSignature):
                self._commands[name] = saved.signature
            elif isinstance(saved.signature, Delegation):
                self._delegations[name] = saved.signature
            if isinstance(saved.macro, Macro):
                self._macros[name] = saved.macro
        elif saved.kind == "environment":
            self._environments.pop(name, None)
            self._environment_macros.pop(name, None)
            if isinstance(saved.signature, EnvironmentSignature):
                self._environments[name] = saved.signature
            if isinstance(saved.macro, EnvironmentMacro):
                self._environment_macros[name] = saved.macro
        elif saved.boolean is None:
            self._booleans.pop(name, None)
        else:
            self._booleans[name] = saved.boolean[0]

    def _note(self, action: str, value: Definition | str) -> None:
        depth = len(self._saves)
        for journal, start in self._journals:
            if self._global or depth <= start:
                journal.append((action, value, self._global > 0))

    def load(self, lines: Iterable[str], origin: str = "<table>") -> None:
        """Load a table; raises `ValueError` with the offending line."""
        for lineno, line in enumerate(lines, start=1):
            try:
                signature = read_declaration(line)
            except ValueError as error:
                raise ValueError(f"{origin}:{lineno}: {error}") from error
            if signature is not None:
                self.define(signature)

    def __len__(self) -> int:
        return len(self._commands) + len(self._environments)


@cache
def _kernel_registry() -> SignatureRegistry:
    registry = SignatureRegistry()
    for table in TABLES:
        path = DATA / table
        with path.open(encoding="utf-8") as file:
            registry.load(file, origin=table)
    return registry
