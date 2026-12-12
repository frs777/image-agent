import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

ColumnLayout {
    id: root
    objectName: "upscalePanel"
    property bool english: false
    property bool darkMode: false
    property var backend: null
    property string sourcePath: ""
    spacing: 12

    FileDialog {
        id: sourceDialog
        objectName: "upscaleSourceFileDialog"
        title: root.english ? "Select source image for upscaling" : "Wybierz obraz źródłowy do skalowania"
        fileMode: FileDialog.OpenFile
        currentFolder: "file:///home/frs/Obrazy/Zrzuty%20ekranu"
        nameFilters: [
            root.english
                ? "Image files (*.png *.PNG *.jpg *.JPG *.jpeg *.JPEG *.webp *.WEBP *.bmp *.BMP *.gif *.GIF *.tif *.TIF *.tiff *.TIFF)"
                : "Pliki obrazów (*.png *.PNG *.jpg *.JPG *.jpeg *.JPEG *.webp *.WEBP *.bmp *.BMP *.gif *.GIF *.tif *.TIF *.tiff *.TIFF)",
            root.english ? "All files (*)" : "Wszystkie pliki (*)"
        ]
        onAccepted: {
            var selectedPath = sourceDialog.selectedFile.toString()
            if (selectedPath.length > 0)
                root.sourcePath = selectedPath
        }
    }

    FormLabel { text: root.english ? "Source image" : "Obraz źródłowy" }
    RowLayout {
        Layout.fillWidth: true
        TextField {
            Layout.fillWidth: true
            readOnly: true
            text: root.sourcePath
            placeholderText: root.english ? "No file selected" : "Nie wybrano pliku"
        }
        Button {
            text: root.english ? "Browse…" : "Wybierz…"
            onClicked: sourceDialog.open()
        }
    }

    FormLabel { text: root.english ? "Upscaling model" : "Model skalujący" }
    ThemedComboBox {
        darkMode: root.darkMode
        id: modelSelector
        objectName: "upscaleModelSelector"
        Layout.fillWidth: true
        model: root.backend ? root.backend.upscaleModels : []
        currentIndex: count > 0 ? 0 : -1
        onCurrentTextChanged: Qt.callLater(function() {
            scaleSelector.currentIndex = scaleSelector.count > 0 ? 0 : -1
            customScale.text = ""
        })
    }

    FormLabel { text: root.english ? "Scale" : "Skala" }
    ThemedComboBox {
        darkMode: root.darkMode
        id: scaleSelector
        objectName: "upscaleScaleSelector"
        Layout.fillWidth: true
        model: root.backend
            ? root.backend.upscaleScaleOptions(modelSelector.currentText, root.english)
            : []
        currentIndex: count > 0 ? 0 : -1
    }
    TextField {
        id: customScale
        Layout.fillWidth: true
        visible: scaleSelector.currentText === (root.english ? "Custom multiplier…" : "Własny mnożnik…")
        placeholderText: root.english ? "Multiplier, e.g. 2" : "Mnożnik, np. 2"
        inputMethodHints: Qt.ImhFormattedNumbersOnly
    }

    Item { Layout.fillHeight: true }

    Button {
        Layout.fillWidth: true
        text: root.english ? "Upscale image" : "Skaluj obraz"
        enabled: root.backend && !root.backend.busy
            && !root.backend.previewPath
            && root.sourcePath.length > 0
            && modelSelector.currentIndex >= 0
            && scaleSelector.currentIndex >= 0
            && (!customScale.visible || customScale.text.trim().length > 0)
        onClicked: {
            var factor = customScale.visible
                ? Number(customScale.text)
                : Number(scaleSelector.currentText)
            root.backend.startUpscale(
                root.sourcePath,
                modelSelector.currentText,
                factor
            )
        }
    }
}