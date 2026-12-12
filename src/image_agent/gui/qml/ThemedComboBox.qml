import QtQuick
import QtQuick.Controls

ComboBox {
    id: control

    property bool darkMode: false
    readonly property color fieldColor: darkMode ? "#252b36" : "#f3f5f8"
    readonly property color borderColor: darkMode ? "#46505e" : "#d5dce5"
    readonly property color textColor: darkMode ? "#e8edf4" : "#263447"
    readonly property color popupColor: darkMode ? "#20242d" : "#f7f8fa"
    readonly property color hoverColor: darkMode ? "#303a49" : "#e8eef6"
    readonly property color selectedColor: darkMode ? "#315f9d" : "#dce9f8"

    implicitHeight: 38

    background: Rectangle {
        radius: 7
        color: control.enabled ? control.fieldColor : (control.darkMode ? "#20242d" : "#edf0f4")
        border.width: control.activeFocus ? 2 : 1
        border.color: control.activeFocus
            ? (control.darkMode ? "#6d95c4" : "#83a9d6")
            : control.borderColor
    }

    contentItem: Text {
        leftPadding: 10
        rightPadding: control.indicator.width + 10
        text: control.displayText
        font: control.font
        color: control.enabled ? control.textColor : (control.darkMode ? "#8995a5" : "#8793a2")
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }

    indicator: Text {
        x: control.width - width - 10
        y: (control.height - height) / 2
        text: "⌄"
        font.pixelSize: 17
        color: control.textColor
    }

    delegate: ItemDelegate {
        id: itemDelegate
        required property int index
        required property var modelData
        width: control.width
        text: modelData
        highlighted: control.highlightedIndex === index
        contentItem: Text {
            text: itemDelegate.text
            font: control.font
            color: control.textColor
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }
        background: Rectangle {
            radius: 5
            color: itemDelegate.highlighted
                ? control.selectedColor
                : (itemDelegate.hovered ? control.hoverColor : "transparent")
        }
    }

    popup: Popup {
        y: control.height - 1
        width: control.width
        implicitHeight: Math.min(contentItem.implicitHeight + topPadding + bottomPadding, 288)
        padding: 4

        contentItem: ListView {
            clip: true
            implicitHeight: contentHeight
            model: control.popup.visible ? control.delegateModel : null
            currentIndex: control.highlightedIndex
            ScrollIndicator.vertical: ScrollIndicator {}
        }

        background: Rectangle {
            color: control.popupColor
            border.color: control.borderColor
            radius: 8
        }
    }
}
