from __future__ import annotations

from PySide6.QtCore import Property, QObject, QSettings, Signal, Slot


class ImageAgentSettings(QObject):
    """Persistent GUI preferences owned by the desktop application."""

    themeModeChanged = Signal()

    def __init__(self, settings_path: str | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._settings = (
            QSettings(settings_path, QSettings.IniFormat)
            if settings_path is not None
            else QSettings("ImageAgent", "ImageAgent")
        )
        try:
            theme_mode = int(self._settings.value("themeMode", 0))
        except (TypeError, ValueError):
            theme_mode = 0
        self._theme_mode = theme_mode if theme_mode in (0, 1, 2) else 0

    @Property(int, notify=themeModeChanged)
    def themeMode(self) -> int:
        return self._theme_mode

    @Slot(int)
    def setThemeMode(self, value: int) -> None:
        if value not in (0, 1, 2) or value == self._theme_mode:
            return
        self._theme_mode = value
        self._settings.setValue("themeMode", value)
        self._settings.sync()
        self.themeModeChanged.emit()
