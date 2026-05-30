# Architectural Design

This document details the system design, key components, and data flow of the `backupertocloud` backup tool.

## Directory Structure

```
backupertocloud/
│
├── backupertocloud/
│   ├── __init__.py      # Package version and metadata
│   ├── __main__.py      # Module execution entry point
│   ├── config.py        # AppConfig & FolderConfig schema & loading
│   ├── storage.py       # Google Drive & Local Mock Storage Client
│   ├── engine.py        # Synchronization differential logic
│   ├── cli.py           # Command line interface router
│   └── gui.py           # CustomTkinter GUI dashboard
│
├── tests/               # Test suites
│   ├── test_config.py
│   └── test_engine.py
│
└── GEMINI.md            # LLM Developer guidelines and constraints
```

## Component Architecture

```mermaid
graph TD
    CLI[cli.py / CLI Entry] --> Config[config.py / AppConfig]
    GUI[gui.py / GUI Dashboard] --> Config
    CLI --> Engine[engine.py / SyncEngine]
    GUI --> Engine
    Engine --> Storage[storage.py / StorageClient]
    Storage --> GDrive[GDriveStorageClient]
    Storage --> Mock[MockStorageClient]
```

### 1. Configuration Management ([config.py](file:///Users/hejob/Documents/Prog/Playground/backupertocloud/backupertocloud/config.py))
- **`FolderConfig`**: Pydantic model for a single local folder backup setting.
  - `id`: Unique identifier
  - `local_path`: Local folder absolute path
  - `cloud_subfolder`: Name of Google Drive subfolder mapping
  - `sync_mode`: Mode (`sync` or other future modes)
  - `delete_orphaned`: Delete files in remote directory if they don't exist locally.
- **`AppConfig`**: Holds app-wide settings and lists `FolderConfig` entries.
  - `credentials_path`: Google Drive OAuth `credentials.json` path
  - `root_folder`: Root folder name in Google Drive (default: `"backups"`)
  - `folders`: List of `FolderConfig` settings.
- Handles reading/saving to `~/.backupertocloud/config.json`.

### 2. Storage Abstraction ([storage.py](file:///Users/hejob/Documents/Prog/Playground/backupertocloud/backupertocloud/storage.py))
- **`StorageClient` (Protocol)**: Abstract interface for Google Drive and Offline Mock.
  - `list_objects(prefix: str) -> List[RemoteObject]`
  - `upload_file(local_path: str, remote_path: str)`
  - `delete_object(remote_path: str)`
- **`GDriveStorageClient`**: Production Google Drive client using personal OAuth 2.0. Stores user credentials token in `~/.backupertocloud/token.json`.
  * *Duplicate Prevention*: Because Google Drive identifies files by unique IDs and permits multiple files in the same directory to share the same name, `GDriveStorageClient` automatically deletes legacy duplicate files with the same name during a file upload/update to maintain a clean 1:1 local-to-cloud mapping.
- **`MockStorageClient`**: Simulated offline storage client using a local folder (`./mock_gcs/`).

### 3. OAuth Authentication & Token Management
- **Credentials (`credentials.json`)**: OAuth 2.0 client secrets file. Must be downloaded from the Google Cloud Console (Desktop application type) and configured in the tool.
- **User Token (`token.json`)**: Saved automatically after the first authorization browser flow at `~/.backupertocloud/token.json`. It is used to authenticate future sync sessions headlessly.
- **Security Sandboxing (`drive.file` Scope)**: By using the `drive.file` permission scope, the backup tool can **only** read, edit, and delete files/folders that were **created by this tool**. It is blind to and cannot access any other files on the user's Google Drive. 
- **OAuth State Resetting**: To switch user accounts, change permission scopes, or refresh credentials, simply delete the local token file:
  ```bash
  rm ~/.backupertocloud/token.json
  ```
  On the next run, the browser authentication flow will trigger again.

### 4. Sync Engine ([engine.py](file:///Users/hejob/Documents/Prog/Playground/backupertocloud/backupertocloud/engine.py))
- **`SyncEngine`**: Computes differentials between local directory structure and remote storage metadata.
  - Generates list of local file paths and hashes.
  - Compares them to remote object keys/hashes.
  - Decides which files to upload (new or modified) or delete (orphaned and `delete_orphaned` enabled).

### 5. Interfaces
- **Command Line ([cli.py](file:///Users/hejob/Documents/Prog/Playground/backupertocloud/backupertocloud/cli.py))**: Clean routing commands (`sync`, `gui`, etc.) using standard argparse.
- **Desktop Application ([gui.py](file:///Users/hejob/Documents/Prog/Playground/backupertocloud/backupertocloud/gui.py))**: Clean UI built on CustomTkinter. Divided into views:
  - `DashboardView`
  - `FoldersView`
  - `SettingsView`
