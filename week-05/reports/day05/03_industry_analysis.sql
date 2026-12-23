WITH industry_counts AS (
        SELECT
            industry,
            COUNT(*) AS company_count
        FROM companies
        GROUP BY industry
    ),
    industry_shares AS (
        SELECT
            industry,
            company_count,
            100.0 * company_count /
            SUM(company_count) OVER () AS share_percent
        FROM industry_counts
    )
    SELECT
        industry,
        company_count,
        share_percent,
        SUM(share_percent) OVER (
            ORDER BY company_count DESC, industry ASC
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS cumulative_share,
        DENSE_RANK() OVER (
            ORDER BY company_count DESC
        ) AS industry_rank
    FROM industry_shares
    ORDER BY company_count DESC, industry ASC