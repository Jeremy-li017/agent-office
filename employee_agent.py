#!/usr/bin/env python3
"""Agent Office — employee workstation runner.

Runs one AI employee (any OpenAI-compatible model) as a tool-using agent
inside its own workstation directory. The employee can read/write files,
run commands, search the web and fetch pages, then deliver a report.

Usage:
  employee_agent.py <employee> <model> <thinking_level> <task> [max_steps]

thinking_level: off|low|medium|high|xhigh|max
Prints a JSON summary: status, answer, steps, files, token usage.

Configuration (environment variables, never hard-code keys):
  AGENT_OFFICE_PROVIDERS  JSON mapping employee -> {base_url, api_key_env}
  Example:
    {"gpt": {"base_url": "https://api.openai.com/v1", "api_key_env": "OPENAI_API_KEY"}}
  Each employee's key is read from the named environment variable.
  Optional web search: set SEARCH_BASE_URL / SEARCH_API_KEY / SEARCH_MODEL
  to any OpenAI-compatible endpoint that supports native web search.
"""
import html, json, os, re, subprocess, sys, urllib.request, urllib.error

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "employees")
EFFORT = {"low": "low", "medium": "medium", "high": "high", "xhigh": "xhigh", "max": "max"}

TOOLS = [
    {"type": "function", "function": {
        "name": "list_files", "description": "List files in the workstation",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "read_file", "description": "Read a text file in the workstation",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string"}}, "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "write_file", "description": "Write a text file in the workstation (overwrite)",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string"}, "content": {"type": "string"}},
            "required": ["path", "content"]}}},
    {"type": "function", "function": {
        "name": "run_command", "description": "Run a shell command in the workstation directory",
        "parameters": {"type": "object", "properties": {
            "command": {"type": "string"}}, "required": ["command"]}}},
    {"type": "function", "function": {
        "name": "web_search", "description": "Search the web for current information (max 3 searches per task)",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string"}}, "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "fetch_url", "description": "Fetch a web page as plain text",
        "parameters": {"type": "object", "properties": {
            "url": {"type": "string"}}, "required": ["url"]}}},
]

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}


def providers():
    raw = os.environ.get("AGENT_OFFICE_PROVIDERS", "{}")
    return json.loads(raw)


def api(base_url, api_key, body):
    req = urllib.request.Request(base_url.rstrip("/") + "/chat/completions",
        data=json.dumps(body).encode(), method="POST",
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {api_key}"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return {"error_status": e.code,
                "error_body": e.read().decode(errors="replace")[:1500]}


def strip_html(page):
    page = re.sub(r"(?is)<(script|style|noscript).*?</\1>", " ", page)
    page = re.sub(r"(?s)<[^>]+>", " ", page)
    return re.sub(r"\s+", " ", html.unescape(page)).strip()


def web_search(query):
    base = os.environ.get("SEARCH_BASE_URL")
    key = os.environ.get("SEARCH_API_KEY")
    model = os.environ.get("SEARCH_MODEL")
    if not (base and key and model):
        return "web_search not configured (set SEARCH_BASE_URL/SEARCH_API_KEY/SEARCH_MODEL)"
    body = {"model": model, "enable_search": True, "enable_thinking": False,
            "max_tokens": 1500,
            "messages": [{"role": "user", "content":
                f"Search the web: {query}\nSummarize key findings with sources and dates. Do not invent."}]}
    out = api(base, key, body)
    if "error_status" in out:
        return f"search error: {out}"
    return out["choices"][0]["message"].get("content") or "no results"


def safe_path(ws, path):
    p = os.path.normpath(os.path.join(ws, path))
    if not p.startswith(ws):
        raise ValueError("path escapes workstation")
    return p


def run_tool(ws, name, args):
    if name == "list_files":
        out = []
        for dp, _, fns in os.walk(ws):
            for fn in fns:
                out.append(os.path.relpath(os.path.join(dp, fn), ws))
        return json.dumps(sorted(out), ensure_ascii=False)
    if name == "read_file":
        with open(safe_path(ws, args["path"]), encoding="utf-8", errors="replace") as f:
            return f.read()[:20000]
    if name == "write_file":
        p = safe_path(ws, args["path"])
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(args["content"])
        return f"written {args['path']} ({len(args['content'])} chars)"
    if name == "run_command":
        r = subprocess.run(args["command"], shell=True, cwd=ws,
                           capture_output=True, text=True, timeout=120)
        return (r.stdout + r.stderr)[:8000] or f"(exit {r.returncode}, no output)"
    if name == "web_search":
        return web_search(args["query"])[:8000]
    if name == "fetch_url":
        req = urllib.request.Request(args["url"], headers=UA)
        with urllib.request.urlopen(req, timeout=30) as r:
            return strip_html(r.read().decode(errors="replace"))[:12000]
    return f"unknown tool {name}"


def main():
    employee, model, level, task = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
    max_steps = int(sys.argv[5]) if len(sys.argv) > 5 else 12
    cfg = providers()[employee]
    api_key = os.environ[cfg["api_key_env"]]
    ws = os.path.join(ROOT, employee, "workstation")
    os.makedirs(ws, exist_ok=True)
    extra = {} if level == "off" else {"reasoning_effort": EFFORT.get(level, "high")}
    messages = [
        {"role": "system", "content":
         "You are an employee in an agent office, working in your own workstation. "
         "Use tools to actually do the work; write deliverables to files. "
         "For current information use web_search (max 3) and fetch_url, cite sources. "
         "When done, report briefly what you did and which files you delivered. "
         "Never invent work you did not do."},
        {"role": "user", "content": task},
    ]
    steps, usage = [], {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    for _ in range(max_steps):
        out = api(cfg["base_url"], api_key,
                  {"model": model, "messages": messages, "tools": TOOLS, **extra})
        if "error_status" in out:
            print(json.dumps({"status": "failed", "error": out, "steps": steps,
                              "usage": usage}, ensure_ascii=False))
            return
        u = out.get("usage") or {}
        for k in usage:
            usage[k] += u.get(k, 0)
        msg = out["choices"][0]["message"]
        messages.append(msg)
        calls = msg.get("tool_calls") or []
        if not calls:
            files = []
            for dp, _, fns in os.walk(ws):
                for fn in fns:
                    files.append(os.path.relpath(os.path.join(dp, fn), ws))
            print(json.dumps({"status": "done", "answer": msg.get("content"),
                              "steps": steps, "files": sorted(files),
                              "usage": usage, "actual_params": extra},
                             ensure_ascii=False))
            return
        for c in calls:
            name = c["function"]["name"]
            try:
                args = json.loads(c["function"].get("arguments") or "{}")
                result = run_tool(ws, name, args)
            except Exception as e:
                result = f"tool error: {e}"
            steps.append({"tool": name,
                          "args": {k: str(v)[:200] for k, v in args.items()},
                          "result_preview": result[:300]})
            messages.append({"role": "tool", "tool_call_id": c["id"], "content": result})
    print(json.dumps({"status": "failed", "error": "max_steps reached",
                      "steps": steps, "usage": usage}, ensure_ascii=False))


if __name__ == "__main__":
    main()
