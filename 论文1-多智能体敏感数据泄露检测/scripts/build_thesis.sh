#!/bin/bash
# 把各章合并成一个 Markdown 文件，便于导入 Word 排版：scripts/build_thesis.sh
cd "$(dirname "$0")/../thesis" || exit 1
out="全文.md"
: > "$out"
for f in 00-摘要.md 01-绪论.md 02-相关技术与研究现状.md 03-泄露路径模型.md 04-检测与处置系统设计.md 05-系统实现.md 06-实验与分析.md 07-总结与展望.md 参考文献.md 致谢.md 附录.md; do
  cat "$f" >> "$out"
  printf '\n\n' >> "$out"
done
echo "written thesis/$out: $(wc -m < "$out") chars"
