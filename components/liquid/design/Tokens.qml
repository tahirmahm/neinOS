pragma Singleton
import QtQuick

QtObject {
    property string scheme: "system"
    property string material: "Solid"
    property bool reducedMotion: false
    readonly property bool dark: scheme === "dark"
        || (scheme === "system" && Qt.styleHints.colorScheme === Qt.ColorScheme.Dark)

    readonly property color background: dark ? "#101010" : "#f4f4f6"
    readonly property color surface: dark ? "#1a1a1a" : "#ffffff"
    readonly property color text: dark ? "#ffffff" : "#0b0b0b"
    readonly property color secondary: dark ? "#c5c5c9" : "#505056"
    readonly property color divider: dark ? "#49494d" : "#d7d7db"
    readonly property color accent: "#ffd200"
    readonly property color accentText: "#0b0b0b"
    readonly property color focus: dark ? "#ffd200" : "#594800"
    readonly property color danger: dark ? "#ffb5a9" : "#9b382e"
    readonly property color success: dark ? "#a4d3bb" : "#216449"
    readonly property color hover: dark ? "#303032" : "#ededef"
    readonly property color pressed: dark ? "#3b3b40" : "#e6e6e8"

    readonly property string fontFamily: Qt.fontFamilies().includes("Inter") ? "Inter" : "sans-serif"
    readonly property string monoFamily: Qt.fontFamilies().includes("IBM Plex Mono") ? "IBM Plex Mono" : "monospace"
    readonly property int bodySize: 13
    readonly property int secondarySize: 12
    readonly property int headingSize: 18
    readonly property int titleSize: 21
    readonly property int spacing: 4
    readonly property int controlHeight: 30
    readonly property int panelRadius: 16
    readonly property int windowRadius: 24
    readonly property int dockRadius: 24
    readonly property int hoverDuration: reducedMotion ? 0 : 100
    readonly property int pressDuration: reducedMotion ? 0 : 80
    readonly property int panelDuration: reducedMotion ? 0 : 160
    readonly property int controlDuration: reducedMotion ? 0 : 140

    function icon(name, tone = dark ? "light" : "dark") {
        return name ? Qt.resolvedUrl("icons/" + name + "-" + tone + ".svg") : ""
    }
}
