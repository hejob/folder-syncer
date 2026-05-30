"""Command Line Interface (CLI) runner.

Handles commands to configure and trigger backup processes from the terminal.
"""

import argparse
import sys
import uuid
from pathlib import Path
from .config import AppConfig, FolderConfig, load_config, save_config
from .engine import SyncEngine


def cmd_init(args: argparse.Namespace) -> None:
    """Initializes global Google Drive configuration."""
    config = load_config()
    if args.credentials:
        # Resolve to absolute path
        config.credentials_path = str(Path(args.credentials).resolve())
    if args.root:
        config.root_folder = args.root

    save_config(config)
    print("Configuration updated:")
    print(f"  Credentials Path: {config.credentials_path}")
    print(f"  Root Folder:      {config.root_folder}")


def cmd_add(args: argparse.Namespace) -> None:
    """Adds a local directory mapping to backup config."""
    config = load_config()
    local_path = Path(args.local_path).resolve()
    if not local_path.exists() or not local_path.is_dir():
        print(f"Error: Path '{args.local_path}' does not exist or is not a directory.")
        sys.exit(1)

    # Check if local path is already added
    for f in config.folders:
        if Path(f.local_path).resolve() == local_path:
            print(f"Warning: Local path '{local_path}' is already configured (ID: {f.id}).")
            sys.exit(0)

    folder_id = str(uuid.uuid4())[:8]
    new_folder = FolderConfig(
        id=folder_id,
        local_path=str(local_path),
        cloud_subfolder=args.subfolder,
        delete_orphaned=args.delete_orphaned,
    )
    config.folders.append(new_folder)
    save_config(config)
    print(f"Successfully added folder configuration (ID: {folder_id}):")
    print(f"  Local:  {new_folder.local_path}")
    print(f"  Cloud:  {config.root_folder}/{new_folder.cloud_subfolder}")


def cmd_list(args: argparse.Namespace) -> None:
    """Lists current folder backup mappings."""
    config = load_config()
    print("Global settings:")
    print(f"  Credentials: {config.credentials_path or 'Not Set'}")
    print(f"  Root Folder: {config.root_folder}")
    print("\nConfigured folders:")
    if not config.folders:
        print("  None configured. Add one using 'add' command.")
        return

    for f in config.folders:
        delete_str = " (deletes orphans)" if f.delete_orphaned else ""
        print(f"  [{f.id}] Local: {f.local_path}")
        print(f"        -> Cloud subfolder: {f.cloud_subfolder}{delete_str}")


def cmd_remove(args: argparse.Namespace) -> None:
    """Removes a folder configuration."""
    config = load_config()
    original_len = len(config.folders)
    config.folders = [f for f in config.folders if f.id != args.id]

    if len(config.folders) == original_len:
        print(f"Error: No folder found with ID '{args.id}'.")
        sys.exit(1)

    save_config(config)
    print(f"Removed folder mapping '{args.id}'.")


def cmd_sync(args: argparse.Namespace) -> None:
    """Runs the sync operation."""
    config = load_config()
    if not config.credentials_path:
        # Check if we should fall back to mock storage
        print("Warning: Google Drive credentials not configured.")
        print("Running in OFFLINE MOCK MODE (storing backup under ./mock_gcs/).")

    def progress_callback(event: str, details: dict) -> None:
        if event == "sync_start":
            print("Starting backup synchronization...")
        elif event == "folder_start":
            print(f"\nSyncing: {details['local_path']} -> subfolder: {details['cloud_subfolder']}")
        elif event == "file_upload_start":
            print(f"  [Uploading] {details['file']} ...", end="", flush=True)
        elif event == "file_upload_success":
            print(" Done.")
        elif event == "file_upload_error":
            print(f" Failed: {details['error']}")
        elif event == "file_delete_start":
            print(f"  [Deleting remote orphan] {details['file']} ...", end="", flush=True)
        elif event == "file_delete_success":
            print(" Done.")
        elif event == "file_delete_error":
            print(f" Failed: {details['error']}")
        elif event == "folder_error":
            print(f"  Error syncing folder: {details['error']}")
        elif event == "sync_end":
            print("\nBackup synchronization completed successfully.")

    engine = SyncEngine(config, progress_callback=progress_callback)
    engine.sync_all()


def cmd_gui(args: argparse.Namespace) -> None:
    """Launches the desktop GUI."""
    try:
        from .gui import launch_gui
        launch_gui()
    except ImportError as e:
        print(f"Error launching GUI: {e}")
        print("Please ensure 'customtkinter' is installed in the environment.")
        sys.exit(1)


def main() -> None:
    """Entry point for CLI commands."""
    parser = argparse.ArgumentParser(description="Local Folder Backup Tool to Cloud")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Init command
    parser_init = subparsers.add_parser("init", help="Initialize Google Drive global settings")
    parser_init.add_argument("--credentials", "-c", help="Path to Google Drive OAuth credentials.json")
    parser_init.add_argument("--root", "-r", help="Root folder name on Google Drive")

    # Add command
    parser_add = subparsers.add_parser("add", help="Add folder to backup configuration")
    parser_add.add_argument("local_path", help="Local directory path")
    parser_add.add_argument("subfolder", help="Target cloud subfolder")
    parser_add.add_argument(
        "--delete-orphaned", action="store_true", help="Delete orphaned files on Google Drive"
    )

    # List command
    subparsers.add_parser("list", help="List configured backup folders")

    # Remove command
    parser_remove = subparsers.add_parser("remove", help="Remove configured folder mapping")
    parser_remove.add_argument("id", help="Folder ID to remove")

    # Sync command
    subparsers.add_parser("sync", help="Execute backup sync")

    # GUI command
    subparsers.add_parser("gui", help="Open native desktop configuration window")

    args = parser.parse_args()

    commands = {
        "init": cmd_init,
        "add": cmd_add,
        "list": cmd_list,
        "remove": cmd_remove,
        "sync": cmd_sync,
        "gui": cmd_gui,
    }

    commands[args.command](args)


if __name__ == "__main__":
    main()
