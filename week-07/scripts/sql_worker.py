import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from sql_catalog import inspect_scope  # noqa: E402
from sql_security import execute_readonly  # noqa: E402


def main():
    path = Path(sys.argv[1])
    try:
        request = json.loads(sys.stdin.read(100_000))
        scope = request["scope"]
        action = request["action"]
        if action == "inspect":
            result = inspect_scope(scope)
        elif action == "generate":
            from vanna_backend import generate_sql
            result = generate_sql(request["question"], scope)
        elif action == "execute":
            result = execute_readonly(request["sql"], scope)
        else:
            raise ValueError("Unsupported worker action.")
        reply = {"ok": True, "result": result}
    except Exception as exc:
        reply = {"ok": False, "error": str(exc)}
    path.write_text(json.dumps(reply, ensure_ascii=False, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main()
