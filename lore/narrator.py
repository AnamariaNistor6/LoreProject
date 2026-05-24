"""AI narrative generation — called once at 'lore finish'."""

import os
from rich.console import Console
from rich.live import Live
from rich.spinner import Spinner

console = Console()

_PROMPT = """\
You are a senior engineer writing a concise, human-readable development story for a code review audience.

Below is a log of significant code changes captured during a development session, with the developer's real-time explanations.

Your task:
- Write a narrative in past tense describing what the developer did and WHY
- Use the developer's own explanations as the core reasoning
- Group logically related changes into phases
- If no explanation was given, infer rationale from the diff
- Keep it professional but conversational — like an expanded, story-form commit message
- Note any changes where secrets were redacted (mention it briefly as good security hygiene)

Output format (Markdown):

## Summary
One or two sentences describing the overall goal of the session.

## Development Story
A flowing narrative describing what happened, chronologically.

## Key Decisions
A bullet list of 2–4 important decisions or tradeoffs made.

---

SESSION DATA:
{session_data}
"""


def _format_session(session: dict) -> str:
    parts = [
        f"Project: {session['watch_path']}",
        f"Started: {session['started_at']}",
        f"Changes: {len(session['events'])}",
        "",
    ]
    for i, ev in enumerate(session["events"], 1):
        parts.append(f"--- Change {i} ---")
        parts.append(f"Time: {ev['timestamp']}")
        parts.append(f"File: {ev['file']}")
        if ev.get("secrets_redacted"):
            parts.append(f"Note: {ev['secrets_count']} secret(s) were redacted by Lore Guard")
        expl = ev.get("explanation") or "(no explanation provided)"
        parts.append(f"Developer said: {expl}")
        parts.append("Diff (truncated to 1500 chars):")
        parts.append(ev["diff"][:1500])
        parts.append("")
    return "\n".join(parts)


def generate_narrative(session: dict) -> str:
    prompt = _PROMPT.format(session_data=_format_session(session))

    gemini_key = os.getenv("GEMINI_API_KEY")
    openai_key = os.getenv("OPENAI_API_KEY")

    if gemini_key:
        return _gemini(prompt, session)
    elif openai_key:
        return _openai(prompt, session)
    else:
        console.print("[yellow]⚠  No API key found — generating fallback narrative.[/yellow]")
        console.print("[dim]  Set GEMINI_API_KEY or OPENAI_API_KEY in your .env file.[/dim]\n")
        return _fallback(session)


# Models confirmed available — queried via genai.list_models()
_GEMINI_MODELS = [
    "gemini-2.0-flash-lite",   # lightest, least likely to hit quota
    "gemini-2.0-flash",        # standard
    "gemini-2.5-flash",        # latest flash
]


def _gemini(prompt: str, session: dict) -> str:
    import google.generativeai as genai
    genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

    last_error = None
    for model_name in _GEMINI_MODELS:
        try:
            console.print(f"[dim]Trying model: {model_name}...[/dim]")
            model = genai.GenerativeModel(model_name)
            with Live(Spinner("dots", text=f"[dim]Synthesizing with {model_name}...[/dim]"), refresh_per_second=10):
                resp = model.generate_content(prompt)
            return resp.text
        except Exception as e:
            last_error = e
            err = str(e)
            if "429" in err or "quota" in err.lower():
                console.print(f"[yellow]⚠  {model_name} quota exceeded, trying next...[/yellow]")
                continue
            elif "404" in err or "not found" in err.lower():
                console.print(f"[yellow]⚠  {model_name} not available, trying next...[/yellow]")
                continue
            else:
                console.print(f"[red]✗ Gemini error ({model_name}): {e}[/red]")
                break

    console.print(f"[red]✗ All Gemini models failed. Last error: {last_error}[/red]")
    console.print("[dim]Generating plain-text fallback instead.[/dim]\n")
    return _fallback(session)


def _openai(prompt: str, session: dict) -> str:
    try:
        from openai import OpenAI
        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        with Live(Spinner("dots", text="[dim]Synthesizing with GPT-4o...[/dim]"), refresh_per_second=10):
            resp = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=1500,
            )
        return resp.choices[0].message.content
    except Exception as e:
        console.print(f"[red]✗ OpenAI error: {e}[/red]")
        console.print("[dim]Generating plain-text fallback instead.[/dim]\n")
        return _fallback(session)


def _fallback(session: dict) -> str:
    events = session.get("events", [])
    lines = [
        "# Lore Session Narrative",
        "",
        "> *Generated without AI — add GEMINI_API_KEY or OPENAI_API_KEY to your .env for the full narrative.*",
        "",
        "## Summary",
        f"Session recorded {len(events)} significant change(s).",
        "",
        "## Development Story",
    ]
    for i, ev in enumerate(events, 1):
        expl = ev.get("explanation") or "No explanation provided."
        lines.append(f"{i}. **{ev['file']}** — {expl}")
    return "\n".join(lines)
