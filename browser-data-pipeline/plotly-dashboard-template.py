#!/usr/bin/env python3
"""
Plotly Interactive Dashboard Template
======================================
从 JSON/CSV 数据生成自包含的交互式 HTML 报告

使用步骤:
1. 修改 DATA_PATH 指向你的数据文件
2. 修改 clean_data() 适配你的字段
3. 根据需要增删 create_chart_*() 函数
4. python3 plotly-dashboard-template.py
5. 在浏览器中打开生成的 HTML 文件
"""

import json
import os
from collections import Counter
from datetime import datetime

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# ============================================================
# 配置
# ============================================================
DATA_PATH = "/tmp/scraper/enriched_latest.json"
OUTPUT_PATH = os.path.expanduser("~/Downloads/analysis_report.html")
REPORT_TITLE = "Platform Analytics Report"

# 暗色主题配色
BG_COLOR = "#0f1117"
CARD_BG = "#1a1d27"
TEXT_COLOR = "#e0e0e0"
ACCENT = "#6c63ff"
ACCENT2 = "#00d4aa"
GRID_COLOR = "#2a2d3a"
COLORS = px.colors.qualitative.Set3 + px.colors.qualitative.Pastel1


# ============================================================
# 数据加载与清洗 — 根据你的数据修改
# ============================================================
def load_data():
    with open(DATA_PATH, "r") as f:
        data = json.load(f)
    df = pd.DataFrame(data)
    return clean_data(df)


def clean_data(df):
    """清洗数据类型 — 根据你的字段修改"""
    numeric_cols = ["viewers", "follower_count", "sold_count", "num_reviews"]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)

    float_cols = ["rating", "avg_ship_days"]
    for col in float_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    bool_cols = ["is_verified"]
    for col in bool_cols:
        if col in df.columns:
            df[col] = df[col].apply(lambda x: x is True or x == "True")

    return df


# ============================================================
# 图表工厂
# ============================================================
charts = []  # (title, html_str)


def add_chart(fig, title, height=500):
    """统一样式并添加到图表列表"""
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, -apple-system, sans-serif", color=TEXT_COLOR),
        margin=dict(l=50, r=30, t=60, b=50),
        height=height,
    )
    fig.update_xaxes(gridcolor=GRID_COLOR, zerolinecolor=GRID_COLOR)
    fig.update_yaxes(gridcolor=GRID_COLOR, zerolinecolor=GRID_COLOR)
    charts.append((title, fig.to_html(full_html=False, include_plotlyjs=False)))


# ============================================================
# 图表定义 — 根据需要增删
# ============================================================

def create_chart_top_n(df, value_col, n=20, title="Top 20"):
    """水平柱状图 — Top N 排行"""
    top = df.nlargest(n, value_col)
    fig = go.Figure(go.Bar(
        y=top["username"][::-1],
        x=top[value_col][::-1],
        orientation="h",
        marker=dict(
            color=top[value_col][::-1],
            colorscale=[[0, "#2d1b69"], [0.5, ACCENT], [1, ACCENT2]],
        ),
        text=[f"{v:,}" for v in top[value_col][::-1]],
        textposition="outside",
    ))
    fig.update_layout(title=title, xaxis_title=value_col.replace("_", " ").title())
    add_chart(fig, title, 600)


def create_chart_scatter(df, x_col, y_col, size_col=None, color_col=None, title="Scatter"):
    """散点/气泡图"""
    kwargs = dict(x=x_col, y=y_col, hover_name="username", log_x=True, color_discrete_sequence=COLORS)
    if size_col:
        df_plot = df.copy()
        df_plot["_size"] = df_plot[size_col].clip(lower=100)
        kwargs["size"] = "_size"
        kwargs["size_max"] = 40
    if color_col:
        kwargs["color"] = color_col
    fig = px.scatter(df[df[x_col] > 0], title=title, **kwargs)
    fig.update_layout(xaxis_title=x_col.replace("_", " ").title(), yaxis_title=y_col.replace("_", " ").title())
    add_chart(fig, title, 550)


def create_chart_distribution(df, col, title="Distribution"):
    """直方图 + 帕累托累积分布"""
    fig = make_subplots(rows=1, cols=2, subplot_titles=("Histogram", "Cumulative (Pareto)"))

    fig.add_trace(go.Histogram(x=df[col], nbinsx=40, marker_color=ACCENT, opacity=0.8), row=1, col=1)

    sorted_df = df.sort_values(col, ascending=False).reset_index(drop=True)
    sorted_df["cum"] = sorted_df[col].cumsum() / sorted_df[col].sum() * 100
    sorted_df["rank_pct"] = (sorted_df.index + 1) / len(sorted_df) * 100

    fig.add_trace(go.Scatter(
        x=sorted_df["rank_pct"], y=sorted_df["cum"],
        mode="lines", line=dict(color=ACCENT2, width=3),
        fill="tozeroy", fillcolor="rgba(0,212,170,0.1)",
    ), row=1, col=2)

    fig.add_hline(y=80, line_dash="dash", line_color="#ffd93d", row=1, col=2)
    fig.update_layout(title=title, showlegend=False)
    add_chart(fig, title, 420)


def create_chart_category(df, cat_col, value_col, title="Category Overview"):
    """分类双轴图 (柱状 + 折线)"""
    stats = df.groupby(cat_col).agg(
        count=("username", "count"),
        total=((value_col, "sum")),
    ).sort_values("total", ascending=False).reset_index()

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Bar(x=stats[cat_col], y=stats["total"], name=f"Total {value_col}", marker_color=ACCENT), secondary_y=False)
    fig.add_trace(go.Scatter(x=stats[cat_col], y=stats["count"], name="Count", mode="lines+markers",
                             marker=dict(size=8, color=ACCENT2), line=dict(width=3, color=ACCENT2)), secondary_y=True)
    fig.update_layout(title=title, xaxis_tickangle=-40)
    add_chart(fig, title, 520)


def create_chart_tags(df, tags_col, n=30, title="Top Tags"):
    """标签频率柱状图"""
    all_tags = []
    for s in df[tags_col].dropna():
        for tag in str(s).split(","):
            tag = tag.strip()
            if tag and len(tag) > 1:
                all_tags.append(tag)

    tag_counts = Counter(all_tags).most_common(n)
    tag_df = pd.DataFrame(tag_counts, columns=["tag", "count"])

    fig = go.Figure(go.Bar(
        x=tag_df["count"][::-1], y=tag_df["tag"][::-1], orientation="h",
        marker=dict(color=tag_df["count"][::-1], colorscale=[[0, "#1a1d27"], [0.5, ACCENT], [1, ACCENT2]]),
    ))
    fig.update_layout(title=title, xaxis_title="Frequency")
    add_chart(fig, title, 700)


# ============================================================
# HTML 报告生成
# ============================================================

def generate_html(df, kpis):
    """生成自包含 HTML 报告"""
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    kpi_cards = "\n".join(f"""
    <div class="kpi-card">
      <div class="kpi-value">{v}</div>
      <div class="kpi-label">{label}</div>
    </div>""" for label, v in kpis)

    chart_sections = "\n".join(f"""
    <div class="chart-section">
      <h2>{title}</h2>
      {html}
    </div>""" for title, html in charts)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{REPORT_TITLE}</title>
<script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ font-family: 'Inter', sans-serif; background: {BG_COLOR}; color: {TEXT_COLOR}; }}
  .header {{
    background: linear-gradient(135deg, #1a1d27 0%, #2d1b69 50%, #1a3a2a 100%);
    padding: 50px 40px; text-align: center; border-bottom: 2px solid {ACCENT};
  }}
  .header h1 {{
    font-size: 2.5em; font-weight: 700;
    background: linear-gradient(135deg, {ACCENT}, {ACCENT2});
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
  }}
  .header .subtitle {{ font-size: 1.1em; color: #999; margin-top: 10px; }}
  .container {{ max-width: 1400px; margin: 0 auto; padding: 30px 20px; }}
  .kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 16px; margin-bottom: 40px; }}
  .kpi-card {{ background: {CARD_BG}; border-radius: 12px; padding: 20px; text-align: center; border: 1px solid #2a2d3a; transition: transform 0.2s; }}
  .kpi-card:hover {{ transform: translateY(-3px); border-color: {ACCENT}; }}
  .kpi-value {{ font-size: 1.8em; font-weight: 700; color: {ACCENT2}; }}
  .kpi-label {{ font-size: 0.85em; color: #888; margin-top: 5px; }}
  .chart-section {{ background: {CARD_BG}; border-radius: 16px; padding: 25px; margin-bottom: 25px; border: 1px solid #2a2d3a; }}
  .chart-section h2 {{ font-size: 1.1em; color: #999; margin-bottom: 15px; padding-left: 10px; border-left: 3px solid {ACCENT}; }}
  .footer {{ text-align: center; padding: 30px; color: #555; font-size: 0.85em; }}
</style>
</head>
<body>
<div class="header">
  <h1>{REPORT_TITLE}</h1>
  <div class="subtitle">Generated {now} | {len(df)} records</div>
</div>
<div class="container">
  <div class="kpi-grid">{kpi_cards}</div>
  {chart_sections}
</div>
<div class="footer">{REPORT_TITLE} | {now}</div>
</body>
</html>"""


# ============================================================
# 主流程
# ============================================================

def main():
    print("[+] Loading data...")
    df = load_data()
    print(f"[+] {len(df)} records loaded")

    # ── 生成图表 (根据你的数据增删) ──
    if "viewers" in df.columns:
        create_chart_top_n(df, "viewers", title="Top 20 by Viewers")
        create_chart_distribution(df, "viewers", title="Viewer Distribution & Pareto")

    if "sold_count" in df.columns:
        create_chart_top_n(df, "sold_count", title="Top 20 by Sales")

    if "follower_count" in df.columns and "viewers" in df.columns:
        create_chart_scatter(df, "follower_count", "viewers",
                            size_col="sold_count" if "sold_count" in df.columns else None,
                            color_col="category" if "category" in df.columns else None,
                            title="Followers vs Viewers")

    if "category" in df.columns and "viewers" in df.columns:
        create_chart_category(df, "category", "viewers", title="Category Overview")

    if "tags" in df.columns:
        create_chart_tags(df, "tags", title="Top Tags")

    # ── KPI 卡片 ──
    kpis = [
        ("Total Records", f"{len(df):,}"),
        ("Total Viewers", f"{df['viewers'].sum():,}" if "viewers" in df.columns else "N/A"),
        ("Avg Viewers", f"{df['viewers'].mean():.0f}" if "viewers" in df.columns else "N/A"),
        ("Median Viewers", f"{df['viewers'].median():.0f}" if "viewers" in df.columns else "N/A"),
        ("Total Followers", f"{df['follower_count'].sum():,}" if "follower_count" in df.columns else "N/A"),
        ("Total Sales", f"{df['sold_count'].sum():,}" if "sold_count" in df.columns else "N/A"),
        ("Avg Rating", f"{df['rating'].mean():.2f}" if "rating" in df.columns else "N/A"),
        ("Categories", f"{df['category'].nunique()}" if "category" in df.columns else "N/A"),
    ]

    # ── 生成 HTML ──
    html = generate_html(df, kpis)
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"\n[+] Report saved to: {OUTPUT_PATH}")
    print(f"    Charts: {len(charts)}")
    print(f"    Open in browser to view!")


if __name__ == "__main__":
    main()
