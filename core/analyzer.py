"""
analyzer.py — Ollama backend (fully local, no API key required)

Requires Ollama running locally: https://ollama.com
Recommended model: ollama pull llama3.2
Or lighter option:  ollama pull phi3

Default model is read from OLLAMA_MODEL env var, falls back to 'llama3.2'
"""

import json
import re
import os
import requests

OLLAMA_URL   = os.environ.get("OLLAMA_URL",   "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "llama3.2")


def _call(prompt: str) -> str:
    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json={
                "model":  OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.2, "num_predict": 600}
            },
            timeout=120
        )
        response.raise_for_status()
        return response.json().get("response", "").strip()
    except requests.exceptions.ConnectionError:
        raise RuntimeError(
            f"Cannot connect to Ollama at {OLLAMA_URL}. "
            "Make sure Ollama is running: `ollama serve`"
        )
    except requests.exceptions.Timeout:
        raise RuntimeError("Ollama request timed out. Try a lighter model: phi3")


def check_ollama() -> tuple[bool, str]:
    try:
        r = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        r.raise_for_status()
        models = [m["name"] for m in r.json().get("models", [])]
        model_base = OLLAMA_MODEL.split(":")[0]
        available = any(model_base in m for m in models)
        if not available:
            return False, (
                f"Model '{OLLAMA_MODEL}' not found. "
                f"Run: ollama pull {OLLAMA_MODEL}\n"
                f"Available: {', '.join(models) or 'none'}"
            )
        return True, f"Ollama ready — model: {OLLAMA_MODEL}"
    except Exception as e:
        return False, f"Ollama not reachable at {OLLAMA_URL}: {e}"


def _parse_json(text: str) -> dict:
    text = text.replace("```json", "").replace("```", "").strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r'\{.*\}', text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except Exception:
                pass
    return {}


def analyze_module(module: dict) -> dict:
    prompt = f"""You are a senior software architect. Analyze this code module.
Respond ONLY with a valid JSON object. No explanation, no markdown, no extra text.

{{
  "summary": "one clear sentence describing what this file does",
  "purpose": "what role this plays in the overall system",
  "layer": "one of: ui, api, service, database, utility, config, test, middleware",
  "complexity": "low or medium or high",
  "key_responsibilities": ["2 to 4 short bullet points"]
}}

File: {module['path']}
Language: {module['language']}
Functions: {module['functions'][:10]}
Classes: {module['classes'][:5]}
Imports: {module['imports'][:10]}

Code:
{module['content_preview'][:1500]}
"""
    raw = _call(prompt)
    result = _parse_json(raw)
    defaults = {
        "summary": f"Module at {module['path']}",
        "purpose": "Unknown",
        "layer": "utility",
        "complexity": "medium",
        "key_responsibilities": []
    }
    defaults.update(result)
    return defaults


def analyze_architecture(summaries: list[dict], repo_name: str) -> dict:
    modules_desc = "\n".join([
        f"[{s['analysis']['layer']}] {s['path']}: {s['analysis']['summary']}"
        for s in summaries[:20]
    ])

    prompt = f"""You are a senior software architect. Analyze this repository.
Respond ONLY with a valid JSON object. No explanation, no markdown, no extra text.

{{
  "project_type": "concise project type e.g. REST API or CLI Tool or Web App",
  "main_language": "primary programming language",
  "frameworks": ["list of detected frameworks"],
  "architecture_pattern": "e.g. MVC or Microservices or Monolith",
  "overview": "3 to 4 sentence developer onboarding description",
  "entry_points": ["likely main entry files"],
  "tech_stack": ["key technologies used"],
  "layers": {{
    "ui": [], "api": [], "service": [], "database": [],
    "middleware": [], "utility": [], "config": [], "test": []
  }}
}}

Repository: {repo_name}
Modules:
{modules_desc}
"""
    raw = _call(prompt)
    result = _parse_json(raw)

    if not result:
        result = {
            "project_type": "Software Project",
            "main_language": "Unknown",
            "frameworks": [],
            "architecture_pattern": "Unknown",
            "overview": f"Repository {repo_name} with {len(summaries)} analyzed modules.",
            "entry_points": [],
            "tech_stack": [],
            "layers": {}
        }
    return result


def analyze_repository(parsed_files: list[dict], repo_name: str) -> dict:
    ok, msg = check_ollama()
    if not ok:
        raise RuntimeError(msg)
    print(f"  [✓] {msg}")

    summaries = []
    total = len(parsed_files)

    for i, module in enumerate(parsed_files, 1):
        print(f"  [{i}/{total}] Analyzing {module['path']}...")
        analysis = analyze_module(module)
        summaries.append({
            'path':      module['path'],
            'language':  module['language'],
            'extension': module['extension'],
            'functions': module['functions'],
            'classes':   module['classes'],
            'imports':   module['imports'],
            'analysis':  analysis
        })

    print("  [*] Synthesizing architecture...")
    architecture = analyze_architecture(summaries, repo_name)

    return {
        'repo_name':    repo_name,
        'modules':      summaries,
        'architecture': architecture,
        'total_files':  total,
    }
