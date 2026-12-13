from __future__ import annotations

import sys
from importlib.metadata import version
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine

from .controller import ImageAgentController
from .settings import ImageAgentSettings


def main() -> int:
    application = QGuiApplication(sys.argv)
    application.setApplicationName("Image Agent")
    app_version = version("local-image-agent")
    application.setApplicationVersion(app_version)
    settings = ImageAgentSettings(parent=application)

    project_icon = Path(__file__).resolve().parents[1] / "assets" / "image-agent.svg"
    if project_icon.is_file():
        application.setWindowIcon(QIcon(str(project_icon)))

    controller = ImageAgentController()
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("backend", controller)
    engine.rootContext().setContextProperty("appVersion", app_version)
    engine.rootContext().setContextProperty("appSettings", settings)
    engine.load(QUrl.fromLocalFile(str(Path(__file__).parent / "qml" / "Main.qml")))
    if not engine.rootObjects():
        return 1

    controller.refreshModels()
    return application.exec()
