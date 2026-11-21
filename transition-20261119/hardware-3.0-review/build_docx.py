
# -*- coding: utf-8 -*-
import os
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

OUT = r"C:\AITOY_NEW\Second_Generation\transition-20261119\hardware-3.0-review\二代AI机芯3.0_硬件修改建议_20261119.docx"

INK = RGBColor(0x1A, 0x1F, 0x26)
ACC = RGBColor(0x0F, 0x5E, 0xA8)
MUT = RGBColor(0x5B, 0x66, 0x73)
RED = RGBColor(0xB3, 0x26, 0x1E)

doc = Document()
sec = doc.sections[0]
sec.page_width = Cm(21.0); sec.page_height = Cm(29.7)
sec.top_margin = Cm(2.0); sec.bottom_margin = Cm(2.0)
sec.left_margin = Cm(2.1); sec.right_margin = Cm(2.1)

st = doc.styles['Normal']
st.font.name = 'Microsoft YaHei'
st.font.size = Pt(10.5)
st.font.color.rgb = INK
st.element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')
st.paragraph_format.space_after = Pt(3)
st.paragraph_format.line_spacing = 1.25

def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement('w:shd'); sh.set(qn('w:val'), 'clear')
    sh.set(qn('w:color'), 'auto'); sh.set(qn('w:fill'), hexcolor)
    tcPr.append(sh)

def celltext(cell, text, bold=False, size=9, color=None):
    cell.text = ''
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.line_spacing = 1.1
    r = p.add_run(text)
    r.font.size = Pt(size); r.bold = bold
    r.font.name = 'Microsoft YaHei'
    r._element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')
    if color is not None:
        r.font.color.rgb = color

def h1(text, num=None):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14); p.paragraph_format.space_after = Pt(5)
    r = p.add_run((num + '　' if num else '') + text)
    r.bold = True; r.font.size = Pt(13); r.font.color.rgb = ACC
    r.font.name = 'Microsoft YaHei'
    r._element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')
    pb = OxmlElement('w:pBdr'); bt = OxmlElement('w:bottom')
    bt.set(qn('w:val'), 'single'); bt.set(qn('w:sz'), '6')
    bt.set(qn('w:space'), '2'); bt.set(qn('w:color'), 'C9D6E4')
    pb.append(bt); p._p.get_or_add_pPr().append(pb)
    return p

def para(text, size=10.5, bold=False, color=None, before=0, after=3, indent=0):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(before); p.paragraph_format.space_after = Pt(after)
    if indent: p.paragraph_format.left_indent = Cm(indent)
    r = p.add_run(text)
    r.font.size = Pt(size); r.bold = bold
    r.font.name = 'Microsoft YaHei'
    r._element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')
    if color is not None: r.font.color.rgb = color
    return p

def bullet(text, size=10.5):
    p = doc.add_paragraph(style='List Bullet')
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.2
    r = p.add_run(text); r.font.size = Pt(size)
    r.font.name = 'Microsoft YaHei'
    r._element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')
    return p

_NUM = {'n': 0}

def reset_number():
    _NUM['n'] = 0

def numbered(text, size=10.5):
    _NUM['n'] += 1
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Cm(0.85)
    pf.first_line_indent = Cm(-0.85)
    pf.space_after = Pt(2)
    pf.line_spacing = 1.2
    r = p.add_run('%d. ' % _NUM['n'])
    r.font.size = Pt(size); r.bold = True; r.font.color.rgb = ACC
    r.font.name = 'Microsoft YaHei'
    r._element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')
    r2 = p.add_run(text); r2.font.size = Pt(size)
    r2.font.name = 'Microsoft YaHei'
    r2._element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')
    return p

def table(headers, rows, widths, size=9, headfill='EAF0F6'):
    total = 16.6
    s = sum(widths)
    widths = [w * total / s for w in widths]
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = 'Table Grid'
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    tblPr = t._tbl.tblPr
    lay = OxmlElement('w:tblLayout'); lay.set(qn('w:type'), 'fixed'); tblPr.append(lay)
    tw = OxmlElement('w:tblW'); tw.set(qn('w:type'), 'dxa'); tw.set(qn('w:w'), str(int(total / 2.54 * 1440)))
    tblPr.append(tw)
    for i, h in enumerate(headers):
        c = t.rows[0].cells[i]
        celltext(c, h, bold=True, size=size)
        shade(c, headfill)
        c.width = Cm(widths[i])
        t.columns[i].width = Cm(widths[i])
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            celltext(cells[i], v, size=size)
            cells[i].width = Cm(widths[i])
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t

def code(text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4); p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.left_indent = Cm(0.3)
    pPr = p._p.get_or_add_pPr()
    sh = OxmlElement('w:shd'); sh.set(qn('w:val'), 'clear')
    sh.set(qn('w:color'), 'auto'); sh.set(qn('w:fill'), 'F2F5F8')
    pPr.append(sh)
    r = p.add_run(text)
    r.font.name = 'Consolas'; r.font.size = Pt(9)
    r._element.rPr.rFonts.set(qn('w:eastAsia'), 'Consolas')

# ---------------- 封面标题 ----------------
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.LEFT
r = p.add_run('二代 AI 机芯 3.0 硬件修改建议')
r.bold = True; r.font.size = Pt(20); r.font.color.rgb = INK
r.font.name = 'Microsoft YaHei'
r._element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')

p = doc.add_paragraph()
r = p.add_run('提出方：软件 / 固件侧　　日期：2026-11-19　　版本：V1.0（决策版）')
r.font.size = Pt(9); r.font.color.rgb = MUT
r.font.name = 'Microsoft YaHei'
r._element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')

p = doc.add_paragraph()
r = p.add_run('依据：AI机芯_3.0.epro2（网表 76 网络 / 115 器件 / 49 行 BOM）、BOM_Board1_PCB1_2026-11-19、'
              'InteractiveBOM_PCB1_2026-11-19。只读分析，未上电实测；电流、效率、续航为器件手册典型值估算，结论以实板回测为准。')
r.font.size = Pt(9); r.font.color.rgb = MUT
r.font.name = 'Microsoft YaHei'
r._element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')

# ---------------- 一、结论 ----------------
h1('结论摘要', '一、')
para('3.0 已把 2.0 的三个 P0 全部修掉——升压功率不足（U5 改 TPS61023 3 A）、无电池保护（加 XB7608AJ）、'
     '无 NTC 导致永久拒充（板载 10 k B3950，允许充电窗口约 1–45 °C）——方案方向正确，建议作为 EVT 基线。', after=4)
para('本单只列四类结论：', after=2)
bullet('必改 3 项（本版动，物料成本约 0.2 元，全部为电源开关与充电体验）')
bullet('建议改 2 项（成本几毛，属余量与可用性）')
bullet('请确认 1 项（疑似误放的电阻）')
bullet('本轮不改 6 项（评估后不影响使用），下一代再议 4 项')
para('软件侧已同步承担 3 条配套策略（TF 只读、状态写片内 flash、边充限幅），因此本版不需要为"拨开关写坏卡"增加掉电预警电路。', before=2)

# ---------------- 二、必改 ----------------
h1('必改（3 项）', '二、')
table(
    ['编号', '项目', '现状（依据）', '建议改法', '原因与风险'],
    [
        ['M1', '电源开关栅极软启动',
         'SW4（MSK12CO2）把 Q3（AO3419）栅极直接短接到 GND，栅极仅有 R10 5.1 k 上拉，无电容。',
         '① Q3 栅极—源极（栅极—VBAT）增加 100 nF / ≥16 V / 0402；② 开关与栅极之间串 4.7 kΩ / 0402。',
         '合闸时 Q3 以 140 mΩ 直接给 C29 100 µF 及 C8/C1 等约 150 µF 充电，浪涌可达十几安、持续数十微秒，'
         '有概率误触发 XB7608AJ 的短路保护，表现为"拨了不开机、要拨两次"。加 100 nF 后开机电平建立约 0.5 ms，'
         '涌流降到 1–2 A；4.7 k 同时抑制外引长线的接触抖动与 ESD 注入。'],
        ['M2', 'SW4 位置改为外接开关 2P 座',
         'SW4 为板载 SMD 拨动开关，成品需外引到玩偶表面。',
         '取消 SW4 贴装，同位置改焊 MX1.25 2P 卧贴座（与电池座 U11 同料号 C7430468，BOM 复用）；'
         '座旁就近放置 M1 的 100 nF 与 4.7 k；可选加一颗对地 ESD 管（ESD5V0D / SOD-523）。'
         '接口定义：pin1 = 栅极节点，pin2 = GND。',
         '① 外接线零外围，直接插 2P 拨动或船型开关即可，不需要用户额外串电阻；'
         '② 不做"板上开关与外接开关并联"，避免板上开关忘记拨 OFF 使外接开关失效；'
         '③ 产线测试用短接线帽短接即可上电。'],
        ['M3', '充电电流 400 → 600 mA',
         'R12 = 3 kΩ，I_bat ≈ 400 mA；3000 mAh 充满约 9 h。',
         'R12 改 2 kΩ（约 600 mA）；若需 700 mA 用 1.7 kΩ。',
         '3000 mAh 充满由约 9 h 降到约 6 h，用户体感差异明显。TP4056 自带热调节，600 mA 下需实测 ESOP-8 温升。'],
    ],
    widths=[1.2, 3.0, 4.2, 5.2, 6.0])

# ---------------- 三、建议改 ----------------
h1('建议改（2 项，成本极低）', '三、')
table(
    ['编号', '项目', '现状（依据）', '建议改法', '原因'],
    [
        ['S1', '充电指示灯改色',
         'LED2 ← R5 1 k ← TP4056 脚 6（STDBY#，充满）；LED3 ← R6 1 k ← TP4056 脚 7（CHRG#，充电中）；'
         'LED1/2/3 均为 GL0603UG01 翠绿。',
         'LED3 改红色 0603（充电中），LED2 保持绿（充满）。',
         '这两颗灯由 TP4056 开漏脚直接驱动，MCU 不参与，软件无法改变颜色或闪烁。同色导致"充电中"与"已充满"'
         '无法区分，家长只能靠猜。改一颗料即解决，硬件改一行、软件零改。'],
        ['S2', 'D4 换 SS34（余量项）',
         'D4 = SS14F（1 A / 40 V），VBUS → 5 V。',
         '改 SS34（3 A / 40 V，SMA）。',
         '插 USB 边充边放时整机电流经它，平均约 0.5 A、峰值 1.2 A（毫秒级）。按 Ifsm 计算 SS14F 实际可承受，'
         '但平均电流贴额定、无余量；SS34 同价，建议加余量。属"可不改"的保守项。'],
    ],
    widths=[1.2, 3.0, 4.6, 4.0, 5.8])

# ---------------- 四、请确认 ----------------
h1('请硬件确认（1 项）', '四、')
table(
    ['编号', '项目', '现状（网表证据）', '影响', '建议'],
    [
        ['C1', 'R37 400 Ω 是否为误放',
         'R37（400 Ω / 0.1% 薄膜）与 R7（400 mΩ）并联，跨接在 VBUS 与 TP4056 VCC 之间'
         '（R37 pin1 = TP4056 VCC 网络，pin2 = VBUS）。',
         '正常充电时经 R37 白耗约 0.4–3 mA（极端状态可达 12 mA）；且它并联在 R7 上，基本抵消了 R7 的作用。',
         '请确认设计意图。若为误放，建议删除 R37、保留 R7。'],
    ],
    widths=[1.2, 3.0, 6.0, 5.0, 4.0])

# ---------------- 五、本轮不改 ----------------
h1('本轮不改（6 项，评估后不影响使用）', '五、')
table(
    ['项目', '当前状态', '不改的理由'],
    [
        ['R10 栅极漏电', '5.1 k 上拉，开机时持续漏约 0.73 mA', '仅开机时存在，2500 mAh 约合 140 天，实际无感；改大影响开关速度。'],
        ['两级变换效率', 'VBAT→5 V（约 0.92）→3.3 V（约 0.88），等效约 0.81', '3V3 经 5 V 才能兼容 USB 供电，属架构选择；改 buck-boost 需重排电源树，收益 10–15% 续航，不值本版改动。'],
        ['无电量计', 'BAT_SENSE 100 k / 100 k 半分压 + ADC', '够做 3.4 V 低电提示与自动关机保护，产品不需要百分比显示。'],
        ['麦克风偏置直取 3V3', 'R3 2.2 k + C13 10 µF，fc ≈ 7 Hz', '滤波充分，等实测底噪再定；不预先改。'],
        ['扩展料上料费', 'LCSC 扩展料较多，一次性约 $135–145', '商务问题，交采购与产线评估，不属于设计缺陷。'],
        ['灯板 1N4007 压降', '灯板供电约 4.2 V（USB 时约 3.9 V）', '已确认接受灯板亮度略降。附带收益：数据门限降到 2.94 V，3.3 V 直驱余量 0.36 V，'
         '电平转换芯片可省。建议保留 R43 330 Ω 串阻，可选加数据线 TVS。'],
    ],
    widths=[3.4, 6.0, 8.2])

# ---------------- 六、下一代 ----------------
h1('留待下一代（4 项）', '六、')
bullet('无 RTC：本版用"出厂设日期 + NVS 记账"替代；下一代加 PCF8563（与 ES8311 共用 I²C 总线）。')
bullet('Type-C 无 D+/D−：本版接受，升级与取日志拆机走 H2 六针 UART；下一代补 D+/D− 或 pogo pin。')
bullet('单模拟麦、无 AEC：本版单麦 + 结构减震；下一代评估双麦 + 回声参考。')
bullet('电池座 MX1.25 仅 1 A 额定：本版保留，但要求线材 24 AWG、软件限幅、实测满音量 30 分钟后端子温升 < 20 K；下一代改 2 A 级（XH2.54 或 2.0 mm 2P）。')
para('另建议下一代把 2.0 的电源保持电路加回来：IO16 → 1 k → 2N7002 漏极接 Q3 栅极，实现按键开关机、'
     '"先落盘再断电"的优雅关机与开关位置回读；此时外接开关改用 3P 1.25 座（GND / GATE / 开关回读）。', before=2)

# ---------------- 七、软件配套 ----------------
h1('软件侧已承担的配套（说明硬件无需做掉电预警）', '七、')
reset_number()
numbered('TF 卡全程只读挂载，固件不调用任何写接口，硬断电不会破坏 FAT32 分区。')
numbered('可写状态（音量、上次播放位置、日期记账、校准值）全部写入片内 flash 的 NVS；NVS 采用页 + CRC + 原子拷贝，'
         '掉电最多丢最后一次更新，不会损坏整个分区。')
numbered('运行日志写入片内 flash 的环形区，不落 TF。')
numbered('检测到 USB 在线（IO38）时把音量限到 30% 以内，使系统电流低于 200 mA@5 V，保证"家长边充边玩"时电池仍能净充；'
         '同时进入静默充电模式（只亮灯、不发声、功放保持关断）。')
numbered('灯板（IO47）与 LED1（IO48）用于充电、待机与故障指示，与 S1 的硬件红绿灯互补。')

# ---------------- 八、外接开关接口 ----------------
h1('外接电源开关接口（建议方案）', '八、')
para('电路（与 3.0 现有 Q3 高边开关完全兼容，只增两个 0402 器件与一个 2P 座）：', after=2)
code('VBAT --- R10 5.1k ---+--- Q3.G (AO3419)\n'
     '                      |\n'
     '                      +--- 100nF/16V --- VBAT     <= 新增（栅-源）\n'
     '                      |\n'
     '                      +--- 4.7k ---------- 2P座 pin1\n'
     '                                            2P座 pin2 --- GND\n'
     '\n'
     '外接：2P 拨动/船型开关（SPST 自锁），ON = 短接 pin1-pin2 = Q3 导通 = 开机')
para('外接开关选型要求：', after=2, bold=True)
table(
    ['项目', '要求'],
    [
        ['开关形式', '单刀单掷（SPST）自锁拨动或船型。不要用瞬时按钮：本版无保持电路，松手即断电。'],
        ['触点材料', '镀金或银合金。微安级干电路下锡触点易氧化发黑，表现为"要拨好几次才开机"。'],
        ['额定', '≥50 mA / 12 V（实际电流为微安级，额定仅作寿命与绝缘参考）。'],
        ['机械寿命', '≥1 万次。'],
        ['线材', '≤200 mm、双绞、24–26 AWG；远离喇叭（BTL 2 W）与灯板数据线，必要时串磁珠。'],
        ['机械固定', '进出线需应力释放；儿童可触时加防误触护圈或凹槽。'],
        ['失效方向', '断线 = 关不掉机（安全方向）；线间短接 = 常开耗电。两种均不会"自己开机"。'],
    ],
    widths=[3.0, 14.6])

# ---------------- 九、电源预算 ----------------
h1('电源预算（供电池与热设计参考）', '九、')
table(
    ['轨 / 项目', '平均', '峰值', '说明'],
    [
        ['3V3', '约 180 mA', '约 455 mA', 'S3 + TF + ES8311，按手册估算'],
        ['5 V（功放 + 3V3 + 灯板）', '约 460–500 mA', '约 1.67 A', '功放满音 1.25 A + 3V3 折 0.34 A + 灯板 0.06 A'],
        ['电池侧', '约 0.75 A', '约 2.4–2.5 A', '5 V 功率 ÷（3.7 V × 0.9）'],
        ['续航（2500 mAh）', '中等音量约 9 h', '满音约 3.2 h', '3000 mAh：约 10.8 h / 约 3.9 h'],
        ['充电时间', '400 mA：2500/3000/3500 mAh 约 7.5 / 9 / 10.5 h', '600 mA：约 5 / 6 / 7 h', 'M3 改后的收益'],
    ],
    widths=[4.0, 5.4, 4.2, 4.0])
para('TPS61023 在 3.6 V 输入下 5 V 输出能力约 1.5 A，满音量 1.67 A 峰值在低电量时会贴限，'
     '软件须把最大音量标定到 5 V 峰值 ≤1.2 A（已列入固件验收）。', size=9.5, color=MUT)

# ---------------- 十、采购 ----------------
h1('采购规格（供应链按此下单）', '十、')
para('电池（3.0 已有板载 NTC 与保护，电池包不再需要 NTC 三线）', bold=True, after=2)
bullet('规格：1S 锂聚合物，标称 3.7 V，充电截止 4.2 V，容量 2500–3500 mAh，放电能力 ≥3 A。')
bullet('端子：MX1.25 2P，红线=正、黑线=负（黑线接 BAT_N），线长 80–120 mm，24–26 AWG。')
bullet('建议选带 PCM 保护板的成品包（与板载 XB7608AJ 双保险），并预审 UN38.3 / IEC62133 / MSDS。')
bullet('搜索词：3.7V 2500mAh 103450 带保护板 MX1.25 2P；3.7V 3000mAh 锂聚合物 906090 保护板 2P 1.25；'
       '1S 锂电 3500mAh 804060 PCM 3A；3.7V 3000mAh LiPo pouch battery PCM MX1.25 2pin。')
para('TF 卡', bold=True, before=6, after=2)
bullet('规格：microSDHC 8 GB（主力）/ 16 GB（宽裕），FAT32，Class 10 / U1，工业级 -25–85 °C。')
bullet('容量核算：现役库 1.04 GB；1000 篇故事 + 240 首 BGM 全 WAV 约 3.28 GB（4 GB 卡仅剩约 70 MB）；'
       '转 128 kbps AAC 约 1.35 GB。')
bullet('搜索词：SanDisk Industrial microSDHC 8GB；Kingston Industrial microSD 8GB；工业级 TF 卡 8G FAT32 Class10。')

# ---------------- 十一、验证 ----------------
h1('上板验证要点（按顺序，每步有止损点）', '十一、')
reset_number()
ordered = [
    '电源链单独上电：VBAT 3.7 V，5 V 轨加 1.2 A 假负载要求 ≥4.85 V；3V3 加 0.5 A 假负载。',
    '合闸测试：示波器看 VBAT 跌落与 5 V 上升沿，确认 M1 生效（上升沿 0.3–1 ms），拨动 200 次无异常。',
    '充电专项：600 mA 下测 TP4056 与电池端子温升；NTC 读数与环境温度对比；插 USB 且开关 ON 时测电池净电流。',
    '音频：16 kHz 录音 10 s 测底噪；24 kHz 放音 1 kHz 测 THD+N；PA_EN 时延与静音底噪。',
    'TF：8 / 16 GB 各 3 张，插拔 200 次，只读挂载连续读取 30 min。',
    '整机：满音量 30 min 测电池侧峰值与端子温升；硬拨断电 100 次后校验 TF 与 NVS 完整性。',
    '安全：端子拉力、灯板线束弯折、卡座与排针不可拆、跌落。',
]
for s in ordered:
    numbered(s)

# ---------------- 十二、回执 ----------------
h1('请硬件回执', '十二、')
table(
    ['编号', '项目', '结论（同意 / 需讨论 / 不同意）', '备注或替代方案'],
    [
        ['M1', '栅源 100 nF + 串 4.7 k', '', ''],
        ['M2', 'SW4 位改 2P 1.25 外接座（含 ESD 管可选）', '', ''],
        ['M3', 'R12 改 2 k（充电 600 mA）', '', ''],
        ['S1', 'LED3 改红色（充电中）', '', ''],
        ['S2', 'D4 改 SS34', '', ''],
        ['C1', 'R37 400 Ω 是否为误放', '', ''],
        ['—', '电池座是否改 2 A 级（本版可不动）', '', ''],
    ],
    widths=[1.4, 7.0, 5.2, 4.0])

p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(12)
r = p.add_run('附：完整分析见 transition-20261119/hardware-3.0-review/HARDWARE_3.0_REVIEW.md（逐项对照、网表证据、'
              '电源预算与电池/TF 采购规格）。本单结论以实板回测为准。')
r.font.size = Pt(8.5); r.font.color.rgb = MUT
r.font.name = 'Microsoft YaHei'
r._element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')

doc.save(OUT)
print("SAVED", os.path.getsize(OUT))
