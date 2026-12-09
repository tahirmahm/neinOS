import QtQuick
import QtQuick.Shapes
import "../../design" as Geometry

Geometry.ContinuousSurface {
    id: face
    property string surfaceRole: "panel"
    property color tint: Tokens.surfaceTint(surfaceRole)
    property color rim: Tokens.surfaceRim(surfaceRole)
    readonly property bool optical: Tokens.opticsAvailable && surfaceRole !== "canvas"

    radius: Tokens.panelRadius
    fillColor: tint
    rimColor: rim

    // The local coating and rim sit on the compositor's backdrop effect.
    gradient: LinearGradient {
        x1: 0
        y1: 0
        x2: 0
        y2: face.height
        GradientStop {
            position: 0
            color: face.optical ? Qt.lighter(face.tint, Tokens.dark ? 1.45 : 1.10) : face.tint
        }
        GradientStop { position: 0.39; color: face.tint }
        GradientStop {
            position: 0.79
            color: face.optical ? Qt.darker(face.tint, Tokens.dark ? 1.20 : 1.07) : face.tint
        }
        GradientStop {
            position: 1
            color: face.optical ? Qt.lighter(face.tint, 1.05) : face.tint
        }
    }
}
