"""Create a reproducible management memo from the validated analytics."""

from .narrative import money, pct


def memo(report):
    t = report["totals"]
    insights = report["insights"]
    if len(insights) != 5 or len({item["id"] for item in insights}) != 5:
        raise ValueError("Five distinct insights required")
    sections = [
        "# MetricLoom BI | Where should we protect margin?",
        f"Historical Superstore review · {report['period']} · USD",
        "## Decision for management",
        "Approve a matched-product pricing pilot and a review of loss-making products. Compare units and margin before expanding the pilot.",
        f"Across {t['orders']:,} orders, revenue was {money(t['sales'])} and net profit was {money(t['profit'])}. The overall margin was {pct(t['margin'])}. Gross loss on {t['loss_lines']:,} negative lines reached {money(t['gross_loss'])}.",
        "## Five findings",
    ]
    for item in insights:
        sections.extend(
            [
                f"### {item['id']} · {item['headline']}",
                item["question"],
                item["evidence"] + " " + item["interpretation"],
                f"**{item['owner']} · P{item['priority']}** — {item['action']}",
                f"Track {item['monitor'].lower()}. {item['limitation']}",
                f"Evidence comes from {item['id']} in evidence.csv, grouped by {item['dimension']}.",
            ]
        )
    sections.extend(
        [
            "## Review sequence",
            "P1 owners should review product mix and discount exposure first. P2 owners should compare quarterly sales, order counts and regional mix at the next planning review.",
            "## Basis and limitations",
            f"The analysis uses {t['lines']:,} lines from superstore_cleaned.csv. Margin divides total profit by total sales. Gross loss sums only the absolute value of negative lines. Net profit includes gains and losses. A total of {t['loss_products']:,} product IDs recorded negative aggregate profit. Product IDs and names can group different lines.",
            "These historical comparisons establish associations. The proposed actions have no assumed financial return.",
        ]
    )
    return "\n\n".join(sections) + "\n"
