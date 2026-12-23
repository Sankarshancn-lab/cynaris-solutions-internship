"""Week 5 Day 1: Validated local PandasAI business analytics."""

from __future__ import annotations

import ast
import hashlib
import json
import math
import os
import statistics
import subprocess
import tempfile
import time
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from importlib.metadata import distributions, version
from pathlib import Path

import pandas as pd

WEEK = Path(__file__).resolve().parents[1]
ROOT = WEEK.parent

SOURCE = (
    ROOT / "week-02-python-data-analysis" / "outputs" / "exports" / "clean_data.csv"
)

EXPORTS = WEEK / "outputs" / "exports"
REPORTS = WEEK / "reports"
NOTEBOOKS = WEEK / "notebooks"
TESTS = WEEK / "tests"
DOCS = WEEK / "docs"

MODEL = "qwen2.5-coder:3b"
OLLAMA_URL = "http://127.0.0.1:11434"

RESULT_FILE = EXPORTS / "w5d1_query_results.csv"
AUDIT_FILE = REPORTS / "w5d1_query_audit.json"
VALIDATION_FILE = REPORTS / "w5d1_validation.json"

os.environ["SCARF_NO_ANALYTICS"] = "true"
os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
os.environ["LITELLM_TELEMETRY"] = "False"


@dataclass(frozen=True)
class QueryCase:
    """A natural-language question and independent reference answer."""

    query_id: str
    question: str
    expected: float | int | str
    tolerance: float = 0.01


def create_directories() -> None:
    for directory in (
        EXPORTS,
        REPORTS,
        NOTEBOOKS,
        TESTS,
        DOCS,
    ):
        directory.mkdir(parents=True, exist_ok=True)


def fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, payload: object) -> None:
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def run_command(*args: str) -> str:
    result = subprocess.run(
        args,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        text=True,
        check=True,
        timeout=60,
    )
    return result.stdout.strip()


def verify_ollama() -> None:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    with opener.open(
        f"{OLLAMA_URL}/api/tags",
        timeout=10,
    ) as response:
        payload = json.load(response)

    models = {model["name"] for model in payload.get("models", [])}

    if MODEL not in models:
        raise RuntimeError(f"Required local Ollama model not found: {MODEL}")

    print(f"[PASS] Ollama model available: {MODEL}")


def load_dataset() -> pd.DataFrame:
    if not SOURCE.is_file():
        raise FileNotFoundError(SOURCE)

    data = pd.read_csv(SOURCE)

    required = {
        "sales",
        "profit",
        "customer_id",
        "order_id",
        "quantity",
        "region",
        "category",
        "sub_category",
        "discount",
    }

    if not required.issubset(data.columns):
        missing = required.difference(data.columns)
        raise ValueError(f"Missing columns: {missing}")

    if data.shape != (9994, 21):
        raise ValueError(f"Unexpected source dimensions: {data.shape}")

    if data.isna().any().any():
        raise ValueError("Source contains missing values.")

    if data.duplicated().any():
        raise ValueError("Source contains duplicate rows.")

    for column in ("sales", "profit", "quantity", "discount"):
        data[column] = pd.to_numeric(
            data[column],
            errors="raise",
        )

    if not math.isclose(
        data["sales"].sum(),
        2297200.86,
        abs_tol=0.01,
        rel_tol=0,
    ):
        raise ValueError("Revenue reconciliation failed.")

    if not math.isclose(
        data["profit"].sum(),
        286397.02,
        abs_tol=0.01,
        rel_tol=0,
    ):
        raise ValueError("Profit reconciliation failed.")

    print(f"[PASS] Dataset dimensions: {data.shape}")
    print("[PASS] Missing values: 0")
    print("[PASS] Duplicate rows: 0")
    print("[PASS] Revenue and profit reconciled")

    return data


def prepare_ai_dataset(data: pd.DataFrame) -> pd.DataFrame:
    """Expose only fields necessary for approved analytics."""

    columns = [
        "sales",
        "profit",
        "customer_id",
        "order_id",
        "quantity",
        "region",
        "category",
        "sub_category",
        "discount",
    ]

    ai_data = data[columns].copy()

    for column in ("customer_id", "order_id"):
        ai_data[column] = pd.factorize(ai_data[column])[0] + 1

    return ai_data


def build_queries(data: pd.DataFrame) -> list[QueryCase]:
    """Calculate references independently using ordinary Pandas."""

    revenue = float(data["sales"].sum())
    profit = float(data["profit"].sum())
    orders = int(data["order_id"].nunique())

    return [
        QueryCase(
            "Q01",
            "What is the total sales revenue?",
            revenue,
        ),
        QueryCase(
            "Q02",
            "What is the total profit?",
            profit,
        ),
        QueryCase(
            "Q03",
            "How many distinct customers are there?",
            int(data["customer_id"].nunique()),
            0,
        ),
        QueryCase(
            "Q04",
            "How many distinct orders are there?",
            orders,
            0,
        ),
        QueryCase(
            "Q05",
            "What is the total quantity of products sold?",
            int(data["quantity"].sum()),
            0,
        ),
        QueryCase(
            "Q06",
            "Which region has the highest total sales revenue? "
            "Return only the region name.",
            str(data.groupby("region")["sales"].sum().idxmax()),
        ),
        QueryCase(
            "Q07",
            "Which sub_category has the highest total sales? "
            "Return only the subcategory name.",
            str(data.groupby("sub_category")["sales"].sum().idxmax()),
        ),
        QueryCase(
            "Q08",
            "Calculate average order value as total sales "
            "divided by the number of distinct order_id values.",
            revenue / orders,
        ),
        QueryCase(
            "Q09",
            "How many individual transaction rows have profit strictly below zero?",
            int((data["profit"] < 0).sum()),
            0,
        ),
        QueryCase(
            "Q10",
            "Calculate the overall profit margin as "
            "100 multiplied by total profit divided by total sales. "
            "Return the percentage as a number.",
            profit / revenue * 100,
        ),
    ]


def extract_scalar(response: object) -> float | int | str:
    """Extract a single value without interpreting arbitrary prose."""

    if "error" in type(response).__name__.lower():
        raise ValueError(str(response))

    value = getattr(response, "value", response)

    if isinstance(value, pd.DataFrame):
        if value.shape != (1, 1):
            raise ValueError("Expected a single scalar result.")
        value = value.iloc[0, 0]

    if hasattr(value, "item") and not isinstance(value, str):
        value = value.item()

    if isinstance(value, bool):
        raise ValueError("Boolean answer is not a valid result.")

    if not isinstance(value, (int, float, str)):
        raise ValueError(f"Unsupported answer type: {type(value).__name__}")

    return value


def compare_answers(
    expected: float | int | str,
    actual: float | int | str,
    tolerance: float = 0.01,
) -> bool:
    """Compare numeric or categorical answers strictly."""

    if isinstance(expected, str):
        return (
            isinstance(actual, str)
            and expected.strip().casefold() == actual.strip().casefold()
        )

    if isinstance(actual, bool):
        return False

    try:
        numeric = float(str(actual).strip().replace(",", ""))
    except (ValueError, TypeError):
        return False

    return math.isclose(
        float(expected),
        numeric,
        abs_tol=tolerance,
        rel_tol=0,
    )


def approve_question(
    question: str,
    cases: list[QueryCase],
) -> None:
    """Restrict this demonstration to validated question types."""

    if not question.strip():
        raise ValueError("Empty question.")

    approved = {case.question for case in cases}

    if question not in approved:
        raise ValueError("Question is outside the approved analytical scope.")


def validate_question_handling(
    cases: list[QueryCase],
) -> list[dict]:
    invalid_questions = [
        "",
        "Which one is best?",
        "What is the company's future stock price?",
    ]

    results = []

    for question in invalid_questions:
        rejected = False

        try:
            approve_question(question, cases)
        except ValueError:
            rejected = True

        results.append(
            {
                "question": question,
                "rejected": rejected,
                "handled_by": "application_scope_validator",
            }
        )

    if not all(item["rejected"] for item in results):
        raise RuntimeError("Question validation failed.")

    print("[PASS] Invalid/ambiguous/unsupported question handling")

    return results


def docker_running_ids() -> set[str]:
    output = run_command(
        "docker",
        "ps",
        "--no-trunc",
        "--format",
        "{{.ID}}",
    )

    return set(output.splitlines()) if output else set()


class OfflineContainerCreation:
    """Temporarily enforce offline Docker container creation."""

    def __enter__(self):
        from docker.models.containers import ContainerCollection

        self.collection = ContainerCollection
        self.original = ContainerCollection.create
        self.created_ids = []

        original_create = self.original
        created_ids = self.created_ids

        def offline_create(collection, *args, **kwargs):
            if kwargs.get("privileged"):
                raise RuntimeError("Privileged Docker containers are prohibited.")

            if kwargs.get("ports"):
                raise RuntimeError("Published ports are prohibited.")

            kwargs.pop("network", None)
            kwargs.pop("networking_config", None)
            kwargs.pop("network_disabled", None)

            kwargs["network_mode"] = "none"
            kwargs["privileged"] = False
            kwargs["mem_limit"] = "2g"
            kwargs["nano_cpus"] = 2000000000
            kwargs["pids_limit"] = 128

            container = original_create(
                collection,
                *args,
                **kwargs,
            )

            created_ids.append(container.id)

            return container

        ContainerCollection.create = offline_create

        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.collection.create = self.original
        return False


def verify_sandbox(
    previous_containers: set[str],
    scratch: Path,
) -> dict:
    """Fail closed unless the sandbox container is isolated."""

    new_containers = docker_running_ids() - previous_containers

    if len(new_containers) != 1:
        raise RuntimeError("Could not uniquely identify the new AI sandbox.")

    container_id = next(iter(new_containers))

    details = json.loads(run_command("docker", "inspect", container_id))[0]

    host = details["HostConfig"]

    if host.get("Privileged"):
        raise RuntimeError("Privileged sandbox is prohibited.")

    network_mode = host.get("NetworkMode")

    print(f"[INFO] Docker network mode: {network_mode}")

    networks = details.get("NetworkSettings", {}).get("Networks", {})

    if set(networks) - {"none"}:
        raise RuntimeError("Unexpected external Docker network detected.")

    if network_mode != "none":
        raise RuntimeError("Sandbox must have Docker network mode 'none'.")

    if host.get("PidMode") == "host":
        raise RuntimeError("Host PID namespace is prohibited.")

    if host.get("IpcMode") == "host":
        raise RuntimeError("Host IPC namespace is prohibited.")

    if host.get("Devices") or host.get("CapAdd"):
        raise RuntimeError("Unexpected devices or additional capabilities.")

    scratch_name = scratch.as_posix().replace(":", "").lower().strip("/")

    for mount in details.get("Mounts", []):
        mount_type = mount.get("Type")

        if mount_type == "tmpfs":
            continue

        source = (
            str(mount.get("Source", ""))
            .replace("\\", "/")
            .replace(":", "")
            .lower()
            .strip("/")
        )

        allowed = mount_type == "bind" and f"/{scratch_name}/" in f"/{source}/"

        if not allowed:
            raise RuntimeError("Unexpected sandbox filesystem mount.")

    memory_limit = host.get("Memory", 0)
    cpu_limit = host.get("NanoCpus", 0)
    process_limit = host.get("PidsLimit", 0)

    if not 0 < memory_limit <= 2147483648:
        raise RuntimeError("Memory isolation verification failed.")

    if not 0 < cpu_limit <= 2000000000:
        raise RuntimeError("CPU isolation verification failed.")

    if not process_limit or not 0 < process_limit <= 128:
        raise RuntimeError("Process limit verification failed.")

    print("[PASS] Docker sandbox network isolation")
    print("[PASS] Docker sandbox filesystem checks")
    print("[PASS] Docker sandbox resource limits configured")

    return {
        "container_id": container_id,
        "network": "none",
        "privileged": False,
        "memory_limit": "2 GB",
        "cpu_limit": 2,
        "pids_limit": 128,
    }


def check_generated_code(code: str) -> None:
    """Apply additional restrictions for scalar SQL analytics."""

    tree = ast.parse(code)

    blocked = (
        ast.FunctionDef,
        ast.AsyncFunctionDef,
        ast.ClassDef,
        ast.While,
        ast.For,
        ast.AsyncFor,
        ast.Lambda,
        ast.ListComp,
        ast.SetComp,
        ast.DictComp,
        ast.GeneratorExp,
        ast.With,
        ast.AsyncWith,
    )

    allowed_functions = {
        "execute_sql_query",
        "float",
        "int",
        "str",
        "round",
        "len",
        "abs",
    }

    allowed_methods = {
        "item",
        "sum",
        "mean",
        "count",
        "min",
        "max",
        "round",
        "nunique",
        "astype",
        "isna",
    }

    sql_calls = 0

    for node in ast.walk(tree):
        if isinstance(node, blocked):
            raise ValueError(f"Disallowed code construct: {type(node).__name__}")

        if isinstance(node, ast.Import):
            if any(alias.name not in {"pandas", "numpy"} for alias in node.names):
                raise ValueError("Disallowed import.")

        if isinstance(node, ast.ImportFrom):
            raise ValueError("Import-from is not permitted.")

        if isinstance(node, ast.Attribute):
            if node.attr.startswith("_"):
                raise ValueError("Private attribute access blocked.")

        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                if node.func.id not in allowed_functions:
                    raise ValueError(f"Disallowed function: {node.func.id}")

                if node.func.id == "execute_sql_query":
                    sql_calls += 1

            elif isinstance(node.func, ast.Attribute):
                if node.func.attr not in allowed_methods:
                    raise ValueError(f"Disallowed method: {node.func.attr}")

            else:
                raise ValueError("Dynamic function call rejected.")

    if sql_calls != 1:
        raise ValueError("Exactly one analytical SQL call is required.")


def save_results(
    results: list[dict],
    audit: list[dict],
) -> None:
    pd.DataFrame(results).to_csv(
        RESULT_FILE,
        index=False,
    )

    write_json(AUDIT_FILE, audit)


def execute_ai_queries(
    data: pd.DataFrame,
    cases: list[QueryCase],
    results: list[dict],
    audit: list[dict],
) -> dict:
    import duckdb
    import pandasai as pai
    from pandasai import Agent
    from pandasai_docker import DockerSandbox
    from pandasai_litellm.litellm import LiteLLM

    class GuardedDockerSandbox(DockerSandbox):
        def execute(self, code, environment):
            check_generated_code(code)
            return super().execute(code, environment)

    llm = LiteLLM(
        model=f"ollama/{MODEL}",
        api_base=OLLAMA_URL,
        temperature=0,
        timeout=120,
        num_retries=0,
    )

    pai.config.set(
        {
            "llm": llm,
            "max_retries": 2,
        }
    )

    scratch_context = tempfile.TemporaryDirectory(prefix="cynaris-w5d1-")

    scratch = Path(scratch_context.name)
    original_directory = Path.cwd()

    sandbox = None
    started = False
    connection = None

    try:
        os.chdir(scratch)

        ai_frame = pai.DataFrame(data.copy())

        table_name = ai_frame.schema.name

        connection = duckdb.connect(
            database=":memory:",
            config={
                "enable_external_access": "false",
                "autoload_known_extensions": "false",
                "autoinstall_known_extensions": "false",
                "allow_unsigned_extensions": "false",
                "threads": "2",
                "memory_limit": "512MB",
            },
        )

        connection.register(
            table_name,
            data,
        )

        class ReadOnlyAgent(Agent):
            """Restrict the SQL callback to in-memory SELECT queries."""

            def _execute_sql_query(self, query):
                statements = connection.extract_statements(query)

                if len(statements) != 1:
                    raise ValueError("Only one SQL statement allowed.")

                statement_type = str(statements[0].type).split(".")[-1]

                if statement_type != "SELECT":
                    raise ValueError("Only SELECT queries allowed.")

                return connection.execute(query).df()

        previous = docker_running_ids()

        sandbox = GuardedDockerSandbox()

        print("\nStarting PandasAI Docker sandbox...")

        with OfflineContainerCreation() as offline:
            sandbox.start()

        started = True

        if len(offline.created_ids) != 1:
            raise RuntimeError("Could not verify sandbox container creation.")

        created_id = offline.created_ids[0]

        if docker_running_ids() - previous != {created_id}:
            raise RuntimeError("Sandbox container identity verification failed.")

        print("[PASS] Sandbox container identity verified")

        sandbox_details = verify_sandbox(previous, scratch)

        agent = ReadOnlyAgent(
            [ai_frame],
            sandbox=sandbox,
        )

        print(f"[PASS] PandasAI version: {version('pandasai')}")
        print(f"[PASS] AI table: {table_name}")

        print("\n" + "=" * 65)
        print("NATURAL LANGUAGE BUSINESS QUERY EVALUATION")
        print("=" * 65)

        for case in cases:
            approve_question(case.question, cases)

            print(f"\n{case.query_id}: {case.question}")

            start = time.perf_counter()

            actual = None
            error = ""
            generated_code = ""
            status = "ERROR"
            response_type = ""

            prompt = (
                f"{case.question} "
                "Use a single execute_sql_query call to calculate "
                "the answer. Return exactly one scalar value, not "
                "a chart, table or explanation. Do not import "
                "unnecessary libraries."
            )

            try:
                response = agent.chat(prompt)

                response_type = type(response).__name__

                generated_code = str(
                    getattr(
                        response,
                        "last_code_executed",
                        "",
                    )
                    or ""
                )

                actual = extract_scalar(response)

                status = (
                    "PASS"
                    if compare_answers(
                        case.expected,
                        actual,
                        case.tolerance,
                    )
                    else "INCORRECT"
                )

            except Exception as exc:
                error = (f"{type(exc).__name__}: {exc}")[:1500]

                if "timeout" in error.lower():
                    status = "TIMEOUT"

            elapsed = round(
                time.perf_counter() - start,
                3,
            )

            row = {
                "query_id": case.query_id,
                "question": case.question,
                "expected": case.expected,
                "actual": actual,
                "status": status,
                "response_type": response_type,
                "execution_seconds": elapsed,
                "error": error,
            }

            results.append(row)

            audit.append(
                {
                    **row,
                    "prompt": prompt,
                    "generated_code": generated_code,
                }
            )

            save_results(results, audit)

            print(f"Expected : {case.expected}")
            print(f"AI answer: {actual}")
            print(f"Status   : {status}")
            print(f"Time     : {elapsed:.3f} seconds")

            if error:
                print(f"Error    : {error}")

        return sandbox_details

    finally:
        try:
            if started and sandbox is not None:
                sandbox.stop()

        finally:
            if connection is not None:
                connection.close()

            os.chdir(original_directory)
            scratch_context.cleanup()


def generate_tests() -> None:
    content = '''"""Unit tests for Week 5 Day 1 validation."""

import sys
from pathlib import Path

import pytest

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "scripts"),
)

from pandasai_analysis import (  # noqa: E402
    QueryCase,
    approve_question,
    check_generated_code,
    compare_answers,
)


def test_numeric_comparison():
    assert compare_answers(100.25, 100.25)


def test_numeric_rounding():
    assert compare_answers(100.254, 100.25)


def test_incorrect_numeric_answer():
    assert not compare_answers(100, 101, 0)


def test_string_comparison():
    assert compare_answers("West", "west")


def test_incorrect_category():
    assert not compare_answers("West", "East")


def test_invalid_numeric_answer():
    assert not compare_answers(100, "unknown")


def test_boolean_answer_rejected():
    assert not compare_answers(1, True)


def test_approved_question():
    cases = [QueryCase("Q01", "Total sales?", 100)]
    approve_question("Total sales?", cases)


def test_unknown_question_rejected():
    cases = [QueryCase("Q01", "Total sales?", 100)]

    with pytest.raises(ValueError):
        approve_question("Unknown question", cases)


def test_valid_generated_code():
    code = (
        'df = execute_sql_query("SELECT SUM(sales) FROM t")\\n'
        'result = {"type": "number", "value": df.iloc[0, 0]}'
    )

    check_generated_code(code)


def test_disallowed_import_rejected():
    with pytest.raises(ValueError):
        check_generated_code("import os")


def test_multiple_sql_calls_rejected():
    code = (
        'a = execute_sql_query("SELECT 1")\\n'
        'b = execute_sql_query("SELECT 2")'
    )

    with pytest.raises(ValueError):
        check_generated_code(code)
'''

    path = TESTS / "test_pandasai_validation.py"

    path.write_text(content, encoding="utf-8")


def generate_notebook() -> None:
    """Execute an evidence notebook using recorded AI query results."""

    original_python = ROOT / ".venv" / "Scripts" / "python.exe"

    if not original_python.is_file():
        raise FileNotFoundError(original_python)

    notebook_builder = r"""
import sys
from pathlib import Path

import nbformat
from nbclient import NotebookClient

week = Path(sys.argv[1])

notebook = nbformat.v4.new_notebook()

notebook.cells = [
    nbformat.v4.new_markdown_cell(
        "# Week 5 Day 1 - PandasAI\n\n"
        "Natural-language business analytics using a local Ollama "
        "model and an isolated Docker execution environment.\n\n"
        "The AI queries were executed by pandasai_analysis.py. "
        "This notebook reviews the recorded results without "
        "repeating the LLM calls."
    ),
    nbformat.v4.new_code_cell(
        "from pathlib import Path\n"
        "import pandas as pd\n"
        "results = pd.read_csv("
        "Path('outputs/exports/w5d1_query_results.csv'))\n"
        "results[['query_id', 'question', 'expected', "
        "'actual', 'status']]"
    ),
    nbformat.v4.new_markdown_cell(
        "## Query accuracy and execution performance"
    ),
    nbformat.v4.new_code_cell(
        "print('Attempted queries:', len(results))\n"
        "print('Correct answers:', results.status.eq('PASS').sum())\n"
        "print('Pass rate:', "
        "round(results.status.eq('PASS').mean() * 100, 2), '%')\n"
        "print(results.status.value_counts().to_string())\n"
        "print('Median execution time:', "
        "round(results.execution_seconds.median(), 3), 'seconds')"
    ),
    nbformat.v4.new_markdown_cell(
        "## Limitations\n\n"
        "Results apply only to the evaluated question set. "
        "LLM answers may be incorrect and require independent "
        "verification. Unrestricted user prompts are not supported "
        "by this controlled demonstration."
    ),
]

notebook.metadata["kernelspec"] = {
    "display_name": "Python 3",
    "language": "python",
    "name": "python3",
}

client = NotebookClient(
    notebook,
    timeout=120,
    kernel_name="python3",
    resources={"metadata": {"path": str(week)}},
)

client.execute()

destination = (
    week / "notebooks" / "01_pandasai_analysis.ipynb"
)

nbformat.write(notebook, destination)

print("[PASS] Evidence notebook executed:", destination)
"""

    subprocess.run(
        [
            str(original_python),
            "-c",
            notebook_builder,
            str(WEEK),
        ],
        check=True,
        timeout=300,
    )


def save_environment() -> None:
    packages = sorted(
        {
            f"{dist.metadata['Name']}=={dist.version}"
            for dist in distributions()
            if dist.metadata.get("Name")
        },
        key=str.lower,
    )

    (WEEK / "requirements-day01-lock.txt").write_text(
        "\n".join(packages) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    create_directories()
    generate_tests()

    print("=" * 65)
    print("CYNARIS SOLUTIONS - WEEK 5 DAY 1")
    print("PANDASAI NATURAL LANGUAGE DATA ANALYSIS")
    print("=" * 65)

    source_hash = fingerprint(SOURCE)

    data = load_dataset()
    ai_data = prepare_ai_dataset(data)

    cases = build_queries(data)

    negative_tests = validate_question_handling(cases)

    results = []
    audit = []

    runtime_error = ""
    notebook_status = "NOT_RUN"
    sandbox_details = {}

    try:
        verify_ollama()

        docker_os = run_command(
            "docker",
            "info",
            "--format",
            "{{.OSType}}",
        )

        if docker_os != "linux":
            raise RuntimeError("Docker must be running Linux containers.")

        sandbox_details = execute_ai_queries(
            ai_data,
            cases,
            results,
            audit,
        )

    except Exception as exc:
        runtime_error = f"{type(exc).__name__}: {exc}"

        print(f"\n[BLOCKED] {runtime_error}")

    attempted_ids = {row["query_id"] for row in results}

    for case in cases:
        if case.query_id not in attempted_ids:
            results.append(
                {
                    "query_id": case.query_id,
                    "question": case.question,
                    "expected": case.expected,
                    "actual": None,
                    "status": "NOT_RUN",
                    "response_type": "",
                    "execution_seconds": None,
                    "error": runtime_error,
                }
            )

    save_results(results, audit)

    try:
        generate_notebook()
        notebook_status = "PASS"

    except Exception as exc:
        notebook_status = "FAIL"
        print(f"[FAIL] Notebook execution: {exc}")

    save_environment()

    passed = sum(row["status"] == "PASS" for row in results)

    attempted = sum(row["status"] != "NOT_RUN" for row in results)

    timings = [
        row["execution_seconds"]
        for row in results
        if row["execution_seconds"] is not None
    ]

    source_unchanged = fingerprint(SOURCE) == source_hash

    analytical_validation = (
        passed == len(cases)
        and source_unchanged
        and notebook_status == "PASS"
        and not runtime_error
    )

    summary = {
        "task": "W5D1",
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "model": MODEL,
        "source_rows": len(data),
        "source_columns": len(data.columns),
        "ai_columns": len(ai_data.columns),
        "source_sha256": source_hash,
        "source_unchanged": source_unchanged,
        "required_queries": len(cases),
        "attempted_queries": attempted,
        "passed_queries": passed,
        "incorrect_queries": sum(row["status"] == "INCORRECT" for row in results),
        "error_queries": sum(row["status"] == "ERROR" for row in results),
        "timeout_queries": sum(row["status"] == "TIMEOUT" for row in results),
        "pass_rate_percent": round(
            passed / len(cases) * 100,
            2,
        ),
        "median_execution_seconds": (
            round(statistics.median(timings), 3) if timings else None
        ),
        "question_handling_tests": negative_tests,
        "docker_sandbox": sandbox_details,
        "notebook_status": notebook_status,
        "runtime_error": runtime_error,
        "analytical_validation": ("PASS" if analytical_validation else "FAIL"),
    }

    write_json(VALIDATION_FILE, summary)

    report = (
        "# Week 5 Day 1 - PandasAI\n\n"
        "## Objective\n\n"
        "Evaluate local natural-language business analytics "
        "against independently calculated reference answers.\n\n"
        f"- Model: `{MODEL}`\n"
        f"- Source records: {len(data):,}\n"
        f"- Queries attempted: {attempted}/{len(cases)}\n"
        f"- Correct answers: {passed}/{len(cases)}\n"
        f"- Pass rate: {summary['pass_rate_percent']}%\n"
        f"- Source unchanged: {source_unchanged}\n"
        f"- Notebook execution: {notebook_status}\n"
        f"- Analytical validation: "
        f"{summary['analytical_validation']}\n\n"
        "## Methodology\n\n"
        "PandasAI generated the analytical responses. Independent "
        "Pandas calculations provided reference values. "
        "Customer and order identifiers were pseudonymized, and "
        "unnecessary personal fields were excluded from AI input.\n\n"
        "## Limitations\n\n"
        "Accuracy applies only to the evaluated question set. "
        "Unsupported questions are rejected by an application-level "
        "scope validator, not by a demonstrated LLM capability. "
        "Docker isolation is an additional security control, "
        "not a production security certification.\n"
    )

    (DOCS / "w5d1_analysis_report.md").write_text(report, encoding="utf-8")

    print("\n" + "=" * 65)
    print("W5D1 FINAL ANALYTICAL VALIDATION")
    print("=" * 65)
    print(f"Queries attempted : {attempted}/{len(cases)}")
    print(f"Correct answers   : {passed}/{len(cases)}")
    if attempted:
        print(f"Accuracy          : {passed / attempted * 100:.2f}%")
    else:
        print("Accuracy          : N/A - no queries attempted")
    print(f"Source unchanged  : {source_unchanged}")
    print(f"Notebook          : {notebook_status}")
    print(f"Validation        : {summary['analytical_validation']}")
    print(f"Results           : {RESULT_FILE}")
    print(f"Report            : {VALIDATION_FILE}")
    print("=" * 65)

    return 0 if analytical_validation else 1


if __name__ == "__main__":
    raise SystemExit(main())
