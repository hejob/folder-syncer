"""Configuration manager for the backup tool.

Handles loading, validating, and saving the application and folder
configurations using Pydantic and standard JSON storage.
"""

import json
import os
from pathlib import Path
from typing import List, Optional
from pydantic import BaseModel, Field


class FolderConfig(BaseModel):
    """Configuration for a single folder mapping."""

    id: str = Field(description="Unique identifier for the folder mapping")
    local_path: str = Field(description="Absolute local directory path")
    cloud_subfolder: str = Field(description="GCS subfolder under the root folder")
    sync_mode: str = Field(default="sync", description="Backup sync mode")
    delete_orphaned: bool = Field(
        default=False, description="Whether to delete orphaned remote files"
    )


class AppConfig(BaseModel):
    """Application-wide configuration."""

    credentials_path: Optional[str] = Field(
        default=None, description="Path to Google Drive OAuth credentials.json"
    )
    root_folder: str = Field(
        default="backups", description="Root folder name in Google Drive"
    )
    folders: List[FolderConfig] = Field(
        default_factory=list, description="Configured local folders to sync"
    )


def get_default_config_path() -> Path:
    """Returns the default configuration file path.

    Creates the parent directory if it does not exist.

    Returns:
        Path: The Path object pointing to ~/.backupertocloud/config.json
    """
    config_dir = Path.home() / ".backupertocloud"
    config_dir.mkdir(parents=True, exist_ok=True)
    return config_dir / "config.json"


def load_config(config_path: Optional[str] = None) -> AppConfig:
    """Loads configuration from file.

    Args:
        config_path: Path to config file, default is ~/.backupertocloud/config.json

    Returns:
        AppConfig: Loaded or default AppConfig instance.
    """
    path = Path(config_path) if config_path else get_default_config_path()
    if not path.exists():
        return AppConfig()

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return AppConfig.model_validate(data)
    except (json.JSONDecodeError, KeyError, ValueError) as e:
        # Return default config if corrupt or invalid
        print(f"Warning: Failed to load config from {path}: {e}. Using empty defaults.")
        return AppConfig()


def save_config(config: AppConfig, config_path: Optional[str] = None) -> None:
    """Saves configuration to file.

    Args:
        config: The AppConfig instance to save.
        config_path: Path to config file, default is ~/.backupertocloud/config.json
    """
    path = Path(config_path) if config_path else get_default_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(config.model_dump_json(indent=2))
    except OSError as e:
        print(f"Error saving config to {path}: {e}")
        raise
