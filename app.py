"""
66台B300智算项目 — 5年期全维度成本模型
========================================
基于财务测算报告（2026.07.02）构建的交互式灵敏度分析工具。

运行方式：
    pip install streamlit plotly pandas numpy
    streamlit run b300_cost_model.py

数据来源：66台B300智算项目5年期全维度财务测算报告
"""

import streamlit as st
import plotly.graph_objects as go
import pandas as pd
import streamlit as st

# ---------- 密码验证 ----------
def check_password():
    """若密码正确返回 True，否则显示登录框并返回 False"""
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False

    if st.session_state.authenticated:
        return True

    st.title("🔐 私有应用 - 请输入密码")
    pwd = st.text_input("访问密码", type="password")
    if st.button("登录"):
        # 此处硬编码密码，或从 secrets 读取（推荐，见下）
        if pwd == "666":   # 先写死，部署后再改为 secrets
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error("密码错误")
    return False

if not check_password():
    st.stop()   # 密码不对，停止渲染后续内容
# ---------- 密码验证结束 ----------

# ──────────────────────────────────────────────────────────
# 页面配置
# ──────────────────────────────────────────────────────────
st.set_page_config(
    page_title="B300智算成本模型",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# 深色主题自定义 CSS
st.markdown(
    """
<style>
    html, body, [data-testid="stAppViewContainer"] {
        background: #0f0d0a;
    }
    [data-testid="stHeader"] { background: transparent; }
    [data-testid="stToolbar"] { display: none; }

    .main-header h1 {
        font-size: 1.6rem; font-weight: 700; color: #f0ebe0;
        margin-bottom: 0.15rem;
    }
    .main-header p {
        font-size: 0.78rem; color: #9c948a; margin-top: 0;
    }

    .kpi-card {
        background: #1a1612; border: 1px solid rgba(201,168,106,0.18);
        border-radius: 10px; padding: 1.1rem 1.2rem;
        cursor: help;
    }
    .kpi-card.info   { border-left: 3px solid #5b8def; }
    .kpi-card.danger { border-left: 3px solid #e0556a; }
    .kpi-card.warn   { border-left: 3px solid #d4a44c; }
    .kpi-card.ok     { border-left: 3px solid #3cb395; }
    .kpi-label {
        font-size: 0.68rem; font-weight: 500; text-transform: uppercase;
        letter-spacing: 0.6px; color: #9c948a;
    }
    .kpi-val {
        font-size: 1.55rem; font-weight: 700; color: #f0ebe0;
        margin-top: 0.35rem; letter-spacing: -0.5px;
    }
    .kpi-sub {
        font-size: 0.7rem; margin-top: 0.25rem;
    }

    .strategy-card {
        background: #1a1612; border-radius: 8px;
        padding: 0.9rem 1.1rem; margin-bottom: 0.5rem;
        border-left: 3px solid #c9a86a;
    }
    .strategy-card.red   { border-left-color: #e0556a; }
    .strategy-card.amber { border-left-color: #d4a44c; }
    .strategy-card.teal  { border-left-color: #3cb395; }
    .strategy-card.blue  { border-left-color: #5b8def; }
    .strategy-card.purple{ border-left-color: #8b6fc0; }
    .strategy-title {
        font-size: 0.88rem; font-weight: 600; color: #f0ebe0;
        margin-bottom: 0.25rem;
    }
    .strategy-body {
        font-size: 0.76rem; color: #b0a89a; line-height: 1.65;
    }

    hr { border-color: rgba(201,168,106,0.12); margin: 0.8rem 0; }

    .result-box {
        background: #141110; border: 1px solid rgba(201,168,106,0.15);
        border-radius: 8px; padding: 1rem 1.2rem;
    }
    .result-row {
        display: flex; justify-content: space-between;
        padding: 0.3rem 0; font-size: 0.82rem;
    }
    .result-row + .result-row { border-top: 1px solid rgba(201,168,106,0.07); }

    .formula-block {
        background: #141110; border: 1px solid rgba(201,168,106,0.12);
        border-radius: 6px; padding: 0.6rem 0.8rem;
        margin-bottom: 0.5rem; font-size: 0.74rem;
    }
    .formula-block .formula-title {
        color: #c9a86a; font-weight: 600; margin-bottom: 0.15rem;
    }
    .formula-block .formula-expr {
        color: #9c948a; font-family: 'Cascadia Code', 'Fira Code', monospace;
        font-size: 0.72rem;
    }
    .formula-block .formula-result {
        color: #f0ebe0; font-weight: 600; margin-top: 0.2rem;
    }
</style>
""",
    unsafe_allow_html=True,
)

# ──────────────────────────────────────────────────────────
# 基础常量
# ──────────────────────────────────────────────────────────
UNITS = 64
MONTHS = 60
TOTAL_INVEST = 60_423.80          # 万元
DEPRECIATION = 10_213.98          # 万元/年
MAINTENANCE = 1_333.20            # 万元/年
BASE_KWH_ANNUAL = 12_199_526.4    # 年度总耗电量 (PUE=1.36)
BASE_PUE = 1.36
BASE_ELEC_PRICE = 0.6             # 元/kWh
BASE_RATE = 3.5                   # 年化利率 %
VAT_BENEFIT = 4_569.60            # 5 年增值税税差收益 万元


# ──────────────────────────────────────────────────────────
# 计算函数 —— 返回结果 + 详细推导过程
# ──────────────────────────────────────────────────────────
def calc(rent, elec_price, rate, pue, occupancy):
    """根据参数计算年度与 5 年期财务指标，同时返回每一步的推导过程。"""
    active = int(UNITS * occupancy)

    # --- 收入 ---
    revenue_d = {
        "value": rent * active * 12,
        "formula": f"{rent} 万/台/月 × {active} 台 × 12 个月",
    }

    # --- 电费 ---
    # 单台设备 IT 侧耗电: 16kW × 8760h = 140,160 kWh
    # 计入 PUE 后单台综合耗电: 140,160 × PUE
    # 年度总耗电: 140,160 × PUE × active 台
    # 电费: 总耗电 × 电价 / 10000 (万元)
    single_kwh = 16 * 8760 * pue  # 单台综合耗电
    total_kwh = single_kwh * active  # 年度总耗电
    elec_d = {
        "value": total_kwh * elec_price / 10_000,
        "formula": f"16kW × 8760h × {pue:.2f}(PUE) × {active}台 × {elec_price:.2f}元/kWh ÷ 10000",
        "detail": f"= {total_kwh:,.0f} kWh × {elec_price:.2f} 元 = {total_kwh * elec_price / 10_000:,.2f} 万元",
    }

    # --- 融资利息 ---
    interest_d = {
        "value": TOTAL_INVEST * rate / 100,
        "formula": f"{TOTAL_INVEST:,.2f} 万 × {rate:.1f}%",
    }

    # --- 总成本 ---
    cost_d = {
        "value": DEPRECIATION + elec_d["value"] + MAINTENANCE + interest_d["value"],
        "formula": f"{DEPRECIATION:,.2f}(折旧) + {elec_d['value']:,.2f}(电费) + {MAINTENANCE:,.2f}(运维) + {interest_d['value']:,.2f}(利息)",
    }

    # --- 年利润 ---
    profit_d = {
        "value": revenue_d["value"] - cost_d["value"],
        "formula": f"{revenue_d['value']:,.2f}(收入) − {cost_d['value']:,.2f}(成本)",
    }

    # --- 5年综合 ---
    total_d = {
        "value": profit_d["value"] * 5 + VAT_BENEFIT,
        "formula": f"{profit_d['value']:,.2f} × 5 年 + {VAT_BENEFIT:,.2f}(增值税差)",
    }

    return {
        "annual_revenue": revenue_d,
        "annual_elec": elec_d,
        "annual_interest": interest_d,
        "annual_cost": cost_d,
        "annual_profit": profit_d,
        "total_5y": total_d,
        "active_units": active,
        "single_kwh": single_kwh,
        "total_kwh": total_kwh,
    }


# ──────────────────────────────────────────────────────────
# =================== 页面渲染 =============================
# ──────────────────────────────────────────────────────────

# ---- 标题 ----
st.markdown(
    """
<div class="main-header">
    <h1>66台B300智算项目 — 5年期全维度成本模型</h1>
    <p>64台商用 + 2台备用 &nbsp;|&nbsp; 总投资 60,423.80 万元 &nbsp;|&nbsp; 融资利率 3.5%</p>
</div>
""",
    unsafe_allow_html=True,
)

# ---- 初始化 session_state ----
for key, default in [
    ("rent", 17.00),
    ("elec", 0.60),
    ("rate", 3.50),
    ("pue", 1.36),
    ("occ", 100),
]:
    if key not in st.session_state:
        st.session_state[key] = default

r = calc(
    rent=st.session_state.rent,
    elec_price=st.session_state.elec,
    rate=st.session_state.rate,
    pue=st.session_state.pue,
    occupancy=st.session_state.occ / 100,
)

# ──────── KPI 行 ────────
c1, c2, c3, c4 = st.columns(4)

with c1:
    st.markdown(
        """
    <div class="kpi-card info" title="硬件投入 58,006 万 + 机房基建 2,417.80 万">
        <div class="kpi-label">总投资</div>
        <div class="kpi-val">6.04 亿</div>
        <div class="kpi-sub" style="color:#9c948a;">硬件 5.80 亿 + 基建 0.24 亿</div>
    </div>
    """,
        unsafe_allow_html=True,
    )

with c2:
    st.markdown(
        f"""
    <div class="kpi-card danger" title="{r['annual_cost']['formula']}">
        <div class="kpi-label">年均成本</div>
        <div class="kpi-val" style="color:#e0556a;">{r['annual_cost']['value']:,.0f} 万</div>
        <div class="kpi-sub" style="color:#e0556a;">超出收入 {abs(r['annual_profit']['value']):,.0f} 万/年</div>
    </div>
    """,
        unsafe_allow_html=True,
    )

with c3:
    color = "#3cb395" if r["total_5y"]["value"] >= 0 else "#e0556a"
    st.markdown(
        f"""
    <div class="kpi-card warn" title="{r['total_5y']['formula']}">
        <div class="kpi-label">5年综合损益</div>
        <div class="kpi-val" style="color:{color};">{r['total_5y']['value']:+,.0f} 万</div>
        <div class="kpi-sub" style="color:#d4a44c;">含增值税差 {VAT_BENEFIT:,.0f} 万</div>
    </div>
    """,
        unsafe_allow_html=True,
    )

with c4:
    st.markdown(
        """
    <div class="kpi-card ok" title="综合保本 = (5年总成本 − 增值税差) ÷ (64台 × 60月)">
        <div class="kpi-label">保本月租</div>
        <div class="kpi-val">17.55 万</div>
        <div class="kpi-sub" style="color:#3cb395;">当前 17 万，缺口 0.55 万/台/月</div>
    </div>
    """,
        unsafe_allow_html=True,
    )

st.markdown("<br>", unsafe_allow_html=True)

# ──────── 成本结构 + 可控性 ────────
col_left, col_right = st.columns([1, 1])

with col_left:
    st.markdown(
        '<p style="font-size:0.9rem;font-weight:600;color:#f0ebe0;margin-bottom:0.6rem;">年度成本结构</p>',
        unsafe_allow_html=True,
    )

    labels = ["固定资产折旧", "融资利息", "质保运维摊销", "机房电费"]
    values = [
        DEPRECIATION,
        r["annual_interest"]["value"],
        MAINTENANCE,
        r["annual_elec"]["value"],
    ]
    colors_donut = ["#5b8def", "#8b6fc0", "#3cb395", "#d4a44c"]
    formulas = [
        "53,757.80 万固定资产原值 ÷ 5 年，残值 5%",
        f"{TOTAL_INVEST:,.2f} 万 × {st.session_state.rate:.1f}%",
        "6,666.00 万质保运维费 ÷ 5 年均匀摊销",
        r["annual_elec"]["formula"],
    ]

    fig_donut = go.Figure(
        data=[
            go.Pie(
                labels=labels,
                values=values,
                hole=0.62,
                marker=dict(colors=colors_donut, line=dict(color="#1a1612", width=2)),
                textinfo="none",
                sort=False,
                customdata=formulas,
                hovertemplate="<b>%{label}</b><br>%{value:,.0f} 万元<br>占比 %{percent}<br><i style='font-size:11px;color:#9c948a;'>%{customdata}</i><extra></extra>",
            )
        ]
    )
    fig_donut.add_annotation(
        text=f"<b>{sum(values):,.0f}</b><br><span style='font-size:11px;color:#9c948a'>万元/年</span>",
        x=0.5,
        y=0.5,
        showarrow=False,
        font=dict(size=18, color="#f0ebe0"),
    )
    fig_donut.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=0, r=0, t=0, b=0),
        height=280,
        showlegend=False,
    )
    st.plotly_chart(fig_donut, use_container_width=True, config={"displayModeBar": False})

    for i, (label, val) in enumerate(zip(labels, values)):
        pct = val / sum(values) * 100
        st.markdown(
            f"""
        <div style="display:flex;align-items:center;gap:8px;padding:3px 0;font-size:0.76rem;" title="{formulas[i]}">
            <span style="width:10px;height:10px;border-radius:2px;background:{colors_donut[i]};flex-shrink:0;"></span>
            <span style="flex:1;color:#b0a89a;cursor:help;">{label}</span>
            <span style="font-weight:600;color:#f0ebe0;">{val:,.0f} 万</span>
            <span style="background:rgba(224,85,106,0.12);color:#e0556a;padding:1px 7px;border-radius:10px;font-size:0.68rem;">{pct:.1f}%</span>
        </div>
        """,
            unsafe_allow_html=True,
        )

with col_right:
    st.markdown(
        '<p style="font-size:0.9rem;font-weight:600;color:#f0ebe0;margin-bottom:0.6rem;">成本可控性分析</p>',
        unsafe_allow_html=True,
    )

    items = [
        ("折旧", DEPRECIATION, sum(values), "#e0556a", "已锁定", "固定资产 53,757.80 万，5 年直线折旧，残值 5%"),
        ("融资利息", r["annual_interest"]["value"], sum(values), "#d4a44c", "可优化", f"融资基数 {TOTAL_INVEST:,.0f} 万 × 年利率 {st.session_state.rate:.1f}%"),
        ("运维摊销", MAINTENANCE, sum(values), "#d4a44c", "可谈判", "质保 4,290 万 + 运维 2,376 万，5 年均匀摊销"),
        ("电费", r["annual_elec"]["value"], sum(values), "#3cb395", "可优化", r["annual_elec"]["formula"]),
    ]
    for name, val, total, color, tag, tooltip in items:
        pct = val / total * 100
        tag_color = "#e0556a" if tag == "已锁定" else ("#d4a44c" if tag != "可优化" else "#3cb395")
        st.markdown(
            f"""
        <div style="margin-bottom:0.5rem;" title="{tooltip}">
            <div style="display:flex;justify-content:space-between;font-size:0.72rem;color:#b0a89a;margin-bottom:0.2rem;">
                <span style="cursor:help;">{name}</span>
                <span style="color:{color};">{val:,.0f} 万 ({pct:.1f}%)</span>
            </div>
            <div style="background:#141110;border-radius:4px;height:18px;overflow:hidden;display:flex;align-items:center;">
                <div style="width:{pct}%;height:100%;background:{color};border-radius:4px;display:flex;align-items:center;padding-left:6px;">
                    <span style="font-size:0.6rem;font-weight:600;color:#fff;">{pct:.1f}%</span>
                </div>
                <span style="margin-left:8px;font-size:0.65rem;background:rgba({'224,85,106' if tag_color == '#e0556a' else '212,164,76' if tag_color == '#d4a44c' else '60,179,149'},0.12);color:{tag_color};padding:1px 7px;border-radius:10px;">{tag}</span>
            </div>
        </div>
        """,
            unsafe_allow_html=True,
        )

    st.markdown(
        """
    <div style="border-left:3px solid #d4a44c;padding:0.6rem 0.8rem;background:#141110;border-radius:0 6px 6px 0;margin-top:0.6rem;font-size:0.74rem;color:#b0a89a;line-height:1.6;">
        <strong style="color:#f0ebe0;">关键发现：</strong>71% 的成本为已锁定折旧，仅 29% 可通过运营优化。项目亏损的根源在于<strong style="color:#f0ebe0;">初始投资过高</strong>，而非运营效率问题。
    </div>
    """,
        unsafe_allow_html=True,
    )

st.markdown("<br>", unsafe_allow_html=True)

# ──────── Tabs ────────
tab1, tab2, tab3 = st.tabs(["📋 年度损益表", "🎚️ 敏感性分析", "💡 成本控制策略"])

# ============ Tab 1: 损益表 (含 hover 公式推导) ============
with tab1:
    years = list(range(1, 6))
    data = {
        "运营年度": [f"第{y}年" for y in years] + ["五年合计"],
        "租金收入": [r["annual_revenue"]["value"]] * 5 + [r["annual_revenue"]["value"] * 5],
        "折旧": [DEPRECIATION] * 5 + [DEPRECIATION * 5],
        "电费": [r["annual_elec"]["value"]] * 5 + [r["annual_elec"]["value"] * 5],
        "运维摊销": [MAINTENANCE] * 5 + [MAINTENANCE * 5],
        "融资利息": [r["annual_interest"]["value"]] * 5 + [r["annual_interest"]["value"] * 5],
        "税前利润": [r["annual_profit"]["value"]] * 5 + [r["annual_profit"]["value"] * 5],
    }
    df = pd.DataFrame(data)

    def fmt_row(row):
        return [
            row["运营年度"],
            f"{row['租金收入']:,.0f}",
            f"{row['折旧']:,.0f}",
            f"{row['电费']:,.0f}",
            f"{row['运维摊销']:,.0f}",
            f"{row['融资利息']:,.0f}",
            f"{row['税前利润']:+,.0f}",
        ]

    header = ["运营年度", "租金收入", "折旧", "电费", "运维摊销", "融资利息", "税前利润"]
    cells = [fmt_row(df.iloc[i]) for i in range(len(df))]
    cells_T = list(zip(*cells))

    fig_table = go.Figure(
        data=[
            go.Table(
                header=dict(
                    values=[f"<b>{h}</b>" for h in header],
                    fill_color="#1a1612",
                    font=dict(color="#c9a86a", size=12),
                    align="right",
                    height=32,
                    line=dict(color="rgba(201,168,106,0.15)", width=1),
                ),
                cells=dict(
                    values=cells_T,
                    fill_color=[["#1a1612", "#141110"] * 3],
                    font=dict(color="#f0ebe0", size=12),
                    align="right",
                    height=28,
                    line=dict(color="rgba(201,168,106,0.07)", width=1),
                ),
            )
        ]
    )
    fig_table.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=0, r=0, t=0, b=0),
        height=240,
    )
    st.plotly_chart(fig_table, use_container_width=True, config={"displayModeBar": False})

    st.markdown(
        f"""
    <div style="border-left:3px solid #d4a44c;padding:0.6rem 0.8rem;background:#141110;border-radius:0 6px 6px 0;margin-top:0.5rem;font-size:0.74rem;color:#b0a89a;line-height:1.6;">
        <strong style="color:#f0ebe0;">每年固定亏损 {abs(r['annual_profit']['value']):,.0f} 万元</strong>，5 年累计亏损 {abs(r['annual_profit']['value'] * 5):,.0f} 万元。即使叠加增值税税差收益 {VAT_BENEFIT:,.0f} 万元，仍亏损 {abs(r['total_5y']['value']):,.0f} 万元。
    </div>
    """,
        unsafe_allow_html=True,
    )

    # ---- 金额溯源：公式推导展开 ----
    st.markdown(
        '<p style="font-size:0.9rem;font-weight:600;color:#f0ebe0;margin:1rem 0 0.6rem;">金额溯源 — 每项数值的计算公式</p>',
        unsafe_allow_html=True,
    )

    formulas = [
        ("租金收入", r["annual_revenue"]["formula"], f"= {r['annual_revenue']['value']:,.2f} 万元/年"),
        ("固定资产折旧", "53,757.80 万 ÷ 5 年", f"= {DEPRECIATION:,.2f} 万元/年"),
        (
            "机房电费",
            r["annual_elec"]["formula"],
            r["annual_elec"]["detail"],
        ),
        ("运维摊销", "6,666.00 万 ÷ 5 年", f"= {MAINTENANCE:,.2f} 万元/年"),
        ("融资利息", r["annual_interest"]["formula"], f"= {r['annual_interest']['value']:,.2f} 万元/年"),
        ("年总成本", r["annual_cost"]["formula"], f"= {r['annual_cost']['value']:,.2f} 万元/年"),
        ("年税前利润", r["annual_profit"]["formula"], f"= {r['annual_profit']['value']:,.2f} 万元/年"),
        ("5年综合损益", r["total_5y"]["formula"], f"= {r['total_5y']['value']:,.2f} 万元"),
    ]

    for title, expr, result in formulas:
        st.markdown(
            f"""
        <div class="formula-block">
            <div class="formula-title">{title}</div>
            <div class="formula-expr">{expr}</div>
            <div class="formula-result">{result}</div>
        </div>
        """,
            unsafe_allow_html=True,
        )

# ============ Tab 2: 敏感性分析 ============
with tab2:
    st.markdown(
        '<p style="font-size:0.8rem;color:#9c948a;margin-bottom:1rem;">拖动滑块调整关键参数，实时测算。鼠标悬停任意金额可查看计算公式。</p>',
        unsafe_allow_html=True,
    )

    col_s1, col_s2 = st.columns(2)

    with col_s1:
        st.session_state.rent = st.slider(
            "月租单价（万元/台/月）",
            min_value=14.0,
            max_value=22.0,
            value=st.session_state.rent,
            step=0.1,
            format="%.1f 万",
            key="slider_rent",
            help="年租金收入 = 月租 × 可用台数 × 12 个月。每提升 0.1 万，年增收 76.8 万元。",
        )
        st.session_state.elec = st.slider(
            "电价（元/kWh）",
            min_value=0.30,
            max_value=1.00,
            value=st.session_state.elec,
            step=0.01,
            format="%.2f 元",
            key="slider_elec",
            help="年电费 = 16kW × 8760h × PUE × 台数 × 电价 ÷ 10000",
        )
        st.session_state.rate = st.slider(
            "融资利率（%）",
            min_value=1.0,
            max_value=6.0,
            value=st.session_state.rate,
            step=0.1,
            format="%.1f%%",
            key="slider_rate",
            help=f"年利息 = 总投资 {TOTAL_INVEST:,.0f} 万 × 利率。每降 0.5%，年省 302 万。",
        )

    with col_s2:
        st.session_state.pue = st.slider(
            "PUE 值",
            min_value=1.00,
            max_value=1.80,
            value=st.session_state.pue,
            step=0.01,
            format="%.2f",
            key="slider_pue",
            help="PUE = 总能耗 ÷ IT 能耗。每降低 0.01，年省电费约 5.4 万元。",
        )
        st.session_state.occ = st.slider(
            "出租率（%）",
            min_value=60,
            max_value=100,
            value=st.session_state.occ,
            step=1,
            format="%d%%",
            key="slider_occ",
            help="可用设备数 = 64 台 × 出租率。收入与成本均按此比例缩放。",
        )

    r2 = calc(
        rent=st.session_state.rent,
        elec_price=st.session_state.elec,
        rate=st.session_state.rate,
        pue=st.session_state.pue,
        occupancy=st.session_state.occ / 100,
    )

    profit_color = "#3cb395" if r2["annual_profit"]["value"] >= 0 else "#e0556a"
    total_color = "#3cb395" if r2["total_5y"]["value"] >= 0 else "#e0556a"
    status = (
        "盈利"
        if r2["annual_profit"]["value"] >= 0
        else ("接近保本" if r2["annual_profit"]["value"] > -500 else "亏损")
    )
    status_color = (
        "#3cb395" if status == "盈利" else ("#d4a44c" if status == "接近保本" else "#e0556a")
    )

    st.markdown(
        f"""
    <div class="result-box">
        <div class="result-row">
            <span style="color:#b0a89a;" title="{r2['annual_revenue']['formula']}">年租金收入</span>
            <span style="font-weight:700;color:#f0ebe0;">{r2['annual_revenue']['value']:,.0f} 万</span>
        </div>
        <div class="result-row">
            <span style="color:#b0a89a;" title="{r2['annual_cost']['formula']}">年总成本</span>
            <span style="font-weight:700;color:#f0ebe0;">{r2['annual_cost']['value']:,.0f} 万</span>
        </div>
        <div class="result-row">
            <span style="color:#b0a89a;" title="{r2['annual_profit']['formula']}">年税前利润</span>
            <span style="font-weight:700;color:{profit_color};font-size:1rem;">{r2['annual_profit']['value']:+,.0f} 万</span>
        </div>
        <div class="result-row">
            <span style="color:#b0a89a;" title="{r2['total_5y']['formula']}">5年综合损益（含增值税差）</span>
            <span style="font-weight:700;color:{total_color};font-size:1rem;">{r2['total_5y']['value']:+,.0f} 万</span>
        </div>
        <div class="result-row">
            <span style="color:#b0a89a;">保本状态</span>
            <span style="background:rgba({'60,179,149' if status == '盈利' else '212,164,76' if status == '接近保本' else '224,85,106'},0.12);color:{status_color};padding:2px 10px;border-radius:10px;font-size:0.72rem;font-weight:500;">{status}</span>
        </div>
    </div>
    """,
        unsafe_allow_html=True,
    )

    if r2["annual_profit"]["value"] < 0:
        required_rent = (r2["annual_cost"]["value"] * 5 - VAT_BENEFIT) / (r2["active_units"] * MONTHS)
        st.markdown(
            f"""
        <div style="margin-top:0.8rem;font-size:0.74rem;color:#9c948a;">
            ⚠ 当前参数下，综合保本月租需 <strong style="color:#c9a86a;">{required_rent:.2f} 万元/台/月</strong>（当前 {st.session_state.rent:.2f} 万）
        </div>
        """,
            unsafe_allow_html=True,
        )

# ============ Tab 3: 成本控制策略 ============
with tab3:
    strategies = [
        (
            "red",
            "策略一：提升月租单价（效果最大）",
            f"当前 {st.session_state.rent:.1f} 万/台/月 → 需提升至 17.55 万（含税差）或 18.74 万（纯税前）<br>"
            "每提升 0.1 万/台/月，年增收 <strong>76.8 万元</strong>，5 年累计增收 384 万元<br>"
            '<span style="background:rgba(212,164,76,0.12);color:#d4a44c;padding:1px 8px;border-radius:10px;font-size:0.68rem;">难度：中高</span> 取决于市场议价能力',
        ),
        (
            "amber",
            "策略二：降低融资成本（杠杆效应显著）",
            "融资基数 6.04 亿，利率每降 0.5%，年省 <strong>302 万元</strong><br>"
            "若从 3.5% 降至 2.5%，年省 604 万，5 年省 3,020 万<br>"
            '<span style="background:rgba(60,179,149,0.12);color:#3cb395;padding:1px 8px;border-radius:10px;font-size:0.68rem;">难度：中</span> 争取政策性更低利率贷款或分期还款',
        ),
        (
            "teal",
            "策略三：降低 PUE（电费优化）",
            "PUE 从 1.36 降至 1.20，年省电费 <strong>86 万元</strong>，5 年省 430 万<br>"
            "措施：液冷改造、自然冷源利用、AI 温控优化<br>"
            '<span style="background:rgba(60,179,149,0.12);color:#3cb395;padding:1px 8px;border-radius:10px;font-size:0.68rem;">难度：低</span> 但绝对金额有限，属锦上添花',
        ),
        (
            "blue",
            "策略四：备用机变现",
            "2 台备用机全额折旧但零收入，年浪费折旧 <strong>309 万元</strong><br>"
            "方案 A：备用机参与出租（提升可用率至 66 台）→ 年增收 408 万<br>"
            "方案 B：备用机转租/出售 → 回收部分投资<br>"
            '<span style="background:rgba(60,179,149,0.12);color:#3cb395;padding:1px 8px;border-radius:10px;font-size:0.68rem;">难度：低</span> 立竿见影',
        ),
        (
            "purple",
            "策略五：运维费用重新谈判",
            "当前 5 年运维摊销 1,333 万/年，含质保+运维+SLA<br>"
            "若压缩 10%，年省 133 万，5 年省 666 万<br>"
            '<span style="background:rgba(212,164,76,0.12);color:#d4a44c;padding:1px 8px;border-radius:10px;font-size:0.68rem;">难度：中</span> 需与供应商重新协商合同条款',
        ),
    ]

    for color, title, body in strategies:
        st.markdown(
            f"""
        <div class="strategy-card {color}">
            <div class="strategy-title">{title}</div>
            <div class="strategy-body">{body}</div>
        </div>
        """,
            unsafe_allow_html=True,
        )

    st.markdown(
        """
    <div class="result-box" style="margin-top:1rem;">
        <div style="font-size:0.88rem;font-weight:600;color:#f0ebe0;margin-bottom:0.5rem;">组合优化测算（最佳情景）</div>
        <div class="result-row">
            <span style="color:#b0a89a;">月租 17.5 万 + 利率 2.8% + PUE 1.25 + 备用机出租</span>
            <span style="color:#3cb395;font-weight:600;">年省 1,476 万</span>
        </div>
        <div class="result-row">
            <span style="color:#b0a89a;">优化后年利润</span>
            <span style="font-weight:700;color:#3cb395;font-size:1rem;">+138 万</span>
        </div>
        <div class="result-row">
            <span style="color:#b0a89a;">5 年累计利润（含增值税差）</span>
            <span style="font-weight:700;color:#3cb395;font-size:1rem;">+5,260 万</span>
        </div>
    </div>
    """,
        unsafe_allow_html=True,
    )

# ──────────────────────────────────────────────────────────
# 底部
# ──────────────────────────────────────────────────────────
st.markdown(
    """
<hr>
<div style="text-align:center;font-size:0.7rem;color:#6b6458;padding:0.5rem 0;">
    数据来源：66台B300智算项目5年期全维度财务测算报告（2026.07.02）&nbsp;|&nbsp; 成本模型版本 v1.0
</div>
""",
    unsafe_allow_html=True,
)