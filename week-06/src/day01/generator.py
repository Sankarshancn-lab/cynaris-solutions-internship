"""Vanna 0.7.9 with a local Ollama transport and no training examples."""

import json
from urllib.request import ProxyHandler, Request, build_opener

from vanna.base import VannaBase

MODEL = "qwen2.5-coder:3b"
URL = "http://127.0.0.1:11434/api/"


def api(route: str, body: dict | None = None) -> dict:
    """Call the local API without proxying or pulling models."""
    payload = json.dumps(body).encode() if body is not None else None
    request = Request(
        URL + route, data=payload, headers={"Content-Type": "application/json"}
    )
    with build_opener(ProxyHandler({})).open(request, timeout=120) as response:
        return json.load(response)


class Baseline(VannaBase):
    """Use Vanna prompt construction and SQL extraction with schema alone."""

    def __init__(self, ddl: str):
        super().__init__(config={"dialect": "SQLite"})
        self.ddl = ddl

    def get_related_ddl(self, question, **kwargs):
        return [self.ddl]

    def get_similar_question_sql(self, question, **kwargs):
        return []

    def get_related_documentation(self, question, **kwargs):
        return []

    def system_message(self, message):
        return {"role": "system", "content": message}

    def user_message(self, message):
        return {"role": "user", "content": message}

    def assistant_message(self, message):
        return {"role": "assistant", "content": message}

    def submit_prompt(self, prompt, **kwargs):
        result = api(
            "chat",
            {
                "model": MODEL,
                "messages": prompt,
                "stream": False,
                "options": {"temperature": 0, "seed": 42, "num_predict": 240},
            },
        )
        return result["message"]["content"]

    def log(self, *args, **kwargs):
        """Avoid printing full prompts."""

    def _disabled(self, *args, **kwargs):
        raise RuntimeError("Training is disabled for the schema-only baseline")

    generate_embedding = add_question_sql = add_ddl = _disabled
    add_documentation = get_training_data = remove_training_data = _disabled
