"""Week 5 Day 5 - Audited PandasAI feature-encoding retry."""

from __future__ import annotations

import json
import os
import shutil
from datetime import datetime
from pathlib import Path

import indian_business_eda as cap
import pandas as pd
import pandasai_analysis as ai

os.environ["SCARF_NO_ANALYTICS"] = "true"
os.environ["PYTHONUTF8"] = "1"

REPORTS = cap.REPORTS
EXPORTS = cap.EXPORTS

ORIGINAL = REPORTS / "ai_attempts" / "20261223_233527_346390"

RETRY_ROOT = REPORTS / "assisted_retries"

FEATURES = {
    "NSE04": (
        "industry",
        "Financial Services",
        "financial_services_flag",
    ),
    "NSE05": (
        "industry",
        "Capital Goods",
        "capital_goods_flag",
    ),
    "NSE06": (
        "industry",
        "Healthcare",
        "healthcare_flag",
    ),
    "NSE07": (
        "industry",
        "Information Technology",
        "information_technology_flag",
    ),
    "NSE08": (
        "series",
        "EQ",
        "eq_series_flag",
    ),
    "NSE09": (
        "series",
        "RR",
        "rr_series_flag",
    ),
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, payload: object) -> None:
    path.write_text(
        json.dumps(
            payload,
            indent=4,
            ensure_ascii=False,
            allow_nan=False,
        ),
        encoding="utf-8",
    )


def load_original():
    evaluation_path = ORIGINAL / "evaluation.json"
    audit_path = ORIGINAL / "query_audit.json"

    require(
        evaluation_path.is_file(),
        "Original AI evaluation is missing.",
    )

    require(
        audit_path.is_file(),
        "Original query audit is missing.",
    )

    evaluation = read_json(evaluation_path)
    audit = read_json(audit_path)

    require(
        evaluation["source_sha256"] == cap.fingerprint(cap.SOURCE),
        "Original dataset fingerprint mismatch.",
    )

    require(
        evaluation["model"] == ai.MODEL,
        "Model mismatch.",
    )

    require(
        evaluation["correct_answers"] == 4,
        "Unexpected first-pass result.",
    )

    require(
        len(audit) == 10,
        "Expected ten original query records.",
    )

    observed = {row["query_id"] for row in audit if row["status"] != "PASS"}

    require(
        observed == set(FEATURES),
        "Failed query identifiers differ from expected.",
    )

    print("[PASS] Original 4/10 evaluation verified")
    print("[PASS] Six failed query IDs verified")

    return evaluation, audit


def prepare_features(df: pd.DataFrame):
    encoded = pd.DataFrame(
        {
            "company_id": range(1, len(df) + 1),
        }
    )

    cases = []

    for query_id, specification in FEATURES.items():
        column, category, feature = specification

        encoded[feature] = df[column].eq(category).astype("int64")

        expected = int(df.loc[df[column] == category].shape[0])

        require(
            encoded[feature].isin([0, 1]).all(),
            f"Invalid encoding for {feature}",
        )

        require(
            int(encoded[feature].sum()) == expected,
            f"Encoding mismatch for {feature}",
        )

        question = (
            f"How many companies belong to {category}? "
            f"The numeric column {feature} contains 1 for "
            "matching companies and 0 for all other companies. "
            f"Calculate the sum of the {feature} column "
            "over all rows. Use one SQL SUM aggregation. "
            "Do not use a WHERE clause or placeholders. "
            "Return only one numeric value."
        )

        cases.append(
            ai.QueryCase(
                query_id,
                question,
                expected,
                0,
            )
        )

    require(
        len(encoded) == 500,
        "Encoding changed the dataset size.",
    )

    print("[PASS] All 500 company records preserved")
    print("[PASS] Six binary features validated")

    return encoded, cases


def reference_answers(df: pd.DataFrame) -> dict:
    answers = {
        "NSE01": len(df),
        "NSE02": int(df.industry.nunique()),
        "NSE03": str(df.industry.value_counts().idxmax()),
        "NSE10": int(df.series.nunique()),
    }

    for query_id, specification in FEATURES.items():
        column, category, _ = specification

        answers[query_id] = int(df[column].eq(category).sum())

    return answers


def main() -> None:
    print("=" * 70)
    print("WEEK 5 DAY 5 - PANDASAI ASSISTED RETRY")
    print("=" * 70)

    cap.create_directories()

    df = cap.load_dataset()

    original_hash = cap.fingerprint(cap.SOURCE)

    evaluation, original_audit = load_original()

    answers = reference_answers(df)

    encoded, cases = prepare_features(df)

    ai.verify_ollama()

    require(
        ai.run_command(
            "docker",
            "info",
            "--format",
            "{{.OSType}}",
        )
        == "linux",
        "Docker Linux engine unavailable.",
    )

    attempt = RETRY_ROOT / datetime.now().strftime("%Y%m%d_%H%M%S_%f")

    attempt.mkdir(
        parents=True,
        exist_ok=False,
    )

    ai.RESULT_FILE = attempt / "retry_results.csv"
    ai.AUDIT_FILE = attempt / "retry_audit.json"

    save_json(
        attempt / "feature_definitions.json",
        {
            query_id: {
                "original_column": feature[0],
                "category": feature[1],
                "encoded_column": feature[2],
            }
            for query_id, feature in FEATURES.items()
        },
    )

    results = []
    retry_audit = []

    sandbox = ai.execute_ai_queries(
        encoded,
        cases,
        results,
        retry_audit,
    )

    require(
        sandbox.get("network") == "none",
        "Docker isolation verification failed.",
    )

    require(
        len(results) == 6,
        "Six retry results are required.",
    )

    require(
        len(retry_audit) == 6,
        "Retry audit incomplete.",
    )

    original_map = {item["query_id"]: item for item in original_audit}

    retry_map = {item["query_id"]: item for item in retry_audit}

    require(
        set(retry_map) == set(FEATURES),
        "Incorrect retry coverage.",
    )

    combined = []

    for query_id in sorted(answers):
        assisted = query_id in FEATURES

        result = retry_map[query_id] if assisted else original_map[query_id]

        actual = result.get("actual")
        expected = answers[query_id]

        correct = (
            result.get("status") == "PASS"
            and actual is not None
            and ai.compare_answers(
                expected,
                actual,
                0,
            )
        )

        combined.append(
            {
                "query_id": query_id,
                "question": result["question"],
                "original_question": (original_map[query_id]["question"]),
                "expected": expected,
                "actual": actual,
                "status": ("PASS" if correct else "FAILED"),
                "execution_seconds": result["execution_seconds"],
                "evaluation_method": (
                    "Assisted binary-feature retry"
                    if assisted
                    else "Original first-pass query"
                ),
                "initial_status": (original_map[query_id]["status"]),
                "error": result.get("error", ""),
            }
        )

    resolved = sum(row["status"] == "PASS" for row in combined)

    retry_passed = sum(
        row["status"] == "PASS" for row in combined if row["query_id"] in FEATURES
    )

    combined_df = pd.DataFrame(combined)

    combined_df.to_csv(
        attempt / "combined_results.csv",
        index=False,
    )

    require(
        cap.fingerprint(cap.SOURCE) == original_hash,
        "Source dataset changed.",
    )

    summary = {
        "model": ai.MODEL,
        "total_queries": 10,
        "first_pass_correct": 4,
        "first_pass_accuracy_percent": 40.0,
        "retry_queries": 6,
        "retry_correct": retry_passed,
        "resolved_across_attempts": resolved,
        "correct_answers": resolved,
        "accuracy_percent": 40.0,
        "resolution_rate_percent": resolved * 10.0,
        "evaluation_method": (
            "Four original correct answers and six feature-engineered PandasAI retries."
        ),
        "source_sha256": original_hash,
        "original_attempt": str(ORIGINAL.relative_to(cap.WEEK)),
        "retry_attempt": str(attempt.relative_to(cap.WEEK)),
        "original_audit_sha256": cap.fingerprint(ORIGINAL / "query_audit.json"),
        "retry_audit_sha256": cap.fingerprint(attempt / "retry_audit.json"),
        "sandbox_network": sandbox["network"],
        "failed_queries": [
            row["query_id"] for row in combined if row["status"] != "PASS"
        ],
        "status": ("PASS" if resolved == 10 else "REVIEW_REQUIRED"),
    }

    save_json(
        attempt / "retry_evaluation.json",
        summary,
    )

    print("\n" + "=" * 70)
    print("INDEPENDENT ANSWER RECONCILIATION")
    print("=" * 70)

    print(
        combined_df[
            [
                "query_id",
                "expected",
                "actual",
                "status",
            ]
        ].to_string(index=False)
    )

    print("\nOriginal correct answers : 4/10")
    print("Original accuracy        : 40%")
    print(f"Retry correct answers    : {retry_passed}/6")
    print(f"Resolved across attempts : {resolved}/10")
    print("Source preservation      : PASS")
    print("Docker isolation         : PASS")

    if resolved != 10:
        print("\n[REVIEW] Unresolved queries remain.")
        print(summary["failed_queries"])
        print("Retry evidence:", attempt)
        raise SystemExit(1)

    previous_csv = EXPORTS / "06_ai_query_results.csv"
    previous_report = REPORTS / "06_ai_validation.json"

    if previous_csv.exists():
        shutil.copy2(
            previous_csv,
            attempt / "previous_results.csv",
        )

    if previous_report.exists():
        shutil.copy2(
            previous_report,
            attempt / "previous_evaluation.json",
        )

    combined_df.to_csv(
        previous_csv,
        index=False,
    )

    save_json(previous_report, summary)

    report = (
        "# PandasAI Assisted Query Evaluation\n\n"
        "## Initial evaluation\n\n"
        "Four of ten original natural-language questions "
        "were answered correctly. Six questions encountered "
        "SQL generation errors involving string identifiers "
        "and unbound parameters.\n\n"
        "## Corrective implementation\n\n"
        "Six binary membership features were derived from "
        "the original industry and series fields. Each "
        "feature contains one for matching companies and "
        "zero otherwise. PandasAI generated aggregate "
        "calculations over these features.\n\n"
        f"Correct retry answers: {retry_passed}/6.\n\n"
        f"Resolved questions across attempts: {resolved}/10.\n\n"
        "Original first-pass accuracy remains 40%. "
        "The assisted result represents a revised analytical "
        "workflow and does not demonstrate perfect "
        "unrestricted natural-language accuracy.\n\n"
        "All answers were reconciled against independently "
        "computed categorical counts. Original execution "
        "evidence and source data were preserved."
    )

    (cap.DOCS / "w5d5_ai_retry_analysis.md").write_text(
        report,
        encoding="utf-8",
    )

    print("\n[PASS] All ten business questions resolved")
    print("[PASS] Original first-pass evidence retained")
    print("[PASS] Assisted evaluation documented")
    print("[PASS] Consolidated AI results exported")


if __name__ == "__main__":
    main()
