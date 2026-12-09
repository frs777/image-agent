import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtCore
import Qt.labs.folderlistmodel

Dialog {
    id: root
    objectName: "imageOpenDialog"
    modal: true
    width: 900
    height: 600
    title: root.english ? "Open image" : "Otwórz obraz"

    property bool english: false
    property bool darkMode: false
    property string selectedFile: ""
    property url currentFolder: StandardPaths.writableLocation(StandardPaths.PicturesLocation)
    property bool folderReady: files.status === FolderListModel.Ready
    property var places: [
        { label: "Home", path: StandardPaths.writableLocation(StandardPaths.HomeLocation) },
        { label: "Documents", path: StandardPaths.writableLocation(StandardPaths.DocumentsLocation) },
        { label: "Pictures", path: StandardPaths.writableLocation(StandardPaths.PicturesLocation) },
        { label: "Downloads", path: StandardPaths.writableLocation(StandardPaths.DownloadLocation) },
        { label: "Desktop", path: StandardPaths.writableLocation(StandardPaths.DesktopLocation) }
    ]
    signal fileSelected(string path)

    function localFileUrl(path) {
        const encodedPath = String(path).split("/").map(function(segment) {
            return encodeURIComponent(segment)
        }).join("/")
        return "file://" + encodedPath
    }

    function navigateToFolder(path) {
        root.currentFolder = root.localFileUrl(path)
        root.selectedFile = ""
    }

    FolderListModel {
        id: files
        objectName: "imageFilesModel"
        folder: root.currentFolder
        nameFilters: ["*.png", "*.PNG", "*.jpg", "*.JPG", "*.jpeg", "*.JPEG", "*.webp", "*.WEBP", "*.bmp", "*.BMP", "*.gif", "*.GIF", "*.tif", "*.TIF", "*.tiff", "*.TIFF"]
        showDirs: true
        showFiles: true
        showDotAndDotDot: false
        sortField: FolderListModel.Name
    }

    onAccepted: {
        if (root.selectedFile.length > 0)
            root.fileSelected(root.selectedFile)
    }
    onOpened: root.selectedFile = ""

    contentItem: RowLayout {
        spacing: 0

        Rectangle {
            Layout.preferredWidth: 190
            Layout.fillHeight: true
            color: root.darkMode ? "#1b2029" : "#f1f4f8"
            radius: 8

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 10
                spacing: 5

                Label {
                    Layout.fillWidth: true
                    text: root.english ? "PLACES" : "LOKALIZACJE"
                    font.pixelSize: 10
                    font.weight: Font.Bold
                    color: root.darkMode ? "#9aa7b8" : "#738094"
                }

                Repeater {
                    model: root.places
                    delegate: Button {
                        required property var modelData
                        Layout.fillWidth: true
                        text: root.english ? modelData.label
                            : (modelData.label === "Home" ? "Katalog domowy"
                            : modelData.label === "Documents" ? "Dokumenty"
                            : modelData.label === "Pictures" ? "Obrazy"
                            : modelData.label === "Downloads" ? "Pobrane" : "Pulpit")
                        flat: true
                        highlighted: root.currentFolder.toLocalFile() === modelData.path.toString()
                        onClicked: root.navigateToFolder(modelData.path)
                    }
                }

                Item { Layout.fillHeight: true }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.leftMargin: 14
            spacing: 8

            RowLayout {
                Layout.fillWidth: true
                Button {
                    text: root.english ? "Up" : "W górę"
                    onClicked: {
                        var path = root.currentFolder.toString()
                        while (path.length > 8 && path.endsWith("/"))
                            path = path.substring(0, path.length - 1)
                        var index = path.lastIndexOf("/")
                        if (index >= 7)
                            root.navigateToFolder(path.substring(0, index + 1))
                    }
                }
                Label {
                    Layout.fillWidth: true
                    text: root.currentFolder.toLocalFile()
                    elide: Text.ElideMiddle
                    color: root.darkMode ? "#d8e0ea" : "#465467"
                }
            }

            GridView {
                id: imageGrid
                objectName: "imageGrid"
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                cellWidth: 142
                cellHeight: 142
                model: files

                Label {
                    objectName: "folderStatusLabel"
                    anchors.centerIn: parent
                    width: Math.max(0, parent.width - 32)
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.WordWrap
                    visible: files.count === 0
                    text: files.status === FolderListModel.Loading
                        ? (root.english ? "Loading images…" : "Wczytywanie obrazów…")
                        : (root.english ? "No images in this folder" : "Brak obrazów w tym folderze")
                    color: root.darkMode ? "#9aa7b8" : "#738094"
                }

                delegate: Rectangle {
                    required property string fileName
                    required property url fileURL
                    required property bool fileIsDir
                    width: imageGrid.cellWidth - 8
                    height: imageGrid.cellHeight - 8
                    radius: 7
                    color: root.selectedFile === fileURL.toLocalFile()
                        ? (root.darkMode ? "#34465d" : "#dce9f8")
                        : (root.darkMode ? "#252c37" : "#ffffff")
                    border.width: root.selectedFile === fileURL.toLocalFile() ? 2 : 1
                    border.color: root.darkMode ? "#465365" : "#dce2e9"

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 7
                        spacing: 4
                        Image {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            source: fileIsDir ? "" : fileURL
                            fillMode: Image.PreserveAspectFit
                            asynchronous: true
                            cache: false
                            visible: !fileIsDir
                        }
                        Label {
                            Layout.fillWidth: true
                            text: fileIsDir ? "📁 " + fileName : fileName
                            elide: Text.ElideMiddle
                            horizontalAlignment: Text.AlignHCenter
                            font.pixelSize: 10
                            color: root.darkMode ? "#d8e0ea" : "#354254"
                        }
                    }

                    MouseArea {
                        anchors.fill: parent
                        onClicked: {
                            if (fileIsDir) {
                                root.navigateToFolder(fileURL.toLocalFile())
                            } else {
                                root.selectedFile = fileURL.toLocalFile()
                            }
                        }
                        onDoubleClicked: {
                            if (!fileIsDir)
                                root.accept()
                        }
                    }
                }
            }

            Label {
                Layout.fillWidth: true
                text: root.selectedFile.length
                    ? root.selectedFile
                    : (root.english ? "Select an image" : "Wybierz obraz")
                elide: Text.ElideMiddle
                color: root.darkMode ? "#9aa7b8" : "#738094"
                font.pixelSize: 10
            }
        }
    }

    footer: RowLayout {
        spacing: 8
        Item { Layout.fillWidth: true }
        Button {
            text: root.english ? "Cancel" : "Anuluj"
            onClicked: root.reject()
        }
        Button {
            text: root.english ? "Open" : "Otwórz"
            enabled: root.selectedFile.length > 0
            onClicked: root.accept()
        }
    }
}
