import plotly.graph_objects as go

TEAL = "#21C7AE"
NAVY = "#0B1424"
TEXT = "#E8EEF7"
COLORS = [TEAL, "#60A5FA", "#FBBF24", "#A78BFA", "#F472B6", "#34D399", "#FB7185", "#CBD5E1"]


def plotly_figure(s):
    kind = s["kind"]
    fig = go.Figure()
    if kind in {"Bar", "Histogram"}:
        fig.add_trace(go.Bar(x=s["labels"], y=s["values"], marker_color=TEAL))
        if kind == "Histogram":
            fig.update_layout(bargap=0)
    elif kind == "Line":
        fig.add_trace(go.Scatter(x=s["labels"], y=s["values"], mode="lines+markers", line={"color": TEAL}))
    elif kind == "Scatter":
        fig.add_trace(go.Scatter(x=[p[0] for p in s["points"]], y=[p[1] for p in s["points"]],
                                 mode="markers", marker={"color": TEAL, "opacity": .65}))
    elif kind == "Box":
        boxes = s["boxes"]
        fig.add_trace(go.Box(x=s["labels"], lowerfence=[p[0] for p in boxes],
                             q1=[p[1] for p in boxes], median=[p[2] for p in boxes],
                             q3=[p[3] for p in boxes], upperfence=[p[4] for p in boxes],
                             marker_color=TEAL, name="Box", boxpoints=False))
        if s["outliers"]:
            fig.add_trace(go.Scatter(x=[s["labels"][p[0]] for p in s["outliers"]],
                                     y=[p[1] for p in s["outliers"]], mode="markers",
                                     marker={"color": "#FBBF24", "size": 5}, name="Outliers"))
    elif kind == "Heatmap":
        fig.add_trace(go.Heatmap(x=s["labels"], y=s["labels"], z=s["matrix"], zmin=-1, zmax=1,
                                 colorscale="RdBu", colorbar={"title": "r"}))
    elif kind == "Donut":
        fig.add_trace(go.Pie(labels=s["labels"], values=s["values"], hole=.5,
                             marker={"colors": COLORS}, textinfo="percent", sort=False))
    else:
        fig.add_trace(go.Treemap(labels=s["labels"], parents=[""]*len(s["labels"]),
                                values=s["values"], marker={"colors": [COLORS[i % len(COLORS)] for i in range(len(s["labels"]))]}))
    fig.update_layout(template="plotly_dark", paper_bgcolor=NAVY, plot_bgcolor=NAVY,
                      font={"color": TEXT}, height=445, margin={"l": 45, "r": 20, "t": 60, "b": 70},
                      title={"text": s["title"], "font": {"size": 16}}, showlegend=kind in {"Donut", "Box"})
    if kind not in {"Donut", "Treemap", "Heatmap"}:
        fig.update_xaxes(title_text=s["x_title"], automargin=True)
        fig.update_yaxes(title_text=s["y_title"], automargin=True)
    if kind in {"Bar", "Histogram", "Line", "Box"}:
        fig.update_xaxes(type="category")
    return fig


def echarts_options(s):
    kind = s["kind"]
    options = {"backgroundColor": NAVY, "color": COLORS, "animation": False,
               "title": {"text": s["title"], "textStyle": {"fontSize": 15, "color": TEXT}},
               "textStyle": {"color": TEXT},
               "tooltip": {"trigger": "item", "renderMode": "richText"},
               "grid": {"left": 18, "right": 20, "top": 65, "bottom": 72, "containLabel": True}}
    if kind in {"Bar", "Histogram", "Line", "Box"}:
        options["xAxis"] = {"type": "category", "data": s["labels"], "name": s["x_title"],
                            "nameLocation": "middle", "nameGap": 53,
                            "axisLabel": {"rotate": 30, "overflow": "truncate", "width": 105}}
        options["yAxis"] = {"type": "value", "name": s["y_title"]}
        if kind in {"Bar", "Histogram", "Line"}:
            options["series"] = [{"type": "line" if kind == "Line" else "bar", "data": s["values"],
                                  "name": s["y_title"]}]
            if kind == "Histogram":
                options["series"][0]["barCategoryGap"] = "0%"
        else:
            options["series"] = [{"type": "boxplot", "data": s["boxes"], "name": "Box"}]
            if s["outliers"]:
                options["series"].append({"type": "scatter", "data": s["outliers"], "symbolSize": 5, "name": "Outliers"})
        if len(s["labels"]) > 12:
            options["dataZoom"] = [{"type": "inside", "xAxisIndex": 0}, {"type": "slider", "bottom": 8}]
    elif kind == "Scatter":
        options["xAxis"] = {"type": "value", "name": s["x_title"], "scale": True}
        options["yAxis"] = {"type": "value", "name": s["y_title"], "scale": True}
        options["series"] = [{"type": "scatter", "data": s["points"], "symbolSize": 7}]
        options["dataZoom"] = [{"type": "inside", "xAxisIndex": 0}, {"type": "inside", "yAxisIndex": 0}]
    elif kind == "Heatmap":
        options["xAxis"] = {"type": "category", "data": s["labels"], "axisLabel": {"rotate": 30}}
        options["yAxis"] = {"type": "category", "data": s["labels"]}
        options["visualMap"] = {"min": -1, "max": 1, "calculable": True, "orient": "horizontal",
                                "left": "center", "bottom": 4, "inRange": {"color": ["#B91C1C", "#F8FAFC", "#1D4ED8"]}}
        data = [[j, i, v] for i, row in enumerate(s["matrix"]) for j, v in enumerate(row) if v is not None]
        options["series"] = [{"type": "heatmap", "data": data}]
    else:
        data = [{"name": n, "value": v} for n, v in zip(s["labels"], s["values"])]
        if kind == "Donut":
            options["series"] = [{"type": "pie", "radius": ["40%", "72%"], "data": data,
                                  "label": {"show": True, "formatter": "{d}%"}}]
            options["legend"] = {"type": "scroll", "bottom": 0, "textStyle": {"color": TEXT}}
        else:
            options["series"] = [{"type": "treemap", "data": data, "roam": False,
                                  "breadcrumb": {"show": False}, "top": 55}]
    return options
