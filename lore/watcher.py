"""File system watcher with idle-detection and smart prompting."""

import threading
import time
from pathlib import Path

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from rich.console import Console

from lore.differ import compute_diff
from lore.guard import scan_diff, redact_diff
from lore.prompter import ask_explanation, ask_secret_action, show_recorded, show_blocked, show_redacted
from lore.storage import add_event, get_snapshot, save_snapshot

console = Console()

WATCHED_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".go",
    ".rs", ".cpp", ".c", ".cs", ".rb", ".php", ".swift",
    ".kt", ".vue", ".html", ".css", ".scss",
    ".json", ".yaml", ".yml", ".toml", ".env",
}

IGNORED_DIRS = {
    ".git", "__pycache__", "node_modules", ".venv", "venv",
    ".idea", ".vscode", "dist", "build", ".mypy_cache",
}


class _Handler(FileSystemEventHandler):
    def __init__(self, idle_minutes: float, relaxed: bool):
        super().__init__()
        self.idle_seconds = 30 * 60 if relaxed else idle_minutes * 60
        self._pending: list[tuple[str, object, list]] = []   # (path, diff_result, secrets)
        self._lock = threading.Lock()
        self._timer: threading.Timer | None = None
        self._prompting = False

    # ------------------------------------------------------------------ watchdog
    def on_modified(self, event):
        if event.is_directory:
            return
        path = event.src_path
        if Path(path).suffix.lower() not in WATCHED_EXTENSIONS:
            return
        if any(d in path for d in IGNORED_DIRS):
            return
        self._process(path)

    # ------------------------------------------------------------------ core
    def _process(self, file_path: str):
        try:
            new_content = Path(file_path).read_text(encoding="utf-8", errors="ignore")
        except Exception:
            return

        old_content = get_snapshot(file_path)

        # First time we see this file — just save it as baseline, don't diff
        if old_content is None:
            save_snapshot(file_path, new_content)
            return

        save_snapshot(file_path, new_content)

        diff_result = compute_diff(old_content, new_content, Path(file_path).name)
        if not diff_result.is_significant:
            return

        secrets = scan_diff(diff_result.diff)

        with self._lock:
            self._pending.append((file_path, diff_result, secrets))

        self._reschedule()

    def _reschedule(self):
        with self._lock:
            if self._timer:
                self._timer.cancel()
            self._timer = threading.Timer(self.idle_seconds, self._flush)
            self._timer.daemon = True
            self._timer.start()

    # ------------------------------------------------------------------ flush
    def _flush(self):
        with self._lock:
            if self._prompting or not self._pending:
                return
            batch = list(self._pending)
            self._pending.clear()
            self._prompting = True

        try:
            for file_path, diff_result, secrets in batch:
                self._handle_one(file_path, diff_result, secrets)
        finally:
            with self._lock:
                self._prompting = False

    def _handle_one(self, file_path: str, diff_result, secrets: list):
        diff = diff_result.diff

        if secrets:
            action = ask_secret_action(secrets, file_path)
            if action == "block":
                show_blocked()
                return
            if action == "redact":
                diff = redact_diff(diff, secrets)
                show_redacted(len(secrets))

        explanation = ask_explanation(
            file_path,
            diff_result.reason,
            diff_result.added,
            diff_result.removed,
        )

        add_event(
            file_path=file_path,
            diff=diff,
            explanation=explanation,
            secrets_count=len(secrets) if secrets else 0,
        )
        show_recorded(explanation)


class LoreWatcher:
    def __init__(self, watch_path: str, idle_minutes: float, relaxed: bool):
        self._path = watch_path
        self._handler = _Handler(idle_minutes, relaxed)
        self._observer = Observer()

    def _build_baseline(self):
        """Snapshot every existing watched file before we start listening.
        This prevents the first save from being compared against an empty string."""
        count = 0
        root = Path(self._path)
        for file_path in root.rglob("*"):
            if not file_path.is_file():
                continue
            if file_path.suffix.lower() not in WATCHED_EXTENSIONS:
                continue
            if any(d in str(file_path) for d in IGNORED_DIRS):
                continue
            try:
                content = file_path.read_text(encoding="utf-8", errors="ignore")
                save_snapshot(str(file_path), content)
                count += 1
            except Exception:
                pass
        console.print(f"[dim]Baselined {count} file(s). Ready.[/dim]\n")

    def start(self):
        self._build_baseline()
        self._observer.schedule(self._handler, self._path, recursive=True)
        self._observer.start()
        console.print(f"[green]✓[/green] Lore is watching. Code away!\n")
        try:
            while self._observer.is_alive():
                time.sleep(1)
        finally:
            self._observer.stop()
            self._observer.join()

    def stop(self):
        self._observer.stop()
