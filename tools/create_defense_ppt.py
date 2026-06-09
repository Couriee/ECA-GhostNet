import os
from pathlib import Path

import win32com.client as win32


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "本科答辩PPT_基于ECA-GhostNet与多尺度特征融合的火灾识别方法.pptx"
NOTES = ROOT / "本科答辩PPT_5分钟讲解稿.txt"
PIC = ROOT / "pic"


def rgb(r, g, b):
    return r + g * 256 + b * 65536


BG = rgb(247, 248, 250)
INK = rgb(34, 40, 49)
MUTED = rgb(92, 101, 113)
RED = rgb(212, 72, 58)
ORANGE = rgb(236, 143, 61)
TEAL = rgb(30, 136, 123)
BLUE = rgb(58, 108, 196)
LINE = rgb(220, 225, 232)
WHITE = rgb(255, 255, 255)


def add_text(slide, text, x, y, w, h, size=20, color=INK, bold=False,
             align=1, font="Microsoft YaHei UI", valign=1):
    shape = slide.Shapes.AddTextbox(1, x, y, w, h)
    tf = shape.TextFrame
    tf.MarginLeft = 8
    tf.MarginRight = 8
    tf.MarginTop = 4
    tf.MarginBottom = 4
    tf.VerticalAnchor = valign
    tr = tf.TextRange
    tr.Text = text
    tr.Font.Name = font
    tr.Font.Size = size
    tr.Font.Color.RGB = color
    tr.Font.Bold = -1 if bold else 0
    tr.ParagraphFormat.Alignment = align
    return shape


def add_box(slide, x, y, w, h, fill=WHITE, line=LINE, radius=False):
    shape_type = 5 if radius else 1
    shp = slide.Shapes.AddShape(shape_type, x, y, w, h)
    shp.Fill.ForeColor.RGB = fill
    shp.Line.ForeColor.RGB = line
    shp.Line.Weight = 1
    return shp


def add_tag(slide, text, x, y, w, fill, color=WHITE):
    shp = add_box(slide, x, y, w, 26, fill=fill, line=fill, radius=True)
    add_text(slide, text, x + 2, y + 2, w - 4, 20, size=11, color=color, bold=True, align=2)
    return shp


def add_title(slide, title, subtitle=None):
    add_text(slide, title, 42, 28, 850, 42, size=26, bold=True)
    if subtitle:
        add_text(slide, subtitle, 44, 70, 850, 26, size=13, color=MUTED)
    line = slide.Shapes.AddShape(1, 44, 102, 860, 1)
    line.Fill.ForeColor.RGB = LINE
    line.Line.Visible = 0


def add_bullets(slide, items, x, y, w, h, size=18, color=INK):
    shape = add_text(slide, "\n".join(items), x, y, w, h, size=size, color=color)
    tr = shape.TextFrame.TextRange
    for i in range(1, len(items) + 1):
        p = tr.Paragraphs(i)
        p.ParagraphFormat.Bullet.Visible = -1
        p.ParagraphFormat.Bullet.Character = 8226
        p.ParagraphFormat.SpaceAfter = 8
    return shape


def add_picture(slide, name, x, y, w, h):
    path = PIC / name
    if path.exists():
        pic = slide.Shapes.AddPicture(str(path), 0, -1, x, y, w, h)
        return pic
    return None


def add_footer(slide, n):
    add_text(slide, f"{n:02d}", 878, 506, 44, 18, size=10, color=MUTED, align=3)


def add_metric(slide, label, value, x, y, w, color):
    add_box(slide, x, y, w, 86, fill=WHITE, line=LINE, radius=True)
    add_text(slide, value, x + 8, y + 12, w - 16, 36, size=28, color=color, bold=True, align=2)
    add_text(slide, label, x + 8, y + 52, w - 16, 22, size=12, color=MUTED, align=2)


def add_flow(slide, labels, x, y, w, color):
    gap = 20
    bw = (w - gap * (len(labels) - 1)) / len(labels)
    for i, label in enumerate(labels):
        bx = x + i * (bw + gap)
        add_box(slide, bx, y, bw, 58, fill=WHITE, line=color, radius=True)
        add_text(slide, label, bx + 6, y + 14, bw - 12, 28, size=14, color=INK, bold=True, align=2)
        if i < len(labels) - 1:
            arr = slide.Shapes.AddShape(33, bx + bw + 3, y + 22, gap - 6, 14)
            arr.Fill.ForeColor.RGB = color
            arr.Line.Visible = 0


def add_bar_chart(slide, data, x, y, w, h, max_value, color):
    bar_h = h / len(data) - 10
    for i, (name, value) in enumerate(data):
        yy = y + i * (bar_h + 10)
        add_text(slide, name, x, yy, 150, bar_h, size=11, color=INK, bold=(i == len(data) - 1))
        track = slide.Shapes.AddShape(1, x + 154, yy + 7, w - 220, bar_h - 14)
        track.Fill.ForeColor.RGB = rgb(234, 237, 242)
        track.Line.Visible = 0
        bw = (w - 220) * value / max_value
        bar = slide.Shapes.AddShape(1, x + 154, yy + 7, bw, bar_h - 14)
        bar.Fill.ForeColor.RGB = color if i == len(data) - 1 else rgb(144, 164, 174)
        bar.Line.Visible = 0
        add_text(slide, f"{value:.2f}%", x + w - 60, yy, 58, bar_h, size=12, color=INK, bold=(i == len(data) - 1), align=3)


def set_slide_bg(slide):
    slide.Background.Fill.ForeColor.RGB = BG


def create():
    ppt = win32.DispatchEx("PowerPoint.Application")
    ppt.Visible = True
    pres = ppt.Presentations.Add()
    pres.PageSetup.SlideWidth = 960
    pres.PageSetup.SlideHeight = 540
    blank = 12

    slides = []
    for _ in range(10):
        s = pres.Slides.Add(pres.Slides.Count + 1, blank)
        set_slide_bg(s)
        slides.append(s)

    # 1 title
    s = slides[0]
    add_box(s, 0, 0, 960, 540, fill=rgb(36, 44, 56), line=rgb(36, 44, 56))
    add_picture(s, "总体流程图.png", 520, 58, 360, 260)
    add_text(s, "基于 ECA-GhostNet 与多尺度特征融合的火灾识别方法", 70, 126, 460, 96, size=31, color=WHITE, bold=True, align=1)
    add_text(s, "本科毕业设计（论文）答辩 | 5分钟汇报", 74, 232, 430, 28, size=16, color=rgb(210, 218, 226))
    add_tag(s, "轻量化", 74, 290, 76, TEAL)
    add_tag(s, "通道注意力", 164, 290, 96, RED)
    add_tag(s, "多尺度融合", 274, 290, 98, ORANGE)
    add_text(s, "学生：马森  |  专业：计算机科学与技术2201\n指导教师：丁伟、朱会东  |  郑州轻工业大学", 74, 392, 500, 52, size=14, color=rgb(220, 226, 232))

    # 2 agenda
    s = slides[1]
    add_title(s, "汇报脉络", "5分钟内重点说明：为什么做、怎么改、效果如何、是否可部署")
    steps = ["研究背景与问题", "方法设计：ECA-GhostNetV1-MU", "数据集与训练设置", "消融实验与结果分析", "系统原型与总结展望"]
    add_flow(s, steps, 70, 205, 820, BLUE)
    add_metric(s, "四分类任务", "4类", 116, 332, 150, TEAL)
    add_metric(s, "消融模型", "6组", 326, 332, 150, ORANGE)
    add_metric(s, "最佳测试准确率", "78.82%", 536, 332, 190, RED)

    # 3 problem
    s = slides[2]
    add_title(s, "研究背景与问题", "传统传感器存在响应滞后，常规深度网络又难以低成本部署")
    add_bullets(s, [
        "火灾突发性强、蔓延速度快，早期识别直接影响预警时效。",
        "感温、感烟等传感器受安装位置、通风、粉尘和水汽影响，容易延迟或误报。",
        "基于图像的识别能提供现场画面，但复杂背景下火焰、烟雾、正常场景易混淆。",
        "大型 CNN 参数量和计算量较大，不适合资源受限的边缘端长期运行。"
    ], 60, 130, 512, 240, size=18)
    add_picture(s, "基于深度学习的火灾识别.png", 608, 136, 290, 210)
    add_box(s, 600, 375, 306, 72, fill=rgb(255, 248, 240), line=rgb(245, 205, 166), radius=True)
    add_text(s, "核心矛盾", 620, 389, 86, 24, size=16, color=ORANGE, bold=True)
    add_text(s, "提升复杂场景识别能力，同时保持模型轻量化。", 706, 389, 250, 32, size=14, color=INK)

    # 4 method overview
    s = slides[3]
    add_title(s, "总体方法", "以 GhostNetV1 为轻量主干，加入 ECA 注意力和可学习多尺度池化")
    add_flow(s, ["输入图像\n224x224", "GhostNetV1\n轻量主干", "ECA\n通道重标定", "MultiScaleGAP\n1x1/2x2/4x4", "四分类输出"], 54, 154, 858, TEAL)
    add_picture(s, "火灾识别模型整体结构.png", 84, 270, 360, 180)
    add_bullets(s, [
        "Ghost 模块用低成本线性操作生成补充特征，减少参数和计算量。",
        "ECA 嵌入部分 GhostBottleneck，增强火焰、烟雾关键通道响应。",
        "多尺度池化融合不同空间尺度统计信息，改善小火点和大面积烟雾表达。"
    ], 506, 282, 370, 150, size=16)

    # 5 modules
    s = slides[4]
    add_title(s, "关键改进模块", "两个改动都围绕轻量化目标设计，避免让分类头明显变重")
    add_box(s, 60, 132, 410, 310, fill=WHITE, line=LINE, radius=True)
    add_text(s, "ECA 高效通道注意力", 82, 150, 360, 28, size=19, color=RED, bold=True)
    add_picture(s, "ECA新的.png", 92, 192, 300, 120)
    add_bullets(s, ["无全连接降维，保留通道信息", "一维卷积完成局部跨通道交互", "相比基础模型仅增加 31 个参数"], 84, 322, 340, 92, size=15)
    add_box(s, 520, 132, 380, 310, fill=WHITE, line=LINE, radius=True)
    add_text(s, "可学习多尺度全局池化", 542, 150, 330, 28, size=19, color=TEAL, bold=True)
    add_flow(s, ["1x1", "2x2", "4x4", "加权融合"], 548, 220, 300, TEAL)
    add_bullets(s, ["融合全局语义与局部统计", "只新增 3 个尺度权重", "输出仍为 960 维，不增加后续全连接输入维度"], 544, 322, 322, 100, size=15)

    # 6 data training
    s = slides[5]
    add_title(s, "数据集与训练设置", "构建火焰、火焰烟雾并存、烟雾、正常四分类数据集")
    add_metric(s, "火焰", "4295", 72, 134, 150, RED)
    add_metric(s, "火焰+烟雾", "3409", 262, 134, 170, ORANGE)
    add_metric(s, "烟雾", "1092", 472, 134, 150, TEAL)
    add_metric(s, "正常", "1043", 662, 134, 150, BLUE)
    add_box(s, 72, 270, 350, 170, fill=WHITE, line=LINE, radius=True)
    add_text(s, "训练配置", 94, 288, 160, 28, size=18, bold=True)
    add_bullets(s, ["PyTorch 深度学习框架", "输入尺寸：224 x 224", "Batch size：64", "训练轮数：120", "优化器：AdamW"], 96, 326, 280, 102, size=15)
    add_box(s, 508, 270, 340, 170, fill=WHITE, line=LINE, radius=True)
    add_text(s, "实验目标", 530, 288, 160, 28, size=18, bold=True)
    add_bullets(s, ["统一训练条件下比较 6 组模型", "从准确率和参数量评价模块贡献", "验证 ECA 与多尺度池化的互补效果"], 532, 326, 280, 96, size=15)

    # 7 results
    s = slides[6]
    add_title(s, "消融实验结果", "ECA-GhostNetV1-MU 取得六组实验中的最高测试准确率")
    data = [
        ("GhostNetV1", 75.38),
        ("GhostNetV1-MU", 76.29),
        ("SE-GhostNetV1", 75.68),
        ("SE-GhostNetV1-MU", 76.19),
        ("ECA-GhostNetV1", 77.20),
        ("ECA-GhostNetV1-MU", 78.82),
    ]
    add_bar_chart(s, data, 70, 128, 585, 270, 80.0, RED)
    add_metric(s, "相对基础模型提升", "+3.44pp", 690, 148, 190, RED)
    add_metric(s, "ECA + MU 后测试准确率", "78.82%", 690, 258, 190, TEAL)
    add_text(s, "结论：ECA 更适合 GhostNetV1 这类轻量网络；多尺度池化进一步提升未见样本上的泛化表现。", 76, 440, 790, 34, size=16, color=INK, bold=True)

    # 8 params
    s = slides[7]
    add_title(s, "模型规模对比", "本文综合模型只增加 34 个参数，保持边缘部署友好")
    rows = [
        ("GhostNetV1", "2,402,764", "0", "基础模型"),
        ("GhostNetV1-MU", "2,402,767", "+3", "多尺度池化"),
        ("SE-GhostNetV1", "3,906,632", "+1,503,868", "SE 注意力"),
        ("ECA-GhostNetV1", "2,402,795", "+31", "ECA 注意力"),
        ("ECA-GhostNetV1-MU", "2,402,798", "+34", "本文模型"),
    ]
    x, y = 64, 138
    widths = [250, 170, 180, 250]
    headers = ["模型", "参数量", "增量", "说明"]
    cx = x
    for i, h in enumerate(headers):
        add_box(s, cx, y, widths[i], 36, fill=rgb(43, 54, 68), line=rgb(43, 54, 68))
        add_text(s, h, cx + 4, y + 7, widths[i] - 8, 18, size=13, color=WHITE, bold=True, align=2)
        cx += widths[i]
    for r, row in enumerate(rows):
        yy = y + 36 + r * 46
        fill = rgb(255, 242, 239) if r == len(rows) - 1 else WHITE
        cx = x
        for c, val in enumerate(row):
            add_box(s, cx, yy, widths[c], 46, fill=fill, line=LINE)
            add_text(s, val, cx + 6, yy + 11, widths[c] - 12, 18, size=13, color=RED if r == len(rows) - 1 else INK, bold=(r == len(rows) - 1), align=2 if c in [1, 2] else 1)
            cx += widths[c]
    add_text(s, "ECA 避免 SE 的全连接降维/升维结构；MultiScaleGAP 采用加权融合而不是通道拼接，因此参数增量极小。", 80, 438, 780, 36, size=15, color=MUTED)

    # 9 system
    s = slides[8]
    add_title(s, "原型系统实现", "完成边缘推理、结果上传、后端存储与页面展示的闭环验证")
    add_picture(s, "新系统.png", 72, 124, 390, 240)
    add_flow(s, ["边缘端\ninfer.py", "MQTT/HTTP\n结果传输", "后端\nserver.py", "SQLite\n数据存储", "Web\n前端展示"], 508, 160, 360, TEAL)
    add_bullets(s, [
        "边缘端加载 ECA-GhostNetV1-MU，输出类别、置信度与推理耗时。",
        "MQTT 传输轻量 JSON 结果，HTTP 上传告警图片。",
        "后端完成订阅、解析、入库和接口服务，前端查看历史记录与识别结果。"
    ], 520, 306, 344, 116, size=15)

    # 10 conclusion
    s = slides[9]
    add_box(s, 0, 0, 960, 540, fill=rgb(36, 44, 56), line=rgb(36, 44, 56))
    add_text(s, "总结与展望", 70, 52, 360, 52, size=31, color=WHITE, bold=True)
    add_box(s, 70, 132, 390, 274, fill=rgb(47, 58, 73), line=rgb(47, 58, 73), radius=True)
    add_text(s, "主要结论", 94, 154, 160, 28, size=20, color=WHITE, bold=True)
    add_bullets(s, [
        "提出 ECA-GhostNetV1-MU 轻量化火灾识别模型。",
        "测试准确率 78.82%，相对基础模型提升 3.44 个百分点。",
        "仅增加 34 个参数，具备边缘端部署潜力。",
        "原型系统验证了从推理到前端展示的应用流程。"
    ], 94, 198, 330, 150, size=16, color=rgb(230, 235, 240))
    add_box(s, 520, 132, 350, 274, fill=rgb(47, 58, 73), line=rgb(47, 58, 73), radius=True)
    add_text(s, "后续工作", 544, 154, 160, 28, size=20, color=WHITE, bold=True)
    add_bullets(s, [
        "扩充复杂光照、遮挡、小目标和不同烟雾浓度样本。",
        "补充精确率、召回率、F1、混淆矩阵和推理速度评估。",
        "在真实摄像头或嵌入式硬件上测试长期稳定性。"
    ], 544, 198, 300, 126, size=16, color=rgb(230, 235, 240))
    add_text(s, "谢谢各位老师，请批评指正", 0, 458, 960, 40, size=24, color=WHITE, bold=True, align=2)

    for i, s in enumerate(slides, 1):
        if i not in (1, 10):
            add_footer(s, i)

    NOTES.write_text(
        """本科答辩PPT 5分钟讲解稿

1. 题目页（约15秒）
各位老师好，我的论文题目是《基于 ECA-GhostNet 与多尺度特征融合的火灾识别方法》。本研究主要关注火灾图像识别中准确率、模型规模和边缘部署之间的平衡问题。

2. 汇报脉络（约20秒）
我将从研究背景、方法设计、数据与训练、实验结果、系统实现以及总结展望几个方面进行汇报，重点说明本文模型为什么这样改，以及改进后带来的效果。

3. 研究背景与问题（约35秒）
火灾具有突发性强、蔓延速度快的特点，传统感温、感烟探测容易受安装位置、通风、粉尘和水汽影响，可能出现响应滞后或误报。图像识别能够提供现场视觉信息，但复杂背景下火焰、烟雾和正常场景容易混淆。同时，常规深度网络参数量较大，不适合资源受限的边缘端长期运行。因此本文的核心目标是在保持轻量化的同时提升火灾图像识别能力。

4. 总体方法（约40秒）
本文以 GhostNetV1 作为基础主干网络。GhostNet 通过少量标准卷积生成本征特征，再用低成本线性操作生成补充特征，从而降低参数量。本文在部分 GhostBottleneck 中加入 ECA 高效通道注意力，用于增强火焰和烟雾关键通道特征；同时在分类头前加入 MultiScaleGAP，从 1x1、2x2、4x4 三个尺度融合统计信息，最后完成四分类输出。

5. 关键改进模块（约45秒）
第一个改进是 ECA 注意力。它不使用 SE 中的全连接降维和升维，而是通过一维卷积建模局部跨通道交互，因此参数增量很小，并且能更好保留通道信息。第二个改进是可学习多尺度全局池化。火焰可能是小区域，烟雾又可能大面积扩散，单一全局池化容易平均掉局部判别信息。本文用三个尺度的池化结果加权融合，只增加 3 个尺度权重，输出维度仍保持不变。

6. 数据集与训练设置（约30秒）
实验构建了四类数据：火焰 4295 张，火焰烟雾并存 3409 张，烟雾 1092 张，正常场景 1043 张。训练基于 PyTorch，输入图像大小为 224x224，batch size 为 64，训练 120 轮，优化器使用 AdamW。为了验证模块贡献，本文设计了六组消融模型进行统一对比。

7. 消融实验结果（约50秒）
基础 GhostNetV1 的测试准确率为 75.38%。加入多尺度池化后提升到 76.29%。单独加入 ECA 后达到 77.20%，明显优于 SE 版本。最终的 ECA-GhostNetV1-MU 测试准确率达到 78.82%，比基础模型提升 3.44 个百分点，是六组实验中最好的结果。这说明 ECA 注意力和多尺度池化具有互补作用，前者增强通道选择，后者补充不同空间尺度的统计信息。

8. 模型规模对比（约35秒）
从参数量看，基础 GhostNetV1 为 2,402,764 个参数。SE 注意力版本增加了约 150 万参数，而 ECA 版本只增加 31 个参数；最终 ECA-GhostNetV1-MU 只比基础模型多 34 个参数。也就是说，本文模型在提升准确率的同时，基本没有破坏 GhostNetV1 的轻量化优势。

9. 原型系统实现（约35秒）
为了验证应用流程，本文实现了一个火灾识别原型系统。边缘端负责模型加载和推理，输出类别、置信度和推理耗时；结果通过 MQTT 以 JSON 形式上传，告警图片通过 HTTP 上传；后端负责接收、解析、存储到 SQLite，并提供前端页面展示历史记录和识别结果。这个系统验证了算法从模型到应用链路的可行性。

10. 总结与展望（约35秒）
总体来说，本文提出了 ECA-GhostNetV1-MU 模型，在测试集上达到 78.82% 准确率，相比基础模型提升 3.44 个百分点，并且只增加 34 个参数，具备边缘部署潜力。不足之处是数据集对复杂光照、遮挡、小目标和不同烟雾浓度的覆盖还不够，评价指标也需要进一步补充。后续会加入精确率、召回率、F1、混淆矩阵和真实边缘设备测试。我的汇报结束，谢谢各位老师。
""",
        encoding="utf-8",
    )

    pres.SaveAs(str(OUT))
    pres.Close()
    try:
        ppt.Quit()
    except AttributeError:
        pass


if __name__ == "__main__":
    create()
