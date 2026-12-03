import QtQuick

// One comic on the shelf.
Item {
    id: card
    required property string title
    required property string issue
    required property real fraction
    required property bool completed
    required property bool favorite
    required property string cover
    property bool chosen: false
    property bool hovered: hover.hovered
    HoverHandler { id: hover }

    // Soft energy around the cover, only while it is hovered or chosen.
    Repeater {
        model: 5
        Rectangle {
            required property int index
            anchors { fill: frame; margins: -2 - index * 3 }
            radius: 8 + index * 3
            color: "transparent"
            border { width: 3; color: card.chosen ? Theme.accent2 : Theme.accent }
            opacity: card.hovered || card.chosen ? 0.34 - index * 0.06 : 0
            visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: Theme.quick } }
        }
    }
    Rectangle {
        id: frame
        width: parent.width
        height: width * 1.5
        y: card.hovered && !Theme.still ? -4 : 0
        Behavior on y { NumberAnimation { duration: Theme.quick } }
        radius: 6
        color: Theme.panel
        Image {
            id: art
            anchors.fill: parent
            asynchronous: true
            mipmap: true
            fillMode: Image.PreserveAspectCrop
            clip: true
            verticalAlignment: Image.AlignTop
            source: card.cover
            opacity: status === Image.Ready ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: Theme.quick } }
        }
        Label {
            anchors.centerIn: parent
            width: parent.width - 24
            visible: art.status === Image.Error || card.cover === ""
            text: "No cover"
            color: Theme.textSoft
            horizontalAlignment: Text.AlignHCenter
        }
        Rectangle {
            anchors.fill: parent
            color: "transparent"
            radius: 6
            border.width: card.chosen ? 3 : 1
            border.color: card.chosen ? Theme.accent2 : (card.hovered ? Theme.accent : "#33FFFFFF")
        }
        Rectangle {
            visible: card.favorite
            anchors { left: parent.left; top: parent.top; margins: 8 }
            width: 28; height: 28; radius: 14
            color: "#CC080B17"
            Image { anchors.centerIn: parent; source: iconPath + "heart_full.svg"; sourceSize: Qt.size(18, 18) }
        }
        Rectangle {
            visible: card.completed
            anchors { right: parent.right; top: parent.top; margins: 8 }
            width: 28; height: 28; radius: 14
            color: Theme.accentStrong
            border { width: 1; color: Theme.spark }
            Image { anchors.centerIn: parent; source: iconPath + "check.svg"; sourceSize: Qt.size(18, 18) }
        }
        Rectangle {
            visible: card.fraction > 0 && !card.completed
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 8 }
            height: 5; radius: 3
            color: "#CC080B17"
            Rectangle { width: parent.width * card.fraction; height: 5; radius: 3; color: Theme.accent }
        }
    }
    Column {
        anchors { top: parent.top; topMargin: card.width * 1.5 + 8; left: parent.left; right: parent.right }
        spacing: 2
        Label { width: parent.width; text: card.title; elide: Text.ElideRight; maximumLineCount: 2; wrapMode: Text.Wrap; font.pixelSize: 14; font.weight: Font.DemiBold }
        Label { visible: card.issue !== ""; text: "Issue " + card.issue; color: Theme.textSoft; font.pixelSize: 13 }
    }
}
