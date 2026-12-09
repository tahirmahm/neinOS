import QtQuick
import QtQuick.Shapes

Shape {
    id: face
    property real radius: Tokens.panelRadius
    property real rimWidth: 1
    property color fillColor: Tokens.surface
    property color rimColor: Tokens.divider
    property alias gradient: contour.fillGradient
    antialiasing: true

    readonly property real inset: Math.min(rimWidth / 2, width / 2, height / 2)
    readonly property real leftEdge: inset
    readonly property real topEdge: inset
    readonly property real rightEdge: Math.max(inset, width - inset)
    readonly property real bottomEdge: Math.max(inset, height - inset)
    readonly property real curvature: Math.max(0, Math.min(radius,
        (rightEdge - leftEdge) / 2, (bottomEdge - topEdge) / 2))
    // Two tangent-matched cubic segments meet at the quartic superellipse's
    // diagonal. The collinear endpoint handles join the straight edges smoothly.
    readonly property real diagonal: curvature * 0.159103585
    readonly property real shoulder: curvature * 0.55

    ShapePath {
        id: contour
        strokeWidth: face.rimWidth > 0 ? face.rimWidth : -1
        strokeColor: face.rimColor
        fillColor: face.fillColor
        joinStyle: ShapePath.RoundJoin
        startX: face.leftEdge + face.curvature
        startY: face.topEdge
        PathLine { x: face.rightEdge - face.curvature; y: face.topEdge }
        PathCubic {
            x: face.rightEdge - face.diagonal; y: face.topEdge + face.diagonal
            control1X: face.rightEdge - face.shoulder; control1Y: face.topEdge
            control2X: face.rightEdge - 2 * face.diagonal; control2Y: face.topEdge
        }
        PathCubic {
            x: face.rightEdge; y: face.topEdge + face.curvature
            control1X: face.rightEdge; control1Y: face.topEdge + 2 * face.diagonal
            control2X: face.rightEdge; control2Y: face.topEdge + face.shoulder
        }
        PathLine { x: face.rightEdge; y: face.bottomEdge - face.curvature }
        PathCubic {
            x: face.rightEdge - face.diagonal; y: face.bottomEdge - face.diagonal
            control1X: face.rightEdge; control1Y: face.bottomEdge - face.shoulder
            control2X: face.rightEdge; control2Y: face.bottomEdge - 2 * face.diagonal
        }
        PathCubic {
            x: face.rightEdge - face.curvature; y: face.bottomEdge
            control1X: face.rightEdge - 2 * face.diagonal; control1Y: face.bottomEdge
            control2X: face.rightEdge - face.shoulder; control2Y: face.bottomEdge
        }
        PathLine { x: face.leftEdge + face.curvature; y: face.bottomEdge }
        PathCubic {
            x: face.leftEdge + face.diagonal; y: face.bottomEdge - face.diagonal
            control1X: face.leftEdge + face.shoulder; control1Y: face.bottomEdge
            control2X: face.leftEdge + 2 * face.diagonal; control2Y: face.bottomEdge
        }
        PathCubic {
            x: face.leftEdge; y: face.bottomEdge - face.curvature
            control1X: face.leftEdge; control1Y: face.bottomEdge - 2 * face.diagonal
            control2X: face.leftEdge; control2Y: face.bottomEdge - face.shoulder
        }
        PathLine { x: face.leftEdge; y: face.topEdge + face.curvature }
        PathCubic {
            x: face.leftEdge + face.diagonal; y: face.topEdge + face.diagonal
            control1X: face.leftEdge; control1Y: face.topEdge + face.shoulder
            control2X: face.leftEdge; control2Y: face.topEdge + 2 * face.diagonal
        }
        PathCubic {
            x: face.leftEdge + face.curvature; y: face.topEdge
            control1X: face.leftEdge + 2 * face.diagonal; control1Y: face.topEdge
            control2X: face.leftEdge + face.shoulder; control2Y: face.topEdge
        }
    }
}
