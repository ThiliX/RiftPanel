import QtQuick

// A plain back cover in the front's colors, for comics that have none.
Item {
    id: root
    property string cover: ""
    property string title: ""
    property string description: ""
    clip: true
    Rectangle { anchors.fill: parent; color: Theme.panel }
    Image {   // tiny and stretched, so only the colors remain
        anchors.fill: parent
        asynchronous: true
        smooth: true
        layer.enabled: true
        layer.smooth: true
        layer.textureSize: Qt.size(6, 9)
        fillMode: Image.Stretch
        source: root.cover
    }
    Rectangle { anchors.fill: parent; color: "#A6060716" }
    Rectangle {
        anchors { fill: parent; margins: root.width * 0.05 }
        color: "transparent"
        radius: 3
        border { width: 1; color: "#40FFFFFF" }
    }
    Column {
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: root.width * 0.12; topMargin: root.height * 0.12 }
        spacing: root.height * 0.03
        Label {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            text: root.title
            color: "white"
            font.family: Theme.display
            font.pixelSize: Math.max(8, root.width * 0.085)
            wrapMode: Text.Wrap
            maximumLineCount: 4
            elide: Text.ElideRight
        }
        Rectangle { anchors.horizontalCenter: parent.horizontalCenter; width: parent.width * 0.3; height: 2; color: Theme.accent2 }
        Label {
            visible: root.description !== ""
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            text: root.description
            color: "#E6FFFFFF"
            font.pixelSize: Math.max(8, root.width * 0.036)
            wrapMode: Text.Wrap
            maximumLineCount: 8
            elide: Text.ElideRight
        }
        Column {
            width: parent.width
            spacing: root.height * 0.008
            Repeater {
                model: credits.items.slice(0, 8)
                Label {
                    required property var modelData
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    textFormat: Text.PlainText
                    text: modelData.role + ":  " + modelData.names
                    color: "#D9FFFFFF"
                    font.pixelSize: Math.max(8, root.width * 0.034)
                    wrapMode: Text.Wrap
                }
            }
        }
    }
}
