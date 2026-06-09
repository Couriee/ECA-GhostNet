from pathlib import Path
import zipfile

import win32com.client as win32


ROOT = Path(__file__).resolve().parents[1]
DOCX = ROOT / "答辩用.docx"
WORD_IMG = ROOT / "word_images_from_答辩用"
OUT = ROOT / "本科答辩PPT_根据答辩用论文生成_5分钟版_使用Word原图.pptx"
NOTES = ROOT / "本科答辩PPT_根据答辩用论文生成_5分钟讲解稿.txt"


def rgb(r, g, b):
    return r + g * 256 + b * 65536


BG = rgb(247, 248, 250)
INK = rgb(35, 42, 52)
MUTED = rgb(90, 101, 115)
LINE = rgb(220, 226, 234)
WHITE = rgb(255, 255, 255)
DARK = rgb(35, 43, 54)
RED = rgb(212, 72, 58)
ORANGE = rgb(233, 139, 58)
TEAL = rgb(26, 137, 126)
BLUE = rgb(61, 112, 196)
GREEN = rgb(75, 145, 86)


def add_text(slide, text, x, y, w, h, size=18, color=INK, bold=False, align=1, valign=1):
    shape = slide.Shapes.AddTextbox(1, x, y, w, h)
    tf = shape.TextFrame
    tf.MarginLeft = 8
    tf.MarginRight = 8
    tf.MarginTop = 4
    tf.MarginBottom = 4
    tf.VerticalAnchor = valign
    tr = tf.TextRange
    tr.Text = text
    tr.Font.Name = "Microsoft YaHei UI"
    tr.Font.Size = size
    tr.Font.Color.RGB = color
    tr.Font.Bold = -1 if bold else 0
    tr.ParagraphFormat.Alignment = align
    return shape


def add_box(slide, x, y, w, h, fill=WHITE, line=LINE, radius=True):
    shape_type = 5 if radius else 1
    shp = slide.Shapes.AddShape(shape_type, x, y, w, h)
    shp.Fill.ForeColor.RGB = fill
    shp.Line.ForeColor.RGB = line
    shp.Line.Weight = 1
    return shp


def set_bg(slide, color=BG):
    slide.Background.Fill.ForeColor.RGB = color


def add_title(slide, title, subtitle=None):
    add_text(slide, title, 44, 26, 760, 38, size=25, bold=True)
    if subtitle:
        add_text(slide, subtitle, 46, 66, 780, 26, size=13, color=MUTED)
    line = slide.Shapes.AddShape(1, 46, 102, 868, 1)
    line.Fill.ForeColor.RGB = LINE
    line.Line.Visible = 0


def add_footer(slide, index):
    add_text(slide, f"{index:02d}", 880, 506, 40, 18, size=10, color=MUTED, align=3)


def add_bullets(slide, items, x, y, w, h, size=16, color=INK):
    shape = add_text(slide, "\n".join(items), x, y, w, h, size=size, color=color)
    tr = shape.TextFrame.TextRange
    for i in range(1, len(items) + 1):
        p = tr.Paragraphs(i)
        p.ParagraphFormat.Bullet.Visible = -1
        p.ParagraphFormat.Bullet.Character = 8226
        p.ParagraphFormat.SpaceAfter = 8
    return shape


def add_picture(slide, name, x, y, w, h):
    path = WORD_IMG / name
    if path.exists():
        return slide.Shapes.AddPicture(str(path), 0, -1, x, y, w, h)
    add_box(slide, x, y, w, h, fill=rgb(239, 242, 246), line=LINE)
    add_text(slide, name, x + 8, y + h / 2 - 14, w - 16, 26, size=12, color=MUTED, align=2)
    return None


def extract_word_images():
    WORD_IMG.mkdir(exist_ok=True)
    with zipfile.ZipFile(DOCX) as zf:
        for name in zf.namelist():
            if name.startswith("word/media/"):
                (WORD_IMG / Path(name).name).write_bytes(zf.read(name))


def add_tag(slide, text, x, y, w, color):
    add_box(slide, x, y, w, 28, fill=color, line=color, radius=True)
    add_text(slide, text, x + 2, y + 3, w - 4, 18, size=11, color=WHITE, bold=True, align=2)


def add_metric(slide, label, value, x, y, w, color):
    add_box(slide, x, y, w, 84, fill=WHITE, line=LINE, radius=True)
    add_text(slide, value, x + 8, y + 12, w - 16, 32, size=26, color=color, bold=True, align=2)
    add_text(slide, label, x + 8, y + 50, w - 16, 22, size=12, color=MUTED, align=2)


def add_flow(slide, labels, x, y, w, color):
    gap = 18
    bw = (w - gap * (len(labels) - 1)) / len(labels)
    for i, label in enumerate(labels):
        bx = x + i * (bw + gap)
        add_box(slide, bx, y, bw, 58, fill=WHITE, line=color, radius=True)
        add_text(slide, label, bx + 6, y + 11, bw - 12, 34, size=13, bold=True, align=2)
        if i < len(labels) - 1:
            arr = slide.Shapes.AddShape(33, bx + bw + 4, y + 22, gap - 8, 14)
            arr.Fill.ForeColor.RGB = color
            arr.Line.Visible = 0


def add_bar_chart(slide, data, x, y, w, h, max_value, color):
    row_h = h / len(data)
    for i, (name, value) in enumerate(data):
        yy = y + i * row_h
        is_best = i == len(data) - 1
        add_text(slide, name, x, yy + 2, 150, 22, size=11, bold=is_best)
        track = slide.Shapes.AddShape(1, x + 160, yy + 8, w - 230, 14)
        track.Fill.ForeColor.RGB = rgb(232, 236, 242)
        track.Line.Visible = 0
        bar_w = (w - 230) * value / max_value
        bar = slide.Shapes.AddShape(1, x + 160, yy + 8, bar_w, 14)
        bar.Fill.ForeColor.RGB = color if is_best else rgb(142, 155, 171)
        bar.Line.Visible = 0
        add_text(slide, f"{value:.2f}%", x + w - 62, yy + 1, 58, 22, size=12, bold=is_best, color=color if is_best else INK, align=3)


def add_table(slide, rows, x, y, widths, row_h=35, highlight_last=False):
    header_fill = DARK
    for r, row in enumerate(rows):
        cx = x
        fill = header_fill if r == 0 else (rgb(255, 242, 239) if highlight_last and r == len(rows) - 1 else WHITE)
        for c, text in enumerate(row):
            add_box(slide, cx, y + r * row_h, widths[c], row_h, fill=fill, line=LINE, radius=False)
            color = WHITE if r == 0 else (RED if highlight_last and r == len(rows) - 1 else INK)
            add_text(slide, text, cx + 5, y + r * row_h + 7, widths[c] - 10, row_h - 12, size=11, color=color, bold=(r == 0 or (highlight_last and r == len(rows) - 1)), align=2 if c > 0 else 1)
            cx += widths[c]


def create_presentation():
    extract_word_images()
    ppt = win32.DispatchEx("PowerPoint.Application")
    ppt.Visible = True
    pres = ppt.Presentations.Add()
    pres.PageSetup.SlideWidth = 960
    pres.PageSetup.SlideHeight = 540

    slides = []
    for _ in range(10):
        slide = pres.Slides.Add(pres.Slides.Count + 1, 12)
        set_bg(slide)
        slides.append(slide)

    # 1. Title
    s = slides[0]
    add_box(s, 0, 0, 960, 540, fill=DARK, line=DARK, radius=False)
    add_picture(s, "image24.png", 590, 52, 250, 330)
    add_text(s, "基于 ECA-GhostNet 与多尺度特征融合的火灾识别方法", 64, 118, 500, 104, size=30, color=WHITE, bold=True)
    add_text(s, "本科毕业设计（论文）答辩 | 5分钟汇报", 68, 234, 430, 26, size=16, color=rgb(220, 226, 232))
    add_tag(s, "轻量化", 68, 292, 74, TEAL)
    add_tag(s, "ECA注意力", 154, 292, 96, RED)
    add_tag(s, "多尺度融合", 262, 292, 104, ORANGE)
    add_text(s, "学生：马森  |  专业班级：计算机科学与技术2201\n指导教师：朱会东、丁伟  |  郑州轻工业大学", 68, 398, 520, 52, size=14, color=rgb(224, 230, 236))

    # 2. Background
    s = slides[1]
    add_title(s, "研究背景与问题", "目标是在复杂火灾场景中兼顾识别准确率与边缘部署成本")
    add_box(s, 58, 132, 400, 276, fill=WHITE, line=LINE)
    add_text(s, "现有方法的不足", 80, 154, 220, 28, size=20, color=RED, bold=True)
    add_bullets(s, [
        "传统传感器受安装位置、通风、粉尘和水汽影响，容易延迟或误报",
        "火焰、烟雾与正常场景在复杂背景下容易混淆",
        "大型 CNN 参数量和计算量较大，不利于边缘端长期运行",
    ], 82, 200, 320, 138, size=16)
    add_picture(s, "image2.png", 520, 142, 360, 55)
    add_picture(s, "image15.jpeg", 542, 220, 248, 142)
    add_box(s, 542, 378, 312, 58, fill=rgb(255, 248, 240), line=rgb(245, 205, 166))
    add_text(s, "本文思路：以轻量 GhostNetV1 为主干，在极少参数增量下增强关键通道与多尺度表达。", 562, 390, 270, 30, size=14, color=INK, bold=True)
    add_footer(s, 2)

    # 3. Method overview
    s = slides[2]
    add_title(s, "总体方法设计", "GhostNetV1 主干 + ECA 注意力 + 可学习多尺度全局池化")
    add_flow(s, ["输入图像\n224×224", "GhostNetV1\n轻量主干", "ECA\n通道重标定", "MultiScaleGAP\n1×1/2×2/4×4", "四分类\n输出"], 56, 136, 848, TEAL)
    add_picture(s, "image9.png", 84, 242, 260, 254)
    add_picture(s, "image10.png", 372, 292, 270, 90)
    add_bullets(s, [
        "Ghost 模块利用低成本线性操作生成补充特征，减少冗余计算",
        "ECA 模块不做通道降维，用一维卷积完成局部跨通道交互",
        "多尺度池化融合全局语义与局部统计，适应小火点和大范围烟雾",
    ], 514, 270, 340, 142, size=16)
    add_footer(s, 3)

    # 4. Key modules
    s = slides[3]
    add_title(s, "关键改进模块", "两处改进都服务于同一个目标：提升表达能力，同时保持模型轻量")
    add_box(s, 60, 130, 390, 310, fill=WHITE, line=LINE)
    add_text(s, "ECA 高效通道注意力", 86, 150, 300, 28, size=19, color=RED, bold=True)
    add_picture(s, "image4.png", 92, 190, 300, 158)
    add_bullets(s, [
        "不使用 SE 的全连接降维/升维结构",
        "通过一维卷积建模局部跨通道关系",
        "仅新增 31 个参数，适合轻量化网络",
    ], 88, 328, 310, 86, size=15)
    add_box(s, 512, 130, 390, 310, fill=WHITE, line=LINE)
    add_text(s, "可学习多尺度全局池化", 538, 150, 310, 28, size=19, color=TEAL, bold=True)
    add_picture(s, "image3.png", 552, 198, 294, 95)
    add_bullets(s, [
        "分别提取不同空间尺度下的通道统计",
        "用 3 个可学习权重融合多尺度信息",
        "输出维度保持不变，不增加分类头负担",
    ], 540, 328, 310, 86, size=15)
    add_footer(s, 4)

    # 5. Dataset and training
    s = slides[4]
    add_title(s, "数据集与训练设置", "构建火焰、火焰烟雾并存、烟雾、正常四分类数据集")
    add_metric(s, "火焰", "4295", 70, 134, 150, RED)
    add_metric(s, "火焰+烟雾", "3409", 260, 134, 170, ORANGE)
    add_metric(s, "烟雾", "1092", 470, 134, 150, TEAL)
    add_metric(s, "正常", "1043", 660, 134, 150, BLUE)
    add_box(s, 70, 242, 388, 192, fill=WHITE, line=LINE)
    add_picture(s, "image11.png", 88, 258, 350, 166)
    add_box(s, 510, 248, 350, 84, fill=WHITE, line=LINE)
    add_text(s, "数据划分", 532, 264, 160, 24, size=18, bold=True)
    add_bullets(s, [
        "最终数据集共 9839 张图像",
        "训练集 7870、验证集 982、测试集 987",
        "采用分层划分，保证各类别分布一致",
    ], 534, 294, 280, 34, size=12)
    add_box(s, 510, 348, 350, 86, fill=WHITE, line=LINE)
    add_text(s, "训练环境", 532, 364, 160, 24, size=18, bold=True)
    add_bullets(s, [
        "PyTorch 2.8.0，Python 3.12",
        "Ubuntu 22.04，CUDA 12.8",
        "NVIDIA RTX 3080 Ti 12GB",
    ], 534, 394, 280, 34, size=12)
    add_footer(s, 5)

    # 6. Accuracy results
    s = slides[5]
    add_title(s, "消融实验结果", "ECA-GhostNetV1-MU 在六组模型中取得最高测试准确率")
    results = [
        ("GhostNetV1", 75.38),
        ("GhostNetV1-MU", 76.29),
        ("SE-GhostNetV1", 75.68),
        ("SE-GhostNetV1-MU", 76.19),
        ("ECA-GhostNetV1", 77.20),
        ("ECA-GhostNetV1-MU", 78.82),
    ]
    add_bar_chart(s, results, 64, 130, 570, 250, 80.0, RED)
    add_metric(s, "最高测试准确率", "78.82%", 682, 140, 180, RED)
    add_metric(s, "相对基础模型提升", "+3.44pp", 682, 248, 180, TEAL)
    add_text(s, "结论：ECA 比 SE 更适合本文的轻量化主干；在 ECA 基础上加入多尺度池化后，测试准确率从 77.20% 提升到 78.82%。", 86, 430, 750, 36, size=16, bold=True)
    add_footer(s, 6)

    # 7. Parameter comparison
    s = slides[6]
    add_title(s, "模型规模对比", "综合模型只新增 34 个参数，轻量化优势明显")
    rows = [
        ["模型", "参数量", "增量", "说明"],
        ["GhostNetV1", "2,402,764", "0", "基础模型"],
        ["GhostNetV1-MU", "2,402,767", "+3", "多尺度池化"],
        ["SE-GhostNetV1", "3,906,632", "+1,503,868", "SE 注意力"],
        ["ECA-GhostNetV1", "2,402,795", "+31", "ECA 注意力"],
        ["ECA-GhostNetV1-MU", "2,402,798", "+34", "本文模型"],
    ]
    add_table(s, rows, 70, 138, [250, 170, 170, 240], row_h=42, highlight_last=True)
    add_text(s, "ECA 避免了 SE 中全连接降维与恢复带来的参数开销；MultiScaleGAP 只引入 3 个尺度权重，因此准确率提升并没有以显著模型膨胀为代价。", 82, 426, 760, 38, size=15, color=MUTED)
    add_footer(s, 7)

    # 8. Prototype system
    s = slides[7]
    add_title(s, "系统原型实现", "论文还完成了边缘端推理、MQTT 通信、后端存储与前端展示链路")
    add_picture(s, "image13.png", 78, 122, 286, 312)
    add_picture(s, "image26.png", 390, 326, 420, 178)
    add_flow(s, ["边缘端\n图像推理", "MQTT\n结果传输", "后端\n记录存储", "前端\n可视化展示"], 520, 154, 330, TEAL)
    add_bullets(s, [
        "边缘端完成图像读取、预处理、模型推理和结果上传",
        "后端提供推理记录、统计摘要、图像上传和历史删除接口",
        "前端展示类别、置信度、耗时和历史记录，便于实验验证",
    ], 522, 270, 330, 118, size=15)
    add_footer(s, 8)

    # 9. Summary and outlook
    s = slides[8]
    add_title(s, "总结与展望", "本文验证了轻量化主干、ECA 注意力和多尺度融合的组合价值")
    add_box(s, 68, 132, 382, 292, fill=WHITE, line=LINE)
    add_text(s, "主要工作", 92, 152, 160, 28, size=20, color=GREEN, bold=True)
    add_bullets(s, [
        "构建四分类火灾图像识别任务和统一实验流程",
        "提出 ECA-GhostNetV1-MU 轻量化分类模型",
        "通过六组消融实验证明模型有效性",
        "实现火灾识别原型系统的基本闭环",
    ], 94, 200, 300, 130, size=16)
    add_box(s, 512, 132, 382, 292, fill=WHITE, line=LINE)
    add_text(s, "不足与后续工作", 536, 152, 210, 28, size=20, color=ORANGE, bold=True)
    add_bullets(s, [
        "继续补充复杂光照、遮挡和易误判场景样本",
        "从图像级分类扩展到目标检测或语义分割",
        "在真实嵌入式设备上评估速度、功耗和稳定性",
    ], 538, 200, 300, 112, size=16)
    add_footer(s, 9)

    # 10. Thanks
    s = slides[9]
    add_box(s, 0, 0, 960, 540, fill=DARK, line=DARK, radius=False)
    add_text(s, "谢谢各位老师", 0, 176, 960, 62, size=38, color=WHITE, bold=True, align=2)
    add_text(s, "请批评指正", 0, 254, 960, 34, size=20, color=rgb(222, 228, 235), align=2)
    add_text(s, "基于 ECA-GhostNet 与多尺度特征融合的火灾识别方法", 0, 456, 960, 24, size=13, color=rgb(180, 190, 202), align=2)

    pres.SaveAs(str(OUT))
    pres.Close()
    try:
        ppt.Quit()
    except AttributeError:
        pass


def write_notes():
    text = """本科答辩PPT 5分钟讲解稿

1. 标题页（约20秒）
各位老师好，我是马森。我的论文题目是《基于 ECA-GhostNet 与多尺度特征融合的火灾识别方法》。本文主要围绕火灾图像四分类任务，尝试在保证模型轻量化的同时提高火焰和烟雾的识别效果。

2. 研究背景与问题（约35秒）
火灾具有突发性强、蔓延速度快的特点，早期识别非常重要。传统感温、感烟传感器容易受安装位置、通风和环境干扰影响；基于图像的方法能提供现场画面，但复杂背景下火焰、烟雾和正常场景容易混淆。另一方面，大型卷积网络参数量较大，不适合边缘端长期运行，所以本文的核心目标是兼顾准确率和部署成本。

3. 总体方法设计（约40秒）
本文以 GhostNetV1 作为轻量化主干网络，在部分 GhostBottleneck 中嵌入 ECA 高效通道注意力模块，用来增强火焰和烟雾相关通道的响应。同时，在分类头前加入可学习的多尺度全局平均池化模块，在 1×1、2×2 和 4×4 三个尺度上提取统计信息，再加权融合，最后输出四个类别。

4. 关键改进模块（约40秒）
ECA 模块相比 SE 模块更轻量，它不做全连接降维和升维，而是用一维卷积完成局部跨通道交互，只新增 31 个参数。多尺度池化模块只新增 3 个可学习权重，既保留全局语义，也补充局部尺度信息，适合火焰大小变化和烟雾范围变化比较大的场景。

5. 数据集与训练设置（约35秒）
实验数据主要来自 Fire Detection Dataset，并补充了烟雾样本。最终数据集共 9839 张，其中火焰 4295 张、火焰烟雾并存 3409 张、烟雾 1092 张、正常 1043 张。数据按照约 8:1:1 分为训练集、验证集和测试集，并采用分层划分，保证不同模型对比条件一致。

6. 消融实验结果（约45秒）
本文设计了六组消融实验。基础 GhostNetV1 的测试准确率是 75.38%，加入多尺度池化后达到 76.29%；加入 ECA 后达到 77.20%；最终的 ECA-GhostNetV1-MU 达到 78.82%，比基础模型提高 3.44 个百分点，也是六组实验中的最好结果。这说明 ECA 和多尺度池化是可以互补的。

7. 模型规模对比（约35秒）
从参数量看，基础 GhostNetV1 有 2,402,764 个参数，本文综合模型是 2,402,798 个参数，只增加了 34 个参数。相比之下，SE 注意力会额外增加约 150 万个参数。因此，ECA 更符合本文轻量化火灾识别的目标。

8. 系统原型实现（约35秒）
除了模型训练，论文还实现了一个简单的火灾识别系统原型。边缘端负责图像预处理和模型推理，通过 MQTT 上传结果；后端负责记录存储和统计接口；前端展示类别、置信度、推理耗时和历史记录，用来验证模型在应用链路中的可行性。

9. 总结与展望（约40秒）
总体来说，本文完成了四分类火灾图像数据处理、轻量化模型改进、消融实验和原型系统实现。主要不足是数据集真实复杂场景覆盖还不够，模型目前只能做图像级分类，不能定位火焰和烟雾区域，后续可以扩展到目标检测或语义分割，并在真实嵌入式设备上测试速度、功耗和稳定性。

10. 致谢（约15秒）
以上就是我的汇报，请各位老师批评指正。
"""
    NOTES.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    create_presentation()
    write_notes()
    print(OUT)
    print(NOTES)
