"""Generate a labelled LaTeX fault corpus for latex-doctor.

Each case is a tiny project with exactly one injected defect and an expected.json naming the code
the scanner should emit. Building the corpus this way keeps the fault, its location and its
expected diagnosis together, so recall and false-positive rate are measured, not asserted.
"""
from __future__ import annotations

import json
import os
import shutil

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "corpus")

PRE = r"""\documentclass{article}
\usepackage{graphicx}
\usepackage{amsmath}
\numberwithin{equation}{section}
\title{A Tiny Paper}
\author{A. Author}
\bibliographystyle{plain}
"""
BIB = r"""@article{good2020,
  author = {Good, A.},
  title = {A real entry},
  journal = {J. Real},
  year = {2020}
}
"""


def w(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def case(name, body, faults, bib=True):
    d = os.path.join(ROOT, name)
    if os.path.isdir(d):
        shutil.rmtree(d)
    w(os.path.join(d, "main.tex"), PRE + body)
    if bib:
        w(os.path.join(d, "refs.bib"), BIB)
    w(os.path.join(d, "expected.json"), json.dumps({"faults": faults}, ensure_ascii=False, indent=2))


CLEAN_BODY = r"""\begin{document}
\maketitle
\section{Introduction}\label{sec:intro}
See Section~\ref{sec:intro} and \cite{good2020}.
\begin{equation}
  E = mc^{2}
\end{equation}
\begin{tabular}{lcr}
  a & b & c \\
  d & e & f \\
\end{tabular}
\end{document}
"""


def main():
    if os.path.isdir(ROOT):
        shutil.rmtree(ROOT)
    os.makedirs(ROOT)

    case("00_clean", CLEAN_BODY, [])

    case("01_brace_extra", CLEAN_BODY.replace(r"\maketitle", r"\maketitle}"),
         [{"code": "LAT001", "file": "main.tex"}])

    case("02_brace_missing", CLEAN_BODY.replace(r"\section{Introduction}", r"\section{Introduction"),
         [{"code": "LAT002", "file": "main.tex"}])

    case("03_env_cross", r"""\begin{document}
\begin{enumerate}
\item one
\begin{itemize}
\item nested
\end{enumerate}
\end{itemize}
\end{document}
""", [{"code": "LAT004", "file": "main.tex"}])

    case("04_env_unclosed", r"""\begin{document}
\begin{equation}
  a = b
\end{document}
""", [{"code": "LAT005", "file": "main.tex"}])

    case("05_math_unclosed", r"""\begin{document}
The value $x + y is wrong here.
\end{document}
""", [{"code": "LAT006", "file": "main.tex"}])

    case("06_ref_undefined", r"""\begin{document}
As shown in Figure~\ref{fig:missing}, the trend is clear.
\end{document}
""", [{"code": "LAT008", "file": "main.tex"}])

    case("07_cite_missing", r"""\begin{document}
This was shown before~\cite{ghost2099}.
\bibliography{refs}
\end{document}
""", [{"code": "LAT009", "file": "main.tex"}])

    case("08_pkg_after_body", r"""\begin{document}
\usepackage{hyperref}
Text.
\end{document}
""", [{"code": "LAT010", "file": "main.tex"}])

    case("09_tabular_mismatch", r"""\begin{document}
\begin{tabular}{lcr}
  a & b & c \\
  d & e \\
\end{tabular}
\end{document}
""", [{"code": "LAT012", "file": "main.tex"}])

    case("10_graphic_missing", r"""\begin{document}
\includegraphics{figs/gone.pdf}
\end{document}
""", [{"code": "LAT013", "file": "main.tex"}])

    case("11_cjk_no_package", r"""\begin{document}
这是一段中文，没有加载任何中文宏包。
\end{document}
""", [{"code": "LAT011", "file": "main.tex"}])

    case("12_label_duplicate", r"""\begin{document}
\section{One}\label{sec:a}
\section{Two}\label{sec:a}
\end{document}
""", [{"code": "LAT007", "file": "main.tex"}])

    n = len([d for d in os.listdir(ROOT) if os.path.isdir(os.path.join(ROOT, d))])
    print(f"corpus cases: {n}")


if __name__ == "__main__":
    main()
