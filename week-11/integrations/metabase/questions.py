"""One ordered set of questions, dashboard positions and validation targets."""

from math import isclose

CARDS = [
    ("Revenue (USD)", "sales", None, "scalar"),
    ("Net profit (USD)", "profit", None, "scalar"),
    ("Profit margin (%)", "margin", None, "scalar"),
    ("Distinct orders", "orders", None, "scalar"),
    ("Annual revenue (USD)", "sales", "order_year", "bar"),
    ("Regional profit (USD)", "profit", "region", "bar"),
    ("Category margin (%)", "margin", "category", "bar"),
    ("Loss by segment (USD)", "gross_loss", "segment", "bar"),
]
DIMS = {
    "order_year": "year",
    "category": "category",
    "region": "region",
    "segment": "segment",
}
FILTERS = ("region", "category", "segment")
EXTRA = [
    (
        "Margin by discount band",
        "SELECT discount_band, 100*sum(profit)/nullif(sum(sales),0) AS margin_pct FROM public.retail_performance GROUP BY 1 ORDER BY 1",
        "margin",
        "band",
    ),
    (
        "Orders by region",
        "SELECT region, count(DISTINCT order_key) AS orders FROM public.retail_performance GROUP BY 1 ORDER BY 1",
        "orders",
        "region",
    ),
]


def field(identifier):
    return ["field", identifier, None]


def query(db, table, fields, metric, group):
    def total(column):
        return ["sum", field(fields[column])]

    if metric == "margin":
        agg = ["*", 100.0, ["/", total("profit"), total("sales")]]
    elif metric == "orders":
        agg = ["distinct", field(fields["order_key"])]
    else:
        agg = total(metric)
    body = {"source-table": table, "aggregation": [agg]}
    if group:
        body["breakout"] = [field(fields[group])]
        body["order-by"] = [["asc", field(fields[group])]]
    return {"database": db, "type": "query", "query": body}


def target(fields, key):
    return ["dimension", field(fields[key])]


def layout(ids, fields):
    cards = []
    for n, cid in enumerate(ids):
        cards.append(
            dict(
                id=-n - 1,
                card_id=cid,
                row=0 if n < 4 else 4 + (n - 4) // 2 * 7,
                col=6 * n if n < 4 else n % 2 * 12,
                size_x=6 if n < 4 else 12,
                size_y=4 if n < 4 else 7,
                visualization_settings={},
                parameter_mappings=[
                    dict(parameter_id=k, card_id=cid, target=target(fields, k))
                    for k in FILTERS
                ],
            )
        )
    params = [
        dict(
            id=k,
            name=k.title(),
            slug=k,
            type="string/=",
            sectionId="string",
            isMultiSelect=True,
        )
        for k in FILTERS
    ]
    return {"parameters": params, "dashcards": cards}


def check_result(rows, metric, expected):
    if len(rows) != len(expected):
        raise ValueError("Row count mismatch " + metric)
    actual = {str(row[0]) if len(row) == 2 else "total": row[-1] for row in rows}
    if actual.keys() != expected.keys():
        raise ValueError("Group mismatch " + metric)
    for k, v in actual.items():
        wanted = float(expected[k][metric]) * (100 if metric == "margin" else 1)
        if not isclose(
            float(v),
            wanted,
            abs_tol=1e-6 if metric == "margin" else 0.005,
            rel_tol=1e-10,
        ):
            raise ValueError("KPI mismatch " + metric + " " + k)
