import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: root
    objectName: "mainWindow"
    width: 1440
    height: 900
    minimumWidth: 1120
    minimumHeight: 760
    visible: true
    title: "Image Agent — 0.3.0"

    property bool english: false
    property string selectedOperation: "generate"
    property int themeMode: typeof appSettings === "undefined" ? 0 : appSettings.themeMode
    readonly property bool darkMode: themeMode === 2
        || (themeMode === 0 && Qt.styleHints.colorScheme === Qt.ColorScheme.Dark)
    property var backendObject: typeof backend === "undefined" ? null : backend

    color: darkMode ? "#171a21" : "#eef1f5"

    palette.window: root.darkMode ? "#20242d" : "#ffffff"
    palette.windowText: root.darkMode ? "#e8edf4" : "#17212f"
    palette.base: root.darkMode ? "#171b23" : "#fbfcfd"
    palette.alternateBase: root.darkMode ? "#252b36" : "#f5f7fa"
    palette.text: root.darkMode ? "#e8edf4" : "#263447"
    palette.button: root.darkMode ? "#2a303b" : "#ffffff"
    palette.buttonText: root.darkMode ? "#e8edf4" : "#263447"
    palette.highlight: root.darkMode ? "#315f9d" : "#2866b2"
    palette.highlightedText: "#ffffff"
    palette.placeholderText: root.darkMode ? "#8995a5" : "#8793a2"
    palette.mid: root.darkMode ? "#46505e" : "#dce2e9"
    palette.dark: root.darkMode ? "#11151c" : "#dce2e9"
    palette.light: root.darkMode ? "#353d49" : "#ffffff"

    header: Rectangle {
        color: root.darkMode ? "#20242d" : "#ffffff"
        implicitHeight: 88
        border.color: root.darkMode ? "#343c49" : "#dce2e9"
        border.width: 1

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 22
            anchors.rightMargin: 22
            spacing: 14

            Image {
                source: root.backendObject ? root.backendObject.iconUrl : ""
                sourceSize.width: 42
                sourceSize.height: 42
                fillMode: Image.PreserveAspectFit
                Layout.preferredWidth: 42
                Layout.preferredHeight: 42
            }

            ColumnLayout {
                Layout.preferredWidth: 165
                spacing: 2
                Label {
                    text: "Image Agent"
                    font.pixelSize: 21
                    font.weight: Font.DemiBold
                    color: root.darkMode ? "#f0f3f8" : "#17212f"
                }
                Label {
                    text: root.english ? "Desktop · 0.3.0" : "Desktop · 0.3.0"
                    font.pixelSize: 11
                    color: root.darkMode ? "#a4afbd" : "#687586"
                }
            }

            OperationSelector {
                Layout.fillWidth: true
                english: root.english
                darkMode: root.darkMode
                selectedOperation: root.selectedOperation
                onOperationSelected: function(operationId) {
                    root.selectedOperation = operationId
                }
            }

            Rectangle {
                radius: 14
                color: root.backendObject && root.backendObject.error.length > 0
                    ? (root.darkMode ? "#492927" : "#fcebea")
                    : (root.backendObject && root.backendObject.busy
                        ? (root.darkMode ? "#40351f" : "#fff5df")
                        : (root.darkMode ? "#20392d" : "#edf5ef"))
                border.color: root.backendObject && root.backendObject.error.length > 0
                    ? (root.darkMode ? "#70413d" : "#efcfcc")
                    : (root.backendObject && root.backendObject.busy
                        ? (root.darkMode ? "#6d552c" : "#f0dfb8")
                        : (root.darkMode ? "#315b43" : "#d5e8d9"))
                implicitWidth: statusLabel.implicitWidth + 24
                implicitHeight: 30
                Label {
                    id: statusLabel
                    anchors.centerIn: parent
                    text: root.backendObject
                        ? (root.backendObject.busy
                            ? (root.english ? "WORKING" : "PRACA")
                            : (root.backendObject.error.length > 0
                                ? (root.english ? "ERROR" : "BŁĄD")
                                : (root.english ? "READY" : "GOTOWY")))
                        : (root.english ? "OFFLINE" : "OFFLINE")
                    font.pixelSize: 10
                    font.weight: Font.DemiBold
                    color: root.backendObject && root.backendObject.error.length > 0
                        ? (root.darkMode ? "#f0aaa5" : "#a63d38")
                        : (root.backendObject && root.backendObject.busy
                            ? (root.darkMode ? "#e9c47b" : "#91651b")
                            : (root.darkMode ? "#8bd5a5" : "#267044"))
                }
            }

            ThemedComboBox {
                darkMode: root.darkMode
                objectName: "languageSelector"
                model: ["PL", "EN"]
                currentIndex: root.english ? 1 : 0
                implicitWidth: 76
                onActivated: function(index) { root.english = index === 1 }
            }

            ThemedComboBox {
                darkMode: root.darkMode
                objectName: "themeSelector"
                model: root.english
                    ? ["System", "Light", "Dark"]
                    : ["Systemowy", "Jasny", "Ciemny"]
                currentIndex: root.themeMode
                implicitWidth: 112
                onActivated: function(index) {
                    if (typeof appSettings !== "undefined" && appSettings !== null)
                        appSettings.setThemeMode(index)
                    else
                        root.themeMode = index
                }
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 22
        spacing: 16

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 18

            Rectangle {
                Layout.preferredWidth: 410
                Layout.minimumWidth: 360
                Layout.fillHeight: true
                radius: 14
                color: root.darkMode ? "#20242d" : "#ffffff"
                border.color: root.darkMode ? "#343c49" : "#dce2e9"

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 18
                    spacing: 14

                    RowLayout {
                        Layout.fillWidth: true
                        Label {
                            text: root.english ? "Parameters" : "Parametry"
                            font.pixelSize: 16
                            font.weight: Font.DemiBold
                            color: root.darkMode ? "#e8edf4" : "#17212f"
                        }
                        Item { Layout.fillWidth: true }
                        Label {
                            text: root.backendObject && root.backendObject.busy
                                ? (root.english ? "RUNNING" : "W TRAKCIE")
                                : (root.english ? "READY" : "GOTOWY")
                            color: root.darkMode ? "#9aa7b8" : "#7a8796"
                            font.pixelSize: 10
                            font.weight: Font.Bold
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        height: 1
                        color: root.darkMode ? "#343c49" : "#e7ebf0"
                    }

                    Loader {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        sourceComponent: root.selectedOperation === "generate"
                            ? generationPanel
                            : root.selectedOperation === "upscale"
                                ? upscalePanel
                                : convertPanel
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                radius: 14
                color: root.darkMode ? "#20242d" : "#ffffff"
                border.color: root.darkMode ? "#343c49" : "#dce2e9"

                ImagePreview {
                    anchors.fill: parent
                    anchors.margins: 18
                    english: root.english
                    darkMode: root.darkMode
                    backend: root.backendObject
                }
            }
        }

        OperationStatus {
            Layout.fillWidth: true
            english: root.english
            darkMode: root.darkMode
            backend: root.backendObject
        }
    }

    Component {
        id: generationPanel
        GenerationPanel {
            english: root.english
            darkMode: root.darkMode
            backend: root.backendObject
        }
    }
    Component {
        id: upscalePanel
        UpscalePanel {
            english: root.english
            darkMode: root.darkMode
            backend: root.backendObject
        }
    }
    Component {
        id: convertPanel
        ConvertPanel {
            english: root.english
            darkMode: root.darkMode
            backend: root.backendObject
        }
    }
}