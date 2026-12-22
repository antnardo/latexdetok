"""The signatures a project declares for itself, in a `latexdetok.txt`.

Why. `data/packages.txt` is inside the package: what it does not hold waits for a
release. Two families of commands will never be in it — those of the packages it
does not cover, whose sources are found and not read (see `resolution`), and
those a document builds while it runs (expl3, `\\csname`), whose names no reading
of the source finds. Their arguments are bound to nothing, and the diagnostics
that follow may be wrong. The project knows them: it says so in a table of its
own, in the format of `packages.txt`.

    \\pastille       any   m o m
    {encadre}        text  o m
    \\separateur     any   -

Where. Beside the document; failing that, beside the master its `% !TEX root`
declares. The first found is the only one read. The folders above are not
walked: nothing would say where the project stops, and a file forgotten in a
home folder would change every document under it. Lines held in memory with no
path have no folder, and nothing is looked for.

Who wins. The table is read after those of the package, so a declaration
replaces the one of `packages.txt` or of the kernel; and before any source, so a
definition read in the document, in its master or in a personal `.sty` replaces
the declaration, as it replaces the kernel's: the source is the better
authority on what it defines. A `\\providecommand` gives way to a declared name,
as it does to a package's.

What is wrong in it. A line that cannot be read is skipped and reported, with
the file and the number of the line, and the others count. The analysis never
stops for it. It is a warning, never an error: the document is not at fault, and
a file that compiles must not get one. The diagnostic lies on the first line of
the document, for its positions are the document's.

The file is read again at every analysis: a language server that outlives an edit
of it has nothing to forget.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from os import PathLike
from pathlib import Path

from latexdetok.diagnostics import Severity, TexDiagnostic
from latexdetok.messages import say
from latexdetok.resolution import read_lines
from latexdetok.signatures import CommandSignature, EnvironmentSignature, read_declaration

__all__ = ["SIGNATURE_FILE", "ProjectSignatures", "read_project"]

SIGNATURE_FILE = "latexdetok.txt"
CODE = "signature-file"


@dataclass(frozen=True, slots=True)
class ProjectSignatures:
    """What a `latexdetok.txt` declares: the file, its signatures, and what is wrong in it."""

    path: Path | None = None
    signatures: tuple[CommandSignature | EnvironmentSignature, ...] = ()
    diagnostics: tuple[TexDiagnostic, ...] = ()


def read_project(
    setting: bool | str | PathLike[str], source: Path | None, root: Path | None, lines: Sequence[str]
) -> ProjectSignatures:
    """The table in force for the document `source`, whose master is `root`.

    `setting` is `True` to look for it, `False` for none, or the path of another
    file. `lines` are those of the document, where the diagnostics lie.
    """
    if isinstance(setting, bool):
        path = _find(source, root) if setting else None
        if path is None:
            return ProjectSignatures()
    else:
        path = Path(setting)
    end = (1, len(lines[0].rstrip("\r\n")) if lines else 0)

    def warn(message: str) -> TexDiagnostic:
        return TexDiagnostic(CODE, Severity.WARNING, message, (1, 0), end)

    try:
        declared = read_lines(path)[1]
    except OSError as error:
        reason = error.strerror or str(error)
        return ProjectSignatures(path, (), (warn(say("signature-file.unreadable", path=path, error=reason)),))
    signatures: list[CommandSignature | EnvironmentSignature] = []
    diagnostics: list[TexDiagnostic] = []
    for number, line in enumerate(declared, start=1):
        try:
            signature = read_declaration(line)
        except ValueError as error:
            diagnostics.append(warn(say("signature-file", path=path, line=number, error=error)))
            continue
        if signature is not None:
            signatures.append(signature)
    return ProjectSignatures(path, tuple(signatures), tuple(diagnostics))


def _find(source: Path | None, root: Path | None) -> Path | None:
    for document in (source, root):
        if document is not None and (path := document.parent / SIGNATURE_FILE).is_file():
            return path
    return None
