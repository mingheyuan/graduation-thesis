#!/bin/bash
# 由 Markdown 生成 LaTeX 工程并编译出 PDF：
#   scripts/build_pdf.sh            # 论文与开题报告
# 结果：thesis/毕业论文.pdf、docs/开题报告.pdf。
# 编译器：本机有 latexmk/xelatex 时直接用；否则用本机已有的 TeX Live 容器镜像（环境变量 TEX_IMAGE，默认 makg-tex:local，
# 断网运行，只挂载 LaTeX 工程目录）。两者都没有时只生成 .tex，请自行用 TeX Live、MacTeX 或 Overleaf（编译器选 XeLaTeX）编译。
set -u
cd "$(dirname "$0")/.." || exit 1
PY=.venv/bin/python; [ -x "$PY" ] || PY=python3
"$PY" scripts/build_latex.py all || exit 1
IMAGE="${TEX_IMAGE:-makg-tex:local}"
compile() {  # $1 目录  $2 主文件名（不含扩展名）  $3 输出 PDF
  local dir="$1" main="$2" out="$3" run
  if command -v xelatex >/dev/null 2>&1; then
    run() { (cd "$dir" && xelatex -interaction=nonstopmode -halt-on-error "$main.tex" > build.log 2>&1); }
  elif command -v docker >/dev/null 2>&1 && docker image inspect "$IMAGE" >/dev/null 2>&1; then
    run() { docker run --rm --network none -v "$PWD/$dir":/work -w /work "$IMAGE" sh -c "xelatex -interaction=nonstopmode -halt-on-error $main.tex > build.log 2>&1"; }
  else
    echo "未找到 xelatex，也没有可用的 TeX 容器镜像：已生成 $dir/$main.tex，请自行编译"; return 1
  fi
  for i in 1 2 3; do
    run || { echo "编译失败：$dir/$main.tex"; grep -n '^!' -A6 "$dir/build.log" | head -20; return 1; }
  done
  cp "$dir/$main.pdf" "$out"
  echo "written $out：$(grep -o 'Output written on [^(]*([0-9]* pages' "$dir/build.log" | grep -o '[0-9]* pages')，" \
       "未定义的引用 $(grep -c 'undefined' "$dir/build.log")，缺字 $(grep -c 'Missing character' "$dir/build.log")，溢出 $(grep -c 'Overfull' "$dir/build.log")"
}
compile thesis/latex main "thesis/毕业论文.pdf"
compile docs/latex proposal "docs/开题报告.pdf"
