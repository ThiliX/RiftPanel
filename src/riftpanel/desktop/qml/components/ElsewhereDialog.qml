import QtQuick
import QtQuick.Controls.Basic as Basic

// Find it elsewhere: legal places to borrow, read or buy a comic. Links open in the browser.
Basic.Popup {
    id: dialog
    property var groups: []          // [{ heading, places: [{ name, note, url }] }]
    property string lookFor: ""      // what the links search for
    signal discoverRequested(string words)
    parent: Basic.Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(560, parent ? parent.width - 48 : 560)
    height: Math.min(implicitHeight, parent ? parent.height - 48 : implicitHeight)
    modal: true
    focus: true
    padding: 24
    closePolicy: Basic.Popup.CloseOnEscape | Basic.Popup.CloseOnPressOutside
    Basic.Overlay.modal: Rectangle { color: "#99000000" }
    background: Rectangle { color: Theme.panel; radius: 12; border.color: Theme.border }

    contentItem: Flickable {
        implicitHeight: body.height
        contentHeight: body.height
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        Basic.ScrollBar.vertical: Basic.ScrollBar { }
        Column {
            id: body
            width: parent.width
            spacing: 14
            Item {
                width: parent.width; height: 36
                Label { text: "Find it elsewhere"; font.family: Theme.display; font.pixelSize: 22; anchors.verticalCenter: parent.verticalCenter }
                IconButton { anchors.right: parent.right; iconName: "close"; hint: "Close"; onClicked: dialog.close() }
            }
            Label {
                width: parent.width; wrapMode: Text.Wrap; color: Theme.textSoft; font.pixelSize: 13; lineHeight: 1.3
                text: "Legal places to get “" + dialog.lookFor + "”. They open in your browser, and only the title is sent to the site you choose."
            }
            Repeater {
                model: dialog.groups
                Column {
                    id: group
                    required property var modelData
                    width: body.width
                    spacing: 8
                    Label { text: group.modelData.heading; color: Theme.accent2; font.pixelSize: 13; font.weight: Font.DemiBold }
                    Repeater {
                        model: group.modelData.places
                        Rectangle {
                            id: place
                            required property var modelData
                            objectName: "elsewherePlace"
                            width: group.width
                            height: 58
                            radius: 10
                            color: hover.hovered ? Theme.surfaceHover : "#CC171D44"
                            border { width: 1; color: hover.hovered ? Theme.accent2 : Theme.border }
                            Accessible.role: Accessible.Link
                            Accessible.name: place.modelData.name + ". " + place.modelData.note
                            Column {
                                anchors { left: parent.left; leftMargin: 14; right: arrow.left; rightMargin: 10; verticalCenter: parent.verticalCenter }
                                spacing: 2
                                Label { width: parent.width; text: place.modelData.name; font.weight: Font.DemiBold; elide: Text.ElideRight }
                                Label { width: parent.width; text: place.modelData.note; color: Theme.textSoft; font.pixelSize: 12; elide: Text.ElideRight }
                            }
                            Image {
                                id: arrow
                                anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter }
                                source: iconPath + "right.svg"; sourceSize: Qt.size(16, 16); opacity: 0.7
                            }
                            HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
                            TapHandler { onTapped: Qt.openUrlExternally(place.modelData.url) }
                        }
                    }
                }
            }
            Label { text: "Free and legal"; color: Theme.accent2; font.pixelSize: 13; font.weight: Font.DemiBold }
            AppButton {
                objectName: "elsewhereDiscover"
                iconName: "globe"
                text: "Search free comics in Discover"
                onClicked: { dialog.close(); dialog.discoverRequested(dialog.lookFor) }
            }
            Label {
                width: parent.width; wrapMode: Text.Wrap; color: Theme.textSoft; font.pixelSize: 12
                text: "Discover only shows comics that may be shared: public domain classics and openly licensed ones."
            }
        }
    }
}
