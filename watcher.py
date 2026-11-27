"""Real-Time Workspace File Watcher for AI Peer Reviews.

Monitors the shared project directory for newly created or updated Markdown
review files (e.g., from Claude Desktop via MCP or LAN sync), logs changes,
and optionally creates automatic Git commits for audit tracking.
"""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Set


IGNORED_FILES: Set[str] = {
    "council_debate_log.md",
    "final_solution.md",
    "initial_draft.md",
}


def hash_file(path: Path) -> str:
    """Compute SHA-256 hash of a file to detect real content edits."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot_markdown_files(directory: Path) -> Dict[str, str]:
    """Return mapping of filename -> SHA-256 hash for tracked .md files."""
    snapshot: Dict[str, str] = {}
    for item in directory.glob("*.md"):
        if item.name in IGNORED_FILES:
            continue
        snapshot[item.name] = hash_file(item)
    return snapshot


def commit_detected_file(directory: Path, filename: str, event_type: str) -> None:
    """Commit newly detected or updated review file if Git repo exists."""
    if not (directory / ".git").exists():
        return
    try:
        subprocess.run(["git", "add", filename], cwd=directory, check=True, capture_output=True)
        subprocess.run(
            ["git", "commit", "-m", f"[Watcher] {event_type}: {filename}"],
            cwd=directory,
            check=True,
            capture_output=True,
        )
        print(f"    -> Auto-committed '{filename}' to Git.")
    except subprocess.CalledProcessError:
        pass


def watch_directory(directory: Path, interval: float = 2.0, auto_commit: bool = True) -> None:
    """Poll directory continuously for new or modified Markdown files."""
    print(f"[*] Watching directory for external AI reviews: {directory}")
    print(f"[*] Polling every {interval:.1f}s (Ctrl+C to stop)...")

    baseline = snapshot_markdown_files(directory)
    print(f"[*] Tracking {len(baseline)} existing .md file(s): {', '.join(sorted(baseline.keys()))}")

    try:
        while True:
            time.sleep(interval)
            current = snapshot_markdown_files(directory)
            timestamp = datetime.now().strftime("%H:%M:%S")

            for name, file_hash in current.items():
                if name not in baseline:
                    print(f"\n[{timestamp}] [NEW FILE DETECTED] {name}")
                    if auto_commit:
                        commit_detected_file(directory, name, "Detected new review")
                elif baseline[name] != file_hash:
                    print(f"\n[{timestamp}] [FILE UPDATED] {name}")
                    if auto_commit:
                        commit_detected_file(directory, name, "Updated review")

            for name in list(baseline.keys()):
                if name not in current:
                    print(f"\n[{timestamp}] [FILE REMOVED] {name}")

            baseline = current
    except KeyboardInterrupt:
        print("\n[*] Watcher stopped.")


def main() -> None:
    """CLI entry point for live review watcher."""
    parser = argparse.ArgumentParser(description="Watch workspace for external AI .md review files")
    parser.add_argument("--dir", type=str, default=".", help="Directory to watch")
    parser.add_argument("--interval", type=float, default=2.0, help="Polling interval in seconds")
    parser.add_argument("--no-commit", action="store_true", help="Disable automatic Git commits")
    args = parser.parse_args()

    watch_directory(Path(args.dir).resolve(), interval=args.interval, auto_commit=not args.no_commit)


if __name__ == "__main__":
    main()
