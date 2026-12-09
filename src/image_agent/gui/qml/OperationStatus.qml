import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Rectangle {
    id: root
    objectName: "operationStatus"
    property bool english: false
    property bool darkMode: false
    property var backend: null
    function displayStatus() {
        if (!root.backend)
            return root.english ? "Prototype" : "Prototyp"
        if (!root.english)
            return root.backend.status
        var translations = {
            "Gotowy": "Ready",
            "Modele odświeżone": "Models refreshed",
            "Pobieranie katalogu modeli": "Loading model catalog",
            "Generowanie obrazu": "Generating image",
            "Skalowanie obrazu": "Upscaling image",
            "Konwersja obrazu": "Converting image",
            "Zapisywanie zaakceptowanego wyniku": "Saving accepted result",
            "Gotowy podgląd — zapisz lub odrzuć": "Preview ready — save or discard",
            "Zapisano wynik": "Result saved",
            "Wynik odrzucony": "Result discarded",
            "Błąd operacji": "Operation error"
        }
        return translations[root.backend.status] || root.backend.status
    }
    implicitHeight: 150
    radius: 14
    color: root.darkMode ? "#20242d" : "#ffffff"
    border.color: root.darkMode ? "#343c49" : "#dce2e9"

    ApplicationWindow {
        id: errorDetailsWindow
        objectName: "errorDetailsWindow"
        visible: false
        title: root.english ? "Error details" : "Szczegóły błędu"
        width: Math.min(root.Window.width * 0.8, 960)
        height: Math.min(root.Window.height * 0.8, 680)
        minimumWidth: 560
        minimumHeight: 360
        flags: Qt.Dialog
        modality: Qt.NonModal
        transientParent: root.Window.window
        color: root.darkMode ? "#171b23" : "#ffffff"
        palette.window: root.darkMode ? "#20242d" : "#ffffff"
        palette.windowText: root.darkMode ? "#e8edf4" : "#17212f"
        palette.base: root.darkMode ? "#171b23" : "#fbfcfd"
        palette.text: root.darkMode ? "#e8edf4" : "#263447"
        palette.button: root.darkMode ? "#2a303b" : "#ffffff"
        palette.buttonText: root.darkMode ? "#e8edf4" : "#263447"

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 18
            spacing: 12

            RowLayout {
                Layout.fillWidth: true
                Label {
                    text: root.english ? "Full error report" : "Pełny raport błędu"
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                }
                Item { Layout.fillWidth: true }
                Button {
                    text: root.english ? "Close" : "Zamknij"
                    onClicked: errorDetailsWindow.close()
                }
            }

            TextArea {
                objectName: "errorDetailsTextArea"
                Layout.fillWidth: true
                Layout.fillHeight: true
                readOnly: true
                wrapMode: TextEdit.Wrap
                text: root.backend ? root.backend.errorDetails : ""
                selectByMouse: true
                font.family: "monospace"
                color: root.darkMode ? "#e8edf4" : "#263447"
                background: Rectangle {
                    color: root.darkMode ? "#11151c" : "#f5f7fa"
                    border.color: root.darkMode ? "#46505e" : "#dce2e9"
                    radius: 8
                }
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 8

        RowLayout {
            Layout.fillWidth: true
            Label {
                text: root.english ? "Operation status" : "Informacje o operacji"
                font.pixelSize: 14
                font.weight: Font.DemiBold
                color: root.darkMode ? "#edf2f8" : "#17212f"
            }
            Item { Layout.fillWidth: true }
            BusyIndicator {
                running: root.backend ? root.backend.busy : false
                visible: running
                implicitWidth: 24
                implicitHeight: 24
            }
            Label {
                text: root.displayStatus()
                font.pixelSize: 10
                font.weight: Font.DemiBold
                color: root.backend && root.backend.error.length > 0
                    ? (root.darkMode ? "#f0aaa5" : "#a63d38")
                    : (root.darkMode ? "#8bd5a5" : "#267044")
            }
        }

        Label {
            Layout.fillWidth: true
            visible: root.backend && root.backend.warning.length > 0
            text: (root.english ? "Warning: " : "Ostrzeżenie: ") + (root.backend ? root.backend.warning : "")
            wrapMode: Text.WordWrap
            color: root.darkMode ? "#e9c47b" : "#91651b"
            font.pixelSize: 10
        }

        RowLayout {
            Layout.fillWidth: true
            visible: root.backend && root.backend.error.length > 0
            Label {
                Layout.fillWidth: true
                text: root.backend ? root.backend.error : ""
                wrapMode: Text.WordWrap
                color: root.darkMode ? "#f0aaa5" : "#a63d38"
                font.pixelSize: 10
            }
            Button {
                objectName: "errorDetailsButton"
                text: root.english ? "Details" : "Szczegóły"
                onClicked: {
                    errorDetailsWindow.visible = true
                    errorDetailsWindow.raise()
                    errorDetailsWindow.requestActivate()
                }
            }
        }

        Label {
            Layout.fillWidth: true
            text: root.backend && root.backend.savedPath.length > 0
                ? (root.english ? "Saved path: " : "Ścieżka zapisu: ") + root.backend.savedPath
                : (root.english ? "No saved file yet" : "Brak zapisanego pliku")
            wrapMode: Text.WrapAnywhere
            font.pixelSize: 10
            color: root.darkMode ? "#a4afbd" : "#718096"
        }

        RowLayout {
            Layout.fillWidth: true
            Item { Layout.fillWidth: true }
            Button {
                text: root.english ? "Refresh models" : "Odśwież modele"
                enabled: root.backend && !root.backend.busy
                onClicked: root.backend.refreshModels()
            }
        }
    }
}