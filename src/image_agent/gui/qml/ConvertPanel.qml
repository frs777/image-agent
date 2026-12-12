import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

ColumnLayout {
    id: root
    objectName: "convertPanel"
    property bool english: false
    property bool darkMode: false
    property var backend: null
    property string sourcePath: ""
    spacing: 12

    FileDialog {
        id: sourceDialog
        objectName: "convertSourceFileDialog"
        title: root.english ? "Select source image for conversion" : "Wybierz obraz źródłowy do zmiany formatu"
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

    FormLabel { text: root.english ? "Target format" : "Format docelowy" }
    ThemedComboBox {
        darkMode: root.darkMode
        id: formatSelector
        objectName: "convertFormatSelector"
        Layout.fillWidth: true
        model: root.backend ? root.backend.outputFormats : []
        currentIndex: -1
    }

    Item { Layout.fillHeight: true }

    Button {
        Layout.fillWidth: true
        text: root.english ? "Convert image" : "Konwertuj obraz"
        enabled: root.backend && !root.backend.busy
            && !root.backend.previewPath
            && root.sourcePath.length > 0
            && formatSelector.currentIndex >= 0
        onClicked: root.backend.startConvert(
            root.sourcePath,
            formatSelector.currentText
        )
    }
}