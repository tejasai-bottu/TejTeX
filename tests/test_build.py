import hashlib
import json
import os
import sys
from pathlib import Path

import pytest

from helpers import PROBE, shown
from tejtex import build
from tejtex.cli import main
from tejtex.config import Config
from tejtex.errors import Exit

FAKE = """
import json, os, sys, time
args = sys.argv[1:]
rec = os.environ["FAKE_RECORD"]
calls = json.load(open(rec)) if os.path.exists(rec) else []
calls.append({"args": args, "cwd": os.getcwd(), "texinputs": os.environ.get("TEXINPUTS")})
with open(rec, "w") as f:
    json.dump(calls, f)
stem = os.path.splitext(args[-1])[0]
mode = os.environ.get("FAKE_LATEX", "ok")
probe = any(a.startswith("-usepretex=") for a in args)
force = "-g" in args
if mode in ("fail", "failpre") or (mode == "break" and probe):
    with open(stem + ".log", "w") as f:
        if mode == "fail" and probe:
            f.write("<tejtex probe=1/tejtex>\\n")
        f.write("This is pdfTeX\\n./doc.tex:2: Undefined control sequence.\\n./doc.tex:2: Undefined control sequence.\\n! Emergency stop.\\n")
    sys.exit(12)
if mode == "slow":
    time.sleep(10)
if mode == "nopdf":
    sys.exit(0)
out = "."
if mode == "outdir":
    out = "build"
    os.makedirs(out, exist_ok=True)
if mode != "stale" or force:
    with open(os.path.join(out, stem + ".log"), "w") as f:
        f.write("This is pdfTeX, Version 3.14\\n")
        if probe and mode != "old":
            f.write("**" + [a for a in args if a.startswith("-usepretex=")][0][11:] + "\\\\input{doc.tex}\\n")
            f.write("Document Class: article 2021/10/04 v1.4n Standard LaTeX document class\\n")
            f.write(os.environ.get("FAKE_PROBE", ""))
with open(os.path.join(out, stem + ".pdf"), "wb") as f:
    f.write(b"%PDF-1.5 fake")
if "-synctex=1" in args and mode != "nosync":
    with open(os.path.join(out, stem + ".synctex.gz"), "wb") as f:
        f.write(b"fake")
"""

AST = {
    "pandoc-api-version": [1, 23, 1, 1],
    "meta": {},
    "blocks": [{"t": "Para", "c": [{"t": "Str", "c": "Hello."}]}],
}

PAPER = r"""\documentclass{article}
\usepackage{amsmath}
\title{Build Test}
\author{K. Kiran}
\begin{document}
\maketitle
\section{Introduction}\label{sec:a}
See Section~\ref{sec:a} and \cite{knuth}.
\begin{equation}\label{eq:a}
E = mc^2
\end{equation}
\bibliographystyle{plain}
\bibliography{refs}
\end{document}
"""

BIB = "@book{knuth, author={Donald Knuth}, title={The TeXbook}, publisher={Addison-Wesley}, year={1984}}\n"


@pytest.fixture
def latexmk(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(Path, "home", lambda: home)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home / ".config"))
    monkeypatch.setenv("FAKE_RECORD", str(tmp_path / "record.json"))
    monkeypatch.setenv("FAKE_AST", json.dumps(AST))
    monkeypatch.setenv("FAKE_PROBE", PROBE)
    if os.name == "nt":
        py = tmp_path / "fakelatexmk.py"
        py.write_text(FAKE)
        exe = tmp_path / "fakelatexmk.bat"
        exe.write_text(f'@"{sys.executable}" "{py}" %*\n')
    else:
        exe = tmp_path / "fakelatexmk"
        exe.write_text(f"#!{sys.executable}\n" + FAKE)
        exe.chmod(0o755)
    return str(exe)


@pytest.fixture
def doc(tmp_path):
    d = tmp_path / "paper"
    d.mkdir()
    f = d / "doc.tex"
    f.write_text("\\section{A}\nHello.\n", encoding="utf-8")
    return f


def calls(tmp_path):
    return json.loads((tmp_path / "record.json").read_text())


def record(tmp_path):
    return calls(tmp_path)[-1]


def flags(src):
    return build.command(src, Config())


def test_default_mode_is_pdf(doc, latexmk):
    assert flags(doc) == ["latexmk", "-interaction=nonstopmode", "-file-line-error", build.PRETEX, "-synctex=1", "-pdf", "doc.tex"]


@pytest.mark.parametrize("prog,flag", [("xelatex", "-pdfxe"), ("lualatex", "-pdflua"), ("pdflatex", "-pdf"), ("XeLaTeX", "-pdfxe")])
def test_magic_comment(doc, latexmk, prog, flag):
    doc.write_text(f"% !TEX program = {prog}\n\\section{{A}}\n", encoding="utf-8")
    assert flags(doc)[-2:] == [flag, "doc.tex"]


def test_magic_ts_program(doc, latexmk):
    doc.write_text("%!TEX TS-program = lualatex\nx\n", encoding="utf-8")
    assert flags(doc)[-2] == "-pdflua"


def test_magic_comment_only_at_top(doc, latexmk):
    doc.write_text("x\n" * 25 + "% !TEX program = xelatex\n", encoding="utf-8")
    assert flags(doc)[-2] == "-pdf"


def test_unknown_program(doc, latexmk, caplog):
    caplog.set_level("WARNING", logger="tejtex")
    doc.write_text("% !TEX program = context\nx\n", encoding="utf-8")
    assert flags(doc)[-2] == "-pdf"
    assert "unknown TeX program" in caplog.text


@pytest.mark.parametrize("name", ["latexmkrc", ".latexmkrc"])
def test_project_rc_sets_mode(doc, latexmk, name):
    (doc.parent / name).write_text("$pdf_mode = 5;\n")
    assert flags(doc) == ["latexmk", "-interaction=nonstopmode", "-file-line-error", build.PRETEX, "-synctex=1", "doc.tex"]


def test_home_rc_sets_mode(doc, latexmk):
    (Path.home() / ".latexmkrc").write_text("$pdf_mode = 4;\n")
    assert "-pdf" not in flags(doc)


def test_xdg_rc_sets_mode(doc, latexmk):
    rc = Path(os.environ["XDG_CONFIG_HOME"]) / "latexmk" / "latexmkrc"
    rc.parent.mkdir(parents=True)
    rc.write_text("$pdf_mode = 1;\n")
    assert "-pdf" not in flags(doc)


def test_magic_wins_over_rc(doc, latexmk):
    (doc.parent / "latexmkrc").write_text("$pdf_mode = 1;\n")
    doc.write_text("% !TEX program = xelatex\nx\n", encoding="utf-8")
    assert flags(doc)[-2] == "-pdfxe"


def test_engine_option_wins(doc, latexmk):
    (doc.parent / "latexmkrc").write_text("$pdf_mode = 1;\n")
    doc.write_text("% !TEX program = xelatex\nx\n", encoding="utf-8")
    assert build.command(doc, Config(engine="lualatex"))[-2] == "-pdflua"


def test_engine_option_cli(doc, latexmk, fake, tmp_path):
    assert main(["build", str(doc), "--engine", "xelatex", "--latexmk", latexmk, "--pandoc", fake, "-q"]) == Exit.OK
    assert record(tmp_path)["args"][-2] == "-pdfxe"


def test_bad_engine():
    with pytest.raises(SystemExit) as e:
        main(["build", "a.tex", "--engine", "tex"])
    assert e.value.code == Exit.USAGE


def test_build_ok(doc, latexmk, fake, tmp_path):
    before = doc.read_bytes()
    assert main(["build", str(doc), "--latexmk", latexmk, "--pandoc", fake, "-q"]) == Exit.OK
    r = record(tmp_path)
    assert Path(r["cwd"]).resolve() == doc.parent.resolve()
    assert r["args"][-2:] == ["-pdf", "doc.tex"]
    assert doc.with_suffix(".pdf").read_bytes().startswith(b"%PDF")
    assert shown(doc.with_suffix(".docx").read_bytes()) == ["Hello."]
    assert doc.read_bytes() == before


def test_build_relative_path(doc, latexmk, fake, monkeypatch):
    monkeypatch.chdir(doc.parent.parent)
    assert main(["build", "paper/doc.tex", "--latexmk", latexmk, "--pandoc", fake, "-q"]) == Exit.OK
    assert doc.with_suffix(".pdf").is_file()
    assert doc.with_suffix(".docx").is_file()


def test_build_output_option(doc, latexmk, fake, tmp_path):
    out = tmp_path / "out.docx"
    assert main(["build", str(doc), "-o", str(out), "--latexmk", latexmk, "--pandoc", fake, "-q"]) == Exit.OK
    assert out.is_file()
    assert doc.with_suffix(".pdf").is_file()
    assert not doc.with_suffix(".docx").exists()


def test_bad_output_checked_before_build(doc, latexmk, fake, tmp_path):
    assert main(["build", str(doc), "-o", str(tmp_path / "x.pdf"), "--latexmk", latexmk, "--pandoc", fake]) == Exit.FILE
    assert not (tmp_path / "record.json").exists()


def test_missing_input(tmp_path, latexmk):
    assert main(["build", str(tmp_path / "nope.tex"), "--latexmk", latexmk]) == Exit.FILE
    assert not (tmp_path / "record.json").exists()


def test_latexmk_missing(doc, fake, tmp_path):
    assert main(["build", str(doc), "--latexmk", str(tmp_path / "nolatexmk"), "--pandoc", fake]) == Exit.TOOLCHAIN
    assert not doc.with_suffix(".docx").exists()


def test_latex_fails(doc, latexmk, fake, monkeypatch, caplog):
    monkeypatch.setenv("FAKE_LATEX", "fail")
    assert main(["build", str(doc), "--latexmk", latexmk, "--pandoc", fake]) == Exit.CONVERT
    assert "./doc.tex:2: Undefined control sequence." in caplog.text
    assert "! Emergency stop." in caplog.text
    assert caplog.text.count("Undefined control sequence") == 1
    assert not doc.with_suffix(".docx").exists()


def test_latex_timeout(doc, latexmk, fake, monkeypatch):
    monkeypatch.setenv("FAKE_LATEX", "slow")
    assert main(["build", str(doc), "--latexmk", latexmk, "--pandoc", fake, "--latex-timeout", "1"]) == Exit.LIMIT
    assert not doc.with_suffix(".docx").exists()


def test_no_pdf(doc, latexmk, fake, monkeypatch):
    monkeypatch.setenv("FAKE_LATEX", "nopdf")
    assert main(["build", str(doc), "--latexmk", latexmk, "--pandoc", fake]) == Exit.CONVERT
    assert not doc.with_suffix(".docx").exists()


def test_pdf_in_out_dir(doc, latexmk, fake, monkeypatch):
    monkeypatch.setenv("FAKE_LATEX", "outdir")
    assert build.build(doc, None, Config(latexmk=latexmk, pandoc=fake))[0] == (doc.parent / "build" / "doc.pdf").resolve()


def test_docx_failure_keeps_pdf(doc, latexmk, fake, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "fail")
    assert main(["build", str(doc), "--latexmk", latexmk, "--pandoc", fake]) == Exit.CONVERT
    assert doc.with_suffix(".pdf").is_file()
    assert not doc.with_suffix(".docx").exists()


def test_latex_fails_in_document_runs_once(doc, latexmk, fake, monkeypatch, tmp_path):
    monkeypatch.setenv("FAKE_LATEX", "fail")
    assert main(["build", str(doc), "--latexmk", latexmk, "--pandoc", fake]) == Exit.CONVERT
    assert len(calls(tmp_path)) == 1


def test_latex_fails_in_preamble_is_tried_without_probe(doc, latexmk, fake, monkeypatch, tmp_path):
    monkeypatch.setenv("FAKE_LATEX", "failpre")
    assert main(["build", str(doc), "--latexmk", latexmk, "--pandoc", fake]) == Exit.CONVERT
    a, b = calls(tmp_path)
    assert build.PRETEX in a["args"] and "-g" not in a["args"]
    assert build.PRETEX not in b["args"] and "-g" in b["args"]
    assert not doc.with_suffix(".docx").exists()


def test_probe_breaks_build(doc, latexmk, fake, monkeypatch, tmp_path, caplog):
    monkeypatch.setenv("FAKE_LATEX", "break")
    out = tmp_path / "l.json"
    assert main(["build", str(doc), "--latexmk", latexmk, "--pandoc", fake, "--layout", str(out)]) == Exit.OK
    assert len(calls(tmp_path)) == 2
    assert build.PRETEX not in record(tmp_path)["args"]
    assert "works only without the layout probe" in caplog.text
    assert json.loads(out.read_text())["measured"] is False
    assert doc.with_suffix(".docx").is_file()


def test_probe_is_on_texinputs(doc, latexmk, fake, monkeypatch, tmp_path):
    monkeypatch.delenv("TEXINPUTS", raising=False)
    assert main(["build", str(doc), "--latexmk", latexmk, "--pandoc", fake, "-q"]) == Exit.OK
    assert record(tmp_path)["texinputs"] == str(build.TEX) + os.pathsep
    assert (build.TEX / "tejtex-probe.tex").is_file()


def test_texinputs_is_kept(doc, latexmk, fake, monkeypatch, tmp_path):
    monkeypatch.setenv("TEXINPUTS", "mine")
    assert main(["build", str(doc), "--latexmk", latexmk, "--pandoc", fake, "-q"]) == Exit.OK
    assert record(tmp_path)["texinputs"] == str(build.TEX) + os.pathsep + "mine"


def test_layout_file(doc, latexmk, fake, tmp_path):
    out = tmp_path / "l.json"
    assert main(["build", str(doc), "--latexmk", latexmk, "--pandoc", fake, "--layout", str(out), "-q"]) == Exit.OK
    assert len(calls(tmp_path)) == 1
    lay = json.loads(out.read_text())
    assert lay["measured"] is True
    assert (lay["engine"], lay["cls"], lay["options"]) == ("pdftex", "article", ["10pt", "twocolumn"])
    assert (lay["width"], lay["left"], lay["text_width"], lay["right"]) == (612.0, 54.0, 504.0, 54.0)
    assert lay["columns"] == 2


def test_layout_bad_path(doc, latexmk, fake, tmp_path):
    out = tmp_path / "no" / "l.json"
    assert main(["build", str(doc), "--latexmk", latexmk, "--pandoc", fake, "--layout", str(out)]) == Exit.FILE


def test_stale_log_forces_a_probed_run(doc, latexmk, fake, monkeypatch, tmp_path):
    monkeypatch.setenv("FAKE_LATEX", "stale")
    doc.with_suffix(".log").write_text("This is pdfTeX, Version 3.14\n**doc.tex\n")
    lay = build.build(doc, None, Config(latexmk=latexmk, pandoc=fake))[2]
    a, b = calls(tmp_path)
    assert "-g" not in a["args"] and "-g" in b["args"]
    assert build.PRETEX in b["args"]
    assert lay.measured


def test_missing_synctex_forces_one_run_and_never_fails(doc, latexmk, fake, monkeypatch, tmp_path):
    monkeypatch.setenv("FAKE_LATEX", "nosync")
    lay = build.build(doc, None, Config(latexmk=latexmk, pandoc=fake))[2]
    a, b = calls(tmp_path)
    assert "-g" not in a["args"] and "-g" in b["args"]
    assert lay.measured
    assert doc.with_suffix(".docx").is_file()


def test_synctex_switched_off_is_not_rebuilt(doc, latexmk, fake, monkeypatch, tmp_path):
    monkeypatch.setenv("FAKE_LATEX", "nosync")
    monkeypatch.setenv("FAKE_PROBE", PROBE + "<tejtex synctex=0/tejtex>\n")
    for i in range(3):
        assert main(["build", str(doc), "--latexmk", latexmk, "--pandoc", fake, "-q"]) == Exit.OK
    assert [("-g" in c["args"]) for c in calls(tmp_path)] == [False, False, False]
    assert doc.with_suffix(".docx").is_file()


def test_synctex_on_but_file_gone_is_rebuilt_once(doc, latexmk, fake, monkeypatch, tmp_path):
    monkeypatch.setenv("FAKE_LATEX", "nosync")
    monkeypatch.setenv("FAKE_PROBE", PROBE + "<tejtex synctex=1/tejtex>\n")
    assert main(["build", str(doc), "--latexmk", latexmk, "--pandoc", fake, "-q"]) == Exit.OK
    assert [("-g" in c["args"]) for c in calls(tmp_path)] == [False, True]


def test_synctex_file_is_kept_next_to_the_pdf(doc, latexmk, fake, tmp_path):
    assert main(["build", str(doc), "--latexmk", latexmk, "--pandoc", fake, "-q"]) == Exit.OK
    assert len(calls(tmp_path)) == 1
    assert doc.with_suffix(".synctex.gz").is_file()


def test_old_kernel(doc, latexmk, fake, monkeypatch, tmp_path, caplog):
    monkeypatch.setenv("FAKE_LATEX", "old")
    assert main(["build", str(doc), "--latexmk", latexmk, "--pandoc", fake]) == Exit.OK
    assert len(calls(tmp_path)) == 2
    assert "could not be measured" in caplog.text
    assert doc.with_suffix(".docx").is_file()


def test_bad_latex_timeout():
    with pytest.raises(SystemExit) as e:
        main(["build", "a.tex", "--latex-timeout", "0"])
    assert e.value.code == Exit.USAGE


def test_compile_has_no_latex_options():
    with pytest.raises(SystemExit) as e:
        main(["compile", "a.tex", "--latexmk", "x"])
    assert e.value.code == Exit.USAGE


def digest(folder):
    return {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(folder.iterdir()) if f.suffix in (".tex", ".bib")}


def test_real_build(tmp_path, real_latexmk, real_pandoc):
    d = tmp_path / "real"
    d.mkdir()
    (d / "main.tex").write_text(PAPER, encoding="utf-8")
    (d / "refs.bib").write_text(BIB, encoding="utf-8")
    before = digest(d)
    assert main(["build", str(d / "main.tex"), "-q"]) == Exit.OK
    assert digest(d) == before
    assert (d / "main.pdf").read_bytes().startswith(b"%PDF")
    assert "Output written on main.pdf (1 page" in (d / "main.log").read_text("utf-8", "replace")
    text = shown((d / "main.docx").read_bytes())
    assert "Build Test" in text
    assert any("The TeXbook" in t for t in text)
    assert main(["build", str(d / "main.tex"), "-q"]) == Exit.OK
    assert digest(d) == before


def test_real_build_error(tmp_path, real_latexmk, real_pandoc, caplog):
    d = tmp_path / "bad"
    d.mkdir()
    (d / "main.tex").write_text("\\documentclass{article}\n\\begin{document}\n\\nosuchcommand\n\\end{document}\n", encoding="utf-8")
    assert main(["build", str(d / "main.tex")]) == Exit.CONVERT
    assert "main.tex:3: Undefined control sequence" in caplog.text
    assert not (d / "main.docx").exists()
