"""Unit tests for the backup sync engine."""

import tempfile
from pathlib import Path
from backupertocloud.config import AppConfig, FolderConfig
from backupertocloud.engine import SyncEngine, compute_file_md5
from backupertocloud.storage import MockStorageClient


def test_sync_engine_uploads_new_files():
    """Verify the sync engine correctly uploads new local files to remote mock storage."""
    with tempfile.TemporaryDirectory() as local_dir_str, tempfile.TemporaryDirectory() as mock_gcs_str:
        local_dir = Path(local_dir_str)
        mock_gcs = Path(mock_gcs_str)

        # Create local file
        file1 = local_dir / "test.txt"
        file1.write_text("hello world", encoding="utf-8")
        local_md5 = compute_file_md5(file1)

        # Create config mapping local_dir to subfolder 'documents'
        folder_cfg = FolderConfig(
            id="f-1",
            local_path=str(local_dir),
            cloud_subfolder="documents",
            delete_orphaned=False,
        )
        config = AppConfig(
            credentials_path=None,
            root_folder="backups",
            folders=[folder_cfg],
        )

        mock_client = MockStorageClient(mock_root=str(mock_gcs))
        engine = SyncEngine(config, client=mock_client)

        # Run sync
        engine.sync_folder(folder_cfg)

        # Verify GCS mock has the file uploaded under backups/documents/test.txt
        remote_objects = mock_client.list_objects("backups/documents")
        assert len(remote_objects) == 1
        assert remote_objects[0].name == "backups/documents/test.txt"
        assert remote_objects[0].md5_hex == local_md5
        assert remote_objects[0].size == file1.stat().st_size


def test_sync_engine_deletes_orphaned_files():
    """Verify that sync engine deletes remote orphaned files when delete_orphaned is True."""
    with tempfile.TemporaryDirectory() as local_dir_str, tempfile.TemporaryDirectory() as mock_gcs_str:
        local_dir = Path(local_dir_str)
        mock_gcs = Path(mock_gcs_str)

        folder_cfg = FolderConfig(
            id="f-1",
            local_path=str(local_dir),
            cloud_subfolder="documents",
            delete_orphaned=True,  # Enable deleting orphans
        )
        config = AppConfig(
            credentials_path=None,
            root_folder="backups",
            folders=[folder_cfg],
        )

        mock_client = MockStorageClient(mock_root=str(mock_gcs))

        # Pretend there is an orphaned remote file already in remote subfolder
        # GCS path: root_folder / subfolder / path -> backups/documents/orphan.txt
        orphan_dest = mock_gcs / "backups" / "documents" / "orphan.txt"
        orphan_dest.parent.mkdir(parents=True, exist_ok=True)
        orphan_dest.write_text("orphaned content", encoding="utf-8")

        # Execute sync (local directory is empty, so orphan.txt should be deleted)
        engine = SyncEngine(config, client=mock_client)
        engine.sync_folder(folder_cfg)

        # Verify remote objects are empty
        remote_objects = mock_client.list_objects("backups/documents")
        assert len(remote_objects) == 0


def test_sync_engine_keeps_orphaned_files_when_disabled():
    """Verify that sync engine keeps remote orphaned files when delete_orphaned is False."""
    with tempfile.TemporaryDirectory() as local_dir_str, tempfile.TemporaryDirectory() as mock_gcs_str:
        local_dir = Path(local_dir_str)
        mock_gcs = Path(mock_gcs_str)

        folder_cfg = FolderConfig(
            id="f-1",
            local_path=str(local_dir),
            cloud_subfolder="documents",
            delete_orphaned=False,  # Keep orphans
        )
        config = AppConfig(
            credentials_path=None,
            root_folder="backups",
            folders=[folder_cfg],
        )

        mock_client = MockStorageClient(mock_root=str(mock_gcs))

        orphan_dest = mock_gcs / "backups" / "documents" / "orphan.txt"
        orphan_dest.parent.mkdir(parents=True, exist_ok=True)
        orphan_dest.write_text("orphaned content", encoding="utf-8")

        engine = SyncEngine(config, client=mock_client)
        engine.sync_folder(folder_cfg)

        # Verify remote objects still contain orphan.txt
        remote_objects = mock_client.list_objects("backups/documents")
        assert len(remote_objects) == 1
        assert remote_objects[0].name == "backups/documents/orphan.txt"
