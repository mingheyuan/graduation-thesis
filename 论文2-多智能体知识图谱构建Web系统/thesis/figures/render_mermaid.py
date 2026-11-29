"""把本目录下的 Mermaid 源文件（*.mmd）渲染为 PNG。

用法: python thesis/figures/render_mermaid.py [目录 ...]
依赖：playwright（Python 包）和本机 Chrome；mermaid.min.js 可通过 `npm install mermaid` 获得。
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
MERMAID = HERE.parents[1] / ".tools" / "mermaid" / "node_modules" / "mermaid" / "dist" / "mermaid.min.js"
# 默认渲染本目录和 docs/figures/ 下的 .mmd；也可以在命令行指定目录
DIRS = [Path(a) for a in sys.argv[1:]] or [HERE, HERE.parents[1] / "docs" / "figures"]

PAGE = """<!doctype html><html><head><meta charset="utf-8">
<style>body{margin:0;background:#fff;font-family:"PingFang SC","Microsoft YaHei",sans-serif}#box{display:inline-block;padding:16px}</style>
</head><body><div id="box"><pre class="mermaid">__CODE__</pre></div></body></html>"""


def main() -> None:
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 2400, "height": 1400}, device_scale_factor=2)
        for src in sorted(p for d in DIRS for p in d.glob("*.mmd")):
            code = src.read_text(encoding="utf-8").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            page.set_content(PAGE.replace("__CODE__", code))
            page.add_script_tag(path=str(MERMAID))
            page.evaluate("""async () => {
                mermaid.initialize({startOnLoad: false, theme: 'neutral', securityLevel: 'loose',
                    themeVariables: {fontFamily: '"PingFang SC","Microsoft YaHei",sans-serif', fontSize: '15px'},
                    flowchart: {htmlLabels: true, curve: 'basis', useMaxWidth: false}, sequence: {useMaxWidth: false}, er: {useMaxWidth: false}, state: {useMaxWidth: false}});
                await mermaid.run();
            }""")
            page.wait_for_selector("#box svg")
            page.locator("#box").screenshot(path=str(src.with_suffix(".png")))
            print("rendered", src.with_suffix(".png").name)
        browser.close()


if __name__ == "__main__":
    main()
