# Obsidian & NotebookLM Local Agent Bridge

An automation and sync pipeline connecting local **Obsidian Vaults**, **PDF libraries**, and **Google NotebookLM** via a local AI Agent workflow.

It utilizes the community-developed `notebooklm-mcp-cli` for NotebookLM synchronization and the `Local REST API` plugin for Obsidian communication.

---

## Features

- **Incremental Sync**: Scans local vaults for supported files (`.md`, `.pdf`, `.docx`, `.pptx`, `.txt`) and uploads new ones to the corresponding NotebookLM notebook.
- **Active Note Retrieval**: Communicates with Obsidian via the Local REST API to fetch the active document path and content in real-time.
- **Hybrid Write & Append**: Appends or writes responses back to Obsidian. If Obsidian is open, it writes via the REST API for instant editor UI refresh; if closed, it gracefully falls back to direct filesystem writes.

---

## Installation

### Prerequisites

1. **Python 3.12+**
2. **`notebooklm-mcp-cli`**:
   Ensure you have installed and authenticated it using a virtual environment:
   ```bash
   python3 -m venv --system-site-packages .venv
   .venv/bin/pip install notebooklm-mcp-cli
   ```
   Authenticate:
   ```bash
   # Log in to NotebookLM
   .venv/bin/nlm login
   ```

3. **Obsidian Local REST API Plugin**:
   Install the "Local REST API" plugin inside Obsidian and get your API key from the plugin settings page.

### Setup

1. Clone this repository.
2. Create your mapping configuration from the example:
   ```bash
   cp vault_notebook_mapping.json.example vault_notebook_mapping.json
   ```
3. Edit `vault_notebook_mapping.json` with your vault directories, NotebookLM notebook UUIDs, and Obsidian REST API credentials.

---

## Usage

Run the script using Python:

### 1. Sync Vault to NotebookLM
Sync all vaults or a specific vault:
```bash
python3 obsidian_notebooklm_bridge.py sync
# Or sync a specific vault
python3 obsidian_notebooklm_bridge.py sync --vault MyVault
```

### 2. Check Active Note (Obsidian REST API Test)
Retrieve current note content from active editor:
```bash
python3 obsidian_notebooklm_bridge.py active
```

### 3. Write/Append content to a note
```bash
python3 obsidian_notebooklm_bridge.py write --vault MyVault --file "Notes/Review.md" --content "New note content" --append
```

---

## License

MIT License.
