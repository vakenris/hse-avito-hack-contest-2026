"""Ask the contest model for concrete inputs for one unresolved pair."""
import json
import os
import re
import urllib.request


def propose(statement, source, tried, limit):
    prompt = (
        "Find legal input for this algorithmic problem on which the given code "
        "returns an incorrect answer. Return only a JSON array of stdin strings. "
        "Propose a new boundary or structure absent from the tested examples.\n"
        f"Statement:\n{statement}\nCode:\n{source}\nTried:\n{tried}"
    )
    request = urllib.request.Request(
        "https://hack-contest.hse-hack-club.ru/v1/chat/completions",
        data=json.dumps({
            "model": "Qwen/Qwen3-Coder-Next", "max_tokens": limit,
            "messages": [{"role": "user", "content": prompt}],
        }).encode(),
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + os.environ["TEAM_API_KEY"]},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)
    choice = result["choices"][0]
    usage = result.get("usage") or {}
    print(f"Qwen usage: input={usage.get('prompt_tokens', '?')} "
          f"output={usage.get('completion_tokens', '?')}; finish={choice.get('finish_reason', '?')}")
    content = choice["message"].get("content") or ""
    fenced = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", content, re.S)
    value = json.loads(fenced.group(1) if fenced else content)
    return [item for item in value if isinstance(item, str)] if isinstance(value, list) else []
