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
    required property int books   // more than one: a whole series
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
            border { width: 3; color: index < 2 ? Theme.accent2 : index < 4 ? Theme.accent : Theme.magenta }
            opacity: card.hovered || card.chosen ? 0.34 - index * 0.06 : 0
            visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: Theme.quick } }
        }
    }
    // A series shows the edges of the books behind the first one.
    Repeater {
        model: card.books > 1 ? Math.min(2, card.books - 1) : 0
        Rectangle {
            required property int index
            z: -index - 1
            width: frame.width
            height: frame.height
            x: (index + 1) * (card.hovered && !Theme.still ? 6 : 4)
            y: frame.y - (index + 1) * 4
            Behavior on x { NumberAnimation { duration: Theme.quick } }
            radius: 6
            color: index ? "#171433" : "#211C47"
            border { width: 1; color: "#33FFFFFF" }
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
            border.color: card.chosen ? Theme.accent2 : (card.hovered ? Theme.accent2 : "#33FFFFFF")
        }
        Rectangle {
            visible: card.favorite
            anchors { left: parent.left; top: parent.top; margins: 8 }
            width: 28; height: 28; radius: 14
            color: "#CC060716"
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
            visible: card.books > 1
            anchors { right: parent.right; bottom: parent.bottom; margins: 8; bottomMargin: card.fraction > 0 && !card.completed ? 20 : 8 }
            width: bookCount.implicitWidth + 18; height: 26; radius: 13
            color: "#E6060716"
            border { width: 1; color: "#40FFFFFF" }
            Label { id: bookCount; anchors.centerIn: parent; text: card.books + " books"; font.pixelSize: 13; font.weight: Font.DemiBold }
        }
        ProgressBar {
            visible: card.fraction > 0 && !card.completed
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 8 }
            height: 5
            value: card.fraction
        }
    }
    Column {
        anchors { top: parent.top; topMargin: card.width * 1.5 + 8; left: parent.left; right: parent.right }
        spacing: 2
        Label { width: parent.width; text: card.title; elide: Text.ElideRight; maximumLineCount: 2; wrapMode: Text.Wrap; font.pixelSize: 14; font.weight: Font.DemiBold }
        Label { visible: card.issue !== ""; text: "Issue " + card.issue; color: Theme.textSoft; font.pixelSize: 13 }
    }
}
