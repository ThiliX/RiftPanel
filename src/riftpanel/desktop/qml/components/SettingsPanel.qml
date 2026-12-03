import QtQuick
import QtQuick.Controls.Basic as Basic

Basic.Drawer {
    id: panel
    edge: Qt.RightEdge
    width: Math.min(360, parent ? parent.width : 360)
    height: parent ? parent.height : 600
    onAboutToShow: maintenance.measure()
    background: Rectangle {
        color: "#F2111930"
        Rectangle { width: 1; height: parent.height; color: Theme.border }
    }
    Basic.Overlay.modal: Rectangle { color: "#66000000" }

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
                Label { text: "Settings"; font.family: Theme.display; font.pixelSize: 22; anchors.verticalCenter: parent.verticalCenter }
                IconButton { iconName: "close"; hint: "Close settings"; anchors.right: parent.right; onClicked: panel.close() }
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
                label: "Reading direction for all comics"
                options: [{ text: "Left to right", value: "ltr" }, { text: "Right to left", value: "rtl" }]
                value: appSettings.readingDirection
                onPicked: v => appSettings.readingDirection = v
            }
            Choice {
                width: parent.width
                visible: reader.isOpen
                label: "Reading direction for this comic"
                options: [{ text: "Default", value: "" }, { text: "Left to right", value: "ltr" }, { text: "Right to left", value: "rtl" }]
                value: reader.ownDirection
                onPicked: v => library.setDirection(reader.comicId, v)
            }
            Toggle {
                width: parent.width
                text: "Show the cover on its own"
                enabled: appSettings.pageMode === "double"
                checked: appSettings.coverAlone
                onToggled: appSettings.coverAlone = checked
            }
            Rectangle { width: parent.width; height: 1; color: Theme.border }
            Choice {
                width: parent.width
                label: "Page turn"
                options: [{ text: "Paper curl", value: "curl" }, { text: "Simple fold", value: "fold" }, { text: "None", value: "none" }]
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
            LabeledSlider {
                width: parent.width
                label: "Curl size"
                enabled: appSettings.pageEffect === "curl"
                from: 0.1
                value: appSettings.curlAmount
                onMoved: v => appSettings.curlAmount = v
            }
            LabeledSlider {
                width: parent.width
                label: "Shadows"
                enabled: appSettings.pageEffect !== "none"
                value: appSettings.shadowStrength
                onMoved: v => appSettings.shadowStrength = v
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
                value: appSettings.soundVolume
                onMoved: v => appSettings.soundVolume = v
            }
            Toggle {
                width: parent.width; enabled: appSettings.soundEnabled
                text: "Page turning"; checked: appSettings.soundPageTurn
                onToggled: appSettings.soundPageTurn = checked
            }
            Toggle {
                width: parent.width; enabled: appSettings.soundEnabled
                text: "Opening a comic"; checked: appSettings.soundBookOpen
                onToggled: appSettings.soundBookOpen = checked
            }
            Toggle {
                width: parent.width; enabled: appSettings.soundEnabled
                text: "Closing a comic"; checked: appSettings.soundBookClose
                onToggled: appSettings.soundBookClose = checked
            }
            Toggle {
                width: parent.width; enabled: appSettings.soundEnabled
                text: "Bookmarks"; checked: appSettings.soundBookmark
                onToggled: appSettings.soundBookmark = checked
            }
            Rectangle { width: parent.width; height: 1; color: Theme.border }
            Choice {
                width: parent.width
                label: "Cover size in the library"
                options: [{ text: "Small", value: "small" }, { text: "Medium", value: "medium" }, { text: "Large", value: "large" }]
                value: appSettings.coverSize
                onPicked: v => appSettings.coverSize = v
            }
            Toggle {
                width: parent.width
                text: "Reality energy background"
                checked: appSettings.energyEnabled
                onToggled: appSettings.energyEnabled = checked
            }
            LabeledSlider {
                width: parent.width
                label: "Energy brightness"
                enabled: appSettings.energyEnabled
                from: 0.1
                value: appSettings.energyIntensity
                onMoved: v => appSettings.energyIntensity = v
            }
            LabeledSlider {
                width: parent.width
                label: "Energy speed"
                enabled: appSettings.energyEnabled && !appSettings.reduceMotion
                to: 2
                value: appSettings.energySpeed
                valueText: appSettings.energySpeed < 0.05 ? "Still" : Math.round(appSettings.energySpeed * 100) + "%"
                onMoved: v => appSettings.energySpeed = v < 0.05 ? 0 : v
            }
            Toggle {
                width: parent.width
                text: "Background follows the mouse"
                enabled: appSettings.energyEnabled && !appSettings.reduceMotion
                checked: appSettings.energyParallax
                onToggled: appSettings.energyParallax = checked
            }
            Toggle {
                width: parent.width
                text: "Reduce motion"
                checked: appSettings.reduceMotion
                onToggled: appSettings.reduceMotion = checked
            }
            Rectangle { width: parent.width; height: 1; color: Theme.border }
            LabeledSlider {
                width: parent.width
                label: "Memory for pages"
                from: 128; to: 1024
                value: appSettings.cacheMb
                valueText: appSettings.cacheMb + " MB"
                onMoved: v => appSettings.cacheMb = Math.round(v / 32) * 32
            }
            Column {
                width: parent.width
                spacing: 8
                Label { text: "Saved previews use " + maintenance.previewSize; font.pixelSize: 13; color: Theme.textSoft }
                AppButton { implicitHeight: 38; text: "Clear previews"; enabled: !maintenance.busy; onClicked: maintenance.clearPreviews() }
            }
            Column {
                width: parent.width
                spacing: 8
                Label { text: "Comic files"; color: Theme.textSoft; font.pixelSize: 13 }
                AppButton {
                    implicitHeight: 38
                    text: maintenance.busy ? "Checking…" : "Check for missing files"
                    enabled: !maintenance.busy
                    onClicked: maintenance.checkFiles()
                }
                Label { visible: text !== ""; width: parent.width; text: maintenance.result; wrapMode: Text.WordWrap; font.pixelSize: 13 }
                Repeater {
                    model: maintenance.missing
                    SideItem {
                        required property var modelData
                        width: content.width
                        text: modelData.title
                        onClicked: { panel.close(); reader.close(); library.select(modelData.id) }
                    }
                }
            }
            Rectangle { width: parent.width; height: 1; color: Theme.border }
            Label { text: "Keyboard"; color: Theme.textSoft; font.pixelSize: 13 }
            Label {
                width: parent.width
                font.pixelSize: 13
                lineHeight: 1.5
                text: "← →  Turn the page\nHome, End  First or last page\n+ −  Zoom in or out (or Ctrl+wheel)\n0  Reset zoom\n↑ ↓  Move up or down when zoomed\nB  Add or remove a bookmark\nF  Full screen\nH  Hide or show controls\nEsc  Leave full screen or close the comic"
            }
            Label { text: "RiftPanel " + Qt.application.version; color: Theme.textSoft; font.pixelSize: 13 }
        }
    }
}
