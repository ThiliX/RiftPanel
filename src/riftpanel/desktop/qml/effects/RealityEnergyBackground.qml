import QtQuick
import "../components"

// The moving energy behind every screen. One shader draws all of it.
Item {
    id: root
    property real strength: 1     // set by the screen being shown
    property real spread: 1
    property bool paused: false   // e.g. while a page turns
    property point pointer: Qt.point(0, 0)   // -1..1, for parallax

    readonly property bool gpu: GraphicsInfo.api !== GraphicsInfo.Software
                                && GraphicsInfo.api !== GraphicsInfo.Unknown
    readonly property bool shown: gpu && appSettings.energyEnabled
    readonly property bool moving: shown && visible && !paused && !Theme.still && appSettings.energySpeed > 0
                                   && Window.window !== null && Window.window.active
                                   && Window.window.visibility !== Window.Minimized

    property real clock: 40
    property real activation: Theme.still ? 1 : 0
    property real ripple: 0
    property point rippleCenter: Qt.point(0.5, 0.5)
    function rippleFrom(x, y) {
        if (!shown || Theme.still) return
        rippleCenter = Qt.point(x / width, y / height)
        wave.restart()
    }

    Behavior on strength { enabled: !Theme.still; NumberAnimation { duration: 700; easing.type: Easing.InOutQuad } }
    Behavior on spread { enabled: !Theme.still; NumberAnimation { duration: 900; easing.type: Easing.InOutQuad } }
    Component.onCompleted: if (!Theme.still) wake.start()
    NumberAnimation { id: wake; target: root; property: "activation"; from: 0; to: 1; duration: 2600; easing.type: Easing.OutCubic }
    NumberAnimation { id: wave; target: root; property: "ripple"; from: 1; to: 0; duration: 1100; easing.type: Easing.OutQuad }
    // Slow movement does not need more than 30 pictures a second.
    Timer {
        interval: 33
        repeat: true
        running: root.moving
        onTriggered: root.clock += 0.033 * appSettings.energySpeed
    }

    // Plain backdrop when the effect is off or there is no graphics card.
    Rectangle {
        anchors.fill: parent
        visible: !root.shown || (loader.item && loader.item.status === ShaderEffect.Error)
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "#10122B" }
            GradientStop { position: 0.4; color: Theme.background }
            GradientStop { position: 1; color: "#14102E" }
        }
    }
    Loader {
        id: loader
        anchors.fill: parent
        active: root.shown
        sourceComponent: ShaderEffect {
            readonly property vector2d resolution: Qt.vector2d(width, height)
            property vector2d parallax: appSettings.energyParallax && !Theme.still
                ? Qt.vector2d(root.pointer.x, root.pointer.y) : Qt.vector2d(0, 0)
            readonly property vector2d rippleCenter: Qt.vector2d(root.rippleCenter.x, root.rippleCenter.y)
            readonly property real time: root.clock
            readonly property real energy: root.strength * appSettings.energyIntensity
            readonly property real activation: root.activation
            readonly property real spread: root.spread
            readonly property real ripple: root.ripple
            readonly property real glow: 0.4 + appSettings.energyIntensity
            blending: false
            visible: status !== ShaderEffect.Error
            fragmentShader: Qt.resolvedUrl("../../shaders/reality_energy.frag.qsb")
        }
    }
}
