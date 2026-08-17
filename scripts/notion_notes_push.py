"""
scripts/notion_notes_push.py

Creates Notes rows linked to each Project row:
- One note per project (course / module / section).
- Links:
  - Projects relation → corresponding Projects row.
  - Area/Resource relation → resolved from DEFAULT_AREA_RESOURCE.
- Sets Type and an icon based on the project’s level in the hierarchy.
"""

from __future__ import annotations

import os
import re
from typing import Any

from dotenv import load_dotenv
from notion_client import Client
from notion_client.errors import APIResponseError
from scripts.notion_projects_push import MODULES

load_dotenv()

NOTION_TOKEN = os.getenv("NOTION_TOKEN")
PROJECTS_DATABASE_ID = os.getenv("PROJECTS_DATABASE_ID")
NOTES_DATABASE_ID = os.getenv("NOTES_DATABASE_ID")
DEFAULT_AREA_RESOURCE = os.getenv("DEFAULT_AREA_RESOURCE", "AI Learning")


def normalize_name(name: str) -> str:
    """
    Remove leading numbering like '1. ', '1.1. ', '6. ', etc.
    and normalize casing and spacing.
    """
    cleaned = re.sub(r'^[\d\.]+\s*', '', name)
    return cleaned.strip().lower()


def require_settings() -> tuple[str, str, str, str]:
    missing = {
        name: value
        for name, value in {
            "NOTION_TOKEN": NOTION_TOKEN,
            "PROJECTS_DATABASE_ID": PROJECTS_DATABASE_ID,
            "NOTES_DATABASE_ID": NOTES_DATABASE_ID,
            "DEFAULT_AREA_RESOURCE": DEFAULT_AREA_RESOURCE,
        }.items()
        if not value
    }

    if missing:
        raise RuntimeError(
            f"Missing required setting(s): {', '.join(missing)}. "
            "Check your .env file."
        )

    return (
        NOTION_TOKEN,
        PROJECTS_DATABASE_ID,
        NOTES_DATABASE_ID,
        DEFAULT_AREA_RESOURCE,
    )


def get_area_resource_id(
    notion: Client,
    area_name: str,
) -> str | None:
    """
    Resolve an Area/Resource page ID by name.
    Assumes there is a single 'Areas/Resources' database with a 'Name' title.
    You can adapt this if your Areas DB is different.
    """
    # Search for pages with this name in the workspace.
    # Then filter by those that are in the Areas/Resources DB.
    # For simplicity, we search and match on title.
    resp = notion.search(
        query=area_name,
        filter={"value": "page", "property": "object"},
    )

    for result in resp.get("results", []):
        props = result.get("properties", {})
        name_prop = props.get("Name") or props.get("title")
        if not name_prop:
            continue

        title_blocks = name_prop.get("title", [])
        if not title_blocks:
            continue

        text = "".join(t.get("plain_text", "") for t in title_blocks)
        if text.strip().lower() == area_name.strip().lower():
            return result["id"]

    return None


def create_note_for_project(
    notion: Client,
    notes_db_id: str,
    project_page_id: str,
    project_name: str,
    level: str,  # "course" | "module" | "section"
    area_resource_id: str | None,
    parent_note_id: str | None = None,
) -> str:
    """
    Create a Note row linked to a given project.
    - level determines Type.
    """
    type_map = {
        "course": "Course",
        "module": "Module",
        "section": "Section",
    }

    # Uniform notebook icon for all notes
    icon = "📓"

    note_type = type_map.get(level, "Module")

    properties: dict[str, Any] = {
        "Name": {
            "title": [
                {
                    "type": "text",
                    "text": {"content": project_name},
                }
            ]
        },
        "Type": {"select": {"name": note_type}},
        "Projects": {
            "relation": [{"id": project_page_id}]
        },
        "Status": {"status": {"name": "Inbox"}},
        "Favorite": {"checkbox": False},
        "Archive": {"checkbox": False},
    }

    if area_resource_id:
        properties["Area/Resource"] = {
            "relation": [{"id": area_resource_id}]
        }

    if parent_note_id:
        properties["Parent item"] = {
            "relation": [{"id": parent_note_id}]
        }

    response = notion.pages.create(
        parent={"database_id": notes_db_id},
        properties=properties,
        icon={"type": "emoji", "emoji": icon},
    )
    return response["id"]


def fetch_projects_tree(
    notion: Client,
    projects_db_id: str,
) -> list[dict[str, Any]]:
    """
    Fetch all non-archived project rows and return them with:
    - id
    - name
    - parent_id (if any)
    - level: course | module | section
    """
    # Query all rows from Projects DB (non-archived)
    # Using the SDK’s built-in query for simplicity.
    rows = notion.databases.query(
        database_id=projects_db_id,
        filter={
            "property": "Archive",
            "checkbox": {"equals": False},
        },
    )

    items = []
    for row in rows.get("results", []):
        page_id = row["id"]
        props = row.get("properties", {})

        name_prop = props.get("Name") or props.get("title")
        name = ""
        if name_prop:
            title_blocks = name_prop.get("title", [])
            name = "".join(t.get("plain_text", "") for t in title_blocks)

        parent_prop = props.get("Parent item")
        parent_id = None
        if parent_prop:
            rels = parent_prop.get("relation", [])
            if rels:
                parent_id = rels[0]["id"]

        # Infer level:
        # - no parent → course
        # - parent is course → module
        # - parent is module → section
        level: str = "section"
        if parent_id is None:
            level = "course"
        else:
            # Need to know if parent is course or module.
            # Simple heuristic: if parent itself has no parent, it's course.
            parent_row = notion.pages.retrieve(page_id=parent_id)
            p_props = parent_row.get("properties", {})
            p_parent_prop = p_props.get("Parent item")
            if p_parent_prop:
                p_rels = p_parent_prop.get("relation", [])
                if not p_rels:
                    level = "module"
                else:
                    level = "section"
            else:
                level = "module"

        items.append(
            {
                "id": page_id,
                "name": name,
                "parent_id": parent_id,
                "level": level,
            }
        )

    return items


class PushState:
    def __init__(self) -> None:
        self.approve_all: bool = False
        self.skip_all: bool = False


def main() -> None:
    (
        token,
        projects_db_id,
        notes_db_id,
        area_name,
    ) = require_settings()

    notion = Client(auth=token)

    area_resource_id = get_area_resource_id(notion, area_name)
    if not area_resource_id:
        print(
            f"Warning: Area/Resource '{area_name}' not found. "
            "Notes will be created without Area/Resource relation."
        )

    projects = fetch_projects_tree(notion, projects_db_id)

    # Sort projects by level depth: course (0) -> module (1) -> section (2)
    level_depth = {"course": 0, "module": 1, "section": 2}
    projects.sort(key=lambda x: level_depth.get(x["level"], 2))

    # Build mapping from section (topic) name to subsections
    topic_items: dict[str, list[str]] = {}
    for module_name, sections in MODULES.items():
        for section_title, subsections in sections:
            topic_items[normalize_name(section_title)] = subsections

    state = PushState()
    created_count = 0

    # Track project_page_id -> note_page_id to enable hierarchical nesting of notes
    project_to_note_map: dict[str, str] = {}

    for proj in projects:
        if state.skip_all:
            print(f"Skipping note(s) for '{proj['name']}' (skip-all enabled).")
            continue

        try:
            # Check level and interact
            level = proj["level"]
            name = proj["name"]
            
            # Resolve parent note ID if a parent project note was created
            parent_note_id = None
            if proj["parent_id"]:
                parent_note_id = project_to_note_map.get(proj["parent_id"])
            
            if level in ("course", "module"):
                if state.approve_all:
                    note_id = create_note_for_project(
                        notion=notion,
                        notes_db_id=notes_db_id,
                        project_page_id=proj["id"],
                        project_name=name,
                        level=level,
                        area_resource_id=area_resource_id,
                        parent_note_id=parent_note_id,
                    )
                    project_to_note_map[proj["id"]] = note_id
                    created_count += 1
                    print(f"Created note for {level.capitalize()} '{name}'.")
                else:
                    prompt = f"Create note for {level.capitalize()} '{name}'? (y=yes, n=no, a=all, s=skip remaining, q=quit) [y]: "
                    choice = input(prompt).strip().lower()
                    if not choice:
                        choice = "y"
                        
                    if choice == "q":
                        print("Exiting...")
                        break
                    elif choice == "a":
                        state.approve_all = True
                        note_id = create_note_for_project(
                            notion=notion,
                            notes_db_id=notes_db_id,
                            project_page_id=proj["id"],
                            project_name=name,
                            level=level,
                            area_resource_id=area_resource_id,
                            parent_note_id=parent_note_id,
                        )
                        project_to_note_map[proj["id"]] = note_id
                        created_count += 1
                        print(f"Created note for {level.capitalize()} '{name}'.")
                    elif choice == "s":
                        state.skip_all = True
                        print("Skipping remaining notes.")
                    elif choice == "y":
                        note_id = create_note_for_project(
                            notion=notion,
                            notes_db_id=notes_db_id,
                            project_page_id=proj["id"],
                            project_name=name,
                            level=level,
                            area_resource_id=area_resource_id,
                            parent_note_id=parent_note_id,
                        )
                        project_to_note_map[proj["id"]] = note_id
                        created_count += 1
                        print(f"Created note for {level.capitalize()} '{name}'.")
                    else:
                        print(f"Skipping '{name}'.")
            
            elif level == "section":
                # It's a topic section. Check if it has subsections.
                subsections = topic_items.get(normalize_name(name), [])
                if not subsections:
                    # No subsections, ask for the section itself
                    if state.approve_all:
                        note_id = create_note_for_project(
                            notion=notion,
                            notes_db_id=notes_db_id,
                            project_page_id=proj["id"],
                            project_name=name,
                            level=level,
                            area_resource_id=area_resource_id,
                            parent_note_id=parent_note_id,
                        )
                        project_to_note_map[proj["id"]] = note_id
                        created_count += 1
                        print(f"Created note for Section '{name}'.")
                    else:
                        prompt = f"Create note for Section '{name}'? (y=yes, n=no, a=all, s=skip remaining, q=quit) [y]: "
                        choice = input(prompt).strip().lower()
                        if not choice:
                            choice = "y"
                            
                        if choice == "q":
                            print("Exiting...")
                            break
                        elif choice == "a":
                            state.approve_all = True
                            note_id = create_note_for_project(
                                notion=notion,
                                notes_db_id=notes_db_id,
                                project_page_id=proj["id"],
                                project_name=name,
                                level=level,
                                area_resource_id=area_resource_id,
                                parent_note_id=parent_note_id,
                            )
                            project_to_note_map[proj["id"]] = note_id
                            created_count += 1
                            print(f"Created note for Section '{name}'.")
                        elif choice == "s":
                            state.skip_all = True
                            print("Skipping remaining notes.")
                        elif choice == "y":
                            note_id = create_note_for_project(
                                notion=notion,
                                notes_db_id=notes_db_id,
                                project_page_id=proj["id"],
                                project_name=name,
                                level=level,
                                area_resource_id=area_resource_id,
                                parent_note_id=parent_note_id,
                            )
                            project_to_note_map[proj["id"]] = note_id
                            created_count += 1
                            print(f"Created note for Section '{name}'.")
                        else:
                            print(f"Skipping '{name}'.")
                else:
                    # We have subsections! Present list of choices.
                    if state.approve_all:
                        selected_items = subsections
                    else:
                        print(f"\nTopic: {name}")
                        for idx, sub in enumerate(subsections, 1):
                            print(f"  [{idx}] {sub}")
                        
                        prompt = (
                            "Select items to create notes for (comma-separated list, 'all', 'none', 'q' to quit) [all]: "
                        )
                        choice = input(prompt).strip().lower()
                        if not choice:
                            choice = "all"
                            
                        if choice == "q":
                            print("Exiting...")
                            break
                        elif choice == "none":
                            selected_items = []
                        elif choice == "all":
                            selected_items = subsections
                        else:
                            selected_items = []
                            parts = [p.strip() for p in choice.split(",")]
                            for part in parts:
                                if part.isdigit():
                                    idx = int(part) - 1
                                    if 0 <= idx < len(subsections):
                                        selected_items.append(subsections[idx])
                                    else:
                                        print(f"Warning: Index {part} out of range.")
                                else:
                                    print(f"Warning: Invalid option '{part}'.")
                    
                    if selected_items:
                        # First, create the Section page note itself to act as the parent for subsections
                        section_note_id = create_note_for_project(
                            notion=notion,
                            notes_db_id=notes_db_id,
                            project_page_id=proj["id"],
                            project_name=name,
                            level=level,
                            area_resource_id=area_resource_id,
                            parent_note_id=parent_note_id,
                        )
                        project_to_note_map[proj["id"]] = section_note_id
                        created_count += 1
                        print(f"Created note for Section '{name}' (parent for items).")
                        
                        # Create note for each selected item nested under the Section note
                        for item in selected_items:
                            create_note_for_project(
                                notion=notion,
                                notes_db_id=notes_db_id,
                                project_page_id=proj["id"],
                                project_name=item,
                                level=level,
                                area_resource_id=area_resource_id,
                                parent_note_id=section_note_id,
                            )
                            created_count += 1
                            print(f"Created note for item '{item}'.")
                        
        except APIResponseError as err:
            print(f"Error creating note for '{proj['name']}': {err}")

    print(f"Created {created_count} note(s) in the Notes database.")


if __name__ == "__main__":
    main()
