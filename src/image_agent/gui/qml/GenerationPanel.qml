import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: root
    objectName: "generationPanel"
    property bool english: false
    property bool darkMode: false
    property var backend: null
    function applyGenerationDefaults() {
        if (!root.backend || !imageModel.currentText)
            return
        var defaults = root.backend.generationDefaults(imageModel.currentText)
        stepsField.text = defaults.steps === undefined ? "" : String(defaults.steps)
        cfgField.text = defaults.cfg_scale === undefined ? "" : String(defaults.cfg_scale)
    }
    Component.onCompleted: Qt.callLater(root.applyGenerationDefaults)
    Connections {
        target: root.backend
        function onModelsChanged() { Qt.callLater(root.applyGenerationDefaults) }
    }
    clip: true
    rightPadding: 14
    ScrollBar.horizontal: ScrollBar {
        objectName: "generationHorizontalScrollBar"
        policy: ScrollBar.AlwaysOff
    }
    ScrollBar.vertical: ScrollBar {
        objectName: "generationVerticalScrollBar"
        policy: ScrollBar.AsNeeded
        width: 8
    }

    ColumnLayout {
        width: root.availableWidth
        spacing: 10

        Label {
            text: "Prompt"
            font.pixelSize: 12
            font.weight: Font.DemiBold
            color: root.darkMode ? "#c4ceda" : "#344255"
        }
        TextArea {
            id: promptField
            objectName: "generationPrompt"
            Layout.fillWidth: true
            Layout.preferredHeight: 88
            placeholderText: root.english
                ? "Describe the image in any language…"
                : "Opisz obraz w dowolnym języku…"
            wrapMode: TextEdit.Wrap
            background: Rectangle {
                radius: 8
                color: root.darkMode ? "#171b23" : "#fbfcfd"
                border.color: root.darkMode ? "#46505e" : "#dce2e9"
            }
        }
        Label {
            text: root.english
                ? "The selected LLM detects the prompt language and translates it to English."
                : "Wybrany model LLM rozpoznaje język promptu i tłumaczy go na angielski."
            font.pixelSize: 10
            color: root.darkMode ? "#9aa7b8" : "#788596"
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
        }

        FormLabel { text: root.english ? "Image model" : "Model graficzny" }
        ComboBox {
            id: imageModel
            objectName: "imageModelSelector"
            Layout.fillWidth: true
            model: root.backend ? root.backend.generationModels : []
            currentIndex: count > 0 ? 0 : -1
            onCurrentTextChanged: Qt.callLater(root.applyGenerationDefaults)
        }

        FormLabel { text: root.english ? "LLM model" : "Model LLM" }
        ComboBox {
            id: interpreterModel
            objectName: "interpreterModelSelector"
            Layout.fillWidth: true
            model: root.backend ? root.backend.interpreterModels : []
            currentIndex: count > 0 ? 0 : -1
        }

        FormLabel { text: root.english ? "Image size" : "Rozmiar obrazu" }
        ComboBox {
            id: sizeSelector
            Layout.fillWidth: true
            model: root.english
                ? ["Model default", "512 × 512", "768 × 512", "512 × 768", "480 × 300", "Custom size…"]
                : ["Domyślny modelu", "512 × 512", "768 × 512", "512 × 768", "480 × 300", "Własny rozmiar…"]
            currentIndex: 0
        }
        RowLayout {
            id: customSizeRow
            Layout.fillWidth: true
            visible: sizeSelector.currentIndex === 5
            TextField {
                id: widthField
                Layout.fillWidth: true
                placeholderText: root.english ? "Width" : "Szerokość"
                inputMethodHints: Qt.ImhDigitsOnly
            }
            Label { text: "×"; color: root.darkMode ? "#c4ceda" : "#718096" }
            TextField {
                id: heightField
                Layout.fillWidth: true
                placeholderText: root.english ? "Height" : "Wysokość"
                inputMethodHints: Qt.ImhDigitsOnly
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            ColumnLayout {
                Layout.fillWidth: true
                FormLabel { text: root.english ? "Steps" : "Kroki" }
                TextField {
                    id: stepsField
                    objectName: "generationSteps"
                    Layout.fillWidth: true
                    placeholderText: root.english ? "Model default" : "Domyślne modelu"
                    inputMethodHints: Qt.ImhDigitsOnly
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                FormLabel { text: root.english ? "CFG Scale" : "Skala CFG" }
                TextField {
                    id: cfgField
                    objectName: "generationCfgScale"
                    Layout.fillWidth: true
                    placeholderText: root.english ? "Model default" : "Domyślne modelu"
                    inputMethodHints: Qt.ImhFormattedNumbersOnly
                }
            }
        }

        FormLabel { text: root.english ? "Output format" : "Format pliku wynikowego" }
        ComboBox {
            id: formatSelector
            objectName: "outputFormatSelector"
            Layout.fillWidth: true
            model: root.backend ? root.backend.outputFormats : []
            currentIndex: count > 0 ? 0 : -1
        }

        Button {
            objectName: "generateButton"
            Layout.fillWidth: true
            text: root.english ? "Generate image" : "Generuj obraz"
            enabled: root.backend && !root.backend.busy
                && !root.backend.previewPath
                && imageModel.currentIndex >= 0
                && interpreterModel.currentIndex >= 0
            onClicked: {
                var width = ""
                var height = ""
                if (sizeSelector.currentIndex === 1) { width = "512"; height = "512" }
                else if (sizeSelector.currentIndex === 2) { width = "768"; height = "512" }
                else if (sizeSelector.currentIndex === 3) { width = "512"; height = "768" }
                else if (sizeSelector.currentIndex === 4) { width = "480"; height = "300" }
                else if (sizeSelector.currentIndex === 5) {
                    width = widthField.text
                    height = heightField.text
                }
                root.backend.startGeneration(
                    promptField.text,
                    imageModel.currentText,
                    interpreterModel.currentText,
                    width,
                    height,
                    stepsField.text,
                    cfgField.text,
                    formatSelector.currentText
                )
            }
        }
    }
}