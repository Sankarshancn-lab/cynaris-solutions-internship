import streamlit as st
from eda_service import MAX_PROFILE_ROWS, generate_report, overview


def render_eda(df, dataset_key):
    st.subheader("Automated EDA")
    st.caption("Explore dataset quality and generate independent local profiling reports.")
    if st.session_state.get("eda_key") != dataset_key:
        st.session_state["eda_key"] = dataset_key
        st.session_state["eda_reports"] = {}
    cache = st.session_state.setdefault("eda_reports", {})
    summary = overview(df)
    if int(summary["missing"]["missing"].sum()) or summary["duplicates"]:
        st.warning("Data quality issues detected. Review missing values and duplicates before reporting.")
    else:
        st.success("No missing cells or exact duplicate rows detected.")
    tabs = st.tabs(["Data quality", "Numerical", "Categorical", "Correlations", "HTML reports"])
    with tabs[0]:
        st.write(f"Exact duplicate rows: {summary['duplicates']:,}")
        st.dataframe(summary["missing"], hide_index=True, use_container_width=True)
    with tabs[1]:
        if summary["numeric"].empty:
            st.info("No numerical columns.")
        else:
            st.dataframe(summary["numeric"], use_container_width=True)
    with tabs[2]:
        if summary["categorical"].empty:
            st.info("No categorical columns.")
        else:
            # Mixed types in describe() can fail Arrow serialization; strings are display only.
            st.dataframe(summary["categorical"].fillna("").astype(str), use_container_width=True)
    with tabs[3]:
        if summary["correlation"].empty:
            st.info("At least two numerical columns are required.")
        else:
            st.caption("Pearson correlations; recognized identifier and postal-code fields excluded. Constant combinations may be undefined.")
            st.dataframe(summary["correlation"].round(3), use_container_width=True)
    with tabs[4]:
        st.info(f"Reports profile {min(len(df), MAX_PROFILE_ROWS):,} of {len(df):,} rows. "
                "For larger data, a reproducible random sample is used. "
                "Sweetviz excludes nonnumeric columns with more than 200 distinct values.")
        if st.button("Clear reports", disabled=not cache):
            cache.clear()
        a, b = st.columns(2)
        for col, engine, label in [(a, "ydata", "ydata-profiling"), (b, "sweetviz", "Sweetviz")]:
            with col:
                if st.button("Generate " + label, key="generate_" + engine):
                    with st.spinner("Creating local HTML report…"):
                        try:
                            cache[engine] = generate_report(df, engine)
                        except Exception as exc:
                            st.error(str(exc))
                if engine in cache:
                    raw, meta = cache[engine]
                    st.success(f"{meta['rows_profiled']:,} rows • {len(meta['columns_profiled'])} columns • {meta['seconds']} s")
                    if meta["excluded_columns"]:
                        st.caption("Excluded: " + ", ".join(meta["excluded_columns"]))
                    st.download_button("Download " + label + " HTML", raw,
                                       file_name=engine + "_report.html", mime="text/html", key="download_" + engine)
        st.caption("HTML reports are downloaded rather than injected into the app. "
                   "Open reports only from trusted datasets; they may contain data values.")
