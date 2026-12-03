import QtQuick

// How far along: energy from ice to pink.
Rectangle {
    id: bar
    property real value: 0
    implicitHeight: 6
    radius: height / 2
    color: Theme.surfaceHover
    Rectangle {
        visible: bar.value > 0
        width: Math.max(height, bar.width * Math.min(1, bar.value)); height: bar.height; radius: bar.radius
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: Theme.accent2 }
            GradientStop { position: 0.55; color: Theme.accent }
            GradientStop { position: 1; color: Theme.magenta }
        }
    }
}
