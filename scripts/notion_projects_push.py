"""
scripts/notion_projects_push.py

Creates course + modules + topics as rows in the Projects database,
with Parent item relations and Status.
"""

from __future__ import annotations

import os
from typing import Any

from dotenv import load_dotenv
from notion_client import Client
from notion_client.errors import APIResponseError

load_dotenv()

NOTION_TOKEN = os.getenv("NOTION_TOKEN")
PROJECTS_DATABASE_ID = os.getenv("PROJECTS_DATABASE_ID")
COURSE_NAME = os.getenv(
    "COURSE_NAME",
    "Python and Cursor: Smarter Development with AI",
)

MODULES: dict[str, list[tuple[str, list[str]]]] = {
    "Module 1": [
        (
            "1. Introduction Cursor",
            [
                "1.1. Installing Cursor",
                "1.2. First Look and Quick Test",
            ],
        ),
        (
            "2. Exploring the Interface and Key Features",
            [
                "2.1. File Explorer and Project Management",
                "2.2. The Code Editor and Its Capabilities",
                "2.2.1. Intelligent Completion with Tab",
                "2.2.2. Chat Panel: Your Programming Assistant",
                "2.3. Composer Mode and the Cursor Agent",
                "2.4. @ Mentions: Global Context, Web and Documentation",
                "2.5. Summary of Key Features and Basic Workflow",
            ],
        ),
        (
            "3. Development with Python in Cursor",
            [
                "3.1. Creating a Python Project in Cursor",
                "3.2. Editing and Debugging Python Code with Cursor",
                "3.3. Comparison: Cursor vs VS Code vs PyCharm vs Jupyter",
                "3.4. Practical Exercises to Reinforce Learning",
            ],
        ),
    ],
    "Module 2": [
        (
            "4. Advanced Workflow",
            [],
        ),
        (
            "5. Implementation and Deployment",
            [
                "5.1. Version Control with Git in Cursor",
                "5.2. Documentation and Preparation for Sharing",
                "5.3. Application Deployment and Distribution",
                "5.4. Cursor as a Tool in the Project Life Cycle",
            ],
        ),
        (
            "6. Integrative Examples: Web, Data, Automation, and More",
            [
                "6.1. Example 1: Web Application with Flask — Personal Task Manager",
                "6.2. Example 2: Data Analysis — Monthly Sales Report",
                "6.3. Example 3: Automation — File Organiser",
                "6.4. Additional Example: Desktop Application with Graphical Interface (Tkinter)",
            ],
        ),
        (
            "7. Final Conclusion of the Course",
            [],
        ),
    ],
}


def require_settings() -> tuple[str, str]:
    missing = [
        name
        for name, value in {
            "NOTION_TOKEN": NOTION_TOKEN,
            "PROJECTS_DATABASE_ID": PROJECTS_DATABASE_ID,
        }.items()
        if not value
    ]

    if missing:
        raise RuntimeError(
            f"Missing required setting(s): {', '.join(missing)}. "
            "Check your .env file."
        )

    return NOTION_TOKEN, PROJECTS_DATABASE_ID


def create_database_page(
    notion: Client,
    database_id: str,
    title: str,
    parent_url: str | None = None,
    status: str = "To Do",
) -> str:
    properties: dict[str, Any] = {
        "Name": {"title": [{"type": "text", "text": {"content": title}}]},
        "Status": {"select": {"name": status}},
    }

    if parent_url is not None:
        properties["Parent item"] = {
            "relation": [{"id": parent_url}]
        }

    response = notion.pages.create(
        parent={"database_id": database_id},
        properties=properties,
    )
    return response["id"]


def main() -> None:
    token, database_id = require_settings()
    notion = Client(auth=token)

    try:
        course_page_id = create_database_page(
            notion=notion,
            database_id=database_id,
            title=COURSE_NAME,
            parent_url=None,
            status="Doing",
        )

        module_pages: dict[str, str] = {}

        for module_name in MODULES.keys():
            module_page_id = create_database_page(
                notion=notion,
                database_id=database_id,
                title=module_name,
                parent_url=course_page_id,
                status="To Do",
            )
            module_pages[module_name] = module_page_id

        for module_name, sections in MODULES.items():
            module_page_id = module_pages[module_name]

            for section_title, _subsections in sections:
                create_database_page(
                    notion=notion,
                    database_id=database_id,
                    title=section_title,
                    parent_url=module_page_id,
                    status="To Do",
                )

    except APIResponseError as error:
        raise SystemExit(
            f"Notion API error ({error.code}): {error.body}"
        ) from error

    print("Projects database structure created successfully.")
    print(f"Course page: https://www.notion.so/{course_page_id.replace('-', '')}")

    for module_name, page_id in module_pages.items():
        print(f"{module_name}: https://www.notion.so/{page_id.replace('-', '')}")


if __name__ == "__main__":
    main()