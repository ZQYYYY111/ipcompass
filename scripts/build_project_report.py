from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(r"E:\yf\ccfc")
OUT = ROOT / "output" / "IPCompass项目完整报告_2026-08-19.docx"

NAVY = "17365D"
BLUE = "2E74B5"
LIGHT_BLUE = "E8EEF5"
PALE_BLUE = "F4F6F9"
LIGHT_GRAY = "F2F4F7"
MID_GRAY = "687386"
GREEN = "E7F4EA"
GREEN_TEXT = "176B3A"
AMBER = "FFF4D6"
AMBER_TEXT = "7A5A00"
RED = "FDECEC"
RED_TEXT = "9B1C1C"
WHITE = "FFFFFF"
BLACK = "111111"


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, top=90, start=120, bottom=90, end=120) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for tag, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{tag}"))
        if node is None:
            node = OxmlElement(f"w:{tag}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_table_geometry(table, widths_dxa: list[int], indent_dxa: int = 120) -> None:
    total = sum(widths_dxa)
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    tbl_pr = table._tbl.tblPr
    tbl_w = tbl_pr.find(qn("w:tblW"))
    if tbl_w is None:
        tbl_w = OxmlElement("w:tblW")
        tbl_pr.append(tbl_w)
    tbl_w.set(qn("w:w"), str(total))
    tbl_w.set(qn("w:type"), "dxa")
    tbl_ind = tbl_pr.find(qn("w:tblInd"))
    if tbl_ind is None:
        tbl_ind = OxmlElement("w:tblInd")
        tbl_pr.append(tbl_ind)
    tbl_ind.set(qn("w:w"), str(indent_dxa))
    tbl_ind.set(qn("w:type"), "dxa")
    grid = table._tbl.tblGrid
    for child in list(grid):
        grid.remove(child)
    for width in widths_dxa:
        col = OxmlElement("w:gridCol")
        col.set(qn("w:w"), str(width))
        grid.append(col)
    for row in table.rows:
        for idx, cell in enumerate(row.cells):
            tc_pr = cell._tc.get_or_add_tcPr()
            tc_w = tc_pr.find(qn("w:tcW"))
            if tc_w is None:
                tc_w = OxmlElement("w:tcW")
                tc_pr.append(tc_w)
            tc_w.set(qn("w:w"), str(widths_dxa[idx]))
            tc_w.set(qn("w:type"), "dxa")
            cell.width = Inches(widths_dxa[idx] / 1440)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_margins(cell)


def set_row_repeat_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    header = tr_pr.find(qn("w:tblHeader"))
    if header is None:
        header = OxmlElement("w:tblHeader")
        tr_pr.append(header)
    header.set(qn("w:val"), "true")


def set_row_cant_split(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    cant_split = tr_pr.find(qn("w:cantSplit"))
    if cant_split is None:
        cant_split = OxmlElement("w:cantSplit")
        tr_pr.append(cant_split)
    cant_split.set(qn("w:val"), "true")


def set_run_font(run, name="Microsoft YaHei", size=None, color=None, bold=None, italic=None) -> None:
    run.font.name = name
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.rFonts
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("ascii", "hAnsi", "eastAsia"):
        rfonts.set(qn(f"w:{attr}"), name)
    if size is not None:
        run.font.size = Pt(size)
    if color is not None:
        run.font.color.rgb = RGBColor.from_string(color)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def add_page_field(paragraph, field: str) -> None:
    run = paragraph.add_run()
    fld_char = OxmlElement("w:fldChar")
    fld_char.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = field
    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for node in (fld_char, instr, sep, text, end):
        run._r.append(node)
    set_run_font(run, size=9, color=MID_GRAY)


def add_hyperlink(paragraph, text: str, url: str) -> None:
    part = paragraph.part
    rel_id = part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), rel_id)
    new_run = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), BLUE)
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    rfonts = OxmlElement("w:rFonts")
    rfonts.set(qn("w:ascii"), "Microsoft YaHei")
    rfonts.set(qn("w:hAnsi"), "Microsoft YaHei")
    rfonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    rpr.extend([rfonts, color, underline])
    new_run.append(rpr)
    text_node = OxmlElement("w:t")
    text_node.text = text
    new_run.append(text_node)
    hyperlink.append(new_run)
    paragraph._p.append(hyperlink)


def style_document(doc: Document) -> None:
    section = doc.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = Inches(0.85)
    section.bottom_margin = Inches(0.78)
    section.left_margin = Inches(0.9)
    section.right_margin = Inches(0.9)
    section.header_distance = Inches(0.42)
    section.footer_distance = Inches(0.42)

    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "Microsoft YaHei"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = RGBColor.from_string(BLACK)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.18

    for name, size, color, before, after in (
        ("Title", 28, NAVY, 0, 10),
        ("Subtitle", 13, MID_GRAY, 0, 12),
        ("Heading 1", 17, NAVY, 16, 8),
        ("Heading 2", 13.5, BLUE, 12, 6),
        ("Heading 3", 11.5, NAVY, 9, 4),
    ):
        style = styles[name]
        style.font.name = "Microsoft YaHei"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor.from_string(color)
        style.font.bold = name != "Subtitle"
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.keep_with_next = True

    for name in ("List Bullet", "List Number"):
        style = styles[name]
        style.font.name = "Microsoft YaHei"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
        style.font.size = Pt(10.5)
        style.paragraph_format.space_after = Pt(4)
        style.paragraph_format.line_spacing = 1.15


def add_header_footer(doc: Document) -> None:
    section = doc.sections[0]
    header = section.header
    p = header.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    r = p.add_run("IPCompass 项目完整报告  |  当前实现与论文符合性评估")
    set_run_font(r, size=8.5, color=MID_GRAY)

    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = p.add_run("第 ")
    set_run_font(r, size=9, color=MID_GRAY)
    add_page_field(p, "PAGE")
    r = p.add_run(" 页 / 共 ")
    set_run_font(r, size=9, color=MID_GRAY)
    add_page_field(p, "NUMPAGES")
    r = p.add_run(" 页")
    set_run_font(r, size=9, color=MID_GRAY)


def add_paragraph(doc: Document, text: str, *, bold_prefix: str | None = None, italic=False, color=None, align=None, after=6):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(after)
    if align is not None:
        p.alignment = align
    if bold_prefix and text.startswith(bold_prefix):
        r1 = p.add_run(bold_prefix)
        set_run_font(r1, bold=True, color=color)
        r2 = p.add_run(text[len(bold_prefix):])
        set_run_font(r2, italic=italic, color=color)
    else:
        r = p.add_run(text)
        set_run_font(r, italic=italic, color=color)
    return p


def add_bullet(doc: Document, text: str, level=0):
    p = doc.add_paragraph(style="List Bullet" if level == 0 else "List Bullet 2")
    r = p.add_run(text)
    set_run_font(r)
    return p


def add_number(doc: Document, text: str):
    p = doc.add_paragraph(style="List Number")
    r = p.add_run(text)
    set_run_font(r)
    return p


def add_callout(doc: Document, title: str, body: str, fill=PALE_BLUE, title_color=NAVY) -> None:
    table = doc.add_table(rows=1, cols=1)
    set_table_geometry(table, [9360])
    set_row_cant_split(table.rows[0])
    cell = table.cell(0, 0)
    set_cell_shading(cell, fill)
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(3)
    r = p.add_run(title)
    set_run_font(r, bold=True, color=title_color, size=11)
    p2 = cell.add_paragraph()
    p2.paragraph_format.space_after = Pt(0)
    r2 = p2.add_run(body)
    set_run_font(r2, size=10.2)
    doc.add_paragraph().paragraph_format.space_after = Pt(1)


def add_table(doc: Document, headers: list[str], rows: list[list[str]], widths: list[int], status_col: int | None = None):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    set_table_geometry(table, widths)
    hdr = table.rows[0]
    set_row_repeat_header(hdr)
    set_row_cant_split(hdr)
    for idx, text in enumerate(headers):
        set_cell_shading(hdr.cells[idx], NAVY)
        p = hdr.cells[idx].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(text)
        set_run_font(r, size=9.2, bold=True, color=WHITE)
    for row in rows:
        cells = table.add_row().cells
        set_row_cant_split(table.rows[-1])
        for idx, text in enumerate(row):
            if status_col is not None and idx == status_col:
                if text.startswith("已实现") or text.startswith("符合"):
                    set_cell_shading(cells[idx], GREEN)
                    color = GREEN_TEXT
                elif text.startswith("部分") or text.startswith("基本"):
                    set_cell_shading(cells[idx], AMBER)
                    color = AMBER_TEXT
                elif text.startswith("未实现") or text.startswith("不符合"):
                    set_cell_shading(cells[idx], RED)
                    color = RED_TEXT
                else:
                    color = BLACK
            else:
                if len(table.rows) % 2 == 0:
                    set_cell_shading(cells[idx], "FAFBFC")
                color = BLACK
            p = cells[idx].paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(text)
            set_run_font(r, size=8.8, color=color, bold=(status_col is not None and idx == status_col))
        set_table_geometry(table, widths)
    doc.add_paragraph().paragraph_format.space_after = Pt(1)
    return table


def page_break(doc: Document):
    doc.add_page_break()


def build() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = Document()
    style_document(doc)
    add_header_footer(doc)

    # Cover
    for _ in range(4):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("项目评估与交付报告")
    set_run_font(r, size=11, bold=True, color=BLUE)
    p.paragraph_format.space_after = Pt(16)
    p = doc.add_paragraph(style="Title")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("IPCompass")
    set_run_font(r, size=31, bold=True, color=NAVY)
    p = doc.add_paragraph(style="Subtitle")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("知识产权法律智能检索系统\n当前功能、技术实现与论文符合性分析")
    set_run_font(r, size=15, color=MID_GRAY)
    p.paragraph_format.space_after = Pt(36)

    cover = doc.add_table(rows=5, cols=2)
    cover.style = "Table Grid"
    set_table_geometry(cover, [2400, 6960])
    cover_rows = [
        ("报告版本", "V1.0"),
        ("评估基准日", "2026-08-19"),
        ("云端原型", "Dify Cloud - 专属智能客服（未发布草稿）"),
        ("本地原型", r"E:\yf\ccfc - FastAPI 可运行工程"),
        ("对照论文", "IPCompass: An Intelligent Service-Scheduling System for Intellectual Property Practice（2026-07-19 版本）"),
    ]
    for i, (k, v) in enumerate(cover_rows):
        set_cell_shading(cover.cell(i, 0), LIGHT_BLUE)
        p1 = cover.cell(i, 0).paragraphs[0]
        rr = p1.add_run(k)
        set_run_font(rr, bold=True, color=NAVY, size=9.5)
        p2 = cover.cell(i, 1).paragraphs[0]
        rr2 = p2.add_run(v)
        set_run_font(rr2, size=9.5)

    doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("报告性质：项目现状审计、论文符合性评估与后续建设路线")
    set_run_font(r, size=9.5, color=MID_GRAY, italic=True)

    page_break(doc)

    doc.add_heading("执行摘要", level=1)
    add_callout(
        doc,
        "核心结论",
        "当前成果已经实现论文最关键的可信 RAG 主链路，但尚未达到论文描述的完整三模块、多分支、可上传材料分析、企业持续监测和 60 题实证评测原型。最准确的定位是：Dify 云端可信法律检索 MVP + 本地三模块工程验证原型。",
        fill=LIGHT_BLUE,
    )
    add_paragraph(doc, "现在能实现什么：云端 Dify 可以对著作权、商标、专利、反不正当竞争及知识产权司法保护问题进行自然语言检索，结合私有官方知识库与 PKULaw 法规语义检索生成带来源、效力日期、不确定性和法律提示的结构化回答。")
    add_paragraph(doc, "与论文是否一致：核心技术路线一致，模型选择属于等价替代；但功能范围、Dify 工作流复杂度、分块/阈值参数、案例接口、持续监测和实验数据尚不一致。因此，论文中的“完整实现”和量化实验结论目前不能由现有系统充分证明。")
    add_paragraph(doc, "建议：若短期用于展示或答辩，应将项目表述为“已完成可信法律检索 MVP，并完成两条代表性端到端验证”；若要严格支持论文全文，应继续补齐三模块路由、文件分析、案例检索、来源验证、企业监测与完整评测数据。")

    add_table(
        doc,
        ["评估维度", "当前判断", "说明"],
        [
            ["核心 RAG 主链路", "已实现", "Dify 知识检索、PKULaw、Qwen 与 Answer 已连通"],
            ["模型与检索机制", "基本符合", "Embedding + Rerank 已实现，但模型与论文不同"],
            ["三模块产品能力", "部分实现", "本地有路由；Dify 未形成三条独立业务分支"],
            ["实时权威数据", "部分实现", "法规语义检索已接入；案例检索尚未接入"],
            ["实验与论文证据", "未实现", "未形成 60 题评测集、原始记录与 18 人用户测试"],
            ["对外可用状态", "未发布", "当前为已保存草稿，尚未对外发布"],
        ],
        [2100, 1800, 5460],
        status_col=1,
    )

    doc.add_heading("1. 项目背景与评估范围", level=1)
    doc.add_heading("1.1 项目背景", level=2)
    add_paragraph(doc, "IPCompass 面向知识产权法律服务场景，目标是通过检索增强生成（RAG）、权威法律数据库和受约束的大语言模型，降低通用模型在法律问答中出现虚构法条、过时法源和无依据结论的风险。论文将目标用户划分为律师及法律从业者、独立创作者和企业法务/知识产权管理人员，并设计 IP 智能检索、版权卫士和 IP 管家三个模块。")
    doc.add_heading("1.2 本次评估对象", level=2)
    add_bullet(doc, "Dify Cloud 云端工作流：当前已登录、已保存、未发布的“专属智能客服”应用。")
    add_bullet(doc, "Dify 官方知识库：2026-08-18 建立的 IPCompass 官方语料库及商标法效力索引。")
    add_bullet(doc, "PKULaw MCP：已授权的法规语义检索服务 search_article。")
    add_bullet(doc, r"本地工程：E:\yf\ccfc 下的 FastAPI、SQLite、私有入库、三模块路由与测试代码。")
    add_bullet(doc, "对照论文：15 页英文稿，重点审查第 3 章系统设计与架构、第 11-12 页原型评测和第 4-5 章讨论结论。")
    doc.add_heading("1.3 评估边界", level=2)
    add_paragraph(doc, "本报告区分“论文提出或声称的目标”“Dify 云端已经运行的能力”和“本地代码已经验证的能力”。未观察到原始数据、日志或可重复实验材料的内容，不视为已完成；设计图、论文描述和未来规划不视为运行证据。")

    doc.add_heading("2. 当前系统总体架构", level=1)
    add_paragraph(doc, "当前项目由两个互补但尚未完全打通的原型构成。Dify 云端承担真实模型、真实知识库和真实 PKULaw 法规检索；本地 FastAPI 工程承担论文式三模块路由、参数化检索、拒答与自动化测试。")
    add_table(
        doc,
        ["原型", "当前链路", "优势", "主要局限"],
        [
            ["Dify 云端", "开始 → 知识检索 → PKULaw 法规 search_article → Qwen → Answer", "真实外部模型、真实向量知识库、真实法规接口、可视化编排", "单分支；无文件分析、案例接口、监测和验证节点"],
            ["本地 FastAPI", "输入 → 关键词路由 → 召回20 → 重排5/阈值 → 证据生成 → 引证校验", "三模块、可测试、可入库、可拒答、SQLite 与 API 完整", "默认使用降级向量/重排；PKULaw 默认关闭；未接云端工作流"],
        ],
        [1500, 3000, 2400, 2460],
    )
    doc.add_heading("2.1 云端 Dify 五节点链路", level=2)
    add_table(
        doc,
        ["顺序", "节点", "作用", "当前状态"],
        [
            ["1", "开始", "接收用户自然语言问题", "已配置"],
            ["2", "知识检索", "检索 IPCompass 官方知识库并返回相关片段", "已绑定知识库"],
            ["3", "PKULaw search_article", "按用户问题实时检索法规结构化结果", "已授权、已运行"],
            ["4", "Qwen LLM", "综合本地上下文与 PKULaw JSON 生成结构化回答", "qwen-plus-latest(Qwen3)"],
            ["5", "Answer", "向用户展示最终回答和知识库引用", "已运行"],
        ],
        [900, 2200, 4200, 2060],
    )
    doc.add_heading("2.2 知识库与模型配置", level=2)
    add_table(
        doc,
        ["组件", "当前配置", "论文目标", "差异判断"],
        [
            ["生成模型", "qwen-plus-latest (Qwen3)", "Qwen 系列", "符合"],
            ["Embedding", "text-embedding-v4", "BGE-M3", "功能等价替代"],
            ["Rerank", "qwen3-rerank", "bge-reranker 系列", "功能等价替代"],
            ["分块", "最大 1024 字，重叠 50", "约 500-800 字，重叠 80-120", "Dify 参数不一致"],
            ["阈值", "Dify 未启用固定分数阈值", "0.45-0.50", "Dify 参数不一致"],
            ["本地原型", "500-800 / 80-120；召回20；阈值0.45；重排5", "论文实验参数", "结构与参数基本一致"],
        ],
        [1700, 2600, 2200, 2860],
        status_col=3,
    )

    doc.add_heading("3. 当前已经能够实现的功能", level=1)
    doc.add_heading("3.1 Dify 云端可运行功能", level=2)
    cloud_features = [
        "知识产权法律自然语言问答：覆盖著作权、商标、专利、反不正当竞争、司法解释、典型案例和执法/业务指引。",
        "私有官方知识库检索：对已收集的官方材料执行向量检索与 Rerank，并把命中材料作为回答上下文。",
        "PKULaw 法规实时补充：通过已授权 MCP 的 search_article 获取法规名称、效力状态、机关、日期和链接等结构化结果。",
        "版本与时效核验：系统提示词要求核对发文机关、效力状态、通过/公布日期、施行日期和有效截止日期。",
        "结构化法律回答：默认输出问题识别、适用规则、结合事实分析、风险与不确定性、建议下一步。",
        "来源归属：回答显示知识库引用；提示词要求关键法律结论附文件名称、机关、效力状态和官方链接。",
        "检索缺失保护：要求将未命中表述为“本次检索未命中”，不得推断官方不存在某版本。",
        "法律服务边界提示：固定声明系统仅用于法律信息检索与研究，不替代律师结合完整事实出具意见。",
    ]
    for item in cloud_features:
        add_bullet(doc, item)

    doc.add_heading("3.2 已验证的代表性场景", level=2)
    add_table(
        doc,
        ["测试问题", "验证结果", "结论"],
        [
            ["截至 2026-08-18，2026 年修订商标法是否施行？当前适用哪一版？", "正确区分：2019 修正版现行有效至 2026-12-31；2026 修订版已公布但 2027-01-01 才施行。", "通过关键标准"],
            ["著作权法如何规定信息网络传播权？", "识别《著作权法》第十条第（十二）项定义，并补充保护条例和来源。", "通过基础标准"],
        ],
        [3600, 4200, 1560],
    )
    add_callout(doc, "测试解释", "两条测试证明当前链路可以工作，但不能据此推出论文所报告的 P@5、引证准确率或无支持结论率。它们属于代表性冒烟测试，不是完整实证评测。", fill=AMBER, title_color=AMBER_TEXT)

    doc.add_heading("3.3 本地 FastAPI 原型可运行功能", level=2)
    local_features = [
        "三模块关键词路由：IP 智能检索、版权卫士、IP 管家；同时支持人工指定模块。",
        "PDF/TXT/Markdown 文件入库和结构化文本入库。",
        "约 500-800 字分块、80-120 字重叠；首轮召回 20 条、重排 5 条、默认阈值 0.45。",
        "回答独立返回证据链、来源链接、定位、分数、置信度和不确定性提示。",
        "没有证据达到阈值时拒绝形成确定性法律结论。",
        "可选 OpenAI-compatible 生成模型和授权法律数据库适配器。",
        "SQLite 持久化、健康检查、交互式 API 文档、Docker 配置和自动化测试。",
    ]
    for item in local_features:
        add_bullet(doc, item)
    add_paragraph(doc, "自动化测试结果：4 项测试全部通过，执行时间 0.27 秒。测试覆盖创作者路由及引证、企业续展路由、高阈值拒答和新入库文档可检索性。")

    doc.add_heading("4. 数据与知识库建设", level=1)
    add_paragraph(doc, "当前官方语料库以国家知识产权局、国家版权局和最高人民法院等官方来源为主。语料已合并为一个知识库文档，同时保留原始分主题文件和商标法效力专项索引。")
    add_table(
        doc,
        ["主题", "材料示例", "主要用途"],
        [
            ["著作权", "《中华人民共和国著作权法》（2020 修正）", "权利内容、侵权行为、合理使用与救济"],
            ["商标", "2019 修正版、2026 修订版及效力索引", "版本时效、商标侵权与注册使用"],
            ["专利", "《中华人民共和国专利法》（2020 修正）", "专利权、实施与侵权判断"],
            ["反不正当竞争", "现行法律文本", "商业标识、数据与竞争秩序问题"],
            ["司法解释", "最高人民法院知识产权司法解释汇编", "裁判适用与司法规则"],
            ["典型案例", "最高人民法院典型案例", "裁判思路与事实比对参考"],
            ["业务/执法指引", "知识产权审判执行与服务指引", "维权流程、实务步骤和风险提示"],
        ],
        [1700, 4100, 3560],
    )
    doc.add_heading("4.1 当前数据优势", level=2)
    add_bullet(doc, "来源以官方站点为主，降低二手转载、版本错误和来源不可核验风险。")
    add_bullet(doc, "增加商标法效力索引，将现行版本与已公布但尚未施行版本放在同一短文档中，改善版本类问题召回。")
    add_bullet(doc, "本地保留采集与合并脚本，具备重复执行和后续更新基础。")
    doc.add_heading("4.2 当前数据不足", level=2)
    add_bullet(doc, "总体语料规模仍小，不能代表全国全部知识产权法规、司法解释、指导案例和最新裁判文书。")
    add_bullet(doc, "Dify 合并文档中的元数据与正文可能分散在不同片段，尚未实现论文所述的逐法条、逐案例结构化元数据。")
    add_bullet(doc, "尚未接入 PKULaw 案例检索接口，因此实时案例覆盖不足。")
    add_bullet(doc, "没有自动更新、废止检测、版本替换与更新审计机制。")

    doc.add_heading("5. 可信性与风险控制", level=1)
    add_table(
        doc,
        ["控制点", "当前做法", "成熟度", "后续要求"],
        [
            ["检索优先", "先检索私有知识库和 PKULaw，再交给 Qwen 生成", "已实现", "保持双源检索，补案例接口"],
            ["法源时效", "提示词要求核验机关、状态和日期；增加商标法效力索引", "已实现", "扩展到全部法律版本"],
            ["来源引用", "知识库引用 + 结构化法源提示", "部分实现", "增加逐结论引用验证节点"],
            ["证据不足", "提示词禁止将未命中解释为不存在；本地代码支持阈值拒答", "部分实现", "Dify 开启阈值或增加证据门控"],
            ["人工复核", "回答包含非法律意见声明", "部分实现", "增加反馈、纠错和人工审核通道"],
            ["审计与监控", "Dify 有运行历史，本地有请求 ID 与耗时", "部分实现", "建立错误集、延迟、成本和命中率仪表盘"],
        ],
        [1800, 3300, 1500, 2760],
        status_col=2,
    )

    doc.add_heading("6. 与论文的逐项符合性评估", level=1)
    add_paragraph(doc, "符合性采用四级判断：符合（已观察到运行证据）、基本符合（目标一致但采用替代模型或实现方式）、部分实现（只在云端或本地原型存在，尚未形成论文描述的完整闭环）、未实现/未验证（没有运行证据或原始评测材料）。")
    compliance_rows = [
        ["Dify 低代码 RAG Agent", "Dify 已运行五节点主链路", "符合", "保留"],
        ["私有法律向量知识库", "已建立官方知识库并完成向量化", "符合", "扩充语料与元数据"],
        ["Qwen 系列生成模型", "qwen-plus-latest(Qwen3)", "符合", "固定模型版本与参数"],
        ["Embedding + Rerank 两阶段检索", "text-embedding-v4 + qwen3-rerank", "基本符合", "说明为功能等价替代"],
        ["BGE-M3 + bge-reranker 指定模型", "当前未采用", "未实现", "接入指定模型或修改论文"],
        ["500-800 / 80-120 分块", "本地符合；Dify 为 1024 / 50", "部分实现", "统一 Dify 参数或说明差异"],
        ["召回20、阈值0.45-0.50", "本地符合；Dify 未启用固定阈值", "部分实现", "增加 Dify 证据门控"],
        ["PKULaw 权威数据库", "Dify 法规 search_article 已接入", "部分实现", "补案例检索与全文工具"],
        ["三模块产品功能", "本地有三模块路由；Dify 单分支", "部分实现", "构建分类器与三条分支"],
        ["身份/意图识别与条件路由", "本地关键词路由；Dify 无分类器", "部分实现", "在 Dify 添加分类器/If-Else"],
        ["上传判决/投诉材料分析", "本地支持入库，不支持运行时案件要素报告", "未实现", "增加文件解析和字段抽取"],
        ["版权卫士风险报告", "可做一般著作权问答，未形成专用模板", "部分实现", "建立风险等级与维权流程模板"],
        ["IP 管家持续监测", "仅有本地一次性合规提示", "未实现", "增加资产台账、定时触发和提醒"],
        ["逐结论来源验证节点", "提示词约束存在，独立验证节点不存在", "部分实现", "增加 citation validator"],
        ["反馈优化闭环", "Dify 有运行历史，但无结构化纠错闭环", "未实现", "建设反馈数据集与回归测试"],
        ["60 道任务量化评测", "未取得题集、标准答案与原始结果", "未验证", "完整复现实验并保存记录"],
        ["18 人用户评测 4.31/5", "未取得问卷、样本与原始评分", "未验证", "重新组织真实用户测试"],
    ]
    add_table(doc, ["论文要求", "当前证据", "判断", "建议"], compliance_rows, [2300, 3300, 1500, 2260], status_col=2)

    doc.add_heading("6.1 总体结论", level=2)
    add_callout(
        doc,
        "符合性结论",
        "核心技术路线符合，功能闭环部分符合，论文量化实验结论尚未验证。当前系统可以支持“可信法律检索 MVP 已搭建并完成初步端到端验证”的结论，但不能直接支持“完整三模块系统已实现并通过 60 题和 18 人评测”的结论。",
        fill=GREEN,
        title_color=GREEN_TEXT,
    )

    doc.add_heading("7. 论文表述风险与修改建议", level=1)
    add_paragraph(doc, "论文目前多处使用“designs and implements”“prototype evaluation on 60 tasks shows”等完成时措辞。若没有对应的运行截图、DSL、测试集、评分表和原始日志，这些措辞存在可重复性和学术诚信风险。")
    add_table(
        doc,
        ["论文表述类型", "当前风险", "可接受的严谨表述"],
        [
            ["完整实现三模块", "Dify 云端只有单一检索链路", "已完成可信法律检索 MVP；三模块路由已在本地原型验证，云端多分支仍待集成。"],
            ["采用 BGE-M3 / bge-reranker", "当前云端使用通义模型，本地为降级实现", "当前以 text-embedding-v4 与 qwen3-rerank 实现同类两阶段检索；指定 BGE 模型为可替换方案。"],
            ["PKULaw 法规与案例双源", "当前只接入法规语义检索", "已完成 PKULaw 法规检索接入；案例检索接口仍待配置。"],
            ["60 题实验结果", "没有原始题集、标注、计算脚本和日志", "目前仅完成两条代表性端到端测试；完整评测数据待补齐。"],
            ["18 人用户评分", "没有问卷和原始评分证据", "用户研究/评分结果只有在保留招募、问卷和匿名原始数据后才能报告。"],
            ["企业持续监测", "当前没有定时任务与提醒渠道", "已完成一次性企业 IP 合规提示原型；持续监测属于下一阶段。"],
        ],
        [2200, 3000, 4160],
    )
    doc.add_heading("7.1 答辩中必须避免", level=2)
    forbidden = [
        "不要把“设计图上的节点”当成“当前 Dify 中已经运行的节点”。",
        "不要把模型的功能等价替代写成已经使用 BGE-M3 或 bge-reranker。",
        "不要把 PKULaw 法规 search_article 说成已接入全部案例和裁判文书接口。",
        "不要用两条冒烟测试证明总体准确率、引证准确率或幻觉率。",
        "不要宣称已完成企业商标/专利到期监测、竞争对手预警和持续通知。",
        "不要把本地三模块代码与 Dify 云端工作流描述成已完全打通。",
    ]
    for item in forbidden:
        add_bullet(doc, item)

    doc.add_heading("8. 完整建设路线", level=1)
    add_paragraph(doc, "建议分四个阶段推进，优先解决论文陈述与运行证据之间的最大差距。")
    add_table(
        doc,
        ["阶段", "目标", "关键任务", "验收证据"],
        [
            ["阶段一：Dify 多分支", "让云端结构与论文一致", "增加问题分类器；建立 IP 智能检索、版权卫士、IP 管家三条分支；分别配置输出模板", "工作流截图/DSL、每分支至少5条测试"],
            ["阶段二：文件与案例", "形成专业法律实务闭环", "增加文件上传解析、判决要素抽取、PKULaw 案例检索和全文获取", "判决分析报告、字段定位、案例来源链接"],
            ["阶段三：可信验证", "减少无依据结论", "启用检索阈值/证据门控；增加逐结论引用验证；建立错误集和人工纠错", "引用覆盖率、错误分类、回归测试日志"],
            ["阶段四：评测与监测", "支持论文量化结论与企业场景", "构建60题数据集；组织18人测试；建立资产台账、定时任务和提醒", "题集、标准答案、脚本、原始结果、匿名问卷、监测日志"],
        ],
        [1600, 2100, 3700, 1960],
    )
    doc.add_heading("8.1 论文优先补齐清单", level=2)
    for item in [
        "保存 Dify 当前工作流的 DSL 导出文件和版本截图。",
        "建立 60 题评测集：25 条法规/案例检索、20 条版权风险、15 条企业合规/监测，并保存人工标准答案。",
        "实现 P@5、Recall@20、引证准确率和无支持结论率的可重复计算脚本。",
        "保存每个实验配置的模型版本、分块参数、Top K、阈值、运行时间和原始输出。",
        "若保留 18 人用户评分，必须保存匿名招募说明、任务说明、评分问卷和原始记录。",
        "将论文图 2/图 3 替换为真实工作流截图，或明确标注为目标架构/概念设计。",
    ]:
        add_number(doc, item)

    page_break(doc)
    doc.add_heading("9. 运行、维护与合规建议", level=1)
    add_table(
        doc,
        ["风险", "可能影响", "建议控制"],
        [
            ["法律更新滞后", "引用废止或未来生效版本", "月度更新官方语料；维护 effective_from/effective_to；对版本冲突建立专项索引"],
            ["检索误召回", "语义相关但法律不适用", "增加法域、效力层级、行为时间和案由元数据过滤"],
            ["模型幻觉", "虚构条文、案号或链接", "独立引用验证；证据不足拒答；链接白名单与格式校验"],
            ["PKULaw 接口异常", "实时检索为空或超时", "重试、缓存、降级到本地知识库，并明确显示实时接口状态"],
            ["数据授权", "裁判文书/商业数据库使用合规风险", "仅导入有权使用的材料；保留来源、许可和访问控制记录"],
            ["用户隐私", "上传合同、判决或作品包含敏感信息", "上传前提示；最小化保存；脱敏；日志与语料分离；设置删除和保留期限"],
            ["免费额度", "模型或平台限额导致服务中断", "限制上下文长度；监测调用量；为演示保留本地降级路径"],
        ],
        [1800, 2800, 4760],
    )

    doc.add_heading("10. 最终结论", level=1)
    add_paragraph(doc, "从工程角度看，IPCompass 已经具备一个可演示、可继续扩展的可信法律检索基础：官方知识库、混合检索、Rerank、PKULaw 法规实时检索、Qwen 生成、来源与时效约束均已进入真实 Dify 运行链路；本地工程又验证了三模块路由、入库、阈值拒答和自动化测试。")
    add_paragraph(doc, "从论文符合性角度看，当前属于“核心架构成立、产品功能部分完成、实验结论尚未复现”。如果论文的目标是提交设计与初步原型，当前成果具有较强支撑；如果论文声称完整三模块产品已经实现，并报告具体 60 题和 18 人实验数据，则现有证据不足，必须补实现或修改论文措辞。")
    add_callout(
        doc,
        "推荐对外定位",
        "IPCompass 是一个面向中国知识产权法律信息检索的可信 RAG 原型。当前版本已完成官方语料、法规实时检索、两阶段检索和证据约束生成的端到端链路；三模块专业服务、文件分析、案例实时检索、企业持续监测和规模化评测正在下一阶段完善。",
        fill=LIGHT_BLUE,
    )

    doc.add_heading("附录 A：关键文件与系统入口", level=1)
    add_table(
        doc,
        ["项目项", "位置"],
        [
            ["Dify 工作流", "https://cloud.dify.ai/app/183823ff-14af-494f-b4b8-238a9d3c5f28/workflow"],
            ["官方知识库合集", r"E:\yf\ccfc\corpus\ipcompass-official\IPCompass官方知识库_2026-08-18.md"],
            ["商标法效力索引", r"E:\yf\ccfc\corpus\ipcompass-official\IPCompass_商标法效力索引_2026-08-18.md"],
            ["官方语料采集脚本", r"E:\yf\ccfc\scripts\collect_official_corpus.py"],
            ["本地原型说明", r"E:\yf\ccfc\README.md"],
            ["本地自动化测试", r"E:\yf\ccfc\tests\test_pipeline.py"],
            ["对照论文", r"C:\Users\12875\xwechat_files\wxid_rpd953vebs2o21_dd64\msg\file\2026-08\IPCompass论文7.19_副本.pdf"],
        ],
        [2300, 7060],
    )

    doc.add_heading("附录 B：官方语料主要来源", level=1)
    sources = [
        ("国家版权局 - 中华人民共和国著作权法", "https://www.ncac.gov.cn/xxfb/flfg/flfg_532/202103/t20210309_50530.html"),
        ("国家知识产权局 - 中华人民共和国商标法（2019）", "https://www.cnipa.gov.cn/art/2019/7/30/art_95_28179.html"),
        ("国家知识产权局 - 中华人民共和国商标法（2026 修订）", "https://www.cnipa.gov.cn/art/2026/6/26/art_95_206942.html"),
        ("国家知识产权局 - 中华人民共和国专利法", "https://www.cnipa.gov.cn/art/2020/11/23/art_524_171347.html"),
        ("最高人民法院 - 知识产权司法解释", "https://www.court.gov.cn/xinshidai/xiangqing/282641.html"),
        ("最高人民法院 - 知识产权典型案例", "https://www.court.gov.cn/zixun/xiangqing/298141.html"),
        ("最高人民法院 - 知识产权审判执行工作指引", "https://www.court.gov.cn/zixun/xiangqing/278241.html"),
    ]
    for label, url in sources:
        p = doc.add_paragraph(style="List Bullet")
        r = p.add_run(label + "：")
        set_run_font(r, bold=True)
        add_hyperlink(p, url, url)

    # Ensure paragraph fonts and widow/orphan behavior remain consistent.
    for paragraph in doc.paragraphs:
        paragraph.paragraph_format.widow_control = True
        for run in paragraph.runs:
            if run.font.name is None:
                set_run_font(run)

    doc.save(OUT)
    print(OUT)


if __name__ == "__main__":
    build()
