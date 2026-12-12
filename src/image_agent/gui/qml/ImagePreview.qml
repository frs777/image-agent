import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

ColumnLayout {
    id: root
    objectName: "imagePreview"
    property bool english: false
    property bool darkMode: false
    property var backend: null
    property string pendingOverwritePath: ""
    readonly property bool previewImageReady: previewImage.status === Image.Ready
    spacing: 12

    Connections {
        target: root.backend
        function onOverwriteConfirmationRequested(path) {
            root.pendingOverwritePath = path
            overwriteDialog.open()
        }
    }

    Dialog {
        id: overwriteDialog
        width: 520
        modal: true
        title: root.english ? "Confirm overwrite" : "Potwierdź nadpisanie"
        standardButtons: Dialog.Yes | Dialog.No
        contentItem: Label {
            text: root.english
                ? "The selected file already exists. Replace it?\n" + root.pendingOverwritePath
                : "Wybrany plik już istnieje. Czy go nadpisać?\n" + root.pendingOverwritePath
            wrapMode: Text.WrapAnywhere
        }
        onAccepted: {
            if (root.backend && root.pendingOverwritePath.length > 0)
                root.backend.savePreview(root.pendingOverwritePath, true)
            root.pendingOverwritePath = ""
        }
        onRejected: root.pendingOverwritePath = ""
    }

    FileDialog {
        id: saveDialog
        objectName: "previewSaveFileDialog"
        title: root.english ? "Save image as" : "Zapisz obraz jako"
        fileMode: FileDialog.SaveFile
        options: FileDialog.DontConfirmOverwrite
        nameFilters: root.backend
            ? root.backend.outputFormatFilters
            : ["PNG (*.png)"]
        defaultSuffix: root.backend ? root.backend.resultExtension : "png"
        Component.onCompleted: {
            if (root.backend && root.backend.picturesFolderUrl)
                currentFolder = root.backend.picturesFolderUrl
        }
    }

    Connections {
        target: saveDialog
        function onAccepted() {
            if (root.backend !== null)
                root.backend.savePreview(saveDialog.selectedFile.toString(), false)
        }
    }

    RowLayout {
        Layout.fillWidth: true
        Label {
            text: root.english ? "Image preview" : "Podgląd obrazu"
            font.pixelSize: 17
            font.weight: Font.DemiBold
            color: root.darkMode ? "#edf2f8" : "#17212f"
        }
        Item { Layout.fillWidth: true }
        Label {
            text: root.backend && root.backend.previewPath
                ? (root.english ? "PREVIEW READY" : "PODGLĄD GOTOWY")
                : (root.english ? "NO RESULT" : "BRAK WYNIKU")
            font.pixelSize: 10
            font.weight: Font.DemiBold
            color: root.darkMode ? "#9aa7b8" : "#8995a4"
        }
    }

    Rectangle {
        Layout.fillWidth: true
        Layout.fillHeight: true
        radius: 11
        color: root.darkMode ? "#171b23" : "#f7f9fb"
        border.color: root.darkMode ? "#343c49" : "#dfe5ec"

        Image {
            id: previewImage
            objectName: "previewImage"
            anchors.fill: parent
            anchors.margins: 12
            source: root.backend ? root.backend.previewUrl : ""
            visible: source.toString().length > 0
            fillMode: Image.PreserveAspectFit
            asynchronous: true
            cache: false
        }

        ColumnLayout {
            anchors.centerIn: parent
            visible: !root.backend || !root.backend.previewUrl
            spacing: 12
            Label {
                Layout.alignment: Qt.AlignHCenter
                text: "▧"
                font.pixelSize: 58
                color: root.darkMode ? "#697789" : "#aab5c2"
            }
            Label {
                Layout.alignment: Qt.AlignHCenter
                text: root.english ? "No image to preview" : "Brak obrazu do wyświetlenia"
                font.pixelSize: 15
                font.weight: Font.DemiBold
                color: root.darkMode ? "#c4ceda" : "#526174"
            }
            Label {
                Layout.alignment: Qt.AlignHCenter
                text: root.english
                    ? "The generated or processed image will appear here before saving."
                    : "Wygenerowany lub przetworzony obraz pojawi się tutaj przed zapisem."
                font.pixelSize: 11
                color: root.darkMode ? "#9aa7b8" : "#8793a2"
                wrapMode: Text.WordWrap
                horizontalAlignment: Text.AlignHCenter
            }
        }
    }

    RowLayout {
        Layout.fillWidth: true
        Label {
            Layout.fillWidth: true
            text: root.backend && root.backend.resultFormat
                ? (root.english ? "Format" : "Format") + ": " + root.backend.resultFormat
                    + "   ·   " + (root.english ? "Dimensions" : "Wymiary") + ": " + root.backend.resultDimensions
                    + "   ·   " + (root.english ? "File size" : "Rozmiar pliku") + ": " + root.backend.resultFileSize
                    + "   ·   " + (root.english ? "Time" : "Czas") + ": " + root.backend.resultExecutionTime
                : (root.english ? "Format —   ·   Dimensions —   ·   File size —" : "Format —   ·   Wymiary —   ·   Rozmiar pliku —")
            font.pixelSize: 10
            color: root.darkMode ? "#9aa7b8" : "#8793a2"
            wrapMode: Text.WordWrap
        }
    }

    Label {
        Layout.fillWidth: true
        visible: root.backend && root.backend.savedPath.length > 0
        text: (root.english ? "Saved to: " : "Zapisano w: ") + (root.backend ? root.backend.savedPath : "")
        font.pixelSize: 10
        color: root.darkMode ? "#8bd5a5" : "#267044"
        wrapMode: Text.WrapAnywhere
    }

    RowLayout {
        Layout.fillWidth: true
        visible: root.backend && root.backend.previewPath.length > 0
        Item { Layout.fillWidth: true }
        Button {
            text: root.english ? "Discard" : "Odrzuć"
            enabled: root.backend && !root.backend.busy
            onClicked: root.backend.discardPreview()
        }
        Button {
            objectName: "saveResultButton"
            text: root.english ? "Save result…" : "Zapisz wynik…"
            enabled: root.backend && !root.backend.busy
            onClicked: {
                if (root.backend && root.backend.resultFormat) {
                    var formatIndex = root.backend.outputFormats.indexOf(root.backend.resultFormat)
                    if (formatIndex >= 0)
                        saveDialog.selectedNameFilter.index = formatIndex
                    if (!saveDialog.currentFolder.toString().length)
                        saveDialog.currentFolder = root.backend.picturesFolderUrl
                    saveDialog.selectedFile = root.backend.suggestedSaveFile(
                        saveDialog.currentFolder.toString()
                    )
                }
                saveDialog.open()
            }
        }
    }
}