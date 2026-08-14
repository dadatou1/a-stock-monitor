import akshare as ak
import pandas as pd
import numpy as np
from datetime import datetime


# ============================================================
# 第一层：大盘环境判断（月线MA20方向）
# ============================================================
def get_market_environment():
    """判断大盘环境：牛市/震荡/熊市，返回(环境名称, 建议最大仓位比例)"""
    try:
        df = ak.stock_zh_index_daily(symbol="sh000001")
        df['MA20'] = df['close'].rolling(20).mean()
        recent = df.tail(20)
        ma20_slope = recent['MA20'].iloc[-1] - recent['MA20'].iloc[0]

        # MA20斜率占当前价格的比例，用于判断趋势强度
        slope_pct = ma20_slope / recent['close'].iloc[-1]

        if slope_pct > 0.01:
            return "牛市", 0.8
        elif slope_pct < -0.01:
            return "熊市", 0.2
        else:
            return "震荡", 0.5
    except Exception as e:
        print(f"大盘环境判断异常: {e}")
        return "未知", 0.3


# ============================================================
# 第二层：周线关键支撑区域判断
# ============================================================
def scan_weekly_support(stock_code):
    """判断个股是否在周线关键支撑区域（MA20/MA60附近±3%）"""
    try:
        df = ak.stock_zh_a_hist(symbol=stock_code, period="weekly", adjust="qfq")
        if len(df) < 60:
            return False, None

        df['MA20'] = df['收盘'].rolling(20).mean()
        df['MA60'] = df['收盘'].rolling(60).mean()
        latest = df.iloc[-1]
        price = latest['收盘']

        near_ma20 = abs(price - latest['MA20']) / latest['MA20'] < 0.03
        near_ma60 = abs(price - latest['MA60']) / latest['MA60'] < 0.03

        # 判断是否在前期高低点附近（近20周高低点±3%）
        recent_high = df['最高'].tail(20).max()
        recent_low = df['最低'].tail(20).min()
        near_high = abs(price - recent_high) / recent_high < 0.03
        near_low = abs(price - recent_low) / recent_low < 0.03

        signals = []
        if near_ma20:
            signals.append("周线MA20支撑")
        if near_ma60:
            signals.append("周线MA60支撑")
        if near_low:
            signals.append("近期低点支撑")
        if near_high:
            signals.append("突破前高回踩")

        if signals:
            return True, " | ".join(signals)
        return False, None
    except:
        return False, None


# ============================================================
# 第三层：日线K线形态识别
# ============================================================
def check_daily_pattern(stock_code):
    """识别日线高胜率看涨K线形态"""
    try:
        df = ak.stock_zh_a_hist(symbol=stock_code, period="daily", adjust="qfq")
        if len(df) < 30:
            return False, None

        df = df.tail(15).reset_index(drop=True)
        latest = df.iloc[-1]
        prev = df.iloc[-2]

        signals = []

        # ---- 看涨吞没 ----
        if (prev['收盘'] < prev['开盘'] and
            latest['收盘'] > latest['开盘'] and
            latest['收盘'] > prev['开盘'] and
            latest['开盘'] < prev['收盘']):
            signals.append("看涨吞没")

        # ---- 锤子线 ----
        body = abs(latest['收盘'] - latest['开盘'])
        lower_shadow = min(latest['收盘'], latest['开盘']) - latest['最低']
        upper_shadow = latest['最高'] - max(latest['收盘'], latest['开盘'])
        if body > 0 and lower_shadow >= 2 * body and upper_shadow < body * 0.5:
            if latest['收盘'] <= df['收盘'].quantile(0.3):
                signals.append("锤子线")

        # ---- 刺透形态 ----
        if (prev['收盘'] < prev['开盘'] and
            latest['收盘'] > latest['开盘'] and
            latest['开盘'] < prev['收盘'] and
            latest['收盘'] > (prev['开盘'] + prev['收盘']) / 2):
            signals.append("刺透形态")

        # ---- 启明星（简化版）----
        if len(df) >= 3:
            d1, d2, d3 = df.iloc[-3], df.iloc[-2], df.iloc[-1]
            if (d1['收盘'] < d1['开盘'] and  # 第一天大阴
                abs(d2['收盘'] - d2['开盘']) < abs(d1['收盘'] - d1['开盘']) * 0.3 and  # 第二天小实体
                d3['收盘'] > d3['开盘'] and  # 第三天大阳
                d3['收盘'] > (d1['开盘'] + d1['收盘']) / 2):  # 阳线收盘超过阴线中点
                signals.append("启明星")

        # ---- 放量突破 ----
        vol_ma5 = df['成交量'].tail(6).head(5).mean()
        if latest['成交量'] > vol_ma5 * 1.5 and latest['涨跌幅'] > 2:
            signals.append("放量突破")

        # ---- 涨停后缩量回调（A股特色）----
        if len(df) >= 3:
            for i in range(-3, -1):
                day = df.iloc[i]
                if day['涨跌幅'] >= 9.8:
                    # 涨停后的日子成交量萎缩
                    after_days = df.iloc[i+1:]
                    if len(after_days) > 0 and after_days['成交量'].mean() < day['成交量'] * 0.7:
                        signals.append("涨停缩量回调")
                        break

        # ---- 缺口不回补（A股特色）----
        if latest['最低'] > prev['最高']:
            signals.append("向上跳空缺口")

        if signals:
            return True, " | ".join(signals)
        return False, None
    except:
        return False, None


# ============================================================
# 第四层：60分钟线确认（简化版）
# ============================================================
def check_60min_confirm(stock_code):
    """60分钟线趋势确认"""
    try:
        df = ak.stock_zh_a_hist_min_em(symbol=stock_code, period="60", adjust="")
        if len(df) < 20:
            return False, None

        df['MA20'] = df['收盘'].rolling(20).mean()
        latest = df.iloc[-1]

        signals = []
        # MA20拐头向上
        if df['MA20'].iloc[-1] > df['MA20'].iloc[-3]:
            signals.append("60分钟MA20拐头向上")

        # 价格在MA20上方
        if latest['收盘'] > latest['MA20']:
            signals.append("站上60分钟MA20")

        if len(signals) >= 1:
            return True, " | ".join(signals)
        return False, None
    except:
        return False, None


# ============================================================
# 全市场扫描主函数
# ============================================================
def full_scan(progress_callback=None):
    """
    全市场扫描，返回符合条件的股票列表
    progress_callback: 可选的进度回调函数，用于显示扫描进度
    """
    result = {
        'scan_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'market_env': '未知',
        'max_position': 0.3,
        'candidates': [],
        'stats': {
            'total': 0,
            'filtered': 0,
            'passed_weekly': 0,
            'passed_daily': 0,
            'passed_60min': 0,
        }
    }

    # 第一层：大盘环境
    env, max_pos = get_market_environment()
    result['market_env'] = env
    result['max_position'] = max_pos

    if progress_callback:
        progress_callback(f"📊 大盘环境：{env}（建议仓位上限：{max_pos*100:.0f}%）")

    # 获取全市场实时行情
    try:
        df_all = ak.stock_zh_a_spot_em()
    except Exception as e:
        result['error'] = f"获取行情数据失败: {e}"
        return result

    df_all['涨跌幅'] = pd.to_numeric(df_all['涨跌幅'], errors='coerce')
    df_all['成交量'] = pd.to_numeric(df_all['成交量'], errors='coerce')
    df_all['最新价'] = pd.to_numeric(df_all['最新价'], errors='coerce')

    result['stats']['total'] = len(df_all)

    # 预筛选
    df = df_all[
        (~df_all['名称'].str.contains('ST|退', na=False)) &
        (df_all['涨跌幅'] > -9.5) & (df_all['涨跌幅'] < 9.5) &
        (df_all['成交量'] > 0) &
        (df_all['最新价'] > 3) &  # 排除低价股
        (df_all['最新价'] < 200)   # 排除超高价股
    ]

    result['stats']['filtered'] = len(df)

    # 优先扫描：涨幅1%-7%区间
    watch_list = df[(df['涨跌幅'] >= 1) & (df['涨跌幅'] <= 7)]

    total = len(watch_list)
    for idx, (_, row) in enumerate(watch_list.iterrows()):
        code = row['代码']

        # 进度反馈
        if progress_callback and idx % 50 == 0:
            progress_callback(f"扫描中... {idx}/{total}（已发现 {len(result['candidates'])} 只）")

        # 第二层：周线支撑
        has_support, support_info = scan_weekly_support(code)
        if not has_support:
            continue
        result['stats']['passed_weekly'] += 1

        # 第三层：日线形态
        has_pattern, pattern_info = check_daily_pattern(code)
        if not has_pattern:
            continue
        result['stats']['passed_daily'] += 1

        # 第四层：60分钟确认
        has_60min, min_info = check_60min_confirm(code)
        if not has_60min:
            continue
        result['stats']['passed_60min'] += 1

        # 计算止损位（信号K线低点下方2%）
        try:
            daily = ak.stock_zh_a_hist(symbol=code, period="daily", adjust="qfq")
            stop_loss_price = round(daily.iloc[-1]['最低'] * 0.98, 2)
        except:
            stop_loss_price = round(row['最新价'] * 0.95, 2)

        result['candidates'].append({
            '代码': code,
            '名称': row['名称'],
            '最新价': row['最新价'],
            '涨跌幅': f"{row['涨跌幅']:.2f}%",
            '周线支撑': support_info,
            '日线形态': pattern_info,
            '60分钟确认': min_info,
            '建议止损': stop_loss_price,
            '建议仓位': f"{max_pos*100:.0f}%",
        })

    # 按涨跌幅排序
    result['candidates'].sort(key=lambda x: float(x['涨跌幅'].replace('%', '')), reverse=True)

    return result