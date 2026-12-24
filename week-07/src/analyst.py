import json
import math
import urllib.request

import pandas as pd

MODEL = "qwen2.5-coder:3b"
URL = "http://127.0.0.1:11434/api/generate"
ALLOWED = {
    "sum": {"metric"},
    "group_sum": {"metric", "group"},
    "negative_groups": {"metric", "group"},
    "monthly_sum": {"metric", "date"},
    "group_margin": {"metric", "denominator", "group"},
}
OPTIONAL = {"limit", "order"}


def validate_plan(plan, df):
    if not isinstance(plan, dict) or not isinstance(plan.get("operation"), str):
        raise ValueError("Expected an analytical plan.")
    op = plan["operation"]
    if op not in ALLOWED:
        raise ValueError("Unsupported operation.")
    required = ALLOWED[op]
    if not required <= plan.keys() or set(plan) - required - OPTIONAL - {"operation"}:
        raise ValueError("Invalid plan fields.")
    for field in required:
        if not isinstance(plan[field], str) or plan[field] not in df.columns:
            raise ValueError("Unknown column: " + field)
    for field in required & {"metric", "denominator"}:
        if not pd.api.types.is_numeric_dtype(df[plan[field]]):
            raise ValueError("Metric must be numeric.")
    if "limit" in plan and (type(plan["limit"]) is not int or not 1 <= plan["limit"] <= 1000):
        raise ValueError("Limit must be between 1 and 1,000.")
    if plan.get("order", "desc") not in ("asc", "desc"):
        raise ValueError("Invalid sort order.")
    return plan


def calculate(df, plan):
    p = validate_plan(plan, df)
    op, metric = p["operation"], p["metric"]
    if op == "sum":
        value = float(df[metric].sum(min_count=1))
        if not math.isfinite(value):
            raise ValueError("Non-finite result.")
        return pd.DataFrame({"metric": [metric], "value": [value]})
    if op == "monthly_sum":
        dates = pd.to_datetime(df[p["date"]], errors="coerce")
        if dates.isna().any():
            raise ValueError("Date column has missing or invalid values.")
        out = df[metric].groupby(dates.dt.to_period("M")).sum(min_count=1)
        out.index = out.index.astype(str)
        out = out.sort_index().rename_axis("month").reset_index(name="value")
    else:
        group = p["group"]
        sums = df.groupby(group, dropna=False, observed=True)[metric].sum(min_count=1)
        if op == "group_margin":
            denom = df.groupby(group, dropna=False, observed=True)[p["denominator"]].sum(min_count=1)
            sums = sums / denom.where(denom != 0) * 100
        if op == "negative_groups":
            sums = sums[sums < -1e-9]
        out = sums.dropna().rename_axis("group").reset_index(name="value")
        out = out.sort_values("value", ascending=p.get("order", "desc") == "asc", kind="stable")
    if len(out) and not out["value"].map(math.isfinite).all():
        raise ValueError("Non-finite aggregate.")
    return out.head(p.get("limit", 1000)).reset_index(drop=True)


def structured_plan_schema(df):
    columns = list(map(str, df.columns))
    numeric = [str(c) for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    return {
        "type": "object",
        "properties": {
            "operation": {"type": "string", "enum": [*ALLOWED, "unsupported"]},
            "metric": {"type": "string", "enum": ["", *numeric]},
            "group": {"type": "string", "enum": ["", *columns]},
            "date": {"type": "string", "enum": ["", *columns]},
            "denominator": {"type": "string", "enum": ["", *numeric]},
            "order": {"type": "string", "enum": ["", "asc", "desc"]},
            "limit": {"type": "integer", "minimum": 0, "maximum": 1000},
        },
        "required": ["operation", "metric", "group", "date", "denominator", "order", "limit"],
        "additionalProperties": False,
    }


def normalize_structured_plan(raw, df):
    fields = {"operation", "metric", "group", "date", "denominator", "order", "limit"}
    if not isinstance(raw, dict) or set(raw) != fields:
        raise ValueError("Return exactly the seven schema fields.")
    if not all(isinstance(raw[k], str) for k in fields - {"limit"}):
        raise ValueError("All fields except limit must be strings.")
    if type(raw["limit"]) is not int or not 0 <= raw["limit"] <= 1000:
        raise ValueError("Limit must be an integer between 0 and 1000.")
    plan = {"operation": raw["operation"]}
    for key in fields - {"operation", "limit"}:
        if raw[key] != "":
            plan[key] = raw[key]
    if raw["limit"] != 0:
        plan["limit"] = raw["limit"]
    return validate_plan(plan, df)


def operation_argument_schema(operation, df):
    if operation not in ALLOWED:
        raise ValueError("Unsupported analytical operation.")
    columns = list(map(str, df.columns))
    numeric = [str(c) for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    if not numeric:
        raise ValueError("This dataset has no numeric metrics.")
    dates = [str(c) for c in df.columns if pd.api.types.is_datetime64_any_dtype(df[c])
             or any(word in str(c).casefold() for word in ("date", "time", "month", "day"))]
    field_options = {
        "metric": numeric,
        "denominator": numeric,
        "group": columns,
        "date": dates or columns,
    }
    props = {k: {"type": "string", "enum": field_options[k]}
             for k in sorted(ALLOWED[operation])}
    if operation in {"group_sum", "negative_groups", "group_margin"}:
        props.update(order={"type": "string", "enum": ["asc", "desc"]},
                     limit={"type": "integer", "minimum": 0, "maximum": 1000})
    return {"type": "object", "properties": props, "required": list(props),
            "additionalProperties": False}


def decode_operation_arguments(operation, args, df):
    grammar = operation_argument_schema(operation, df)
    if not isinstance(args, dict):
        raise ValueError("Arguments must be a JSON object.")
    expected = set(grammar["required"])
    if set(args) != expected:
        missing = sorted(expected - set(args))
        unexpected = sorted(set(args) - expected)
        raise ValueError(f"Missing fields: {missing}; unexpected fields: {unexpected}")
    for key, value in args.items():
        spec = grammar["properties"][key]
        if spec["type"] == "string":
            if not isinstance(value, str) or value not in spec["enum"]:
                raise ValueError("Invalid field: " + key)
        elif type(value) is not int or not 0 <= value <= 1000:
            raise ValueError("Invalid limit.")
    plan = {"operation": operation, **args}
    if plan.get("limit") == 0:
        del plan["limit"]
    return validate_plan(plan, df)


def presentation_controls(question, operation):
    # Explicit ranking and result-size preferences are interpreted deterministically.
    import re

    text = question.casefold()
    ranked = re.search(r"\b(top|bottom|highest|lowest|first|last)\s+(\d+)\b", text)
    listed = re.search(r"\b(?:show|list|identify|give|display)\s+(?:the\s+)?(\d+)\b", text)
    low = bool(re.search(r"\b(lowest|smallest|least|bottom|worst)\b", text))
    high = bool(re.search(r"\b(highest|largest|most|best|top)\b", text))
    order = "asc" if low or (operation == "negative_groups" and not high) else "desc"
    if ranked:
        limit = int(ranked.group(2))
        order = "asc" if ranked.group(1) in {"bottom", "lowest", "first"} else "desc"
    elif listed:
        limit = int(listed.group(1))
    elif high or low:
        limit = 1
    else:
        # No explicit ranking or number: request all groups up to the existing result cap.
        limit = 0
    if (ranked or listed) and not 1 <= limit <= 1000:
        raise ValueError("Explicit result limit must be between 1 and 1,000.")
    return {"order": order, "limit": limit}


def apply_group_label_policy(plan, question, df):
    # Business-facing group labels prefer *_name over a corresponding *_id.
    # Explicit requests for identifiers keep the ID chosen by the model.
    import re

    result = dict(plan)
    group = result.get("group")
    if isinstance(group, str) and not re.search(
            r"\b(id|ids|identifier|identifiers|code|codes|sku|skus)\b", question.casefold()):
        normalized = re.sub(r"[^a-z0-9]", "", group.casefold())
        if normalized.endswith("id"):
            wanted = normalized[:-2] + "name"
            matches = [c for c in df.columns
                       if re.sub(r"[^a-z0-9]", "", str(c).casefold()) == wanted]
            if len(matches) == 1:
                result["group"] = matches[0]
    return validate_plan(result, df)


def request_plan(question, df):
    from pandasai import SmartDataframe
    from pandasai.llm.base import LLM

    if not question.strip() or len(question) > 600:
        raise ValueError("Enter a question of 1–600 characters.")
    schema = {str(c): str(t) for c, t in df.dtypes.items()}
    chooser = {
        "type": "object",
        "properties": {"operation": {"type": "string", "enum": [*ALLOWED, "unsupported"]}},
        "required": ["operation"], "additionalProperties": False,
    }
    choose_instruction = (
        "Classify the requested calculation into exactly one operation. "
        "sum: a single overall total. "
        "monthly_sum: totals by calendar month, monthly comparison or monthly trend. "
        "group_sum: total metric by category, region, product or other dimension, including rankings. "
        "negative_groups: groups with summed metric below zero. "
        "group_margin: ratio of total numerator to total denominator by group, including rankings. "
        "unsupported: questions needing other operations. Return only operation as JSON."
    )
    argument_instruction = (
        "Select columns and controls ONLY for the chosen operation, using the provided exact JSON schema. "
        "Never return operation itself, extra keys, code, expressions or prose. "
        "Revenue usually corresponds to a sales or revenue column. "
        "For calendar-month revenue select the transaction/order date, not the delivery/ship date, "
        "unless shipping is explicitly requested. For a percentage margin select profit as numerator "
        "and sales as denominator if these exist. Prefer business-facing names over identifiers unless IDs are requested. "
        "Use the exact field names and columns from the provided schema."
    )

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

    def ask(format_schema, system, prompt, attempt):
        payload = json.dumps({
            "model": MODEL, "stream": False, "format": format_schema, "system": system,
            "prompt": json.dumps(prompt),
            "options": {"temperature": [0, 0.15, 0.25][attempt], "num_predict": 250},
            "keep_alive": "2m",
        }).encode("utf-8")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
        req = urllib.request.Request(URL, data=payload, headers={"Content-Type": "application/json"})
        with opener.open(req, timeout=90) as resp:
            raw = resp.read(65537)
        if len(raw) > 65536:
            raise ValueError("Oversized model response.")
        return json.loads(json.loads(raw)["response"])

    class LocalPlanLLM(LLM):
        last_error = None

        @property
        def type(self):
            return "ollama-operation-schema"

        def call(self, instruction, context=None, **kwargs):
            # The model chooses the operation. A second constrained call chooses only its arguments.
            # No user question is mapped to a precomputed answer.
            feedback = ""
            for attempt in range(3):
                try:
                    selection = ask(chooser, choose_instruction,
                                    {"schema": schema, "question": question, "feedback": feedback},
                                    attempt)
                    if (not isinstance(selection, dict) or set(selection) != {"operation"}
                            or not isinstance(selection["operation"], str)
                            or selection["operation"] not in ALLOWED):
                        raise ValueError("No supported operation selected.")
                    operation = selection["operation"]
                    grammar = operation_argument_schema(operation, df)
                    # Let the model select data columns, not arbitrary result sizes or sort direction.
                    grouped = operation in {"group_sum", "negative_groups", "group_margin"}
                    if grouped:
                        for field in ("order", "limit"):
                            grammar["properties"].pop(field)
                            grammar["required"].remove(field)
                    args = ask(grammar, argument_instruction + " Do not include order or limit; the application handles presentation.",
                               {"schema": schema, "question": question, "chosen_operation": operation,
                                "allowed_argument_schema": grammar, "feedback": feedback}, attempt)
                    if not isinstance(args, dict) or set(args) != set(grammar["required"]):
                        raise ValueError("Return only the required column-selection fields.")
                    if grouped:
                        args = {**args, **presentation_controls(question, operation)}
                    plan = apply_group_label_policy(decode_operation_arguments(operation, args, df), question, df)
                    words = question.casefold().split()
                    if operation in {"group_sum", "group_margin"}:
                        if "highest" in words and (plan.get("limit") != 1 or plan.get("order") != "desc"):
                            raise ValueError("Highest requires descending order and limit 1.")
                        if "lowest" in words and (plan.get("limit") != 1 or plan.get("order") != "asc"):
                            raise ValueError("Lowest requires ascending order and limit 1.")
                    self.last_error = None
                    encoded = json.dumps(plan, ensure_ascii=True)
                    return "```python\nresult = {'type': 'string', 'value': " + repr(encoded) + "}\n```"
                except (ValueError, TypeError, KeyError) as exc:
                    feedback = str(exc)[:300]
                    self.last_error = feedback
                    print(f"Plan attempt {attempt + 1}/3 rejected: {feedback}", flush=True)
            raise ValueError("Model did not produce a valid operation-specific plan: " + feedback)

    llm = LocalPlanLLM()
    smart = SmartDataframe(df.head(0).copy(), config={
        "llm": llm, "enable_cache": False, "verbose": False,
        "save_logs": False, "enforce_privacy": True,
        "use_error_correction_framework": False, "max_retries": 1,
    })
    answer = smart.chat(question, output_type="string")
    if llm.last_error:
        raise ValueError("Model plan rejected: " + llm.last_error)
    if not isinstance(answer, str):
        raise ValueError("PandasAI did not return an analytical plan.")
    try:
        return validate_plan(json.loads(answer), df)
    except (ValueError, TypeError) as exc:
        raise ValueError("PandasAI did not return valid plan JSON.") from exc
