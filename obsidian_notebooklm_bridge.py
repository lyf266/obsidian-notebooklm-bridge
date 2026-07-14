#!/usr/bin/env python3
import os
import sys
import json
import argparse
import subprocess
import requests
import urllib3

# Suppress insecure request warnings for self-signed certificates
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Path resolution
import shutil
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
LOCAL_CONFIG = os.path.join(SCRIPT_DIR, "vault_notebook_mapping.json")

if os.path.exists(LOCAL_CONFIG):
    CONFIG_PATH = LOCAL_CONFIG
else:
    CONFIG_PATH = "/home/f1are/下载/作业/record/vault_notebook_mapping.json"

nlm_in_path = shutil.which("nlm")
if nlm_in_path:
    NLM_PATH = nlm_in_path
else:
    NLM_PATH = "/home/f1are/.venv-notebooklm-sys/bin/nlm"


def load_config():
    if not os.path.exists(CONFIG_PATH):
        print(f"Error: Configuration file not found at {CONFIG_PATH}")
        sys.exit(1)
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

def run_nlm_cmd(args):
    """Run an nlm CLI command and return the stdout."""
    try:
        result = subprocess.run(
            [NLM_PATH] + args,
            capture_output=True,
            text=True,
            check=True
        )
        return result.stdout
    except subprocess.CalledProcessError as e:
        print(f"Error running nlm command {' '.join(args)}:")
        print(f"Exit code: {e.returncode}")
        print(f"Stdout: {e.stdout}")
        print(f"Stderr: {e.stderr}")
        return None

def get_notebook_sources(notebook_id):
    """Get list of sources in the notebook."""
    stdout = run_nlm_cmd(["source", "list", "--json", notebook_id])
    if not stdout:
        return []
    try:
        return json.loads(stdout)
    except json.JSONDecodeError:
        print("Error: Failed to parse nlm output as JSON.")
        return []

def get_local_files(vault_path):
    """Walk local vault and return list of absolute paths of supported files."""
    supported_exts = {".md", ".pdf", ".docx", ".pptx", ".txt"}
    local_files = []
    
    for root, dirs, files in os.walk(vault_path):
        # Skip hidden directories like .obsidian
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for file in files:
            ext = os.path.splitext(file)[1].lower()
            if ext in supported_exts:
                local_files.append(os.path.join(root, file))
                
    return local_files

def sync_vault(vault_config):
    vault_name = vault_config["name"]
    vault_path = vault_config["path"]
    notebook_id = vault_config["notebook_id"]
    notebook_name = vault_config["notebook_name"]
    
    print(f"\n========== Syncing Vault: {vault_name} -> NotebookLM: {notebook_name} ==========")
    
    if not os.path.exists(vault_path):
        print(f"Error: Local vault path does not exist: {vault_path}")
        return
        
    # 1. Fetch Cloud Sources
    print("Fetching cloud sources from NotebookLM...")
    cloud_sources = get_notebook_sources(notebook_id)
    cloud_titles = {s["title"] for s in cloud_sources}
    print(f"Cloud has {len(cloud_titles)} files.")
    
    # 2. Scan Local Files
    print("Scanning local files...")
    local_files = get_local_files(vault_path)
    print(f"Local vault has {len(local_files)} supported files.")
    
    # 3. Determine Files to Add
    to_upload = []
    for filepath in local_files:
        basename = os.path.basename(filepath)
        if basename not in cloud_titles:
            to_upload.append(filepath)
            
    if not to_upload:
        print("✓ Everything is up-to-date! No files to upload.")
        return
        
    print(f"Found {len(to_upload)} new files to upload.")
    
    # 4. Upload Files
    success_count = 0
    for i, filepath in enumerate(to_upload, 1):
        basename = os.path.basename(filepath)
        print(f"[{i}/{len(to_upload)}] Uploading {basename}...")
        
        # Run nlm source add <notebook_id> --file <path>
        stdout = run_nlm_cmd(["source", "add", notebook_id, "--file", filepath])
        if stdout is not None:
            print(f"✓ Uploaded successfully.")
            success_count += 1
        else:
            print(f"✗ Failed to upload {basename}.")
            
    print(f"Sync complete. Successfully uploaded {success_count}/{len(to_upload)} files.")

def cmd_sync(args):
    config = load_config()
    vaults = config.get("vaults", [])
    
    if args.vault:
        target_vaults = [v for v in vaults if v["name"].lower() == args.vault.lower()]
        if not target_vaults:
            print(f"Error: Vault '{args.vault}' not found in configuration.")
            sys.exit(1)
    else:
        target_vaults = vaults
        
    for vault in target_vaults:
        sync_vault(vault)

def make_obsidian_request(method, endpoint, api_config, data=None, headers=None):
    """Make request to Obsidian Local REST API, returns response or None if failed."""
    url = f"{api_config['url']}{endpoint}"
    if not headers:
        headers = {}
    headers["Authorization"] = f"Bearer {api_config['key']}"
    
    try:
        if method.upper() == "GET":
            response = requests.get(url, headers=headers, verify=False, timeout=3)
        elif method.upper() == "PUT":
            response = requests.put(url, headers=headers, data=data, verify=False, timeout=3)
        elif method.upper() == "POST":
            response = requests.post(url, headers=headers, data=data, verify=False, timeout=3)
        elif method.upper() == "PATCH":
            response = requests.patch(url, headers=headers, data=data, verify=False, timeout=3)
        else:
            return None
        return response
    except requests.exceptions.RequestException:
        # Connection failed (Obsidian not running)
        return None

def cmd_active(args):
    config = load_config()
    api_config = config.get("obsidian_api", {})
    
    print("Connecting to Obsidian Local REST API...")
    response = make_obsidian_request("GET", "/active", api_config)
    
    if response and response.status_code == 200:
        data = response.json()
        print("\nActive Note Information:")
        print(f"Path: {data.get('path')}")
        print("--- Content Preview ---")
        content = data.get("content", "")
        # Print first 20 lines
        lines = content.splitlines()
        for line in lines[:20]:
            print(line)
        if len(lines) > 20:
            print(f"... and {len(lines) - 20} more lines.")
    else:
        print("✗ Could not connect to Obsidian. Make sure Obsidian is open and the Local REST API plugin is enabled.")

def cmd_write(args):
    config = load_config()
    api_config = config.get("obsidian_api", {})
    vaults = config.get("vaults", [])
    
    # 1. Resolve target file
    vault = next((v for v in vaults if v["name"].lower() == args.vault.lower()), None)
    if not vault:
        print(f"Error: Vault '{args.vault}' not found in configuration.")
        sys.exit(1)
        
    vault_path = vault["path"]
    relative_file_path = args.file
    # Ensure MD extension
    if not relative_file_path.endswith(".md"):
        relative_file_path += ".md"
        
    abs_file_path = os.path.join(vault_path, relative_file_path)
    
    # Content to write
    content_to_write = args.content
    if args.append:
        # Read existing content first
        existing_content = ""
        # Try REST API first
        response = make_obsidian_request("GET", f"/vault/{relative_file_path}", api_config)
        if response and response.status_code == 200:
            existing_content = response.text
        elif os.path.exists(abs_file_path):
            with open(abs_file_path, "r", encoding="utf-8") as f:
                existing_content = f.read()
                
        # Append logic (add newlines if needed)
        if existing_content and not existing_content.endswith("\n"):
            existing_content += "\n"
        content_to_write = existing_content + content_to_write

    # 2. Try to write via REST API
    endpoint = f"/vault/{relative_file_path}"
    headers = {"Content-Type": "text/markdown"}
    
    print(f"Attempting to write to Obsidian via REST API ({relative_file_path})...")
    response = make_obsidian_request("PUT", endpoint, api_config, data=content_to_write.encode("utf-8"), headers=headers)
    
    if response and response.status_code in (200, 201, 204):
        print(f"✓ Successfully wrote to note via Obsidian REST API.")
    else:
        # 3. Fallback to direct file write
        print("Obsidian REST API is down. Falling back to direct filesystem write...")
        try:
            os.makedirs(os.path.dirname(abs_file_path), exist_ok=True)
            with open(abs_file_path, "w", encoding="utf-8") as f:
                f.write(content_to_write)
            print(f"✓ Successfully wrote directly to filesystem: {abs_file_path}")
        except Exception as e:
            print(f"✗ Failed to write file: {e}")
            sys.exit(1)

def main():
    parser = argparse.ArgumentParser(description="Obsidian & NotebookLM Local Agent Bridge")
    subparsers = parser.add_subparsers(dest="command", help="Subcommand to run")
    
    # Sync command
    parser_sync = subparsers.add_parser("sync", help="Sync local vault files to NotebookLM")
    parser_sync.add_argument("--vault", "-v", help="Name of specific vault to sync (defaults to all)")
    
    # Active note command
    subparsers.add_parser("active", help="Get the path and content of the active note in Obsidian")
    
    # Write/Append command
    parser_write = subparsers.add_parser("write", help="Write or append content to a note")
    parser_write.add_argument("--vault", "-v", required=True, help="Name of the target vault")
    parser_write.add_argument("--file", "-f", required=True, help="Relative file path in the vault (e.g. 'Notes/finance.md')")
    parser_write.add_argument("--content", "-c", required=True, help="Text content to write")
    parser_write.add_argument("--append", "-a", action="store_true", help="Append content instead of overwriting")
    
    args = parser.parse_args()
    
    if args.command == "sync":
        cmd_sync(args)
    elif args.command == "active":
        cmd_active(args)
    elif args.command == "write":
        cmd_write(args)
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
