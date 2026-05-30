# Future Implementation Roadmap

This document outlines implementation plans for future features mentioned in `docs/PROMPT-INIT.md`.

---

## 1. Backup Version Control Mode (Multi-Version Folders)

### Objective
Provide options to retain multiple version folders in Google Drive instead of a simple 1:1 overwrite/sync.

### Configuration Additions (`FolderConfig` changes)
- Add `version_control_enabled: bool = False`
- Add `max_versions: int = 5` (number of version subfolders to retain)
- Add `retention_days: int = 30` (automatically purge folders older than this)

### Engine Logic (`SyncEngine` updates)
1. When backup runs with version control enabled, create a timestamped folder: `root_folder/cloud_subfolder/YYYY-MM-DD_hh-mm-ss/`.
2. Sync all local files to this timestamped subfolder on Google Drive.
3. Query all subfolder names under `root_folder/cloud_subfolder/`.
4. Parse timestamps, sort them, and delete any folders exceeding `max_versions` or older than `retention_days`.

---

## 2. Cron Service for Automated Backups

### Objective
Support recurring background backup operations across macOS and Windows.

### System-level Integration
- **macOS**: Register a user-level `launchd` plist file under `~/Library/LaunchAgents/com.backupertocloud.plist`.
- **Windows**: Use PowerShell to register a task in the **Task Scheduler**.

### CLI Additions
- `python -m backupertocloud schedule --interval <hours>`: Installs the appropriate agent/scheduled task.
- `python -m backupertocloud unschedule`: Removes the scheduled tasks/agents.

---

## 3. Cloud Side Folder Status Explorer

### Objective
Allow the user to view status, size, and version list of backups on Google Drive.

### Feature Flow
1. Fetch object metadata prefix using `StorageClient.list_objects`.
2. Group files by version prefix or subfolder.
3. Compute total size, file count, and last-modified time.
4. Render this information in a list view in `cli.py` or a dedicated tab in `gui.py`.

---

## 4. Multi-Storage Providers Support (GCS, AWS S3)

### Objective
Extend the `StorageClient` protocol implementation to support multiple cloud storage providers in addition to Google Drive and Local Mock Storage.

### Design Plan
- Introduce a new configuration field: `storage_type: str = "google_drive"` (can be `"google_drive"`, `"gcs"`, `"s3"`, `"local_mock"`).
- Add GCS-specific configurations (`bucket_name`, GCP service account path) or AWS-specific credentials as optional, provider-specific configuration blocks.
- Update `get_storage_client` to factory-instantiate the correct provider client according to the configured `storage_type`.
