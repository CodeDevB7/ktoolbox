"""Native KDE Plasma 6 (Qt 6 / Breeze) GUI window (Tasks 4.1-4.3).

Uses lazy PyQt6 imports and zero hardcoded color stylesheets so KDE Breeze
Light and Dark themes apply natively via QPalette and QIcon.fromTheme.
"""

from __future__ import annotations

import asyncio
import importlib.resources
from collections.abc import Callable
from pathlib import Path
from typing import Any

from kubukit.core.config import KubuKitConfig
from kubukit.core.events import CancellationToken, ProgressEvent
from kubukit.core.updater import (
    GITHUB_ISSUES_URL,
    GITHUB_RELEASES_PAGE_URL,
    GITHUB_REPO_URL,
    lts_version_for_major,
    parse_semver,
)
from kubukit.interfaces.cli.commands import format_bytes
from kubukit.interfaces.gui.controller import (
    SIDEBAR_PAGES,
    SOURCE_BADGES,
    GuiController,
)
from kubukit.modules.gaming import STEAM_NVIDIA_LAUNCH_OPTION


def load_app_icon() -> Any:
    """Load the custom KubuKit SVG icon (theme override first, bundled SVG fallback)."""
    from PyQt6.QtGui import QIcon  # type: ignore[import-not-found]

    themed = QIcon.fromTheme("org.kubukit.app")
    if not themed.isNull():
        return themed
    try:
        icon_resource = importlib.resources.files("kubukit.data").joinpath("org.kubukit.app.svg")
        with importlib.resources.as_file(icon_resource) as icon_path:
            if icon_path.is_file():
                bundled = QIcon(str(icon_path))
                if not bundled.isNull():
                    return bundled
    except (FileNotFoundError, ModuleNotFoundError, OSError):
        pass
    return QIcon.fromTheme("utilities-system-monitor")


def create_main_window(controller: GuiController) -> Any:
    """Build and return the KubuKit Qt 6 main window (inherits KDE Breeze theme)."""
    from PyQt6.QtCore import Qt, QThread, QTimer, pyqtSignal  # type: ignore[import-not-found]
    from PyQt6.QtGui import QIcon  # type: ignore[import-not-found]
    from PyQt6.QtWidgets import (  # type: ignore[import-not-found]
        QAbstractItemView,
        QApplication,
        QCheckBox,
        QComboBox,
        QDialog,
        QDialogButtonBox,
        QFileDialog,
        QFormLayout,
        QFrame,
        QGroupBox,
        QHBoxLayout,
        QHeaderView,
        QLabel,
        QLineEdit,
        QListWidget,
        QListWidgetItem,
        QMainWindow,
        QMessageBox,
        QPlainTextEdit,
        QProgressBar,
        QPushButton,
        QScrollArea,
        QSizePolicy,
        QStackedWidget,
        QTableWidget,
        QTableWidgetItem,
        QTabWidget,
        QVBoxLayout,
        QWidget,
    )

    def _make_info_label(text: str) -> QLabel:
        """Create a word-wrapped selectable label that never collapses vertically in QScrollArea."""
        label = QLabel(text)
        label.setWordWrap(True)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        return label

    def _set_multiline_text(label: QLabel, text: str) -> None:
        """Update a wrapped label and refresh parent QGroupBox / QScrollArea layout geometry."""
        label.setText(text)
        label.updateGeometry()
        parent = label.parentWidget()
        while parent is not None:
            parent.updateGeometry()
            layout = parent.layout()
            if layout is not None:
                layout.invalidate()
                layout.activate()
            if isinstance(parent, QScrollArea):
                break
            parent = parent.parentWidget()

    def _wrap_scroll(page: QWidget) -> QScrollArea:
        """Wrap a content page in a frameless QScrollArea so content never clips on small screens."""
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(page)
        return scroll

    class AsyncJobWorker(QThread):
        """Runs a single async Core coroutine without blocking the Qt event loop."""

        progress_received = pyqtSignal(object)

        def __init__(
            self,
            coro_factory: Callable[[CancellationToken, Any], Any],
            parent: QWidget | None = None,
        ) -> None:
            super().__init__(parent)
            self._coro_factory = coro_factory
            self.token = CancellationToken()
            self.result_value: Any = None
            self.error_message: str | None = None
            self.was_cancelled: bool = False

        def cancel(self) -> None:
            self.token.cancel()

        def run(self) -> None:
            def _emit(event: ProgressEvent) -> None:
                self.progress_received.emit(event)

            try:
                self.result_value = asyncio.run(self._coro_factory(self.token, _emit))
            except asyncio.CancelledError:
                self.was_cancelled = True
                self.error_message = "Operation cancelled by user."
            except Exception as exc:  # noqa: BLE001 — display friendly GUI error message
                self.error_message = str(exc)

    class DeepCleanPreviewDialog(QDialog):
        """Preview checklist dialog before moving leftover app data to Trash."""

        def __init__(
            self,
            preview: Any,
            parent: QWidget | None = None,
            *,
            default_dry_run: bool = True,
        ) -> None:
            super().__init__(parent)
            self.setWindowTitle(self.tr(f"Safe Deep-Clean — {preview.display_name}"))
            self.resize(560, 380)

            layout = QVBoxLayout(self)
            warning_label = QLabel(preview.warning)
            warning_label.setWordWrap(True)
            layout.addWidget(warning_label)

            trash_note = QLabel(
                self.tr("Selected folders will be moved to Trash so you can restore them in Dolphin.")
            )
            trash_note.setWordWrap(True)
            layout.addWidget(trash_note)

            self.list_widget = QListWidget()
            for item in preview.items:
                label = f"{item.path}  ({format_bytes(item.size_bytes)})"
                if not item.exists:
                    label += self.tr("  [not found]")
                row = QListWidgetItem(label)
                row.setData(Qt.ItemDataRole.UserRole, item.path)
                if item.exists:
                    row.setFlags(row.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                    row.setCheckState(Qt.CheckState.Checked)
                else:
                    row.setFlags(row.flags() & ~Qt.ItemFlag.ItemIsEnabled)
                self.list_widget.addItem(row)
            layout.addWidget(self.list_widget)

            self.dry_run_check = QCheckBox(self.tr("Dry run (preview only, do not move files)"))
            self.dry_run_check.setChecked(default_dry_run)
            layout.addWidget(self.dry_run_check)

            buttons = QDialogButtonBox(
                QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
            )
            buttons.accepted.connect(self.accept)
            buttons.rejected.connect(self.reject)
            layout.addWidget(buttons)

        def selected_paths(self) -> list[Path]:
            paths: list[Path] = []
            for idx in range(self.list_widget.count()):
                item = self.list_widget.item(idx)
                if item is not None and item.checkState() == Qt.CheckState.Checked:
                    paths.append(Path(item.data(Qt.ItemDataRole.UserRole)))
            return paths

    class UninstallPreviewDialog(QDialog):
        """Preview and confirmation dialog before uninstalling an application."""

        def __init__(
            self,
            preview: Any,
            parent: QWidget | None = None,
            *,
            default_dry_run: bool = True,
        ) -> None:
            super().__init__(parent)
            badge = SOURCE_BADGES.get(preview.source, preview.source.upper())
            self.setWindowTitle(self.tr(f"Uninstall — {preview.display_name} ({badge})"))
            self.resize(620, 500)
            self.setMinimumSize(500, 380)

            layout = QVBoxLayout(self)
            summary = QLabel(
                self.tr(
                    f"Application: {preview.display_name} ({badge})\n"
                    f"Estimated space freed: {format_bytes(preview.freed_bytes)}"
                )
            )
            summary.setWordWrap(True)
            layout.addWidget(summary)

            if preview.trash_first:
                note_text = self.tr(
                    "AppImage files and desktop entries will be moved to Trash so you can restore "
                    "them from Dolphin."
                )
            elif preview.requires_admin:
                note_text = self.tr(
                    "Uninstalling requires administrator authorization via PolicyKit."
                )
            else:
                note_text = self.tr(
                    "This user-scoped Flatpak application will be uninstalled without root access."
                )
            note_label = QLabel(note_text)
            note_label.setWordWrap(True)
            layout.addWidget(note_label)

            items_heading = QLabel(
                self.tr(f"Items to remove ({len(preview.items_to_remove)}):")
            )
            layout.addWidget(items_heading)

            list_widget = QListWidget()
            list_widget.setMinimumHeight(110)
            for entry in preview.items_to_remove:
                list_widget.addItem(QListWidgetItem(str(entry)))
            layout.addWidget(list_widget, 1)

            if preview.warnings:
                warn_heading = QLabel(self.tr("Warnings & Safety Notes:"))
                layout.addWidget(warn_heading)
                warn_box = QPlainTextEdit()
                warn_box.setReadOnly(True)
                warn_box.setMinimumHeight(96)
                warn_box.setPlainText("\n\n".join(f"! {w}" for w in preview.warnings))
                layout.addWidget(warn_box, 1)

            self.purge_check = QCheckBox()
            if preview.source == "apt":
                self.purge_check.setText(
                    self.tr("Also purge system configuration files (apt purge)")
                )
                layout.addWidget(self.purge_check)
            elif preview.source == "flatpak":
                self.purge_check.setText(
                    self.tr("Also delete Flatpak app user data (~/.var/app/...)")
                )
                layout.addWidget(self.purge_check)
            elif preview.source == "snap":
                self.purge_check.setText(
                    self.tr("Also purge Snap snapshot data (--purge)")
                )
                layout.addWidget(self.purge_check)
            else:
                self.purge_check.setVisible(False)

            self.dry_run_check = QCheckBox(
                self.tr("Dry run (preview only, do not uninstall)")
            )
            self.dry_run_check.setChecked(default_dry_run)
            layout.addWidget(self.dry_run_check)

            buttons = QDialogButtonBox(
                QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
            )
            ok_btn = buttons.button(QDialogButtonBox.StandardButton.Ok)
            if ok_btn is not None:
                ok_btn.setText(self.tr("Uninstall"))
                if preview.blocked_packages:
                    ok_btn.setEnabled(False)
                    self.dry_run_check.setEnabled(False)
                    self.purge_check.setEnabled(False)
            buttons.accepted.connect(self.accept)
            buttons.rejected.connect(self.reject)
            layout.addWidget(buttons)

    class SandboxPermissionsDialog(QDialog):
        """Curated Flatpak/Snap sandbox permissions toggle dialog."""

        def __init__(
            self,
            source: str,
            app_id: str,
            permissions: list[Any],
            parent: QWidget | None = None,
            *,
            default_dry_run: bool = True,
        ) -> None:
            super().__init__(parent)
            self.setWindowTitle(self.tr(f"Sandbox Permissions — {app_id} ({source})"))
            self.resize(520, 340)
            self._initial_states: dict[str, bool] = {}

            layout = QVBoxLayout(self)
            intro = QLabel(
                self.tr("Toggle sandbox permissions below. Changes apply only to modified items.")
            )
            intro.setWordWrap(True)
            layout.addWidget(intro)

            self.list_widget = QListWidget()
            for perm in permissions:
                self._initial_states[perm.id] = bool(perm.enabled)
                row = QListWidgetItem(f"{perm.label} — {perm.description}")
                row.setData(Qt.ItemDataRole.UserRole, perm.id)
                row.setFlags(row.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                row.setCheckState(
                    Qt.CheckState.Checked if perm.enabled else Qt.CheckState.Unchecked
                )
                self.list_widget.addItem(row)
            layout.addWidget(self.list_widget)

            self.dry_run_check = QCheckBox(self.tr("Dry run (preview changes without applying)"))
            self.dry_run_check.setChecked(default_dry_run)
            layout.addWidget(self.dry_run_check)

            buttons = QDialogButtonBox(
                QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
            )
            buttons.accepted.connect(self.accept)
            buttons.rejected.connect(self.reject)
            layout.addWidget(buttons)

        def changed_permissions(self) -> list[tuple[str, bool]]:
            changes: list[tuple[str, bool]] = []
            for idx in range(self.list_widget.count()):
                item = self.list_widget.item(idx)
                if item is None:
                    continue
                perm_id = str(item.data(Qt.ItemDataRole.UserRole))
                enabled = item.checkState() == Qt.CheckState.Checked
                if self._initial_states.get(perm_id) != enabled:
                    changes.append((perm_id, enabled))
            return changes

    class KubuKitMainWindow(QMainWindow):
        """Main window with native KDE Breeze sidebar navigation."""

        def __init__(self) -> None:
            super().__init__()
            self.controller = controller
            self._closing: bool = False
            self._active_worker: AsyncJobWorker | None = None
            self._active_job_cancellable: bool = True
            self._busy_disabled_buttons: list[QPushButton] = []
            self._workers: set[AsyncJobWorker] = set()
            self._loaded_pages: set[str] = set()
            self._queued_auto_refresh: Callable[[], None] | None = None
            self._latest_sources_status: Any = None
            self._latest_browsers_data: dict[str, Any] | None = None
            self._latest_snapshot_readiness: Any = None
            self._latest_gpu_overview: dict[str, Any] | None = None
            self._latest_gaming_status: Any = None
            self._latest_vm_status: Any = None
            self._latest_update_result: Any = None
            self._bg_update_worker: AsyncJobWorker | None = None
            self.setWindowTitle(self.tr("KubuKit — System Management Suite"))
            self.setWindowIcon(load_app_icon())
            self.resize(1080, 740)
            self.setMinimumSize(860, 580)

            central = QWidget()
            root_layout = QHBoxLayout(central)

            sidebar_container = QWidget()
            sidebar_container.setMinimumWidth(195)
            sidebar_container.setMaximumWidth(230)
            sidebar_layout = QVBoxLayout(sidebar_container)
            sidebar_layout.setContentsMargins(0, 0, 0, 0)
            sidebar_layout.setSpacing(6)

            self.sidebar = QListWidget()
            for item in SIDEBAR_PAGES:
                row = QListWidgetItem(QIcon.fromTheme(item.icon_name), self.tr(item.title))
                row.setData(Qt.ItemDataRole.UserRole, item.id)
                self.sidebar.addItem(row)
            sidebar_layout.addWidget(self.sidebar, 1)

            # Global Dry-Run Mode safety lock at the bottom of the left sidebar.
            # Always defaults to ON whenever the application opens to prevent accidental edits.
            dry_run_frame = QFrame()
            dry_run_frame.setFrameShape(QFrame.Shape.StyledPanel)
            dry_run_layout = QVBoxLayout(dry_run_frame)
            dry_run_layout.setContentsMargins(8, 8, 8, 8)
            dry_run_layout.setSpacing(4)
            self.global_dry_run = QCheckBox(self.tr("Dry-Run Mode"))
            self.global_dry_run.setChecked(True)
            self.global_dry_run.setToolTip(
                self.tr(
                    "Safe preview mode (always enabled on startup). "
                    "Uncheck to apply real system changes."
                )
            )
            self.global_dry_run_hint = QLabel(
                self.tr("Preview only — uncheck to apply changes")
            )
            self.global_dry_run_hint.setWordWrap(True)
            self.global_dry_run.toggled.connect(self._on_global_dry_run_toggled)
            dry_run_layout.addWidget(self.global_dry_run)
            dry_run_layout.addWidget(self.global_dry_run_hint)
            sidebar_layout.addWidget(dry_run_frame)

            self.stack = QStackedWidget()
            self.stack.addWidget(self._build_dashboard_page())
            self.stack.addWidget(self._build_apps_page())
            self.stack.addWidget(self._build_cleaner_page())
            self.stack.addWidget(self._build_gpu_media_page())
            self.stack.addWidget(self._build_gaming_page())
            self.stack.addWidget(self._build_power_page())
            self.stack.addWidget(self._build_integrations_page())
            self.stack.addWidget(self._build_backup_page())
            self.stack.addWidget(self._build_settings_page())
            self.stack.addWidget(self._build_updates_page())

            self.sidebar.currentRowChanged.connect(self._on_sidebar_changed)
            self.sidebar.setCurrentRow(0)

            content_container = QWidget()
            content_layout = QVBoxLayout(content_container)
            content_layout.setContentsMargins(0, 0, 0, 0)
            content_layout.addWidget(self.stack, 1)

            # Prominent inline progress bar shown during installs, repairs, and scans.
            self.task_progress_panel = QFrame()
            self.task_progress_panel.setFrameShape(QFrame.Shape.StyledPanel)
            progress_layout = QHBoxLayout(self.task_progress_panel)
            progress_layout.setContentsMargins(8, 6, 8, 6)
            self.task_progress_label = QLabel(self.tr("Working..."))
            self.task_progress_bar = QProgressBar()
            self.task_progress_bar.setMinimumWidth(220)
            self.task_progress_bar.setTextVisible(True)
            self.task_cancel_btn = QPushButton(self.tr("Cancel"))
            self.task_cancel_btn.clicked.connect(self._cancel_active_job)
            progress_layout.addWidget(self.task_progress_label, 1)
            progress_layout.addWidget(self.task_progress_bar)
            progress_layout.addWidget(self.task_cancel_btn)
            self.task_progress_panel.setVisible(False)
            content_layout.addWidget(self.task_progress_panel)

            root_layout.addWidget(sidebar_container)
            root_layout.addWidget(content_container, 1)
            self.setCentralWidget(central)

            self.status_bar_progress = QProgressBar()
            self.status_bar_progress.setMaximumWidth(180)
            self.status_bar_progress.setVisible(False)
            self.statusBar().addPermanentWidget(self.status_bar_progress)

            installed_ver = self.controller.get_installed_version()
            self.status_version_btn = QPushButton(self.tr(f"v{installed_ver}"))
            self.status_version_btn.setFlat(True)
            self.status_version_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self.status_version_btn.setToolTip(
                self.tr("KubuKit version — click to open Updates & About")
            )
            self.status_version_btn.clicked.connect(self._open_updates_tab)
            self.statusBar().addPermanentWidget(self.status_version_btn)

            self.statusBar().showMessage(
                self.tr("Ready — Dry-Run Mode ON (uncheck bottom-left to apply changes)")
            )
            QTimer.singleShot(0, self._maybe_initial_load)
            QTimer.singleShot(1500, self._start_silent_startup_update_check)

        def _is_dry_run(self) -> bool:
            """Return True when the global sidebar Dry-Run safety switch is enabled."""
            return self.global_dry_run.isChecked()

        def _on_global_dry_run_toggled(self, enabled: bool) -> None:
            if enabled:
                self.global_dry_run_hint.setText(
                    self.tr("Preview only — uncheck to apply changes")
                )
                self.statusBar().showMessage(
                    self.tr("Dry-Run Mode ON — safe preview only (no changes will be made).")
                )
            else:
                self.global_dry_run_hint.setText(
                    self.tr("Live mode — changes will be applied")
                )
                self.statusBar().showMessage(
                    self.tr("Dry-Run Mode OFF — actions will apply real system changes.")
                )

        def _maybe_initial_load(self) -> None:
            if self.isVisible() and "dashboard" not in self._loaded_pages:
                self._loaded_pages.add("dashboard")
                self._trigger_auto_refresh(self._refresh_dashboard)

        def _current_sidebar_page_id(self) -> str | None:
            row = self.sidebar.currentRow()
            if 0 <= row < len(SIDEBAR_PAGES):
                return SIDEBAR_PAGES[row].id
            return None

        def _trigger_auto_refresh(self, loader: Callable[[], None]) -> None:
            """Run a tab's read-only refresh immediately, or queue latest if a task is running."""
            if not self.isVisible() or self._closing:
                return
            if self._active_worker is not None and self._active_worker.isRunning():
                self._queued_auto_refresh = loader
                return
            self._queued_auto_refresh = None
            loader()

        def _refresh_current_apps_tab(self) -> None:
            idx = self.apps_tabs.currentIndex() if hasattr(self, "apps_tabs") else 0
            loaders: dict[int, Callable[[], None]] = {
                0: self._refresh_apps,
                1: self._refresh_package_sources,
                2: self._refresh_browsers_install_status,
                3: self._refresh_startup_apps,
            }
            loader = loaders.get(idx)
            if loader is not None:
                self._trigger_auto_refresh(loader)

        def _refresh_current_integ_tab(self) -> None:
            idx = self.integ_tabs.currentIndex() if hasattr(self, "integ_tabs") else 0
            loaders: dict[int, Callable[[], None]] = {
                0: self._refresh_dns,
                1: lambda: self._handle_waydroid_btn("refresh"),
                2: self._refresh_zerotier,
                3: self._refresh_protonvpn,
                4: self._refresh_virtmanager,
            }
            loader = loaders.get(idx)
            if loader is not None:
                self._trigger_auto_refresh(loader)

        def _on_apps_subtab_changed(self, _index: int) -> None:
            if self._current_sidebar_page_id() == "apps":
                self._refresh_current_apps_tab()

        def _on_integ_subtab_changed(self, _index: int) -> None:
            if self._current_sidebar_page_id() == "integrations":
                self._refresh_current_integ_tab()

        def _on_sidebar_changed(self, row: int) -> None:
            if row < 0 or row >= self.stack.count():
                return
            self.stack.setCurrentIndex(row)
            if not self.isVisible() or self._closing:
                return
            page_id = SIDEBAR_PAGES[row].id
            auto_loaders: dict[str, Callable[[], None]] = {
                "dashboard": self._refresh_dashboard,
                "apps": self._refresh_current_apps_tab,
                "gpu": self._refresh_gpu_media,
                "gaming": self._refresh_gaming,
                "power": self._refresh_power,
                "integrations": self._refresh_current_integ_tab,
                "backup": self._detect_snapshots,
                "updates": self._refresh_updates_page,
            }
            loader = auto_loaders.get(page_id)
            if loader is not None:
                self._loaded_pages.add(page_id)
                self._trigger_auto_refresh(loader)

        def closeEvent(self, event: Any) -> None:
            self._closing = True
            self._queued_auto_refresh = None
            if self._bg_update_worker is not None and self._bg_update_worker.isRunning():
                self._bg_update_worker.cancel()
                self._bg_update_worker.wait(1500)
            for worker in list(self._workers):
                if worker.isRunning():
                    worker.cancel()
                    worker.wait(2000)
            super().closeEvent(event)

        def _set_progress_busy(self, message: str) -> None:
            self.task_progress_label.setText(message)
            self.task_progress_bar.setRange(0, 0)
            self.task_progress_panel.setVisible(True)
            self.status_bar_progress.setRange(0, 0)
            self.status_bar_progress.setVisible(True)
            self.statusBar().showMessage(message)

        def _set_progress_value(self, percent: int, message: str) -> None:
            clamped = max(0, min(100, percent))
            self.task_progress_label.setText(message)
            self.task_progress_bar.setRange(0, 100)
            self.task_progress_bar.setValue(clamped)
            self.task_progress_panel.setVisible(True)
            self.status_bar_progress.setRange(0, 100)
            self.status_bar_progress.setValue(clamped)
            self.status_bar_progress.setVisible(True)
            self.statusBar().showMessage(message)

        def _hide_progress(self) -> None:
            self.task_progress_bar.setRange(0, 100)
            self.task_progress_bar.setValue(100)
            self.task_progress_panel.setVisible(False)
            self.status_bar_progress.setRange(0, 100)
            self.status_bar_progress.setValue(100)
            self.status_bar_progress.setVisible(False)

        def _set_controls_busy(self, busy: bool) -> None:
            if busy:
                self._busy_disabled_buttons.clear()
                for btn in self.stack.findChildren(QPushButton):
                    if btn.isEnabled() and not bool(btn.property("kubukit_allow_while_busy")):
                        btn.setEnabled(False)
                        self._busy_disabled_buttons.append(btn)
                return

            for btn in self._busy_disabled_buttons:
                try:
                    btn.setEnabled(True)
                except RuntimeError:
                    # Ignore dynamically created buttons (e.g. table cell widgets) already deleted.
                    pass
            self._busy_disabled_buttons.clear()

        def _apply_cancel_state(self, cancellable: bool) -> None:
            self._active_job_cancellable = cancellable
            cancel_tip = (
                self.tr("Cancel the currently running task.")
                if cancellable
                else self.tr(
                    "System package transactions cannot be safely interrupted mid-run. "
                    "Please wait for completion."
                )
            )
            self.task_cancel_btn.setText(self.tr("Cancel"))
            self.task_cancel_btn.setEnabled(cancellable)
            self.task_cancel_btn.setToolTip(cancel_tip)
            if hasattr(self, "cleaner_cancel_btn"):
                self.cleaner_cancel_btn.setEnabled(cancellable)
                self.cleaner_cancel_btn.setToolTip(cancel_tip)

        def _confirm_already_installed(self, title: str, message: str) -> bool:
            answer = QMessageBox.question(
                self,
                title,
                message,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            return answer == QMessageBox.StandardButton.Yes

        def _start_worker(
            self,
            coro_factory: Callable[[CancellationToken, Any], Any],
            on_done: Callable[[Any], None],
            *,
            status_text: str | None = None,
            cancellable: bool = True,
        ) -> None:
            if self._active_worker is not None and self._active_worker.isRunning():
                self.statusBar().showMessage(
                    self.tr("A task is already running. Please wait for it to finish."),
                    4000,
                )
                return
            worker = AsyncJobWorker(coro_factory, parent=self)
            self._active_worker = worker
            self._workers.add(worker)
            self._set_controls_busy(True)
            self._apply_cancel_state(cancellable)
            self._set_progress_busy(status_text or self.tr("Working..."))

            def _on_progress(event: ProgressEvent) -> None:
                if event.percent is not None and event.percent > 0:
                    self._set_progress_value(int(event.percent), event.message)
                else:
                    self._set_progress_busy(event.message)

            def _on_thread_finished() -> None:
                # Thread has fully exited run(); safe to release and start chained jobs.
                if self._active_worker is worker:
                    self._active_worker = None
                self._workers.discard(worker)
                error_msg = worker.error_message
                was_cancelled = worker.was_cancelled
                result_val = worker.result_value
                worker.deleteLater()

                if self._closing:
                    return

                self._set_controls_busy(False)
                self._apply_cancel_state(True)
                self._hide_progress()

                def _drain_queued() -> None:
                    if (
                        not self._closing
                        and self._active_worker is None
                        and self._queued_auto_refresh is not None
                    ):
                        queued = self._queued_auto_refresh
                        self._queued_auto_refresh = None
                        QTimer.singleShot(0, queued)

                if was_cancelled:
                    self.statusBar().showMessage(self.tr("Operation cancelled."))
                    _drain_queued()
                    return
                if error_msg is not None:
                    self.statusBar().showMessage(error_msg)
                    QMessageBox.warning(self, self.tr("KubuKit Notice"), error_msg)
                    _drain_queued()
                    return

                self.statusBar().showMessage(self.tr("Ready"))
                on_done(result_val)
                _drain_queued()

            worker.progress_received.connect(_on_progress)
            worker.finished.connect(_on_thread_finished)
            worker.start()

        def _build_dashboard_page(self) -> QWidget:
            page = QWidget()
            layout = QVBoxLayout(page)
            title = QLabel(self.tr("System Health & Quick Fixes"))
            layout.addWidget(title)

            self.doctor_table = QTableWidget(0, 4)
            self.doctor_table.setHorizontalHeaderLabels(
                [self.tr("Status"), self.tr("Check"), self.tr("Summary"), self.tr("Quick Fix")]
            )
            self.doctor_table.horizontalHeader().setSectionResizeMode(
                2, QHeaderView.ResizeMode.Stretch
            )
            self.doctor_table.setWordWrap(True)
            self.doctor_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            layout.addWidget(self.doctor_table)

            controls = QHBoxLayout()
            refresh_btn = QPushButton(self.tr("Refresh Health Checks"))
            refresh_btn.clicked.connect(self._refresh_dashboard)
            controls.addStretch(1)
            controls.addWidget(refresh_btn)
            layout.addLayout(controls)

            recovery_box = QGroupBox(
                self.tr("Quick Hardware && Service Recovery (Dual-Boot Wi-Fi / Audio / Bluetooth)")
            )
            recovery_layout = QHBoxLayout(recovery_box)
            for fix_id, label in (
                ("wifi-reset", "Reset / Reload Wi-Fi"),
                ("audio-restart", "Restart Audio (PipeWire)"),
                ("bluetooth-restart", "Restart Bluetooth"),
            ):
                rec_btn = QPushButton(self.tr(label))
                rec_btn.clicked.connect(
                    lambda _checked=False, act=fix_id: self._run_quick_fix(act)
                )
                recovery_layout.addWidget(rec_btn)
            recovery_layout.addStretch(1)
            layout.addWidget(recovery_box)

            kde_box = QGroupBox(self.tr("Open Native KDE Tools"))
            kde_layout = QHBoxLayout(kde_box)
            for tool_id, label in (
                ("system-monitor", "System Monitor"),
                ("discover", "Discover"),
                ("network-settings", "Network Settings"),
                ("power-settings", "Power Settings"),
                ("firewall-settings", "Firewall"),
                ("autostart-settings", "Autostart"),
            ):
                btn = QPushButton(self.tr(label))
                btn.setProperty("kubukit_allow_while_busy", True)
                btn.clicked.connect(lambda _checked=False, tid=tool_id: self._open_kde_tool(tid))
                kde_layout.addWidget(btn)
            layout.addWidget(kde_box)
            return page

        def _refresh_dashboard(self) -> None:
            def _run(token: CancellationToken, _emit: Any) -> Any:
                return self.controller.load_dashboard(token=token)

            def _done(data: dict[str, Any]) -> None:
                report = data["report"]
                self.doctor_table.clearContents()
                self.doctor_table.setRowCount(len(report.checks))
                for row_idx, check in enumerate(report.checks):
                    self.doctor_table.removeCellWidget(row_idx, 3)
                    self.doctor_table.setItem(row_idx, 0, QTableWidgetItem(check.severity.value.upper()))
                    self.doctor_table.setItem(row_idx, 1, QTableWidgetItem(check.title))
                    summary_item = QTableWidgetItem(check.summary)
                    summary_item.setToolTip(check.summary)
                    self.doctor_table.setItem(row_idx, 2, summary_item)
                    if check.fix_action:
                        fix_btn = QPushButton(self.tr("Run Fix"))
                        fix_btn.clicked.connect(
                            lambda _checked=False, act=check.fix_action: self._run_quick_fix(act)
                        )
                        self.doctor_table.setCellWidget(row_idx, 3, fix_btn)
                    else:
                        self.doctor_table.setItem(row_idx, 3, QTableWidgetItem("-"))
                self.doctor_table.resizeColumnToContents(0)
                self.doctor_table.resizeColumnToContents(1)
                self.doctor_table.resizeColumnToContents(3)
                self.doctor_table.resizeRowsToContents()
                self.statusBar().showMessage(
                    self.tr(f"Overall status: {report.overall_status.value.upper()}")
                )

            self._start_worker(
                _run,
                _done,
                status_text=self.tr("Running system health checks..."),
            )

        def _run_quick_fix(self, fix_action: str) -> None:
            dry_run = self._is_dry_run()
            self._start_worker(
                lambda token, emit: self.controller.apply_quick_fix(
                    fix_action, dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr(f"Quick fix '{fix_action}' finished."),
                    refresh_cb=self._refresh_dashboard,
                    show_dialog=True,
                ),
                status_text=self.tr(
                    f"Previewing quick fix '{fix_action}'..."
                    if dry_run
                    else f"Running quick fix '{fix_action}'..."
                ),
                cancellable=dry_run,
            )

        def _open_kde_tool(self, tool_id: str) -> None:
            try:
                self.controller.launch_kde_tool(tool_id)
            except (ValueError, FileNotFoundError) as exc:
                QMessageBox.information(self, self.tr("Open KDE Tool"), str(exc))

        def _build_apps_page(self) -> QWidget:
            page = QWidget()
            outer_layout = QVBoxLayout(page)
            self.apps_tabs = QTabWidget()
            tabs = self.apps_tabs

            # Tab 1: Installed Applications
            installed_tab = QWidget()
            layout = QVBoxLayout(installed_tab)

            filter_row = QHBoxLayout()
            self.apps_search = QLineEdit()
            self.apps_search.setPlaceholderText(self.tr("Search installed applications..."))
            self.apps_search.returnPressed.connect(
                lambda: self._trigger_auto_refresh(self._refresh_apps)
            )
            self.apps_source = QComboBox()
            self.apps_source.addItem(self.tr("All Sources"), None)
            for key, label in SOURCE_BADGES.items():
                self.apps_source.addItem(label, key)
            self.apps_manual_only = QCheckBox(self.tr("Manual APT only"))
            self.apps_manual_only.setChecked(True)
            self.apps_show_system = QCheckBox(self.tr("Show system packages && libraries"))
            self.apps_show_system.setChecked(False)
            self.apps_source.currentIndexChanged.connect(
                lambda _idx: self._trigger_auto_refresh(self._refresh_apps)
            )
            self.apps_manual_only.toggled.connect(
                lambda _checked: self._trigger_auto_refresh(self._refresh_apps)
            )
            self.apps_show_system.toggled.connect(
                lambda _checked: self._trigger_auto_refresh(self._refresh_apps)
            )
            refresh_btn = QPushButton(self.tr("Refresh"))
            refresh_btn.clicked.connect(self._refresh_apps)
            filter_row.addWidget(self.apps_search, 1)
            filter_row.addWidget(self.apps_source)
            filter_row.addWidget(self.apps_manual_only)
            filter_row.addWidget(self.apps_show_system)
            filter_row.addWidget(refresh_btn)
            layout.addLayout(filter_row)

            self.apps_table = QTableWidget(0, 5)
            self.apps_table.setHorizontalHeaderLabels(
                [
                    self.tr("Source"),
                    self.tr("Name"),
                    self.tr("ID"),
                    self.tr("Version"),
                    self.tr("Size"),
                ]
            )
            self.apps_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
            self.apps_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            self.apps_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            layout.addWidget(self.apps_table)

            actions = QHBoxLayout()
            add_appimage_btn = QPushButton(self.tr("Add AppImage..."))
            add_appimage_btn.setToolTip(
                self.tr(
                    "Copy a local .AppImage into ~/Applications, mark executable, "
                    "and add a Start Menu shortcut (zero root required)."
                )
            )
            add_appimage_btn.clicked.connect(self._add_appimage_dialog)
            actions.addWidget(add_appimage_btn)
            actions.addStretch(1)
            uninstall_btn = QPushButton(self.tr("Uninstall..."))
            uninstall_btn.clicked.connect(self._uninstall_selected_app)
            sandbox_btn = QPushButton(self.tr("Sandbox Permissions..."))
            sandbox_btn.clicked.connect(self._edit_selected_sandbox_permissions)
            deep_clean_btn = QPushButton(self.tr("Safe Deep-Clean..."))
            deep_clean_btn.clicked.connect(self._preview_selected_deep_clean)
            actions.addWidget(uninstall_btn)
            actions.addWidget(sandbox_btn)
            actions.addWidget(deep_clean_btn)
            layout.addLayout(actions)
            tabs.addTab(installed_tab, self.tr("Installed Applications"))

            # Tab 2: Package Sources (Official Flatpak Setup & Guided Reversible Snap Removal)
            sources_tab = QWidget()
            src_layout = QVBoxLayout(sources_tab)

            fp_box = QGroupBox(self.tr("Flatpak && Flathub Setup (Kubuntu / KDE Discover)"))
            fp_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            fp_vbox = QVBoxLayout(fp_box)
            self.flatpak_source_label = _make_info_label(
                self.tr(
                    "Checking Flatpak, KDE Discover backend, and Flathub repository..."
                )
            )
            fp_vbox.addWidget(self.flatpak_source_label)
            fp_row = QHBoxLayout()
            src_refresh_btn = QPushButton(self.tr("Refresh Sources Status"))
            src_refresh_btn.clicked.connect(self._refresh_package_sources)
            self.fp_setup_btn = QPushButton(self.tr("Install && Configure Flatpak + Flathub"))
            self.fp_setup_btn.clicked.connect(self._setup_flatpak)
            fp_row.addWidget(src_refresh_btn)
            fp_row.addStretch(1)
            fp_row.addWidget(self.fp_setup_btn)
            fp_vbox.addLayout(fp_row)
            src_layout.addWidget(fp_box)

            snap_box = QGroupBox(self.tr("Snap Management (Guided Safe Removal && Restore)"))
            snap_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            snap_vbox = QVBoxLayout(snap_box)
            self.snap_source_label = _make_info_label(
                self.tr(
                    "Checking installed Snaps, browser safety warnings, and APT pin state... "
                    "(Removal preserves ~/snap and is reversible.)"
                )
            )
            snap_vbox.addWidget(self.snap_source_label)

            self.snap_confirm_check = QCheckBox(
                self.tr(
                    "I understand all installed Snap apps will be removed "
                    "(~/snap user data is preserved)"
                )
            )
            self.snap_allow_no_browser = QCheckBox(
                self.tr("Allow removal even if no non-Snap web browser is installed (not recommended)")
            )
            snap_vbox.addWidget(self.snap_confirm_check)
            snap_vbox.addWidget(self.snap_allow_no_browser)

            snap_row = QHBoxLayout()
            remove_snap_btn = QPushButton(self.tr("Remove Snap Safely..."))
            remove_snap_btn.clicked.connect(self._remove_snap)
            restore_snap_btn = QPushButton(self.tr("Re-enable Snap"))
            restore_snap_btn.clicked.connect(self._restore_snap)
            snap_row.addWidget(remove_snap_btn)
            snap_row.addWidget(restore_snap_btn)
            snap_row.addStretch(1)
            snap_vbox.addLayout(snap_row)
            src_layout.addWidget(snap_box)

            fonts_box = QGroupBox(self.tr("Office && Windows Document Fonts Compatibility"))
            fonts_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            fonts_vbox = QVBoxLayout(fonts_box)
            self.office_fonts_label = _make_info_label(
                self.tr(
                    "Installs open-source metric-compatible fonts for LibreOffice & documents "
                    "(Carlito ≈ Calibri, Caladea ≈ Cambria, Liberation 2 ≈ Arial / Times New Roman). "
                    "Never changes KDE Plasma system UI fonts."
                )
            )
            fonts_vbox.addWidget(self.office_fonts_label)
            fonts_row = QHBoxLayout()
            self.office_fonts_btn = QPushButton(self.tr("Install Office Fonts"))
            self.office_fonts_btn.clicked.connect(self._install_office_fonts)
            fonts_row.addWidget(self.office_fonts_btn)
            fonts_row.addStretch(1)
            fonts_vbox.addLayout(fonts_row)
            src_layout.addWidget(fonts_box)

            src_layout.addStretch(1)
            tabs.addTab(_wrap_scroll(sources_tab), self.tr("Package Sources (Flatpak / Snap)"))

            # Tab 3: Official Web Browser Installer (Firefox, Chrome, Brave, Chromium)
            browsers_tab = QWidget()
            br_layout = QVBoxLayout(browsers_tab)

            br_status_box = QGroupBox(self.tr("Installed Web Browsers"))
            br_status_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            br_status_vbox = QVBoxLayout(br_status_box)
            self.browser_install_status_label = _make_info_label(
                self.tr(
                    "Checking Firefox, Google Chrome, Brave, and Chromium packaging "
                    "(APT / Snap / Flatpak)...\n"
                    "Official APT repositories use DEB822 (.sources) with Architectures: amd64 "
                    "and Mozilla pin priority (never pulls Snap wrappers)."
                )
            )
            br_status_vbox.addWidget(self.browser_install_status_label)
            br_top_row = QHBoxLayout()
            br_refresh_btn = QPushButton(self.tr("Refresh Browser Status"))
            br_refresh_btn.clicked.connect(self._refresh_browsers_install_status)
            br_top_row.addWidget(br_refresh_btn)
            br_top_row.addStretch(1)
            br_status_vbox.addLayout(br_top_row)
            br_layout.addWidget(br_status_box)

            br_action_box = QGroupBox(self.tr("Install or Reinstall Official Browser"))
            br_action_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            br_action_vbox = QVBoxLayout(br_action_box)
            br_note = _make_info_label(
                self.tr(
                    "Tip: If you plan to remove Snap, install Firefox (Mozilla APT or Flatpak), "
                    "Google Chrome, Brave, or Chromium (Flatpak) here first so you keep a working browser."
                )
            )
            br_action_vbox.addWidget(br_note)
            br_row = QHBoxLayout()
            self.browser_install_combo = QComboBox()
            for label, target in (
                (
                    "Mozilla Firefox — Official Mozilla APT (.deb, non-Snap)",
                    ("firefox", "apt"),
                ),
                (
                    "Mozilla Firefox — Flatpak (Flathub org.mozilla.firefox)",
                    ("firefox", "flatpak"),
                ),
                (
                    "Google Chrome — Official Google APT (.deb, recommended)",
                    ("google-chrome", "apt"),
                ),
                (
                    "Google Chrome — Flatpak (Flathub com.google.Chrome)",
                    ("google-chrome", "flatpak"),
                ),
                (
                    "Brave Browser — Official Brave APT (.deb)",
                    ("brave", "apt"),
                ),
                (
                    "Brave Browser — Flatpak (Flathub com.brave.Browser)",
                    ("brave", "flatpak"),
                ),
                (
                    "Chromium — Flatpak (Flathub org.chromium.Chromium, non-Snap)",
                    ("chromium", "flatpak"),
                ),
            ):
                self.browser_install_combo.addItem(self.tr(label), target)
            self.browser_install_combo.currentIndexChanged.connect(
                self._sync_browser_install_button
            )
            self.browser_install_btn = QPushButton(self.tr("Install Browser"))
            self.browser_install_btn.clicked.connect(self._install_selected_browser)
            br_row.addWidget(self.browser_install_combo, 1)
            br_row.addWidget(self.browser_install_btn)
            br_action_vbox.addLayout(br_row)
            br_layout.addWidget(br_action_box)
            br_layout.addStretch(1)
            tabs.addTab(_wrap_scroll(browsers_tab), self.tr("Web Browsers"))

            # Tab 4: Startup Apps (FreeDesktop user-space autostart, 100% synced with KDE)
            startup_tab = QWidget()
            st_layout = QVBoxLayout(startup_tab)
            st_info = _make_info_label(
                self.tr(
                    "Manage non-essential startup applications in ~/.config/autostart/ "
                    "(100% user-space, synced with KDE System Settings -> Autostart; "
                    "essential Plasma/security/audio daemons are protected)."
                )
            )
            st_layout.addWidget(st_info)

            self.startup_table = QTableWidget(0, 4)
            self.startup_table.setHorizontalHeaderLabels(
                [
                    self.tr("Status"),
                    self.tr("Application"),
                    self.tr("Scope"),
                    self.tr("Desktop ID"),
                ]
            )
            st_header = self.startup_table.horizontalHeader()
            st_header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
            st_header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
            st_header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
            st_header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
            self.startup_table.setSelectionBehavior(
                QAbstractItemView.SelectionBehavior.SelectRows
            )
            self.startup_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            st_layout.addWidget(self.startup_table)

            st_btn_row = QHBoxLayout()
            st_refresh_btn = QPushButton(self.tr("Refresh Startup Apps"))
            st_refresh_btn.clicked.connect(self._refresh_startup_apps)
            st_enable_btn = QPushButton(self.tr("Enable Selected"))
            st_enable_btn.clicked.connect(lambda: self._toggle_selected_startup_app(True))
            st_disable_btn = QPushButton(self.tr("Disable Selected"))
            st_disable_btn.clicked.connect(lambda: self._toggle_selected_startup_app(False))
            st_btn_row.addWidget(st_refresh_btn)
            st_btn_row.addStretch(1)
            st_btn_row.addWidget(st_enable_btn)
            st_btn_row.addWidget(st_disable_btn)
            st_layout.addLayout(st_btn_row)
            tabs.addTab(startup_tab, self.tr("Startup Apps"))

            tabs.currentChanged.connect(self._on_apps_subtab_changed)

            outer_layout.addWidget(tabs)
            return page

        def _refresh_package_sources(self) -> None:
            def _done(status: Any) -> None:
                fp = status.flatpak
                snap = status.snap
                _set_multiline_text(
                    self.flatpak_source_label,
                    self.tr(
                        f"{fp.summary}\n"
                        f"flatpak: {'installed' if fp.flatpak_installed else 'not installed'} | "
                        f"Discover backend: {'installed' if fp.discover_backend_installed else 'not installed'} | "
                        f"KDE KCM: {'installed' if fp.kde_config_installed else 'not installed'} | "
                        f"Flathub: {'configured' if fp.flathub_configured else 'not configured'}"
                    ),
                )
                snaps_list = ", ".join(snap.installed_snaps) if snap.installed_snaps else "none"
                browser_note = (
                    "non-Snap browser detected"
                    if snap.has_non_snap_browser
                    else "no non-Snap browser detected"
                )
                pin_note = "active" if snap.nosnap_pin_present else "not set"
                warnings_block = (
                    "\n" + "\n".join(f"! {w}" for w in snap.warnings)
                    if snap.warnings
                    else ""
                )
                _set_multiline_text(
                    self.snap_source_label,
                    self.tr(
                        f"{snap.summary}\n"
                        f"Installed snaps: {snaps_list}\n"
                        f"Browser check: {browser_note} | APT nosnap pin: {pin_note}"
                        f"{warnings_block}"
                    ),
                )
                self._latest_sources_status = status
                if fp.flatpak_installed and fp.discover_backend_installed and fp.flathub_configured:
                    self.fp_setup_btn.setText(self.tr("Verify / Update Flatpak && Flathub"))
                else:
                    self.fp_setup_btn.setText(self.tr("Install && Configure Flatpak + Flathub"))
                if status.office_fonts_installed:
                    _set_multiline_text(
                        self.office_fonts_label,
                        self.tr(
                            "Status: INSTALLED (Carlito ≈ Calibri, Caladea ≈ Cambria, "
                            "Liberation 2 ≈ Arial / Times New Roman).\n"
                            "Desktop UI fonts are untouched."
                        ),
                    )
                    self.office_fonts_btn.setText(self.tr("Verify / Update Office Fonts"))
                else:
                    missing_str = ", ".join(status.missing_office_fonts) or "office font packages"
                    _set_multiline_text(
                        self.office_fonts_label,
                        self.tr(
                            f"Status: Not fully installed (missing: {missing_str}).\n"
                            "Installs open-source metric-compatible Office fonts for LibreOffice "
                            "without altering KDE Plasma system UI fonts."
                        ),
                    )
                    self.office_fonts_btn.setText(self.tr("Install Office Fonts"))
                self.statusBar().showMessage(self.tr("Package sources status updated."))

            self._start_worker(
                lambda token, _emit: self.controller.load_package_sources(token=token),
                _done,
                status_text=self.tr("Inspecting Flatpak and Snap package sources..."),
            )

        def _install_office_fonts(self) -> None:
            dry_run = self._is_dry_run()
            self._start_worker(
                lambda token, emit: self.controller.install_office_fonts(
                    dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr("Office-compatible fonts installation processed."),
                    refresh_cb=self._refresh_package_sources,
                    show_dialog=True,
                ),
                status_text=self.tr(
                    "Previewing Office fonts installation..."
                    if dry_run
                    else "Installing open-source Office-compatible fonts..."
                ),
                cancellable=dry_run,
            )

        def _add_appimage_dialog(self) -> None:
            selected, _ = QFileDialog.getOpenFileName(
                self,
                self.tr("Select AppImage File to Add to Start Menu"),
                str(Path.home() / "Downloads"),
                self.tr("AppImage Files (*.AppImage *.appimage);;All Files (*)"),
            )
            if not selected:
                return
            source_path = Path(selected)
            dry_run = self._is_dry_run()

            def _on_registered(events: list[ProgressEvent]) -> None:
                detail_event = next(
                    (ev for ev in reversed(events) if ev.payload),
                    events[-1] if events else None,
                )
                payload = detail_event.payload if detail_event is not None else {}
                self._report_job_result(
                    events,
                    self.tr(f"AppImage '{source_path.name}' processed."),
                    refresh_cb=self._refresh_apps,
                    show_dialog=True,
                )
                if not dry_run and payload.get("ok") and payload.get("fuse2_installed") is False:
                    ans = QMessageBox.question(
                        self,
                        self.tr("Optional FUSE2 Runtime (libfuse2t64)"),
                        self.tr(
                            "Your AppImage is registered, but 'libfuse2t64' is not installed.\n\n"
                            "Many AppImages require libfuse2t64 to launch on Kubuntu 26.04 "
                            "(safe library-only package; zero conflict with fuse3 or KDE Plasma).\n\n"
                            "Install libfuse2t64 now?"
                        ),
                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                        QMessageBox.StandardButton.Yes,
                    )
                    if ans == QMessageBox.StandardButton.Yes:
                        self._start_worker(
                            lambda token, emit: self.controller.install_appimage_fuse2(
                                dry_run=False, token=token, on_event=emit
                            ),
                            lambda evs: self._report_job_result(
                                evs,
                                self.tr("libfuse2t64 installation completed."),
                                show_dialog=True,
                            ),
                            status_text=self.tr("Installing libfuse2t64 for AppImage runtime..."),
                            cancellable=False,
                        )

            self._start_worker(
                lambda token, emit: self.controller.register_appimage(
                    source_path, dry_run=dry_run, token=token, on_event=emit
                ),
                _on_registered,
                status_text=self.tr(
                    f"Previewing AppImage integration for {source_path.name}..."
                    if dry_run
                    else f"Copying {source_path.name} to ~/Applications and creating Start Menu entry..."
                ),
                cancellable=dry_run,
            )

        def _refresh_startup_apps(self) -> None:
            def _done(entries: list[Any]) -> None:
                self.startup_table.setRowCount(len(entries))
                for idx, entry in enumerate(entries):
                    status_item = QTableWidgetItem(
                        self.tr("Enabled") if entry.enabled else self.tr("Disabled")
                    )
                    status_item.setData(Qt.ItemDataRole.UserRole, entry.desktop_id)
                    self.startup_table.setItem(idx, 0, status_item)
                    self.startup_table.setItem(idx, 1, QTableWidgetItem(entry.name))
                    self.startup_table.setItem(idx, 2, QTableWidgetItem(entry.scope.title()))
                    self.startup_table.setItem(idx, 3, QTableWidgetItem(entry.desktop_id))
                self.statusBar().showMessage(
                    self.tr(f"Loaded {len(entries)} manageable startup application(s).")
                )

            self._start_worker(
                lambda token, _emit: self.controller.load_startup_apps(token=token),
                _done,
                status_text=self.tr("Scanning user & XDG startup applications..."),
            )

        def _toggle_selected_startup_app(self, enabled: bool) -> None:
            row = self.startup_table.currentRow()
            if row < 0:
                QMessageBox.information(
                    self,
                    self.tr("Startup Apps"),
                    self.tr("Select a startup application in the table first."),
                )
                return
            item = self.startup_table.item(row, 0)
            desktop_id = str(item.data(Qt.ItemDataRole.UserRole)) if item is not None else ""
            if not desktop_id:
                return
            dry_run = self._is_dry_run()
            self._start_worker(
                lambda token, emit: self.controller.set_startup_app_enabled(
                    desktop_id, enabled, dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr(f"Updated startup state for {desktop_id}."),
                    refresh_cb=self._refresh_startup_apps,
                    show_dialog=True,
                ),
                status_text=self.tr(
                    f"Previewing startup change for {desktop_id}..."
                    if dry_run
                    else f"{'Enabling' if enabled else 'Disabling'} startup app {desktop_id}..."
                ),
                cancellable=dry_run,
            )

        def _setup_flatpak(self) -> None:
            dry_run = self._is_dry_run()
            if not dry_run and self._latest_sources_status is not None:
                fp = self._latest_sources_status.flatpak
                if (
                    fp.flatpak_installed
                    and fp.discover_backend_installed
                    and fp.flathub_configured
                    and not self._confirm_already_installed(
                        self.tr("Flatpak & Flathub Already Configured"),
                        self.tr(
                            "Flatpak, KDE Discover Flatpak backend, and Flathub are already "
                            "installed and configured.\n\n"
                            "Do you want to re-verify packages and check for updates?"
                        ),
                    )
                ):
                    return
            self._start_worker(
                lambda token, emit: self.controller.setup_flatpak(
                    dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr("Flatpak & Flathub setup finished."),
                    refresh_cb=self._refresh_package_sources,
                    show_dialog=True,
                ),
                status_text=self.tr(
                    "Previewing Flatpak + Flathub setup..."
                    if dry_run
                    else "Installing Flatpak, Discover backend, and Flathub..."
                ),
                cancellable=dry_run,
            )

        def _remove_snap(self) -> None:
            dry_run = self._is_dry_run()
            allow_no_browser = self.snap_allow_no_browser.isChecked()
            if not dry_run:
                if not self.snap_confirm_check.isChecked():
                    QMessageBox.information(
                        self,
                        self.tr("Remove Snap Safely"),
                        self.tr(
                            "Tick the confirmation checkbox first (or enable Dry run to preview)."
                        ),
                    )
                    return
                answer = QMessageBox.question(
                    self,
                    self.tr("Confirm Safe Snap Removal"),
                    self.tr(
                        "KubuKit will remove installed Snap packages in dependency order, "
                        "purge snapd and plasma-discover-backend-snap, and block automatic "
                        "re-installation via /etc/apt/preferences.d/99-kubukit-nosnap.pref.\n\n"
                        "Your data in ~/snap will be preserved, and you can undo this anytime "
                        "with 'Re-enable Snap'. Proceed?"
                    ),
                )
                if answer != QMessageBox.StandardButton.Yes:
                    return
            self._start_worker(
                lambda token, emit: self.controller.remove_snap(
                    allow_no_browser=allow_no_browser,
                    dry_run=dry_run,
                    token=token,
                    on_event=emit,
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr("Snap removal processed."),
                    refresh_cb=self._refresh_package_sources,
                    show_dialog=True,
                ),
                status_text=self.tr(
                    "Previewing Snap removal..."
                    if dry_run
                    else "Safely removing Snap packages and purging snapd..."
                ),
                cancellable=dry_run,
            )

        def _restore_snap(self) -> None:
            dry_run = self._is_dry_run()
            self._start_worker(
                lambda token, emit: self.controller.restore_snap(
                    dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr("Snap restoration processed."),
                    refresh_cb=self._refresh_package_sources,
                    show_dialog=True,
                ),
                status_text=self.tr(
                    "Previewing Snap restoration..."
                    if dry_run
                    else "Re-enabling Snap and installing snapd..."
                ),
                cancellable=dry_run,
            )

        def _sync_browser_install_button(self) -> None:
            if not hasattr(self, "browser_install_btn") or self._latest_browsers_data is None:
                return
            browser, method = self.browser_install_combo.currentData()
            entry = next(
                (b for b in self._latest_browsers_data.get("browsers", ()) if b.browser == browser),
                None,
            )
            if entry is not None and entry.installed and entry.packaging == method:
                self.browser_install_btn.setText(self.tr("Verify / Update Browser"))
            else:
                self.browser_install_btn.setText(self.tr("Install Browser"))

        def _refresh_browsers_install_status(self) -> None:
            def _done(data: dict[str, Any]) -> None:
                self._latest_browsers_data = data
                browsers = data["browsers"]
                flathub_ok = bool(data["flathub_configured"])
                lines = [
                    f"- {b.browser}: {'INSTALLED (' + b.packaging.upper() + ')' if b.installed else 'not installed'}"
                    for b in browsers
                ]
                lines.append(
                    f"Flathub remote: {'configured (ready for Flatpak browsers)' if flathub_ok else 'not configured (run Package Sources -> Flatpak Setup first for Flatpak options)'}"
                )
                _set_multiline_text(self.browser_install_status_label, "\n".join(lines))
                self._sync_browser_install_button()
                self.statusBar().showMessage(self.tr("Web browser status updated."))

            self._start_worker(
                lambda token, _emit: self.controller.load_browsers_install_status(token=token),
                _done,
                status_text=self.tr("Inspecting installed web browsers..."),
            )

        def _install_selected_browser(self) -> None:
            browser, method = self.browser_install_combo.currentData()
            dry_run = self._is_dry_run()
            if not dry_run and self._latest_browsers_data is not None:
                entry = next(
                    (
                        b
                        for b in self._latest_browsers_data.get("browsers", ())
                        if b.browser == browser
                    ),
                    None,
                )
                if entry is not None and entry.installed:
                    if entry.packaging == method:
                        msg = self.tr(
                            f"{browser} ({method.upper()}) is already installed.\n\n"
                            "Do you want to verify the repository and check for updates?"
                        )
                    else:
                        msg = self.tr(
                            f"{browser} is already installed via {entry.packaging.upper()}.\n\n"
                            f"Installing the {method.upper()} version will create a duplicate "
                            "browser entry in your Application Menu until you remove the other "
                            "version. Continue anyway?"
                        )
                    if not self._confirm_already_installed(
                        self.tr("Browser Already Installed"), msg
                    ):
                        return
            self._start_worker(
                lambda token, emit: self.controller.install_browser(
                    browser,
                    method=method,
                    dry_run=dry_run,
                    token=token,
                    on_event=emit,
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr(f"{browser} ({method.upper()}) installation processed."),
                    refresh_cb=self._refresh_browsers_install_status,
                    show_dialog=True,
                ),
                status_text=self.tr(
                    f"Previewing {browser} ({method.upper()}) installation..."
                    if dry_run
                    else f"Installing {browser} ({method.upper()}) — may take 1-3 minutes..."
                ),
                cancellable=dry_run,
            )

        def _refresh_apps(self) -> None:
            query = self.apps_search.text()
            source = self.apps_source.currentData()
            manual_only = self.apps_manual_only.isChecked()
            hide_system = not self.apps_show_system.isChecked()

            def _done(apps: list[Any]) -> None:
                self.apps_table.setRowCount(len(apps))
                for idx, app in enumerate(apps):
                    badge = SOURCE_BADGES.get(app.source, app.source.upper())
                    src_item = QTableWidgetItem(badge)
                    src_item.setData(Qt.ItemDataRole.UserRole, app.source)
                    self.apps_table.setItem(idx, 0, src_item)
                    self.apps_table.setItem(idx, 1, QTableWidgetItem(app.name))
                    self.apps_table.setItem(idx, 2, QTableWidgetItem(app.id))
                    self.apps_table.setItem(idx, 3, QTableWidgetItem(app.version))
                    self.apps_table.setItem(idx, 4, QTableWidgetItem(format_bytes(app.size_bytes)))
                note = (
                    self.tr(
                        f"Loaded {len(apps)} application(s) "
                        "(system libraries hidden; check 'Show system packages & libraries' to view all)."
                    )
                    if hide_system
                    else self.tr(f"Loaded {len(apps)} application(s).")
                )
                self.statusBar().showMessage(note)

            self._start_worker(
                lambda token, _emit: self.controller.list_apps(
                    query=query,
                    source=source,
                    manual_only=manual_only,
                    hide_system_libraries=hide_system,
                    token=token,
                ),
                _done,
            )

        def _edit_selected_sandbox_permissions(self) -> None:
            row = self.apps_table.currentRow()
            if row < 0:
                QMessageBox.information(
                    self, self.tr("Sandbox Permissions"), self.tr("Select a Flatpak or Snap app first.")
                )
                return
            src_item = self.apps_table.item(row, 0)
            id_item = self.apps_table.item(row, 2)
            if src_item is None or id_item is None:
                return
            source = str(src_item.data(Qt.ItemDataRole.UserRole) or src_item.text().lower())
            if source not in {"flatpak", "snap"}:
                QMessageBox.information(
                    self,
                    self.tr("Sandbox Permissions"),
                    self.tr("Sandbox permissions apply only to Flatpak and Snap applications."),
                )
                return
            app_id = id_item.text()

            def _done(permissions: list[Any]) -> None:
                if not permissions:
                    QMessageBox.information(
                        self,
                        self.tr("Sandbox Permissions"),
                        self.tr(f"No configurable sandbox permissions found for {app_id}."),
                    )
                    return
                dialog = SandboxPermissionsDialog(
                    source,
                    app_id,
                    permissions,
                    self,
                    default_dry_run=self._is_dry_run(),
                )
                if dialog.exec() == QDialog.DialogCode.Accepted:
                    changes = dialog.changed_permissions()
                    if not changes:
                        return
                    dry_run = dialog.dry_run_check.isChecked()

                    async def _apply_all(token: CancellationToken, emit: Any) -> list[ProgressEvent]:
                        all_events: list[ProgressEvent] = []
                        for perm_id, enabled in changes:
                            evs = await self.controller.toggle_sandbox_permission(
                                source,
                                app_id,
                                perm_id,
                                enabled=enabled,
                                dry_run=dry_run,
                                token=token,
                                on_event=emit,
                            )
                            all_events.extend(evs)
                        return all_events

                    self._start_worker(
                        _apply_all,
                        lambda events: self._report_job_result(
                            events,
                            self.tr(f"Updated {len(changes)} sandbox permission(s) for {app_id}."),
                        ),
                    )

            self._start_worker(
                lambda token, _emit: self.controller.list_sandbox_permissions(
                    source, app_id, token=token
                ),
                _done,
            )

        def _preview_selected_deep_clean(self) -> None:
            row = self.apps_table.currentRow()
            if row < 0:
                QMessageBox.information(
                    self, self.tr("Safe Deep-Clean"), self.tr("Select an application first.")
                )
                return
            id_item = self.apps_table.item(row, 2)
            if id_item is None:
                return
            app_id = id_item.text()

            def _done(preview: Any) -> None:
                dialog = DeepCleanPreviewDialog(
                    preview,
                    self,
                    default_dry_run=self._is_dry_run(),
                )
                if dialog.exec() == QDialog.DialogCode.Accepted:
                    selected = dialog.selected_paths()
                    dry_run = dialog.dry_run_check.isChecked()
                    self._start_worker(
                        lambda token, emit: self.controller.run_deep_clean(
                            app_id, selected_paths=selected, dry_run=dry_run, token=token, on_event=emit
                        ),
                        lambda events: self._report_job_result(
                            events, self.tr("Safe Deep-Clean finished.")
                        ),
                    )

            self._start_worker(
                lambda token, _emit: self.controller.preview_deep_clean(app_id, token=token),
                _done,
            )

        def _uninstall_selected_app(self) -> None:
            row = self.apps_table.currentRow()
            if row < 0:
                QMessageBox.information(
                    self, self.tr("Uninstall Application"), self.tr("Select an application first.")
                )
                return
            src_item = self.apps_table.item(row, 0)
            id_item = self.apps_table.item(row, 2)
            if src_item is None or id_item is None:
                return
            source = str(src_item.data(Qt.ItemDataRole.UserRole) or src_item.text().lower())
            app_id = id_item.text()

            def _done(preview: Any) -> None:
                dialog = UninstallPreviewDialog(
                    preview,
                    self,
                    default_dry_run=self._is_dry_run(),
                )
                if dialog.exec() == QDialog.DialogCode.Accepted:
                    purge = dialog.purge_check.isChecked()
                    dry_run = dialog.dry_run_check.isChecked()
                    self._start_worker(
                        lambda token, emit: self.controller.uninstall_app(
                            source,
                            app_id,
                            purge=purge,
                            dry_run=dry_run,
                            token=token,
                            on_event=emit,
                        ),
                        lambda events: self._report_job_result(
                            events,
                            self.tr(f"Uninstall processed for {preview.display_name}."),
                            refresh_cb=(None if dry_run else self._refresh_apps),
                            show_dialog=True,
                        ),
                        status_text=self.tr(
                            f"Previewing uninstall for {preview.display_name}..."
                            if dry_run
                            else f"Uninstalling {preview.display_name} ({source.upper()})..."
                        ),
                        cancellable=(dry_run or not preview.requires_admin),
                    )

            self._start_worker(
                lambda token, _emit: self.controller.preview_uninstall(
                    source, app_id, token=token
                ),
                _done,
                status_text=self.tr(f"Building uninstall preview for {app_id}..."),
            )

        def _build_cleaner_page(self) -> QWidget:
            page = QWidget()
            layout = QVBoxLayout(page)
            self.cleaner_stage_label = QLabel(self.tr("Stage 1 of 3: Scan for cleanable items"))
            layout.addWidget(self.cleaner_stage_label)

            top_row = QHBoxLayout()
            self.cleaner_browser_opt = QCheckBox(
                self.tr("Include browser web caches — Firefox, Chrome, Chromium, Brave (APT/Snap/Flatpak)")
            )
            select_all_btn = QPushButton(self.tr("Select All"))
            select_all_btn.clicked.connect(lambda: self._set_cleaner_checks(True))
            select_none_btn = QPushButton(self.tr("Select None"))
            select_none_btn.clicked.connect(lambda: self._set_cleaner_checks(False))
            scan_btn = QPushButton(self.tr("Scan System"))
            scan_btn.clicked.connect(self._scan_cleaner)
            top_row.addWidget(self.cleaner_browser_opt)
            top_row.addStretch(1)
            top_row.addWidget(select_all_btn)
            top_row.addWidget(select_none_btn)
            top_row.addWidget(scan_btn)
            layout.addLayout(top_row)

            self.cleaner_table = QTableWidget(0, 4)
            self.cleaner_table.setHorizontalHeaderLabels(
                [self.tr("Category"), self.tr("Item"), self.tr("Size"), self.tr("Impact")]
            )
            self.cleaner_table.horizontalHeader().setSectionResizeMode(
                3, QHeaderView.ResizeMode.Stretch
            )
            self.cleaner_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            layout.addWidget(self.cleaner_table)

            bottom_row = QHBoxLayout()
            execute_btn = QPushButton(self.tr("Execute Selected"))
            execute_btn.clicked.connect(self._execute_cleaner)
            self.cleaner_cancel_btn = QPushButton(self.tr("Cancel"))
            self.cleaner_cancel_btn.setProperty("kubukit_allow_while_busy", True)
            self.cleaner_cancel_btn.clicked.connect(self._cancel_active_job)
            bottom_row.addStretch(1)
            bottom_row.addWidget(self.cleaner_cancel_btn)
            bottom_row.addWidget(execute_btn)
            layout.addLayout(bottom_row)
            return page

        def _scan_cleaner(self) -> None:
            include_browser = self.cleaner_browser_opt.isChecked()

            def _done(candidates: list[Any]) -> None:
                self.cleaner_table.setRowCount(len(candidates))
                for idx, item in enumerate(candidates):
                    cat_item = QTableWidgetItem(item.category)
                    cat_item.setFlags(cat_item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                    cat_item.setCheckState(Qt.CheckState.Checked)
                    cat_item.setData(Qt.ItemDataRole.UserRole, item.id)
                    self.cleaner_table.setItem(idx, 0, cat_item)
                    self.cleaner_table.setItem(idx, 1, QTableWidgetItem(item.id))
                    self.cleaner_table.setItem(idx, 2, QTableWidgetItem(format_bytes(item.size_bytes)))
                    self.cleaner_table.setItem(idx, 3, QTableWidgetItem(item.impact_note))
                total = sum(item.size_bytes for item in candidates)
                self.cleaner_table.resizeColumnToContents(0)
                self.cleaner_table.resizeColumnToContents(1)
                self.cleaner_table.resizeColumnToContents(2)
                self.cleaner_stage_label.setText(
                    self.tr(
                        f"Stage 2 of 3: Preview {len(candidates)} item(s) "
                        f"({format_bytes(total)} reclaimable)"
                    )
                )
                self.statusBar().showMessage(
                    self.tr(f"Found {len(candidates)} cleanable item(s).")
                )

            self._start_worker(
                lambda token, _emit: self.controller.scan_cleaner(
                    include_browser_cache=include_browser, token=token
                ),
                _done,
                status_text=self.tr("Scanning system and browser caches..."),
            )

        def _set_cleaner_checks(self, checked: bool) -> None:
            state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
            for idx in range(self.cleaner_table.rowCount()):
                item = self.cleaner_table.item(idx, 0)
                if item is not None:
                    item.setCheckState(state)

        def _execute_cleaner(self) -> None:
            selected_ids: list[str] = []
            for idx in range(self.cleaner_table.rowCount()):
                item = self.cleaner_table.item(idx, 0)
                if item is not None and item.checkState() == Qt.CheckState.Checked:
                    selected_ids.append(str(item.data(Qt.ItemDataRole.UserRole)))
            if not selected_ids:
                QMessageBox.information(
                    self, self.tr("Safe Cleaner"), self.tr("Select at least one item to clean.")
                )
                return

            preview = self.controller.preview_cleaner(selected_ids)
            dry_run = self._is_dry_run()
            self.cleaner_stage_label.setText(
                self.tr(
                    f"Stage 3 of 3: Cleaning {len(preview.candidates)} item(s) "
                    f"({format_bytes(preview.total_bytes)})"
                )
            )
            self._start_worker(
                lambda token, emit: self.controller.execute_cleaner(
                    dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr("Safe Cleaner finished."),
                    refresh_cb=self._scan_cleaner,
                    show_dialog=True,
                ),
                status_text=self.tr(
                    "Previewing cleanup..." if dry_run else "Cleaning selected items..."
                ),
                cancellable=dry_run,
            )

        def _cancel_active_job(self) -> None:
            if self._active_worker is None:
                return
            if not self._active_job_cancellable:
                self.statusBar().showMessage(
                    self.tr(
                        "This system package transaction cannot be safely cancelled; "
                        "please wait for completion."
                    ),
                    4000,
                )
                return
            self._active_worker.cancel()
            self.task_cancel_btn.setEnabled(False)
            self.task_cancel_btn.setText(self.tr("Cancelling..."))
            if hasattr(self, "cleaner_cancel_btn"):
                self.cleaner_cancel_btn.setEnabled(False)
            self.task_progress_label.setText(self.tr("Cancelling task..."))
            self.statusBar().showMessage(self.tr("Cancelling task..."))

        def _build_backup_page(self) -> QWidget:
            page = QWidget()
            layout = QVBoxLayout(page)

            snap_box = QGroupBox(self.tr("System Snapshot Tools (Timeshift && Snapper)"))
            snap_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            snap_vbox = QVBoxLayout(snap_box)
            self.snapshot_status_label = _make_info_label(
                self.tr(
                    "Click 'Detect Snapshot Tools' to check root filesystem (ext4 vs Btrfs @/@home) "
                    "and Timeshift / Snapper readiness."
                )
            )
            snap_vbox.addWidget(self.snapshot_status_label)

            self.snapshot_allow_non_btrfs = QCheckBox(
                self.tr("Allow Snapper on non-Btrfs root (only if using a secondary Btrfs drive)")
            )
            snap_vbox.addWidget(self.snapshot_allow_non_btrfs)

            snap_row = QHBoxLayout()
            detect_btn = QPushButton(self.tr("Detect Snapshot Tools"))
            detect_btn.clicked.connect(self._detect_snapshots)
            self.snapshot_tool_combo = QComboBox()
            self.snapshot_tool_combo.addItem(
                self.tr("Timeshift — Recommended for ext4 (RSYNC) & Btrfs (@/@home)"),
                "timeshift",
            )
            self.snapshot_tool_combo.addItem(
                self.tr("Snapper + Btrfs Assistant (Btrfs only)"),
                "snapper",
            )
            self.snapshot_tool_combo.currentIndexChanged.connect(
                self._sync_snapshot_install_button
            )
            self.install_snap_btn = QPushButton(self.tr("Install Snapshot Tool"))
            self.install_snap_btn.clicked.connect(self._install_snapshot_tool)
            snap_row.addWidget(detect_btn)
            snap_row.addWidget(self.snapshot_tool_combo, 1)
            snap_row.addWidget(self.install_snap_btn)
            snap_vbox.addLayout(snap_row)

            snap_launch_row = QHBoxLayout()
            self.open_timeshift_btn = QPushButton(self.tr("Open Timeshift"))
            self.open_timeshift_btn.setProperty("kubukit_allow_while_busy", True)
            self.open_timeshift_btn.clicked.connect(self._open_timeshift_with_space_guard)
            self.open_btrfs_assistant_btn = QPushButton(self.tr("Open Btrfs Assistant"))
            self.open_btrfs_assistant_btn.setProperty("kubukit_allow_while_busy", True)
            self.open_btrfs_assistant_btn.clicked.connect(
                lambda: self._open_kde_tool("btrfs-assistant")
            )
            snap_launch_row.addWidget(self.open_timeshift_btn)
            snap_launch_row.addWidget(self.open_btrfs_assistant_btn)
            snap_launch_row.addStretch(1)
            snap_vbox.addLayout(snap_launch_row)
            layout.addWidget(snap_box)

            bundle_box = QGroupBox(self.tr("Package && Dotfile Metadata Backup (JSON)"))
            bundle_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            bundle_vbox = QVBoxLayout(bundle_box)
            self.backup_details_label = _make_info_label(
                self.tr(
                    "Export installed APT/Flatpak/Snap lists and dotfile hashes to JSON, "
                    "inspect an existing bundle, or preview missing packages before restoring."
                )
            )
            bundle_vbox.addWidget(self.backup_details_label)
            row = QHBoxLayout()
            export_btn = QPushButton(self.tr("Export Backup JSON..."))
            export_btn.clicked.connect(self._export_backup)
            inspect_btn = QPushButton(self.tr("Inspect Backup JSON..."))
            inspect_btn.clicked.connect(self._inspect_backup)
            preview_restore_btn = QPushButton(self.tr("Preview Restore Diff..."))
            preview_restore_btn.clicked.connect(self._preview_restore_backup)
            row.addWidget(export_btn)
            row.addWidget(inspect_btn)
            row.addWidget(preview_restore_btn)
            row.addStretch(1)
            bundle_vbox.addLayout(row)
            layout.addWidget(bundle_box)
            layout.addStretch(1)
            return _wrap_scroll(page)

        def _sync_snapshot_install_button(self) -> None:
            if not hasattr(self, "install_snap_btn") or self._latest_snapshot_readiness is None:
                return
            tool = str(self.snapshot_tool_combo.currentData())
            r = self._latest_snapshot_readiness
            installed = (
                r.timeshift_installed if tool == "timeshift" else r.snapper_installed
            )
            if installed:
                self.install_snap_btn.setText(self.tr(f"Verify / Update {tool.title()}"))
            else:
                self.install_snap_btn.setText(self.tr("Install Snapshot Tool"))

        def _detect_snapshots(self) -> None:
            def _done(readiness: Any) -> None:
                self._latest_snapshot_readiness = readiness
                warnings_block = (
                    "\n" + "\n".join(f"! {w}" for w in readiness.warnings)
                    if readiness.warnings
                    else ""
                )
                tips_block = (
                    "\n" + "\n".join(f"Tip: {t}" for t in readiness.tips)
                    if readiness.tips
                    else ""
                )
                ts_target_line = ""
                if readiness.timeshift_configured:
                    if readiness.timeshift_target_mount and readiness.timeshift_target_free_bytes is not None:
                        free_gib = readiness.timeshift_target_free_bytes / (1024**3)
                        space_tag = "OK" if readiness.timeshift_rsync_space_safe else "LOW SPACE WARNING"
                        ts_target_line = (
                            f"\nTimeshift target: {readiness.timeshift_target_mount} "
                            f"({free_gib:.1f} GiB free — {space_tag})"
                        )
                    elif readiness.timeshift_target_mount is None:
                        ts_target_line = "\nTimeshift target: configured drive not mounted"
                _set_multiline_text(
                    self.snapshot_status_label,
                    self.tr(
                        f"{readiness.summary}\n"
                        f"Timeshift: {'INSTALLED' if readiness.timeshift_installed else 'not installed'} | "
                        f"Snapper: {'INSTALLED' if readiness.snapper_installed else 'not installed'} | "
                        f"Btrfs Assistant: {'INSTALLED' if readiness.btrfs_assistant_installed else 'not installed'}"
                        f"{ts_target_line}"
                        f"{warnings_block}"
                        f"{tips_block}"
                    ),
                )
                rec_idx = self.snapshot_tool_combo.findData(readiness.recommended_tool)
                if rec_idx >= 0:
                    self.snapshot_tool_combo.setCurrentIndex(rec_idx)
                self._sync_snapshot_install_button()
                self.open_timeshift_btn.setEnabled(bool(readiness.timeshift_installed))
                self.open_btrfs_assistant_btn.setEnabled(
                    bool(readiness.btrfs_assistant_installed)
                )
                self.statusBar().showMessage(self.tr("Snapshot tools and filesystem checked."))

            self._start_worker(
                lambda token, _emit: self.controller.load_snapshot_readiness(token=token),
                _done,
                status_text=self.tr("Inspecting filesystem and Timeshift/Snapper readiness..."),
            )

        def _open_timeshift_with_space_guard(self) -> None:
            r = self._latest_snapshot_readiness
            if r is not None and not r.timeshift_rsync_space_safe:
                free_bytes = (
                    r.timeshift_target_free_bytes
                    if r.timeshift_target_free_bytes is not None
                    else r.root_free_bytes
                )
                target = r.timeshift_target_mount or "/"
                free_str = f"{free_bytes / (1024**3):.1f} GiB" if free_bytes is not None else "low"
                reply = QMessageBox.warning(
                    self,
                    self.tr("Low Disk Space Warning — Timeshift RSYNC"),
                    self.tr(
                        f"Your Timeshift RSYNC target ({target}) currently has only {free_str} "
                        "free (< 30 GiB / 20%).\n\n"
                        "Creating a Timeshift RSYNC snapshot on a low-space ext4 root partition "
                        "can fill '/' to 0 B and prevent Kubuntu from booting.\n\n"
                        "Recommended: select an external ext4 drive in Timeshift Settings or "
                        "free up disk space first. Open Timeshift anyway?"
                    ),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if reply != QMessageBox.StandardButton.Yes:
                    return
            self._open_kde_tool("timeshift")

        def _install_snapshot_tool(self) -> None:
            tool = str(self.snapshot_tool_combo.currentData())
            dry_run = self._is_dry_run()
            allow_non_btrfs = self.snapshot_allow_non_btrfs.isChecked()
            if not dry_run and self._latest_snapshot_readiness is not None:
                r = self._latest_snapshot_readiness
                already = (
                    r.timeshift_installed if tool == "timeshift" else r.snapper_installed
                )
                if already and not self._confirm_already_installed(
                    self.tr(f"{tool.title()} Already Installed"),
                    self.tr(
                        f"{tool.title()} is already installed on this system.\n\n"
                        "Do you want to verify packages and check for updates?"
                    ),
                ):
                    return
            self._start_worker(
                lambda token, emit: self.controller.install_snapshot_tool(
                    tool,
                    allow_non_btrfs=allow_non_btrfs,
                    dry_run=dry_run,
                    token=token,
                    on_event=emit,
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr(f"{tool.title()} installation processed."),
                    refresh_cb=self._detect_snapshots,
                    show_dialog=True,
                ),
                status_text=self.tr(
                    f"Previewing {tool.title()} installation..."
                    if dry_run
                    else f"Installing {tool.title()} via APT (may take 1-2 minutes)..."
                ),
                cancellable=dry_run,
            )

        def _export_backup(self) -> None:
            dest, _ = QFileDialog.getSaveFileName(
                self,
                self.tr("Export KubuKit Backup"),
                "kubukit-backup.json",
                self.tr("JSON Files (*.json)"),
            )
            if not dest:
                return
            self._start_worker(
                lambda token, emit: self.controller.export_backup(
                    Path(dest), dry_run=False, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events, self.tr(f"Backup exported to {dest}.")
                ),
                status_text=self.tr(f"Exporting backup bundle to {Path(dest).name}..."),
            )

        def _inspect_backup(self) -> None:
            src, _ = QFileDialog.getOpenFileName(
                self,
                self.tr("Select KubuKit Backup JSON"),
                "",
                self.tr("JSON Files (*.json)"),
            )
            if not src:
                return

            def _done(bundle: Any) -> None:
                counts = ", ".join(
                    f"{key.upper()}={len(pkgs)}" for key, pkgs in bundle.packages.items()
                )
                _set_multiline_text(
                    self.backup_details_label,
                    self.tr(
                        f"Bundle: {src}\n"
                        f"Created: {bundle.created_at} (host: {bundle.hostname})\n"
                        f"Packages: {counts}\n"
                        f"Dotfile references: {len(bundle.dotfiles)}"
                    ),
                )
                self.statusBar().showMessage(self.tr("Backup bundle inspected."))

            self._start_worker(
                lambda token, _emit: self.controller.inspect_backup(Path(src), token=token),
                _done,
                status_text=self.tr("Inspecting backup bundle..."),
            )

        def _preview_restore_backup(self) -> None:
            src, _ = QFileDialog.getOpenFileName(
                self,
                self.tr("Select Backup JSON to Preview Restore Diff"),
                "",
                self.tr("JSON Files (*.json)"),
            )
            if not src:
                return

            def _done(events: list[ProgressEvent]) -> None:
                detail_ev = next((ev for ev in reversed(events) if ev.payload), None)
                payload = detail_ev.payload if detail_ev else {}
                missing = payload.get("packages_to_install", {})
                warnings = payload.get("warnings", [])
                lines = [
                    f"Dry-run restore plan for {Path(src).name}:",
                    f"Missing APT ({len(missing.get('apt', []))}): {', '.join(missing.get('apt', [])[:15]) or 'none'}",
                    f"Missing Flatpak ({len(missing.get('flatpak', []))}): {', '.join(missing.get('flatpak', [])[:15]) or 'none'}",
                    f"Missing Snap ({len(missing.get('snap', []))}): {', '.join(missing.get('snap', [])[:15]) or 'none'}",
                ]
                for warn in warnings:
                    lines.append(f"! {warn}")
                _set_multiline_text(self.backup_details_label, "\n".join(lines))
                self.statusBar().showMessage(self.tr("Restore diff preview ready."))

            self._start_worker(
                lambda token, emit: self.controller.preview_restore_backup(
                    Path(src), dry_run=True, token=token, on_event=emit
                ),
                _done,
                status_text=self.tr("Comparing backup bundle with installed packages..."),
            )

        def _build_settings_page(self) -> QWidget:
            page = QWidget()
            cfg = self.controller.get_config()
            form = QFormLayout(page)
            self.cfg_trash = QCheckBox(self.tr("Use Trash-first Safe Deep-Clean"))
            self.cfg_trash.setChecked(cfg.trash_first_deep_clean)
            self.cfg_browser = QCheckBox(self.tr("Include browser caches by default"))
            self.cfg_browser.setChecked(cfg.enable_browser_cache_clean)
            self.cfg_dry_run = QCheckBox(
                self.tr("Enable dry-run mode by default in CLI (GUI always starts in Dry-Run Mode)")
            )
            self.cfg_dry_run.setChecked(cfg.default_dry_run)

            self.cfg_backup_dir = QLineEdit(cfg.custom_backup_dir or "")
            self.cfg_backup_dir.setPlaceholderText(
                self.tr("Optional absolute or ~/ backup directory path (blank = default XDG)")
            )

            save_btn = QPushButton(self.tr("Save Settings"))
            save_btn.clicked.connect(self._save_settings)

            form.addRow(self.cfg_trash)
            form.addRow(self.cfg_browser)
            form.addRow(self.cfg_dry_run)
            form.addRow(self.tr("Custom backup directory:"), self.cfg_backup_dir)
            form.addRow(save_btn)
            return _wrap_scroll(page)

        def _save_settings(self) -> None:
            current = self.controller.get_config()
            raw_backup_dir = self.cfg_backup_dir.text().strip() or None
            updated = KubuKitConfig(
                schema_version=current.schema_version,
                trash_first_deep_clean=self.cfg_trash.isChecked(),
                enable_browser_cache_clean=self.cfg_browser.isChecked(),
                auto_backup_before_major_ops=False,
                persist_battery_charging_mode=current.persist_battery_charging_mode,
                default_dry_run=self.cfg_dry_run.isChecked(),
                auto_check_updates=current.auto_check_updates,
                audit_log_retention_limit=current.audit_log_retention_limit,
                default_output_format=current.default_output_format,
                preferred_charging_mode=current.preferred_charging_mode,
                preferred_performance_profile=current.preferred_performance_profile,
                custom_backup_dir=raw_backup_dir,
            )
            self._start_worker(
                lambda token, emit: self.controller.save_config(
                    updated, dry_run=False, token=token, on_event=emit
                ),
                lambda _events: self.statusBar().showMessage(self.tr("Settings saved.")),
                status_text=self.tr("Saving configuration..."),
            )

        def _build_updates_page(self) -> QWidget:
            page = QWidget()
            layout = QVBoxLayout(page)

            installed_ver = self.controller.get_installed_version()
            parsed = parse_semver(installed_ver) or (1, 0, 0)
            target_lts = lts_version_for_major(parsed[0])

            upd_box = QGroupBox(self.tr("App Version && GitHub Updates"))
            upd_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            upd_vbox = QVBoxLayout(upd_box)
            self.updates_status_label = _make_info_label(
                self.tr(
                    f"Installed version: v{installed_ver} "
                    f"(Kubuntu {target_lts} LTS series — v{parsed[0]}.x.x)\n"
                    "Status: Not checked yet.\n"
                    "Read-only GitHub Releases check (zero telemetry, cached 24h, silent offline)."
                )
            )
            upd_vbox.addWidget(self.updates_status_label)

            self.updates_auto_check = QCheckBox(
                self.tr("Automatically check GitHub Releases for updates on startup (once per 24h)")
            )
            self.updates_auto_check.setChecked(self.controller.get_config().auto_check_updates)
            self.updates_auto_check.toggled.connect(self._on_auto_check_updates_toggled)
            upd_vbox.addWidget(self.updates_auto_check)

            upd_btn_row = QHBoxLayout()
            self.updates_install_btn = QPushButton(self.tr("Download && Install Update"))
            self.updates_install_btn.setEnabled(False)
            self.updates_install_btn.clicked.connect(self._install_app_update)
            self.updates_check_btn = QPushButton(self.tr("Check for Updates Now"))
            self.updates_check_btn.clicked.connect(lambda: self._check_updates_interactive(force=True))
            self.updates_open_release_btn = QPushButton(self.tr("Open Release Page"))
            self.updates_open_release_btn.setProperty("kubukit_allow_while_busy", True)
            self.updates_open_release_btn.clicked.connect(self._open_latest_release_url)
            self.updates_copy_apt_btn = QPushButton(self.tr("Copy APT Install Command"))
            self.updates_copy_apt_btn.setProperty("kubukit_allow_while_busy", True)
            self.updates_copy_apt_btn.clicked.connect(self._copy_update_apt_command)
            upd_btn_row.addWidget(self.updates_install_btn)
            upd_btn_row.addWidget(self.updates_check_btn)
            upd_btn_row.addWidget(self.updates_open_release_btn)
            upd_btn_row.addWidget(self.updates_copy_apt_btn)
            upd_btn_row.addStretch(1)
            upd_vbox.addLayout(upd_btn_row)
            layout.addWidget(upd_box)

            notes_box = QGroupBox(self.tr("Latest Release Notes"))
            notes_vbox = QVBoxLayout(notes_box)
            self.updates_notes_view = QPlainTextEdit()
            self.updates_notes_view.setReadOnly(True)
            self.updates_notes_view.setMinimumHeight(160)
            self.updates_notes_view.setPlainText(
                self.tr(
                    "Click 'Check for Updates Now' to fetch the latest release notes "
                    "for your Kubuntu LTS series from GitHub."
                )
            )
            notes_vbox.addWidget(self.updates_notes_view)
            layout.addWidget(notes_box, 1)

            about_box = QGroupBox(self.tr("About KubuKit"))
            about_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            about_vbox = QVBoxLayout(about_box)
            about_label = _make_info_label(
                self.tr(
                    f"KubuKit v{installed_ver} — Native KDE Plasma 6 System Management Suite "
                    f"for Kubuntu {target_lts} LTS (Wayland-first).\n"
                    "Release series align with Kubuntu LTS generations (v1.x.x -> 26.04 LTS, "
                    "v2.x.x -> 28.04 LTS). Updates are never installed automatically without "
                    "your approval.\n"
                    "License: GNU General Public License v3.0 or later (GPL-3.0-or-later)."
                )
            )
            about_vbox.addWidget(about_label)
            links_row = QHBoxLayout()
            for label, url in (
                ("GitHub Repository", GITHUB_REPO_URL),
                ("All Releases", GITHUB_RELEASES_PAGE_URL),
                ("Report a Bug", GITHUB_ISSUES_URL),
            ):
                link_btn = QPushButton(self.tr(label))
                link_btn.setProperty("kubukit_allow_while_busy", True)
                link_btn.clicked.connect(lambda _checked=False, target=url: self._open_github_link(target))
                links_row.addWidget(link_btn)
            copy_summary_btn = QPushButton(self.tr("Copy Safe System Summary"))
            copy_summary_btn.setToolTip(
                self.tr(
                    "Copies a privacy-sanitized system summary (no usernames, IPs, or hostnames) "
                    "ready to paste into GitHub bug reports."
                )
            )
            copy_summary_btn.clicked.connect(self._copy_safe_system_summary)
            links_row.addWidget(copy_summary_btn)
            links_row.addStretch(1)
            about_vbox.addLayout(links_row)
            layout.addWidget(about_box)

            return _wrap_scroll(page)

        def _open_updates_tab(self) -> None:
            for idx, item in enumerate(SIDEBAR_PAGES):
                if item.id == "updates":
                    self.sidebar.setCurrentRow(idx)
                    return

        def _apply_update_result(self, res: Any) -> None:
            self._latest_update_result = res
            if res.update_available and res.latest_version:
                self.status_version_btn.setText(self.tr(f"Update available: v{res.latest_version}"))
                self.status_version_btn.setToolTip(
                    self.tr(
                        f"KubuKit v{res.latest_version} is available (installed: v{res.current_version}). "
                        "Click to open Updates & About."
                    )
                )
                self.updates_install_btn.setText(
                    self.tr(f"Download && Install v{res.latest_version}")
                )
                self.updates_install_btn.setEnabled(True)
            else:
                self.status_version_btn.setText(self.tr(f"v{res.current_version}"))
                self.status_version_btn.setToolTip(
                    self.tr(f"{res.summary} Click to open Updates & About.")
                )
                self.updates_install_btn.setText(self.tr("Download && Install Update"))
                self.updates_install_btn.setEnabled(False)

            host_line = (
                f"Host OS: Kubuntu {res.host_os_version} LTS "
                f"(auto-aligned to v{res.target_major}.x.x series)"
                if res.host_os_version
                else f"Target series: Kubuntu {res.target_lts} LTS (v{res.target_major}.x.x)"
            )
            lines = [
                (
                    f"Installed version: v{res.current_version} | {host_line}"
                ),
                f"Status: {res.summary}",
            ]
            if res.checked_at:
                cache_note = " (from 24h local cache)" if res.from_cache else " (live GitHub check)"
                lines.append(f"Last checked: {res.checked_at}{cache_note}")
            if res.update_available:
                lines.append(
                    "1-click update verifies SHA-256 checksums via PolicyKit daemon and "
                    "automatically deletes downloaded .deb and SHA256SUMS.txt files."
                )
            if res.next_major_version and res.next_major_lts:
                lines.append(
                    f"Note: v{res.next_major_version} for Kubuntu {res.next_major_lts} LTS "
                    "is also published on GitHub Releases (stay on your current series until "
                    f"upgrading OS to {res.next_major_lts} LTS)."
                )
            _set_multiline_text(self.updates_status_label, "\n".join(lines))

            if res.release_notes or res.release_title:
                header = res.release_title or f"KubuKit v{res.latest_version or res.current_version}"
                pub = f"Published: {res.published_at}\n" if res.published_at else ""
                body = res.release_notes or self.tr("No release notes provided for this tag.")
                self.updates_notes_view.setPlainText(f"{header}\n{pub}\n{body}")
            elif res.status == "offline":
                self.updates_notes_view.setPlainText(
                    self.tr(
                        "Unable to reach GitHub Releases right now (offline or rate-limited).\n"
                        "You can retry anytime by clicking 'Check for Updates Now'."
                    )
                )

        def _start_silent_startup_update_check(self) -> None:
            if self._closing or not self.isVisible():
                return
            if not self.controller.get_config().auto_check_updates:
                return
            if self._bg_update_worker is not None and self._bg_update_worker.isRunning():
                return

            bg_worker = AsyncJobWorker(
                lambda token, _emit: self.controller.check_app_updates(
                    force=False, allow_network=True, token=token
                ),
                parent=self,
            )
            self._bg_update_worker = bg_worker

            def _on_bg_done() -> None:
                res = bg_worker.result_value
                bg_worker.deleteLater()
                if self._bg_update_worker is bg_worker:
                    self._bg_update_worker = None
                if self._closing or res is None:
                    return
                self._apply_update_result(res)

            bg_worker.finished.connect(_on_bg_done)
            bg_worker.start()

        def _refresh_updates_page(self) -> None:
            allow_net = self.controller.get_config().auto_check_updates
            if self._latest_update_result is not None and self._latest_update_result.status != "not_checked":
                self._apply_update_result(self._latest_update_result)
                return
            self._check_updates_interactive(force=False, allow_network=allow_net)

        def _check_updates_interactive(
            self,
            *,
            force: bool = True,
            allow_network: bool = True,
        ) -> None:
            def _done(res: Any) -> None:
                self._apply_update_result(res)
                self.statusBar().showMessage(res.summary)

            self._start_worker(
                lambda token, _emit: self.controller.check_app_updates(
                    force=force, allow_network=allow_network, token=token
                ),
                _done,
                status_text=self.tr("Checking GitHub Releases for KubuKit updates..."),
            )

        def _on_auto_check_updates_toggled(self, enabled: bool) -> None:
            self._start_worker(
                lambda token, _emit: self.controller.set_auto_check_updates(enabled, token=token),
                lambda _path: self.statusBar().showMessage(
                    self.tr(
                        "Automatic GitHub update check enabled (once per 24h)."
                        if enabled
                        else "Automatic GitHub update check disabled."
                    )
                ),
                status_text=self.tr("Saving update preference..."),
            )

        def _install_app_update(self) -> None:
            res = self._latest_update_result
            if res is None or not res.update_available or not res.latest_version:
                QMessageBox.information(
                    self,
                    self.tr("KubuKit Updates"),
                    self.tr("No compatible update is currently available. Click 'Check for Updates Now' first."),
                )
                return

            target_ver = res.latest_version
            dry_run = self._is_dry_run()
            if not dry_run:
                answer = QMessageBox.question(
                    self,
                    self.tr(f"Download & Install KubuKit v{target_ver}"),
                    self.tr(
                        f"Download and install KubuKit v{target_ver} (Kubuntu {res.target_lts} LTS)?\n\n"
                        "• Downloads official .deb + SHA256SUMS.txt from GitHub Releases\n"
                        "• Verifies SHA-256 checksum, package metadata, and Kubuntu LTS compatibility\n"
                        "• Installs via PolicyKit daemon (administrator password required)\n"
                        "• Automatically deletes all downloaded temporary files afterward"
                    ),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.Yes,
                )
                if answer != QMessageBox.StandardButton.Yes:
                    return

            def _on_installed(events: list[ProgressEvent]) -> None:
                detail_event = next(
                    (ev for ev in reversed(events) if ev.payload),
                    events[-1] if events else None,
                )
                payload = detail_event.payload if detail_event is not None else {}
                message = (
                    detail_event.message
                    if detail_event is not None
                    else self.tr(f"KubuKit v{target_ver} update processed.")
                )
                if payload.get("ok") is False or bool(payload.get("dry_run", False)):
                    self._report_job_result(events, message, show_dialog=True)
                    return

                self.statusBar().showMessage(message)
                restart_ans = QMessageBox.question(
                    self,
                    self.tr("Update Installed — Restart KubuKit?"),
                    self.tr(
                        f"{message}\n\n"
                        "Restart KubuKit now to load the newly installed version?"
                    ),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.Yes,
                )
                if restart_ans == QMessageBox.StandardButton.Yes:
                    try:
                        self.controller.launch_fresh_gui()
                        self.close()
                    except OSError as exc:
                        QMessageBox.warning(self, self.tr("Restart KubuKit"), str(exc))

            self._start_worker(
                lambda token, emit: self.controller.install_app_update(
                    target_ver, dry_run=dry_run, token=token, on_event=emit
                ),
                _on_installed,
                status_text=self.tr(
                    f"Previewing KubuKit v{target_ver} self-update..."
                    if dry_run
                    else f"Downloading, verifying SHA-256, and installing KubuKit v{target_ver}..."
                ),
                cancellable=dry_run,
            )

        def _open_github_link(self, url: str) -> None:
            try:
                opened = self.controller.open_external_url(url)
                self.statusBar().showMessage(self.tr(f"Opened {opened}"))
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, self.tr("Open Link"), str(exc))

        def _open_latest_release_url(self) -> None:
            url = (
                self._latest_update_result.release_url
                if self._latest_update_result is not None
                else GITHUB_RELEASES_PAGE_URL
            )
            self._open_github_link(url)

        def _copy_update_apt_command(self) -> None:
            cmd = (
                self._latest_update_result.apt_install_command
                if self._latest_update_result is not None
                else f"sudo apt install ./kubukit_{self.controller.get_installed_version()}-1_all.deb"
            )
            clipboard = QApplication.clipboard()
            if clipboard is not None:
                clipboard.setText(cmd)
            self.statusBar().showMessage(self.tr(f"Copied: {cmd}"))

        def _copy_safe_system_summary(self) -> None:
            def _done(summary_md: str) -> None:
                clipboard = QApplication.clipboard()
                if clipboard is not None:
                    clipboard.setText(summary_md)
                self.statusBar().showMessage(
                    self.tr("Copied privacy-sanitized system summary to clipboard.")
                )
                QMessageBox.information(
                    self,
                    self.tr("System Summary Copied"),
                    self.tr(
                        "Copied a privacy-sanitized system summary (usernames, paths, hostnames, "
                        "IPs, and MAC addresses stripped) to your clipboard:\n\n"
                        f"{summary_md}"
                    ),
                )

            self._start_worker(
                lambda token, _emit: self.controller.build_safe_system_summary(token=token),
                _done,
                status_text=self.tr("Building privacy-sanitized system summary..."),
            )

        def _build_gpu_media_page(self) -> QWidget:
            page = QWidget()
            layout = QVBoxLayout(page)
            self.gpu_status_label = _make_info_label(
                self.tr("Click 'Inspect GPU & VA-API' to detect graphics hardware, OBS, and codecs.")
            )
            layout.addWidget(self.gpu_status_label)

            driver_box = QGroupBox(self.tr("GPU Driver Switcher (NVIDIA / Nouveau)"))
            driver_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            driver_layout = QHBoxLayout(driver_box)
            self.gpu_driver_combo = QComboBox()
            for flavor in ("nouveau", "nvidia-open", "nvidia-proprietary"):
                self.gpu_driver_combo.addItem(flavor, flavor)
            self.gpu_driver_combo.currentIndexChanged.connect(self._sync_gpu_media_buttons)
            inspect_btn = QPushButton(self.tr("Inspect GPU && VA-API"))
            inspect_btn.clicked.connect(self._refresh_gpu_media)
            self.switch_driver_btn = QPushButton(self.tr("Switch Driver"))
            self.switch_driver_btn.clicked.connect(self._switch_gpu_driver)
            driver_layout.addWidget(inspect_btn)
            driver_layout.addWidget(self.gpu_driver_combo)
            driver_layout.addWidget(self.switch_driver_btn)
            layout.addWidget(driver_box)

            vaapi_box = QGroupBox(self.tr("Hardware Video Acceleration (Intel / NVIDIA VA-API && OBS)"))
            vaapi_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            vaapi_vbox = QVBoxLayout(vaapi_box)
            self.obs_status_label = _make_info_label(
                self.tr(
                    "Click 'Inspect GPU & VA-API' to check Intel/NVIDIA VA-API drivers, "
                    "video/render groups, and OBS Studio (APT / Flatpak)."
                )
            )
            vaapi_vbox.addWidget(self.obs_status_label)
            vaapi_row = QHBoxLayout()
            self.media_preset_combo = QComboBox()
            for label, preset_id in (
                ("Intel VA-API Gen 8+ (intel-media-va-driver-non-free)", "intel-modern"),
                ("Intel VA-API Legacy (i965-va-driver)", "intel-legacy"),
                ("NVIDIA VA-API Bridge (nvidia-vaapi-driver)", "nvidia-vaapi"),
            ):
                self.media_preset_combo.addItem(self.tr(label), preset_id)
            self.media_preset_combo.currentIndexChanged.connect(self._sync_gpu_media_buttons)
            self.install_vaapi_btn = QPushButton(self.tr("Install VA-API Driver"))
            self.install_vaapi_btn.clicked.connect(self._install_media_preset)
            vaapi_row.addWidget(self.media_preset_combo, 1)
            vaapi_row.addWidget(self.install_vaapi_btn)
            vaapi_vbox.addLayout(vaapi_row)
            layout.addWidget(vaapi_box)

            codecs_box = QGroupBox(
                self.tr("System Multimedia Codecs (Kubuntu Restricted Extras)")
            )
            codecs_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            codecs_vbox = QVBoxLayout(codecs_box)
            self.codecs_status_label = _make_info_label(
                self.tr(
                    "Status: Not checked yet.\n"
                    "Provides MP3, AAC, H.264/HEVC GStreamer plugins and common web fonts "
                    "(separate from Intel/NVIDIA GPU drivers; installs kubuntu-restricted-extras)."
                )
            )
            codecs_vbox.addWidget(self.codecs_status_label)
            codecs_row = QHBoxLayout()
            codecs_row.addStretch(1)
            self.install_codecs_btn = QPushButton(self.tr("Install Multimedia Codecs"))
            self.install_codecs_btn.clicked.connect(
                lambda: self._install_media_preset_by_id("ubuntu-codecs")
            )
            codecs_row.addWidget(self.install_codecs_btn)
            codecs_vbox.addLayout(codecs_row)
            layout.addWidget(codecs_box)

            browser_box = QGroupBox(self.tr("Browser Hardware Acceleration"))
            browser_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            browser_vbox = QVBoxLayout(browser_box)
            self.browser_status_label = _make_info_label(
                self.tr(
                    "Click 'Inspect GPU & VA-API' to check browser GPU/VA-API acceleration status."
                )
            )
            browser_vbox.addWidget(self.browser_status_label)
            browser_layout = QHBoxLayout()
            self.browser_combo = QComboBox()
            for name in ("firefox", "google-chrome", "chromium", "brave"):
                self.browser_combo.addItem(name, name)
            enable_btn = QPushButton(self.tr("Enable VA-API"))
            enable_btn.clicked.connect(lambda: self._run_browser_accel(reset=False))
            reset_btn = QPushButton(self.tr("Reset to Default"))
            reset_btn.clicked.connect(lambda: self._run_browser_accel(reset=True))
            browser_layout.addWidget(self.browser_combo)
            browser_layout.addWidget(enable_btn)
            browser_layout.addWidget(reset_btn)
            browser_vbox.addLayout(browser_layout)
            layout.addWidget(browser_box)

            mic_box = QGroupBox(
                self.tr("Built-in Microphone Clean DSP (PipeWire WebRTC — User-Space)")
            )
            mic_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            mic_vbox = QVBoxLayout(mic_box)
            self.mic_status_label = _make_info_label(
                self.tr(
                    "Fixes muffled/phase-inverted laptop mics, DC offset, fan rumble, echo, "
                    "and keyboard clicks system-wide via PipeWire WebRTC DSP (no admin password "
                    "required; reversible via Trash). Inspecting ALSA microphones..."
                )
            )
            mic_vbox.addWidget(self.mic_status_label)

            mic_src_row = QHBoxLayout()
            mic_src_row.addWidget(QLabel(self.tr("Input Mic:")))
            self.mic_source_combo = QComboBox()
            self.mic_source_combo.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            self.mic_source_combo.setMinimumContentsLength(22)
            self.mic_source_combo.addItem(self.tr("Auto-detect built-in ALSA mic"), None)
            mic_src_row.addWidget(self.mic_source_combo, 1)
            mic_vbox.addLayout(mic_src_row)

            mic_opt_row = QHBoxLayout()
            self.mic_channel_combo = QComboBox()
            self.mic_channel_combo.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            self.mic_channel_combo.setMinimumContentsLength(18)
            self.mic_channel_combo.addItem(
                self.tr("FL Only — Fix Stereo Phase Inversion (Recommended)"), "fl"
            )
            self.mic_channel_combo.addItem(
                self.tr("FR Only — Right Capsule Fallback"), "fr"
            )
            self.mic_channel_combo.addItem(
                self.tr("Standard Mono — Noise & Echo Cancel Only"), "auto"
            )
            self.mic_gain_combo = QComboBox()
            self.mic_gain_combo.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            self.mic_gain_combo.setMinimumContentsLength(14)
            self.mic_gain_combo.addItem(
                self.tr("28% Raw HW Gain (Disable Mic Boost — Recommended)"), 28
            )
            self.mic_gain_combo.addItem(self.tr("50% Raw HW Gain"), 50)
            self.mic_gain_combo.addItem(self.tr("Keep Current HW Gain"), None)
            mic_opt_row.addWidget(self.mic_channel_combo, 1)
            mic_opt_row.addWidget(self.mic_gain_combo, 1)
            mic_vbox.addLayout(mic_opt_row)

            mic_btn_row = QHBoxLayout()
            self.mic_enable_btn = QPushButton(self.tr("Enable Clean Mic DSP"))
            self.mic_enable_btn.clicked.connect(self._enable_clean_mic)
            self.mic_disable_btn = QPushButton(self.tr("Revert to Default Mic"))
            self.mic_disable_btn.clicked.connect(self._disable_clean_mic)
            mic_btn_row.addWidget(self.mic_enable_btn)
            mic_btn_row.addWidget(self.mic_disable_btn)
            mic_btn_row.addStretch(1)
            mic_vbox.addLayout(mic_btn_row)
            layout.addWidget(mic_box)

            offload_box = QGroupBox(self.tr("Per-App GPU Offload (Wayland)"))
            offload_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            offload_layout = QHBoxLayout(offload_box)
            self.offload_desktop_input = QLineEdit()
            self.offload_desktop_input.setPlaceholderText(
                self.tr("Desktop entry ID (e.g. com.obsproject.Studio.desktop or blender.desktop)")
            )
            self.offload_nvidia_env = QCheckBox(self.tr("NVIDIA PRIME env"))
            offload_enable_btn = QPushButton(self.tr("Enable Offload"))
            offload_enable_btn.clicked.connect(lambda: self._run_app_offload(reset=False))
            offload_reset_btn = QPushButton(self.tr("Reset"))
            offload_reset_btn.clicked.connect(lambda: self._run_app_offload(reset=True))
            offload_layout.addWidget(self.offload_desktop_input, 1)
            offload_layout.addWidget(self.offload_nvidia_env)
            offload_layout.addWidget(offload_enable_btn)
            offload_layout.addWidget(offload_reset_btn)
            layout.addWidget(offload_box)
            layout.addStretch(1)

            return _wrap_scroll(page)

        def _is_media_preset_installed(self, preset: str) -> bool:
            if self._latest_gpu_overview is None:
                return False
            media = self._latest_gpu_overview["media_status"]
            if preset == "intel-modern":
                return "intel-media-va-driver-non-free" in media.installed_intel_vaapi_packages
            if preset == "intel-legacy":
                return "i965-va-driver" in media.installed_intel_vaapi_packages
            if preset == "nvidia-vaapi":
                return bool(media.nvidia_vaapi_installed)
            if preset == "ubuntu-codecs":
                return bool(media.ubuntu_codecs_installed)
            return False

        def _sync_gpu_media_buttons(self) -> None:
            if self._latest_gpu_overview is None:
                return
            active_nv = self._latest_gpu_overview["active_nvidia_driver"]
            selected_flavor = str(self.gpu_driver_combo.currentData())
            if active_nv.has_nvidia_gpu and active_nv.active_flavor == selected_flavor:
                self.switch_driver_btn.setText(self.tr("Already Active (Re-verify)"))
            else:
                self.switch_driver_btn.setText(self.tr("Switch Driver"))

            selected_vaapi = str(self.media_preset_combo.currentData())
            if self._is_media_preset_installed(selected_vaapi):
                self.install_vaapi_btn.setText(self.tr("Verify / Update VA-API"))
            else:
                self.install_vaapi_btn.setText(self.tr("Install VA-API Driver"))

            if self._is_media_preset_installed("ubuntu-codecs"):
                self.install_codecs_btn.setText(self.tr("Verify / Update Codecs"))
            else:
                self.install_codecs_btn.setText(self.tr("Install Multimedia Codecs"))

        def _refresh_gpu_media(self) -> None:
            def _done(overview: dict[str, Any]) -> None:
                self._latest_gpu_overview = overview
                rec = overview["driver_recommendation"]
                active_nv = overview["active_nvidia_driver"]
                sb = overview["secure_boot"]
                media = overview["media_status"]
                gpus = overview["gpus"]
                gpu_text = ", ".join(f"{g.model} ({g.kernel_driver or 'none'})" for g in gpus)
                avail_pkgs = (
                    ", ".join(rec.ubuntu_drivers_packages)
                    if rec.ubuntu_drivers_packages
                    else "none reported"
                )
                intel_gpus = [g for g in gpus if g.vendor == "intel"]
                intel_gpu_line = ""
                if intel_gpus:
                    intel_drv = intel_gpus[0].kernel_driver or "none"
                    va_ver = f" | VA-API: {media.vaapi_driver_version}" if media.vaapi_driver_version else ""
                    intel_gpu_line = f"Active Intel GPU driver: {intel_drv}{va_ver}\n"
                _set_multiline_text(
                    self.gpu_status_label,
                    self.tr(
                        f"GPUs: {gpu_text or 'none detected'}\n"
                        f"{intel_gpu_line}"
                        f"Active NVIDIA driver: {active_nv.summary}\n"
                        f"Recommended NVIDIA driver: {rec.recommended_flavor.value}\n"
                        f"Available ubuntu-drivers: {avail_pkgs}\n"
                        f"Secure Boot: {'enabled' if sb.enabled else 'disabled'} — {sb.mok_notice}\n"
                        f"Media: {media.summary}"
                    ),
                )
                intel_rec = media.recommended_intel_driver or "none (no Intel GPU)"
                installed_intel = (
                    ", ".join(media.installed_intel_vaapi_packages)
                    if media.installed_intel_vaapi_packages
                    else "none"
                )
                if media.recommended_intel_driver:
                    rec_state = (
                        "INSTALLED"
                        if media.recommended_intel_driver in media.installed_intel_vaapi_packages
                        else "NOT INSTALLED"
                    )
                    intel_line = (
                        f"Installed Intel VA-API: {installed_intel} "
                        f"(Recommended: {intel_rec} — {rec_state})"
                    )
                else:
                    intel_line = f"Installed Intel VA-API: {installed_intel}"
                va_driver_line = (
                    f"Active VA-API driver: {media.vaapi_driver_version}"
                    if media.vaapi_driver_version
                    else "Active VA-API driver: not detected"
                )
                nv_vaapi_text = "installed" if media.nvidia_vaapi_installed else "not installed"
                codecs_state = "INSTALLED" if media.ubuntu_codecs_installed else "NOT INSTALLED"
                groups_text = (
                    "OK (video, render)"
                    if not media.missing_groups
                    else f"missing {', '.join(media.missing_groups)}"
                )
                obs_apt = "installed" if media.obs_apt_installed else "not installed"
                obs_fp = "installed" if media.obs_flatpak_installed else "not installed"
                obs_vaapi = (
                    "installed"
                    if media.obs_flatpak_vaapi_intel_installed
                    else "not installed"
                )
                _set_multiline_text(
                    self.obs_status_label,
                    self.tr(
                        f"{va_driver_line}\n"
                        f"{intel_line}\n"
                        f"NVIDIA VA-API Bridge (nvidia-vaapi-driver): {nv_vaapi_text}\n"
                        f"User groups: {groups_text}\n"
                        f"OBS Studio: APT ({obs_apt}) | Flatpak ({obs_fp}) | "
                        f"Flatpak VAAPI.Intel ({obs_vaapi})"
                    ),
                )
                _set_multiline_text(
                    self.codecs_status_label,
                    self.tr(
                        f"Status (kubuntu-restricted-extras / ubuntu-restricted-extras): {codecs_state}\n"
                        "Provides MP3, AAC, H.264/HEVC GStreamer plugins and common web fonts "
                        "(separate from Intel/NVIDIA GPU drivers)."
                    ),
                )
                target_flavor = (
                    active_nv.active_flavor
                    if active_nv.active_flavor in ("nouveau", "nvidia-open", "nvidia-proprietary")
                    else rec.recommended_flavor.value
                )
                combo_idx = self.gpu_driver_combo.findData(target_flavor)
                if combo_idx >= 0:
                    self.gpu_driver_combo.setCurrentIndex(combo_idx)

                if media.recommended_intel_driver == "intel-media-va-driver-non-free":
                    rec_preset = "intel-modern"
                elif media.recommended_intel_driver == "i965-va-driver":
                    rec_preset = "intel-legacy"
                elif media.nvidia_vaapi_recommended:
                    rec_preset = "nvidia-vaapi"
                else:
                    rec_preset = "intel-modern"
                preset_idx = self.media_preset_combo.findData(rec_preset)
                if preset_idx >= 0:
                    self.media_preset_combo.setCurrentIndex(preset_idx)

                browsers = overview.get("browser_statuses", [])
                if browsers:
                    installed_lines = [
                        f"- {b.browser} ({b.packaging}): {b.status.upper()} — {b.details}"
                        for b in browsers
                        if b.installed
                    ]
                    missing_names = [b.browser for b in browsers if not b.installed]
                    if missing_names:
                        installed_lines.append(f"Not installed: {', '.join(missing_names)}")
                    _set_multiline_text(self.browser_status_label, "\n".join(installed_lines))
                    first_installed = next((b.browser for b in browsers if b.installed), None)
                    if first_installed is not None:
                        b_idx = self.browser_combo.findData(first_installed)
                        if b_idx >= 0:
                            self.browser_combo.setCurrentIndex(b_idx)

                mic = overview.get("mic_status")
                if mic is not None:
                    _set_multiline_text(
                        self.mic_status_label,
                        self.tr(
                            f"Status: {mic.summary}\n"
                            f"Current default input: {mic.default_source or 'unknown'}\n"
                            "Uses ~/.config/pipewire/pipewire.conf.d/ (no root required; "
                            "reversible via Trash)."
                        ),
                    )
                    self.mic_source_combo.clear()
                    self.mic_source_combo.addItem(
                        self.tr("Auto-detect built-in ALSA mic"), None
                    )
                    for src in mic.available_sources:
                        self.mic_source_combo.addItem(src.name, src.name)
                    target_src = mic.configured_target or mic.recommended_source
                    if target_src:
                        s_idx = self.mic_source_combo.findData(target_src)
                        if s_idx >= 0:
                            self.mic_source_combo.setCurrentIndex(s_idx)
                    ch_idx = self.mic_channel_combo.findData(mic.configured_channel)
                    if ch_idx >= 0:
                        self.mic_channel_combo.setCurrentIndex(ch_idx)
                    self.mic_enable_btn.setText(
                        self.tr("Re-apply Clean Mic DSP")
                        if mic.active
                        else self.tr("Enable Clean Mic DSP")
                    )
                    self.mic_enable_btn.setEnabled(
                        bool(mic.pactl_available and mic.available_sources)
                    )
                    self.mic_disable_btn.setEnabled(
                        bool(mic.config_present or mic.node_active)
                    )
                self._sync_gpu_media_buttons()
                self.statusBar().showMessage(self.tr("GPU and VA-API diagnostics updated."))

            self._start_worker(
                lambda token, _emit: self.controller.load_gpu_media(token=token),
                _done,
                status_text=self.tr("Inspecting GPU drivers, VA-API, and browsers..."),
            )

        def _switch_gpu_driver(self) -> None:
            flavor = str(self.gpu_driver_combo.currentData())
            dry_run = self._is_dry_run()
            if not dry_run and self._latest_gpu_overview is not None:
                active_nv = self._latest_gpu_overview["active_nvidia_driver"]
                if (
                    active_nv.has_nvidia_gpu
                    and active_nv.active_flavor == flavor
                    and not self._confirm_already_installed(
                        self.tr("GPU Driver Already Active"),
                        self.tr(
                            f"Your system is already running '{flavor}' ({active_nv.summary}).\n\n"
                            "Re-running driver installation is only needed to repair a broken "
                            "driver or check for updates. Continue anyway?"
                        ),
                    )
                ):
                    return
            self._start_worker(
                lambda token, emit: self.controller.switch_gpu_driver(
                    flavor, dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr(f"GPU driver request for '{flavor}' completed."),
                    refresh_cb=self._refresh_gpu_media,
                    show_dialog=True,
                ),
                status_text=self.tr(
                    f"Previewing GPU driver switch to '{flavor}'..."
                    if dry_run
                    else f"Installing GPU driver '{flavor}' (this may take a few minutes)..."
                ),
                cancellable=dry_run,
            )

        def _install_media_preset(self) -> None:
            preset = str(self.media_preset_combo.currentData())
            self._install_media_preset_by_id(preset)

        def _install_media_preset_by_id(self, preset: str) -> None:
            dry_run = self._is_dry_run()
            if (
                not dry_run
                and self._is_media_preset_installed(preset)
                and not self._confirm_already_installed(
                    self.tr("Packages Already Installed"),
                    self.tr(
                        f"Media preset '{preset}' is already installed on this system.\n\n"
                        "Do you want to verify packages and check for updates?"
                    ),
                )
            ):
                return
            self._start_worker(
                lambda token, emit: self.controller.install_media_preset(
                    preset, dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr(f"Media preset '{preset}' processed."),
                    refresh_cb=self._refresh_gpu_media,
                    show_dialog=True,
                ),
                status_text=self.tr(
                    f"Previewing installation of '{preset}'..."
                    if dry_run
                    else f"Installing '{preset}' packages (please wait)..."
                ),
                cancellable=dry_run,
            )

        def _run_browser_accel(self, *, reset: bool) -> None:
            browser = str(self.browser_combo.currentData())
            dry_run = self._is_dry_run()
            coro = (
                (lambda token, emit: self.controller.reset_browser_accel(
                    browser, dry_run=dry_run, token=token, on_event=emit
                ))
                if reset
                else (lambda token, emit: self.controller.configure_browser_accel(
                    browser, dry_run=dry_run, token=token, on_event=emit
                ))
            )
            self._start_worker(
                coro,
                lambda events: self._report_job_result(
                    events,
                    self.tr(f"Browser acceleration updated for {browser}."),
                    refresh_cb=self._refresh_gpu_media,
                ),
            )

        def _run_app_offload(self, *, reset: bool) -> None:
            desktop_id = self.offload_desktop_input.text().strip()
            if not desktop_id:
                QMessageBox.information(
                    self,
                    self.tr("Per-App GPU Offload"),
                    self.tr("Enter a .desktop entry ID (for example: blender.desktop)."),
                )
                return
            dry_run = self._is_dry_run()
            use_nv = self.offload_nvidia_env.isChecked()
            coro = (
                (lambda token, emit: self.controller.reset_app_offload(
                    desktop_id, dry_run=dry_run, token=token, on_event=emit
                ))
                if reset
                else (lambda token, emit: self.controller.apply_app_offload(
                    desktop_id, use_nvidia_env=use_nv, dry_run=dry_run, token=token, on_event=emit
                ))
            )
            self._start_worker(
                coro,
                lambda events: self._report_job_result(
                    events,
                    self.tr(f"Per-app GPU offload updated for {desktop_id}."),
                ),
            )

        def _enable_clean_mic(self) -> None:
            dry_run = self._is_dry_run()
            src_data = self.mic_source_combo.currentData()
            source_name = str(src_data) if src_data else None
            channel = str(self.mic_channel_combo.currentData() or "fl")
            gain_data = self.mic_gain_combo.currentData()
            hw_gain = int(gain_data) if isinstance(gain_data, int) else None
            self._start_worker(
                lambda token, emit: self.controller.enable_clean_mic(
                    source_name=source_name,
                    channel_mode=channel,
                    hw_gain_percent=hw_gain,
                    dry_run=dry_run,
                    token=token,
                    on_event=emit,
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr("PipeWire WebRTC Clean Mic DSP updated."),
                    refresh_cb=self._refresh_gpu_media,
                    show_dialog=True,
                ),
                status_text=self.tr(
                    "Previewing PipeWire WebRTC Clean Mic DSP..."
                    if dry_run
                    else "Applying PipeWire WebRTC Clean Mic DSP and restarting PipeWire..."
                ),
                cancellable=dry_run,
            )

        def _disable_clean_mic(self) -> None:
            dry_run = self._is_dry_run()
            self._start_worker(
                lambda token, emit: self.controller.disable_clean_mic(
                    dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr("PipeWire Clean Mic DSP reverted to default microphone."),
                    refresh_cb=self._refresh_gpu_media,
                    show_dialog=True,
                ),
                status_text=self.tr(
                    "Previewing PipeWire Clean Mic DSP revert..."
                    if dry_run
                    else "Reverting PipeWire Clean Mic DSP and restarting PipeWire..."
                ),
                cancellable=dry_run,
            )

        def _build_gaming_page(self) -> QWidget:
            page = QWidget()
            layout = QVBoxLayout(page)

            readiness_box = QGroupBox(
                self.tr("Kubuntu Gaming Readiness (i386, Multiverse, Vulkan && Wine)")
            )
            readiness_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            readiness_vbox = QVBoxLayout(readiness_box)
            self.gaming_readiness_label = _make_info_label(
                self.tr(
                    "Checking 32-bit multiarch (i386), Ubuntu multiverse, "
                    "64/32-bit Vulkan/NVIDIA libraries, Steam, and Lutris..."
                )
            )
            readiness_vbox.addWidget(self.gaming_readiness_label)
            readiness_row = QHBoxLayout()
            gaming_refresh_btn = QPushButton(self.tr("Refresh Gaming Status"))
            gaming_refresh_btn.clicked.connect(self._refresh_gaming)
            readiness_row.addWidget(gaming_refresh_btn)
            readiness_row.addStretch(1)
            readiness_vbox.addLayout(readiness_row)
            layout.addWidget(readiness_box)

            steam_box = QGroupBox(self.tr("Steam"))
            steam_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            steam_vbox = QVBoxLayout(steam_box)
            self.steam_status_label = _make_info_label(
                self.tr(
                    "Recommended on Kubuntu: Native APT (steam-installer + steam-devices + "
                    "32-bit Vulkan/GPU libs). Avoid Snap Steam due to Proton and drive issues."
                )
            )
            steam_vbox.addWidget(self.steam_status_label)
            steam_row = QHBoxLayout()
            self.steam_method_combo = QComboBox()
            self.steam_method_combo.addItem(
                self.tr("Native APT — Recommended (steam-installer + 32-bit Vulkan/GPU libs)"),
                "apt",
            )
            self.steam_method_combo.addItem(
                self.tr("Flatpak (Flathub com.valvesoftware.Steam + steam-devices)"),
                "flatpak",
            )
            self.steam_method_combo.currentIndexChanged.connect(self._sync_gaming_buttons)
            self.install_steam_btn = QPushButton(self.tr("Install Steam"))
            self.install_steam_btn.clicked.connect(self._install_steam)
            steam_row.addWidget(self.steam_method_combo, 1)
            steam_row.addWidget(self.install_steam_btn)
            steam_vbox.addLayout(steam_row)
            layout.addWidget(steam_box)

            self.hybrid_gpu_box = QGroupBox(
                self.tr("Hybrid GPU / NVIDIA PRIME (Optimus)")
            )
            self.hybrid_gpu_box.setSizePolicy(
                QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum
            )
            hybrid_vbox = QVBoxLayout(self.hybrid_gpu_box)
            self.hybrid_gpu_status_label = _make_info_label(
                self.tr(
                    "Dual-GPU laptop detected. Inspecting PRIME mode and steam.desktop..."
                )
            )
            hybrid_vbox.addWidget(self.hybrid_gpu_status_label)

            hybrid_mode_row = QHBoxLayout()
            self.steam_gpu_mode_combo = QComboBox()
            self.steam_gpu_mode_combo.addItem(
                self.tr("Run Steam GUI on Intel/AMD iGPU (Recommended — Save Battery)"),
                "igpu",
            )
            self.steam_gpu_mode_combo.addItem(
                self.tr("Run Entire Steam Client on NVIDIA dGPU"),
                "nvidia",
            )
            apply_steam_gpu_btn = QPushButton(self.tr("Apply Steam GPU Mode"))
            apply_steam_gpu_btn.clicked.connect(self._apply_steam_hybrid_gpu)
            reset_steam_gpu_btn = QPushButton(self.tr("Reset to Default"))
            reset_steam_gpu_btn.clicked.connect(self._reset_steam_hybrid_gpu)
            hybrid_mode_row.addWidget(self.steam_gpu_mode_combo, 1)
            hybrid_mode_row.addWidget(apply_steam_gpu_btn)
            hybrid_mode_row.addWidget(reset_steam_gpu_btn)
            hybrid_vbox.addLayout(hybrid_mode_row)

            launch_row = QHBoxLayout()
            self.steam_launch_opt_edit = QLineEdit(STEAM_NVIDIA_LAUNCH_OPTION)
            self.steam_launch_opt_edit.setReadOnly(True)
            copy_launch_btn = QPushButton(self.tr("Copy Steam NVIDIA Launch Option"))
            copy_launch_btn.setProperty("kubukit_allow_while_busy", True)
            copy_launch_btn.clicked.connect(self._copy_steam_launch_option)
            launch_row.addWidget(self.steam_launch_opt_edit, 1)
            launch_row.addWidget(copy_launch_btn)
            hybrid_vbox.addLayout(launch_row)

            hybrid_note = _make_info_label(
                self.tr(
                    "Automatic (no launch option needed): Vulkan, Proton, DXVK, and VKD3D-Proton "
                    "games automatically use your NVIDIA GPU in PRIME on-demand mode.\n"
                    "Manual (OpenGL / legacy native games): Paste 'switcherooctl launch %command%' "
                    "into the game's Steam Properties -> General -> Launch Options."
                )
            )
            hybrid_vbox.addWidget(hybrid_note)
            # Only displayed on dual-GPU Intel/AMD + NVIDIA laptops.
            self.hybrid_gpu_box.setVisible(False)
            layout.addWidget(self.hybrid_gpu_box)

            lutris_box = QGroupBox(self.tr("Lutris"))
            lutris_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            lutris_vbox = QVBoxLayout(lutris_box)
            self.lutris_status_label = _make_info_label(
                self.tr(
                    "Installs Lutris from Flathub (recommended upstream) or official Ubuntu "
                    "multiverse APT (+ wine32:i386, winetricks, and 32-bit Vulkan libs)."
                )
            )
            lutris_vbox.addWidget(self.lutris_status_label)
            lutris_row = QHBoxLayout()
            self.lutris_method_combo = QComboBox()
            self.lutris_method_combo.addItem(
                self.tr("Flatpak — Recommended upstream (Flathub net.lutris.Lutris)"),
                "flatpak",
            )
            self.lutris_method_combo.addItem(
                self.tr("Native APT (lutris + wine32:i386 + winetricks + 32-bit Vulkan)"),
                "apt",
            )
            self.lutris_method_combo.currentIndexChanged.connect(self._sync_gaming_buttons)
            self.install_lutris_btn = QPushButton(self.tr("Install Lutris"))
            self.install_lutris_btn.clicked.connect(self._install_lutris)
            lutris_row.addWidget(self.lutris_method_combo, 1)
            lutris_row.addWidget(self.install_lutris_btn)
            lutris_vbox.addLayout(lutris_row)
            layout.addWidget(lutris_box)

            extras_box = QGroupBox(self.tr("Gaming Performance Tools (GameMode && MangoHud)"))
            extras_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            extras_vbox = QVBoxLayout(extras_box)
            self.gaming_extras_label = _make_info_label(
                self.tr(
                    "Optional performance optimizer (Feral GameMode + 32-bit libs), FPS/GPU "
                    "overlay (MangoHud), and Vulkan diagnostics (vulkan-tools)."
                )
            )
            extras_vbox.addWidget(self.gaming_extras_label)
            extras_row = QHBoxLayout()
            extras_row.addStretch(1)
            self.install_extras_btn = QPushButton(self.tr("Install GameMode && MangoHud"))
            self.install_extras_btn.clicked.connect(self._install_gaming_extras)
            extras_row.addWidget(self.install_extras_btn)
            extras_vbox.addLayout(extras_row)
            layout.addWidget(extras_box)

            layout.addStretch(1)
            return _wrap_scroll(page)

        def _sync_gaming_buttons(self) -> None:
            st = self._latest_gaming_status
            if st is None:
                return
            steam_method = str(self.steam_method_combo.currentData())
            steam_same = (
                st.steam_apt_installed if steam_method == "apt" else st.steam_flatpak_installed
            )
            if steam_same:
                self.install_steam_btn.setText(self.tr("Verify / Update Steam"))
            else:
                self.install_steam_btn.setText(self.tr("Install Steam"))

            lutris_method = str(self.lutris_method_combo.currentData())
            lutris_same = (
                st.lutris_apt_installed if lutris_method == "apt" else st.lutris_flatpak_installed
            )
            if lutris_method == "apt" and st.lutris_apt_installed and not st.wine32_installed:
                self.install_lutris_btn.setText(self.tr("Install Missing Deps (wine32)"))
            elif lutris_same:
                self.install_lutris_btn.setText(self.tr("Verify / Update Lutris"))
            else:
                self.install_lutris_btn.setText(self.tr("Install Lutris"))

            if st.gamemode_installed and st.mangohud_installed and st.vulkan_tools_installed:
                self.install_extras_btn.setText(self.tr("Verify / Update GameMode && MangoHud"))
            else:
                self.install_extras_btn.setText(self.tr("Install GameMode && MangoHud"))

        def _refresh_gaming(self) -> None:
            def _done(st: Any) -> None:
                self._latest_gaming_status = st
                nv_line = (
                    "NVIDIA 32-bit GL: not applicable (no NVIDIA driver)"
                    if st.nvidia_driver_series is None
                    else (
                        f"NVIDIA 32-bit GL (libnvidia-gl-{st.nvidia_driver_series}:i386): "
                        f"{'INSTALLED' if st.nvidia_32bit_gl_installed else 'MISSING'}"
                    )
                )
                warnings_block = (
                    "\n" + "\n".join(f"! {w}" for w in st.warnings) if st.warnings else ""
                )
                tips_block = "\n" + "\n".join(f"Tip: {t}" for t in st.tips) if st.tips else ""
                _set_multiline_text(
                    self.gaming_readiness_label,
                    self.tr(
                        f"{st.summary}\n"
                        f"Multiarch i386: {'enabled' if st.i386_enabled else 'disabled'} | "
                        f"Ubuntu multiverse: {'enabled' if st.multiverse_enabled else 'disabled'} | "
                        f"Flathub: {'configured' if st.flathub_configured else 'not configured'}\n"
                        f"Vulkan 64-bit: {'installed' if st.vulkan_64_installed else 'missing'} | "
                        f"Vulkan 32-bit: {'installed' if st.vulkan_32_installed else 'missing'} | "
                        f"libgl1:i386: {'installed' if st.libgl_32_installed else 'missing'}\n"
                        f"{nv_line}"
                        f"{warnings_block}"
                        f"{tips_block}"
                    ),
                )
                _set_multiline_text(
                    self.steam_status_label,
                    self.tr(
                        f"Native APT (steam-installer): {'INSTALLED' if st.steam_apt_installed else 'not installed'} | "
                        f"Flatpak: {'INSTALLED' if st.steam_flatpak_installed else 'not installed'} | "
                        f"Snap: {'INSTALLED (not recommended)' if st.steam_snap_installed else 'not installed'}\n"
                        f"Controller udev rules (steam-devices): "
                        f"{'INSTALLED' if st.steam_devices_installed else 'not installed'}"
                    ),
                )
                _set_multiline_text(
                    self.lutris_status_label,
                    self.tr(
                        f"Native APT (lutris): {'INSTALLED' if st.lutris_apt_installed else 'not installed'} | "
                        f"Flatpak: {'INSTALLED' if st.lutris_flatpak_installed else 'not installed'}\n"
                        f"Wine: {'installed' if st.wine_installed else 'not installed'} | "
                        f"wine32:i386: {'installed' if st.wine32_installed else 'missing'}"
                    ),
                )
                _set_multiline_text(
                    self.gaming_extras_label,
                    self.tr(
                        f"GameMode: {'INSTALLED' if st.gamemode_installed else 'not installed'} | "
                        f"MangoHud: {'INSTALLED' if st.mangohud_installed else 'not installed'} | "
                        f"vulkan-tools: {'INSTALLED' if st.vulkan_tools_installed else 'not installed'}"
                    ),
                )
                hg = getattr(st, "hybrid_gpu", None)
                if hg is not None and hg.is_hybrid_laptop:
                    prefers_text = (
                        "unset"
                        if hg.steam_prefers_non_default_gpu is None
                        else str(hg.steam_prefers_non_default_gpu).lower()
                    )
                    kde_text = (
                        "unset"
                        if hg.steam_kde_discrete_gpu is None
                        else str(hg.steam_kde_discrete_gpu).lower()
                    )
                    mode_map = {
                        "igpu": "Intel/AMD iGPU (Save Battery)",
                        "nvidia": "NVIDIA dGPU (Entire Steam Client)",
                        "default": "System Default (no override)",
                        "not-found": "Steam desktop entry not found yet",
                    }
                    gui_mode_text = mode_map.get(hg.steam_gui_mode, hg.steam_gui_mode)
                    prime_note = ""
                    if hg.prime_mode == "intel":
                        prime_note = (
                            "\n! PRIME mode is 'intel': NVIDIA GPU is powered off. "
                            "Switch to PRIME 'on-demand' to offload games to NVIDIA."
                        )
                    elif hg.prime_mode == "nvidia":
                        prime_note = (
                            "\nNote: PRIME mode is 'nvidia' (entire desktop already runs on NVIDIA)."
                        )
                    backup_note = "backup saved" if hg.steam_has_backup else "system default"
                    _set_multiline_text(
                        self.hybrid_gpu_status_label,
                        self.tr(
                            f"PRIME Mode: {hg.prime_mode} | "
                            f"switcherooctl: {'available' if hg.switcheroo_available else 'not installed'}\n"
                            f"Integrated GPU: {hg.igpu_model} ({hg.igpu_driver or 'none'})\n"
                            f"Discrete GPU: {hg.dgpu_model} ({hg.dgpu_driver or 'none'})\n"
                            f"Steam desktop ({hg.steam_desktop_id or 'not found'}): "
                            f"PrefersNonDefaultGPU={prefers_text} | "
                            f"X-KDE-RunOnDiscreteGpu={kde_text}\n"
                            f"Current Steam GUI Mode: {gui_mode_text} ({backup_note})"
                            f"{prime_note}"
                        ),
                    )
                    if hg.steam_gui_mode in {"igpu", "nvidia"}:
                        idx = self.steam_gpu_mode_combo.findData(hg.steam_gui_mode)
                        if idx >= 0:
                            self.steam_gpu_mode_combo.setCurrentIndex(idx)
                    self.steam_launch_opt_edit.setText(hg.launch_option)
                    self.hybrid_gpu_box.setVisible(True)
                else:
                    self.hybrid_gpu_box.setVisible(False)
                self._sync_gaming_buttons()
                self.statusBar().showMessage(self.tr("Gaming readiness status updated."))

            self._start_worker(
                lambda token, _emit: self.controller.load_gaming_status(token=token),
                _done,
                status_text=self.tr("Inspecting Kubuntu gaming readiness..."),
            )

        def _install_steam(self) -> None:
            method = str(self.steam_method_combo.currentData())
            dry_run = self._is_dry_run()
            if not dry_run and self._latest_gaming_status is not None:
                st = self._latest_gaming_status
                same_installed = (
                    st.steam_apt_installed if method == "apt" else st.steam_flatpak_installed
                )
                other_formats: list[str] = []
                if method != "apt" and st.steam_apt_installed:
                    other_formats.append("APT")
                if method != "flatpak" and st.steam_flatpak_installed:
                    other_formats.append("Flatpak")
                if st.steam_snap_installed:
                    other_formats.append("Snap")
                if same_installed:
                    missing_bits = not st.steam_devices_installed or (
                        method == "apt" and (not st.vulkan_32_installed or not st.libgl_32_installed)
                    )
                    msg = (
                        self.tr(
                            f"Steam ({method.upper()}) is already installed, but required "
                            "controller/32-bit gaming dependencies appear missing.\n\n"
                            "Continue to install missing dependencies and check for updates?"
                        )
                        if missing_bits
                        else self.tr(
                            f"Steam ({method.upper()}) is already installed.\n\n"
                            "Do you want to verify dependencies and check for updates?"
                        )
                    )
                    if not self._confirm_already_installed(
                        self.tr("Steam Already Installed"), msg
                    ):
                        return
                elif other_formats:
                    fmt_str = ", ".join(other_formats)
                    if not self._confirm_already_installed(
                        self.tr("Steam Installed in Another Format"),
                        self.tr(
                            f"Steam is already installed via {fmt_str}.\n\n"
                            f"Installing Steam ({method.upper()}) will create a separate Steam "
                            "entry in your Application Menu. Continue anyway?"
                        ),
                    ):
                        return
            self._start_worker(
                lambda token, emit: self.controller.install_steam(
                    method=method, dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr(f"Steam ({method.upper()}) installation processed."),
                    refresh_cb=self._refresh_gaming,
                    show_dialog=True,
                ),
                status_text=self.tr(
                    f"Previewing Steam ({method.upper()}) installation..."
                    if dry_run
                    else f"Installing Steam ({method.upper()}) and 32-bit gaming libraries..."
                ),
                cancellable=dry_run,
            )

        def _apply_steam_hybrid_gpu(self) -> None:
            mode = str(self.steam_gpu_mode_combo.currentData())
            dry_run = self._is_dry_run()
            self._start_worker(
                lambda token, emit: self.controller.set_steam_hybrid_gpu(
                    mode, dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr(f"Steam hybrid GPU mode updated to '{mode}'."),
                    refresh_cb=self._refresh_gaming,
                    show_dialog=True,
                ),
                status_text=self.tr(
                    f"Previewing Steam GPU mode '{mode}'..."
                    if dry_run
                    else f"Updating Steam desktop entry for '{mode}'..."
                ),
            )

        def _reset_steam_hybrid_gpu(self) -> None:
            dry_run = self._is_dry_run()
            self._start_worker(
                lambda token, emit: self.controller.reset_steam_hybrid_gpu(
                    dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr("Steam desktop entry reset processed."),
                    refresh_cb=self._refresh_gaming,
                    show_dialog=True,
                ),
                status_text=self.tr(
                    "Previewing Steam desktop entry reset..."
                    if dry_run
                    else "Resetting Steam desktop entry to default..."
                ),
            )

        def _copy_steam_launch_option(self) -> None:
            option_text = self.steam_launch_opt_edit.text().strip() or STEAM_NVIDIA_LAUNCH_OPTION
            clipboard = QApplication.clipboard()
            if clipboard is not None:
                clipboard.setText(option_text)
            self.statusBar().showMessage(
                self.tr(f"Copied '{option_text}' to clipboard."),
                4000,
            )

        def _install_lutris(self) -> None:
            method = str(self.lutris_method_combo.currentData())
            dry_run = self._is_dry_run()
            if not dry_run and self._latest_gaming_status is not None:
                st = self._latest_gaming_status
                same_installed = (
                    st.lutris_apt_installed if method == "apt" else st.lutris_flatpak_installed
                )
                other_format = (
                    "Flatpak"
                    if method == "apt" and st.lutris_flatpak_installed
                    else ("APT" if method == "flatpak" and st.lutris_apt_installed else None)
                )
                if same_installed:
                    if method == "apt" and not st.wine32_installed:
                        msg = self.tr(
                            "Lutris (APT) is already installed, but required 32-bit Wine "
                            "support (wine32:i386) is missing.\n\n"
                            "Install missing 32-bit gaming dependencies now?"
                        )
                    else:
                        msg = self.tr(
                            f"Lutris ({method.upper()}) is already installed.\n\n"
                            "Do you want to verify dependencies and check for updates?"
                        )
                    if not self._confirm_already_installed(
                        self.tr("Lutris Already Installed"), msg
                    ):
                        return
                elif other_format is not None and not self._confirm_already_installed(
                    self.tr("Lutris Installed in Another Format"),
                    self.tr(
                        f"Lutris is already installed via {other_format}.\n\n"
                        f"Installing Lutris ({method.upper()}) will create a duplicate "
                        "entry in your Application Menu. Continue anyway?"
                    ),
                ):
                    return
            self._start_worker(
                lambda token, emit: self.controller.install_lutris(
                    method=method, dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr(f"Lutris ({method.upper()}) installation processed."),
                    refresh_cb=self._refresh_gaming,
                    show_dialog=True,
                ),
                status_text=self.tr(
                    f"Previewing Lutris ({method.upper()}) installation..."
                    if dry_run
                    else f"Installing Lutris ({method.upper()}) and Wine/Vulkan dependencies..."
                ),
                cancellable=dry_run,
            )

        def _install_gaming_extras(self) -> None:
            dry_run = self._is_dry_run()
            if not dry_run and self._latest_gaming_status is not None:
                st = self._latest_gaming_status
                if (
                    st.gamemode_installed
                    and st.mangohud_installed
                    and st.vulkan_tools_installed
                    and not self._confirm_already_installed(
                        self.tr("Gaming Tools Already Installed"),
                        self.tr(
                            "GameMode, MangoHud, and vulkan-tools are already installed.\n\n"
                            "Do you want to verify packages and check for updates?"
                        ),
                    )
                ):
                    return
            self._start_worker(
                lambda token, emit: self.controller.install_gaming_extras(
                    dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr("Gaming performance tools processed."),
                    refresh_cb=self._refresh_gaming,
                    show_dialog=True,
                ),
                status_text=self.tr(
                    "Previewing GameMode & MangoHud installation..."
                    if dry_run
                    else "Installing GameMode, MangoHud, and Vulkan tools..."
                ),
                cancellable=dry_run,
            )

        def _build_power_page(self) -> QWidget:
            page = QWidget()
            layout = QVBoxLayout(page)
            self.power_status_label = _make_info_label(
                self.tr("Checking thermal profile and Lenovo battery controls...")
            )
            layout.addWidget(self.power_status_label)

            prof_box = QGroupBox(self.tr("System Performance Profile"))
            prof_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            prof_layout = QHBoxLayout(prof_box)
            self.power_profile_combo = QComboBox()
            for prof in ("low-power", "balanced", "performance"):
                self.power_profile_combo.addItem(prof, prof)
            refresh_btn = QPushButton(self.tr("Refresh Power Status"))
            refresh_btn.clicked.connect(self._refresh_power)
            apply_prof_btn = QPushButton(self.tr("Apply Profile"))
            apply_prof_btn.clicked.connect(self._apply_power_profile)
            prof_layout.addWidget(refresh_btn)
            prof_layout.addWidget(self.power_profile_combo)
            prof_layout.addWidget(apply_prof_btn)
            layout.addWidget(prof_box)

            self.battery_box = QGroupBox(self.tr("Lenovo Battery Charging Mode"))
            self.battery_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            bat_vbox = QVBoxLayout(self.battery_box)
            bat_layout = QHBoxLayout()
            self.battery_mode_combo = QComboBox()
            for mode in ("normal", "conservation", "rapid"):
                self.battery_mode_combo.addItem(mode, mode)
            apply_bat_btn = QPushButton(self.tr("Apply Charging Mode"))
            apply_bat_btn.clicked.connect(self._apply_charging_mode)
            bat_layout.addWidget(self.battery_mode_combo, 1)
            bat_layout.addWidget(apply_bat_btn)
            bat_vbox.addLayout(bat_layout)
            self.battery_persist_check = QCheckBox(
                self.tr("Persist charging mode across reboots (systemd service)")
            )
            self.battery_persist_check.setChecked(
                self.controller.get_config().persist_battery_charging_mode
            )
            bat_vbox.addWidget(self.battery_persist_check)
            dualboot_note = _make_info_label(
                self.tr(
                    "Dual-boot tip: Lenovo charging modes sync with Windows (Lenovo Vantage) "
                    "in firmware. Uncheck Persist above if you want Linux to follow changes "
                    "made in Windows (disable Windows Fast Startup for best consistency)."
                )
            )
            bat_vbox.addWidget(dualboot_note)
            self.battery_box.setVisible(False)
            layout.addWidget(self.battery_box)

            zram_box = QGroupBox(self.tr("ZRAM Memory Compression (Anti-Freeze)"))
            zram_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            zram_vbox = QVBoxLayout(zram_box)
            self.zram_status_label = _make_info_label(
                self.tr(
                    "Checking ZRAM memory compression (systemd-zram-generator)...\n"
                    "Compresses idle RAM pages with zstd (similar to Windows Memory Compression) "
                    "without touching /etc/fstab or existing disk swapfiles."
                )
            )
            zram_vbox.addWidget(self.zram_status_label)
            zram_btn_row = QHBoxLayout()
            self.zram_enable_btn = QPushButton(self.tr("Enable ZRAM (zstd)"))
            self.zram_enable_btn.clicked.connect(lambda: self._toggle_zram(True))
            self.zram_disable_btn = QPushButton(self.tr("Disable ZRAM"))
            self.zram_disable_btn.clicked.connect(lambda: self._toggle_zram(False))
            zram_btn_row.addWidget(self.zram_enable_btn)
            zram_btn_row.addWidget(self.zram_disable_btn)
            zram_btn_row.addStretch(1)
            zram_vbox.addLayout(zram_btn_row)
            layout.addWidget(zram_box)

            layout.addStretch(1)
            return _wrap_scroll(page)

        def _refresh_power(self) -> None:
            async def _load_both(token: CancellationToken, _emit: Any) -> tuple[Any, Any]:
                p_st = await self.controller.load_power(token=token)
                z_st = await self.controller.load_zram_status(token=token)
                return p_st, z_st

            def _done(pair: tuple[Any, Any]) -> None:
                status, zram = pair
                prof = status.current_profile.value if status.current_profile else "unknown"
                self.battery_box.setVisible(bool(status.battery_controls_supported))
                if status.available_profiles:
                    self.power_profile_combo.clear()
                    for prof_enum in status.available_profiles:
                        self.power_profile_combo.addItem(prof_enum.value, prof_enum.value)
                if status.current_profile is not None:
                    prof_idx = self.power_profile_combo.findData(status.current_profile.value)
                    if prof_idx >= 0:
                        self.power_profile_combo.setCurrentIndex(prof_idx)

                self.battery_mode_combo.clear()
                supported = status.supported_charging_modes or ()
                for mode_enum in supported:
                    self.battery_mode_combo.addItem(mode_enum.value, mode_enum.value)
                if status.current_charging_mode is not None:
                    mode_idx = self.battery_mode_combo.findData(status.current_charging_mode.value)
                    if mode_idx >= 0:
                        self.battery_mode_combo.setCurrentIndex(mode_idx)

                mode = (
                    status.current_charging_mode.value
                    if status.current_charging_mode
                    else "unsupported"
                )
                supported_label = (
                    ", ".join(m.value for m in supported) if supported else "none"
                )
                note = ""
                if status.vendor_family == "ideapad":
                    note = (
                        "\nNote: Conservation mode limits charging around 55-60% "
                        "(or holds charge if battery is already above 60%)."
                    )
                tel_lines = ""
                tel = getattr(status, "battery_telemetry", None)
                if tel is not None:
                    pct = f"{tel.percentage:.0f}%" if tel.percentage is not None else "unknown"
                    state_disp = tel.state.replace("-", " ").title()
                    if tel.state in {"pending-charge", "not-charging"} and mode == "conservation":
                        state_disp = f"{state_disp} — limit active"
                    watts = (
                        f"{tel.energy_rate_watts:.1f} W"
                        if tel.energy_rate_watts is not None
                        else "n/a"
                    )
                    tel_parts = [f"\nBattery: {pct} ({state_disp}) | Power draw: {watts}"]
                    health_bits: list[str] = []
                    if tel.health_percent is not None:
                        if tel.energy_full_wh is not None and tel.energy_full_design_wh is not None:
                            health_bits.append(
                                f"{tel.health_percent:.1f}% "
                                f"({tel.energy_full_wh:.1f} / {tel.energy_full_design_wh:.1f} Wh)"
                            )
                        else:
                            health_bits.append(f"{tel.health_percent:.1f}%")
                    if tel.charge_cycles is not None:
                        health_bits.append(f"Cycles: {tel.charge_cycles}")
                    if health_bits:
                        tel_parts.append(f"\nBattery health: {' | '.join(health_bits)}")
                    tel_lines = "".join(tel_parts)
                _set_multiline_text(
                    self.power_status_label,
                    self.tr(
                        f"Hardware family: {status.vendor_family}\n"
                        f"Performance profile: {prof}\n"
                        f"Battery charging mode: {mode} (supported: {supported_label})"
                        f"{tel_lines}"
                        f"{note}"
                    ),
                )
                swap_str = format_bytes(zram.disk_swap_bytes) if zram.disk_swap_bytes else "none"
                _set_multiline_text(
                    self.zram_status_label,
                    self.tr(
                        f"Status: {zram.summary}\n"
                        f"Disk swap (untouched): {swap_str} | "
                        f"Drop-in config: {'present' if zram.dropin_present else 'not configured'}"
                    ),
                )
                self.zram_enable_btn.setText(
                    self.tr("Re-apply ZRAM (zstd)") if zram.active else self.tr("Enable ZRAM (zstd)")
                )
                self.zram_enable_btn.setEnabled(not zram.legacy_zram_config_installed)
                self.zram_disable_btn.setEnabled(bool(zram.dropin_present or zram.active))
                self.statusBar().showMessage(self.tr("Power, battery, and ZRAM status updated."))

            self._start_worker(
                _load_both,
                _done,
                status_text=self.tr("Inspecting power profile, battery, and ZRAM..."),
            )

        def _toggle_zram(self, enabled: bool) -> None:
            dry_run = self._is_dry_run()
            self._start_worker(
                lambda token, emit: self.controller.set_zram_enabled(
                    enabled, dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr("ZRAM memory compression updated."),
                    refresh_cb=self._refresh_power,
                    show_dialog=True,
                ),
                status_text=self.tr(
                    "Previewing ZRAM configuration..."
                    if dry_run
                    else (
                        "Enabling ZRAM memory compression (zstd)..."
                        if enabled
                        else "Disabling ZRAM memory compression..."
                    )
                ),
                cancellable=dry_run,
            )

        def _report_job_result(
            self,
            events: list[ProgressEvent],
            fallback_ok: str,
            *,
            refresh_cb: Callable[[], None] | None = None,
            show_dialog: bool = False,
        ) -> None:
            detail_event = next(
                (ev for ev in reversed(events) if ev.payload),
                events[-1] if events else None,
            )
            message = detail_event.message if detail_event is not None else fallback_ok
            payload = detail_event.payload if detail_event is not None else {}
            if payload.get("ok") is False:
                self.statusBar().showMessage(message)
                QMessageBox.warning(self, self.tr("KubuKit Notice"), message)
                return
            self.statusBar().showMessage(message)
            is_dry = bool(payload.get("dry_run", False))
            if show_dialog:
                title = (
                    self.tr("KubuKit — Dry Run Preview")
                    if is_dry
                    else self.tr("KubuKit — Completed")
                )
                QMessageBox.information(self, title, message)
            if refresh_cb is not None and not is_dry:
                refresh_cb()

        def _apply_power_profile(self) -> None:
            profile = str(self.power_profile_combo.currentData())
            dry_run = self._is_dry_run()
            self._start_worker(
                lambda token, emit: self.controller.set_power_profile(
                    profile, dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr(f"Power profile '{profile}' updated."),
                    refresh_cb=self._refresh_power,
                ),
            )

        def _apply_charging_mode(self) -> None:
            mode_data = self.battery_mode_combo.currentData()
            if not mode_data:
                QMessageBox.information(
                    self,
                    self.tr("Power & Battery"),
                    self.tr("Refresh Power Status first to detect supported charging modes."),
                )
                return
            mode = str(mode_data)
            dry_run = self._is_dry_run()
            persist = self.battery_persist_check.isChecked()
            self._start_worker(
                lambda token, emit: self.controller.set_charging_mode(
                    mode, persist=persist, dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr(f"Battery charging mode '{mode}' updated."),
                    refresh_cb=self._refresh_power,
                ),
            )

        def _build_integrations_page(self) -> QWidget:
            page = QWidget()
            layout = QVBoxLayout(page)

            self.integ_tabs = QTabWidget()
            tabs = self.integ_tabs

            # DNS tab
            dns_tab = QWidget()
            dns_layout = QVBoxLayout(dns_tab)
            self.dns_status_label = _make_info_label(
                self.tr("Checking Global Private DNS (DoT) status...")
            )
            dns_layout.addWidget(self.dns_status_label)
            dns_row = QHBoxLayout()
            self.dns_preset_combo = QComboBox()
            for preset in ("automatic", "cloudflare", "quad9", "adguard", "google"):
                self.dns_preset_combo.addItem(preset, preset)
            dns_refresh = QPushButton(self.tr("Refresh DNS Status"))
            dns_refresh.clicked.connect(self._refresh_dns)
            dns_apply = QPushButton(self.tr("Apply DNS Preset"))
            dns_apply.clicked.connect(self._apply_dns_preset)
            dns_flush = QPushButton(self.tr("Flush DNS Cache"))
            dns_flush.clicked.connect(self._flush_dns)
            dns_row.addWidget(dns_refresh)
            dns_row.addWidget(self.dns_preset_combo)
            dns_row.addWidget(dns_apply)
            dns_row.addWidget(dns_flush)
            dns_layout.addLayout(dns_row)
            dns_layout.addStretch(1)
            tabs.addTab(_wrap_scroll(dns_tab), self.tr("Global Private DNS"))

            # Waydroid tab
            wd_tab = QWidget()
            wd_layout = QVBoxLayout(wd_tab)
            self._last_waydroid_status: Any = None

            wd_ctrl_box = QGroupBox(self.tr("Waydroid Status && Session Control"))
            wd_ctrl_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            wd_ctrl_vbox = QVBoxLayout(wd_ctrl_box)
            self.wd_status_label = _make_info_label(
                self.tr("Checking Waydroid container, Wayland, and ARM64/ARM32 status...")
            )
            wd_ctrl_vbox.addWidget(self.wd_status_label)
            wd_row = QHBoxLayout()
            for label, action in (
                ("Refresh Waydroid", "refresh"),
                ("Start", "start"),
                ("Stop", "stop"),
                ("Restart", "restart"),
                ("Fix UFW Network", "fix"),
            ):
                btn = QPushButton(self.tr(label))
                btn.clicked.connect(lambda _c=False, act=action: self._handle_waydroid_btn(act))
                wd_row.addWidget(btn)
            wd_ctrl_vbox.addLayout(wd_row)

            wd_extra_row = QHBoxLayout()
            wd_ui_btn = QPushButton(self.tr("Open Waydroid UI"))
            wd_ui_btn.clicked.connect(lambda: self._handle_waydroid_btn("show-ui"))
            wd_mw_on = QPushButton(self.tr("Enable Multi-Window"))
            wd_mw_on.clicked.connect(lambda: self._toggle_waydroid_multi_window(True))
            wd_mw_off = QPushButton(self.tr("Disable Multi-Window"))
            wd_mw_off.clicked.connect(lambda: self._toggle_waydroid_multi_window(False))
            wd_apk_btn = QPushButton(self.tr("Install APK..."))
            wd_apk_btn.clicked.connect(self._install_waydroid_apk)
            wd_storage_btn = QPushButton(self.tr("Open Storage Folder"))
            wd_storage_btn.setProperty("kubukit_allow_while_busy", True)
            wd_storage_btn.setToolTip(
                self.tr(
                    "Open Waydroid Android internal storage (~/.local/share/waydroid/data/media/0) "
                    "in Dolphin to transfer files easily"
                )
            )
            wd_storage_btn.clicked.connect(self._open_waydroid_storage)
            wd_extra_row.addWidget(wd_ui_btn)
            wd_extra_row.addWidget(wd_mw_on)
            wd_extra_row.addWidget(wd_mw_off)
            wd_extra_row.addWidget(wd_apk_btn)
            wd_extra_row.addWidget(wd_storage_btn)
            wd_extra_row.addStretch(1)
            wd_ctrl_vbox.addLayout(wd_extra_row)
            wd_layout.addWidget(wd_ctrl_box)

            wd_gpu_box = QGroupBox(self.tr("GPU Hardware Acceleration (iGPU / Discrete GPU)"))
            wd_gpu_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            wd_gpu_vbox = QVBoxLayout(wd_gpu_box)
            self.wd_gpu_status_label = _make_info_label(
                self.tr(
                    "Checking available GPUs (/dev/dri/renderD*) and Waydroid drm_device..."
                )
            )
            wd_gpu_vbox.addWidget(self.wd_gpu_status_label)
            self.wd_gpu_combo = QComboBox()
            self.wd_gpu_combo.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            self.wd_gpu_combo.setMinimumContentsLength(24)
            self.wd_gpu_combo.addItem(
                self.tr("Integrated GPU — Intel/AMD iGPU (Recommended for Hybrid Laptops)"),
                "igpu",
            )
            self.wd_gpu_combo.addItem(
                self.tr("Discrete GPU — AMD Radeon / Intel Arc / Nouveau dGPU"),
                "dgpu",
            )
            self.wd_gpu_combo.addItem(
                self.tr("Automatic — Waydroid Default Detection"),
                "auto",
            )
            self.wd_gpu_combo.addItem(
                self.tr("Software Rendering — SwiftShader (NVIDIA-only / Fallback)"),
                "software",
            )
            wd_gpu_vbox.addWidget(self.wd_gpu_combo)
            wd_gpu_btn_row = QHBoxLayout()
            self.wd_gpu_apply_btn = QPushButton(self.tr("Apply Waydroid GPU"))
            self.wd_gpu_apply_btn.clicked.connect(self._apply_waydroid_gpu)
            self.wd_gpu_reset_btn = QPushButton(self.tr("Reset to Automatic"))
            self.wd_gpu_reset_btn.clicked.connect(self._reset_waydroid_gpu)
            wd_gpu_btn_row.addWidget(self.wd_gpu_apply_btn)
            wd_gpu_btn_row.addWidget(self.wd_gpu_reset_btn)
            wd_gpu_btn_row.addStretch(1)
            wd_gpu_vbox.addLayout(wd_gpu_btn_row)
            wd_layout.addWidget(wd_gpu_box)

            wd_setup_box = QGroupBox(self.tr("Install && Initialize Waydroid (Official Kubuntu Repo)"))
            wd_setup_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            wd_setup_vbox = QVBoxLayout(wd_setup_box)
            wd_setup_note = _make_info_label(
                self.tr(
                    "Installs Waydroid from official repo.waydro.id (signed DEB822 repository), "
                    "downloads the Android 13 x86_64 image if not yet initialized, and enables "
                    "waydroid-container.service. Existing Android images are preserved."
                )
            )
            wd_setup_vbox.addWidget(wd_setup_note)
            wd_setup_row = QHBoxLayout()
            self.wd_variant_combo = QComboBox()
            self.wd_variant_combo.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            self.wd_variant_combo.setMinimumContentsLength(22)
            self.wd_variant_combo.addItem(
                self.tr("Android 13 + Google Play (GAPPS — Recommended)"), "gapps"
            )
            self.wd_variant_combo.addItem(
                self.tr("Android 13 Vanilla (No Google Services)"), "vanilla"
            )
            self.wd_setup_btn = QPushButton(self.tr("Install && Initialize Waydroid"))
            self.wd_setup_btn.clicked.connect(self._setup_waydroid)
            wd_setup_row.addWidget(self.wd_variant_combo, 1)
            wd_setup_row.addWidget(self.wd_setup_btn)
            wd_setup_vbox.addLayout(wd_setup_row)
            wd_layout.addWidget(wd_setup_box)

            wd_arm_box = QGroupBox(self.tr("ARM64 && ARM32 APK Translation (libhoudini / libndk)"))
            wd_arm_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            wd_arm_vbox = QVBoxLayout(wd_arm_box)
            self.wd_arm_status_label = _make_info_label(
                self.tr(
                    "Enables running ARM64 (arm64-v8a) and ARM32 (armeabi-v7a) Android APKs on "
                    "x86_64 Kubuntu PCs via non-destructive overlayfs (/var/lib/waydroid/overlay). "
                    "Checking CPU vendor and current ARM translation layer..."
                )
            )
            wd_arm_vbox.addWidget(self.wd_arm_status_label)
            self.wd_arm_combo = QComboBox()
            self.wd_arm_combo.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            self.wd_arm_combo.setMinimumContentsLength(24)
            self.wd_arm_combo.addItem(
                self.tr("Intel libhoudini — ARM64 + ARM32 (Recommended for Intel CPUs)"),
                "libhoudini",
            )
            self.wd_arm_combo.addItem(
                self.tr("Google libndk — ARM64 + ARM32 (Recommended for AMD CPUs; Intel alt)"),
                "libndk",
            )
            wd_arm_vbox.addWidget(self.wd_arm_combo)
            wd_arm_btn_row = QHBoxLayout()
            self.wd_arm_install_btn = QPushButton(self.tr("Install ARM Translation"))
            self.wd_arm_install_btn.clicked.connect(self._install_waydroid_arm)
            self.wd_arm_remove_btn = QPushButton(self.tr("Remove ARM Layer"))
            self.wd_arm_remove_btn.clicked.connect(self._remove_waydroid_arm)
            wd_arm_btn_row.addWidget(self.wd_arm_install_btn)
            wd_arm_btn_row.addWidget(self.wd_arm_remove_btn)
            wd_arm_btn_row.addStretch(1)
            wd_arm_vbox.addLayout(wd_arm_btn_row)
            wd_layout.addWidget(wd_arm_box)

            wd_layout.addStretch(1)
            tabs.addTab(_wrap_scroll(wd_tab), self.tr("Waydroid"))

            # ZeroTier tab
            zt_tab = QWidget()
            zt_layout = QVBoxLayout(zt_tab)
            self.zt_status_label = _make_info_label(
                self.tr("Checking ZeroTier virtual networks and aliases...")
            )
            zt_layout.addWidget(self.zt_status_label)
            zt_top = QHBoxLayout()
            zt_refresh = QPushButton(self.tr("Refresh ZeroTier"))
            zt_refresh.clicked.connect(self._refresh_zerotier)
            zt_top.addWidget(zt_refresh)
            zt_top.addStretch(1)
            zt_layout.addLayout(zt_top)

            zt_manage_box = QGroupBox(self.tr("Join, Leave && Friendly Alias"))
            zt_manage_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            zt_manage_vbox = QVBoxLayout(zt_manage_box)
            zt_inputs = QHBoxLayout()
            self.zt_net_id_input = QLineEdit()
            self.zt_net_id_input.setPlaceholderText(self.tr("16-char hex Network ID"))
            self.zt_alias_input = QLineEdit()
            self.zt_alias_input.setPlaceholderText(self.tr("Optional friendly alias (e.g. Home Lab)"))
            zt_inputs.addWidget(self.zt_net_id_input, 1)
            zt_inputs.addWidget(self.zt_alias_input, 1)
            zt_manage_vbox.addLayout(zt_inputs)
            zt_btns = QHBoxLayout()
            zt_join = QPushButton(self.tr("Join Network"))
            zt_join.clicked.connect(self._join_zerotier)
            zt_leave = QPushButton(self.tr("Leave Network"))
            zt_leave.clicked.connect(self._leave_zerotier)
            zt_alias = QPushButton(self.tr("Save Alias"))
            zt_alias.clicked.connect(self._save_zerotier_alias)
            zt_btns.addWidget(zt_join)
            zt_btns.addWidget(zt_leave)
            zt_btns.addWidget(zt_alias)
            zt_btns.addStretch(1)
            zt_manage_vbox.addLayout(zt_btns)
            zt_layout.addWidget(zt_manage_box)

            zt_opt_box = QGroupBox(self.tr("Network Routing && DNS Options"))
            zt_opt_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            zt_opt_row = QHBoxLayout(zt_opt_box)
            self.zt_setting_combo = QComboBox()
            for opt in ("allowDefault", "allowDNS", "allowManaged"):
                self.zt_setting_combo.addItem(opt, opt)
            zt_opt_on = QPushButton(self.tr("Enable Option"))
            zt_opt_on.clicked.connect(lambda: self._apply_zerotier_setting(True))
            zt_opt_off = QPushButton(self.tr("Disable Option"))
            zt_opt_off.clicked.connect(lambda: self._apply_zerotier_setting(False))
            zt_opt_row.addWidget(self.zt_setting_combo, 1)
            zt_opt_row.addWidget(zt_opt_on)
            zt_opt_row.addWidget(zt_opt_off)
            zt_layout.addWidget(zt_opt_box)
            zt_layout.addStretch(1)
            tabs.addTab(_wrap_scroll(zt_tab), self.tr("ZeroTier"))

            # Proton VPN tab
            pv_tab = QWidget()
            pv_layout = QVBoxLayout(pv_tab)
            self.pv_status_label = _make_info_label(
                self.tr("Manage WireGuard profiles in KDE NetworkManager and kill-switch cleanup.")
            )
            pv_layout.addWidget(self.pv_status_label)
            pv_row = QHBoxLayout()
            pv_refresh = QPushButton(self.tr("Refresh Proton VPN"))
            pv_refresh.clicked.connect(self._refresh_protonvpn)
            pv_import = QPushButton(self.tr("Import WireGuard .conf..."))
            pv_import.clicked.connect(self._import_proton_wg)
            pv_fix = QPushButton(self.tr("Fix Kill Switch"))
            pv_fix.clicked.connect(self._fix_proton_ks)
            pv_row.addWidget(pv_refresh)
            pv_row.addWidget(pv_import)
            pv_row.addWidget(pv_fix)
            pv_row.addStretch(1)
            pv_layout.addLayout(pv_row)
            pv_layout.addStretch(1)
            tabs.addTab(_wrap_scroll(pv_tab), self.tr("Proton VPN"))

            # Virt-Manager (QEMU/KVM + libvirt) tab
            vm_tab = QWidget()
            vm_layout = QVBoxLayout(vm_tab)

            vm_box = QGroupBox(self.tr("Virt-Manager (QEMU/KVM + libvirt) on Kubuntu"))
            vm_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            vm_vbox = QVBoxLayout(vm_box)
            self.vm_status_label = _make_info_label(
                self.tr(
                    "Checking CPU VT-x/AMD-V, /dev/kvm, libvirt-daemon-system, "
                    "UEFI (OVMF), TPM 2.0 (swtpm), default NAT network, and libvirt/kvm groups..."
                )
            )
            vm_vbox.addWidget(self.vm_status_label)

            vm_row1 = QHBoxLayout()
            vm_refresh_btn = QPushButton(self.tr("Refresh KVM Status"))
            vm_refresh_btn.clicked.connect(self._refresh_virtmanager)
            self.vm_setup_btn = QPushButton(self.tr("Install && Configure Virt-Manager (KVM)"))
            self.vm_setup_btn.clicked.connect(self._setup_virtmanager)
            self.vm_open_btn = QPushButton(self.tr("Open Virt-Manager"))
            self.vm_open_btn.setProperty("kubukit_allow_while_busy", True)
            self.vm_open_btn.clicked.connect(lambda: self._open_kde_tool("virt-manager"))
            vm_row1.addWidget(vm_refresh_btn)
            vm_row1.addWidget(self.vm_setup_btn)
            vm_row1.addWidget(self.vm_open_btn)
            vm_row1.addStretch(1)
            vm_vbox.addLayout(vm_row1)

            vm_row2 = QHBoxLayout()
            vm_fix_net_btn = QPushButton(self.tr("Fix Default Network (virbr0 / UFW)"))
            vm_fix_net_btn.clicked.connect(self._fix_virtmanager_network)
            vm_fix_grp_btn = QPushButton(self.tr("Add User to libvirt && kvm Groups"))
            vm_fix_grp_btn.clicked.connect(self._fix_virtmanager_groups)
            vm_row2.addWidget(vm_fix_net_btn)
            vm_row2.addWidget(vm_fix_grp_btn)
            vm_row2.addStretch(1)
            vm_vbox.addLayout(vm_row2)

            vm_layout.addWidget(vm_box)
            vm_layout.addStretch(1)
            tabs.addTab(_wrap_scroll(vm_tab), self.tr("Virt-Manager (KVM)"))
            tabs.currentChanged.connect(self._on_integ_subtab_changed)

            layout.addWidget(tabs)
            return page

        def _refresh_dns(self) -> None:
            def _done(status: Any) -> None:
                _set_multiline_text(self.dns_status_label, status.summary)
                idx = self.dns_preset_combo.findData(status.active_preset)
                if idx >= 0:
                    self.dns_preset_combo.setCurrentIndex(idx)
                self.statusBar().showMessage(self.tr("DNS status updated."))

            self._start_worker(
                lambda token, _emit: self.controller.load_dns_status(token=token),
                _done,
                status_text=self.tr("Inspecting Global Private DNS status..."),
            )

        def _apply_dns_preset(self) -> None:
            preset = str(self.dns_preset_combo.currentData())
            dry_run = self._is_dry_run()
            self._start_worker(
                lambda token, emit: self.controller.apply_dns_preset(
                    preset, dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr(f"DNS preset '{preset}' processed."),
                    refresh_cb=self._refresh_dns,
                ),
            )

        def _flush_dns(self) -> None:
            dry_run = self._is_dry_run()
            self._start_worker(
                lambda token, emit: self.controller.flush_dns_cache(
                    dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events, self.tr("DNS cache flush processed.")
                ),
            )

        def _apply_waydroid_status(self, st: Any) -> None:
            self._last_waydroid_status = st
            init_str = (
                f"Initialized ({st.image_variant}, Android {st.android_version})"
                if st.initialized
                else "Not initialized"
            )
            _set_multiline_text(
                self.wd_status_label,
                self.tr(
                    f"Installed: {st.installed} | Image: {init_str} | Wayland: {st.wayland_session}\n"
                    f"Session: {st.session_status} | Container: {st.container_status} | "
                    f"Multi-window: {st.multi_window_enabled}"
                ),
            )
            self.wd_setup_btn.setText(
                self.tr("Verify / Update Waydroid")
                if (st.installed and st.initialized)
                else self.tr("Install && Initialize Waydroid")
            )
            arm_active = st.arm_translation if st.arm_translation != "none" else "Not installed"
            abis_note = st.abi_list or "x86_64, x86 only (ARM64/ARM32 APKs will fail without a layer)"
            _set_multiline_text(
                self.wd_arm_status_label,
                self.tr(
                    f"Active ARM Translation: {arm_active} | OverlayFS: {'enabled' if st.mount_overlays else 'disabled/uninitialized'}\n"
                    f"Detected CPU: {st.cpu_vendor.upper()} (Recommended layer: {st.recommended_arm_layer})\n"
                    f"Configured ABIs: {abis_note}\n"
                    "Note: libhoudini and libndk are mutually exclusive — switching automatically cleans the previous layer."
                ),
            )
            # Pre-select recommended layer when none is active, or current layer otherwise.
            target_layer = st.arm_translation if st.arm_translation in {"libhoudini", "libndk"} else st.recommended_arm_layer
            idx = self.wd_arm_combo.findData(target_layer)
            if idx >= 0:
                self.wd_arm_combo.setCurrentIndex(idx)
            self.wd_arm_install_btn.setText(
                self.tr("Reinstall / Switch ARM Layer")
                if st.arm_translation in {"libhoudini", "libndk"}
                else self.tr("Install ARM Translation")
            )

            mode_labels = {
                "igpu": "Integrated GPU (iGPU)",
                "dgpu": "Discrete GPU (dGPU)",
                "auto": "Automatic (Waydroid default)",
                "software": "Software Rendering (SwiftShader)",
                "custom": f"Custom ({st.drm_device})",
            }
            cur_mode_label = mode_labels.get(st.gpu_mode, st.gpu_mode)
            rec_mode_label = mode_labels.get(st.recommended_gpu_mode, st.recommended_gpu_mode)
            drm_display = st.drm_device or "automatic"
            gpu_lines = [
                f"Active GPU Mode: {cur_mode_label} | drm_device: {drm_display} | Recommended: {rec_mode_label}"
            ]
            if st.available_gpus:
                for gpu in st.available_gpus:
                    role_tag = "iGPU" if gpu.role == "igpu" else "dGPU"
                    if gpu.waydroid_hw_supported:
                        compat = "HW Accel Supported"
                    else:
                        compat = "Unsupported for Waydroid HW Accel (proprietary NVIDIA)"
                    gpu_lines.append(
                        f"- [{role_tag}] {gpu.model} ({gpu.driver}, {gpu.render_node}) — {compat}"
                    )
            else:
                gpu_lines.append("Detected GPUs: none reported via /dev/dri/by-path.")
            gpu_lines.append(
                "Tip: On Intel/AMD + NVIDIA hybrid laptops, pin Waydroid to Integrated GPU (iGPU) "
                "for smooth hardware acceleration. Discrete GPU acceleration works on AMD Radeon, "
                "Intel Arc, or Nouveau dGPUs."
            )
            _set_multiline_text(self.wd_gpu_status_label, self.tr("\n".join(gpu_lines)))
            target_gpu_mode = (
                st.gpu_mode
                if st.gpu_mode in {"igpu", "dgpu", "auto", "software"}
                else st.recommended_gpu_mode
            )
            gpu_idx = self.wd_gpu_combo.findData(target_gpu_mode)
            if gpu_idx >= 0:
                self.wd_gpu_combo.setCurrentIndex(gpu_idx)

        def _handle_waydroid_btn(self, action: str) -> None:
            dry_run = self._is_dry_run()
            if action == "refresh":
                self._start_worker(
                    lambda token, _emit: self.controller.load_waydroid_status(token=token),
                    self._apply_waydroid_status,
                    status_text=self.tr("Inspecting Waydroid & ARM translation status..."),
                )
            elif action == "fix":
                self._start_worker(
                    lambda token, emit: self.controller.fix_waydroid_network(
                        dry_run=dry_run, token=token, on_event=emit
                    ),
                    lambda events: self._report_job_result(
                        events,
                        self.tr("Waydroid UFW fix processed."),
                        refresh_cb=lambda: self._handle_waydroid_btn("refresh"),
                    ),
                    status_text=self.tr("Applying Waydroid UFW network rules..."),
                )
            elif action == "show-ui":
                self._start_worker(
                    lambda token, emit: self.controller.open_waydroid_ui(
                        dry_run=dry_run, token=token, on_event=emit
                    ),
                    lambda events: self._report_job_result(
                        events, self.tr("Waydroid Full UI launched.")
                    ),
                    status_text=self.tr("Launching Waydroid Full UI..."),
                )
            else:
                self._start_worker(
                    lambda token, emit: self.controller.control_waydroid(
                        action, dry_run=dry_run, token=token, on_event=emit
                    ),
                    lambda events: self._report_job_result(
                        events,
                        self.tr(f"Waydroid '{action}' processed."),
                        refresh_cb=lambda: self._handle_waydroid_btn("refresh"),
                    ),
                    status_text=self.tr(f"Running Waydroid '{action}'..."),
                )

        def _toggle_waydroid_multi_window(self, enabled: bool) -> None:
            dry_run = self._is_dry_run()
            self._start_worker(
                lambda token, emit: self.controller.set_waydroid_multi_window(
                    enabled, dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr("Waydroid multi-window updated."),
                    refresh_cb=lambda: self._handle_waydroid_btn("refresh"),
                ),
                status_text=self.tr("Updating Waydroid multi-window setting..."),
            )

        def _install_waydroid_apk(self) -> None:
            apk_path, _ = QFileDialog.getOpenFileName(
                self,
                self.tr("Select Android APK File"),
                "",
                self.tr("Android Packages (*.apk)"),
            )
            if not apk_path:
                return
            dry_run = self._is_dry_run()
            self._start_worker(
                lambda token, emit: self.controller.install_waydroid_apk(
                    Path(apk_path), dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events, self.tr("Waydroid APK installation processed.")
                ),
                status_text=self.tr(f"Installing {Path(apk_path).name} into Waydroid..."),
            )

        def _open_waydroid_storage(self) -> None:
            info = self.controller.inspect_waydroid_storage()
            state = info["state"]
            storage_path = info["storage_path"]

            if state == "accessible":
                try:
                    opened = self.controller.open_waydroid_storage()
                    self.statusBar().showMessage(
                        self.tr(f"Opened Waydroid storage folder: {opened}")
                    )
                except OSError as exc:
                    QMessageBox.warning(self, self.tr("Open Waydroid Storage"), str(exc))
                return

            if state == "permission-denied":
                dry_run = self._is_dry_run()
                reply = QMessageBox.question(
                    self,
                    self.tr("Grant Access to Waydroid Internal Storage"),
                    self.tr(
                        f"Waydroid's Android internal storage ({storage_path}) is currently owned "
                        "by Android's media user (UID 1023), so Dolphin cannot open it yet.\n\n"
                        "Grant safe POSIX ACL access for your user (preserves Android ownership, "
                        "no chmod 777) and open it now?"
                    ),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.Yes,
                )
                if reply != QMessageBox.StandardButton.Yes:
                    return

                def _after_grant(events: list[ProgressEvent]) -> None:
                    self._report_job_result(
                        events,
                        self.tr("Waydroid storage access updated."),
                        show_dialog=True,
                    )
                    detail_ev = next((ev for ev in reversed(events) if ev.payload), None)
                    payload = detail_ev.payload if detail_ev else {}
                    if payload.get("ok") is True and not payload.get("dry_run"):
                        try:
                            opened = self.controller.open_waydroid_storage()
                            self.statusBar().showMessage(
                                self.tr(f"Opened Waydroid storage folder: {opened}")
                            )
                        except OSError as exc:
                            QMessageBox.warning(self, self.tr("Open Waydroid Storage"), str(exc))

                self._start_worker(
                    lambda token, emit: self.controller.grant_waydroid_storage_access(
                        dry_run=dry_run, token=token, on_event=emit
                    ),
                    _after_grant,
                    status_text=self.tr(
                        "Previewing Waydroid storage ACL access..."
                        if dry_run
                        else "Granting safe POSIX ACL access to Waydroid internal storage..."
                    ),
                    cancellable=dry_run,
                )
                return

            if state == "uninitialized":
                QMessageBox.information(
                    self,
                    self.tr("Waydroid Storage Not Initialized Yet"),
                    self.tr(
                        f"Android internal storage ({storage_path}) has not been created yet.\n\n"
                        "Start Waydroid at least once to initialize /sdcard. "
                        "Opening ~/.local/share/waydroid for now."
                    ),
                )
                try:
                    self.controller.open_waydroid_storage(use_fallback=True)
                except OSError as exc:
                    QMessageBox.warning(self, self.tr("Open Waydroid Storage"), str(exc))
                return

            QMessageBox.information(
                self,
                self.tr("Waydroid Storage Not Found"),
                self.tr(
                    "No Waydroid user folder (~/.local/share/waydroid) was found yet.\n\n"
                    "Install, initialize, and start Waydroid at least once first."
                ),
            )

        def _setup_waydroid(self) -> None:
            variant = str(self.wd_variant_combo.currentData() or "gapps")
            dry_run = self._is_dry_run()
            st = self._last_waydroid_status
            if (
                not dry_run
                and st is not None
                and st.installed
                and st.initialized
                and not self._confirm_already_installed(
                    self.tr("Waydroid Already Installed"),
                    self.tr(
                        f"Waydroid is already installed and initialized ({st.image_variant}).\n\n"
                        "Continue to verify/update the official Waydroid APT package? "
                        "(Your existing Android image and apps will be preserved.)"
                    ),
                )
            ):
                return
            self._start_worker(
                lambda token, emit: self.controller.setup_waydroid(
                    variant=variant, dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr(f"Waydroid ({variant.upper()}) setup processed."),
                    refresh_cb=lambda: self._handle_waydroid_btn("refresh"),
                    show_dialog=True,
                ),
                status_text=self.tr(
                    f"Previewing Waydroid ({variant.upper()}) setup..."
                    if dry_run
                    else f"Installing & initializing Waydroid ({variant.upper()}) — may take several minutes..."
                ),
                cancellable=dry_run,
            )

        def _install_waydroid_arm(self) -> None:
            layer = str(self.wd_arm_combo.currentData() or "libhoudini")
            dry_run = self._is_dry_run()
            st = self._last_waydroid_status
            if not dry_run and st is not None and st.arm_translation in {"libhoudini", "libndk"}:
                if st.arm_translation == layer:
                    msg = self.tr(
                        f"{layer} is already configured in Waydroid.\n\n"
                        "Re-download and reinstall the SHA-256 verified overlay? "
                        "(Your Waydroid container will restart briefly.)"
                    )
                else:
                    msg = self.tr(
                        f"Waydroid currently uses {st.arm_translation}.\n\n"
                        f"Switch to {layer}? KubuKit will cleanly remove {st.arm_translation} "
                        "first so the two layers do not conflict, then restart the container."
                    )
                if not self._confirm_already_installed(
                    self.tr("Confirm ARM Translation Change"), msg
                ):
                    return
            self._start_worker(
                lambda token, emit: self.controller.install_waydroid_arm(
                    layer, dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr(f"Waydroid {layer} ARM64/ARM32 installation processed."),
                    refresh_cb=lambda: self._handle_waydroid_btn("refresh"),
                    show_dialog=True,
                ),
                status_text=self.tr(
                    f"Previewing {layer} ARM64/ARM32 installation..."
                    if dry_run
                    else f"Downloading & installing {layer} (ARM64 + ARM32) — verifying SHA-256..."
                ),
                cancellable=dry_run,
            )

        def _remove_waydroid_arm(self) -> None:
            dry_run = self._is_dry_run()
            if not dry_run and not self._confirm_already_installed(
                self.tr("Remove Waydroid ARM Translation"),
                self.tr(
                    "Remove libhoudini/libndk from /var/lib/waydroid/overlay and restore "
                    "native x86_64 properties?\n\n"
                    "ARM64/ARM32-only Android apps will stop launching until you reinstall "
                    "a translation layer."
                ),
            ):
                return
            self._start_worker(
                lambda token, emit: self.controller.remove_waydroid_arm(
                    dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr("Waydroid ARM translation removal processed."),
                    refresh_cb=lambda: self._handle_waydroid_btn("refresh"),
                    show_dialog=True,
                ),
                status_text=self.tr(
                    "Previewing Waydroid ARM layer removal..."
                    if dry_run
                    else "Removing Waydroid ARM translation layer..."
                ),
                cancellable=dry_run,
            )

        def _apply_waydroid_gpu(self) -> None:
            mode = str(self.wd_gpu_combo.currentData() or "auto")
            self._run_waydroid_gpu_mode(mode)

        def _reset_waydroid_gpu(self) -> None:
            self._run_waydroid_gpu_mode("auto")

        def _run_waydroid_gpu_mode(self, mode: str) -> None:
            dry_run = self._is_dry_run()
            st = self._last_waydroid_status
            if not dry_run and mode == "dgpu" and st is not None:
                dgpu = next((g for g in st.available_gpus if g.role == "dgpu"), None)
                if dgpu is not None and not dgpu.waydroid_hw_supported:
                    QMessageBox.warning(
                        self,
                        self.tr("Discrete GPU Unsupported by Waydroid"),
                        self.tr(
                            f"Your discrete GPU ({dgpu.model}) uses the proprietary "
                            f"'{dgpu.driver}' driver, which Waydroid does not support for "
                            "Mesa/GBM hardware acceleration.\n\n"
                            "On hybrid laptops, select 'Integrated GPU (Intel/AMD iGPU)' for "
                            "smooth hardware acceleration, or choose 'Software Rendering "
                            "(SwiftShader)' on NVIDIA-only desktops."
                        ),
                    )
                    return
            self._start_worker(
                lambda token, emit: self.controller.set_waydroid_gpu_mode(
                    mode, dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr(f"Waydroid GPU mode '{mode}' updated."),
                    refresh_cb=lambda: self._handle_waydroid_btn("refresh"),
                    show_dialog=True,
                ),
                status_text=self.tr(
                    f"Previewing Waydroid GPU mode '{mode}'..."
                    if dry_run
                    else f"Configuring Waydroid GPU mode '{mode}' and regenerating container config..."
                ),
                cancellable=dry_run,
            )

        def _refresh_zerotier(self) -> None:
            self._start_worker(
                lambda token, _emit: self.controller.list_zerotier_networks(token=token),
                lambda nets: _set_multiline_text(
                    self.zt_status_label,
                    "\n".join(
                        f"- {n.alias or n.name or n.network_id} ({n.network_id}): {n.status} "
                        f"[IPs: {', '.join(n.assigned_ips) or 'none'} | "
                        f"allowDefault={n.allow_default}, allowDNS={n.allow_dns}, allowManaged={n.allow_managed}]"
                        for n in nets
                    )
                    or self.tr("No ZeroTier networks found (or zerotier-cli is not installed)."),
                ),
                status_text=self.tr("Listing ZeroTier networks..."),
            )

        def _join_zerotier(self) -> None:
            net_id = self.zt_net_id_input.text().strip()
            alias = self.zt_alias_input.text().strip() or None
            if not net_id:
                QMessageBox.information(
                    self, self.tr("ZeroTier"), self.tr("Enter a 16-character hexadecimal Network ID.")
                )
                return
            dry_run = self._is_dry_run()
            self._start_worker(
                lambda token, emit: self.controller.join_zerotier_network(
                    net_id, alias=alias, dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr(f"ZeroTier join processed for {net_id}."),
                    refresh_cb=self._refresh_zerotier,
                ),
                status_text=self.tr(f"Joining ZeroTier network {net_id}..."),
            )

        def _leave_zerotier(self) -> None:
            net_id = self.zt_net_id_input.text().strip()
            if not net_id:
                QMessageBox.information(
                    self, self.tr("ZeroTier"), self.tr("Enter the Network ID to leave.")
                )
                return
            dry_run = self._is_dry_run()
            self._start_worker(
                lambda token, emit: self.controller.leave_zerotier_network(
                    net_id, dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr(f"ZeroTier leave processed for {net_id}."),
                    refresh_cb=self._refresh_zerotier,
                ),
                status_text=self.tr(f"Leaving ZeroTier network {net_id}..."),
            )

        def _save_zerotier_alias(self) -> None:
            net_id = self.zt_net_id_input.text().strip()
            alias = self.zt_alias_input.text().strip()
            try:
                self.controller.set_zerotier_alias(net_id, alias)
            except Exception as exc:  # noqa: BLE001 — display friendly validation notice
                QMessageBox.warning(self, self.tr("ZeroTier Alias"), str(exc))
                return
            self.statusBar().showMessage(self.tr(f"Saved ZeroTier alias for {net_id}."))
            self._refresh_zerotier()

        def _apply_zerotier_setting(self, enabled: bool) -> None:
            net_id = self.zt_net_id_input.text().strip()
            if not net_id:
                QMessageBox.information(
                    self, self.tr("ZeroTier"), self.tr("Enter a 16-character hexadecimal Network ID.")
                )
                return
            setting = str(self.zt_setting_combo.currentData())
            dry_run = self._is_dry_run()
            self._start_worker(
                lambda token, emit: self.controller.set_zerotier_setting(
                    net_id, setting, enabled=enabled, dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr(f"Updated ZeroTier '{setting}' for {net_id}."),
                    refresh_cb=self._refresh_zerotier,
                ),
                status_text=self.tr(f"Updating ZeroTier setting '{setting}'..."),
            )

        def _refresh_protonvpn(self) -> None:
            def _done(st: Any) -> None:
                wg = ", ".join(st.wireguard_connections) or "none"
                ks = ", ".join(st.killswitch_interfaces) or "none"
                _set_multiline_text(
                    self.pv_status_label,
                    self.tr(
                        f"Official app installed: {st.official_app_installed}\n"
                        f"WireGuard connections: {wg}\n"
                        f"Active kill-switch interfaces: {ks}"
                    ),
                )
                self.statusBar().showMessage(self.tr("Proton VPN status updated."))

            self._start_worker(
                lambda token, _emit: self.controller.load_protonvpn_status(token=token),
                _done,
                status_text=self.tr("Inspecting Proton VPN and WireGuard status..."),
            )

        def _import_proton_wg(self) -> None:
            path, _ = QFileDialog.getOpenFileName(
                self,
                self.tr("Select WireGuard Configuration"),
                "",
                self.tr("WireGuard Config (*.conf)"),
            )
            if not path:
                return
            dry_run = self._is_dry_run()
            self._start_worker(
                lambda token, emit: self.controller.import_proton_wireguard(
                    Path(path), dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr("WireGuard import processed."),
                    refresh_cb=self._refresh_protonvpn,
                ),
            )

        def _fix_proton_ks(self) -> None:
            dry_run = self._is_dry_run()
            self._start_worker(
                lambda token, emit: self.controller.fix_proton_killswitch(
                    dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr("Proton VPN kill-switch cleanup processed."),
                    refresh_cb=self._refresh_protonvpn,
                ),
            )

        def _refresh_virtmanager(self) -> None:
            def _done(st: Any) -> None:
                self._latest_vm_status = st
                free_str = (
                    format_bytes(st.images_free_bytes)
                    if st.images_free_bytes is not None
                    else "unknown"
                )
                vms_str = (
                    ", ".join(f"{vm['name']} ({vm['state']})" for vm in st.vms)
                    if st.vms
                    else "none detected"
                )
                warnings_block = (
                    "\n" + "\n".join(f"! {w}" for w in st.warnings) if st.warnings else ""
                )
                tips_block = "\n" + "\n".join(f"Tip: {t}" for t in st.tips) if st.tips else ""
                _set_multiline_text(
                    self.vm_status_label,
                    self.tr(
                        f"{st.summary}\n"
                        f"CPU Virtualization: {st.cpu_virt_extension} | "
                        f"/dev/kvm: {'present' if st.dev_kvm_exists else 'MISSING'}\n"
                        f"Packages: virt-manager={'INSTALLED' if st.virt_manager_installed else 'missing'} | "
                        f"libvirt-daemon-system={'INSTALLED' if st.libvirt_daemon_installed else 'missing'} | "
                        f"QEMU={'INSTALLED' if st.qemu_installed else 'missing'} | "
                        f"OVMF={'INSTALLED' if st.ovmf_installed else 'missing'} | "
                        f"TPM 2.0 (swtpm)={'INSTALLED' if st.swtpm_installed else 'missing'}\n"
                        f"Network (default/virbr0): "
                        f"active={'yes' if st.default_network_active else 'no'} | "
                        f"autostart={'yes' if st.default_network_autostart else 'no'} | "
                        f"UFW={'active' if st.ufw_active else 'inactive'}\n"
                        f"User groups: libvirt={'yes' if st.user_in_libvirt_group else 'NO'} | "
                        f"kvm={'yes' if st.user_in_kvm_group else 'NO'} | "
                        f"VM storage free: {free_str}\n"
                        f"Virtual Machines: {vms_str}"
                        f"{warnings_block}"
                        f"{tips_block}"
                    ),
                )
                stack_ready = (
                    st.virt_manager_installed
                    and st.libvirt_daemon_installed
                    and st.qemu_installed
                    and st.ovmf_installed
                    and st.swtpm_installed
                )
                if stack_ready:
                    self.vm_setup_btn.setText(self.tr("Verify / Update Virt-Manager (KVM)"))
                else:
                    self.vm_setup_btn.setText(self.tr("Install && Configure Virt-Manager (KVM)"))
                self.vm_open_btn.setEnabled(bool(st.virt_manager_installed))
                self.statusBar().showMessage(self.tr("Virt-Manager KVM status updated."))

            self._start_worker(
                lambda token, _emit: self.controller.load_virtmanager_status(token=token),
                _done,
                status_text=self.tr("Inspecting QEMU/KVM and Virt-Manager readiness..."),
            )

        def _setup_virtmanager(self) -> None:
            dry_run = self._is_dry_run()
            if not dry_run and self._latest_vm_status is not None:
                st = self._latest_vm_status
                stack_ready = (
                    st.virt_manager_installed
                    and st.libvirt_daemon_installed
                    and st.qemu_installed
                    and st.ovmf_installed
                    and st.swtpm_installed
                )
                if stack_ready and not self._confirm_already_installed(
                    self.tr("Virt-Manager (KVM) Already Installed"),
                    self.tr(
                        "Virt-Manager, QEMU/KVM, libvirt, OVMF, and swtpm are already installed.\n\n"
                        "Do you want to re-verify packages, libvirtd, default network, and groups?"
                    ),
                ):
                    return
            self._start_worker(
                lambda token, emit: self.controller.setup_virtmanager(
                    dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr("Virt-Manager KVM setup processed."),
                    refresh_cb=self._refresh_virtmanager,
                    show_dialog=True,
                ),
                status_text=self.tr(
                    "Previewing Virt-Manager (KVM) setup..."
                    if dry_run
                    else "Installing & configuring Virt-Manager, QEMU/KVM, libvirt, OVMF, and swtpm..."
                ),
                cancellable=dry_run,
            )

        def _fix_virtmanager_network(self) -> None:
            dry_run = self._is_dry_run()
            self._start_worker(
                lambda token, emit: self.controller.fix_virtmanager_network(
                    dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr("Virt-Manager default network & UFW rules updated."),
                    refresh_cb=self._refresh_virtmanager,
                    show_dialog=True,
                ),
                status_text=self.tr(
                    "Previewing libvirtd & default network (virbr0) fix..."
                    if dry_run
                    else "Configuring libvirtd, default NAT network (virbr0), and UFW..."
                ),
                cancellable=dry_run,
            )

        def _fix_virtmanager_groups(self) -> None:
            dry_run = self._is_dry_run()
            self._start_worker(
                lambda token, emit: self.controller.fix_virtmanager_groups(
                    dry_run=dry_run, token=token, on_event=emit
                ),
                lambda events: self._report_job_result(
                    events,
                    self.tr("libvirt & kvm user group update processed."),
                    refresh_cb=self._refresh_virtmanager,
                    show_dialog=True,
                ),
                status_text=self.tr(
                    "Previewing libvirt & kvm group membership update..."
                    if dry_run
                    else "Adding desktop user to libvirt and kvm groups..."
                ),
            )

    return KubuKitMainWindow()
