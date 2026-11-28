"""驱动真实运行的系统走一遍主要流程并截图（用于论文插图和验收）。

前置：后端已启动并托管了构建好的前端；本机装有 Chrome。
用法: ADMIN_PASSWORD=... python src/scripts/take_screenshots.py [http://127.0.0.1:8000] [--skip-build]
截图保存到 docs/screenshots/。脚本会真实调用大模型完成一次示例文本的构建。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "screenshots"
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
BASE = ARGS[0] if ARGS else "http://127.0.0.1:8000"
# --skip-build：不重新构建，只对已有图谱的各页面重新截图
SKIP_BUILD = "--skip-build" in sys.argv


def shot(page: Page, name: str, wait: int = 600) -> None:
    page.wait_for_timeout(wait)
    page.screenshot(path=str(OUT / f"{name}.png"))
    print("saved", name)


def menu(page: Page, name: str) -> None:
    page.click(f".el-menu-item:has-text('{name}')")


def pick(page: Page, select: str, name: str) -> None:
    """在可远程检索的下拉框里输入名称并选中同名选项。"""
    page.click(f"{select} input")
    page.keyboard.type(name, delay=30)
    option = page.locator(".el-select-dropdown__item:visible", has_text=name).first
    option.wait_for(timeout=15000)
    option.click()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    password = os.environ["ADMIN_PASSWORD"]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5)
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)

        # 1 登录
        page.goto(f"{BASE}/login")
        shot(page, "01-login")
        page.fill("input[placeholder='用户名']", os.environ.get("ADMIN_USERNAME", "admin"))
        page.fill("input[placeholder='密码']", password)
        page.click("button:has-text('登 录')")
        page.wait_for_url("**/dashboard")

        if not SKIP_BUILD:
            # 2 构建：载入示例文本并提交，等待完成
            menu(page, "图谱构建")
            page.wait_for_selector("text=载入示例文本")
            page.click("text=载入示例文本")
            page.wait_for_function("document.querySelector('textarea').value.length > 100")
            shot(page, "02-build-input")
            page.click("button:has-text('开始构建')")
            page.wait_for_selector("text=实体抽取智能体", timeout=60000)
            shot(page, "03-build-running", wait=2500)
            page.wait_for_selector("text=构建结果", timeout=240000)
            shot(page, "04-build-done", wait=800)
            page.evaluate("document.querySelector('.el-main').scrollTo(0, 100000)")
            shot(page, "05-build-result")

            # 2b 增量构建：提交第二段文本，新实体与库中已有实体对齐，冲突的事实转人工复核
            page.evaluate("document.querySelector('.el-main').scrollTo(0, 0)")
            page.fill("input[placeholder^='可选']", "示例：百度（增量构建）")
            page.fill("textarea", (ROOT / "data" / "samples" / "demo_zh_2.txt").read_text(encoding="utf-8"))
            page.click("button:has-text('开始构建')")
            page.wait_for_selector("text=构建中…", timeout=10000)
            page.wait_for_selector("button:has-text('开始构建'):not(.is-loading)", timeout=240000)
            page.wait_for_selector("text=构建结果", timeout=240000)
            page.evaluate("document.querySelector('.el-main').scrollTo(0, 100000)")
            shot(page, "05b-build-incremental", wait=800)


        # 3 概览
        menu(page, "系统概览")
        page.wait_for_selector("canvas")
        shot(page, "06-dashboard", wait=1500)

        # 4 可视化：全图、点击节点看详情
        menu(page, "图谱可视化")
        page.wait_for_selector("text=个节点")
        shot(page, "07-graph", wait=2500)
        pick(page, ".focus-select", "北京大学")
        shot(page, "08-graph-entity", wait=1500)

        # 5 查询：实体检索、关系查询、路径、问答
        menu(page, "图谱查询")
        page.wait_for_selector("text=实体检索")
        page.fill("input[placeholder='实体名称或别名']", "李彦宏")
        page.click("button:has-text('检索')")
        page.wait_for_selector(".el-table__row:has-text('李彦宏')")
        page.click(".el-table__row:has-text('李彦宏')")
        shot(page, "09-query-entity", wait=2000)
        page.click("#tab-relation")
        shot(page, "10-query-relation", wait=800)
        page.click("#tab-path")
        pick(page, ".path-source", "李彦宏")
        pick(page, ".path-target", "蔡元培")
        page.click("button:has-text('查找最短路径')")
        shot(page, "11-query-path", wait=2000)
        page.click("#tab-qa")
        page.fill("input[placeholder^='用自然语言提问']", "屠呦呦毕业于哪所学校？她获得过什么奖？")
        page.click("button:has-text('提问')")
        page.wait_for_selector(".answer", timeout=60000)
        shot(page, "12-query-qa", wait=1500)

        # 6 管理、审核、Schema、任务、系统
        menu(page, "知识管理")
        page.wait_for_selector(".el-table__row")
        shot(page, "13-manage")
        menu(page, "审核中心")
        shot(page, "14-review", wait=1000)
        menu(page, "Schema 管理")
        page.wait_for_selector("text=关系类型")
        shot(page, "15-schemas")
        menu(page, "任务记录")
        page.wait_for_selector(".el-table__row")
        page.click(".el-table__row")
        page.wait_for_selector("text=智能体消息轨迹")
        shot(page, "16-task-detail")
        menu(page, "系统设置")
        page.wait_for_selector("text=运行配置")
        shot(page, "17-system")

        browser.close()
        if errors:
            print("页面错误：")
            for e in errors:
                print("  ", e[:300])
            sys.exit(1)
        print("全部完成，无页面错误")


if __name__ == "__main__":
    main()
