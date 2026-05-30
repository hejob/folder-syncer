"""Native desktop GUI application using CustomTkinter.

Provides a modern dark-mode user interface to manage folders,
edit settings, and view real-time sync progress logs.
"""

import sys
import threading
from pathlib import Path
from typing import Dict, List, Optional
import customtkinter as ctk
from tkinter import filedialog, messagebox
from .config import AppConfig, FolderConfig, load_config, save_config
from .engine import SyncEngine

# Configure appearance
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")  # Sleek dark blue theme


class BackupApp(ctk.CTk):
    """Main window class for the backup application."""

    def __init__(self):
        super().__init__()

        self.title("BackupToCloud - Desktop Console")
        self.geometry("900x600")
        self.minsize(800, 500)

        # Load initial configuration
        self.config = load_config()

        # Layout configuration (grid: 1 row, 2 columns)
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        # Build Sidebar
        self.sidebar_frame = ctk.CTkFrame(self, width=200, corner_radius=0)
        self.sidebar_frame.grid(row=0, column=0, sticky="nsew")
        self.sidebar_frame.grid_rowconfigure(4, weight=1)

        self.logo_label = ctk.CTkLabel(
            self.sidebar_frame,
            text="BackupToCloud",
            font=ctk.CTkFont(size=20, weight="bold"),
        )
        self.logo_label.grid(row=0, column=0, padx=20, pady=20)

        # Sidebar buttons
        self.btn_dashboard = ctk.CTkButton(
            self.sidebar_frame,
            text="Dashboard",
            fg_color="transparent",
            text_color=("gray10", "gray90"),
            hover_color=("gray70", "gray30"),
            anchor="w",
            command=self.show_dashboard,
        )
        self.btn_dashboard.grid(row=1, column=0, padx=20, pady=10, sticky="ew")

        self.btn_folders = ctk.CTkButton(
            self.sidebar_frame,
            text="Folders",
            fg_color="transparent",
            text_color=("gray10", "gray90"),
            hover_color=("gray70", "gray30"),
            anchor="w",
            command=self.show_folders,
        )
        self.btn_folders.grid(row=2, column=0, padx=20, pady=10, sticky="ew")

        self.btn_settings = ctk.CTkButton(
            self.sidebar_frame,
            text="Settings",
            fg_color="transparent",
            text_color=("gray10", "gray90"),
            hover_color=("gray70", "gray30"),
            anchor="w",
            command=self.show_settings,
        )
        self.btn_settings.grid(row=3, column=0, padx=20, pady=10, sticky="ew")

        # Container for main views
        self.main_container = ctk.CTkFrame(self, fg_color="transparent")
        self.main_container.grid(row=0, column=1, padx=20, pady=20, sticky="nsew")
        self.main_container.grid_rowconfigure(0, weight=1)
        self.main_container.grid_columnconfigure(0, weight=1)

        # Active view instance
        self.current_frame: Optional[ctk.CTkFrame] = None

        # Display dashboard on launch
        self.show_dashboard()

    def set_active_sidebar_button(self, active_btn: ctk.CTkButton):
        """Highlights the active sidebar navigation button."""
        for btn in [self.btn_dashboard, self.btn_folders, self.btn_settings]:
            if btn == active_btn:
                btn.configure(fg_color=["#3b82f6", "#2563eb"], text_color="white")
            else:
                btn.configure(fg_color="transparent", text_color=("gray10", "gray90"))

    def switch_view(self, frame_class, active_btn: ctk.CTkButton):
        """Replaces the main container content with a new frame."""
        if self.current_frame:
            self.current_frame.destroy()
        self.current_frame = frame_class(self.main_container, self)
        self.current_frame.grid(row=0, column=0, sticky="nsew")
        self.set_active_sidebar_button(active_btn)

    def show_dashboard(self):
        """Switches to the Dashboard view."""
        self.switch_view(DashboardView, self.btn_dashboard)

    def show_folders(self):
        """Switches to the Folders view."""
        self.switch_view(FoldersView, self.btn_folders)

    def show_settings(self):
        """Switches to the Settings view."""
        self.switch_view(SettingsView, self.btn_settings)


class DashboardView(ctk.CTkFrame):
    """View showing backup summary status and real-time sync console."""

    def __init__(self, parent, controller: BackupApp):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # Header
        title = ctk.CTkLabel(
            self, text="Dashboard", font=ctk.CTkFont(size=24, weight="bold")
        )
        title.grid(row=0, column=0, sticky="w", pady=(0, 20))

        # Status Summary Widget
        summary_frame = ctk.CTkFrame(self)
        summary_frame.grid(row=1, column=0, sticky="ew", pady=(0, 20), padx=2)
        summary_frame.grid_columnconfigure((0, 1, 2), weight=1)

        folders_count = len(controller.config.folders)
        root_dir = controller.config.root_folder

        self.add_stat(summary_frame, "Mapped Folders", str(folders_count), 0)
        self.add_stat(summary_frame, "Google Drive Root Folder", root_dir, 1)

        # Main sync action and log output
        sync_section = ctk.CTkFrame(self)
        sync_section.grid(row=2, column=0, sticky="nsew", padx=2)
        sync_section.grid_columnconfigure(0, weight=1)
        sync_section.grid_rowconfigure(1, weight=1)

        self.btn_sync_all = ctk.CTkButton(
            sync_section,
            text="Sync All Folders Now",
            font=ctk.CTkFont(size=15, weight="bold"),
            height=40,
            command=self.trigger_sync,
        )
        self.btn_sync_all.grid(row=0, column=0, padx=20, pady=20, sticky="ew")

        self.console = ctk.CTkTextbox(
            sync_section, font=ctk.CTkFont(family="Courier", size=12)
        )
        self.console.grid(row=1, column=0, padx=20, pady=(0, 20), sticky="nsew")
        self.console.insert("0.0", "Console ready. Click 'Sync All Folders' to start.\n")
        self.console.configure(state="disabled")

    def add_stat(self, parent, label: str, val: str, col: int):
        card = ctk.CTkFrame(parent, fg_color=("gray90", "gray20"), height=80)
        card.grid(row=0, column=col, padx=10, pady=10, sticky="ew")
        card.grid_columnconfigure(0, weight=1)

        l_lbl = ctk.CTkLabel(card, text=label, font=ctk.CTkFont(size=12, weight="normal"))
        l_lbl.grid(row=0, column=0, pady=(10, 2))
        v_lbl = ctk.CTkLabel(card, text=val, font=ctk.CTkFont(size=16, weight="bold"))
        v_lbl.grid(row=1, column=0, pady=(0, 10))

    def log(self, text: str):
        """Append text to the console log in a thread-safe way."""
        self.controller.after(0, lambda: self._unsafe_log(text))

    def _unsafe_log(self, text: str):
        self.console.configure(state="normal")
        self.console.insert("end", text + "\n")
        self.console.see("end")
        self.console.configure(state="disabled")

    def trigger_sync(self):
        """Starts sync in a background thread to prevent UI freezing."""
        self.btn_sync_all.configure(state="disabled")
        self.log("\n>>> Initializing Backup Sync Thread...")
        threading.Thread(target=self._run_sync_thread, daemon=True).start()

    def _run_sync_thread(self):
        def engine_callback(event: str, details: Dict):
            if event == "sync_start":
                self.log("Sync started.")
            elif event == "folder_start":
                self.log(f"\n[Folder] Syncing local: {details['local_path']}")
                self.log(f"         to remote subfolder: {details['cloud_subfolder']}")
            elif event == "file_upload_start":
                self.log(f"  [Upload] {details['file']} ...")
            elif event == "file_upload_success":
                self.log(f"  [Success] Uploaded {details['file']}")
            elif event == "file_upload_error":
                self.log(f"  [Error] Failed uploading {details['file']}: {details['error']}")
            elif event == "file_delete_start":
                self.log(f"  [Clean] Deleting remote orphan: {details['file']} ...")
            elif event == "file_delete_success":
                self.log(f"  [Success] Deleted remote orphan: {details['file']}")
            elif event == "file_delete_error":
                self.log(f"  [Error] Failed deleting remote orphan {details['file']}: {details['error']}")
            elif event == "folder_error":
                self.log(f"[Folder Error] {details['error']}")
            elif event == "sync_end":
                self.log("\n>>> Sync complete.")

        try:
            if not self.controller.config.credentials_path:
                self.log("Warning: Google Drive credentials not configured.")
                self.log("Running in OFFLINE MOCK MODE (storing backup under ./mock_gcs/).")

            engine = SyncEngine(self.controller.config, progress_callback=engine_callback)
            engine.sync_all()
        except Exception as e:
            self.log(f"Critical Sync Error: {e}")
        finally:
            self.controller.after(0, lambda: self.btn_sync_all.configure(state="normal"))


class FoldersView(ctk.CTkFrame):
    """View to manage folder mappings."""

    def __init__(self, parent, controller: BackupApp):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # Header with Add Button
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 20))
        header.grid_columnconfigure(0, weight=1)

        title = ctk.CTkLabel(
            header, text="Folder Mappings", font=ctk.CTkFont(size=24, weight="bold")
        )
        title.grid(row=0, column=0, sticky="w")

        btn_add = ctk.CTkButton(
            header, text="+ Add Mapping", width=120, command=self.add_mapping
        )
        btn_add.grid(row=0, column=1, sticky="e")

        # Scrollable list container
        self.scroll_frame = ctk.CTkScrollableFrame(self)
        self.scroll_frame.grid(row=2, column=0, sticky="nsew", padx=2)
        self.scroll_frame.grid_columnconfigure(0, weight=1)

        self.refresh_list()

    def refresh_list(self):
        """Clears and re-populates the scrollable list of folders."""
        for widget in self.scroll_frame.winfo_children():
            widget.destroy()

        folders = self.controller.config.folders
        if not folders:
            lbl = ctk.CTkLabel(
                self.scroll_frame,
                text="No folders mapped. Click '+ Add Mapping' to configure one.",
                text_color="gray",
            )
            lbl.grid(row=0, column=0, pady=40)
            return

        for idx, folder in enumerate(folders):
            row_frame = ctk.CTkFrame(self.scroll_frame)
            row_frame.grid(row=idx, column=0, sticky="ew", pady=5, padx=5)
            row_frame.grid_columnconfigure(0, weight=1)

            # Details
            info_text = f"Local: {folder.local_path}\nCloud Subfolder: {folder.cloud_subfolder}"
            info_lbl = ctk.CTkLabel(row_frame, text=info_text, justify="left", anchor="w")
            info_lbl.grid(row=0, column=0, padx=15, pady=10, sticky="w")

            # Remove button
            btn_remove = ctk.CTkButton(
                row_frame,
                text="Remove",
                fg_color="#ef4444",
                hover_color="#dc2626",
                width=80,
                command=lambda f_id=folder.id: self.remove_mapping(f_id),
            )
            btn_remove.grid(row=0, column=1, padx=15, pady=10, sticky="e")

    def add_mapping(self):
        """Prompt user for local folder path and GCS subfolder mapping."""
        local_dir = filedialog.askdirectory(title="Select Folder to Backup")
        if not local_dir:
            return

        # Prompt for target subfolder in GCS
        dialog = ctk.CTkInputDialog(
            text="Enter target cloud subfolder name:", title="Subfolder Name"
        )
        subfolder = dialog.get_input()
        if not subfolder:
            return

        import uuid
        folder_id = str(uuid.uuid4())[:8]
        new_folder = FolderConfig(
            id=folder_id,
            local_path=local_dir,
            cloud_subfolder=subfolder.strip(),
        )

        self.controller.config.folders.append(new_folder)
        save_config(self.controller.config)
        self.refresh_list()
        messagebox.showinfo("Success", f"Added mapping for '{Path(local_dir).name}' successfully.")

    def remove_mapping(self, folder_id: str):
        """Remove configuration mapping and save."""
        if not messagebox.askyesno("Confirm", "Are you sure you want to remove this mapping?"):
            return
        self.controller.config.folders = [
            f for f in self.controller.config.folders if f.id != folder_id
        ]
        save_config(self.controller.config)
        self.refresh_list()


class SettingsView(ctk.CTkFrame):
    """View to edit global credentials and bucket parameters."""

    def __init__(self, parent, controller: BackupApp):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller

        self.grid_columnconfigure(0, weight=1)

        # Header
        title = ctk.CTkLabel(
            self, text="Global Settings", font=ctk.CTkFont(size=24, weight="bold")
        )
        title.grid(row=0, column=0, sticky="w", pady=(0, 20))

        # Settings Form Frame
        form = ctk.CTkFrame(self)
        form.grid(row=1, column=0, sticky="ew", padx=2, pady=2)
        form.grid_columnconfigure(1, weight=1)

        # Credentials Path
        lbl_creds = ctk.CTkLabel(form, text="Google Drive Credentials JSON Path:")
        lbl_creds.grid(row=0, column=0, padx=20, pady=(20, 5), sticky="w")

        creds_sub_frame = ctk.CTkFrame(form, fg_color="transparent")
        creds_sub_frame.grid(row=1, column=0, columnspan=2, padx=20, pady=(0, 15), sticky="ew")
        creds_sub_frame.grid_columnconfigure(0, weight=1)

        self.entry_creds = ctk.CTkEntry(creds_sub_frame)
        self.entry_creds.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        if controller.config.credentials_path:
            self.entry_creds.insert(0, controller.config.credentials_path)

        btn_browse = ctk.CTkButton(
            creds_sub_frame, text="Browse...", width=80, command=self.browse_creds
        )
        btn_browse.grid(row=0, column=1, sticky="e")

        # Root Folder
        lbl_root = ctk.CTkLabel(form, text="Google Drive Root Folder (e.g. 'backups'):")
        lbl_root.grid(row=2, column=0, padx=20, pady=(0, 5), sticky="w")
        self.entry_root = ctk.CTkEntry(form)
        self.entry_root.grid(row=3, column=0, columnspan=2, padx=20, pady=(0, 20), sticky="ew")
        self.entry_root.insert(0, controller.config.root_folder)

        # Save Button
        btn_save = ctk.CTkButton(
            self,
            text="Save Settings",
            font=ctk.CTkFont(size=14, weight="bold"),
            height=36,
            command=self.save,
        )
        btn_save.grid(row=2, column=0, pady=25, sticky="ew")

    def browse_creds(self):
        filename = filedialog.askopenfilename(
            title="Select OAuth Credentials JSON Key",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if filename:
            self.entry_creds.delete(0, "end")
            self.entry_creds.insert(0, filename)

    def save(self):
        creds = self.entry_creds.get().strip()
        root = self.entry_root.get().strip()

        # Update controller config
        self.controller.config.credentials_path = creds if creds else None
        self.controller.config.root_folder = root if root else "backups"

        save_config(self.controller.config)
        messagebox.showinfo("Success", "Settings saved successfully.")


def launch_gui():
    """Starts the CTk backup application window."""
    app = BackupApp()
    app.mainloop()
