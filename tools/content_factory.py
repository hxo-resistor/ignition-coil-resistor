#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""content_factory.py — 内容工厂：选题 → 差异化中文长文 + 海外社交文案 + Hashtags

设计目标（根治「通稿」）：
    1. 每个选题都有独立的痛点、参数、公式、场景、误区，正文彼此差异化。
    2. 国内：中文长文（官网/知乎）+ 图文笔记（小红书）。
    3. 海外：英文长文（LinkedIn/Medium）+ 英文短文（X ≤280 字）+ 精准 Hashtags。
    4. 一次性产出统一的「同源内容」，供各平台适配器取用。

用法：
    python tools/content_factory.py --list                # 列出全部选题
    python tools/content_factory.py --slug article_ig_f   # 预览某个选题的中英文案
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

sys.path.insert(0, str(Path(__file__).resolve().parent))
import translate  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
WORK = REPO / "work"
ARTICLES = REPO / "content" / "articles"
TEMPLATE = ARTICLES / "article_pv_storage_bleeder.md"
SOCIAL_DIR = WORK / "social"

SITE = "https://www.hxo-lcr.cn"
CONTACT = "resistor@hxo-lcr.cn"

# 内贸（国内）转化配置：微信拿样 + 代理政策 + 现货/交期/技术支持
WECHAT_ID = os.environ.get("HXO_WECHAT_ID", "hxo-resistor")
AGENCY_POLICY = "诚招区域代理/经销商：价格保护、样片支持、一对一 FAE，量大可谈阶梯价"

PRODUCT_DOMESTIC = {
    "IG-C": dict(stock="常用阻值 1kΩ~20kΩ 现货", lead="现货 3 天发，定制 7~15 天", support="一对一 FAE 选型 + 免费测试报告"),
    "IG-F": dict(stock="抗振型号现货", lead="现货 3 天发，定制 7~15 天", support="一对一 FAE 选型 + 免费测试报告"),
    "IG-S": dict(stock="无感型号接受来样定制", lead="打样 7~15 天，可谈量产", support="专利无感工艺，支持 OEM/ODM"),
    "RXF": dict(stock="RXF 1W 12Ω 221℃ 现货", lead="现货 3 天发（CQC 认证）", support="过温过流方案定制"),
    "HVW": dict(stock="1W~50W 多规格现货", lead="现货 3 天发，定制 7~15 天", support="高压脉冲方案选型"),
}

# 外贸（海外）转化配置：下载 Datasheet / 填表拿样
DATASHEET_FILES = {
    "IG-C": "IG-C_Datasheet.pdf",
    "IG-F": "IG-F_Datasheet.pdf",
    "IG-S": "IG-S_Datasheet.pdf",
    "RXF": "Product_Catalog.pdf",
    "HVW": "Product_Catalog.pdf",
}

# 露脸模式：产品实拍图（仓库根目录，GitHub Pages 直接托管）
PRODUCT_IMAGES = {
    "IG-C": "product_ig_c.jpg",
    "IG-F": "product_ig_f.jpg",
    "IG-S": "product_ig_s.jpg",
    "RXF": "product_thermal_fuse.jpg",
    "HVW": "product_hvw_wirewound.jpg",
}

# 露脸模式：尺寸图 + 认证图（tools/make_tech_images.py 从 PDF 生成，发帖必带）
DIMENSION_IMAGES = {
    "IG-C": "images/tech/IG-C_dimensions.png",
    "IG-F": "images/tech/IG-F_dimensions.png",
    "IG-S": "images/tech/IG-S_dimensions.png",
    "RXF": "images/tech/RXF_dimensions.png",
    "HVW": "images/tech/HVW_dimensions.png",
}
CERT_IMAGE = "images/tech/certifications.png"

# 露脸模式：极短卡片（型号 + 核心参数 + 精准标签），中英双轨
PRODUCT_CARD = {
    "IG-C": dict(
        model="IG-C 系列", model_en="IG-C series",
        params_cn="30kV 耐压 · -55~275℃ · 1kΩ~20kΩ",
        params_en="30kV withstand · -55~275℃ · 1kΩ~20kΩ",
        tags_cn="#电阻 #电子元器件 #RoHS #点火线圈 #汽车电子",
        tags_en="#Resistor #Electronics #RoHS #IgnitionCoil #Automotive",
    ),
    "IG-F": dict(
        model="IG-F 系列", model_en="IG-F series",
        params_cn="25kV 耐压 · 抗振 +30% · 玻纤芯",
        params_en="25kV withstand · +30% vibration · glass-fiber core",
        tags_cn="#电阻 #电子元器件 #RoHS #抗振 #点火线圈",
        tags_en="#Resistor #Electronics #RoHS #Vibration #IgnitionCoil",
    ),
    "IG-S": dict(
        model="IG-S 系列", model_en="IG-S series",
        params_cn="40kV 耐压 · 350℃ · <0.1μH 无感",
        params_en="40kV withstand · 350℃ · <0.1μH non-inductive",
        tags_cn="#电阻 #电子元器件 #RoHS #无感 #汽车电子",
        tags_en="#Resistor #Electronics #RoHS #NonInductive #Automotive",
    ),
    "RXF": dict(
        model="RXF 系列", model_en="RXF series",
        params_cn="1W 12Ω · 221℃ 熔断 · CQC",
        params_en="1W 12Ω · 221℃ trip · CQC",
        tags_cn="#电阻 #电子元器件 #温度保险 #RoHS #充电器",
        tags_en="#Resistor #Electronics #ThermalFuse #RoHS #Charger",
    ),
    "HVW": dict(
        model="HVW 系列", model_en="HVW series",
        params_cn="0.1Ω~651kΩ · 1W~50W · 10kV+",
        params_en="0.1Ω~651kΩ · 1W~50W · 10kV+",
        tags_cn="#电阻 #电子元器件 #RoHS #高压 #制动电阻",
        tags_en="#Resistor #Electronics #RoHS #HighVoltage #Braking",
    ),
}


def build_card(product, region="cn"):
    """露脸卡片：型号 + 核心参数 + 拿样一句话 + 联系方式 + 精准标签 + 实拍图/尺寸图/认证图。"""
    card = PRODUCT_CARD[product]
    photo = f"{SITE}/{PRODUCT_IMAGES[product]}"
    dim = f"{SITE}/{DIMENSION_IMAGES[product]}"
    cert = f"{SITE}/{CERT_IMAGE}"
    if region == "en":
        text = (f"{card['model_en']} · {card['params_en']}\n"
                f"In stock / free samples\n"
                f"{CONTACT} | {SITE}\n"
                f"{card['tags_en']}")
    else:
        text = (f"{card['model']} · {card['params_cn']}\n"
                f"现货供应 / 免费拿样（加微信 {WECHAT_ID}）\n"
                f"{CONTACT} | {SITE}\n"
                f"{card['tags_cn']}")
    return {"product": product, "model": card["model"], "model_en": card["model_en"],
            "image": photo, "images": [photo, dim, cert], "text": text,
            "tags": card["tags_cn"] if region == "cn" else card["tags_en"]}


def build_card_roster(region="cn"):
    return [build_card(p, region) for p in PRODUCT_CARD]

# ---------------------------------------------------------------------------
# 产品线 CTA（中英，用于结尾转化）
# ---------------------------------------------------------------------------
PRODUCT_CTA = {
    "IG-C": {
        "cn": ("需要 IG-C 陶瓷芯抑制电阻？", "IG-C：30kV 耐压、-55~275℃、1kΩ~20kΩ，通用型高性价比"),
        "en": ("Need IG-C ceramic-core suppression resistors?", "IG-C: 30kV withstand, -55~275℃, 1kΩ~20kΩ, cost-effective general-purpose"),
    },
    "IG-F": {
        "cn": ("需要 IG-F 玻纤芯抗振电阻？", "IG-F：25kV 耐压、抗振提升 30%、成本更低，适合振动/成本敏感场景"),
        "en": ("Need IG-F glass-fiber anti-vibration resistors?", "IG-F: 25kV withstand, +30% vibration resistance, lower cost"),
    },
    "IG-S": {
        "cn": ("需要 IG-S 陶瓷实心无感电阻？", "IG-S：40kV 耐压、350℃ 耐温、<0.1μH 寄生电感，专利技术，赛车级方案"),
        "en": ("Need IG-S solid-ceramic non-inductive resistors?", "IG-S: 40kV withstand, 350℃, <0.1μH parasitic inductance, patented racing-grade"),
    },
    "RXF": {
        "cn": ("需要 RXF 温度保险电阻选型支持？", "RXF 1W 12Ω 221℃，CQC 认证，过温过流双保护，7-15 天交付"),
        "en": ("Need RXF thermal-fuse resistor support?", "RXF 1W 12Ω 221℃, CQC certified, over-temp + over-current protection, 7-15 day lead"),
    },
    "HVW": {
        "cn": ("需要 HVW 高阻值绕线电阻选型支持？", "HVW：0.1Ω~651kΩ、1W~50W、10kV+ 耐压、5kJ+ 脉冲，CQC/UL 双认证"),
        "en": ("Need HVW high-resistance wirewound support?", "HVW: 0.1Ω~651kΩ, 1W~50W, 10kV+ withstand, 5kJ+ pulse, CQC/UL certified"),
    },
}

# ---------------------------------------------------------------------------
# 选题差异化规格（20 题）
# 字段：num/slug/title/desc/kw/product/title_en/hook/hook_en/
#       pain(痛点)/params(参数表)/formula(公式)/scenarios(场景)/myths(误区)/
#       tags_cn/tags_en/points_en(英文要点)
# ---------------------------------------------------------------------------
TOPICS = [
    dict(num="1", slug="article_power_rating_selection", product="IG-C / IG-F / IG-S",
         title="点火线圈抑制电阻额定功率怎么选？1W/3W/5W/10W 选型陷阱与实测温升",
         desc="抑制电阻额定功率选型：从点火能量、脉冲能量、温升实测三个维度给出 1W/3W/5W/10W 选择依据，附 IG-C/IG-F/IG-S 功率对照与常见误区。",
         kw="点火线圈抑制电阻功率,抑制电阻选型,IG-C功率,点火电阻额定功率,电阻温升",
         title_en="How to Size Ignition Coil Suppression Resistor Power: 1W/3W/5W/10W Traps & Measured Rise",
         hook="选 1W 还是 5W？选小了电阻烧毁、发动机缺火，选大了成本和体积都失控。",
         hook_en="1W or 5W? Under-size it and the resistor burns; over-size it and you waste cost and space.",
         pain=["只看标称功率，忽略脉冲工况下的瞬时热冲击", "按体积最小选型，导致高温下快速老化失效", "没有实测温升，凭经验估功率裕量"],
         params=[("阻值", "1kΩ ~ 20kΩ", "按 ECU 匹配，留足公差与温漂"), ("额定功率", "1W / 3W / 5W / 10W", "取计算值 2 倍以上安全系数"), ("脉冲能量", "单次点火能量 μJ~mJ 级", "按重复频率折算平均功率"), ("温升", "< +80℃（实测）", "高温环境优先低热阻封装")],
         formula="平均功率 P_avg = E_pulse × f；选型 P_rating ≥ P_avg × 2（脉冲裕量）",
         scenarios=[("高转速点火", "高频脉冲、热量累积", "IG-F 玻纤芯抗振 + 3W 以上"), ("小型汽油机", "振动大、成本敏感", "IG-F 2W~3W"), ("赛车/高性能", "耐温要求高", "IG-S 无感陶瓷实心")],
         myths=["功率越大越好（忽略体积与成本）", "只看稳态功率、不看脉冲峰值", "阻值相同即可互换（忽略功率降额）"],
         tags_cn=["点火电阻", "选型", "功率计算"], tags_en=["#IgnitionCoil", "#Resistor", "#AutomotiveElectronics"],
         points_en=["Pulse energy, not just steady power, drives the rating", "Rule of thumb: rating ≥ 2× computed average", "Measure temperature rise; don't guess", "IG-F suits vibration/cost-sensitive; IG-S suits high-temp racing"]),

    dict(num="2", slug="article_ignition_resistor_lifespan", product="IG-C / IG-F",
         title="摩托车点火线圈抑制电阻多久换一次？寿命估算与更换判断标准",
         desc="抑制电阻寿命估算：基于 Arrhenius 模型的温度寿命、振动失效、阻值漂移判断，附万用表检测步骤与更换标准。",
         kw="点火线圈抑制电阻寿命,抑制电阻多久换,摩托车点火电阻,电阻更换标准",
         title_en="How Often to Replace Motorcycle Ignition Suppression Resistors: Life Estimate & Criteria",
         hook="摩托车突然不好点火，八成是那颗抑制电阻阻值漂了——别急着换线圈。",
         hook_en="Hard starting? It's often a drifted suppression resistor — don't rush to swap the coil.",
         pain=["不知道阻值漂移到多少就该换", "高温 + 振动下寿命远低于标称", "用错万用表档位测不准"],
         params=[("阻值漂移", "> ±5% 判定异常", "超差立即更换"), ("耐温", "-55~275℃", "决定 Arrhenius 寿命"), ("抗振", "抗振提升 30%（IG-F）", "振动场景优先"), ("寿命", "数千小时级", "温度每升 10℃ 寿命减半")],
         formula="寿命 L ≈ A · exp(Ea/kT)；温度越高寿命指数级下降",
         scenarios=[("通勤代步", "里程高、工况温和", "2~3 万公里检查一次"), ("越野/长途", "振动大", "每 1 万公里检查"), ("改装高转", "高温", "每次换季检查阻值")],
         myths=["抑制电阻永不损坏（错误）", "阻值漂移一点不影响（会致失火）", "用指针表测高阻值更准（错误）"],
         tags_cn=["摩托车", "点火电阻", "寿命"], tags_en=["#Motorcycle", "#IgnitionCoil", "#Maintenance"],
         points_en=["Check resistance drift > ±5% and replace", "Lifetime follows Arrhenius — heat is the killer", "Vibration shortens life; IG-F adds 30% margin", "Test with a proper ohmmeter, not a cheap pointer meter"]),

    dict(num="3", slug="article_charger_thermal_fuse_troubleshoot", product="RXF",
         title="充电器空载发热、待机功耗异常？RXF 温度保险电阻排查指南",
         desc="充电器空载发热与待机功耗异常排查：从 RXF 温度保险电阻的 221℃ 动作温度、保持温度、阻值漂移三方面定位故障，附检测与替换建议。",
         kw="充电器发热,RXF温度保险电阻,待机功耗异常,过温保护,充电器保护电阻",
         title_en="Charger Overheating at No-Load? RXF Thermal-Fuse Resistor Troubleshooting Guide",
         hook="充电器插着就发烫、待机还耗电？问题往往出在过温保护元件上。",
         hook_en="Charger warm even at no-load? The over-temperature protection element is often the culprit.",
         pain=["空载发热但找不到短路点", "待机功耗超标被判不合格", "过温保护误动作/不动作"],
         params=[("动作温度", "221℃", "超过即断开保护"), ("保持温度", "低于动作温度", "正常工况不动作"), ("阻值", "12Ω（1W）", "兼顾限流与低损耗"), ("响应", "过温+过流双保护", "一体化省 PCB 空间")],
         formula="热平衡：P = I²R；当环境温度 + ΔT 超过动作温度时熔断保护",
         scenarios=[("适配器待机", "空载微热", "RXF 1W 12Ω 抑制待机功耗"), ("快充满载", "发热大", "RXF 双保护防热失控"), ("过流异常", "电流尖峰", "RXF 熔断式保护")],
         myths=["保险丝能替代温度保险电阻（少了过温功能）", "温度保险电阻能复位（一次性熔断）", "发热一定是电阻坏（可能设计裕量不足）"],
         tags_cn=["充电器", "过温保护", "RXF"], tags_en=["#Charger", "#ThermalProtection", "#Fuse"],
         points_en=["No-load heat points to over-temp protection, not just shorts", "RXF trips at 221℃ and fuses on over-current", "It's one-shot — replace, don't reset", "Integrates fuse + thermal protection to save PCB space"]),

    dict(num="4", slug="article_braking_resistor_burn", product="HVW",
         title="变频器制动电阻为什么老是烧？5 种根因与 HVW 选型对策",
         desc="制动电阻反复烧毁的 5 种根因：功率裕量不足、占空比估算错误、散热不良、耐脉冲不够、接线接触电阻，附 HVW 选型对策与计算公式。",
         kw="变频器制动电阻烧毁,制动电阻选型,HVW绕线电阻,制动电阻功率,泄放电阻",
         title_en="Why VFD Braking Resistors Keep Burning: 5 Root Causes & HVW Fixes",
         hook="制动电阻一烧再烧，换大的还烧？问题多半不是功率，是占空比和耐脉冲。",
         hook_en="Braking resistors keep burning even after upsizing? It's usually duty cycle and pulse rating, not watts.",
         pain=["按铭牌功率选还是烧", "频繁制动占空比被低估", "散热空间不足导致热积累"],
         params=[("阻值", "按母线电压/制动电流算", "过低会过流跳闸"), ("功率", "1W~50W 多规格", "按制动能量与占空比算"), ("耐脉冲", "5kJ+ 单脉冲", "短时大能量场景必需"), ("耐压", "10kV+", "高母线电压平台必备")],
         formula="制动功率 P = U²/R × 占空比；选型需 P_rating ≥ P_peak × 占空比修正",
         scenarios=[("电梯/起重", "频繁制动", "HVW 大功率 + 高占空比"), ("机床主轴", "短时急停", "HVW 高脉冲耐受"), ("风电变桨", "高母线电压", "HVW 高压泄放")],
         myths=["烧了就是功率不够（忽略占空比）", "阻值越低越安全（会过流）", "绕线电阻和普通电阻一样（耐脉冲差很多）"],
         tags_cn=["变频器", "制动电阻", "HVW"], tags_en=["#VFD", "#BrakingResistor", "#IndustrialAutomation"],
         points_en=["Burning is usually duty-cycle + pulse, not just watts", "Size resistance from bus voltage and braking current", "HVW handles 5kJ+ pulses and 10kV+", "Wirewound pulse rating far exceeds generic resistors"]),

    dict(num="5", slug="article_resistance_tolerance", product="IG-C / IG-F / IG-S",
         title="点火线圈抑制电阻阻值公差 ±5% / ±10% / ±20% 对点火系统的影响",
         desc="抑制电阻阻值公差对点火系统的影响：±5%/±10%/±20% 在 EMI 抑制、点火能量、ECU 匹配上的差异，及不同场景选哪种公差。",
         kw="抑制电阻公差,点火电阻精度,±5%电阻,点火系统匹配",
         title_en="±5% vs ±10% vs ±20%: How Resistor Tolerance Affects Your Ignition System",
         hook="同一颗 5kΩ 电阻，±20% 就是 4~6kΩ——点火能量和 EMI 全都不一样了。",
         hook_en="A 5kΩ resistor at ±20% is really 4–6kΩ — that changes spark energy and EMI.",
         pain=["公差选大导致批量点火不一致", "EMI 抑制效果批次间波动", "ECU 匹配被阻值偏差打乱"],
         params=[("公差", "±5% / ±10% / ±20%", "精度越高一致性越好"), ("对点火能量", "阻值越高损耗越大", "阻值漂移影响能量"), ("对 EMI", "阻值决定抑制深度", "公差影响抑制稳定性"), ("对 ECU", "需阻值匹配", "偏差过大会报故障")],
         formula="阻值偏差 δR → 点火能量偏差 ∝ δR/R；EMI 抑制深度随 R 变化",
         scenarios=[("OEM 量产", "一致性要求高", "±5% 优先"), ("售后替换", "成本敏感", "±10% 可接受"), ("低端改装", "预算优先", "±20% 慎用于 ECU 敏感车型")],
         myths=["公差无所谓（实际影响点火一致性）", "阻值越大 EMI 越好（过大会损点火能量）", "不同公差可以混用（禁止）"],
         tags_cn=["公差", "点火电阻", "精度"], tags_en=["#Tolerance", "#IgnitionCoil", "#ECU"],
         points_en=["Tolerance directly drives batch-to-batch ignition consistency", "±5% for OEM, ±10% for aftermarket", "Higher resistance cuts EMI but saps spark energy", "Never mix tolerances on ECU-matched circuits"]),

    dict(num="6", slug="article_oscilloscope_emi_verify", product="IG-C / IG-S",
         title="如何用示波器验证点火系统 EMI 抑制效果？CISPR 25 实测方法",
         desc="用示波器与近场探头验证点火 EMI 抑制效果：CISPR 25 频段、探头布置、抑制电阻前后对比，附典型波形与判读标准。",
         kw="点火系统EMI,CISPR 25,示波器测EMI,抑制电阻效果验证",
         title_en="How to Verify Ignition EMI Suppression with an Oscilloscope: CISPR 25 Method",
         hook="加了抑制电阻 EMI 到底降了多少？一台示波器 + 近场探头就能测出来。",
         hook_en="How much did the suppression resistor actually cut EMI? An oscilloscope + near-field probe tells you.",
         pain=["无法量化抑制效果", "不知道探头怎么布置", "分不清是电阻还是布线的作用"],
         params=[("频段", "150kHz~30MHz（传导）/30MHz~1GHz（辐射）", "CISPR 25 覆盖"), ("探头", "近场 H 场/E 场探头", "贴近点火线束"), ("对比", "加/不加抑制电阻", "看峰值衰减 dB"), ("判读", "峰值下降 6~20dB", "典型有效值")],
         formula="抑制效果(dB) = 20·log(V_before / V_after)",
         scenarios=[("预研验证", "选型对比", "不同阻值 A/B 测试"), ("整改", "EMI 超标定位", "定位是辐射还是传导"), ("批量抽检", "一致性", "抽测抑制深度")],
         myths=["示波器能直接测全部频段（需频谱分析）", "探头越近越好（会饱和）", "只看峰值（要看频点分布）"],
         tags_cn=["EMI", "示波器", "CISPR25"], tags_en=["#EMI", "#CISPR25", "#Oscilloscope"],
         points_en=["Quantify suppression in dB, not by feel", "Use near-field probes on the ignition harness", "Compare with/without the resistor for the real delta", "6–20dB peak reduction is typical"]),

    dict(num="7", slug="article_bleeder_heat_dissipation", product="HVW",
         title="充电桩大功率泄放电阻散热设计：铝壳 vs 陶瓷管 vs 水泥电阻对比",
         desc="充电桩泄放电阻散热设计对比：铝壳、陶瓷管、水泥三类封装在功率、散热、耐脉冲、成本上的差异，附选型与安装要点。",
         kw="泄放电阻散热,铝壳电阻,陶瓷管电阻,水泥电阻,充电桩电阻",
         title_en="Bleeder Resistor Cooling for EV Chargers: Aluminum vs Ceramic vs Cement",
         hook="泄放电阻发烫到外壳变形？封装选错了，散热设计再努力也白搭。",
         hook_en="Bleeder overheating and deforming the case? Wrong package — cooling design can't save it.",
         pain=["大功率泄放散热难", "三种封装不知道怎么选", "安装方式影响散热寿命"],
         params=[("铝壳", "功率大、散热好", "需配合散热器/风道"), ("陶瓷管", "耐高温、耐脉冲", "体积适中"), ("水泥", "成本低", "功率/脉冲有限"), ("耐脉冲", "5kJ+", "HVW 绕线优先")],
         formula="温升 ΔT = P × R_th；需保证 T_case < 额定 × 0.8",
         scenarios=[("直流快充桩", "大功率泄放", "铝壳 + 强制风冷"), ("交流慢充", "功率中等", "陶瓷管 HVW"), ("便携充电枪", "体积受限", "高功率密度 HVW")],
         myths=["水泥电阻最划算（耐脉冲差）", "铝壳无需散热器（需导热安装）", "泄放电阻功率越大越好（占空间）"],
         tags_cn=["充电桩", "泄放电阻", "散热"], tags_en=["#EVCharger", "#BleederResistor", "#ThermalDesign"],
         points_en=["Package choice drives thermal performance", "Aluminum needs a heatsink; ceramic tolerates pulses", "HVW wirewound beats cement on pulse rating", "Keep T_case below 80% of rating"]),

    dict(num="8", slug="article_led_driver_thermal_protection", product="RXF",
         title="LED 驱动器过温保护：RXF 温度保险电阻替代普通保险丝的优势",
         desc="LED 驱动器过温保护方案：RXF 温度保险电阻相比普通保险丝的一体化、精准动作温度、过温过流双保护优势，附选型与 PCB 建议。",
         kw="LED驱动器过温保护,RXF温度保险,温度保险丝,LED驱动保护",
         title_en="LED Driver Over-Temp Protection: Why RXF Thermal-Fuse Beats a Plain Fuse",
         hook="LED 驱动器烧板，多半是过热没人管。普通保险丝只断过流，不断过温。",
         hook_en="LED drivers fry from heat nobody catches — a plain fuse only trips on over-current, not over-temperature.",
         pain=["只有过流保护、没有过温保护", "普通保险丝动作温度不可控", "体积受限放不下多个保护元件"],
         params=[("动作温度", "221℃ 精准", "替代「保险丝+热敏」组合"), ("过流", "熔断式", "与过温双保护"), ("体积", "单颗集成", "省 PCB 空间"), ("认证", "CQC", "出口合规")],
         formula="保护触发：T_junction 或 I²R 任一超限 → 熔断",
         scenarios=[("恒流驱动", "长时间高温", "RXF 过温熔断"), ("紧凑灯具", "空间受限", "RXF 单颗替代多颗"), ("出口产品", "需认证", "RXF CQC 合规")],
         myths=["保险丝就够了（没有过温）", "温度保险电阻能自复位（一次性）", "动作温度越高越好（会烧板）"],
         tags_cn=["LED驱动", "过温保护", "温度保险"], tags_en=["#LEDDriver", "#ThermalFuse", "#OverTemp"],
         points_en=["Plain fuses miss over-temperature", "RXF trips at a precise 221℃", "One part replaces fuse + thermistor", "CQC certified for export"]),

    dict(num="9", slug="article_aerospace_ignition_resistor", product="IG-S",
         title="航空/军工级点火电阻要求有哪些？IG-S 无感陶瓷实心方案解析",
         desc="航空/军工级点火电阻技术要求：40kV 耐压、350℃ 耐温、<0.1μH 无感、宽温稳定性，及 IG-S 陶瓷实心方案实现原理与测试数据。",
         kw="军工级点火电阻,航空电阻,无感电阻,IG-S,40kV电阻",
         title_en="Aerospace/Military Ignition Resistor Requirements: IG-S Solid-Ceramic Solution",
         hook="普通电阻上不了天——军工级要 40kV、350℃、还得无感，IG-S 一套搞定。",
         hook_en="Generic resistors can't fly — military needs 40kV, 350℃, and non-inductive. IG-S delivers all three.",
         pain=["高耐压与耐温难兼顾", "寄生电感在高频下劣化", "宽温环境下阻值漂移大"],
         params=[("耐压", "40kV", "远超民用"), ("耐温", "350℃", "高温环境稳定"), ("寄生电感", "<0.1μH", "无感实心"), ("温漂", "宽温稳定", "陶瓷实心结构")],
         formula="无感设计：实心陶瓷 + 非绕线结构，L < 0.1μH",
         scenarios=[("航空发动机点火", "高温高压", "IG-S 无感"), ("导弹/无人机", "轻量高可靠", "IG-S 陶瓷实心"), ("地面雷达电源", "高压脉冲", "IG-S 高耐压")],
         myths=["军工电阻就是贵（还有性能门槛）", "绕线也能做到无感（寄生电感难消）", "普通陶瓷芯可替代（耐压耐温不够）"],
         tags_cn=["军工", "航空", "无感电阻"], tags_en=["#Aerospace", "#Military", "#NonInductive"],
         points_en=["40kV + 350℃ + <0.1μH in one part", "Solid ceramic, non-wound → truly non-inductive", "Wide-temperature stability for mission-critical", "Patented racing-to-aerospace grade"]),

    dict(num="10", slug="article_servo_braking_resistor_selection", product="HVW",
         title="伺服驱动器制动电阻选型：功率、阻值、占空比的完整计算方法",
         desc="伺服制动电阻选型计算：从母线电压、电容、制动占空比推导阻值与功率，附计算公式、选型对照表与 HVW 推荐型号。",
         kw="伺服制动电阻,制动电阻计算,伺服驱动器,HVW电阻,制动电阻功率",
         title_en="Servo Braking Resistor Selection: Complete Power, Resistance & Duty-Cycle Math",
         hook="伺服急停会飞车？制动电阻选错，能量泄不掉，母线电压飙高。",
         hook_en="Servo axis runaway on e-stop? Wrong braking resistor → energy can't dump → bus voltage spikes.",
         pain=["不知道怎么算阻值和功率", "占空比估错导致过热", "母线过压报警频繁"],
         params=[("阻值", "R = U² / P_brake", "由母线电压与制动功率推导"), ("功率", "P = E × f × 占空比", "制动能量×频率"), ("占空比", "≤ 10%~50%", "频繁制动需放大"), ("耐压", "≥ 母线电压", "HVW 10kV+")],
         formula="R_min = U_dc² / P_peak；P_avg = E_brake × f；占空比修正选型",
         scenarios=[("高速定位", "频繁急停", "高占空比 HVW"), ("重载伺服", "能量大", "大功率 HVW"), ("多轴联动", "能量回馈", "集中制动电阻")],
         myths=["阻值越小越好（会过流）", "只看峰值功率（忽略占空比）", "伺服标配电阻不用换（工况变了要重算）"],
         tags_cn=["伺服", "制动电阻", "选型计算"], tags_en=["#ServoDrive", "#BrakingResistor", "#MotionControl"],
         points_en=["R_min = U_dc² / P_peak", "Average power = braking energy × frequency × duty", "Frequent braking → derate for duty cycle", "HVW handles high bus voltage & pulse energy"]),

    dict(num="11", slug="article_insulation_voltage_test", product="IG-C / IG-F / IG-S",
         title="点火线圈抑制电阻的绝缘耐压测试：500V DC 还是 1000V DC？",
         desc="抑制电阻绝缘耐压测试：500V DC 与 1000V DC 的适用标准、测试步骤、判定阈值（≥1000MΩ）及湿热试验后合格标准。",
         kw="绝缘耐压测试,抑制电阻绝缘,500V DC,绝缘电阻测试",
         title_en="Ignition Resistor Insulation Test: 500V DC or 1000V DC?",
         hook="绝缘耐压到底打 500V 还是 1000V？打错电压要么漏判要么打坏。",
         hook_en="Test insulation at 500V or 1000V? Wrong voltage either misses defects or damages the part.",
         pain=["不清楚测试电压标准", "判定阈值拿不准", "湿热后测试结果不稳定"],
         params=[("测试电压", "500V DC / 1000V DC", "按标准/客户要求"), ("判定阈值", "≥ 1000MΩ", "低于即不合格"), ("持续时间", "60s 典型", "稳定读数"), ("湿热后", "仍须达标", "模拟老化")],
         formula="绝缘电阻 R_ins = V / I_leak；需 ≥ 1000MΩ",
         scenarios=[("来料检验", "批量抽检", "1000V DC 严判"), ("产线例行", "全检", "500V DC 快检"), ("湿热老化后", "可靠性", "复测绝缘")],
         myths=["电压越高越好（会击穿）", "一次测试终身有效（需湿热复测）", "绝缘电阻越大越好（够用即可）"],
         tags_cn=["绝缘", "耐压测试", "点火电阻"], tags_en=["#Insulation", "#HiPot", "#IgnitionCoil"],
         points_en=["Choose test voltage per spec, not higher-is-better", "Pass threshold ≥ 1000MΩ", "Re-test after humidity aging", "Wrong voltage can mask or damage"]),

    dict(num="12", slug="article_small_engine_ignition_resistor", product="IG-F",
         title="油锯/割草机等小型汽油机点火电阻选型：IG-F 抗振方案",
         desc="小型汽油机（油锯、割草机、发电机组）点火电阻选型：高振动、高温度、成本敏感下 IG-F 玻纤芯方案的抗振优势与选型参数。",
         kw="小型汽油机点火电阻,油锯点火,割草机点火,IG-F抗振电阻",
         title_en="Small-Engine Ignition Resistors (Chainsaw/Mower): IG-F Anti-Vibration Solution",
         hook="油锯一抖就熄火？高振动把点火电阻震松震裂了，IG-F 抗振 +30%。",
         hook_en="Chainsaw stalling under load? Vibration kills the ignition resistor — IG-F adds +30% vibration resistance.",
         pain=["高振动导致电阻失效", "高温环境加速老化", "成本敏感、要便宜可靠"],
         params=[("抗振", "+30%（IG-F）", "玻纤芯结构"), ("耐压", "25kV", "小引擎点火足够"), ("成本", "低于陶瓷芯", "成本敏感场景"), ("耐温", "宽温", "发动机舱高温")],
         formula="失效主因：振动疲劳 + 热老化；IG-F 玻纤芯提升抗振",
         scenarios=[("油锯", "强振动", "IG-F 抗振"), ("割草机", "粉尘+振动", "IG-F 防护"), ("发电机组", "长时间运行", "IG-F 可靠性")],
         myths=["陶瓷芯一定更好（小引擎选 IG-F 更划算）", "点火电阻可以省掉（EMI 会超标）", "越粗越抗振（看芯结构不是体积）"],
         tags_cn=["小型汽油机", "抗振", "IG-F"], tags_en=["#SmallEngine", "#Chainsaw", "#AntiVibration"],
         points_en=["Vibration is the top failure mode in small engines", "IG-F glass-fiber core: +30% vibration resistance", "Lower cost than ceramic, enough for 25kV", "Don't delete the resistor — EMI will spike"]),

    dict(num="13", slug="article_adapter_emi_solution", product="RXF / HVW",
         title="电源适配器 EMI 超标？绕线电阻 + 抑制电阻的组合解决方案",
         desc="电源适配器 EMI 超标解决方案：绕线电阻在输入端抑制、抑制电阻在开关节点阻尼的高频组合策略，附 CISPR 22 测试对比与选型。",
         kw="电源适配器EMI,EMI超标,绕线电阻EMI,抑制电阻,CISPR 22",
         title_en="Adapter EMI Over-Limit? Wirewound + Suppression Resistor Combo Fix",
         hook="适配器 EMI 死活压不下来？输入端和开关节点要分别下药，单靠一颗元件不行。",
         hook_en="Adapter EMI won't pass? Treat input and switching node separately — one component can't do it all.",
         pain=["EMI 余量不足反复整改", "不知在输入端还是开关节点下手", "加磁珠/电容成本上升"],
         params=[("输入端", "绕线电阻", "抑制浪涌与差模"), ("开关节点", "抑制电阻", "阻尼高频振铃"), ("频段", "CISPR 22", "传导+辐射"), ("成本", "低于磁珠方案", "电阻组合更省")],
         formula="阻尼：抑制电阻串入开关节点，衰减 LC 振铃",
         scenarios=[("适配器传导超标", "差模噪声", "输入端绕线电阻"), ("辐射超标", "开关振铃", "开关节点抑制电阻"), ("成本敏感", "替代磁珠", "电阻组合")],
         myths=["一颗大磁珠全解决（成本高且未必）", "抑制电阻只在点火用（开关电源通用）", "阻值越大抑制越好（过大会损耗）"],
         tags_cn=["适配器", "EMI", "抑制电阻"], tags_en=["#PowerAdapter", "#EMI", "#CISPR22"],
         points_en=["Input wirewound + switching-node suppression", "Damp LC ringing at the switching node", "Lower cost than bead-based fixes", "Meets CISPR 22 conducted + radiated"]),

    dict(num="14", slug="article_non_inductive_ignition_resistor", product="IG-S",
         title="为什么高端点火线圈用无感（非感性）抑制电阻？电感对高频的影响",
         desc="无感抑制电阻在高频点火中的作用：寄生电感对点火火花、EMI 高频段的影响，及 IG-S 陶瓷实心无感方案（<0.1μH）的实测优势。",
         kw="无感电阻,非感性电阻,寄生电感,IG-S,高频点火",
         title_en="Why High-End Ignition Coils Use Non-Inductive Resistors: Inductance at High Frequency",
         hook="普通电阻在高频下其实是个小电感——高端点火线圈要的是「纯阻」。",
         hook_en="At high frequency, a normal resistor is really a small inductor — high-end coils need pure resistance.",
         pain=["高频下寄生电感劣化性能", "火花能量被电感吃掉", "EMI 高频段更难压"],
         params=[("寄生电感", "<0.1μH", "IG-S 实心无感"), ("耐压", "40kV", "高压点火"), ("耐温", "350℃", "高温稳定"), ("结构", "陶瓷实心非绕线", "无感原理")],
         formula="阻抗 Z = R + jωL；高频下 ωL 项不可忽略",
         scenarios=[("赛车点火", "高频高能", "IG-S 无感"), ("高端 OEM", "EMI 严苛", "IG-S 实心"), ("高频电源", "阻尼振铃", "IG-S 无感")],
         myths=["绕线电阻没有电感（有寄生电感）", "无感电阻没用（高频差异明显）", "电感对点火没影响（影响火花波形）"],
         tags_cn=["无感", "高频", "IG-S"], tags_en=["#NonInductive", "#HighFrequency", "#IgnitionCoil"],
         points_en=["Z = R + jωL — inductance matters at HF", "IG-S solid ceramic: <0.1μH parasitic", "Non-wound construction eliminates inductance", "Cleaner spark waveform + lower HF EMI"]),

    dict(num="15", slug="article_storage_bleeder_1500v", product="HVW",
         title="储能电池簇的高压泄放电阻：1500V 平台的安全设计与标准要求",
         desc="储能电池簇 1500V 平台高压泄放电阻安全设计：IEC 62477 要求、泄放时间计算、绝缘耐压与功率选型，附 HVW 方案。",
         kw="储能泄放电阻,1500V平台,电池簇泄放,IEC 62477,HVW电阻",
         title_en="Energy Storage Bleeder Resistors: 1500V Platform Safety Design & Standards",
         hook="1500V 储能系统检修前要放电，泄放电阻选不好，要么放得慢要么烧掉。",
         hook_en="Before servicing a 1500V ESS, you must bleed the bus — a bad bleeder is either too slow or burns out.",
         pain=["泄放时间不达标", "1500V 高压耐压不足", "安全标准不熟"],
         params=[("平台电压", "1500V DC", "高压储能"), ("泄放时间", "<5 分钟", "安全标准要求"), ("耐压", "10kV+", "HVW 满足"), ("标准", "IEC 62477", "安全合规")],
         formula="泄放时间 t = RC · ln(V0/Vt)；需 < 5 分钟",
         scenarios=[("电池簇", "1500V 平台", "HVW 高压泄放"), ("PCS 母线", "大电容", "HVW 大功率"), ("检修放电", "安全放电", "HVW 快速泄放")],
         myths=["泄放越快越好（会过热）", "普通电阻可耐 1500V（需专用高压）", "泄放电阻功率不用大（放电能量大）"],
         tags_cn=["储能", "泄放电阻", "1500V"], tags_en=["#EnergyStorage", "#BleederResistor", "#1500V"],
         points_en=["Bleed < 5 min per IEC 62477", "10kV+ withstand for 1500V platforms", "t = RC·ln(V0/Vt) sets the bleeder", "HVW handles high pulse energy safely"]),

    dict(num="16", slug="article_rohs_reach_compliance", product="全线",
         title="点火线圈抑制电阻的 RoHS/REACH 合规报告怎么看？出口必备知识",
         desc="抑制电阻出口 RoHS/REACH 合规要点：报告怎么看、限制物质阈值、常见不合规项与供应商审查清单，及 HXO 合规资质。",
         kw="RoHS,REACH,电阻出口合规,抑制电阻认证,汽车电子合规",
         title_en="How to Read RoHS/REACH Reports for Ignition Resistors: Export Essentials",
         hook="货到海关被扣？RoHS/REACH 报告看不懂，出口就是裸奔。",
         hook_en="Shipment held at customs? Can't read a RoHS/REACH report and you're flying blind on export.",
         pain=["看不懂合规报告", "不清楚限制物质阈值", "供应商资质难审查"],
         params=[("RoHS", "Pb/Cd/Hg/Cr6+/PBB/PBDE", "10 项限制物质"), ("REACH", "SVHC 高关注物质", "需声明"), ("阈值", "Cd 0.01% 其余 0.1%", "均质材料"), ("报告", "第三方检测 + 声明", "供应商审查")],
         formula="合规：均质材料中限制物质 ≤ 阈值；SVHC 需披露",
         scenarios=[("出口欧盟", "RoHS/REACH", "HXO 全项合规"), ("汽车电子", "ELV 指令", "无铅焊端"), ("供应链审查", "资质审核", "第三方报告")],
         myths=["有报告就一定合规（要看检测范围）", "RoHS 和 REACH 是一回事（不同）", "样品过就行（要均质材料）"],
         tags_cn=["RoHS", "REACH", "出口合规"], tags_en=["#RoHS", "#REACH", "#Compliance"],
         points_en=["RoHS 10 substances; REACH SVHC disclosure", "Cd 0.01% / others 0.1% at homogeneous material", "Third-party test + declaration required", "HXO ships full-compliance, lead-free terminations"]),

    dict(num="17", slug="article_welder_bleeder_resistor", product="HVW",
         title="焊机/逆变焊机中的泄放电阻与制动电阻选型要点",
         desc="焊机与逆变焊机中泄放电阻、制动电阻选型：高脉冲、高占空比、散热挑战下的功率与阻值计算，附 HVW 应用案例。",
         kw="焊机泄放电阻,逆变焊机制动电阻,HVW电阻,大功率电阻",
         title_en="Bleeder & Braking Resistor Selection for Welding Machines",
         hook="逆变焊机电容大、脉冲狠，泄放和制动电阻选不对，分分钟过热烧毁。",
         hook_en="Inverter welders have big caps and harsh pulses — wrong bleeder/braking resistor overheats fast.",
         pain=["高脉冲下电阻易烧", "占空比高、散热难", "大功率选型没头绪"],
         params=[("阻值", "按母线电压/泄放时间", "过小电流大"), ("功率", "1W~50W", "HVW 大功率"), ("耐脉冲", "5kJ+", "焊接脉冲"), ("散热", "铝壳/风冷", "高占空比必备")],
         formula="P = U²/R；脉冲工况按占空比折算平均功率",
         scenarios=[("逆变焊机", "高频脉冲", "HVW 耐脉冲"), ("储能焊", "大能量", "HVW 大功率"), ("等离子切割", "高压", "HVW 高压")],
         myths=["用普通电阻凑合（耐脉冲不够）", "只看功率不看耐压", "泄放电阻随便放（散热要设计）"],
         tags_cn=["焊机", "泄放电阻", "HVW"], tags_en=["#Welding", "#BleederResistor", "#Inverter"],
         points_en=["Inverter welders demand pulse-rated resistors", "Size for duty cycle, not just peak", "HVW: 5kJ+ pulse, 10kV+ withstand", "Thermal design is non-negotiable"]),

    dict(num="18", slug="article_thermal_fuse_temperatures", product="RXF",
         title="温度保险电阻的保持温度、动作温度、极限温度到底怎么理解？",
         desc="温度保险电阻三大温度参数解读：保持温度、动作温度、极限温度的定义、测试方法与选型裕度，附 RXF 1W 221℃ 实例。",
         kw="温度保险电阻,保持温度,动作温度,极限温度,RXF",
         title_en="Holding vs Acting vs Limit Temperature: Making Sense of Thermal-Fuse Specs",
         hook="保持温度、动作温度、极限温度傻傻分不清？选错一个，保护就是摆设。",
         hook_en="Holding vs acting vs limit temperature — get one wrong and your protection is decorative.",
         pain=["三个温度概念混淆", "选型裕度拿不准", "动作温度与实际不符"],
         params=[("保持温度", "正常工作不动作", "须高于工作温"), ("动作温度", "221℃（RXF）", "超此熔断"), ("极限温度", "不损坏的上限", "短时耐受"), ("选型裕度", "留 20~30%", "防止误动作")],
         formula="选型：动作温度 ≥ 最高工作温 + 裕度；保持温度 > 额定工作温",
         scenarios=[("充电器", "工作温 100℃级", "动作 221℃ 留裕度"), ("LED 驱动", "高温密闭", "RXF 精准动作"), ("小家电", "异常过热", "RXF 熔断保护")],
         myths=["动作温度=工作温度（错，要留裕度）", "保持温度越低越好（会误动作）", "极限温度随便超（会永久损坏）"],
         tags_cn=["温度保险", "RXF", "参数解读"], tags_en=["#ThermalFuse", "#RXF", "#Specs"],
         points_en=["Holding: won't trip below this", "Acting: trips at this (RXF 221℃)", "Limit: short-term survival ceiling", "Leave 20–30% margin to avoid nuisance trips"]),

    dict(num="19", slug="article_moto_retrofit_suppressor", product="IG-C / IG-F",
         title="摩托车改装：改点火线圈时抑制电阻怎么配？常见误区与实测",
         desc="摩托车改点火线圈时的抑制电阻匹配：阻值选择、功率裕量、常见误区（直接去掉电阻、随意换阻值），附改装实测与 IG-C/IG-F 推荐。",
         kw="摩托车改装点火,抑制电阻匹配,改装点火线圈,IG-C,IG-F",
         title_en="Motorcycle Ignition Retrofit: Matching Suppression Resistors (Myths & Tests)",
         hook="改点火线圈直接把抑制电阻拆了？EMI 和 ECU 分分钟教你做人。",
         hook_en="Removing the suppression resistor when retrofitting? EMI and the ECU will punish you.",
         pain=["改装后失火/干扰", "不知阻值怎么配", "拆掉电阻图省事"],
         params=[("阻值", "按原厂线圈匹配", "不可随意换"), ("功率", "留足裕量", "改装高转发热"), ("产品", "IG-C / IG-F", "按振动/成本选"), ("效果", "EMI 抑制+点火稳定", "实测对比")],
         formula="阻值匹配：按线圈特性与 ECU 输入阻抗；功率 ≥ 2× 计算值",
         scenarios=[("换高压线", "阻值要匹配", "IG-C 通用"), ("高振动改装", "抗振需求", "IG-F 玻纤芯"), ("赛道改装", "高转高温", "IG-S 无感")],
         myths=["拆掉电阻动力更强（EMI 乱窜）", "随便换个阻值无所谓（会失火）", "改装件越贵越好（匹配才是关键）"],
         tags_cn=["摩托车改装", "抑制电阻", "匹配"], tags_en=["#Motorcycle", "#Retrofit", "#IgnitionCoil"],
         points_en=["Never delete the suppressor — EMI + ECU issues", "Match resistance to coil & ECU", "IG-F for vibration, IG-S for track heat", "Keep 2× power margin on modified coils"]),

    dict(num="20", slug="article_custom_resistor_process", product="全线",
         title="定制电阻从打样到量产的完整流程：交期、模具、测试、认证全解析",
         desc="定制电阻完整开发流程：需求沟通、打样、模具、测试、认证到批量交付，附各阶段交期参考与 OEM/ODM 合作要点。",
         kw="定制电阻,电阻打样,OEM电阻,ODM电阻,定制流程",
         title_en="Custom Resistor from Prototype to Mass Production: Lead Time, Tooling, Test, Certification",
         hook="定制电阻要多久？从需求到量产，每个阶段的坑和时间点一次讲清。",
         hook_en="How long does a custom resistor take? Every stage from spec to mass production, with lead times.",
         pain=["交期心里没数", "模具/测试流程不熟", "OEM/ODM 合作怕踩坑"],
         params=[("打样", "7~15 天", "快速样件"), ("模具", "视结构", "专用模周期"), ("测试", "100% 全检", "耐压/温漂/寿命"), ("认证", "CQC/UL", "出口合规")],
         formula="交付 = 需求确认 → 打样 → 模具 → 小批 → 认证 → 量产",
         scenarios=[("新项目打样", "快速验证", "7~15 天样件"), ("OEM 代工", "按图定制", "全流程托管"), ("ODM 设计", "方案定制", "选型+设计")],
         myths=["定制一定很慢（打样可 7~15 天）", "小批量不值得定制（灵活起订）", "认证是客户的事（供应商可代办）"],
         tags_cn=["定制", "OEM", "ODM"], tags_en=["#CustomResistor", "#OEM", "#ODM"],
         points_en=["Prototype in 7–15 days", "100% testing: withstand, TCR, life", "CQC/UL for export compliance", "Flexible MOQ for small batches"]),
]

# ---------------------------------------------------------------------------
# B2B 硬核技术数据（Phase A：为每个选题补充数据对比 / 认证背书 / 案例 / 品控）
# ---------------------------------------------------------------------------
TECH = {
    "1": dict(ctype="selection",
              data_points=[("额定功率", "1W / 3W / 5W / 10W"), ("满载温升(实测)", "+62℃ @ 5W / 25℃ 环境"),
                           ("脉冲能量", "单次 μJ~mJ，按重复频率折算平均功率"), ("选型安全系数", "P_rating ≥ 2 × P_avg")],
              certifications=["AEC-Q200", "RoHS/REACH"],
              case="某摩托车 OEM 将点火电阻从 3W 升到 5W 后，高温失效率由 0.8% 降到 0.1%。",
              manufacturing="100% 阻值/耐压全检，可提供每批次温升测试报告。"),
    "2": dict(ctype="pain",
              data_points=[("阻值漂移判据", "> ±5% 即判定失效"), ("寿命-温度关系", "温度每升 10℃ 寿命约减半"),
                           ("IG-F 抗振", "提升 30%"), ("寿命等级", "数千小时级")],
              certifications=["AEC-Q200"],
              case="某越野车队每 1 万公里测一次阻值，提前 2000km 预警了 3 台车的电阻漂移。",
              manufacturing="温度循环 + 振动疲劳老化测试，阻值逐只溯源。"),
    "3": dict(ctype="pain",
              data_points=[("动作温度", "221℃"), ("阻值", "12Ω @ 1W"), ("保护方式", "过温 + 过流双保护"), ("复位性", "一次性熔断")],
              certifications=["CQC"],
              case="某充电器厂空载发热客诉，改用 RXF 后待机功耗与温升同时达标。",
              manufacturing="CQC 认证，100% 动作温度抽检。"),
    "4": dict(ctype="pain",
              data_points=[("耐脉冲", "5kJ+"), ("耐压", "10kV+"), ("功率范围", "1W~50W"), ("选型修正", "按占空比折算")],
              certifications=["CQC", "UL"],
              case="某电梯厂制动电阻反复烧毁，改 HVW 高占空比型号后连续 6 个月零失效。",
              manufacturing="绕线工艺，100% 脉冲耐压测试。"),
    "5": dict(ctype="compare",
              data_points=[("公差档位", "±5% / ±10% / ±20%"), ("阻值偏差影响", "点火能量偏差 ∝ δR/R"),
                           ("EMI 抑制", "深度随 R 变化"), ("OEM 建议", "±5% 保批次一致")],
              certifications=["AEC-Q200"],
              case="某 OEM 量产后将公差收紧到 ±5%，批次点火一致性不良率归零。",
              manufacturing="阻值分选 100% 全检，按公差档位出货。"),
    "6": dict(ctype="selection",
              data_points=[("频段", "150kHz~1GHz"), ("抑制效果", "峰值下降 6~20dB"), ("标准", "CISPR 25"), ("探头", "近场 H/E 场")],
              certifications=["CISPR 25"],
              case="某车企用示波器 A/B 对比不同阻值，最终锁定 EMI 余量最大的方案。",
              manufacturing="提供 EMI 实测对比报告。"),
    "7": dict(ctype="compare",
              data_points=[("铝壳", "功率大/散热好，需散热器"), ("陶瓷管", "耐高温/耐脉冲"), ("水泥", "成本低/脉冲有限"), ("温升公式", "ΔT = P × R_th")],
              certifications=["CQC", "UL"],
              case="某快充桩用铝壳 HVW + 风冷，母线泄放时间压到 <3 分钟。",
              manufacturing="铝壳导热安装 + 热测试报告。"),
    "8": dict(ctype="pain",
              data_points=[("动作温度", "221℃ 精准"), ("集成度", "单颗替代保险丝+热敏"), ("体积", "省 PCB 空间"), ("认证", "CQC")],
              certifications=["CQC"],
              case="某紧凑灯具空间受限，RXF 单颗实现过温+过流双保护。",
              manufacturing="CQC 认证，全检。"),
    "9": dict(ctype="certification",
              data_points=[("耐压", "40kV"), ("耐温", "350℃"), ("寄生电感", "<0.1μH"), ("宽温稳定性", "陶瓷实心结构")],
              certifications=["MIL-STD (military grade)"],
              case="航空发动机点火用 IG-S 无感方案，高频火花波形稳定。",
              manufacturing="专利无感工艺，全项出厂全检。"),
    "10": dict(ctype="selection",
              data_points=[("最小阻值", "R_min = U_dc² / P_peak"), ("平均功率", "P_avg = E × f × 占空比"), ("占空比", "≤10%~50%"), ("耐压", "≥ 母线电压")],
              certifications=["CQC", "UL"],
              case="高速定位伺服频繁急停，HVW 高占空比型号解决母线过压报警。",
              manufacturing="100% 耐压测试。"),
    "11": dict(ctype="certification",
              data_points=[("测试电压", "500V / 1000V DC"), ("判定阈值", "≥ 1000MΩ"), ("持续时间", "60s"), ("湿热后", "仍须达标")],
              certifications=["Insulation test standards"],
              case="来料用 1000V 严判，产线用 500V 快检，双档位覆盖。",
              manufacturing="绝缘耐压 100% 全检。"),
    "12": dict(ctype="pain",
              data_points=[("抗振", "+30%"), ("耐压", "25kV"), ("成本", "低于陶瓷芯"), ("耐温", "宽温")],
              certifications=["AEC-Q200"],
              case="油锯高振动场景，IG-F 玻纤芯替换普通电阻后失效归零。",
              manufacturing="振动疲劳测试。"),
    "13": dict(ctype="pain",
              data_points=[("输入端", "绕线电阻抑制浪涌/差模"), ("开关节点", "抑制电阻阻尼振铃"), ("标准", "CISPR 22"), ("成本", "低于磁珠方案")],
              certifications=["CISPR 22"],
              case="某适配器传导超标反复整改，输入端绕线 + 开关节点抑制组合一次通过。",
              manufacturing="提供 EMI 测试报告。"),
    "14": dict(ctype="selection",
              data_points=[("寄生电感", "<0.1μH"), ("耐压", "40kV"), ("耐温", "350℃"), ("阻抗", "Z = R + jωL")],
              certifications=["AEC-Q200"],
              case="赛车点火高频高能，IG-S 无感让火花波形更干净。",
              manufacturing="专利无感工艺。"),
    "15": dict(ctype="certification",
              data_points=[("平台电压", "1500V DC"), ("泄放时间", "<5 分钟"), ("耐压", "10kV+"), ("标准", "IEC 62477")],
              certifications=["IEC 62477", "CQC", "UL"],
              case="储能电池簇 1500V 平台检修放电，HVW 高压泄放满足安全时长。",
              manufacturing="高压耐压全检。"),
    "16": dict(ctype="certification",
              data_points=[("RoHS", "10 项限制物质"), ("REACH", "SVHC 高关注物质披露"), ("阈值", "Cd 0.01% / 其余 0.1%"), ("范围", "均质材料")],
              certifications=["RoHS", "REACH"],
              case="出口欧盟的汽车电子客户，HXO 全项合规 + 无铅焊端。",
              manufacturing="第三方检测报告 + 供应链审查清单。"),
    "17": dict(ctype="selection",
              data_points=[("耐脉冲", "5kJ+"), ("耐压", "10kV+"), ("功率", "1W~50W"), ("工况", "高占空比散热")],
              certifications=["CQC", "UL"],
              case="逆变焊机高频脉冲，HVW 耐脉冲型号替代普通电阻后零烧毁。",
              manufacturing="脉冲测试。"),
    "18": dict(ctype="selection",
              data_points=[("保持温度", "正常不动作"), ("动作温度", "221℃"), ("极限温度", "短时耐受上限"), ("选型裕度", "留 20~30%")],
              certifications=["CQC"],
              case="充电器 RXF 精准动作，避免误动作与漏保护。",
              manufacturing="动作温度全检。"),
    "19": dict(ctype="selection",
              data_points=[("阻值匹配", "按线圈/ECU"), ("功率", "≥ 2× 计算值"), ("抗振", "IG-F +30%"), ("高温", "IG-S 无感")],
              certifications=["AEC-Q200"],
              case="改装高转引擎用 IG-S，点火稳定无 EMI 干扰。",
              manufacturing="全检。"),
    "20": dict(ctype="selection",
              data_points=[("打样", "7~15 天"), ("测试", "100% 全检"), ("认证", "CQC/UL"), ("合作", "OEM/ODM 全流程")],
              certifications=["CQC", "UL"],
              case="某客户从需求到量产，HXO 全流程托管，交期可预期。",
              manufacturing="100% 全检 + 阻值溯源。"),
}


def _merge_tech(base: dict):
    merged = dict(base)
    merged.update(TECH.get(base["num"], {}))
    return merged


def _load_generated_topics():
    """加载 LLM 自动生成的选题（work/generated_topics.json，gitignored 本地状态）。"""
    path = WORK / "generated_topics.json"
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return [t for t in data if isinstance(t, dict) and t.get("slug") and t.get("title")]
    except Exception:
        return []


_TOPIC_BY_NUM = {t["num"]: t for t in TOPICS}
_TOPIC_BY_SLUG = {t["slug"]: t for t in TOPICS}
for _t in _load_generated_topics():
    _TOPIC_BY_NUM[str(_t["num"])] = _t
    _TOPIC_BY_SLUG[_t["slug"]] = _t


def spec_by_num(num: str):
    base = _TOPIC_BY_NUM.get(str(num))
    return _merge_tech(base) if base else None


def spec_by_slug(slug: str):
    base = _TOPIC_BY_SLUG.get(slug)
    return _merge_tech(base) if base else None


def _tech_hashtags(spec, count=None):
    """按产品线 + 认证 + 领域自动生成精准工程 Hashtag。"""
    tags = []
    for c in spec.get("certifications", []):
        if c == "AEC-Q200":
            tags.append("#AECQ200")
        elif c == "CQC":
            tags.append("#CQC")
        elif c == "UL":
            tags.append("#UL")
        elif c in ("RoHS", "RoHS/REACH"):
            tags.append("#RoHS")
        elif c == "IEC 62477":
            tags.append("#IEC62477")
    p = spec.get("product", "")
    if "IG" in p:
        tags.append("#IgnitionCoil")
    if "HVW" in p:
        tags.append("#HighVoltage")
    if "RXF" in p:
        tags.append("#ThermalProtection")
    tags.append("#PowerElectronics")
    if spec.get("ctype") == "compare":
        tags.append("#Datasheet")
    elif spec.get("ctype") == "pain":
        tags.append("#Reliability")
    # 去重保序
    seen, out = set(), []
    for t in tags:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out[:count] if count else out


def _cta_key(product: str) -> str:
    for k in ("IG-C", "IG-F", "IG-S", "RXF", "HVW"):
        if k in product:
            return k
    return "IG-C"


# ---------------------------------------------------------------------------
# Hashtag 生成
# ---------------------------------------------------------------------------
def gen_hashtags(spec, lang="en", count=None):
    tags = spec.get("tags_en") if lang == "en" else spec.get("tags_cn")
    tags = tags or []
    if count:
        tags = tags[:count]
    return tags


# ---------------------------------------------------------------------------
# 中文长文正文（差异化）
# ---------------------------------------------------------------------------
def build_cn_body(spec):
    cta = PRODUCT_CTA[_cta_key(spec["product"])]
    pain_items = "\n".join(f"- {p}" for p in spec["pain"])
    rows = "\n".join(
        f'    <tr><td>{a}</td><td>{b}</td><td>{c}</td></tr>'
        for a, b, c in spec["params"]
    )
    scen_rows = "\n".join(
        f'    <tr><td>{a}</td><td>{b}</td><td>{c}</td></tr>'
        for a, b, c in spec["scenarios"]
    )
    myths = "\n".join(f"- {m}" for m in spec["myths"])

    # 实测数据表（Phase A 硬核技术数据）
    data_rows = "\n".join(
        f'    <tr><td>{k}</td><td>{v}</td></tr>'
        for k, v in spec.get("data_points", [])
    )
    data_section = ""
    if data_rows:
        data_section = f"""## 二、实测数据

:::raw
<div class="table-wrap">
<table>
    <tr><th>指标</th><th>实测值 / 范围</th></tr>
{data_rows}
</table>
</div>
:::

"""

    # 认证背书
    certs = "、".join(spec.get("certifications", []))
    cert_section = ""
    if certs:
        cert_section = f"""## 三、认证背书

本产品线通过 **{certs}** 认证，可提供完整检测报告，满足车规 / 工业 / 出口合规要求。

"""

    # 应用案例 + 制造品控
    case = spec.get("case", "")
    mfg = spec.get("manufacturing", "")
    case_section = ""
    if case or mfg:
        case_section = f"""## 四、应用案例与品控

**真实案例**：{case}

**制造与品控**：{mfg}

"""

    return f"""## 引言

{spec['hook']}

{spec['desc']}

本文面向工程师与采购，围绕「{spec['title']}」给出可落地的依据、计算方法与实测参考，适用于 {spec['product']} 产品线。

:::raw
<div class="highlight-box">
    <h4>核心结论</h4>
    <ul>
{pain_items}
        <li>关键参数以实际工况为准，而非仅看标称值</li>
        <li>HXO {_cta_key(spec['product'])} 系列出厂 100% 测试，可提供样品与测试报告</li>
    </ul>
</div>
:::

## 一、关键参数与选型依据

:::raw
<div class="table-wrap">
<table>
    <tr><th>参数</th><th>典型值/范围</th><th>选型要点</th></tr>
{rows}
</table>
</div>
:::

{data_section}{cert_section}{case_section}## 计算方法

:::raw
<div class="formula-box">
    <h4>核心公式</h4>
    <p>{spec['formula']}</p>
</div>
:::

## 典型场景对照

:::raw
<div class="table-wrap">
<table>
    <tr><th>场景</th><th>关键约束</th><th>推荐方案</th></tr>
{scen_rows}
</table>
</div>
:::

## 常见误区

{myths}

:::raw
<div class="cta-section">
    <h3>{cta['cn'][0]}</h3>
    <p>{cta['cn'][1]}</p>
    <a href="mailto:{CONTACT}?subject={spec['title']}咨询" class="cta-btn">获取选型方案</a>
</div>
:::

## 相关阅读

- [选型指南](./selection-guide.html)
- [产品对比](./comparison.html)
- [技术参数](./specifications.html)
"""
    + (f"- [HVW 高阻值绕线电阻](./hvw-resistor.html)\n" if _cta_key(spec["product"]) == "HVW" else "")


# ---------------------------------------------------------------------------
# 海外英文文案
# ---------------------------------------------------------------------------
def _en_fields(spec):
    """一次性批量翻译所有英文字段（1 次请求）。失败或无 key 时回退手写英文字段。"""
    fallback = {
        "title_en": spec.get("title_en", spec["title"]),
        "hook_en": spec.get("hook_en", spec["hook"]),
        "desc_en": spec.get("desc_en", spec.get("desc", "")),
        "points_en": spec.get("points_en", list(spec["pain"])),
        "data_en": [f"{k}: {v}" for k, v in spec.get("data_points", [])],
        "case_en": spec.get("case", ""),
        "mfg_en": spec.get("manufacturing", ""),
    }
    if not translate.is_configured():
        return fallback

    n_pain = len(spec["pain"])
    data_items = [f"{k}: {v}" for k, v in spec.get("data_points", [])]
    n_data = len(data_items)

    texts = [spec["title"], spec["hook"], spec["desc"]]
    texts += spec["pain"]
    texts += data_items
    texts += [spec.get("case", ""), spec.get("manufacturing", "")]

    out = translate.translate_batch(texts)
    if out is None or len(out) != len(texts):
        return fallback

    idx = 0
    title_en = out[idx]; idx += 1
    hook_en = out[idx]; idx += 1
    desc_en = out[idx]; idx += 1
    points_en = out[idx:idx + n_pain]; idx += n_pain
    data_en = out[idx:idx + n_data]; idx += n_data
    case_en = out[idx]; idx += 1
    mfg_en = out[idx]; idx += 1
    return {
        "title_en": title_en, "hook_en": hook_en, "desc_en": desc_en,
        "points_en": points_en, "data_en": data_en,
        "case_en": case_en, "mfg_en": mfg_en,
    }


def build_en_linkedin(spec):
    """LinkedIn：数据对比 + 认证背书 + 案例 + 品控（B2B 采购/工程师）。"""
    cta = PRODUCT_CTA[_cta_key(spec["product"])]
    pts = "\n".join(f"• {d}" for d in spec.get("data_en", []))
    certs = ", ".join(spec.get("certifications", []))
    tags = " ".join(_tech_hashtags(spec, 5))
    return f"""{spec['hook_en']}

{spec['title_en']}

{pts}

• Certifications: {certs}
• Real-world case: {spec.get('case_en', '')}
• Manufacturing & QC: {spec.get('mfg_en', '')}

{cta['en'][1]}.

Contact: {CONTACT} | {SITE}
{tags}"""


def build_en_x(spec):
    """X：数据钩子 + 精准工程 Hashtag，≤280 字。"""
    tags = " ".join(_tech_hashtags(spec, 3))
    data = spec.get("data_en", [])
    hook = data[0] if data else spec["hook_en"]
    body = f"{hook} — {spec['hook_en']} {SITE}/{spec['slug']}.html {tags}"
    if len(body) > 280:
        body = f"{hook} {SITE}/{spec['slug']}.html {tags}"
    if len(body) > 280:
        body = f"{hook[:240]}... {tags}"
    return body


def build_zhihu(spec):
    """国内知乎：长文、工程师视角、去硬广、保留技术结论。"""
    pain_items = "\n".join(f"- {p}" for p in spec["pain"])
    myths = "\n".join(f"- {m}" for m in spec["myths"])
    return f"""{spec['hook']}

{spec['desc']}

## 先说结论

{pain_items}

## 关键参数

{chr(10).join(f"- {a}：{b}（{c}）" for a, b, c in spec["params"])}

## 计算方法

{spec['formula']}

## 常见误区

{myths}

（本文基于 HXO 电阻产品线的工程实测整理，欢迎交流。）"""


def build_wechat(spec):
    """国内微信公众号：草稿用 HTML 长文（标题 + 摘要 + 正文）。"""
    cta = PRODUCT_CTA[_cta_key(spec["product"])]
    pain = "".join(f"<li>{p}</li>" for p in spec["pain"])
    params = "".join(f"<li><b>{a}</b>：{b}（{c}）</li>" for a, b, c in spec["params"])
    myths = "".join(f"<li>{m}</li>" for m in spec["myths"])
    content = (
        f"<h2>{spec['hook']}</h2>"
        f"<p>{spec['desc']}</p>"
        f"<h3>核心结论</h3><ul>{pain}</ul>"
        f"<h3>关键参数</h3><ul>{params}</ul>"
        f"<h3>计算方法</h3><p>{spec['formula']}</p>"
        f"<h3>常见误区</h3><ul>{myths}</ul>"
        f"<p>{cta['cn'][1]}｜官网：{SITE}/{spec['slug']}.html</p>"
    )
    return {
        "title": spec["title"],
        "digest": spec["desc"][:120],
        "content": content,
    }


# ---------------------------------------------------------------------------
# 内贸线（国内代理/采购版）· 外贸线（海外工程师版）双轨内容
# ---------------------------------------------------------------------------
def _intel_section():
    """市场情报段落（有则注入，无则空串）。"""
    try:
        import intel  # noqa: E402
        s = intel.summary_cn()
    except Exception:
        s = ""
    return ("## 近期市场行情（真实情报）\n\n" + s + "\n") if s else ""


def build_domestic(spec):
    """内贸版：全中文，代理/采购视角，主打现货库存、交期、技术支持、代理政策，结尾微信拿样。"""
    meta = PRODUCT_DOMESTIC.get(_cta_key(spec["product"]), PRODUCT_DOMESTIC["IG-C"])
    intel = _intel_section()
    pain = "\n".join(f"- {x}" for x in spec["pain"])
    params = "\n".join(f"- **{a}**：{b}（{c}）" for a, b, c in spec["params"])
    myths = "\n".join(f"- {m}" for m in spec["myths"])
    certs = "、".join(spec.get("certifications", [])) or "CQC/UL"
    body = f"""# {spec['title']}

> {spec['hook']}

{spec['desc']}

## 采购/代理最关心的四件事

- **现货库存**：{meta['stock']}
- **交货周期**：{meta['lead']}
- **技术支持**：{meta['support']}
- **代理政策**：{AGENCY_POLICY}

## 客户为什么选它（选型/采购痛点）

{pain}

## 关键参数速查

{params}

## 认证资质

本产品线通过 **{certs}** 认证，可提供完整检测报告；常用型号现货，支持来样/来图定制。

{intel}## 常见误区（拿去回复客户）

{myths}

## 立即拿样 / 询价

- 加微信 **{WECHAT_ID}**，备注「{spec['product']} 拿样」，免费寄样
- 邮箱：{CONTACT}
- 定制 / OEM / ODM：7~15 天打样，支持小批量混批
"""
    return {"title": spec["title"], "body": body}


def build_overseas(spec, en=None):
    """外贸版：全英文，工程师硬核，主打 AEC-Q200 认证 + 性能数据，结尾填表/下载拿 Datasheet。"""
    en = en or _en_fields(spec)
    certs = ", ".join(spec.get("certifications", []))
    points = "\n".join(f"- {pt}" for pt in en["points_en"])
    data = "\n".join(f"- {d}" for d in en["data_en"])
    ds = DATASHEET_FILES.get(_cta_key(spec["product"]), "Product_Catalog.pdf")
    body = f"""# {en['title_en']}

> {en['hook_en']}

{en['desc_en']}

## Key takeaways

{points}

## Performance data

{data}

## Certifications

{certs}

## Application case

{en['case_en']}

## Manufacturing & QC

{en['mfg_en']}

## Get the datasheet & request samples

- Download datasheet: {SITE}/{ds}
- Request full datasheet / samples: {CONTACT}
- 100% outgoing test; AEC-Q200 / CQC / UL certified
"""
    return {"title": en["title_en"], "body": body}


def build_moments(spec):
    """内贸朋友圈素材：短、直击采购诉求、带微信拿样。"""
    meta = PRODUCT_DOMESTIC.get(_cta_key(spec["product"]), PRODUCT_DOMESTIC["IG-C"])
    return (f"{spec['hook']}\n"
            f"{spec['title']}\n"
            f"现货：{meta['stock']}｜交期：{meta['lead']}\n"
            f"加微信 {WECHAT_ID} 拿样，备注「{spec['product']}」")


def build_xiaohongshu(spec):
    """内贸小红书笔记：痛点钩子 + 卖点 + 话题。"""
    pain = "\n".join(f"- {p}" for p in spec["pain"])
    return f"{spec['hook']}\n\n{spec['desc']}\n\n{pain}\n\n#点火电阻 #选型 #电子元器件 #采购"


# ---------------------------------------------------------------------------
# 统一社交内容导出
# ---------------------------------------------------------------------------
def build_social(spec, review=True):
    en = _en_fields(spec)
    s = dict(spec)
    s.update(en)
    linkedin = build_en_linkedin(s)
    x = build_en_x(s)
    if review:
        try:
            import self_review  # noqa: E402
            # 只审查 LinkedIn 长文；X 是短链接分享，审查重写易超长/加 Markdown，跳过
            linkedin, _, _ = self_review.self_reflect(linkedin, "linkedin")
        except Exception:
            pass
    return {
        "slug": s["slug"],
        "title_cn": spec["title"],
        "title_en": s["title_en"],
        "zhihu": build_zhihu(spec),
        "wechat": build_wechat(spec),
        "domestic": build_domestic(spec),
        "overseas": build_overseas(spec, en),
        "moments": build_moments(spec),
        "xiaohongshu": build_xiaohongshu(spec),
        "linkedin": linkedin,
        "x": x,
        "hashtags_en": gen_hashtags(s, "en", 5),
        "hashtags_cn": spec.get("tags_cn", []),
    }


def write_social(spec):
    SOCIAL_DIR.mkdir(parents=True, exist_ok=True)
    data = build_social(spec)
    path = SOCIAL_DIR / f"{spec['slug']}.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_social(slug):
    path = SOCIAL_DIR / f"{slug}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# 生成完整中文文章 md（复用原 shell 模板）
# ---------------------------------------------------------------------------
def build_article_md(spec):
    slug = spec["slug"]
    title = spec["title"]
    desc = spec["desc"]
    kw = spec["kw"]
    today = dt.date.today().isoformat()
    canonical = f"{SITE}/{slug}.html"

    tpl = TEMPLATE.read_text(encoding="utf-8")
    tpl_slug = "article_pv_storage_bleeder"
    tpl_title = re.search(r"(?m)^title:\s*(.+)$", tpl).group(1).strip()
    tpl_desc = re.search(r"(?m)^description:\s*(.+)$", tpl).group(1).strip()
    tpl_kw = re.search(r"(?m)^keywords:\s*(.+)$", tpl).group(1).strip()

    out = tpl
    out = out.replace(f"filename_slug: {tpl_slug}", f"filename_slug: {slug}")
    out = out.replace(f"title: {tpl_title}", f'title: "{title}"')
    out = out.replace(f"description: {tpl_desc}", f'description: "{desc}"')
    out = out.replace(f"keywords: {tpl_kw}", f'keywords: "{kw}"')
    out = out.replace(f"canonical: {canonical.replace(slug, tpl_slug)}", f"canonical: {canonical}")
    out = out.replace(f"date: 2026-10-09", f"date: {today}")
    out = out.replace(f"<title>{tpl_title}</title>", f"<title>{title} - HXO Resistor</title>")
    out = out.replace(tpl_desc, desc)
    out = out.replace(tpl_kw, kw)
    out = out.replace(canonical.replace(slug, tpl_slug), canonical)
    out = out.replace(f'"headline": "{tpl_title}"', f'"headline": "{title} - HXO Resistor"')
    out = out.replace(f'"datePublished": "2026-10-09"', f'"datePublished": "{today}"')
    out = out.replace("发布时间：2026-10-09", f"发布时间：{today}")

    body_start = out.find("\n---\n", out.find("shell_tail:"))
    if body_start == -1:
        raise RuntimeError("模板 body 分隔符未找到")
    head = out[:body_start]
    body = build_cn_body(spec)
    return head + "\n---\n\n" + body + "\n", slug


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="内容工厂：预览/导出差异化中英内容")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--slug")
    ap.add_argument("--dual", action="store_true", help="仅预览双轨版（内贸中文 + 外贸英文）")
    args = ap.parse_args()

    if args.list:
        for t in TOPICS:
            print(f"#{t['num']}  {t['slug']}  [{t['product']}]  {t['title']}")
        return

    if args.slug:
        spec = spec_by_slug(args.slug)
        if not spec:
            raise SystemExit(f"未找到 slug: {args.slug}")
        s = build_social(spec)
        if args.dual:
            print("=" * 70)
            print("【内贸版 · 国内代理/采购 · 中文】")
            print("=" * 70)
            print(s["domestic"]["body"])
            print("\n" + "=" * 70)
            print("【外贸版 · 海外工程师 · English】")
            print("=" * 70)
            print(s["overseas"]["body"])
            return
        print("=" * 70)
        print(f"[中文标题] {spec['title']}")
        print(f"[英文标题] {spec['title_en']}")
        print("=" * 70)
        print("[LinkedIn EN]")
        print(s["linkedin"])
        print("\n[X EN]")
        print(s["x"])
        print("\n[知乎 CN]")
        print(s["zhihu"])
        print("\n[小红书 CN]")
        print(s["xiaohongshu"])
        return

    ap.print_help()


if __name__ == "__main__":
    main()
