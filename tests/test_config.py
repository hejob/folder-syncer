"""Unit tests for configuration manager."""

import tempfile
from pathlib import Path
from backupertocloud.config import AppConfig, FolderConfig, load_config, save_config


def test_default_config_loading():
    """Verify loading from non-existent file yields default values."""
    with tempfile.TemporaryDirectory() as tmpdir:
        fake_path = Path(tmpdir) / "non_existent_config.json"
        config = load_config(str(fake_path))
        assert isinstance(config, AppConfig)
        assert config.credentials_path is None
        assert config.root_folder == "backups"
        assert len(config.folders) == 0


def test_config_save_and_load():
    """Verify saving configuration to file and loading it back yields identical values."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_path = Path(tmpdir) / "test_config.json"
        config = AppConfig(
            credentials_path="/fake/path/key.json",
            root_folder="my_backups",
            folders=[
                FolderConfig(
                    id="folder-1",
                    local_path="/fake/local/docs",
                    cloud_subfolder="docs",
                    sync_mode="sync",
                    delete_orphaned=True,
                )
            ],
        )

        save_config(config, str(config_path))
        loaded = load_config(str(config_path))

        assert loaded.credentials_path == "/fake/path/key.json"
        assert loaded.root_folder == "my_backups"
        assert len(loaded.folders) == 1
        assert loaded.folders[0].id == "folder-1"
        assert loaded.folders[0].local_path == "/fake/local/docs"
        assert loaded.folders[0].cloud_subfolder == "docs"
        assert loaded.folders[0].delete_orphaned is True
