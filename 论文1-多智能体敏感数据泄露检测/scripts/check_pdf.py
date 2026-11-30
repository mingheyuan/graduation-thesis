"""编译后的版面检查：图、表、算法的题注是否按编号顺序出现，离正文首次引用是否太远。

图和不长的表是浮动体，LaTeX 会把放不下的浮动体挪到后面的页首；跨页的长表不浮动。两者混排时有可能出现
“表 6.3 排在表 6.2 前面”或者图表离引用处很远的情况，这个脚本把这类问题找出来。
用法：python scripts/check_pdf.py [thesis/latex/main.pdf]   （需要 pdftotext；本机没有时用 TeX 容器镜像里的）
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
pdf = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "thesis" / "latex" / "main.pdf"
if shutil.which("pdftotext"):
    cmd = ["pdftotext", "-layout", str(pdf), "-"]
elif shutil.which("docker"):
    cmd = ["docker", "run", "--rm", "--network", "none", "-v", f"{pdf.parent.resolve()}:/work:ro", "-w", "/work",
           os.environ.get("TEX_IMAGE", "makg-tex:local"), "pdftotext", "-layout", pdf.name, "-"]
else:
    sys.exit("没有 pdftotext，跳过版面检查")
text = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
pages = text.split("\f")
CAP = re.compile(r"^\s*(表|图|算法)\s?(\d+|[A-Z])\.(\d+)\s+\S")
REF = re.compile(r"(表|图|算法)\s?(\d+|[A-Z])\.(\d+)")
caption_page, first_ref, order = {}, {}, {"表": [], "图": [], "算法": []}
body = False
for n, page in enumerate(pages, 1):
    lines = page.split("\n")
    if not body:  # 跳过封面、摘要、目录：正文从页眉里出现“1 绪论”的那一页算起
        body = any(re.search(r"\b1\s+绪论\s*$", l) for l in lines[:3])
        if not body:
            continue
    for l in lines:
        m = CAP.match(l)
        key = m.groups() if m else None
        # 题注行：以“表 6.2 标题”开头的短行，并且不是正文句子（正文句子以句读结尾，或编号后面紧跟“给出、所示”等字或标点）
        s_ = re.sub(r"\s+", " ", l.strip())
        is_cap = key and len(s_) <= 56 and s_[-1] not in "。；，、：" and not re.match(
            r"^(表|图|算法)\s?[\dA-Z]+\.\d+\s*(给出|是一|的|和|把表|所示|可以|表明|分别|至|、|，|。|；|）)", s_)
        if is_cap and key not in caption_page:
            caption_page[key] = n
            order[key[0]].append(key)
        for r in REF.finditer(l):
            first_ref.setdefault(r.groups(), n)
problems = []
for kind, keys in order.items():
    def rank(k):
        return (ord(k[1]) + 1000 if k[1].isalpha() else int(k[1]), int(k[2]))
    for a, b in zip(keys, keys[1:]):
        if rank(a) > rank(b):
            problems.append(f"{kind} {a[1]}.{a[2]} 排在 {kind} {b[1]}.{b[2]} 前面（第 {caption_page[a]}、{caption_page[b]} 页）")
far = []
for key, n in caption_page.items():
    d = n - first_ref.get(key, n)
    if d < 0 or d > 2:
        far.append(f"{key[0]} {key[1]}.{key[2]} 在第 {n} 页，首次引用在第 {first_ref[key]} 页")
missing = sorted(set(first_ref) - set(caption_page))
print(f"版面检查：{len(pages) - 1} 页，题注 {len(caption_page)} 个；顺序问题 {len(problems)} 个，离引用处超过 2 页的 {len(far)} 个，有引用而没找到题注的 {len(missing)} 个")
for p in problems + far + [f"没找到题注：{k[0]} {k[1]}.{k[2]}" for k in missing]:
    print("  -", p)
sys.exit(1 if problems or missing else 0)
