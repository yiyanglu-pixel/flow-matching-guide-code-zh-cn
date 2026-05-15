#!/usr/bin/env python3
"""Translate LaTeX prose while preserving TeX structure.

Unlike placeholder-based translation, this scanner never sends LaTeX commands,
math, labels, citations, figures, or code listings to the translation model.
Only prose spans and selected human-readable command arguments are translated.
"""

from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path


TEXT_ARG_COMMANDS = {
    "title",
    "abstract",
    "section",
    "subsection",
    "subsubsection",
    "paragraph",
    "caption",
    "highlight",
    "emph",
    "textbf",
    "textit",
}

RAW_ENVIRONMENTS = {
    "equation",
    "equation*",
    "align",
    "align*",
    "alignat",
    "alignat*",
    "aligned",
    "aligned*",
    "gather",
    "gather*",
    "multline",
    "multline*",
    "minted",
    "algorithm",
    "algorithmic",
    "NiceTabular",
    "array",
    "pmatrix",
    "bmatrix",
    "cases",
    "tikzpicture",
}

NO_TRANSLATE_COMMANDS = {
    "label",
    "ref",
    "eqref",
    "cref",
    "Cref",
    "cite",
    "citep",
    "citet",
    "citealp",
    "citeauthor",
    "citeyear",
    "url",
    "href",
    "includegraphics",
    "input",
    "inputminted",
    "vspace",
    "hspace",
    "setcounter",
    "renewcommand",
    "newcommand",
    "newmdenv",
    "newtcolorbox",
    "usepackage",
    "definecolor",
    "usetikzlibrary",
    "tikzset",
    "author",
    "affiliation",
    "date",
    "metadata",
    "bibliography",
    "bibliographystyle",
    "documentclass",
    "makeatletter",
    "makeatother",
    "WarningFilter",
    "patchcmd",
    "numberwithin",
    "tcbuselibrary",
    "usemintedstyle",
    "setminted",
    "crefname",
    "Crefname",
}

THEOREM_LIKE_ENVS = {
    "theorem",
    "reptheorem",
    "proposition",
    "lemma",
    "definition",
    "assumption",
    "corollary",
}

BEGIN_TITLE_ENVS = {
    "pbox",
}

GLOSSARY = {
    "Flow Matching": "流匹配",
    "Flow matching": "流匹配",
    "flow matching": "流匹配",
    "FM": "FM",
    "generative modeling": "生成建模",
    "generative model": "生成模型",
    "generative models": "生成模型",
    "velocity field": "速度场",
    "vector field": "向量场",
    "probability path": "概率路径",
    "source distribution": "源分布",
    "target distribution": "目标分布",
    "state space": "状态空间",
    "state spaces": "状态空间",
    "Continuous Time Markov Chain": "连续时间马尔可夫链",
    "Continuous Time Markov Chains": "连续时间马尔可夫链",
    "Continuous Time Markov Process": "连续时间马尔可夫过程",
    "Continuous Time Markov Processes": "连续时间马尔可夫过程",
    "Diffusion Models": "扩散模型",
    "Diffusion models": "扩散模型",
    "Diffusion bridges": "扩散桥",
    "Riemannian Flow Matching": "黎曼流匹配",
    "Discrete Flow Matching": "离散流匹配",
    "Generator Matching": "生成元匹配",
    "marginalization trick": "边缘化技巧",
    "Marginalization Trick": "边缘化技巧",
    "mass conservation": "质量守恒",
    "Mass Conservation": "质量守恒",
    "continuity equation": "连续性方程",
    "Continuity Equation": "连续性方程",
    "ordinary differential equation": "常微分方程",
    "Ordinary Differential Equation": "常微分方程",
    "stochastic differential equation": "随机微分方程",
    "Stochastic Differential Equation": "随机微分方程",
    "neural network": "神经网络",
    "neural networks": "神经网络",
    "score function": "分数函数",
    "score": "分数",
    "drift": "漂移",
    "diffusion": "扩散",
    "jump process": "跳跃过程",
    "jump processes": "跳跃过程",
    "kernel": "核",
}

POST_REPLACEMENTS = {
    "Flow Matching": "流匹配",
    "流 Matching": "流匹配",
    "流动匹配": "流匹配",
    "流量匹配": "流匹配",
    "Flow匹配": "流匹配",
    "流程匹配": "流匹配",
    "流程模型": "流模型",
    "流程模式": "流模型",
    "流动模式": "流模型",
    "流量模型": "流模型",
    "流量转换": "流变换",
    "流动": "流",
    "基因模型": "生成建模",
    "基因建模": "生成建模",
    "基因": "生成",
    "生成建模制作": "生成建模",
    "生成建模型": "生成模型",
    "神经网络络": "神经网络",
    "几率": "概率",
    "源分配": "源分布",
    "目标分配": "目标分布",
    "速度领域": "速度场",
    "向量领域": "向量场",
    "发电机": "生成元",
    "发电器": "生成元",
    "马可夫": "马尔可夫",
    "马尔科夫": "马尔可夫",
    "里曼": "黎曼",
    "普通微分方程": "常微分方程",
    "随机差异方程": "随机微分方程",
    "持续时间": "连续时间",
    "Difmation": "扩散",
    "difunus": "扩散",
    "传播模型": "扩散模型",
    "传播模式": "扩散模型",
    "散射模型": "扩散模型",
    "散射桥": "扩散桥",
    "父亲": "去噪器",
    "流配": "流匹配",
    "流匹配配方": "流匹配配方",
    "调频": "FM",
    "Markov": "马尔可夫",
    "Riemannian": "黎曼",
    "欧几利得": "欧氏",
    "矢量字段": "向量场",
    "速度字段": "速度场",
    "速度域": "速度场",
    "源头分布": "源分布",
    "来源分布": "源分布",
    "目标分发": "目标分布",
    "分发": "分布",
    "常微分方程式": "常微分方程",
    "普通差异方程式": "常微分方程",
    "普通微分方程": "常微分方程",
    "连续时间马尔可夫进程": "连续时间马尔可夫过程",
    "跳转进程": "跳跃过程",
    "培训": "训练",
    "训练数据集": "训练数据集",
}


def find_matching(text: str, open_idx: int, open_ch: str, close_ch: str) -> int:
    depth = 0
    escaped = False
    for idx in range(open_idx, len(text)):
        ch = text[idx]
        if escaped:
            escaped = False
            continue
        if ch == "\\":
            escaped = True
            continue
        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return idx
    return -1


class Translator:
    def __init__(self, cache: dict[str, str], backend: str = "argos") -> None:
        self.cache = cache
        self.backend = backend

    def translate_text(self, text: str) -> str:
        if not re.search(r"[A-Za-z]{2,}", text):
            return text

        leading = re.match(r"^\s*", text).group(0)
        trailing = re.search(r"\s*$", text).group(0)
        core = text[len(leading) : len(text) - len(trailing) if trailing else len(text)]
        if not core:
            return text

        core = self.apply_source_glossary(core)
        key = f"{self.backend}:{core}"
        if key in self.cache:
            translated = self.cache[key]
        else:
            if self.backend == "argos":
                from argostranslate import translate

                translated = translate.translate(core, "en", "zh")
            else:
                raise ValueError(f"unsupported backend: {self.backend}")
            self.cache[key] = translated
        translated = self.apply_post_replacements(translated)
        return leading + translated + trailing

    @staticmethod
    def apply_source_glossary(text: str) -> str:
        return text

    @staticmethod
    def apply_post_replacements(text: str) -> str:
        for source, target in POST_REPLACEMENTS.items():
            text = text.replace(source, target)
        return text


class LatexScanner:
    def __init__(self, text: str, translator: Translator, translate_all: bool) -> None:
        self.text = text
        self.translator = translator
        self.translate_all = translate_all
        self.i = 0
        self.out: list[str] = []
        self.buf: list[str] = []

    def flush_text(self) -> None:
        if not self.buf:
            return
        segment = "".join(self.buf)
        self.out.append(self.translator.translate_text(segment) if self.translate_all else segment)
        self.buf = []

    def parse(self) -> str:
        while self.i < len(self.text):
            if self.text.startswith("\\begin{", self.i):
                self.handle_begin()
            elif self.text.startswith("\\[", self.i) or self.text.startswith("\\(", self.i):
                self.handle_display_or_inline_math()
            elif self.text[self.i] == "$":
                self.handle_dollar_math()
            elif self.text[self.i] == "\\":
                self.handle_command()
            elif self.text[self.i] == "%":
                self.handle_comment()
            else:
                self.buf.append(self.text[self.i])
                self.i += 1
        self.flush_text()
        return "".join(self.out)

    def append_raw(self, raw: str) -> None:
        self.flush_text()
        self.out.append(raw)

    def parse_bracket_content(self, open_ch: str, close_ch: str, translate: bool) -> str:
        if self.i >= len(self.text) or self.text[self.i] != open_ch:
            return ""
        start = self.i
        close = find_matching(self.text, start, open_ch, close_ch)
        if close < 0:
            self.i += 1
            return open_ch
        inner = self.text[start + 1 : close]
        self.i = close + 1
        if translate:
            inner = LatexScanner(inner, self.translator, translate_all=True).parse()
        return open_ch + inner + close_ch

    def handle_begin(self) -> None:
        self.flush_text()
        start = self.i
        m = re.match(r"\\begin\{([^}]+)\}", self.text[self.i :])
        if not m:
            self.out.append(self.text[self.i])
            self.i += 1
            return

        env = m.group(1)
        self.i += m.end()
        begin = self.text[start : self.i]

        if env in RAW_ENVIRONMENTS:
            end_pat = f"\\end{{{env}}}"
            end = self.text.find(end_pat, self.i)
            if end >= 0:
                self.out.append(begin + self.text[self.i : end + len(end_pat)])
                self.i = end + len(end_pat)
            else:
                self.out.append(begin)
            return

        self.out.append(begin)

        # Optional arguments immediately following selected environments.
        while self.i < len(self.text) and self.text[self.i].isspace():
            self.out.append(self.text[self.i])
            self.i += 1

        if self.i < len(self.text) and self.text[self.i] == "[":
            translate_optional = env in THEOREM_LIKE_ENVS
            self.out.append(self.parse_bracket_content("[", "]", translate=translate_optional))

        while self.i < len(self.text) and self.text[self.i].isspace():
            self.out.append(self.text[self.i])
            self.i += 1

        if env == "reptheorem":
            # \begin{reptheorem}{label}[Title]
            if self.i < len(self.text) and self.text[self.i] == "{":
                self.out.append(self.parse_bracket_content("{", "}", translate=False))
            if self.i < len(self.text) and self.text[self.i] == "[":
                self.out.append(self.parse_bracket_content("[", "]", translate=True))
        elif env in BEGIN_TITLE_ENVS:
            if self.i < len(self.text) and self.text[self.i] == "{":
                self.out.append(self.parse_bracket_content("{", "}", translate=True))

    def handle_command(self) -> None:
        self.flush_text()
        m = re.match(r"\\([A-Za-z]+)(\*)?", self.text[self.i :])
        if not m:
            self.out.append(self.text[self.i : self.i + 2])
            self.i += 2
            return

        name = m.group(1)
        start = self.i
        self.i += m.end()
        command = self.text[start : self.i]
        self.out.append(command)

        if name in TEXT_ARG_COMMANDS:
            self.copy_spaces()
            while self.i < len(self.text) and self.text[self.i] == "[":
                # Section short titles are human-readable too.
                self.out.append(self.parse_bracket_content("[", "]", translate=True))
                self.copy_spaces()
            if self.i < len(self.text) and self.text[self.i] == "{":
                self.out.append(self.parse_bracket_content("{", "}", translate=True))
            return

        if name in NO_TRANSLATE_COMMANDS:
            self.copy_balanced_args(translate=False)
            return

        # Bare known macros such as \eg and \ie should remain unchanged; unknown
        # command arguments are preserved to avoid breaking macro definitions.
        self.copy_balanced_args(translate=False)

    def copy_spaces(self) -> None:
        while self.i < len(self.text) and self.text[self.i].isspace():
            self.out.append(self.text[self.i])
            self.i += 1

    def copy_balanced_args(self, translate: bool) -> None:
        while True:
            self.copy_spaces()
            if self.i < len(self.text) and self.text[self.i] == "[":
                self.out.append(self.parse_bracket_content("[", "]", translate=translate))
                continue
            if self.i < len(self.text) and self.text[self.i] == "{":
                self.out.append(self.parse_bracket_content("{", "}", translate=translate))
                continue
            break

    def handle_display_or_inline_math(self) -> None:
        start = self.i
        end_token = "\\]" if self.text.startswith("\\[", self.i) else "\\)"
        end = self.text.find(end_token, self.i + 2)
        if end < 0:
            self.append_raw(self.text[self.i : self.i + 2])
            self.i += 2
        else:
            self.append_raw(self.text[start : end + 2])
            self.i = end + 2

    def handle_dollar_math(self) -> None:
        start = self.i
        if self.text.startswith("$$", self.i):
            end = self.text.find("$$", self.i + 2)
            length = 2
        else:
            end = self.i + 1
            escaped = False
            while end < len(self.text):
                ch = self.text[end]
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == "$":
                    break
                end += 1
            length = 1
        if end < 0 or end >= len(self.text):
            self.buf.append(self.text[self.i])
            self.i += 1
        else:
            self.append_raw(self.text[start : end + length])
            self.i = end + length

    def handle_comment(self) -> None:
        self.flush_text()
        end = self.text.find("\n", self.i)
        if end < 0:
            self.out.append(self.text[self.i :])
            self.i = len(self.text)
        else:
            self.out.append(self.text[self.i : end + 1])
            self.i = end + 1


def translate_preamble(preamble: str, translator: Translator) -> str:
    out: list[str] = []
    i = 0
    while i < len(preamble):
        m = re.search(r"\\(title|abstract)\*?\s*\{", preamble[i:])
        if not m:
            out.append(preamble[i:])
            break
        start = i + m.start()
        brace = i + m.end() - 1
        close = find_matching(preamble, brace, "{", "}")
        if close < 0:
            out.append(preamble[i:])
            break
        out.append(preamble[i:start])
        command_prefix = preamble[start : brace + 1]
        inner = preamble[brace + 1 : close]
        out.append(command_prefix)
        out.append(LatexScanner(inner, translator, translate_all=True).parse())
        out.append("}")
        i = close + 1
    return "".join(out)


def translate_document(source: str, translator: Translator) -> str:
    marker = r"\begin{document}"
    if marker in source:
        preamble, body = source.split(marker, 1)
        preamble = translate_preamble(preamble, translator)
        body = marker + body
        translated_body = LatexScanner(body, translator, translate_all=True).parse()
        return preamble + translated_body
    return LatexScanner(source, translator, translate_all=True).parse()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cache", type=Path, default=Path("segment_translation_cache.json"))
    parser.add_argument("--backend", choices=["argos"], default="argos")
    args = parser.parse_args()

    cache: dict[str, str] = {}
    if args.cache.exists():
        cache = json.loads(args.cache.read_text(encoding="utf-8"))

    translator = Translator(cache, backend=args.backend)
    source = args.input.read_text(encoding="utf-8")
    translated = translate_document(source, translator)

    header = (
        "% Chinese translation of arXiv:2412.06264v1, Flow Matching Guide and Code.\n"
        "% Generated from the authors' arXiv TeX source; math, code, labels, and citations are preserved.\n"
        "% Compile with XeLaTeX if you want to typeset the Chinese text.\n"
    )
    translated = header + translated

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(translated, encoding="utf-8")
    args.cache.write_text(json.dumps(cache, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    print(f"wrote {args.output}")
    print(f"cache entries: {len(cache)}")
    print(f"data dirs: XDG_CONFIG_HOME={os.environ.get('XDG_CONFIG_HOME', '')}")


if __name__ == "__main__":
    main()
