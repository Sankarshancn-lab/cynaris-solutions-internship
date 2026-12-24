import datetime
import hashlib
import json

from data_workspace import load_csv


def clear_dataset(state):
    for name in ("dataset", "dataset_key", "result", "eda_key", "eda_reports"):
        state.pop(name, None)


def select_dataset(state, raw, name):
    if raw is None:
        clear_dataset(state)
        return None
    key = (name, hashlib.sha256(raw).hexdigest())
    if state.get("dataset_key") != key or "dataset" not in state:
        clear_dataset(state)
        state["dataset"] = load_csv(raw, name)
        state["dataset_key"] = key
    return state["dataset"]


def record_ai(state, question, plan, result, seconds, source):
    history = state.setdefault("ai_history", [])
    history.insert(0, {"time": datetime.datetime.now().isoformat(timespec="seconds"),
                       "scope": source, "question": question,
                       "plan": json.dumps(plan, ensure_ascii=False),
                       "rows": len(result), "seconds": round(seconds, 3)})
    del history[30:]


def merged_history(state):
    rows = []
    for channel, entries, field in (("CSV AI", state.get("ai_history", []), "plan"),
                                    ("SQL", state.get("sql_history", []), "sql")):
        for item in entries:
            rows.append({"time": item["time"], "channel": channel, "source": item["scope"],
                         "question": item["question"], "analytical_instruction": item[field],
                         "rows": item["rows"], "seconds": item["seconds"]})
    return sorted(rows, key=lambda row: row["time"], reverse=True)
