# 🎓 Notion Course Sync & Note Manager

An interactive, automated tool designed to build structured, hierarchical learning paths in Notion. It automatically populates your Notion **Projects** and **Notes** databases with courses, modules, topics, and sub-items, preserving their parent-child relationships and nesting them cleanly.

---

## 🚀 Why It Matters for Automation

Taking online courses or structuring deep learning paths often results in messy, disconnected notes. This tool automates the creation of a **structured database hierarchy** in Notion:

* **Time-saving**: No need to manually create dozens of nested pages for courses, modules, and sections.
* **Hierarchical Integrity**: Uses Notion's relational capabilities to nest sub-items inside sections, sections inside modules, and modules inside courses.
* **Clean Aesthetics**: Applies unified formatting, naming conventions, and clean icons (`📓`) automatically.
* **Interactive Control**: Interactive CLI prompts let you approve or dismiss notes/sub-items on the fly, preventing database bloat.

---

## 🛠️ Use Cases

1. **Course Outline Syncing**: Automatically construct the layout of a newly purchased course in your Notion learning tracker.
2. **Interactive Note-taking Setup**: Selectively initialize note pages for only the specific sections you are currently studying.
3. **Structured Knowledge Management**: Maintain a relational, easy-to-navigate wiki of your studies.

---

## 📁 Project Structure

```text
├── scripts/
│   ├── notion_projects_push.py   # Populates the Projects database structure (Course -> Modules -> Sections)
│   └── notion_notes_push.py      # Interactively prompts and pushes notes (Course -> Module -> Section -> Sub-item)
├── app.py                         # Unified CLI entry point router
├── pyproject.toml / uv.lock       # Project dependency management configurations
└── .env                           # Local environment credentials & Database IDs
```

---

## ⚙️ Setup Steps

### 1. Prerequisites

Ensure you have Python (version `3.14` or later recommended) and `uv` (or `pip`) installed.

### 2. Configure Notion Database Relations

Before running, make sure your Notion databases are configured with the following properties:

* **Projects Database**:
  * `Name` (Title)
  * `Parent item` (Relation to Projects - Self-relational)
  * `Status` (Select)
* **Notes Database**:
  * `Name` (Title)
  * `Parent item` (Relation to Notes - Self-relational)
  * `Projects` (Relation to Projects Database)
  * `Type` (Select)

### 3. Environment Setup

Create a `.env` file in the root directory and add your credentials:

```ini
NOTION_TOKEN=your_notion_integration_token
PROJECTS_DATABASE_ID=your_projects_database_id
NOTES_DATABASE_ID=your_notes_database_id
DEFAULT_AREA_RESOURCE=AI Learning
```

### 4. Install Dependencies

```bash
uv sync
```

---

## 🏃 Running Modes

Run the scripts via the unified router in `app.py`:

### Option A: Create Projects Structure

Creates the Course, Module, and Section pages in the Projects database.

```bash
uv run python -m app projects
```

### Option B: Interactive Notes Push

Queries the Projects database, sorts them hierarchically, and interactively prompts you to approve/dismiss notes. For sections with sub-items (subsections), it displays a menu to select specific items:

```bash
uv run python -m app notes
```

**Interactive Prompts Guide**:

* `y` / `[Enter]`: Create note page.
* `n`: Skip this item.
* `a`: Auto-approve all remaining items.
* `s`: Skip all remaining items.
* `q`: Quit execution gracefully.
* `1,3`: (When prompting on topic items) Selects specific sub-items to create notes for.

### Option C: Sync All

Runs the projects sync followed immediately by the interactive notes sync.

```bash
uv run python -m app all
```

---

## 🔮 Next Steps

* [ ] **Templates Integration**: Auto-inject default markdown layouts/templates into the body of the created note pages.

* [ ] **Dual Syncing**: Keep database structures in sync bi-directionally.

* [ ] **File / Markdown Importer**: Automatically generate note items from local markdown files or transcripts.
