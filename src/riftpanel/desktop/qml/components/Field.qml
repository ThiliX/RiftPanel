import QtQuick
import QtQuick.Templates as T

// A labelled text box; "lines" above 1 makes it multi-line.
Column {
    id: root
    required property string label
    required property string value
    property int lines: 1
    property int maximum: 200
    signal edited(string value)
    signal accepted()
    function focusInput() { input.text = value; input.forceActiveFocus(); input.selectAll() }
    spacing: 6

    Label { text: root.label; color: Theme.textSoft; font.pixelSize: 13 }
    Rectangle {
        width: parent.width
        height: root.lines > 1 ? root.lines * 22 + 16 : 40
        radius: Theme.radius
        color: Theme.surface
        border.width: input.activeFocus || area.activeFocus ? 2 : 1
        border.color: input.activeFocus || area.activeFocus ? Theme.accent2 : Theme.border
        T.TextField {
            id: input
            visible: root.lines === 1
            anchors.fill: parent
            leftPadding: 12; rightPadding: 12
            verticalAlignment: TextInput.AlignVCenter
            color: Theme.text
            selectionColor: Theme.accentStrong
            selectByMouse: true
            maximumLength: root.maximum
            font.family: Theme.body
            font.pixelSize: 15
            text: root.lines === 1 ? root.value : ""
            Accessible.name: root.label
            onTextEdited: root.edited(text)
            onAccepted: root.accepted()
        }
        Flickable {
            visible: root.lines > 1
            anchors.fill: parent
            clip: true
            contentHeight: area.height
            boundsBehavior: Flickable.StopAtBounds
            T.TextArea {
                id: area
                width: parent.width
                height: Math.max(implicitHeight, root.lines * 22 + 16)
                implicitHeight: contentHeight + 16
                padding: 8; leftPadding: 12
                wrapMode: TextEdit.Wrap
                textFormat: TextEdit.PlainText
                color: Theme.text
                selectionColor: Theme.accentStrong
                selectByMouse: true
                font.family: Theme.body
                font.pixelSize: 15
                text: root.lines > 1 ? root.value : ""
                Accessible.name: root.label
                KeyNavigation.priority: KeyNavigation.BeforeItem
                KeyNavigation.tab: nextItemInFocusChain()
                onTextChanged: if (root.lines > 1 && text !== root.value) root.edited(text)
            }
        }
    }
}
