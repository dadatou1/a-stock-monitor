import streamlit as st
import pandas as pd
import time
from scanner import full_scan

# ============================================================
# 页面配置
# ============================================================
st.set_page_config(
    page_title="A股交易系统监控",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ============================================================
# 自定义样式
# ============================================================
st.markdown("""
<style>
    .main-header {
        font-size: 2rem;
        font-weight: bold;
        text-align: center;
        padding: 1rem 0;
    }
    .metric-card {
        background: #f0f2f6;
        border-radius: 10px;
        padding: 1rem;
        text-align: center;
    }
    .bull { color: #ff4444; }
    .bear { color: #00aa00; }
    .neutral { color: #ff8800; }
</style>
""", unsafe_allow_html=True)

# ============================================================
# 侧边栏
# ============================================================
st.sidebar.title("⚙️ 系统配置")

auto_refresh = st.sidebar.checkbox("🔄 自动刷新", value=False)
scan_interval = st.sidebar.slider("扫描间隔（秒）", 60, 600, 120)
show_all_layers = st.sidebar.checkbox("显示完整四层过滤统计", value=True)

st.sidebar.markdown("---")
st.sidebar.markdown("### 📖 交易系统说明")
st.sidebar.markdown("""
**四层过滤逻辑：**
1. **月线**：大盘环境判断
2. **周线**：关键支撑区域
3. **日线**：K线形态识别
4. **60分钟**：入场时机确认

**资金管理铁律：**
- 单笔亏损 ≤ 总资金2%
- 只在盈利时加仓
- 熊市空仓等待
""")

# ============================================================
# 主界面
# ============================================================
st.markdown('<p class="main-header">📊 A股交易系统实时监控</p>', unsafe_allow_html=True)

# 扫描按钮
col1, col2, col3 = st.columns([1, 2, 1])
with col2:
    scan_btn = st.button("🔍 立即全市场扫描", use_container_width=True, type="primary")

# ============================================================
# 扫描执行
# ============================================================
if scan_btn or (auto_refresh and 'last_scan' not in st.session_state):
    status_container = st.empty()
    progress_container = st.empty()

    def update_progress(msg):
        status_container.info(msg)

    with st.spinner("正在扫描全市场，请稍候..."):
        result = full_scan(progress_callback=update_progress)

    st.session_state['last_scan'] = result
    st.session_state['scan_time'] = time.time()
    status_container.empty()

# ============================================================
# 结果展示
# ============================================================
if 'last_scan' in st.session_state:
    result = st.session_state['last_scan']

    # ---- 顶部状态栏 ----
    env = result['market_env']
    env_color = {'牛市': 'bull', '熊市': 'bear', '震荡': 'neutral'}.get(env, 'neutral')
    env_emoji = {'牛市': '🟢', '熊市': '🔴', '震荡': '🟡'}.get(env, '⚪')

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("大盘环境", f"{env_emoji} {env}")
    with col2:
        st.metric("建议仓位上限", f"{result['max_position']*100:.0f}%")
    with col3:
        st.metric("发现标的", f"{len(result['candidates'])} 只")
    with col4:
        st.metric("扫描时间", result['scan_time'])

    # ---- 扫描统计 ----
    if show_all_layers:
        st.markdown("### 📈 四层过滤统计")
        stats = result['stats']
        col1, col2, col3, col4, col5 = st.columns(5)
        with col1:
            st.metric("全市场总数", stats['total'])
        with col2:
            st.metric("预筛选通过", stats['filtered'])
        with col3:
            st.metric("周线支撑通过", stats['passed_weekly'])
        with col4:
            st.metric("日线形态通过", stats['passed_daily'])
        with col5:
            st.metric("60分钟确认通过", stats['passed_60min'])

    # ---- 候选标的列表 ----
    if result['candidates']:
        st.markdown("---")
        st.markdown(f"### 🎯 符合交易系统的标的（共 {len(result['candidates'])} 只）")

        df_result = pd.DataFrame(result['candidates'])

        # 高亮显示
        st.dataframe(
            df_result,
            use_container_width=True,
            hide_index=True,
            column_config={
                "代码": st.column_config.TextColumn("代码", width="small"),
                "名称": st.column_config.TextColumn("名称", width="small"),
                "最新价": st.column_config.NumberColumn("最新价", format="%.2f"),
                "涨跌幅": st.column_config.TextColumn("涨跌幅", width="small"),
                "周线支撑": st.column_config.TextColumn("周线支撑", width="medium"),
                "日线形态": st.column_config.TextColumn("日线形态", width="medium"),
                "60分钟确认": st.column_config.TextColumn("60分钟确认", width="medium"),
                "建议止损": st.column_config.NumberColumn("建议止损", format="%.2f"),
                "建议仓位": st.column_config.TextColumn("建议仓位", width="small"),
            }
        )

        # ---- 风险提示 ----
        st.markdown("---")
        st.warning("""
        ⚠️ **风险提示**：以上标的仅为交易系统自动筛选结果，不构成投资建议。
        请务必结合以下检查清单逐项确认后，再决定是否入场：
        - [ ] 月线趋势方向是否明确？
        - [ ] 是否在周线关键支撑区域？
        - [ ] 日线形态是否有效？成交量是否确认？
        - [ ] 60分钟线是否给出确认信号？
        - [ ] 止损位是否明确？单笔亏损是否≤总资金2%？
        """)

    else:
        st.markdown("---")
        st.info("📭 当前无符合交易系统全部条件的标的，耐心等待机会。")

    # ---- 熊市特别警告 ----
    if result['market_env'] == "熊市":
        st.error("🔴 **熊市环境**：系统建议空仓或极轻仓操作。利弗莫尔说过：'钱是坐着等来的，不是交易出来的。'")

# ============================================================
# 自动刷新逻辑
# ============================================================
if auto_refresh and 'scan_time' in st.session_state:
    elapsed = time.time() - st.session_state['scan_time']
    if elapsed > scan_interval:
        st.rerun()

# ============================================================
# 底部信息
# ============================================================
st.markdown("---")
st.markdown("""
<p style="text-align: center; color: #888; font-size: 0.85rem;">
📊 A股交易系统监控 v1.0 | 
基于《日本蜡烛图技术》+《股票大作手回忆录》交易逻辑 | 
数据来源：AkShare（免费接口，有15-30秒延迟）
</p>
""", unsafe_allow_html=True)