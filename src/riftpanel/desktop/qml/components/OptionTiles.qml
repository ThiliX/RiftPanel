import QtQuick
import QtQuick.Templates as T

// Like Choice, with a small drawing of what each option does.
Column {
    id: root
    required property string label
    required property var options   // [{ text, value, glyph }]
    required property var value
    signal picked(var value)
    spacing: 8

    Label { text: root.label; color: Theme.textSoft; font.pixelSize: 13 }
    Row {
        spacing: 10
        Repeater {
            model: root.options
            T.Button {
                id: option
                required property var modelData
                readonly property bool active: modelData.value === root.value
                width: Math.min(128, (root.width - 10 * (root.options.length - 1)) / root.options.length)
                height: 96
                hoverEnabled: true
                Accessible.name: root.label + ": " + modelData.text
                Accessible.role: Accessible.RadioButton
                Accessible.checked: active
                Keys.onReturnPressed: clicked()
                onClicked: root.picked(modelData.value)
                background: Rectangle {
                    radius: 10
                    color: option.active ? "#CC2A2470" : option.hovered ? Theme.surfaceHover : "#CC171D44"
                    border.width: option.active || option.visualFocus ? 2 : 1
                    border.color: option.active || option.visualFocus ? Theme.accent2 : Theme.border
                    Behavior on color { ColorAnimation { duration: Theme.quick } }
                }
                contentItem: Item {
                    Canvas {
                        id: art
                        anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 14 }
                        width: 64; height: 44
                        opacity: option.active || option.hovered ? 1 : 0.75
                        readonly property string glyph: option.modelData.glyph
                        onGlyphChanged: requestPaint()
                        onPaint: {
                            const c = getContext("2d")
                            c.reset()
                            const paper = "#F1ECE2", ink = "#AFA9EC", line = "#7FDCFF"
                            function shape(color, points) {
                                c.fillStyle = color
                                c.beginPath()
                                c.moveTo(points[0], points[1])
                                for (let i = 2; i < points.length; i += 2) c.lineTo(points[i], points[i + 1])
                                c.closePath()
                                c.fill()
                            }
                            function page(x, w) { shape(paper, [x, 0, x + w, 0, x + w, 44, x, 44]) }
                            function arrow(right) {
                                c.strokeStyle = line; c.lineWidth = 3; c.lineCap = "round"; c.lineJoin = "round"
                                c.beginPath()
                                c.moveTo(8, 22); c.lineTo(56, 22)
                                if (right) { c.moveTo(44, 11); c.lineTo(56, 22); c.lineTo(44, 33) }
                                else { c.moveTo(20, 11); c.lineTo(8, 22); c.lineTo(20, 33) }
                                c.stroke()
                            }
                            switch (glyph) {
                            case "two": page(2, 29); page(33, 29); break
                            case "one": page(17, 30); break
                            case "ltr": arrow(true); break
                            case "rtl": arrow(false); break
                            case "curl":
                                shape(paper, [17, 0, 47, 0, 47, 24, 32, 44, 17, 44])
                                shape(ink, [47, 24, 32, 44, 31, 28])
                                break
                            case "fold":
                                page(6, 26)
                                shape(ink, [32, 0, 56, 7, 56, 37, 32, 44])
                                break
                            case "none": page(17, 30); break
                            case "home":
                                shape(ink, [4, 0, 60, 0, 60, 26, 4, 26])
                                for (let i = 0; i < 4; ++i) shape(paper, [4 + i * 15, 30, 15 + i * 15, 30, 15 + i * 15, 44, 4 + i * 15, 44])
                                break
                            case "shelf":
                                for (let i = 0; i < 8; ++i) {
                                    const x = 6 + (i % 4) * 14, y = i < 4 ? 0 : 24
                                    shape(paper, [x, y, x + 10, y, x + 10, y + 20, x, y + 20])
                                }
                                break
                            case "small": for (let i = 0; i < 4; ++i) shape(paper, [3 + i * 15, 12, 15 + i * 15, 12, 15 + i * 15, 32, 3 + i * 15, 32]); break
                            case "medium": for (let i = 0; i < 3; ++i) shape(paper, [4 + i * 20, 8, 20 + i * 20, 8, 20 + i * 20, 36, 4 + i * 20, 36]); break
                            case "large": page(2, 28); page(34, 28); break
                            }
                        }
                    }
                    Label {
                        anchors { bottom: parent.bottom; bottomMargin: 10; horizontalCenter: parent.horizontalCenter }
                        text: option.modelData.text
                        font.pixelSize: 13
                        color: option.active ? Theme.text : Theme.textSoft
                    }
                }
            }
        }
    }
}
