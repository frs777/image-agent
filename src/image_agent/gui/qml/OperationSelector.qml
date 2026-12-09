import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

RowLayout {
    id: root
    property bool english: false
    property bool darkMode: false
    property string selectedOperation: "generate"
    signal operationSelected(string operationId)
    spacing: 7

    Repeater {
        model: [
            { id: "generate", pl: "Generowanie", en: "Generate", hintPl: "Z promptu", hintEn: "From prompt" },
            { id: "upscale", pl: "Skalowanie", en: "Upscale", hintPl: "Zwiększ rozdzielczość", hintEn: "Increase resolution" },
            { id: "convert", pl: "Zmiana formatu", en: "Convert", hintPl: "Konwersja pliku", hintEn: "Convert file" }
        ]

        delegate: Button {
            required property var modelData
            Layout.fillWidth: true
            Layout.minimumWidth: 112
            Layout.preferredHeight: 54
            checkable: true
            checked: root.selectedOperation === modelData.id
            onClicked: root.operationSelected(modelData.id)

            contentItem: ColumnLayout {
                spacing: 2
                Label {
                    Layout.alignment: Qt.AlignHCenter
                    text: root.english ? modelData.en : modelData.pl
                    font.pixelSize: 12
                    font.weight: Font.DemiBold
                    color: root.darkMode ? "#edf2f8" : "#1d2938"
                }
                Label {
                    Layout.alignment: Qt.AlignHCenter
                    text: root.english ? modelData.hintEn : modelData.hintPl
                    font.pixelSize: 9
                    color: root.darkMode ? "#a4afbd" : "#748194"
                }
            }
            background: Rectangle {
                radius: 9
                color: checked
                    ? (root.darkMode ? "#293d57" : "#edf4fd")
                    : (parent.hovered
                        ? (root.darkMode ? "#2a303b" : "#f7f9fb")
                        : "transparent")
                border.width: 1
                border.color: checked
                    ? (root.darkMode ? "#496d98" : "#b9d0ef")
                    : (root.darkMode ? "#3a4351" : "#e5e9ef")
            }
        }
    }
}
