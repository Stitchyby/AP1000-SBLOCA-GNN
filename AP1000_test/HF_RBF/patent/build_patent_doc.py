from __future__ import annotations

from pathlib import Path
from datetime import date

from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor


ROOT = Path(r"D:\TRANSFORM_Codex\TRANSFORM")
OUT_DIR = ROOT / "AP1000_test" / "HF_RBF" / "patent"
OUT_DOCX = OUT_DIR / "基于物理参考模型代理化的Modelica临界泄放组件_发明专利初稿.docx"
GENERIC_FLOW = OUT_DIR / "通用专利技术流程图.png"

SOURCE_DIR = Path(r"D:\各种文件夹\AP1000建模相关文件夹\对照照片")
HF_FLOW = SOURCE_DIR / "HF代码还原流程图.png"
CFT_COMPARE = (
    ROOT
    / "AP1000_test"
    / "HF_validation"
    / "CFT24_uniform_calibration"
    / "CFT24实测_HF_RBF_RELAP对比.png"
)
SYSTEM_FLOW = SOURCE_DIR / "HF_RBF破口流量.png"
SYSTEM_DIAG = SOURCE_DIR / "HF_RBF破口流量其他关键值.png"


INK = RGBColor(26, 45, 68)
BLUE = RGBColor(31, 78, 121)
MUTED = RGBColor(90, 100, 112)
LIGHT_FILL = "EAF0F6"
NOTE_FILL = "F5F7FA"
GOLD_FILL = "FFF5D6"
RED_FILL = "FCE8E6"


def font_path() -> str:
    candidates = [
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        r"C:\Windows\Fonts\simsun.ttc",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return candidate
    raise FileNotFoundError("未找到可用于流程图的中文字体。")


def make_generic_flowchart() -> None:
    width, height = 1800, 2580
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    fp = font_path()
    title_font = ImageFont.truetype(fp, 54)
    section_font = ImageFont.truetype(fp, 40)
    box_font = ImageFont.truetype(fp, 31)
    small_font = ImageFont.truetype(fp, 27)

    def center_text(box, text, font, fill=(25, 25, 25), spacing=9):
        x0, y0, x1, y1 = box
        lines = text.split("\n")
        heights = []
        widths = []
        for line in lines:
            bb = draw.textbbox((0, 0), line, font=font)
            widths.append(bb[2] - bb[0])
            heights.append(bb[3] - bb[1])
        total_h = sum(heights) + spacing * (len(lines) - 1)
        y = y0 + (y1 - y0 - total_h) / 2
        for line, w, h in zip(lines, widths, heights):
            draw.text((x0 + (x1 - x0 - w) / 2, y), line, font=font, fill=fill)
            y += h + spacing

    def box(y, text, fill=(246, 249, 252), outline=(38, 63, 89), h=132):
        x0, x1 = 255, 1545
        rect = (x0, y, x1, y + h)
        draw.rounded_rectangle(rect, radius=18, fill=fill, outline=outline, width=4)
        center_text(rect, text, box_font)
        return rect

    def arrow(y0, y1, x=900):
        draw.line((x, y0, x, y1 - 18), fill=(30, 30, 30), width=5)
        draw.polygon([(x, y1), (x - 15, y1 - 25), (x + 15, y1 - 25)], fill=(30, 30, 30))

    draw.text((900, 52), "物理参考模型代理化的Modelica临界泄放组件构建与运行流程",
              font=title_font, fill=(20, 35, 55), anchor="ma")

    draw.rounded_rectangle((95, 150, 1705, 1395), radius=25, outline=(78, 112, 145), width=5)
    draw.text((145, 180), "离线阶段：高保真物理计算与代理模型训练",
              font=section_font, fill=(31, 78, 121))
    y = 260
    offline = [
        "确定输入状态空间、下游边界及几何参数",
        "执行含热物性查询、压力路径积分和临界压力搜索的物理参考求解",
        "形成覆盖单相、两相、阻塞与非阻塞状态的参考数据库",
        "训练基础RBF，提取压力—焓空间的全局映射",
        "训练残差RBF，并确定基于最近中心距离的可信度门控参数",
        "导出标准化参数、中心、权重、核宽度和物理边界为Modelica常量",
    ]
    last = None
    for text in offline:
        rect = box(y, text)
        if last is not None:
            arrow(last[3], rect[1])
        last = rect
        y += 178

    draw.rounded_rectangle((95, 1460, 1705, 2490), radius=25, outline=(91, 124, 75), width=5)
    draw.text((145, 1490), "在线阶段：固定规模代数预测与守恒耦合",
              font=section_font, fill=(54, 100, 52))
    y = 1570
    online = [
        "由标准流体端口读取局部压力、流入比焓；读取背压、开度及几何参数",
        "基础RBF预测临界压力、临界截面干度和理想质量通量",
        "根据输入到残差中心的距离计算可信度，并连续门控残差校正",
        "施加压力、干度、质量通量及实际出口压力的物理约束",
        "计算质量流量和焓流，并反馈至核电一回路模型的质量与能量守恒方程",
    ]
    last = None
    for i, text in enumerate(online):
        rect = box(y, text, fill=(247, 251, 245), outline=(68, 110, 65), h=138)
        if last is not None:
            arrow(last[3], rect[1])
        last = rect
        y += 174

    note = (250, 2395, 1550, 2465)
    draw.rounded_rectangle(note, radius=14, fill=(255, 250, 231), outline=(140, 110, 30), width=3)
    center_text(note, "在线阶段不执行压力路径积分、候选压力扫描或临界压力迭代搜索", small_font)
    image.save(GENERIC_FLOW, dpi=(220, 220))


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, top=90, start=120, bottom=90, end=120) -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for key, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{key}"))
        if node is None:
            node = OxmlElement(f"w:{key}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_table_geometry(table, widths_dxa: list[int], indent_dxa=120) -> None:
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
        for cell, width in zip(row.cells, widths_dxa):
            tc_pr = cell._tc.get_or_add_tcPr()
            tc_w = tc_pr.find(qn("w:tcW"))
            if tc_w is None:
                tc_w = OxmlElement("w:tcW")
                tc_pr.append(tc_w)
            tc_w.set(qn("w:w"), str(width))
            tc_w.set(qn("w:type"), "dxa")
            set_cell_margins(cell)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def set_run_font(run, ascii_name="Calibri", east_asia="宋体", size=11,
                 bold=None, italic=None, color=None) -> None:
    run.font.name = ascii_name
    run._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), ascii_name)
    run._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), ascii_name)
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), east_asia)
    run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color is not None:
        run.font.color.rgb = color


def apply_style(style, ascii_name, east_asia, size, color, before, after, line=1.0,
                bold=False) -> None:
    style.font.name = ascii_name
    style._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), ascii_name)
    style._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), ascii_name)
    style._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), east_asia)
    style.font.size = Pt(size)
    style.font.bold = bold
    style.font.color.rgb = color
    pf = style.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = line


def setup_document(doc: Document) -> None:
    section = doc.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = Inches(0.85)
    section.bottom_margin = Inches(0.8)
    section.left_margin = Inches(0.9)
    section.right_margin = Inches(0.9)
    section.header_distance = Inches(0.4)
    section.footer_distance = Inches(0.4)

    styles = doc.styles
    apply_style(styles["Normal"], "Calibri", "宋体", 11, RGBColor(0, 0, 0), 0, 8, 1.28)
    styles["Normal"].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    apply_style(styles["Heading 1"], "Calibri", "黑体", 16, BLUE, 18, 10, 1.1, True)
    apply_style(styles["Heading 2"], "Calibri", "黑体", 13, BLUE, 12, 6, 1.1, True)
    apply_style(styles["Heading 3"], "Calibri", "黑体", 12, INK, 8, 4, 1.1, True)
    apply_style(styles["Caption"], "Calibri", "宋体", 9.5, MUTED, 4, 10, 1.05)
    styles["Caption"].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER

    formula = styles.add_style("Formula", 1)
    apply_style(formula, "Cambria Math", "Cambria Math", 11, RGBColor(0, 0, 0), 3, 7, 1.0)
    formula.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER

    claim = styles.add_style("Claim", 1)
    apply_style(claim, "Calibri", "宋体", 11, RGBColor(0, 0, 0), 0, 9, 1.35)
    claim.paragraph_format.first_line_indent = Cm(0.74)
    claim.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    note = styles.add_style("Note", 1)
    apply_style(note, "Calibri", "宋体", 10, MUTED, 0, 5, 1.2)

    for section in doc.sections:
        header = section.header
        p = header.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r = p.add_run("发明专利申请文件初稿 · 技术交底增强版")
        set_run_font(r, size=9, color=MUTED)

        footer = section.footer
        p = footer.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run("第 ")
        set_run_font(r, size=9, color=MUTED)
        fld = OxmlElement("w:fldSimple")
        fld.set(qn("w:instr"), "PAGE")
        p._p.append(fld)
        r = p.add_run(" 页")
        set_run_font(r, size=9, color=MUTED)


def add_body(doc, text: str, bold_prefix: str | None = None):
    p = doc.add_paragraph()
    if bold_prefix and text.startswith(bold_prefix):
        r = p.add_run(bold_prefix)
        set_run_font(r, bold=True)
        r = p.add_run(text[len(bold_prefix):])
        set_run_font(r)
    else:
        r = p.add_run(text)
        set_run_font(r)
    return p


def add_formula(doc, text: str):
    p = doc.add_paragraph(style="Formula")
    r = p.add_run(text)
    set_run_font(r, ascii_name="Cambria Math", east_asia="Cambria Math", size=11)
    return p


def add_note_box(doc, title: str, text: str, fill=NOTE_FILL):
    table = doc.add_table(rows=1, cols=1)
    set_table_geometry(table, [9360])
    cell = table.cell(0, 0)
    set_cell_shading(cell, fill)
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(3)
    r = p.add_run(title)
    set_run_font(r, east_asia="黑体", bold=True, color=INK)
    p = cell.add_paragraph()
    p.paragraph_format.space_after = Pt(0)
    r = p.add_run(text)
    set_run_font(r, size=10.5)
    doc.add_paragraph().paragraph_format.space_after = Pt(1)


def add_table(doc, headers, rows, widths, caption=None):
    if caption:
        p = doc.add_paragraph(style="Caption")
        r = p.add_run(caption)
        set_run_font(r, size=9.5, color=MUTED)
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    set_table_geometry(table, widths)
    tr_pr = table.rows[0]._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)
    for i, header in enumerate(headers):
        cell = table.rows[0].cells[i]
        set_cell_shading(cell, LIGHT_FILL)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(str(header))
        set_run_font(r, east_asia="黑体", size=9.5, bold=True, color=INK)
    for row in rows:
        cells = table.add_row().cells
        for i, value in enumerate(row):
            p = cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if i == 0 else WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run(str(value))
            set_run_font(r, size=9.2)
    set_table_geometry(table, widths)
    doc.add_paragraph().paragraph_format.space_after = Pt(1)
    return table


def add_figure(doc, path: Path, caption: str, width_in: float, note: str | None = None):
    if not path.exists():
        add_note_box(doc, "待补图：", f"{caption}。预期文件：{path}", RED_FILL)
        return
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    picture_run = p.add_run()
    picture_run.add_picture(str(path), width=Inches(width_in))
    drawing = picture_run._r.find(qn("w:drawing"))
    if drawing is not None:
        doc_pr = drawing.find(".//" + qn("wp:docPr"))
        if doc_pr is not None:
            doc_pr.set("descr", caption)
            doc_pr.set("title", caption)
    cp = doc.add_paragraph(style="Caption")
    cp.paragraph_format.keep_with_next = bool(note)
    r = cp.add_run(caption)
    set_run_font(r, size=9.5, color=MUTED)
    if note:
        np = doc.add_paragraph(style="Note")
        np.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = np.add_run(note)
        set_run_font(r, size=8.7, color=MUTED)


def page_break(doc):
    p = doc.add_paragraph()
    p.add_run().add_break(WD_BREAK.PAGE)


def build_docx() -> None:
    make_generic_flowchart()
    doc = Document()
    setup_document(doc)

    # 封面
    for _ in range(4):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("发明专利申请文件初稿")
    set_run_font(r, east_asia="黑体", size=18, bold=True, color=BLUE)
    p.paragraph_format.space_after = Pt(20)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("一种基于物理参考模型代理化的\n低计算负担Modelica临界泄放组件、构建方法及核电一回路仿真系统")
    set_run_font(r, east_asia="黑体", size=25, bold=True, color=INK)
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.space_after = Pt(28)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("技术交底增强版 · 供发明人和专利代理师审阅")
    set_run_font(r, size=12, color=MUTED)
    for _ in range(5):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(f"版本日期：{date.today().isoformat()}")
    set_run_font(r, size=11, color=MUTED)
    add_note_box(
        doc,
        "使用说明",
        "本稿已经将应用对象泛化为核电一回路及类似高温高压流体网络，未以特定堆型或特定破口尺寸限定保护范围。文中验证数据按“校准、独立测试、实现检查、系统接入”分别标注，不能相互替代。正式申请前应由专利代理师复核权利要求的支持性、清楚性和保护层级。",
        GOLD_FILL,
    )
    page_break(doc)

    # 发明名称与摘要
    doc.add_heading("发明名称", level=1)
    add_body(doc, "一种基于物理参考模型代理化的低计算负担Modelica临界泄放组件、构建方法及核电一回路仿真系统")

    doc.add_heading("摘要", level=1)
    abstract = (
        "本发明公开一种基于物理参考模型代理化的Modelica临界泄放组件及构建方法。离线采用含热物性查询、压力路径积分和临界压力搜索的参考模型生成多相态数据，训练基础径向基模型和残差径向基模型，并依据输入到残差中心的距离形成可信度门控。训练参数被转换为Modelica常量；在线仅执行固定规模代数预测、残差校正和物理约束，输出临界压力、临界截面干度和理想质量通量，再依据开度、流量系数及泄放面积计算质量流量并耦合焓流。该方案避免在连续时间系统求解过程中重复执行积分与极值搜索，可用于核电一回路及其他高温高压流体网络的瞬态泄放仿真。"
    )
    add_body(doc, abstract)
    add_body(doc, "摘要附图：图2。")

    doc.add_heading("核心创新概括", level=1)
    add_note_box(
        doc,
        "核心不是“用RBF拟合流量”，",
        "而是将含热物性调用、压力路径积分和临界压力搜索的复杂物理参考求解从在线连续时间方程评价中迁移至离线阶段，再通过“基础RBF＋可信度门控残差RBF＋物理边界＋标准流体端口”形成可直接参与质量与能量守恒的纯Modelica组件。",
        LIGHT_FILL,
    )
    page_break(doc)

    # 权利要求书
    doc.add_heading("权利要求书", level=1)
    claims = [
        "1. 一种低计算负担Modelica临界泄放组件的构建方法，其特征在于，包括：获取泄放位置的上游压力、上游比焓和下游压力；利用包含热物性查询、沿压力路径的数值积分以及临界压力搜索的物理参考模型，离线生成临界压力、临界截面干度和理想质量通量参考数据；对输入和输出进行变换及标准化并训练基础径向基函数模型；根据所述参考数据与基础径向基函数模型输出的差值训练残差径向基函数模型；根据当前输入状态与残差径向基中心之间的距离确定可信度系数；利用所述可信度系数连续调节残差校正量，获得临界压力、临界截面干度和理想质量通量的快速预测结果；将训练得到的标准化参数、径向基中心、权重和可信度参数转换为Modelica常量及预测函数；将所述预测函数封装为包括流体端口、开度输入和几何参数接口的Modelica临界泄放组件；其中，所述组件在线运行时不执行所述沿压力路径的数值积分和临界压力搜索。",
        "2. 根据权利要求1所述的方法，其特征在于，所述物理参考模型针对多个候选喉部压力，依据上游状态构造等熵压力路径，计算平衡干度与非平衡干度、流体比容及压力路径积分，并根据候选质量通量的极值确定理论临界压力。",
        "3. 根据权利要求1所述的方法，其特征在于，所述基础径向基函数模型的输入至少包括上游压力的对数变换量和上游比焓的尺度化量；输出至少包括临界压力与上游压力之比的对数、临界截面干度和理想质量通量的对数。",
        "4. 根据权利要求1所述的方法，其特征在于，所述基础径向基函数模型包括高斯径向基项和多项式趋势项，所述残差径向基函数模型采用局部高斯径向基项，以使基础径向基函数模型描述全局映射、残差径向基函数模型描述局部系统偏差。",
        "5. 根据权利要求1所述的方法，其特征在于，所述可信度系数依据当前标准化输入与最近残差径向基中心之间的距离确定，并在输入远离参考数据库覆盖区域时连续衰减，使残差校正量减小。",
        "6. 根据权利要求1所述的方法，其特征在于，对所述快速预测结果施加以下至少一项物理约束：临界压力大于零且小于上游压力；临界截面干度位于零至一之间；理想质量通量大于零；实际出口压力不低于下游压力。",
        "7. 一种用于核电一回路瞬态仿真的Modelica临界泄放组件，其特征在于，包括：可重声明流体介质；用于读取局部压力和流入比焓的标准流体端口；破口或泄放通道开度输入；存储基础径向基函数模型及残差径向基函数模型参数的数据模块；可信度门控模块；物理约束模块；质量流量计算模块；以及将质量流量和对应焓流耦合到外部流体网络质量与能量守恒方程的端口方程模块；其中，所述组件在线计算采用固化参数执行代数预测，不进行压力路径积分和临界压力迭代搜索。",
        "8. 根据权利要求7所述的组件，其特征在于，质量流量根据开度、流量系数、有效泄放面积和理想质量通量的乘积确定，且所述有效泄放面积能够独立于代理模型进行参数化设置。",
        "9. 根据权利要求7所述的组件，其特征在于，所述组件还输出临界压力、临界截面干度、理想质量通量、可信度、阻塞状态、输入限幅状态和实际出口压力中的至少一种诊断量。",
        "10. 一种核电一回路Modelica瞬态仿真系统，其特征在于，包括反应堆冷却剂流体网络、事故控制模块及权利要求7至9任一项所述的Modelica临界泄放组件；所述组件的流体端口连接于所述流体网络中的泄放节点，开度输入连接于事故控制模块，并根据泄放节点的局部热力状态实时计算质量流量及焓流，使所述泄放过程参与系统压力、冷却剂装量和安全系统响应的闭环瞬态计算。",
        "11. 一种计算机可读存储介质，其上存储有用于生成权利要求7至9任一项所述Modelica临界泄放组件的数据文件和预测函数，所述数据文件至少包括输入标准化参数、径向基中心、径向基权重、核宽度、门控宽度、校正增益和输入有效范围。",
    ]
    for claim_text in claims:
        p = doc.add_paragraph(style="Claim")
        r = p.add_run(claim_text)
        set_run_font(r)
    page_break(doc)

    # 说明书
    doc.add_heading("说明书", level=1)
    doc.add_heading("1. 技术领域", level=1)
    add_body(
        doc,
        "本发明涉及核动力系统热工水力瞬态仿真、临界泄放建模、物理模型代理化和Modelica组件化建模领域，具体涉及一种将含热物性查询、压力路径数值积分和临界压力搜索的物理参考模型转化为可信度门控双层径向基代理，并封装为可与核电一回路流体网络直接连接的低计算负担Modelica临界泄放组件的方法、组件及仿真系统。",
    )

    doc.add_heading("2. 背景技术", level=1)
    add_body(
        doc,
        "核电一回路或其他高温高压流体网络发生管道破损、阀门异常开启或受控泄放时，流体可能经历过冷液体加速、非平衡闪蒸、汽液两相膨胀和蒸汽泄放。泄放质量流量会直接改变系统压力、冷却剂装量和安全系统动作时序，因此泄放模型既需要反映临界流和非平衡相变特征，又需要适合长时间、大规模连续时间系统仿真。",
    )
    add_body(
        doc,
        "物理参考临界流模型通常需要对水和水蒸气物性进行多次查询，对若干候选喉部压力构造压力路径，对比容沿压力路径实施数值积分，并通过粗扫描和局部极值搜索确定临界压力。该类模型适合离线分析和高质量参考数据生成，但Modelica求解器在初始化、非线性迭代、步长试算、步长拒绝和事件附近会反复评价组件方程；若每次评价均执行嵌套物性、积分和搜索，计算成本会随求解器内部迭代重复累积。",
    )
    add_body(
        doc,
        "另一方面，单纯采用阀门孔口公式虽然连接方便，但难以显式提供临界压力、临界截面干度和理想质量通量。普通单层代理模型虽能降低运算量，却可能在相态过渡区产生局部系统误差，并在数据库覆盖范围之外出现不稳定外推。因此，需要一种既保留物理参考映射、又限制在线计算规模和外推风险的组件化方案。",
    )

    doc.add_heading("3. 本发明解决的技术问题", level=1)
    issues = [
        ("在线重复计算负担", "避免在大型连续时间模型每次方程评价中反复执行热物性路径计算、数值积分和极值搜索。"),
        ("全局趋势与局部误差兼顾", "以基础RBF描述全局映射，以残差RBF修正局部高非线性区域。"),
        ("训练域外稳定性", "以到最近残差中心的距离构造连续可信度，使局部修正在远离样本区域时平滑衰减。"),
        ("守恒耦合与可复用性", "通过标准流体端口读取局部状态，并将质量流和对应焓流反馈到系统守恒方程。"),
        ("几何参数解耦", "代理模型预测单位面积理想质量通量，泄放面积和流量系数由组件参数独立设置。"),
    ]
    add_table(doc, ["技术问题", "拟解决内容"], issues, [2500, 6860], "表1  本发明拟解决的主要技术问题")

    doc.add_heading("4. 发明目的", level=1)
    add_body(
        doc,
        "本发明的目的在于提供一种“离线复杂物理计算、在线固定规模代数预测”的Modelica临界泄放组件构建方法，在不将完整物理参考求解器直接嵌入在线连续时间方程的情况下，获得临界压力、临界截面干度和理想质量通量，并通过可信度门控、物理约束和标准流体接口提高模型的连续性、可复用性和系统仿真适应性。",
    )

    doc.add_heading("5. 总体技术方案", level=1)
    add_figure(doc, GENERIC_FLOW, "图2  本发明通用技术流程图", 5.75)
    add_body(
        doc,
        "本发明包括离线阶段和在线阶段。离线阶段负责参考物理计算、数据库生成、基础RBF训练、残差RBF训练、可信度参数确定和Modelica参数导出；在线阶段由流体端口读取当前状态，执行基础预测和可信度门控残差校正，经物理约束后计算质量流量和焓流。",
    )
    add_note_box(
        doc,
        "边界说明",
        "参考物理模型并非不能用Modelica实现。本发明解决的是：当其内部含反复热物性调用、压力路径积分和临界压力极值搜索时，直接置于大型连续时间系统的反复方程评价中可能增加单步计算开销和求解负担。",
        LIGHT_FILL,
    )

    doc.add_heading("6. 附图说明", level=1)
    figures = [
        ("图1", "物理参考临界泄放求解流程图，示出热物性查询、非平衡干度计算、压力路径积分及临界压力搜索。"),
        ("图2", "本发明的通用构建与在线运行流程图。"),
        ("图3", "CFT-24实测、物理参考模型、HF-RBF代理和公开RELAP5曲线的趋势对照。"),
        ("图4", "Modelica组件接入流体系统后的泄放质量流量瞬态示例。"),
        ("图5", "Modelica组件的局部压力、临界截面干度、理想质量通量和上游比焓诊断输出示例。"),
    ]
    add_table(doc, ["附图", "说明"], figures, [1200, 8160], "表2  附图目录")

    doc.add_heading("7. 具体实施方式", level=1)
    doc.add_heading("7.1 物理参考模型", level=2)
    add_figure(doc, HF_FLOW, "图1  物理参考临界泄放求解流程图", 4.5)
    add_body(
        doc,
        "输入包括上游压力p_up、上游比焓h_up、下游压力p_down以及泄放几何参数。由上游压力和比焓查询上游熵s_up及上游相态；对任意候选喉部压力p_t，根据等熵路径获得平衡干度x_E，并采用非平衡闪蒸闭合关系得到实际干度x。",
    )
    add_formula(doc, "N = min(1, x_E / C_ne)")
    add_formula(doc, "x(p) = x_up + ∫ N(ξ) dξ")
    add_body(
        doc,
        "对于汽液两相状态，根据实际干度组合饱和液相和汽相比容；对于单相状态，直接根据压力和熵确定比容。随后计算从候选喉部压力到上游压力的比容积分，并获得候选质量通量。",
    )
    add_formula(doc, "I(p_t) = ∫[p_t,p_up] v(p) dp")
    add_formula(doc, "G(p_t) = √(2 I(p_t)) / v_t")
    add_formula(doc, "P_c = arg max G(p_t)")
    add_body(
        doc,
        "当下游压力不高于理论临界压力时，流动判定为阻塞流；否则实际出口压力取下游压力。参考求解可采用高斯积分、候选压力粗扫描和局部极值搜索。积分阶数、扫描点数和搜索容差属于离线数值精度参数，不限定本发明保护范围。",
    )
    add_note_box(
        doc,
        "实施例数值设置",
        "高精度离线数据库生成可采用48阶高斯积分、80个候选压力扫描点和至多80次局部搜索；CFT-24工程复核采用24阶积分和36个扫描点。二者用途不同，前者偏向参考数据质量，后者偏向试验序列计算效率。",
        NOTE_FILL,
    )

    doc.add_heading("7.2 多相态参考数据库", level=2)
    add_body(
        doc,
        "在预设压力—焓范围内生成参考状态，数据库至少记录上游压力、上游比焓、下游压力、理论临界压力、临界截面干度、理想质量通量、阻塞标志和相态标签。几何尺寸不作为RBF必需输入，从而使同一单位面积质量通量代理可以由不同有效泄放面积复用。",
    )
    db_rows = [
        ("总热力状态", "689", "覆盖过冷液体、两相和蒸汽状态"),
        ("训练集", "551", "用于RBF参数拟合"),
        ("独立测试集", "138", "未参与参数选择"),
        ("阻塞流状态", "575", "临界流工况"),
        ("非阻塞流状态", "114", "背压限制工况"),
    ]
    add_table(doc, ["项目", "数量", "用途/性质"], db_rows, [2500, 1500, 5360], "表3  当前实施例参考数据库构成")

    doc.add_heading("7.3 基础RBF模型", level=2)
    add_body(doc, "首先对输入进行无量纲变换和标准化：")
    add_formula(doc, "u₁ = ln(p_up / p_ref)，u₂ = h_up / h_ref，z_k = (u_k - μ_k) / s_k")
    add_body(doc, "预测目标采用有利于保持正值和相对尺度的变换：")
    add_formula(doc, "y₁ = ln(P_c / p_up)，y₂ = x_c，y₃ = ln(G_ideal)")
    add_body(doc, "基础高斯径向基函数及基础预测为：")
    add_formula(doc, "φ_j(z) = exp[-‖z - c_b,j‖² / σ_b²]")
    add_formula(doc, "y_base = W_b [φ₁,…,φ_n,1,z₁,z₂,z₁²,z₁z₂,z₂²]ᵀ")
    add_body(
        doc,
        "本实施例采用160个基础中心并叠加二次多项式趋势项。该结构用于学习压力—焓空间的主导变化规律。",
    )

    doc.add_heading("7.4 残差RBF和可信度门控", level=2)
    add_body(doc, "以参考模型输出与基础RBF输出之差构成残差样本：")
    add_formula(doc, "r = y_ref - y_base")
    add_formula(doc, "r̂(z) = Σ w_r,j exp[-‖z - c_r,j‖² / σ_r²]")
    add_body(doc, "计算当前输入到残差中心的最小距离，并形成可信度：")
    add_formula(doc, "d_min² = min_j ‖z - c_r,j‖²")
    add_formula(doc, "C(z) = exp[-d_min² / σ_g²]")
    add_formula(doc, "y_final = y_base + λ · C(z) · r̂(z)")
    add_body(
        doc,
        "当输入接近残差中心时，可信度较高，局部修正充分发挥作用；当输入远离数据库覆盖区域时，可信度连续衰减，模型逐渐退回基础RBF，避免把局部残差模式强行外推到未知状态。当前实施例采用160个残差中心、残差核宽度0.45、门控宽度0.60和校正增益0.75；这些数值仅为实施例。",
    )

    doc.add_heading("7.5 物理约束与流量计算", level=2)
    add_body(doc, "对反变换后的预测量施加连续物理边界：")
    add_formula(doc, "0 < P_c < p_up；0 ≤ x_c ≤ 1；G_ideal > 0")
    add_formula(doc, "p_exit = max(P_c, p_down)")
    add_body(doc, "有效泄放面积A和最终质量流量ṁ为：")
    add_formula(doc, "A = π d² / 4")
    add_formula(doc, "ṁ = opening · C_d · A · G_ideal")
    add_body(
        doc,
        "组件通过标准流体端口读取p_up和流入比焓h_up，并根据流向语义向外部流体网络施加质量流和焓流。反向流环境焓可以独立定义；开度、流量系数、下游压力及有效面积均可参数化。",
    )

    doc.add_heading("7.6 纯Modelica实现和组件层级", level=2)
    add_body(doc, "训练结果导出为固定数组和标量参数，形成如下层级：")
    add_formula(doc, "Data → predict → AdaptiveHFMassFlux → AdaptiveHFBreak")
    impl_rows = [
        ("Data", "存储输入均值、尺度、RBF中心、权重、核宽度、门控参数及输入边界"),
        ("predict", "执行输入变换、基础预测、可信度门控残差校正、反变换和物理限幅"),
        ("AdaptiveHFMassFlux", "提供无流体端口的算法级测试接口"),
        ("AdaptiveHFBreak", "提供可重声明介质、标准流体端口、开度、几何参数和诊断输出"),
    ]
    add_table(doc, ["层级", "功能"], impl_rows, [2200, 7160], "表4  Modelica实现层级")
    add_body(
        doc,
        "在线组件不调用Python，不读取外部机器学习运行时，也不执行物理参考模型的压力路径积分和临界压力搜索。经Modelica工具翻译，算法测试模型、流体端口组件测试模型和动态扫掠测试模型均完成结构检查和仿真；翻译统计中未形成混合实离散方程组、线性方程组、非线性方程组或数值Jacobian。",
    )

    doc.add_heading("7.7 接入核电一回路流体网络", level=2)
    add_body(
        doc,
        "所述组件可连接在核电一回路管段、容腔或三通节点的泄放支路。使用者重声明与被连接系统一致的介质，设置下游压力、有效泄放面积和流量系数，并将开度输入连接至事故控制模块。组件根据局部压力和流入比焓实时计算泄放质量流量及焓流，使泄放过程参与系统压力、冷却剂装量及安全系统动作的闭环瞬态计算。",
    )
    add_note_box(
        doc,
        "保护范围说明",
        "本发明不限于特定堆型、特定管段或特定破口直径，也不限于失水事故。只要属于高温高压流体网络中的临界或非临界泄放，并采用所述离线物理参考—在线可信度门控代理—守恒端口耦合架构，均可落入相应实施方式。",
        LIGHT_FILL,
    )

    doc.add_heading("7.8 验证结果及其证据边界", level=2)
    add_body(
        doc,
        "为了避免把不同性质的结果混为一谈，本实施例将验证划分为四级：参考物理模型的试验校准、代理模型对参考模型的独立测试、Modelica实现检查，以及完整流体系统接入后的瞬态演示。",
    )
    evidence_rows = [
        ("参考模型—CFT-24校准", "统一C_ne=0.025、C_d=1.10；NRMSE 11.73%；累计排放质量误差-1.32%；平均绝对相对误差10.34%", "同一数据用于选参和复核，属于训练集校准，不是独立实验验证"),
        ("RBF—独立数据库测试", "138点：P_c MAPE 4.07%，x_c MAE 0.00459，G_ideal MAPE 8.57%", "测试集未参与参数选择；低压极端点误差较大"),
        ("较高压力子集", "p_up≥4 MPa的64点：G_ideal MAPE 3.09%，P95绝对相对误差10.91%", "代表较高压力工作区，但不能代替全域指标"),
        ("物理边界扫掠", "3600个稠密路径点全部满足预设物理约束", "证明限幅和边界逻辑有效，不等同于实验精度"),
        ("批量Python代理速度", "约15.18 μs/点", "仅为当前环境批量预测结果；尚缺同硬件直接物理模型对照"),
        ("Modelica结构检查", "三个示例均检查及仿真成功；翻译后无非线性系统和数值Jacobian", "证明实现可翻译和可运行，不等同于全系统长期稳定性保证"),
    ]
    add_table(doc, ["证据层级", "当前结果", "正确解释"], evidence_rows, [2150, 3550, 3660], "表5  当前验证结果与证据边界")
    add_figure(
        doc,
        CFT_COMPARE,
        "图3  CFT-24实测、物理参考模型、HF-RBF代理与公开RELAP5曲线趋势对照",
        6.2,
        "注：CFT-24用于参考模型参数校准；图中RELAP5曲线由公开图件近似数字化，仅作趋势和量级对照，不作为精确误差标定数据。",
    )
    add_body(
        doc,
        "图3显示，物理参考模型和代理模型能够反映试验早期快速下降、随后进入较低流量平台以及末段再次下降的总体过程。代理模型在早期部分时段与物理参考模型仍存在局部差异；这与独立数据库测试中低压及相态过渡区域误差较大的结论一致，故本稿未将其表述为全时段高精度独立实验验证。",
    )
    add_figure(doc, SYSTEM_FLOW, "图4  Modelica组件接入流体系统后的泄放质量流量瞬态示例", 5.8)
    add_figure(doc, SYSTEM_DIAG, "图5  Modelica组件关键诊断输出瞬态示例", 6.1)
    add_body(
        doc,
        "图4和图5用于说明组件能够在流体系统压力和焓状态不断变化时持续输出质量流量、理论临界压力、临界截面干度和理想质量通量，并将泄放反馈至系统守恒方程。曲线中的局部转折由上游压力、比焓和相态共同变化引起，不能仅凭单一流量曲线判断系统级事故复现精度。",
    )

    doc.add_heading("8. 有益效果", level=1)
    benefits = [
        ("降低在线计算步骤", "把热物性路径查询、压力积分、候选压力扫描和极值搜索迁移至离线阶段，在线仅执行固定规模的指数、加乘和限幅运算。"),
        ("降低求解器重复评价负担", "避免复杂物理求解在初始化、迭代、步长试算和步长拒绝时被反复调用。"),
        ("保留可解释物理输出", "不是直接黑箱拟合总流量，而是预测临界压力、临界截面干度和单位面积理想质量通量，再由几何与开度计算总流量。"),
        ("增强训练域外稳定性", "可信度门控使局部残差修正在远离样本时连续衰减。"),
        ("适合连续时间系统", "RBF和门控函数为连续代数映射，可结合noEvent物理限幅减少不必要的离散切换。"),
        ("组件化复用", "标准流体端口、可重声明介质、独立开度和几何参数使同一代理可接入不同核电一回路节点。"),
        ("诊断能力", "同时提供可信度、输入限幅、阻塞状态及临界参数，便于识别输入是否处于高可信区域。"),
    ]
    add_table(doc, ["有益效果", "作用机理"], benefits, [2600, 6760], "表6  本发明的主要有益效果")

    doc.add_heading("9. 可替换实施方式", level=1)
    alternatives = [
        "基础代理和残差代理可以采用不同数量的径向基中心、不同核宽度或不同正则化方式；",
        "可信度可由最近中心距离、局部样本密度、核函数响应和或输入边界距离共同确定；",
        "参考模型可以采用不同的非平衡闪蒸闭合关系、积分算法和临界压力搜索方法；",
        "输入还可以增加下游压力、入口空泡份额、流体组分、通道长径比或局部阻力参数；",
        "输出还可以包括出口密度、速度、声速、焓或其他用于守恒耦合和诊断的量；",
        "组件可用于核电一回路以外的高温高压水、蒸汽或多相流体泄放网络。",
    ]
    for text in alternatives:
        p = doc.add_paragraph(style="List Bullet")
        r = p.add_run(text)
        set_run_font(r)

    doc.add_heading("10. 申请前建议补充材料（不属于正式说明书正文）", level=1)
    missing_rows = [
        ("发明人/申请人信息", "姓名、申请人、地址、联系人及优先权信息", "必须"),
        ("直接物理模型与RBF同硬件计时", "单点、动态扫掠和系统模型总CPU时间；记录步长拒绝、非线性迭代和函数调用次数", "强烈建议"),
        ("独立实验工况", "参数冻结后，使用未参与C_ne和C_d选择的试验或公开基准进行验证", "强烈建议"),
        ("Python—Modelica逐点一致性原始表", "保留输入、三个输出、绝对差和相对差；由脚本自动生成", "建议"),
        ("图3文献出处", "补全NUREG/IA报告全名、版本、页码/图号及数字化方法", "必须"),
        ("流程图可编辑源文件", "建议提供Visio、draw.io或SVG，便于代理师按黑白附图规范重排", "建议"),
        ("软件与硬件环境", "Python、物性库、Modelica工具、求解器版本、CPU及操作系统", "建议"),
        ("源代码版本证据", "冻结提交号或压缩包哈希，保存Data、predict及组件源代码", "建议"),
    ]
    add_table(doc, ["缺口", "需要补充的内容", "优先级"], missing_rows, [2250, 5750, 1360], "表7  正式申请前补充清单")
    add_note_box(
        doc,
        "撰写提醒",
        "在获得同硬件直接对照之前，不宜写“速度提高若干倍”；在获得冻结参数后的独立试验之前，不宜写“实验验证误差小于某一百分比”。当前可稳妥表述为“减少在线计算步骤和求解器重复计算负担”“在当前独立数据库测试范围内保持对物理参考模型的近似能力”。",
        GOLD_FILL,
    )

    doc.add_heading("11. 证据来源索引（项目内部）", level=1)
    source_rows = [
        ("物理参考流程", "HF代码还原流程图.png"),
        ("通用专利流程", "通用专利技术流程图.png"),
        ("CFT-24校准报告", "CFT24统一参数校准报告.md"),
        ("RBF训练总结", "adaptive_hf_training_summary.json"),
        ("Modelica验证日志", "verify_hf_rbf.log"),
        ("CFT-24综合对比图", "CFT24实测_HF_RBF_RELAP对比.png"),
        ("Modelica组件代码", "AdaptiveHFBreak.mo"),
    ]
    add_table(doc, ["证据项", "内部文件"], source_rows, [2600, 6760], "表8  本稿使用的主要项目内证据")

    # 最后统一处理文档属性
    doc.core_properties.title = "基于物理参考模型代理化的Modelica临界泄放组件—发明专利初稿"
    doc.core_properties.subject = "核电一回路热工水力瞬态仿真、物理代理模型、Modelica组件"
    doc.core_properties.keywords = "Modelica; 临界泄放; Henry-Fauske; RBF; 可信度门控; 核电一回路"
    doc.core_properties.author = "发明人待填写"
    doc.core_properties.comments = "技术交底增强版，正式申请前需由专利代理师审阅。"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    doc.save(OUT_DOCX)


if __name__ == "__main__":
    build_docx()
    print(OUT_DOCX)
