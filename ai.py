import json
import os
from anthropic import Anthropic
from fastapi import HTTPException

def ask(prompt: str) -> str:
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise HTTPException(503, "AI is disabled. Configure ANTHROPIC_API_KEY to use AI features.")
    try:
        client = Anthropic(api_key=api_key)
        response = client.messages.create(
            model=os.getenv("AI_MODEL", "claude-haiku-4-5-20251001"),
            max_tokens=2000,
            messages=[{"role": "user", "content": prompt}],
        )
        return "".join(block.text for block in response.content if block.type == "text")
    except Exception as exc:
        print("Anthropic API error:", exc)
        raise HTTPException(502, "AI request failed. Check the API key, model name, and server logs.")

def break_down(goal: str) -> list[dict]:
    text = ask(
        'Break this project goal into 4 to 7 actionable tasks. Reply only with a JSON '
        'array of objects with keys "title" and "description".\nGoal: ' + goal
    )
    try:
        start, end = text.index("["), text.rindex("]") + 1
        items = json.loads(text[start:end])
        return [
            {"title": str(item["title"])[:200], "description": str(item.get("description", ""))[:2000]}
            for item in items[:7]
        ]
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        raise HTTPException(502, "AI response could not be read. Please try again.")

def summarize(project: str, lines: list[str]) -> str:
    from datetime import date
    return ask(
        f"Today is {date.today()}. Write a short plain-text status report for project "
        f"'{project}': progress, overdue or risky items, and next steps.\n" + "\n".join(lines)
    )
