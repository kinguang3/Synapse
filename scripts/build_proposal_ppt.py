"""Generate Synapse course opening-report PPT (16:9)."""

from __future__ import annotations

import contextlib
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt

# Palette
NAVY = RGBColor(0x0B, 0x2B, 0x3A)
NAVY_DEEP = RGBColor(0x07, 0x1C, 0x28)
TEAL = RGBColor(0x0A, 0xB8, 0x87)
TEAL_DARK = RGBColor(0x08, 0x8A, 0x66)
GOLD = RGBColor(0xE8, 0xB8, 0x4A)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
OFFWHITE = RGBColor(0xF4, 0xF7, 0xF8)
INK = RGBColor(0x1A, 0x2A, 0x32)
MUTED = RGBColor(0x5A, 0x6B, 0x73)
CARD = RGBColor(0xFF, 0xFF, 0xFF)
LINE = RGBColor(0xD5, 0xE0, 0xE4)
SOFT_TEAL = RGBColor(0xE6, 0xF7, 0xF2)

W, H = Inches(13.333), Inches(7.5)
ACCENT_BAR_WIDTH = Inches(0.12)
ACCENT_BAR_HEIGHT = Inches(0.42)
FONT = "微软雅黑"


def set_run_font(run, *, size=18, bold=False, color=INK, font=FONT, italic=False):
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    ea = rPr.find(qn("a:ea"))
    if ea is None:
        ea = OxmlElement("a:ea")
        rPr.append(ea)
    ea.set("typeface", font)


def set_hyperlink(run, url):
    run.hyperlink.address = url
    rPr = run._r.get_or_add_rPr()
    u = rPr.find(qn("a:u"))
    if u is None:
        u = OxmlElement("a:u")
        rPr.append(u)
    u.set("val", "sng")


def add_link_line(slide, left, t, w, h, label, url, *, size=14, color=TEAL):
    box = slide.shapes.add_textbox(left, t, w, h)
    tf = box.text_frame
    tf.word_wrap = False
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT
    label_run = p.add_run()
    label_run.text = label
    set_run_font(label_run, size=size, bold=True, color=color)
    link_run = p.add_run()
    link_run.text = url
    set_run_font(link_run, size=size, color=WHITE if color == TEAL else color)
    set_hyperlink(link_run, url if url.startswith("http") else "https://" + url)
    return box


def add_textbox(slide, left, t, w, h, text, *, size=18, bold=False, color=INK, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, italic=False):
    box = slide.shapes.add_textbox(left, t, w, h)
    tf = box.text_frame
    tf.word_wrap = True
    tf.auto_size = None
    with contextlib.suppress(Exception):
        tf._txBody.bodyPr.set("anchor", {MSO_ANCHOR.TOP: "t", MSO_ANCHOR.MIDDLE: "ctr", MSO_ANCHOR.BOTTOM: "b"}[anchor])
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    set_run_font(run, size=size, bold=bold, color=color, italic=italic)
    return box


def add_para(tf, text, *, size=16, bold=False, color=INK, space_before=6, space_after=4, align=PP_ALIGN.LEFT):
    p = tf.add_paragraph()
    p.alignment = align
    p.space_before = Pt(space_before)
    p.space_after = Pt(space_after)
    run = p.add_run()
    run.text = text
    set_run_font(run, size=size, bold=bold, color=color)
    return p


def fill_shape(shape, color):
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()


def card(slide, left, t, w, h, *, fill=CARD, line=None, radius=None):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, t, w, h)
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line
        shp.line.width = Pt(1)
    if radius is not None:
        with contextlib.suppress(Exception):
            shp.adjustments[0] = radius
    return shp


def accent_bar(
    slide,
    left,
    t,
    w=ACCENT_BAR_WIDTH,
    h=ACCENT_BAR_HEIGHT,
    color=TEAL,
):
    shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, t, w, h)
    fill_shape(shp, color)
    return shp


def footer(slide, page, total=14):
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, Inches(7.22), W, Inches(0.28))
    fill_shape(bar, NAVY)
    add_textbox(slide, Inches(0.4), Inches(7.22), Inches(8), Inches(0.28),
                "软件工程大作业开题汇报  ·  Synapse 本地知识图谱", size=11, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
    add_textbox(slide, Inches(10.6), Inches(7.22), Inches(2.3), Inches(0.28),
                f"{page} / {total}", size=11, color=WHITE, align=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.MIDDLE)


def header(slide, kicker, title, subtitle=None):
    top = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, Inches(0.08))
    fill_shape(top, TEAL)
    accent_bar(slide, Inches(0.45), Inches(0.32))
    add_textbox(slide, Inches(0.7), Inches(0.22), Inches(12), Inches(0.28),
                kicker, size=12, bold=True, color=TEAL)
    add_textbox(slide, Inches(0.45), Inches(0.48), Inches(12.4), Inches(0.48),
                title, size=28, bold=True, color=NAVY)
    if subtitle:
        add_textbox(slide, Inches(0.45), Inches(0.96), Inches(12.4), Inches(0.32),
                    subtitle, size=14, color=MUTED)


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def new_content(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, H)
    fill_shape(bg, OFFWHITE)
    return slide


def cover(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, H)
    fill_shape(bg, NAVY_DEEP)
    # left accent panel
    panel = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.22), H)
    fill_shape(panel, TEAL)
    # decorative circle
    c = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(10.6), Inches(-1.2), Inches(4.2), Inches(4.2))
    c.fill.solid()
    c.fill.fore_color.rgb = RGBColor(0x0E, 0x38, 0x4C)
    c.line.fill.background()
    c2 = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(11.4), Inches(5.4), Inches(3.2), Inches(3.2))
    c2.fill.solid()
    c2.fill.fore_color.rgb = RGBColor(0x0E, 0x38, 0x4C)
    c2.line.fill.background()

    add_textbox(slide, Inches(0.8), Inches(1.15), Inches(11), Inches(0.35),
                "软件工程  ·  大作业开题汇报", size=16, bold=True, color=TEAL)
    add_textbox(slide, Inches(0.8), Inches(1.6), Inches(11.5), Inches(1.1),
                "Synapse：面向 AI 编程助手的\n本地代码知识图谱与项目记忆", size=36, bold=True, color=WHITE)
    add_textbox(slide, Inches(0.8), Inches(2.85), Inches(11.5), Inches(0.4),
                "Your Agents. One Memory.  ·  本地优先 · MCP / CLI / GUI 同一套 Core",
                size=16, color=RGBColor(0xB7, 0xC9, 0xD0))

    # meta cards
    items = [
        ("课程", "软件工程大作业"),
        ("汇报时长", "5–10 分钟 / 组"),
        ("依据模板", "需求分析 → 设计 → 编码 → 测试 → 验收"),
        ("技术定位", "本地优先 · 开源 · SQLite"),
    ]
    for i, (k, v) in enumerate(items):
        x = Inches(0.8 + i * 3.05)
        card(slide, x, Inches(3.7), Inches(2.9), Inches(1.15), fill=RGBColor(0x0E, 0x38, 0x4C), radius=0.08)
        add_textbox(slide, x + Inches(0.16), Inches(3.78), Inches(2.6), Inches(0.32), k, size=12, color=TEAL)
        add_textbox(slide, x + Inches(0.16), Inches(4.1), Inches(2.6), Inches(0.6), v, size=13, bold=True, color=WHITE)

    add_textbox(slide, Inches(0.8), Inches(5.2), Inches(11.5), Inches(1.4),
                "项目组长：________________    学号：________________\n"
                "成    员：________________________________________________\n"
                "专    业：软件工程          班级：__________          指导教师：________________",
                size=15, color=RGBColor(0xD0, 0xDC, 0xE2))
    add_link_line(slide, Inches(0.8), Inches(6.55), Inches(12), Inches(0.32),
                  "项目仓库    ", "https://github.com/kinguang3/Synapse", size=14, color=TEAL)
    add_link_line(slide, Inches(0.8), Inches(6.9), Inches(12), Inches(0.32),
                  "介绍网站    ", "https://synapse-mcp.cc.cd/", size=14, color=TEAL)
    notes(slide, "开场 20 秒：说明这是软件工程大作业开题，项目是 Synapse——Your Agents. One Memory。仓库 github.com/kinguang3/Synapse，介绍站 synapse-mcp.cc.cd。强调本地优先。请同学们填好组员信息。")


def toc(prs):
    slide = new_content(prs)
    header(slide, "CONTENTS", "汇报提纲", "对齐课程模板：范围 → 总体要求 → 开发过程 → 里程碑")
    items = [
        ("01", "选题背景与问题", "为什么需要本地知识层"),
        ("02", "范围与目标", "做什么、不做什么"),
        ("03", "总体功能需求", "对应模板 2.1"),
        ("04", "用户与外部接口", "CLI / MCP / GUI / 侧边栏"),
        ("05", "开发平台与约束", "对应模板 2.2"),
        ("06", "概要架构与数据", "对应概要/数据库设计"),
        ("07", "实施过程与里程碑", "对应模板 2.3"),
        ("08", "风险、交付与下一步", "验收清单与计划"),
    ]
    for i, (num, title, sub) in enumerate(items):
        col, row = i % 2, i // 2
        x = Inches(0.5 + col * 6.4)
        y = Inches(1.5 + row * 1.3)
        card(slide, x, y, Inches(6.1), Inches(1.12), line=LINE, radius=0.08)
        add_textbox(slide, x + Inches(0.2), y + Inches(0.22), Inches(1.0), Inches(0.7),
                    num, size=26, bold=True, color=TEAL, anchor=MSO_ANCHOR.MIDDLE)
        add_textbox(slide, x + Inches(1.3), y + Inches(0.18), Inches(4.5), Inches(0.45),
                    title, size=18, bold=True, color=NAVY)
        add_textbox(slide, x + Inches(1.3), y + Inches(0.6), Inches(4.5), Inches(0.35),
                    sub, size=13, color=MUTED)
    footer(slide, 2)
    notes(slide, "15 秒带过提纲：今天按课程模板走，先讲范围和需求，再讲架构与实施计划，最后说风险和交付。")


def background(prs):
    slide = new_content(prs)
    header(slide, "01  选题背景", "问题从哪里来", "AI 编码助手缺一层「属于项目自己的、可持久的本地知识」")
    pains = [
        ("重复读仓", "每次对话都从零翻文件，结构、约定和历史决策无法沉淀。"),
        ("上下文易丢", "提示词窗口有限，重要模块、近期改动和决策记不住。"),
        ("云知识不放心", "代码与记忆若上云，存在隐私、离线和归属问题。"),
        ("接口不统一", "CLI、MCP、GUI 若各写一套逻辑，质量和一致性难保证。"),
    ]
    for i, (t, d) in enumerate(pains):
        x = Inches(0.45 + i * 3.2)
        card(slide, x, Inches(1.5), Inches(3.05), Inches(2.55), line=LINE, radius=0.08)
        bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, Inches(1.5), Inches(3.05), Inches(0.08))
        fill_shape(bar, TEAL)
        add_textbox(slide, x + Inches(0.18), Inches(1.75), Inches(2.7), Inches(0.45), t, size=18, bold=True, color=NAVY)
        add_textbox(slide, x + Inches(0.18), Inches(2.25), Inches(2.7), Inches(1.5), d, size=14, color=MUTED)

    card(slide, Inches(0.45), Inches(4.25), Inches(12.4), Inches(2.55), fill=NAVY, radius=0.06)
    add_textbox(slide, Inches(0.7), Inches(4.45), Inches(12), Inches(0.4),
                "选题定位（对应模板「产品范围」）", size=16, bold=True, color=TEAL)
    add_textbox(slide, Inches(0.7), Inches(4.95), Inches(12), Inches(1.55),
                "Synapse 做一个本地优先的知识服务：把代码图谱、项目上下文和显式记忆写入本机 SQLite，\n"
                "通过 MCP / CLI 给 AI Agent 调用，通过 GUI 与编辑器侧边栏给人查看。\n"
                "一句话：不是再做一个 IDE，而是给现有 AI 编程助手补上「项目记忆与结构理解」。",
                size=16, color=WHITE)
    footer(slide, 3)
    notes(slide, "约 50 秒。先讲四个痛点，再落到定位：本地 SQLite + 同一套 Core，服务人和 Agent。强调不是做 IDE。")


def scope(prs):
    slide = new_content(prs)
    header(slide, "02  范围", "做什么 / 不做什么", "模板要求范围清晰、可验证、可追踪")
    # in
    card(slide, Inches(0.45), Inches(1.5), Inches(6.15), Inches(5.35), line=LINE, radius=0.08)
    add_textbox(slide, Inches(0.7), Inches(1.65), Inches(5.7), Inches(0.4), "范围内（In Scope）", size=18, bold=True, color=TEAL_DARK)
    ins = [
        "注册并索引本地项目，增量扫描与崩溃恢复",
        "Python AST / Markdown 结构化解析，其它文本文件级节点",
        "FTS5 词法检索 + 图扩展打分（hybrid，非向量）",
        "显式记忆：写入、召回摘要、按 ID 读全文",
        "按 token 预算构建项目上下文",
        "MCP stdio、CLI、本机 GUI、编辑器侧边栏共用 Core",
        "按课程模板产出需求/设计/测试/验收文档",
    ]
    box = slide.shapes.add_textbox(Inches(0.7), Inches(2.15), Inches(5.7), Inches(4.4))
    tf = box.text_frame
    tf.word_wrap = True
    tf.paragraphs[0].clear()
    for i, line in enumerate(ins):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(8)
        run = p.add_run()
        run.text = "▸  " + line
        set_run_font(run, size=15, color=INK)

    card(slide, Inches(6.8), Inches(1.5), Inches(6.1), Inches(5.35), line=LINE, radius=0.08)
    add_textbox(slide, Inches(7.05), Inches(1.65), Inches(5.7), Inches(0.4), "范围外（Out of Scope / 本期不做）", size=18, bold=True, color=RGBColor(0xC0, 0x56, 0x3A))
    outs = [
        "云端账号、远程向量库、在线大模型调用",
        "真正的 Embedding 语义检索（预留演化）",
        "文件监听与后台自动重建",
        "GUI 内编辑/删除记忆与版本历史",
        "Python/Markdown 以外语言的深度符号解析",
        "跨项目全局搜索、非本机 HTTP 服务",
        "替代编辑器或替代 Git",
    ]
    box = slide.shapes.add_textbox(Inches(7.05), Inches(2.15), Inches(5.6), Inches(4.4))
    tf = box.text_frame
    tf.word_wrap = True
    tf.paragraphs[0].clear()
    for i, line in enumerate(outs):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(8)
        run = p.add_run()
        run.text = "▸  " + line
        set_run_font(run, size=15, color=INK)
    footer(slide, 4)
    notes(slide, "约 50 秒。老师最关心范围。强调可验证：每条范围内功能都能用 CLI/MCP/测试用例验收。范围外写清楚，避免被问「为什么没有向量检索」。")


def requirements(prs):
    slide = new_content(prs)
    header(slide, "03  总体功能要求（模板 2.1）", "功能需求一览", "每条需求可对应测试用例，避免把设计写进需求")
    reqs = [
        ("F1 项目管理", "注册、列出、查看索引状态；项目以规范化根路径隔离。"),
        ("F2 索引与图谱", "扫描、增量变更、解析节点与关系、崩溃后可恢复。"),
        ("F3 检索", "关键词 / hybrid 搜索代码、文档、记忆；支持路径与类型过滤。"),
        ("F4 图探索", "按节点查看关系、按深度扩展图谱。"),
        ("F5 上下文", "按预算拼统计、技术栈、重要模块、决策与近期变更。"),
        ("F6 记忆", "remember / recall / memory_get；项目隔离，幂等写入。"),
        ("F7 Agent 接口", "MCP 九工具 + CLI JSON；错误码稳定可解析。"),
        ("F8 人机界面", "本机 GUI 与侧边栏只读工作台，可触发一次索引。"),
    ]
    for i, (t, d) in enumerate(reqs):
        col, row = i % 4, i // 4
        x = Inches(0.4 + col * 3.2)
        y = Inches(1.5 + row * 2.6)
        card(slide, x, y, Inches(3.05), Inches(2.4), line=LINE, radius=0.08)
        badge = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x + Inches(0.16), y + Inches(0.2), Inches(2.7), Inches(0.42))
        fill_shape(badge, SOFT_TEAL)
        add_textbox(slide, x + Inches(0.16), y + Inches(0.2), Inches(2.7), Inches(0.42),
                    t, size=14, bold=True, color=TEAL_DARK, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        add_textbox(slide, x + Inches(0.18), y + Inches(0.78), Inches(2.7), Inches(1.4), d, size=13, color=INK)
    footer(slide, 5)
    notes(slide, "约 70 秒。按 F1–F8 过一遍，点到即可。强调需求描述结果不是手段：例如「能按项目召回记忆」，不在需求里写 SQL。")


def users_interfaces(prs):
    slide = new_content(prs)
    header(slide, "04  用户类与外部接口（附录 A §2–3）", "谁用、从哪进", "人看 GUI，Agent 走 MCP/CLI，数据只有一份")
    users = [
        ("AI 编码 Agent", "主用户。通过 MCP 搜代码、取上下文、写/读记忆。", TEAL),
        ("开发者本人", "用 CLI 注册索引、用 GUI/侧边栏核对图谱与记忆。", NAVY),
        ("课程评审方", "按文档与演示验收功能、过程与测试证据。", GOLD),
    ]
    for i, (t, d, c) in enumerate(users):
        y = Inches(1.45 + i * 0.95)
        card(slide, Inches(0.45), y, Inches(5.9), Inches(0.85), line=LINE, radius=0.08)
        bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.45), y, Inches(0.1), Inches(0.85))
        fill_shape(bar, c)
        add_textbox(slide, Inches(0.75), y + Inches(0.08), Inches(5.4), Inches(0.32), t, size=16, bold=True, color=NAVY)
        add_textbox(slide, Inches(0.75), y + Inches(0.4), Inches(5.4), Inches(0.38), d, size=13, color=MUTED)

    # flow
    card(slide, Inches(6.55), Inches(1.45), Inches(6.35), Inches(2.85), fill=NAVY, radius=0.06)
    add_textbox(slide, Inches(6.75), Inches(1.58), Inches(6), Inches(0.35), "接口分层（同一 Application）", size=15, bold=True, color=TEAL)
    add_textbox(slide, Inches(6.75), Inches(2.0), Inches(6), Inches(2.05),
                "MCP Client  ──stdio JSON-RPC──►  MCP Server\n"
                "synapse CLI  ────────────────►  Tools\n"
                "浏览器 / 侧边栏  ─HTTP 127.0.0.1─►  GUI API\n"
                "                         ▼\n"
                "              build_application()  →  SQLite",
                size=14, color=WHITE)

    card(slide, Inches(6.55), Inches(4.45), Inches(6.35), Inches(2.35), line=LINE, radius=0.08)
    add_textbox(slide, Inches(6.75), Inches(4.58), Inches(6), Inches(0.35), "接口约束（设计限制）", size=15, bold=True, color=NAVY)
    add_textbox(slide, Inches(6.75), Inches(5.0), Inches(6), Inches(1.6),
                "• MCP 仅本地 stdio，不监听端口\n"
                "• GUI 仅 127.0.0.1 + Bearer Token + Host/Origin\n"
                "• 项目级工具必须显式传项目，禁止全局搜索\n"
                "• 侧边栏 Webview 不持有令牌，由扩展宿主代发",
                size=13, color=INK)
    footer(slide, 6)
    notes(slide, "约 50 秒。三类用户 + 三个入口汇入同一 Core。安全点：本机、项目隔离、token 不进 Webview。")


def platform(prs):
    slide = new_content(prs)
    header(slide, "05  开发平台要求（模板 2.2）", "技术选型与实现约束", "B/S 用于本机 GUI；核心仍是本地进程 + SQLite")
    rows = [
        ("语言与运行时", "Python 3.11+（uv / hatchling）；侧边栏为无构建 JavaScript"),
        ("存储", "单库 SQLite + WAL + FTS5；无独立向量库"),
        ("解析", "tree-sitter Python、markdown-it-py、PlainText 文件节点"),
        ("Agent 协议", "MCP 2.3 stdio；CLI 用 Typer + JSON"),
        ("GUI", "FastAPI + 静态 SPA，端口默认 8765"),
        ("编辑器", "VS Code 兼容扩展（活动栏 Webview）"),
        ("质量门禁", "pytest / ruff / mypy；前端 Node 单测"),
        ("部署形态", "PyPI synapse-knowledge；Windows 一键安装 runtime"),
    ]
    for i, (k, v) in enumerate(rows):
        col, row = i % 2, i // 2
        x = Inches(0.45 + col * 6.45)
        y = Inches(1.45 + row * 1.25)
        card(slide, x, y, Inches(6.25), Inches(1.12), line=LINE, radius=0.08)
        add_textbox(slide, x + Inches(0.22), y + Inches(0.14), Inches(5.8), Inches(0.35), k, size=15, bold=True, color=TEAL_DARK)
        add_textbox(slide, x + Inches(0.22), y + Inches(0.52), Inches(5.8), Inches(0.45), v, size=14, color=INK)
    footer(slide, 7)
    notes(slide, "约 40 秒。对应模板「建议面向对象、可用 B/S」。我们：领域模型面向对象分层；GUI 是本机 B/S，不是公网系统。")


def architecture(prs):
    slide = new_content(prs)
    header(slide, "06  概要设计预览（模板 3.2）", "分层架构", "CLI / MCP / GUI 复用同一套 Core，适配层不做业务")
    layers = [
        ("集成层", "integrations/cli  ·  mcp  ·  gui  ·  hosts 侧边栏", NAVY),
        ("工具层", "ProjectTools  ·  SearchTools  ·  MemoryTools", TEAL_DARK),
        ("领域服务", "ingestion  ·  retrieval  ·  context  ·  knowledge", TEAL),
        ("领域与端口", "domain 模型/评分  ·  ParserPort  ·  无 I/O", RGBColor(0x3D, 0x7A, 0x8C)),
        ("基础设施", "SQLite repositories  ·  FileLock  ·  parsers", RGBColor(0x0B, 0x2B, 0x3A)),
    ]
    for i, (t, d, c) in enumerate(layers):
        y = Inches(1.45 + i * 0.95)
        shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.5), y, Inches(8.2), Inches(0.85))
        fill_shape(shp, c)
        add_textbox(slide, Inches(0.75), y, Inches(2.2), Inches(0.85), t, size=16, bold=True, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
        add_textbox(slide, Inches(2.95), y, Inches(5.5), Inches(0.85), d, size=15, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)

    card(slide, Inches(8.95), Inches(1.45), Inches(3.9), Inches(5.35), fill=WHITE, line=LINE, radius=0.08)
    add_textbox(slide, Inches(9.15), Inches(1.6), Inches(3.5), Inches(0.4), "分层约束", size=16, bold=True, color=NAVY)
    add_textbox(slide, Inches(9.15), Inches(2.1), Inches(3.5), Inches(4.4),
                "• domain 不访问 I/O\n\n"
                "• bootstrap 是组合根\n\n"
                "• CLI 不写 SQL、不解析文件\n\n"
                "• MCP/GUI 只做协议、校验、错误映射\n\n"
                "• 同一项目索引用 FileLock 串行\n\n"
                "• MCP/GUI 的 Core 调用进单线程 worker",
                size=14, color=INK)
    footer(slide, 8)
    notes(slide, "约 60 秒。这是概要设计核心图。老师若问「为什么这样分」：为了三个入口行为一致，需求变更只改 Core。")


def data_flow(prs):
    slide = new_content(prs)
    header(slide, "06  核心处理流程", "索引 · 检索 · 记忆", "对应概要设计中的基本处理流程")
    cols = [
        ("索引 index", TEAL, [
            "解析项目并获取 FileLock",
            "恢复 interrupted 运行",
            "扫描 + 变更检测",
            "线程池解析文件",
            "单文件事务写入节点/边",
            "解析引用，结束 index_run",
        ]),
        ("检索 search", NAVY, [
            "FTS5 词法候选",
            "可选图扩展",
            "词法+图+时效+重要性评分",
            "SearchTools 整形输出",
            "FTS 失败则 degraded 提示",
            "不暴露假 semantic 模式",
        ]),
        ("记忆 memory", RGBColor(0xC0, 0x7A, 0x2A), [
            "remember 写入 memory/note",
            "recall 只返回摘要/片段",
            "memory_get 按 ID 取全文",
            "列表过滤+分页在 SQL 完成",
            "tags 与 metadata 双存",
            "项目所有权强制校验",
        ]),
    ]
    for i, (title, color, items) in enumerate(cols):
        x = Inches(0.4 + i * 4.3)
        card(slide, x, Inches(1.45), Inches(4.1), Inches(5.4), line=LINE, radius=0.08)
        head = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, Inches(1.45), Inches(4.1), Inches(0.58))
        fill_shape(head, color)
        add_textbox(slide, x, Inches(1.45), Inches(4.1), Inches(0.58), title, size=18, bold=True, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        box = slide.shapes.add_textbox(x + Inches(0.22), Inches(2.2), Inches(3.7), Inches(4.4))
        tf = box.text_frame
        tf.word_wrap = True
        tf.paragraphs[0].clear()
        for j, line in enumerate(items):
            p = tf.paragraphs[0] if j == 0 else tf.add_paragraph()
            p.space_after = Pt(12)
            run = p.add_run()
            run.text = f"{j+1}.  {line}"
            set_run_font(run, size=15, color=INK)
    footer(slide, 9)
    notes(slide, "约 70 秒。三个流程各讲两句：索引保证崩溃可恢复；检索是 FTS 不是向量；记忆读写分离避免载荷膨胀。")


def data_model(prs):
    slide = new_content(prs)
    header(slide, "06  数据库设计预览（附录 D）", "单库多项目，用 project_id 隔离", "稳定 ID：重复索引不产生重复节点")
    tables = [
        ("projects", "项目注册：id / slug / root_path"),
        ("sources", "文件来源：uri、hash、mtime、parser"),
        ("nodes", "图谱节点：file/class/function/memory…"),
        ("node_fts", "FTS5 外部内容表，触发器同步"),
        ("relations", "图边，三元组唯一约束"),
        ("unresolved_refs", "尚未解析的导入/引用"),
        ("tasks", "index_file 任务队列"),
        ("index_runs", "一次索引的审计与恢复"),
    ]
    for i, (n, d) in enumerate(tables):
        col, row = i % 4, i // 4
        x = Inches(0.4 + col * 3.2)
        y = Inches(1.5 + row * 1.7)
        card(slide, x, y, Inches(3.05), Inches(1.52), line=LINE, radius=0.08)
        add_textbox(slide, x + Inches(0.18), y + Inches(0.18), Inches(2.7), Inches(0.4), n, size=16, bold=True, color=TEAL_DARK)
        add_textbox(slide, x + Inches(0.18), y + Inches(0.62), Inches(2.7), Inches(0.7), d, size=13, color=INK)

    card(slide, Inches(0.4), Inches(5.05), Inches(12.5), Inches(1.75), fill=SOFT_TEAL, radius=0.06)
    add_textbox(slide, Inches(0.65), Inches(5.2), Inches(12), Inches(1.4),
                "关键设计：节点 ID 由稳定键生成，关系 (from, to, type) 唯一；apply_file() 在同一事务写 Source、删旧节点、写新节点。\n"
                "崩溃恢复：running → interrupted，queued/running 任务 → canceled，下次扫描按 Source 状态重入队，幂等。",
                size=15, color=NAVY)
    footer(slide, 10)
    notes(slide, "约 40 秒。点名 8 张表和稳定 ID。若被问为什么不用 Postgres：课程与产品都强调本地单机、零运维。")


def milestones(prs):
    slide = new_content(prs)
    header(slide, "07  实施过程与里程碑（模板 2.3）", "按软件工程阶段把关", "变更需书面记录；阶段产物可评审")
    stages = [
        ("M1", "需求分析", "调研痛点、划范围、写 SRS\n评审：需求是否完整可验证", "周 1–2"),
        ("M2", "概要+数据库", "分层架构、接口、SQLite 模型\n评审：与需求可追踪", "周 3–4"),
        ("M3", "详细设计\n与编码", "模块算法、编码规范、单元测试\n代码评审同步进行", "周 5–8"),
        ("M4", "测试与\n预验收", "集成/系统测试、试运行\n对照需求出测试报告", "周 9–10"),
        ("M5", "正式验收", "文档齐套、一致性检查\n演示 MCP/CLI/GUI 主路径", "周 11–12"),
    ]
    for i, (m, title, desc, week) in enumerate(stages):
        x = Inches(0.35 + i * 2.58)
        card(slide, x, Inches(1.7), Inches(2.45), Inches(4.95), line=LINE, radius=0.08)
        circle = slide.shapes.add_shape(MSO_SHAPE.OVAL, x + Inches(0.75), Inches(1.9), Inches(0.95), Inches(0.95))
        fill_shape(circle, TEAL if i < 4 else NAVY)
        add_textbox(slide, x + Inches(0.75), Inches(1.9), Inches(0.95), Inches(0.95),
                    m, size=14, bold=True, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        add_textbox(slide, x + Inches(0.1), Inches(2.95), Inches(2.25), Inches(0.85),
                    title, size=16, bold=True, color=NAVY, align=PP_ALIGN.CENTER)
        add_textbox(slide, x + Inches(0.12), Inches(3.85), Inches(2.2), Inches(1.7),
                    desc, size=12, color=MUTED, align=PP_ALIGN.CENTER)
        add_textbox(slide, x + Inches(0.1), Inches(5.7), Inches(2.25), Inches(0.55),
                    week, size=13, bold=True, color=TEAL_DARK, align=PP_ALIGN.CENTER)
    # timeline bar
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.7), Inches(1.52), Inches(11.9), Inches(0.08))
    fill_shape(bar, TEAL)
    footer(slide, 11)
    notes(slide, "约 50 秒。对齐模板四阶段审查：需求（可结合原型）、概要+库、预验收、正式验收。我们拆成 5 个里程碑便于排期。时间可按课表改。")


def risks_deliverables(prs):
    slide = new_content(prs)
    header(slide, "08  风险、假设与交付", "可控制的变更与可验收的产物", "对应模板变更单、交付清单、验收内容")
    card(slide, Inches(0.4), Inches(1.45), Inches(6.3), Inches(5.35), line=LINE, radius=0.08)
    add_textbox(slide, Inches(0.6), Inches(1.6), Inches(5.9), Inches(0.4), "主要风险与对策", size=18, bold=True, color=NAVY)
    add_textbox(slide, Inches(0.6), Inches(2.1), Inches(5.9), Inches(4.4),
                "R1  解析覆盖不足（仅 Python/MD 深解析）\n"
                "    对策：范围写明；其它后缀文件级节点；文档列出限制。\n\n"
                "R2  检索被误解为「语义搜索」\n"
                "    对策：对外只暴露 keyword/hybrid；测试锁定契约。\n\n"
                "R3  索引中断导致半成品数据\n"
                "    对策：单文件事务 + 项目锁 + interrupted 恢复。\n\n"
                "R4  需求蔓延（多语言、向量、云同步）\n"
                "    对策：变更单审批；本期明确 Out of Scope。\n\n"
                "R5  MCP/GUI 并发写库\n"
                "    对策：单线程 worker + WAL + 项目 FileLock。",
                size=14, color=INK)

    card(slide, Inches(6.9), Inches(1.45), Inches(6.0), Inches(5.35), fill=NAVY, radius=0.06)
    add_textbox(slide, Inches(7.1), Inches(1.6), Inches(5.6), Inches(0.4), "计划交付（对齐模板 3.6 / 3.7）", size=16, bold=True, color=TEAL)
    add_textbox(slide, Inches(7.1), Inches(2.15), Inches(5.6), Inches(4.4),
                "文档\n"
                "  需求规格  ·  概要设计  ·  详细设计\n"
                "  数据库设计  ·  测试计划/报告  ·  用户手册\n"
                "  开题 PPT  ·  项目总结\n\n"
                "软件\n"
                "  可运行 CLI / MCP / 本机 GUI\n"
                "  源码与测试  ·  安装说明\n\n"
                "验收演示\n"
                "  注册索引 → 搜索/图 → 记忆读写 → 上下文",
                size=14, color=WHITE)
    footer(slide, 12)
    notes(slide, "约 50 秒。风险各一句对策。交付按模板清单缩到课程可完成的集合。验收演示四步是课堂最容易看懂的主路径。")


def next_steps(prs):
    slide = new_content(prs)
    header(slide, "下一步", "开题之后立刻做的事", "先把需求钉死，再用现有原型支撑评审")
    steps = [
        ("1", "完善 SRS", "把 F1–F8 写成可测试条目，补非功能：可靠性、安全、可维护。"),
        ("2", "冻结范围", "与指导教师确认 Out of Scope，建立变更单。"),
        ("3", "对照模板补文档", "按附录 A–E 骨架填 Synapse 实际设计。"),
        ("4", "准备需求评审原型", "演示：register --index、search、remember/recall、GUI 图谱。"),
        ("5", "测试计划初稿", "为核心流程各准备可重复用例，作为后续编码门禁。"),
    ]
    for i, (n, t, d) in enumerate(steps):
        y = Inches(1.45 + i * 0.95)
        circle = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(0.5), y + Inches(0.12), Inches(0.62), Inches(0.62))
        fill_shape(circle, TEAL)
        add_textbox(slide, Inches(0.5), y + Inches(0.12), Inches(0.62), Inches(0.62),
                    n, size=18, bold=True, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        card(slide, Inches(1.35), y, Inches(11.5), Inches(0.85), line=LINE, radius=0.08)
        add_textbox(slide, Inches(1.55), y + Inches(0.08), Inches(11.1), Inches(0.32), t, size=16, bold=True, color=NAVY)
        add_textbox(slide, Inches(1.55), y + Inches(0.42), Inches(11.1), Inches(0.35), d, size=14, color=MUTED)
    footer(slide, 13)
    notes(slide, "约 30 秒。告诉老师：仓库里已有可运行实现，开题后重点是按工程过程补齐文档、测试与评审，而不是从零写代码。")


def ending(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, H)
    fill_shape(bg, NAVY_DEEP)
    panel = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.22), H)
    fill_shape(panel, TEAL)
    add_textbox(slide, Inches(0.9), Inches(2.0), Inches(11.5), Inches(0.4),
                "谢谢聆听  ·  请批评指正", size=18, bold=True, color=TEAL)
    add_textbox(slide, Inches(0.9), Inches(2.45), Inches(11.5), Inches(0.7),
                "Synapse — Your Agents. One Memory.", size=32, bold=True, color=WHITE)
    add_textbox(slide, Inches(0.9), Inches(3.25), Inches(11.5), Inches(0.45),
                "本地知识，服务 AI 编程助手", size=18, color=RGBColor(0xC5, 0xD5, 0xDC))
    add_link_line(slide, Inches(0.9), Inches(4.05), Inches(11.5), Inches(0.38),
                  "项目仓库    ", "https://github.com/kinguang3/Synapse", size=16, color=TEAL)
    add_link_line(slide, Inches(0.9), Inches(4.48), Inches(11.5), Inches(0.38),
                  "介绍网站    ", "https://synapse-mcp.cc.cd/", size=16, color=TEAL)
    add_textbox(slide, Inches(0.9), Inches(5.15), Inches(11.5), Inches(0.9),
                "讨论建议：范围是否合适？验收演示是否充分？\n里程碑时间是否按课表调整？",
                size=16, color=RGBColor(0xC5, 0xD5, 0xDC))
    add_textbox(slide, Inches(0.9), Inches(6.2), Inches(11.5), Inches(0.7),
                "参考：课程《软件需求分析报告》模板（范围 / 总体要求 / 需求·设计·编码·测试·验收）",
                size=14, color=RGBColor(0x8A, 0xA3, 0xAD))
    notes(slide, "收尾 20 秒。把问题抛给老师：范围、演示、排期。可指向仓库和介绍网站。不要再展开技术细节。")


def main():
    prs = Presentation()
    prs.slide_width = W
    prs.slide_height = H
    cover(prs)
    toc(prs)
    background(prs)
    scope(prs)
    requirements(prs)
    users_interfaces(prs)
    platform(prs)
    architecture(prs)
    data_flow(prs)
    data_model(prs)
    milestones(prs)
    risks_deliverables(prs)
    next_steps(prs)
    ending(prs)

    out_dir = Path(__file__).resolve().parents[1] / "docs"
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / "Synapse开题汇报.pptx"
    prs.save(dest)
    print(dest)
    print("slides", len(prs.slides))


if __name__ == "__main__":
    main()
