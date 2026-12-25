"""Question, evidence, interpretation and action for each management decision."""

from .metrics import breakdown, measure, ratio


def money(x):
    return f"${x:,.2f}" if x is not None else "N/A"


def pct(x):
    return f"{x:.2%}" if x is not None else "N/A"


def story(rows: list[dict]) -> dict:
    if not rows:
        raise ValueError("No observations")
    total = measure(rows)
    findings = []

    def add(
        key,
        metric,
        question,
        headline,
        evidence,
        meaning,
        action,
        owner,
        kpi,
        limit,
        priority,
        groups,
    ):
        findings.append(
            dict(
                id=f"I{len(findings) + 1:02}",
                dimension=key,
                metric=metric,
                question=question,
                headline=headline,
                evidence=evidence,
                interpretation=meaning,
                action=action,
                owner=owner,
                monitor=kpi,
                limitation=limit,
                priority=priority,
                source="superstore_cleaned.csv",
                visual="Column chart",
                groups=groups,
            )
        )

    years = breakdown(rows, "year")
    if (
        list(years) != ["2014", "2015", "2016", "2017"]
        or len({r["order_date"].strftime("%Y-%m") for r in rows}) != 48
    ):
        raise ValueError("Annual comparison requires all 48 historical months")
    prev, last = years["2016"], years["2017"]
    growth = ratio(last["sales"] - prev["sales"], prev["sales"])
    if growth is None or prev["sales"] < 0:
        raise ValueError("Invalid growth baseline")
    add(
        "year",
        "sales",
        "Did sales grow in the final year?",
        f"Revenue grew {growth:.1%} in 2017"
        if growth > 0
        else f"Revenue fell {-growth:.1%} in 2017"
        if growth < 0
        else "Revenue was unchanged in 2017",
        f"{money(last['sales'])} in 2017 versus {money(prev['sales'])} in 2016.",
        f"Order count moved from {prev['orders']:,} to {last['orders']:,}. Check basket size alongside volume.",
        "Separate order volume and basket size by quarter before setting targets.",
        "Sales Director",
        "Revenue growth and average order value",
        "Historical sales do not predict future demand.",
        2,
        years,
    )
    for key, label, owner, meaning, action, limit, priority in [
        (
            "region",
            "region",
            "Regional Managers",
            "Revenue rankings alone can obscure differences in profit per sales dollar.",
            "Compare product mix and discount bands across the two regions.",
            "Regional product mixes may differ.",
            2,
        ),
        (
            "category",
            "category",
            "Category Managers",
            "A low margin leaves less room to absorb further price reductions.",
            "Review the lowest-margin category by sub-category before changing prices.",
            "Category averages can hide profitable products.",
            1,
        ),
    ]:
        groups = breakdown(rows, key)
        if len(groups) < 2 or any(g["margin"] is None for g in groups.values()):
            raise ValueError(f"Insufficient comparable {key} data")
        rank = sorted(groups, key=lambda k: groups[k]["margin"])
        low, high = rank[0], rank[-1]
        a, b = groups[low]["margin"], groups[high]["margin"]
        add(
            key,
            "margin",
            f"How do margins vary by {label}?",
            f"{high} leads {low} by {(b - a) * 100:.1f} percentage points"
            if b > a
            else f"All {label} margins are equal",
            f"{high} earned {pct(b)} versus {pct(a)} for {low}.",
            meaning,
            action,
            owner,
            f"Profit margin by {label}",
            limit,
            priority,
            groups,
        )
    bands = breakdown(rows, "band")
    bands = {k: bands[k] for k in ("No discount", "Up to 20%", "Over 20%")}
    high, base = bands["Over 20%"], bands["No discount"]
    add(
        "band",
        "margin",
        "How does profitability vary with discounts?",
        f"Margin was {pct(high['margin'])} on lines discounted over 20%",
        f"No-discount margin was {pct(base['margin'])}. The high-discount group covers {high['lines']:,} lines.",
        "A pricing review should account for which products were sold in each band.",
        "Pilot an approval rule on matched products and monitor volume as well as margin.",
        "Pricing Lead",
        "Margin and units sold",
        "The comparison is observational. It cannot establish causality.",
        1,
        bands,
    )
    segments = breakdown(rows, "segment")
    leader = max(segments, key=lambda k: segments[k]["gross_loss"])
    top = segments[leader]
    share = ratio(top["gross_loss"], total["gross_loss"])
    if share is None:
        raise ValueError("No gross losses to compare")
    add(
        "segment",
        "gross_loss",
        "Where are line-level losses concentrated?",
        f"{leader} accounts for {pct(share)} of gross losses",
        f"{money(top['gross_loss'])} of {money(total['gross_loss'])} across all segments.",
        f"The segment represents {pct(ratio(top['sales'], total['sales']))} of sales. Scale may explain part of the loss concentration.",
        "Rank loss-making products within the segment and review the largest contributors.",
        "Finance Lead",
        "Gross loss per sales dollar",
        "Loss-making lines can occur within profitable orders.",
        1,
        segments,
    )
    dates = [r["order_date"] for r in rows]
    return dict(period=f"{min(dates)} to {max(dates)}", totals=total, insights=findings)
