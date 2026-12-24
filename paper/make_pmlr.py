"""Derive the PMLR camera-ready source from the NeurIPS-workshop camera-ready.

Reads glee_competition_paper.tex and fig_noise.tex, which stay untouched, and
writes pmlr/main.tex and pmlr/fig_noise.tex. Only the format changes: document
class, author block, keywords, citation commands and float markup. Every prose
sentence is carried over as is.

The organizers' proceedings.tex is not generated here; copy it unchanged from
their template into pmlr/.
"""
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
OUT = HERE / "pmlr"
SRC = (HERE / "glee_competition_paper.tex").read_text(encoding="utf-8")

PREAMBLE = r"""\documentclass[pmlr]{jmlr}

\usepackage{array}
\usepackage{booktabs}
\usepackage{longtable}
\usepackage{microtype}
\usepackage{tikz}
\usepackage{float}

% Set the longtable caption like every other caption in this class.
\makeatletter
\def\LT@makecaption#1#2#3{\LT@mcol\LT@cols c{\hbox to\z@{\hss
  \parbox[t]{\linewidth}{\normalsize\@makecaption{#2}{#3}\endgraf\vskip\baselineskip}\hss}}}
\makeatother

% --- styles used by fig_noise.tex ------------------------------------
%(tikz)s
\input{proceedings}

\title[Same Policy, Different Ratings]{Same Policy, Different Ratings: A Deterministic GLEE Agent and the Measurement Problem It Exposed}

\author{\Name{Yosef Zoabi} \Email{yosef.zoabi@campus.technion.ac.il}\\
  \addr Faculty of Data and Decision Sciences\\
  \addr Technion -- Israel Institute of Technology, Haifa, Israel\\
  \addr GLEE Agent ID \texttt{edb1db91303e} (7aidara\_Gamma); 6th agent track, 2nd human track\\
  \addr Code: \url{https://github.com/YosefZoabi/glee-agent}}

\begin{document}

\maketitle

\begin{abstract}
%(abstract)s
\end{abstract}

\begin{keywords}
agent evaluation, live competitions, rating systems, behavioral auditing,
bargaining, negotiation, persuasion
\end{keywords}

%(body)s

\bibliography{references}

\appendix
\setcounter{table}{0}
\renewcommand{\theHtable}{A\arabic{table}}
\renewcommand{\thetable}{A\arabic{table}}

%(appendix)s
\end{document}
"""


def between(text, start, end):
    """Text between two markers that must each occur exactly once."""
    for marker in (start, end):
        if text.count(marker) != 1:
            raise SystemExit(f"expected exactly one {marker!r}, found {text.count(marker)}")
    head, tail = text.index(start) + len(start), text.index(end)
    return text[head:tail].strip("\n")


def braced(text, start):
    """Return (content, end) of the brace group opening at text[start]."""
    depth = 0
    for i in range(start, len(text)):
        if text[i] in "{}" and text[i - 1] != "\\":
            depth += 1 if text[i] == "{" else -1
            if depth == 0:
                return text[start + 1:i], i + 1
    raise SystemExit("unbalanced braces")


def floatconts(match):
    """Rewrite a float as the \\floatconts form that the jmlr class expects."""
    env, place, inner = match.group(1), match.group(2), match.group(3)
    at = inner.index(r"\caption{")
    caption, end = braced(inner, at + len(r"\caption"))
    label = re.search(r"\\label\{([^}]*)\}", inner[end:])
    before = inner[:at].strip()
    after = (inner[end:end + label.start()] + inner[end + label.end():]).strip()
    size = "".join(s for s in (r"\small", r"\footnotesize") if s in before)
    if label.group(1) == "tab:register":
        return longtable(caption, label.group(1), size, after)
    content = after or before.replace(r"\centering", "").strip()
    return "\n".join((
        rf"\begin{{{env}}}{place}", rf"\floatconts{{{label.group(1)}}}",
        rf"{{\caption{{{caption}}}}}", "{" + size + ("%\n" if not size else "\n") + content + "}",
        rf"\end{{{env}}}"))


def longtable(caption, label, size, tabular):
    """The intervention register is taller than a page, so let it break."""
    columns, end = braced(tabular, tabular.index("{@{}"))
    columns = columns.replace("p{", r">{\raggedright\arraybackslash}p{")
    rows = tabular[end:tabular.index(r"\end{tabular}")].strip()
    head, body = rows.split("\\midrule\n", 1)
    body = body[:body.rindex(r"\bottomrule")]
    return "\n".join((
        "{" + size, rf"\begin{{longtable}}{{{columns}}}",
        rf"\caption{{{caption}}}\label{{{label}}}\\[1ex]", head + r"\midrule", r"\endfirsthead",
        r"\multicolumn{4}{@{}l}{\emph{Table~\thetable, continued}}\\[0.5ex]",
        head + r"\midrule", r"\endhead", r"\bottomrule", r"\endfoot",
        body + r"\end{longtable}", "}"))


def convert(text):
    text = text.replace(r"\cite{", r"\citep{")
    text = re.sub(r"_\{\\rm\s+(\w+)\}", r"_{\\mathrm{\1}}", text)
    text = re.sub(r"\\begin\{(table|figure)\}(\[\w+\])(.*?)\\end\{\1\}", floatconts, text, flags=re.S)
    return text


def main():
    parts = {
        "tikz": between(SRC, "% --- styles used by fig_noise.tex ------------------------------------\n",
                        r"\workshoptitle{"),
        "abstract": between(SRC, r"\begin{abstract}", r"\end{abstract}"),
        "body": convert(r"\section{Introduction}" + "\n" + between(SRC, r"\section{Introduction}", "\\label{endmain}\n")),
        "appendix": convert(r"\section{Supplementary behavioral evidence}" + "\n"
                            + between(SRC, r"\renewcommand{\thetable}{A\arabic{table}}", r"\end{document}")),
    }
    # \scriptsize is 8pt in this 11pt class; the figure was drawn for 7pt labels.
    parts["tikz"] = parts["tikz"].replace(r"\scriptsize", r"\fontsize{7}{8}\selectfont")
    out = PREAMBLE
    for key, value in parts.items():
        out = out.replace(f"%({key})s", value)
    OUT.mkdir(exist_ok=True)
    (OUT / "main.tex").write_text(out, encoding="utf-8")
    # Computer Modern digits are wider than Times, so move the axis titles left.
    figure = (HERE / "fig_noise.tex").read_text(encoding="utf-8")
    for old, new in (("at (-0.920,1.125)", "at (-1.060,1.125)"), ("at (6.380,1.125)", "at (6.300,1.125)")):
        if figure.count(old) != 1:
            raise SystemExit(f"expected exactly one {old!r} in fig_noise.tex")
        figure = figure.replace(old, new)
    (OUT / "fig_noise.tex").write_text(figure, encoding="utf-8")
    print("wrote", OUT / "main.tex")


if __name__ == "__main__":
    main()
