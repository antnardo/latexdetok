"""A language server: the diagnostics of the buffer, as it is being typed.

Why a server rather than a command. `latexdetok check -` answers in 14 to 76 ms
once the package is imported, but a fresh process costs some 600 ms: import,
then the first search through `kpsewhich`. Run on every keystroke that is
unusable, and run on save it is late. A server pays those 600 ms once and keeps
the answers warm, so the editor underlines while the sentence is still being
written.

Why nothing is translated here. A `TexDiagnostic` already carries what the
protocol asks for: a span with its two ends, a severity, a stable code, a
message, the places that explain it, and the fix. This module moves them
across, and that is all — the one real conversion is the column, counted here
in characters and there in the unit the client chose when it started: UTF-16
for VS Code, UTF-8 for Neovim and Helix, UTF-32 for Emacs. pygls takes the
client's first choice. Counted in UTF-16 for a client that counts bytes, a
column puts the underline a place too early for every `é` before it, and a
quick fix in the wrong place.

What the editor holds is a buffer, not a file: `TexFile(lines, path=…)` reads
the lines given and only uses the path to find the neighbours (`\\input`,
`\\usepackage`, `% !TEX root`). A document being typed is wrong most of the
time — half-written commands, environments not yet closed — which is exactly
what the tolerance of the package is for: it never refuses, it reports.

The project's table of signatures (`latexdetok.txt`, see `project`) is read
again at every analysis. A client that can watch files is also asked to watch
that name: the file edited, created or deleted, every open document is analysed
again without waiting for a keystroke in it.

Settings arrive in `initializationOptions`: `language` (`en`, `fr`),
`followInputs` and `expand`, which turn off the two readings that cost.

    latexdetok-lsp            # speaks the protocol on the standard input

`pip install latexdetok[lsp]` brings `pygls`, the only dependency the package
has ever taken, and only for this module: the core stays on the standard
library, and whoever does not want a server does not carry it.
"""

import asyncio
import sys
import time
import traceback
from dataclasses import dataclass
from pathlib import Path

try:
    from lsprotocol import types
    from pygls import uris
    from pygls.lsp.server import LanguageServer
    from pygls.workspace import PositionCodec
except ImportError as error:  # pragma: no cover - the message is what is tested
    # An entry point cannot depend on an extra: `pip install latexdetok` installs
    # `latexdetok-lsp` all the same, and an editor that finds it on the PATH would
    # otherwise show a traceback about a module nobody asked for.
    print(
        f"latexdetok: the language server needs pygls ({error.name} is missing):"
        ' pip install "latexdetok[lsp]"',
        file=sys.stderr,
    )
    raise SystemExit(1) from error

from latexdetok import __version__
from latexdetok.analyse import TexFile
from latexdetok.checks import check
from latexdetok.diagnostics import Repair, Severity, TexDiagnostic
from latexdetok.messages import set_language
from latexdetok.project import SIGNATURE_FILE
from latexdetok.resolution import split_lines

__all__ = ["SEVERITIES", "code_actions", "diagnose", "main", "server"]

# The language server protocol has four severities, the package three.
SEVERITIES = {
    Severity.ERROR: types.DiagnosticSeverity.Error,
    Severity.WARNING: types.DiagnosticSeverity.Warning,
    Severity.INFO: types.DiagnosticSeverity.Information,
}
SOURCE = "latexdetok"
# Long enough that a burst of keystrokes is one analysis, short enough to feel immediate.
DEBOUNCE = 0.3


class _Settings:
    """What `initializationOptions` may change; the defaults are those of `check`."""

    def __init__(self) -> None:
        self.follow_inputs = True
        self.expand = True

    def read(self, options: object) -> None:
        if not isinstance(options, dict):
            return
        language = options.get("language")
        if isinstance(language, str):
            set_language(language)
        self.follow_inputs = bool(options.get("followInputs", self.follow_inputs))
        self.expand = bool(options.get("expand", self.expand))


settings = _Settings()
server = LanguageServer(SOURCE, __version__, text_document_sync_kind=types.TextDocumentSyncKind.Incremental)
_pending: dict[str, asyncio.Task[None]] = {}


@dataclass(frozen=True, slots=True)
class _Reading:
    """The last analysis of a buffer: the text read, its lines, what was found."""

    text: str
    lines: list[str]
    found: list[TexDiagnostic]


# What the quick fixes are drawn from. The editor asks for them at every move of
# the cursor and after every publication: reading the buffer again each time cost
# a full analysis (0.7 s on a 90 kB chapter) on the thread that reads the
# protocol, so the requests piled up and the editor cancelled them by the hundred.
_readings: dict[str, _Reading] = {}
# The analysis under way, whichever document it is for. A keystroke cancels the
# task that waits for it, not the thread that computes it: without this, every
# pause of the typist started one more, and they ran side by side.
_running: asyncio.Future[tuple[list[str], list[TexDiagnostic]]] | None = None
# How long the last analysis of each document took. After a keystroke the server
# waits at least that long: on a chapter whose analysis outlasts the gap between
# two keys, a fixed delay ran analyses back to back, a core at 100 % while typing.
_costs: dict[str, float] = {}


def _range(
    start: tuple[int, int], end: tuple[int, int], lines: list[str], codec: PositionCodec
) -> types.Range:
    """A span of the source, `(line from 1, column from 0)`, as the client counts it.

    The package counts columns in characters, the client in the unit of `codec`.
    They part on the first `é` for a client that counts UTF-8 bytes, and on the
    first `𝔸` for one that counts UTF-16 code units.
    """

    def position(line: int, column: int) -> types.Position:
        text = lines[line - 1] if 1 <= line <= len(lines) else ""
        return types.Position(line=line - 1, character=codec.client_num_units(text[:column]))

    return types.Range(start=position(*start), end=position(*end))


def _diagnostic(found: TexDiagnostic, uri: str, lines: list[str], codec: PositionCodec) -> types.Diagnostic:
    related = [
        types.DiagnosticRelatedInformation(
            location=types.Location(uri=uri, range=_range(place.start, place.end, lines, codec)),
            message=place.message,
        )
        for place in found.related
    ]
    # The protocol has no field for a fix that is not an edit: it goes to the
    # second line of the message, where the editor shows it on hover.
    message = f"{found.message}\n{found.suggestion}" if found.suggestion else found.message
    return types.Diagnostic(
        range=_range(found.start, found.end, lines, codec),
        message=message,
        severity=SEVERITIES[found.severity],
        code=found.code,
        source=SOURCE,
        related_information=related or None,
    )


def _read(text: str, uri: str) -> tuple[list[str], list[TexDiagnostic]]:
    """The lines of the buffer, and what is wrong in it.

    `uri` says where the document lives: its folder is where the inclusions are
    looked for. An untitled buffer has none, and is read on its own.
    """
    lines = split_lines(text)
    path = uris.to_fs_path(uri)
    tex = TexFile(lines, path=Path(path) if path else None)
    tex.analyse(follow_inputs=settings.follow_inputs)
    return lines, check(tex, follow_inputs=settings.follow_inputs, expanded=settings.expand)


def diagnose(text: str, uri: str, encoding: str = types.PositionEncodingKind.Utf16) -> list[types.Diagnostic]:
    """The diagnostics of a buffer, ready to be published.

    `encoding` is the unit the client counts columns in, agreed at `initialize`:
    `utf-16`, the default of the protocol, or `utf-8`, or `utf-32`.
    """
    lines, found = _read(text, uri)
    codec = PositionCodec(encoding)
    return [_diagnostic(diagnostic, uri, lines, codec) for diagnostic in found]


def _edit(repair: Repair, lines: list[str], codec: PositionCodec) -> types.TextEdit:
    return types.TextEdit(range=_range(repair.start, repair.end, lines, codec), new_text=repair.text)


def code_actions(
    text: str, uri: str, span: types.Range, encoding: str = types.PositionEncodingKind.Utf16
) -> list[types.CodeAction]:
    """The quick fixes offered over `span`: one per diagnostic that knows how to repair itself.

    `span` and the edits are counted in `encoding`, like the diagnostics: an edit
    counted in another unit than the client's lands in the wrong place.
    The buffer is read again; the server itself answers from its last analysis
    (see `_readings`).
    """
    lines, found = _read(text, uri)
    return _actions(lines, found, uri, span, encoding)


def _actions(
    lines: list[str], found: list[TexDiagnostic], uri: str, span: types.Range, encoding: str
) -> list[types.CodeAction]:
    codec = PositionCodec(encoding)
    actions = []
    for diagnostic in found:
        if not diagnostic.repairs or not diagnostic.suggestion:
            continue
        shown = _diagnostic(diagnostic, uri, lines, codec)
        if shown.range.end < span.start or span.end < shown.range.start:
            continue
        actions.append(
            types.CodeAction(
                title=diagnostic.suggestion,
                kind=types.CodeActionKind.QuickFix,
                diagnostics=[shown],
                edit=types.WorkspaceEdit(
                    changes={uri: [_edit(repair, lines, codec) for repair in diagnostic.repairs]}
                ),
            )
        )
    return actions


def _encoding() -> str:
    """The unit the client counts columns in: the first it offered at `initialize` that pygls knows."""
    return server.workspace.position_encoding or types.PositionEncodingKind.Utf16


def _publish(uri: str, diagnostics: list[types.Diagnostic]) -> None:
    server.text_document_publish_diagnostics(types.PublishDiagnosticsParams(uri=uri, diagnostics=diagnostics))


def _start(uri: str, text: str) -> asyncio.Future[tuple[list[str], list[TexDiagnostic]]]:
    """Analyse `text` in a thread; what it finds and what it costs are kept once it ends.

    Kept even if the task that waited for it was cancelled meanwhile: the work was
    done, and its cost is what sets the delay of the next keystroke. The first
    analysis of a document, cancelled by the first key, otherwise left it unknown.
    """
    start = time.perf_counter()
    future = asyncio.ensure_future(asyncio.to_thread(_read, text, uri))

    def keep(done: asyncio.Future[tuple[list[str], list[TexDiagnostic]]]) -> None:
        if done.cancelled() or done.exception() is not None:
            return
        _costs[uri] = time.perf_counter() - start
        lines, found = done.result()
        _readings[uri] = _Reading(text, lines, found)

    future.add_done_callback(keep)
    return future


async def _analyse(uri: str, delay: float) -> None:
    """Analyse after `delay`, unless another keystroke replaces this task first.

    One analysis at a time: this one waits for the one under way, and reads the
    buffer only then, as it stands after every keystroke made meanwhile.
    """
    global _running
    try:
        if delay:
            await asyncio.sleep(delay)
        while _running is not None and not _running.done():
            await asyncio.wait({_running})
        text = server.workspace.get_text_document(uri).source
        _running = _start(uri, text)
        # Shielded: cancelled, this task stops waiting, the analysis runs to its end.
        lines, found = await asyncio.shield(_running)
        codec = PositionCodec(_encoding())
        _publish(uri, [_diagnostic(diagnostic, uri, lines, codec) for diagnostic in found])
    except asyncio.CancelledError:
        raise
    except Exception:  # a server that dies stops underlining anything at all
        # With the traceback: a server that swallows the reason is a server nobody can fix.
        server.window_log_message(
            types.LogMessageParams(
                type=types.MessageType.Error,
                message=f"latexdetok: {uri}\n{traceback.format_exc()}",
            )
        )
    finally:
        # Only if it is still this task: a cancelled one ends after its successor was
        # scheduled, and removing that one let the next keystroke find nothing to
        # cancel — every other keystroke ran a full analysis, a core at 100 %.
        if _pending.get(uri) is asyncio.current_task():
            del _pending[uri]


def _schedule(uri: str, delay: float = DEBOUNCE) -> None:
    waiting = _pending.pop(uri, None)
    if waiting is not None:
        waiting.cancel()
    _pending[uri] = asyncio.get_event_loop().create_task(_analyse(uri, delay))


@server.feature(
    types.TEXT_DOCUMENT_CODE_ACTION,
    types.CodeActionOptions(code_action_kinds=[types.CodeActionKind.QuickFix]),
)
def _code_action(params: types.CodeActionParams) -> list[types.CodeAction]:
    """The fixes of the last analysis, if it read the buffer as it is; none while it is behind.

    Nothing is lost: the editor asks again once the new diagnostics are published.
    """
    uri = params.text_document.uri
    reading = _readings.get(uri)
    if reading is None or reading.text != server.workspace.get_text_document(uri).source:
        return []
    return _actions(reading.lines, reading.found, uri, params.range, _encoding())


@server.feature(types.INITIALIZE)
def _initialize(params: types.InitializeParams) -> None:
    settings.read(params.initialization_options)


@server.feature(types.INITIALIZED)
def _initialized(params: types.InitializedParams) -> None:
    """Ask the client to watch the tables of signatures, if it lets itself be asked."""
    workspace = server.client_capabilities.workspace
    watching = workspace.did_change_watched_files if workspace else None
    if watching is None or not watching.dynamic_registration:
        return
    options = types.DidChangeWatchedFilesRegistrationOptions(
        watchers=[types.FileSystemWatcher(glob_pattern=f"**/{SIGNATURE_FILE}")]
    )
    registration = types.Registration(
        id=SIGNATURE_FILE, method=types.WORKSPACE_DID_CHANGE_WATCHED_FILES, register_options=options
    )
    server.client_register_capability(types.RegistrationParams(registrations=[registration]))


@server.feature(types.WORKSPACE_DID_CHANGE_WATCHED_FILES)
def _watched(params: types.DidChangeWatchedFilesParams) -> None:
    # Which documents a table serves depends on their masters: all of them are read again.
    if any(event.uri.endswith(f"/{SIGNATURE_FILE}") for event in params.changes):
        for uri in list(server.workspace.text_documents):
            _schedule(uri)


@server.feature(types.TEXT_DOCUMENT_DID_OPEN)
def _opened(params: types.DidOpenTextDocumentParams) -> None:
    _schedule(params.text_document.uri, delay=0)


@server.feature(types.TEXT_DOCUMENT_DID_CHANGE)
def _changed(params: types.DidChangeTextDocumentParams) -> None:
    uri = params.text_document.uri
    _schedule(uri, max(DEBOUNCE, _costs.get(uri, 0.0)))


@server.feature(types.TEXT_DOCUMENT_DID_SAVE)
def _saved(params: types.DidSaveTextDocumentParams) -> None:
    # Saved, the neighbours may have changed too: read them again.
    _schedule(params.text_document.uri, delay=0)


@server.feature(types.TEXT_DOCUMENT_DID_CLOSE)
def _closed(params: types.DidCloseTextDocumentParams) -> None:
    waiting = _pending.pop(params.text_document.uri, None)
    if waiting is not None:
        waiting.cancel()
    _readings.pop(params.text_document.uri, None)
    _costs.pop(params.text_document.uri, None)
    _publish(params.text_document.uri, [])


def main() -> None:
    """Speak the protocol on the standard input, which is how an editor starts a server."""
    server.start_io()


if __name__ == "__main__":
    main()
