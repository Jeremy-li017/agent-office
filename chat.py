#!/usr/bin/env python3
"""Chat with one employee directly (single turn, with optional history file).

Usage:
  chat.py <employee> <model> <thinking_level> <message>

Uses the same AGENT_OFFICE_PROVIDERS config as employee_agent.py.
Prints the employee's reply and token usage as JSON.
"""
import json, os, sys
from employee_agent import api, providers, EFFORT


def main():
    employee, model, level, message = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
    cfg = providers()[employee]
    api_key = os.environ[cfg["api_key_env"]]
    extra = {} if level == "off" else {"reasoning_effort": EFFORT.get(level, "medium")}
    out = api(cfg["base_url"], api_key, {
        "model": model, "max_tokens": 2000, **extra,
        "messages": [
            {"role": "system", "content":
             f"You are {employee}, an employee in an agent office. "
             "Answer the owner directly, concisely and honestly."},
            {"role": "user", "content": message},
        ]})
    if "error_status" in out:
        print(json.dumps({"status": "failed", "error": out}, ensure_ascii=False))
        return
    print(json.dumps({
        "status": "done",
        "reply": out["choices"][0]["message"].get("content"),
        "usage": out.get("usage"),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
