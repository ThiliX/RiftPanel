import QtQuick
import QtQuick.Controls.Basic as Basic

// The settings you want while reading. The comic stays in sight.
Basic.Drawer {
    id: panel
    signal allRequested()
    edge: Qt.RightEdge
    width: Math.min(340, parent ? parent.width : 340)
    height: parent ? parent.height : 600
    dim: false
    background: Rectangle {
        color: "#EB10142F"
        Rectangle { width: 1; height: parent.height; color: Theme.border }
    }
    Flickable {
        anchors.fill: parent
        contentHeight: content.height + 48
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        Basic.ScrollBar.vertical: Basic.ScrollBar { }
        Column {
            id: content
            x: 24; y: 24
            width: parent.width - 48
            spacing: 22
            Item {
                width: parent.width; height: 40
                Label { text: "Quick settings"; font.family: Theme.display; font.pixelSize: 22; anchors.verticalCenter: parent.verticalCenter }
                IconButton { iconName: "close"; hint: "Close"; anchors.right: parent.right; onClicked: panel.close() }
            }
            Choice {
                width: parent.width
                label: "Pages shown"
                options: [{ text: "Two pages", value: "double" }, { text: "One page", value: "single" }]
                value: appSettings.pageMode
                onPicked: v => appSettings.pageMode = v
            }
            Choice {
                width: parent.width
                label: "Reading direction for this comic"
                options: [{ text: "Default", value: "" }, { text: "Left to right", value: "ltr" }, { text: "Right to left", value: "rtl" }]
                value: reader.ownDirection
                onPicked: v => library.setDirection(reader.comicId, v)
            }
            Choice {
                width: parent.width
                label: "Read this comic as"
                options: [{ text: "Automatic", value: "" }, { text: "Book", value: "book" }, { text: "Webtoon", value: "webtoon" }]
                value: reader.ownLayout
                onPicked: v => library.setLayout(reader.comicId, v)
            }
            Choice {
                width: parent.width
                label: "Page turn"
                options: [{ text: "Paper curl", value: "curl" }, { text: "Fold", value: "fold" }, { text: "None", value: "none" }]
                value: appSettings.pageEffect
                onPicked: v => appSettings.pageEffect = v
            }
            LabeledSlider {
                width: parent.width
                label: "Turn time"
                enabled: appSettings.pageEffect !== "none"
                from: 250; to: 2000
                value: appSettings.animationMs
                valueText: (appSettings.animationMs / 1000).toFixed(2) + " s"
                onMoved: v => appSettings.animationMs = Math.round(v)
            }
            Rectangle { width: parent.width; height: 1; color: Theme.border }
            Toggle {
                width: parent.width
                text: "Sound"
                checked: appSettings.soundEnabled
                onToggled: appSettings.soundEnabled = checked
            }
            LabeledSlider {
                width: parent.width
                label: "Volume"
                enabled: appSettings.soundEnabled
                value: appSettings.soundVolume
                onMoved: v => appSettings.soundVolume = v
            }
            Rectangle { width: parent.width; height: 1; color: Theme.border }
            AppButton {
                objectName: "allSettings"
                width: parent.width
                iconName: "settings"
                text: "All settings"
                onClicked: { panel.close(); panel.allRequested() }
            }
        }
    }
}
