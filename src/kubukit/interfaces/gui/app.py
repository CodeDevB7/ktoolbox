"""GUI entry point for `kubukit-gui` using system Qt 6 / KDE Breeze (Task 4.1)."""

from __future__ import annotations

import sys

from kubukit.interfaces.gui.controller import GuiController
from kubukit.interfaces.gui.window import create_main_window, load_app_icon


def main(
    argv: list[str] | None = None,
    *,
    controller: GuiController | None = None,
) -> int:
    """Launch the native KDE Qt 6 GUI (lazy-imports PyQt6)."""
    try:
        from PyQt6.QtWidgets import QApplication  # type: ignore[import-not-found]
    except ImportError:
        print(
            "KubuKit GUI requires Qt 6 (PyQt6). On Kubuntu, install the "
            "system package 'python3-pyqt6' (or 'pip install kubukit[gui]').",
            file=sys.stderr,
        )
        return 1

    app = QApplication(sys.argv if argv is None else ["kubukit-gui", *argv])
    app.setApplicationName("KubuKit")
    app.setOrganizationName("KubuKit")
    app.setDesktopFileName("org.kubukit.app")
    app.setWindowIcon(load_app_icon())

    active_controller = controller or GuiController()
    window = create_main_window(active_controller)
    window.show()
    return int(app.exec())


if __name__ == "__main__":
    sys.exit(main())
