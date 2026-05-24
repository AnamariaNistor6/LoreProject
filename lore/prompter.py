"""Terminal prompts — all user interaction during a session."""

from typing import List
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.text import Text
from lore.guard import SecretMatch

console = Console()


def ask_secret_action(matches: List[SecretMatch], file_path: str) -> str:
    """Warn about detected secrets, return 'block' | 'redact' | 'override'."""
    lines = "\n".join(
        f"  [yellow]Line {m.line_number}[/yellow]  [dim]{m.secret_type}[/dim]  →  {m.line_preview[:60]}…"
        for m in matches
    )
    console.print()
    console.print(Panel(
        Text.from_markup(
            f"[bold red]⚠  LORE GUARD — SECRET DETECTED[/bold red]\n\n"
            f"File: [bold]{file_path}[/bold]\n\n"
            f"{lines}\n\n"
            f"[dim]Nothing leaves your machine until you decide.[/dim]"
        ),
        border_style="red",
        padding=(1, 2),
    ))
    choice = Prompt.ask(
        "\n  Action",
        choices=["block", "redact", "override"],
        default="redact",
    )
    console.print()
    return choice


def ask_explanation(file_path: str, reason: str, added: int, removed: int) -> str:
    """Prompt developer for the rationale behind a significant change."""
    console.print()
    console.print(Panel(
        Text.from_markup(
            f"[bold bright_cyan]💬  Significant Change Detected[/bold bright_cyan]\n\n"
            f"File:    [bold]{file_path}[/bold]\n"
            f"Reason:  [dim]{reason}[/dim]\n"
            f"Lines:   [green]+{added}[/green]  [red]-{removed}[/red]"
        ),
        border_style="bright_cyan",
        padding=(1, 2),
    ))
    explanation = Prompt.ask(
        "  Why did you make this change? [dim](Enter to skip)[/dim]",
        default="",
    )
    console.print()
    return explanation


def show_recorded(explanation: str):
    if explanation:
        console.print(f"  [green]✓[/green] Captured: [dim]\"{explanation[:80]}\"[/dim]")
    else:
        console.print("  [dim]→ Change logged (no explanation)[/dim]")


def show_blocked():
    console.print("  [red]✗[/red] Diff blocked — not captured.")


def show_redacted(n: int):
    console.print(f"  [yellow]⚑[/yellow] {n} secret(s) redacted before capture.")
