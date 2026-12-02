from types import SimpleNamespace

from tejtex import compiler, front, frontend
from tejtex.config import Config
from tejtex.ir.nodes import Footnote, Heading, Placeholder, text, walk


def rewrite(t):
    s = SimpleNamespace(text=t, body=t.find("\\begin{document}"))
    return frontend.apply(t, front.spans(s))


ACM = r"""\documentclass[sigconf]{acmart}
\begin{document}
\title{T}
\author{Ben Trovato}
\authornote{Both contributed equally.}
\email{ben@x.org}
\orcid{1234}
\author{G. Tobin}
\authornotemark[1]
\email{tobin@x.org}
\affiliation{%
  \institution{Institute for Clarity}
  \city{Dublin}
  \state{Ohio}
  \country{USA}
}
\author{Lars Th{\o}rv{\"a}ld}
\affiliation{\institution{The Group}\city{Hekla}\country{Iceland}}
\email{larst@affiliation.org}
\begin{abstract}
Short.
\end{abstract}
\begin{CCSXML}
<ccs2012><concept>x</concept></ccs2012>
\end{CCSXML}
\ccsdesc[500]{Computing~Embedded systems}
\ccsdesc{Computing~Networks}
\ccsdesc[100]{Theory~Logic}
\keywords{one, two}
\begin{teaserfigure}
\caption{Teaser.}
\end{teaserfigure}
\maketitle
\section{Intro}
Text.
\begin{acks}
Thanks.
\end{acks}
\begin{verbatim}
\begin{acks} kept \end{acks}
\end{verbatim}
\end{document}
"""


def test_acm_authors_affiliations_ccs_and_keywords():
    t = rewrite(ACM)
    assert t.count("\\author{") == 1 and "\\affiliation" not in t and "\\email" not in t and "\\orcid" not in t
    one, two = t[t.index("\\author{") + 8:t.index("\\begin{abstract}")].split(" \\and ")
    assert one.split(" \\\\ ") == ["Ben Trovato\\thanks{Both contributed equally.}", "G. Tobin", "ben@x.org", "tobin@x.org",
                                   "Institute for Clarity", "Dublin, Ohio, USA"]
    assert two.split(" \\\\ ")[:3] == ["Lars Th{\\o}rv{\\\"a}ld", "The Group", "Hekla, Iceland"]
    assert two.strip().endswith("larst@affiliation.org}")
    assert "ccs2012" not in t and "\\ccsdesc" not in t
    assert "\\section*{CCS Concepts}\n• Computing → \\textbf{Embedded systems}; \\textit{Networks}. • Theory → Logic." in t
    assert "\\section*{Keywords}\none, two" in t
    assert "\\begin{figure*}" in t and "teaserfigure" not in t
    assert t.count("\\section*{Acknowledgments}") == 1 and "\\begin{acks} kept \\end{acks}" in t


REVTEX = r"""\documentclass[reprint]{revtex4-2}
\begin{document}
\preprint{APS/123}
\title{A Title}
\thanks{Title note}
\author{Ann Author}
 \altaffiliation{XYZ University.}
\author{Second Author}
 \email{second@inst.edu}
\affiliation{First institution\\ Line two% a comment with \\
}
\collaboration{MUSO Collaboration}
\author{Charlie Author}
 \homepage{http://x.edu/~c}
\affiliation{Second institution}
\affiliation{Third institution}
\author{D. One}
\author{E. Two}
\author{F. Three}
\affiliation{Fourth}
\date{\today}
\maketitle
\begin{acknowledgments}
We thank.
\end{acknowledgments}
\end{document}
"""


def test_revtex_groups_affiliations_and_notes():
    t = rewrite(REVTEX)
    assert "\\preprint" not in t and "\\title{A Title\\thanks{Title note}}" in t and "\\date{(Dated: \\today)}" in t
    groups = t[t.index("\\author{") + 8:t.index("\\date")].strip()[:-1].split(" \\and ")
    assert groups[0] == "Ann Author\\thanks{Also at XYZ University.} and Second Author\\thanks{second@inst.edu} \\\\ " \
                        "First institution\\\\ Line two \\\\ (MUSO Collaboration)"
    assert groups[1] == "Charlie Author\\thanks{\\url{http://x.edu/~c}} \\\\ Second institution and \\\\ Third institution"
    assert groups[2] == "D. One, E. Two, and F. Three \\\\ Fourth"
    assert "\\section*{Acknowledgments}" in t


IEEE = r"""\documentclass[journal]{IEEEtran}
\author{Michael~Shell,~\IEEEmembership{Member,~IEEE}}
\begin{document}
\maketitle
\begin{abstract}
The abstract.
\end{abstract}
\begin{IEEEkeywords}
IEEE, paper,
template.
\end{IEEEkeywords}
\markboth{Journal}{Shell \MakeLowercase{\textit{et al.}}: Bare Demo}
\IEEEPARstart{T}{his} demo.
\end{document}
"""


def test_ieee_keywords_join_the_abstract():
    t = rewrite(IEEE)
    assert "\\textit{Index Terms}---IEEE, paper, template.\n\\end{abstract}" in t and "IEEEkeywords" not in t
    assert "\\textit{Member,~IEEE}" in t and "\nThis demo." in t and "markboth" not in t


ELS = r"""\documentclass[preprint,12pt]{elsarticle}
\begin{document}
\begin{frontmatter}
\title{T}
\author[a]{A. Author}
\author[b]{B. Author}
\affiliation[a]{organization={Org},addressline={},city={City},country={Land}}
\affiliation[b]{organization={},city={}}
\begin{abstract}
Text.
\end{abstract}
\begin{graphicalabstract}
\end{graphicalabstract}
\begin{highlights}
\item One
\end{highlights}
\begin{keyword}
alpha \sep beta
\end{keyword}
\end{frontmatter}
\end{document}
"""


def test_elsevier_front_matter_titles():
    t = rewrite(ELS)
    assert "\\author{A. Author, B. Author \\\\ Org, City, Land}" in t and "\\affiliation" not in t
    assert "\\section*{Graphical Abstract}" in t and "\\section*{Highlights}\n\\begin{itemize}\n\\item One\n\\end{itemize}" in t
    assert "\\textit{Keywords:} alpha , beta" in t and "\\begin{abstract}\n\\textbf{Abstract}\n\n" in t


def test_other_classes_are_untouched():
    t = "\\documentclass{article}\n\\begin{document}\n\\author{A}\\affiliation{B}\n\\end{document}\n"
    assert rewrite(t) == t


def test_acm_front_matter_reaches_the_document_model(tmp_path, real_pandoc):
    src = tmp_path / "main.tex"
    src.write_text(ACM, encoding="utf-8")
    doc = compiler.read_doc(src, Config(root=str(tmp_path)))
    assert [text(a)[:11] for a in doc.meta.authors] == ["Ben Trovato", "Lars Thørvä"]
    assert "Institute for Clarity" in text(doc.meta.authors[0])
    assert not [n for n in walk(doc) if isinstance(n, Placeholder)]
    heads = [text(n.inlines) for n in walk(doc) if isinstance(n, Heading)]
    assert heads[:2] == ["CCS Concepts", "Keywords"] and "Acknowledgments" in heads


def test_ieee_title_notes_have_no_mark(tmp_path, real_pandoc):
    src = tmp_path / "main.tex"
    body = r"""\begin{document}
\title{T}
\author{A. Author\thanks{A. Author is with X.}}
\maketitle
Text.\footnote{Body note.}
\end{document}
"""
    src.write_text("\\documentclass[journal]{IEEEtran}\n" + body, encoding="utf-8")
    doc = compiler.read_doc(src, Config(root=str(tmp_path)))
    assert [n.number for n in walk(doc) if isinstance(n, Footnote)] == ["", "1"]
    src.write_text("\\documentclass{article}\n" + body, encoding="utf-8")
    doc = compiler.read_doc(src, Config(root=str(tmp_path)))
    assert [n.number for n in walk(doc) if isinstance(n, Footnote)] == ["*", "1"]


def test_revtex_table_notes_are_lettered_per_table(tmp_path, real_pandoc):
    src = tmp_path / "main.tex"
    src.write_text(r"""\documentclass[aps,prl,reprint]{revtex4-2}
\begin{document}
Text.\footnote{Body note.}
\begin{table}
\caption{One.}
\begin{tabular}{ll}
A\footnote{Note a.} & B\footnote{Note b.} \\
\end{tabular}
\end{table}
\begin{table}
\caption{Two.}
\begin{tabular}{l}
C\footnote{Again a.} \\
\end{tabular}
\end{table}
\begin{table}
\caption{Three.}
\begin{ruledtabular}
\begin{tabular}{lcdr}
\textrm{Left\footnote{Note a.}} & D\footnote{Note b.} & 1.5 & r \\
\end{tabular}
\end{ruledtabular}
\end{table}
More.\footnote{Second body note.}
\end{document}
""", encoding="utf-8")
    doc = compiler.read_doc(src, Config(root=str(tmp_path)))
    assert [n.number for n in walk(doc) if isinstance(n, Footnote)] == ["1", "a", "b", "a", "a", "b", "2"]
