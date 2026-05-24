#!/usr/bin/env python3
"""Lore — The Story Behind Your Code."""

import argparse
import sys
from pathlib import Path
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.text import Text

load_dotenv()
console = Console()


def print_banner():
    t = Text()
    t.append("\n  ◈  LORE\n", style="bold bright_white")
    t.append("  The Story Behind Your Code\n", style="dim white")
    console.print(Panel(t, border_style="bright_cyan", padding=(0, 4)))


def cmd_start(args):
    from lore.storage import session_exists, create_session
    from lore.watcher import LoreWatcher

    watch_path = Path(args.path).resolve()
    if not watch_path.exists():
        console.print(f"[red]✗ Path not found: {watch_path}[/red]")
        sys.exit(1)

    if session_exists():
        console.print("[yellow]⚠  Session already running. Run 'lore finish' first.[/yellow]")
        sys.exit(1)

    print_banner()
    console.print(f"\n[bright_cyan]◆[/bright_cyan] Watching: [bold]{watch_path}[/bold]")
    idle_label = "30 min (relaxed)" if args.relaxed else f"{args.idle} min"
    console.print(f"[bright_cyan]◆[/bright_cyan] Idle threshold: [bold]{idle_label}[/bold]")
    console.print("\n[dim]Code normally. Lore will ask you questions at natural break points.[/dim]")
    console.print("[dim]Press Ctrl+C or run 'lore finish' in another terminal when done.\n[/dim]")

    create_session(str(watch_path))
    watcher = LoreWatcher(str(watch_path), idle_minutes=args.idle, relaxed=args.relaxed)

    try:
        watcher.start()
    except KeyboardInterrupt:
        console.print("\n[yellow]Session paused. Run 'lore finish' to generate your narrative.[/yellow]")
        watcher.stop()


def cmd_finish(args):
    from lore.storage import load_session, clear_session
    from lore.narrator import generate_narrative

    session = load_session()
    if session is None:
        console.print("[red]✗ No active session. Start one with 'lore start'.[/red]")
        sys.exit(1)

    events = session.get("events", [])
    if not events:
        console.print("[yellow]⚠  No significant changes were captured.[/yellow]")
        clear_session()
        return

    print_banner()
    console.print(f"\n[bright_cyan]◆[/bright_cyan] [bold]{len(events)}[/bold] significant change(s) captured")
    console.print("[dim]Synthesizing narrative...[/dim]\n")

    narrative = generate_narrative(session)

    out = Path(session["watch_path"]) / "LORE.md"
    out.write_text(narrative, encoding="utf-8")

    console.print(Panel(narrative, title="[bold bright_white]Your Lore[/bold bright_white]", border_style="bright_cyan"))
    console.print(f"\n[green]✓[/green] Saved to [bold]{out}[/bold]")
    clear_session()


def main():
    parser = argparse.ArgumentParser(prog="lore", description="Lore — The Story Behind Your Code")
    sub = parser.add_subparsers(dest="command")

    sp = sub.add_parser("start", help="Start a Lore session")
    sp.add_argument("path", nargs="?", default=".", help="Directory to watch (default: .)")
    sp.add_argument("--idle", type=float, default=2.0, help="Idle minutes before prompting (default: 2)")
    sp.add_argument("--relaxed", action="store_true", help="Check in every 30 minutes instead")

    sub.add_parser("finish", help="Generate narrative and end session")

    args = parser.parse_args()
    if args.command == "start":
        cmd_start(args)
    elif args.command == "finish":
        cmd_finish(args)
    else:
        print_banner()
        parser.print_help()


if __name__ == "__main__":
    main()
