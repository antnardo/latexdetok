"""The signatures a project declares: where they are looked for, who wins, what is wrong in them."""

import pytest

from latexdetok import Severity, TexFile, TexGroup, check, expand, to_text
from latexdetok.project import SIGNATURE_FILE

USE = "\\pastille[r]{a}[g]{b}\n"
DECLARED = "\\pastille  any  o m o m\n"


def write(folder, name, text):
    folder.mkdir(exist_ok=True, parents=True)
    path = folder / name
    path.write_bytes(text.encode())
    return path


def nodes(node):
    yield node
    for child in node.content if isinstance(node, TexGroup) else ():
        yield from nodes(child)


def bound(tex, name="pastille"):
    """How many arguments the last `\\name`, or the last environment `name`, takes."""
    found = [node for node in nodes(tex.container) if node.is_command(name) or node.is_env(name)]
    return len(found[-1].arguments or ())


def arguments(tex, name="pastille", **options):
    tex.analyse(**options)
    return bound(tex, name)


@pytest.fixture
def document(tmp_path):
    """A document whose `\\pastille` is known from nowhere but the table beside it."""
    write(tmp_path, SIGNATURE_FILE, DECLARED)
    return TexFile(write(tmp_path, "cours.tex", USE))


class TestWhere:
    def test_beside_the_document(self, document, tmp_path):
        assert (arguments(document), document.project.path) == (4, tmp_path / SIGNATURE_FILE)

    @pytest.mark.parametrize("follow_inputs", [True, False])
    def test_beside_the_master(self, tmp_path, follow_inputs):
        write(tmp_path, SIGNATURE_FILE, DECLARED)
        write(tmp_path, "main.tex", "\\documentclass{book}\n\\begin{document}\n\\end{document}\n")
        chapter = write(tmp_path / "ch", "un.tex", "% !TEX root = ../main.tex\n" + USE)
        assert arguments(TexFile(chapter), follow_inputs=follow_inputs) == 4

    def test_the_table_of_the_chapter_hides_the_one_of_the_master(self, tmp_path):
        write(tmp_path, SIGNATURE_FILE, DECLARED)
        write(tmp_path, "main.tex", "\\documentclass{book}\n")
        write(tmp_path / "ch", SIGNATURE_FILE, "\\pastille any o m\n")
        chapter = write(tmp_path / "ch", "un.tex", "% !TEX root = ../main.tex\n" + USE)
        assert arguments(TexFile(chapter)) == 2

    def test_the_folders_above_are_not_walked(self, tmp_path):
        write(tmp_path, SIGNATURE_FILE, DECLARED)
        tex = TexFile(write(tmp_path / "ch", "un.tex", USE))
        tex.analyse()
        assert tex.project.path is None

    def test_no_file(self, tmp_path):
        tex = TexFile(write(tmp_path, "cours.tex", USE))
        tex.analyse()
        assert (tex.project.path, tex.project.signatures, tex.diagnostics) == (None, (), [])

    def test_lines_with_no_path_have_no_folder(self, tmp_path, monkeypatch):
        write(tmp_path, SIGNATURE_FILE, DECLARED)
        monkeypatch.chdir(tmp_path)
        tex = TexFile([USE])
        tex.analyse()
        assert tex.project.path is None

    def test_ignored(self, document):
        document.analyse(signature_file=False)
        assert document.project.signatures == ()

    def test_another_one_designated(self, document, tmp_path):
        other = write(tmp_path / "ailleurs", "mine.txt", "\\pastille any o m\n")
        assert arguments(document, signature_file=other) == 2

    def test_designated_for_lines_with_no_path(self, tmp_path):
        table = write(tmp_path, "mine.txt", DECLARED)
        assert arguments(TexFile([USE]), signature_file=str(table)) == 4

    def test_read_again_at_every_analysis(self, document, tmp_path):
        before = arguments(document)
        write(tmp_path, SIGNATURE_FILE, "\\pastille any o m\n")
        assert (before, arguments(document)) == (4, 2)


class TestWhoWins:
    def test_over_the_tables_of_the_package(self, tmp_path):
        tex = TexFile(write(tmp_path, "cours.tex", "\\textcolor{red}{a}{b}{c}\n"))
        before = arguments(tex, "textcolor")
        write(tmp_path, SIGNATURE_FILE, "\\textcolor any m m m m\n")
        assert (before, arguments(tex, "textcolor")) == (3, 4)

    @pytest.mark.parametrize(
        "definition",
        ["\\newcommand{\\pastille}[2][]{#2}", "\\def\\pastille[#1]#2{#2}", "\\let\\pastille\\textbf"],
    )
    def test_under_a_definition_of_the_source(self, tmp_path, definition):
        write(tmp_path, SIGNATURE_FILE, "\\pastille any m m m m m\n")
        tex = TexFile(write(tmp_path, "cours.tex", f"{definition}\n\\pastille[r]{{a}}{{b}}{{c}}{{d}}{{e}}\n"))
        assert arguments(tex) < 5

    def test_under_a_personal_package(self, tmp_path):
        write(tmp_path, SIGNATURE_FILE, DECLARED)
        write(tmp_path, "perso.sty", "\\newcommand{\\pastille}[2][]{#2}\n")
        tex = TexFile(write(tmp_path, "cours.tex", "\\usepackage{perso}\n" + USE))
        assert arguments(tex, follow_inputs=True) == 2

    def test_under_the_preamble_of_the_master(self, tmp_path):
        write(tmp_path, SIGNATURE_FILE, DECLARED)
        write(
            tmp_path,
            "main.tex",
            "\\documentclass{book}\n\\newcommand{\\pastille}[2][]{#2}\n\\begin{document}\n\\end{document}\n",
        )
        tex = TexFile(write(tmp_path, "un.tex", "% !TEX root = main.tex\n" + USE))
        assert arguments(tex, follow_inputs=True) == 2

    def test_defining_a_declared_name_is_not_a_second_definition(self, tmp_path):
        write(tmp_path, SIGNATURE_FILE, DECLARED + "{encadre} text m\n")
        source = (
            "\\documentclass{article}\n\\newcommand{\\pastille}[2][]{#2}\n"
            "\\newenvironment{encadre}[1]{}{}\n\\begin{document}\nx\n\\end{document}\n"
        )
        assert check(write(tmp_path, "cours.tex", source)) == []

    def test_a_package_learned_with_one_table_is_not_served_with_another(self, tmp_path):
        # `\let` copies the declared signature: what `perso.sty` teaches depends on the table.
        write(tmp_path, "perso.sty", "\\let\\rond\\pastille\n")
        source = write(tmp_path, "cours.tex", "\\usepackage{perso}\n\\rond{a}{b}\n")
        counts = []
        for table in ("\\pastille any m\n", "\\pastille any m m\n"):
            write(tmp_path, SIGNATURE_FILE, table)
            counts.append(arguments(TexFile(source), "rond", follow_inputs=True))
        assert counts == [1, 2]


class TestWhatItChanges:
    def test_an_environment(self, tmp_path):
        write(tmp_path, SIGNATURE_FILE, "{encadre} text o m\n")
        source = "\\begin{encadre}[bleu]{Titre}\ncorps\n\\end{encadre}\n"
        tex = TexFile(write(tmp_path, "cours.tex", source))
        assert arguments(tex, "encadre") == 2

    def test_an_argument_that_is_not_typeset(self, tmp_path):
        write(tmp_path, SIGNATURE_FILE, "\\pastille any -m m\n")
        tex = TexFile(write(tmp_path, "cours.tex", "un \\pastille{rouge}{deux}\n"))
        tex.analyse()
        assert str(to_text(tex)).split() == ["un", "deux"]

    def test_the_expanded_view_reads_the_same_table(self, document, tmp_path):
        write(tmp_path, "cours.tex", "\\newcommand{\\x}{\\pastille[r]{a}[g]{b}}\n\\x\n")
        tex = TexFile(tmp_path / "cours.tex")
        tex.analyse()
        write(tmp_path, SIGNATURE_FILE, "\\pastille any m\n")
        assert bound(expand(tex)) == 4

    def test_a_diagnostic_it_silences(self, tmp_path):
        # The argument is a delimiter in text and math at once: unknown, `$` seems to open there.
        source = write(tmp_path, "cours.tex", "\\begin{document}\n\\motif|$|\n\\end{document}\n")
        before = [d.code for d in check(source)]
        write(tmp_path, SIGNATURE_FILE, "\\motif any v\n")
        assert (before != [], check(source)) == (True, [])


class TestFaultyLines:
    TABLE = "# les nôtres\n\n\\seul\n\\pastille any o m o m\n\\mal nowhere m\nnom any m\n\\faux any z\n"

    @pytest.mark.parametrize("ending", ["\n", "\r\n"])
    def test_each_is_reported_and_the_others_count(self, document, tmp_path, ending):
        path = write(tmp_path, SIGNATURE_FILE, self.TABLE.replace("\n", ending))
        assert arguments(document) == 4
        found = [(d.code, d.severity, d.start) for d in document.diagnostics]
        assert found == [("signature-file", Severity.WARNING, (1, 0))] * 4
        places = [d.message.partition(": ")[0] for d in document.diagnostics]
        assert places == [f"{path}:{line}" for line in (3, 5, 6, 7)]

    @pytest.mark.parametrize("expanded", [True, False])
    def test_check_reports_each_once(self, document, tmp_path, expanded):
        write(tmp_path, SIGNATURE_FILE, self.TABLE)
        assert [d.code for d in check(document, expanded=expanded)].count("signature-file") == 4

    def test_a_macro_on_the_first_line_is_not_blamed(self, tmp_path):
        write(tmp_path, SIGNATURE_FILE, "\\seul\n")
        source = write(tmp_path, "cours.tex", "\\def\\x{y}\\x\n")
        (found,) = [d for d in check(source) if d.code == "signature-file"]
        assert (
            found.message.startswith(f"{tmp_path / SIGNATURE_FILE}:1: ") and "written by" not in found.message
        )

    def test_an_empty_document(self, tmp_path):
        write(tmp_path, SIGNATURE_FILE, "\\seul\n")
        assert [d.code for d in check(write(tmp_path, "vide.tex", ""))] == ["signature-file"]

    @pytest.mark.parametrize("name", ["absent.txt", "."])
    def test_a_designated_file_that_cannot_be_read(self, document, tmp_path, name):
        document.analyse(signature_file=tmp_path / name)
        (found,) = document.diagnostics
        assert (found.code, document.project.signatures) == ("signature-file", ())

    def test_latin_1_and_a_byte_order_mark(self, document, tmp_path):
        (tmp_path / SIGNATURE_FILE).write_bytes(b"\xef\xbb\xbf" + DECLARED.encode())
        with_mark = arguments(document)
        (tmp_path / SIGNATURE_FILE).write_bytes("# déclarées\n".encode("latin-1") + DECLARED.encode())
        assert (with_mark, arguments(document)) == (4, 4)
