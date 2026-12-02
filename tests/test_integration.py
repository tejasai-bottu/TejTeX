import shutil
import subprocess
from pathlib import Path

from helpers import notes, refs, shown
from tejtex.cli import main
from tejtex.errors import Exit

EXAMPLE = Path(__file__).parent.parent / "examples" / "main.tex"


def texts(path):
    return shown(Path(path).read_bytes())


def test_example_compiles(real_pandoc, tmp_path):
    src = tmp_path / "main.tex"
    shutil.copy(EXAMPLE, src)
    assert main(["compile", str(src)]) == Exit.OK
    t = texts(src.with_suffix(".docx"))
    assert t[0] == "1\tIntroduction"
    for s in ["1.1\tGoals", "•\tNative headings", "2.\tSecond step", "2\tData", "alpha", "1"]:
        assert s in t


def test_console_compile_main_tex(real_pandoc, tejtex_exe, tmp_path):
    shutil.copy(EXAMPLE, tmp_path / "main.tex")
    r = subprocess.run([tejtex_exe, "compile", "main.tex"], cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert texts(tmp_path / "main.docx")[0] == "1\tIntroduction"


def test_paths_with_spaces_and_unicode(real_pandoc, tmp_path):
    d = tmp_path / "my files" / "café"
    d.mkdir(parents=True)
    src = d / "main.tex"
    shutil.copy(EXAMPLE, src)
    out = tmp_path / "out put" / "résumé.docx"
    out.parent.mkdir()
    assert main(["compile", str(src), "-o", str(out)]) == Exit.OK
    assert texts(out)[0] == "1\tIntroduction"


def test_relative_paths(real_pandoc, tmp_path, monkeypatch):
    (tmp_path / "src").mkdir()
    (tmp_path / "build").mkdir()
    shutil.copy(EXAMPLE, tmp_path / "src" / "main.tex")
    monkeypatch.chdir(tmp_path)
    assert main(["compile", "src/main.tex", "-o", "build/main.docx"]) == Exit.OK
    assert (tmp_path / "build" / "main.docx").exists()


def test_abstract_with_lists_notes_and_links(real_pandoc, tmp_path):
    src = tmp_path / "main.tex"
    src.write_text(
        "\\documentclass{article}\n\\usepackage{hyperref}\n\\begin{document}\n\\title{T}\\maketitle\n"
        "\\begin{abstract}\nIntro text.\\footnote{Abstract note.}\n"
        "\\begin{description}\n\\item[Usage] First entry.\n\\item[Structure] Second entry.\n\\end{description}\n"
        "\\begin{enumerate}\n\\item One\n\\item Two\n\\end{enumerate}\n"
        "\\begin{itemize}\n\\item Bullet\n\\end{itemize}\n"
        "See \\href{https://example.org}{the site}.\n\\end{abstract}\n"
        "\\section{Body}\nText.\\footnote{Body note.}\n\\begin{enumerate}\n\\item Later\n\\end{enumerate}\n\\end{document}\n",
        encoding="utf-8",
    )
    assert main(["compile", str(src), "-q"]) == Exit.OK
    data = src.with_suffix(".docx").read_bytes()
    joined = "\n".join(shown(data))
    for part in ("Usage", "First entry.", "Second entry.", "One", "Two", "Bullet", "the site", "Later"):
        assert part in joined, part
    assert notes(data) == [("1", "auto", "Abstract note."), ("2", "auto", "Body note.")]
    assert [(i, m, t[:11]) for i, m, t in refs(data)] == [("1", "auto", "Intro text."), ("2", "auto", "Text.")]


def test_notes_in_the_title_block_use_symbols(real_pandoc, tmp_path):
    src = tmp_path / "main.tex"
    src.write_text(
        "\\documentclass{article}\n\\title{T\\thanks{Title note.}}\n\\author{A\\thanks{First author note.} \\and B\\thanks{Second author note.}}\n"
        "\\begin{document}\n\\maketitle\n\\section{Body}\nText.\\footnote{Body note.}\n\\end{document}\n",
        encoding="utf-8",
    )
    assert main(["compile", str(src), "-q"]) == Exit.OK
    data = src.with_suffix(".docx").read_bytes()
    assert "None" not in "\n".join(shown(data))
    assert notes(data) == [("1", "*", "Title note."), ("2", "\u2020", "First author note."), ("3", "\u2021", "Second author note."),
                           ("4", "auto", "Body note.")]
    assert [(m, t) for i, m, t in refs(data)] == [("*", "T*"), ("\u2020", "A\u2020"), ("\u2021", "B\u2021"), ("auto", "Text.")]


def test_ieee_author_blocks_keep_names_and_affiliations(real_pandoc, tmp_path):
    src = tmp_path / "main.tex"
    src.write_text(
        "\\documentclass[conference]{IEEEtran}\n\\begin{document}\n\\title{T}\n"
        "\\author{\\IEEEauthorblockN{Ann Lee}\n\\IEEEauthorblockA{First School\\\\Some City}\n\\and\n"
        "\\IEEEauthorblockN{Bo Chen}\n\\IEEEauthorblockA{Second Lab}}\n\\maketitle\nText.\n\\end{document}\n",
        encoding="utf-8",
    )
    assert main(["compile", str(src), "-q"]) == Exit.OK
    joined = "\n".join(shown(src.with_suffix(".docx").read_bytes()))
    for part in ("Ann Lee", "First School", "Some City", "Bo Chen", "Second Lab"):
        assert part in joined, part


def test_own_author_block_macros_win(real_pandoc, tmp_path):
    src = tmp_path / "main.tex"
    src.write_text(
        "\\documentclass{article}\n\\newcommand{\\IEEEauthorblockN}[1]{Name: #1}\n\\begin{document}\n\\title{T}\n"
        "\\author{\\IEEEauthorblockN{Ann Lee}}\n\\maketitle\nText.\n\\end{document}\n",
        encoding="utf-8",
    )
    assert main(["compile", str(src), "-q"]) == Exit.OK
    assert "Name: Ann Lee" in "\n".join(shown(src.with_suffix(".docx").read_bytes()))
