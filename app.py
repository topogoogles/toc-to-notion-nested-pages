"""
root/app.py

CLI router for Notion push scripts.

Usage examples:
  uv run python -m app projects
  uv run python -m app notes
  uv run python -m app all
"""

from __future__ import annotations

import sys


def run_projects() -> None:
    from scripts import notion_projects_push as mod
    mod.main()


def run_notes() -> None:
    from scripts import notion_notes_push as mod
    mod.main()


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: uv run python -m app <projects|notes|all>")
        sys.exit(1)

    command = sys.argv[1].lower()

    if command == "projects":
        run_projects()
    elif command == "notes":
        run_notes()
    elif command == "all":
        run_projects()
        run_notes()
    else:
        print(f"Unknown command: {command}")
        print("Use: projects | notes | all")
        sys.exit(1)


if __name__ == "__main__":
    main()