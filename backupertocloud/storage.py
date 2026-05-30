"""Storage client wrappers for Google Drive and Mock Storage.

Provides a unified interface to list, upload, and delete objects
on Google Drive or in a local mock directory.
"""

import base64
import hashlib
import os
import shutil
from pathlib import Path
from typing import List, Protocol, Optional
from pydantic import BaseModel


class RemoteObject(BaseModel):
    """Metadata representing an object in storage."""

    name: str
    md5_hex: str
    size: int


class StorageClient(Protocol):
    """Protocol defining the interface for storage operations."""

    def list_objects(self, prefix: str) -> List[RemoteObject]:
        """Lists objects under a specific prefix."""
        ...

    def upload_file(self, local_path: str, remote_path: str) -> None:
        """Uploads a local file to the remote path."""
        ...

    def delete_object(self, remote_path: str) -> None:
        """Deletes a remote object."""
        ...


class GDriveStorageClient:
    """Storage client implementing Google Drive operations."""

    def __init__(self, credentials_path: str, root_folder_name: str = "backups"):
        """Initializes the GDrive client.

        Args:
            credentials_path: Path to the OAuth client secrets JSON file.
            root_folder_name: Root folder name in Google Drive.
        """
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from google.auth.transport.requests import Request
        from googleapiclient.discovery import build

        self.root_folder_name = root_folder_name
        self.creds = None

        config_dir = Path.home() / ".backupertocloud"
        config_dir.mkdir(parents=True, exist_ok=True)
        self.token_path = config_dir / "token.json"

        # Scope allowing creating/modifying/deleting files uploaded by this app
        scopes = ["https://www.googleapis.com/auth/drive.file"]

        if self.token_path.exists():
            self.creds = Credentials.from_authorized_user_file(str(self.token_path), scopes)

        if not self.creds or not self.creds.valid:
            if self.creds and self.creds.expired and self.creds.refresh_token:
                self.creds.refresh(Request())
            else:
                if not os.path.exists(credentials_path):
                    raise FileNotFoundError(f"OAuth credentials file not found: {credentials_path}")
                flow = InstalledAppFlow.from_client_secrets_file(credentials_path, scopes)
                self.creds = flow.run_local_server(port=0)
            
            with open(self.token_path, "w", encoding="utf-8") as token_file:
                token_file.write(self.creds.to_json())

        self.service = build("drive", "v3", credentials=self.creds)
        root_parts = [p for p in root_folder_name.split("/") if p]
        self.root_id = self._resolve_folder_path(root_parts, "root")

    def _resolve_folder_path(self, path_parts: List[str], start_parent_id: str) -> str:
        """Walks the folder path parts recursively and returns the ID of the leaf folder."""
        current_parent_id = start_parent_id
        for part in path_parts:
            if not part:
                continue
            query = (
                f"name = '{part}' and "
                f"'{current_parent_id}' in parents and "
                "mimeType = 'application/vnd.google-apps.folder' and "
                "trashed = false"
            )
            results = self.service.files().list(q=query, fields="files(id)").execute()
            files = results.get("files", [])
            if files:
                current_parent_id = files[0]["id"]
            else:
                body = {
                    "name": part,
                    "mimeType": "application/vnd.google-apps.folder",
                    "parents": [current_parent_id],
                }
                folder = self.service.files().create(body=body, fields="id").execute()
                current_parent_id = folder["id"]
        return current_parent_id

    def _get_or_create_folder_path(self, path_parts: List[str]) -> str:
        """Walks the folder path parts relative to the root folder."""
        return self._resolve_folder_path(path_parts, self.root_id)

    def _list_recursive(self, parent_id: str, prefix_path: str) -> List[RemoteObject]:
        """Helper to recursively list files and map their relative paths."""
        query = f"'{parent_id}' in parents and trashed = false"
        results = (
            self.service.files()
            .list(q=query, fields="files(id, name, mimeType, md5Checksum, size)")
            .execute()
        )
        files = results.get("files", [])

        objects = []
        for f in files:
            name = f"{prefix_path}/{f['name']}".strip("/")
            if f["mimeType"] == "application/vnd.google-apps.folder":
                objects.extend(self._list_recursive(f["id"], name))
            else:
                md5_hex = f.get("md5Checksum", "")
                size = int(f.get("size", 0))
                objects.append(RemoteObject(name=name, md5_hex=md5_hex, size=size))
        return objects

    def list_objects(self, prefix: str) -> List[RemoteObject]:
        """Lists files recursively under a specific prefix path."""
        sub_path = prefix
        if sub_path.startswith(self.root_folder_name):
            sub_path = sub_path[len(self.root_folder_name) :].strip("/")

        parts = [p for p in sub_path.split("/") if p]
        folder_id = self._get_or_create_folder_path(parts)

        prefix_path = self.root_folder_name
        if sub_path:
            prefix_path = f"{prefix_path}/{sub_path}"

        return self._list_recursive(folder_id, prefix_path)

    def upload_file(self, local_path: str, remote_path: str) -> None:
        """Uploads or updates a file in Google Drive under remote_path."""
        from googleapiclient.http import MediaFileUpload

        sub_path = remote_path
        if sub_path.startswith(self.root_folder_name):
            sub_path = sub_path[len(self.root_folder_name) :].strip("/")

        parts = [p for p in sub_path.split("/") if p]
        if not parts:
            return

        filename = parts[-1]
        dir_parts = parts[:-1]

        parent_id = self._get_or_create_folder_path(dir_parts)

        # Check if file exists
        query = (
            f"name = '{filename}' and "
            f"'{parent_id}' in parents and "
            "mimeType != 'application/vnd.google-apps.folder' and "
            "trashed = false"
        )
        results = self.service.files().list(q=query, fields="files(id)").execute()
        files = results.get("files", [])

        media = MediaFileUpload(local_path, resumable=True)

        if files:
            file_id = files[0]["id"]
            self.service.files().update(fileId=file_id, media_body=media).execute()
            # Clean up duplicate files with the same name in this parent directory
            for extra in files[1:]:
                try:
                    self.service.files().delete(fileId=extra["id"]).execute()
                except Exception:
                    pass
        else:
            body = {"name": filename, "parents": [parent_id]}
            self.service.files().create(body=body, media_body=media).execute()

    def delete_object(self, remote_path: str) -> None:
        """Deletes a file on Google Drive corresponding to remote_path."""
        sub_path = remote_path
        if sub_path.startswith(self.root_folder_name):
            sub_path = sub_path[len(self.root_folder_name) :].strip("/")

        parts = [p for p in sub_path.split("/") if p]
        if not parts:
            return

        filename = parts[-1]
        dir_parts = parts[:-1]

        # Use root_id if no dir parts, otherwise walk the folders to get parent_id
        parent_id = self.root_id
        if dir_parts:
            # We check if folder exists, if not, nothing to delete
            current_parent_id = self.root_id
            for part in dir_parts:
                query = (
                    f"name = '{part}' and "
                    f"'{current_parent_id}' in parents and "
                    "mimeType = 'application/vnd.google-apps.folder' and "
                    "trashed = false"
                )
                results = self.service.files().list(q=query, fields="files(id)").execute()
                files = results.get("files", [])
                if not files:
                    return  # Folder path doesn't exist
                current_parent_id = files[0]["id"]
            parent_id = current_parent_id

        # Query file
        query = (
            f"name = '{filename}' and "
            f"'{parent_id}' in parents and "
            "mimeType != 'application/vnd.google-apps.folder' and "
            "trashed = false"
        )
        results = self.service.files().list(q=query, fields="files(id)").execute()
        files = results.get("files", [])
        if files:
            self.service.files().delete(fileId=files[0]["id"]).execute()


class MockStorageClient:
    """Mock storage client that simulates cloud storage locally using a folder."""

    def __init__(self, mock_root: str = "./mock_gcs"):
        """Initializes the Mock client.

        Args:
            mock_root: Local folder simulating the cloud storage.
        """
        self.root = Path(mock_root)
        self.root.mkdir(parents=True, exist_ok=True)

    def _compute_md5_hex(self, path: Path) -> str:
        hash_md5 = hashlib.md5()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()

    def list_objects(self, prefix: str) -> List[RemoteObject]:
        """Lists files recursively under mock_root/prefix."""
        target_dir = self.root / prefix
        if not target_dir.exists():
            return []

        objects = []
        for file_path in target_dir.rglob("*"):
            if file_path.is_file():
                rel_path = file_path.relative_to(self.root)
                md5_hex = self._compute_md5_hex(file_path)
                objects.append(
                    RemoteObject(
                        name=str(rel_path),
                        md5_hex=md5_hex,
                        size=file_path.stat().st_size,
                    )
                )
        return objects

    def upload_file(self, local_path: str, remote_path: str) -> None:
        """Copies a local file to the mock root under remote_path."""
        dest_path = self.root / remote_path
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(local_path, dest_path)

    def delete_object(self, remote_path: str) -> None:
        """Deletes a file under the mock root."""
        file_path = self.root / remote_path
        if file_path.exists() and file_path.is_file():
            file_path.unlink()


def get_storage_client(
    credentials_path: Optional[str], root_folder: str = "backups"
) -> StorageClient:
    """Returns a storage client. Falls back to mock if credentials are missing.

    Args:
        credentials_path: Path to OAuth credentials file.
        root_folder: Root folder name in Google Drive.

    Returns:
        StorageClient: A GDrive client if credentials exist, otherwise Mock client.
    """
    if credentials_path and os.path.exists(credentials_path):
        return GDriveStorageClient(credentials_path, root_folder)
    else:
        return MockStorageClient()
