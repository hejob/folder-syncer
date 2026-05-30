"""Sync engine executing the actual backup.

Calculates diffs between local directories and cloud storage paths,
performing uploads and deletions as configured.
"""

import hashlib
import os
from pathlib import Path
from typing import Callable, Dict, Optional
from .config import AppConfig, FolderConfig
from .storage import get_storage_client, StorageClient


def compute_file_md5(path: Path) -> str:
    """Computes the MD5 hex digest of a local file.

    Args:
        path: Path to the local file.

    Returns:
        str: MD5 hex string.
    """
    hash_md5 = hashlib.md5()
    try:
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()
    except OSError as e:
        print(f"Error reading file for MD5 computation {path}: {e}")
        raise


class SyncEngine:
    """Engine executing the synchronization operations."""

    def __init__(
        self,
        config: AppConfig,
        progress_callback: Optional[Callable[[str, Dict], None]] = None,
        client: Optional[StorageClient] = None,
    ):
        """Initializes the sync engine.

        Args:
            config: The active AppConfig.
            progress_callback: Optional function called on sync events.
            client: Optional pre-initialized storage client (useful for mocks/tests).
        """
        self.config = config
        self.progress_callback = progress_callback
        self.client = client or get_storage_client(
            config.credentials_path, config.root_folder
        )

    def _log(self, status: str, details: Dict) -> None:
        if self.progress_callback:
            self.progress_callback(status, details)

        # Append operation events to local operations.log
        from datetime import datetime
        log_dir = Path.home() / ".backupertocloud"
        log_dir.mkdir(parents=True, exist_ok=True)
        log_file_path = log_dir / "operations.log"
        
        timestamp = datetime.now().isoformat()
        log_msg = f"[{timestamp}] Status: {status} | Details: {details}\n"
        try:
            with open(log_file_path, "a", encoding="utf-8") as f:
                f.write(log_msg)
        except OSError as e:
            # Silently print warning to prevent crashing the sync run
            print(f"Warning: Failed to write to operation log file: {e}")

    def sync_all(self) -> None:
        """Syncs all configured folders."""
        self._log("sync_start", {"total_folders": len(self.config.folders)})
        for folder_cfg in self.config.folders:
            try:
                self.sync_folder(folder_cfg)
            except Exception as e:
                self._log(
                    "folder_error",
                    {"folder_id": folder_cfg.id, "error": str(e)},
                )
        self._log("sync_end", {})

    def sync_folder(self, folder_cfg: FolderConfig) -> None:
        """Syncs a single folder configuration to remote storage.

        Args:
            folder_cfg: The FolderConfig mapping to sync.
        """
        local_dir = Path(folder_cfg.local_path)
        if not local_dir.exists() or not local_dir.is_dir():
            raise FileNotFoundError(
                f"Local directory does not exist: {folder_cfg.local_path}"
            )

        self._log(
            "folder_start",
            {
                "folder_id": folder_cfg.id,
                "local_path": str(local_dir),
                "cloud_subfolder": folder_cfg.cloud_subfolder,
            },
        )

        # Build remote prefix e.g., backups/subfolder/
        remote_prefix = (
            f"{self.config.root_folder}/{folder_cfg.cloud_subfolder}".strip("/")
        )
        if remote_prefix:
            remote_prefix += "/"

        # 1. Fetch remote files info
        remote_files = {}
        try:
            objects = self.client.list_objects(prefix=remote_prefix)
            for obj in objects:
                # Store relative path key: e.g. "subfolder/file.txt"
                # Strip root_folder/ to align keys
                rel_remote_name = obj.name
                if self.config.root_folder and rel_remote_name.startswith(
                    self.config.root_folder + "/"
                ):
                    rel_remote_name = rel_remote_name[
                        len(self.config.root_folder) + 1 :
                    ]
                remote_files[rel_remote_name] = obj
        except Exception as e:
            raise RuntimeError(f"Failed to query remote storage: {e}") from e

        # 2. Walk local files and upload new/modified ones
        local_relative_files = set()
        for root, _, files in os.walk(local_dir):
            for file in files:
                local_file_path = Path(root) / file
                # Get path relative to the folder_cfg local_path parent,
                # so the root of the upload matches folder_cfg.cloud_subfolder
                rel_path = local_file_path.relative_to(local_dir)
                cloud_dest_path = f"{remote_prefix}{rel_path}"
                rel_key_name = f"{folder_cfg.cloud_subfolder}/{rel_path}".strip("/")

                local_relative_files.add(rel_key_name)

                # Compute local MD5
                local_md5 = compute_file_md5(local_file_path)

                # Check if it exists and matches
                remote_obj = remote_files.get(rel_key_name)
                if not remote_obj or remote_obj.md5_hex != local_md5:
                    self._log(
                        "file_upload_start",
                        {"file": str(rel_path), "path": str(local_file_path)},
                    )
                    try:
                        self.client.upload_file(
                            str(local_file_path), cloud_dest_path
                        )
                        self._log("file_upload_success", {"file": str(rel_path)})
                    except Exception as e:
                        self._log(
                            "file_upload_error",
                            {"file": str(rel_path), "error": str(e)},
                        )

        # 3. Clean up orphaned remote files if delete_orphaned is True
        if folder_cfg.delete_orphaned:
            for rel_key, remote_obj in remote_files.items():
                # Verify the remote object is actually in this subfolder
                if not rel_key.startswith(folder_cfg.cloud_subfolder):
                    continue

                if rel_key not in local_relative_files:
                    self._log("file_delete_start", {"file": remote_obj.name})
                    try:
                        self.client.delete_object(remote_obj.name)
                        self._log("file_delete_success", {"file": remote_obj.name})
                    except Exception as e:
                        self._log(
                            "file_delete_error",
                            {"file": remote_obj.name, "error": str(e)},
                        )

        self._log("folder_end", {"folder_id": folder_cfg.id})
