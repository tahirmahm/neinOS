pragma Singleton
import QtQuick

QtObject {
    property string scheme: "system"
    property string material: "Solid"
    property bool reducedMotion: false
    readonly property bool dark: scheme === "dark"
        || (scheme === "system" && Qt.styleHints.colorScheme === Qt.ColorScheme.Dark)

    readonly property color background: dark ? "#161b20" : "#f2f1ee"
    readonly property color surface: dark ? "#242b31" : "#fbfaf7"
    readonly property color text: dark ? "#f7f6f1" : "#181d20"
    readonly property color secondary: dark ? "#bac3c7" : "#525d63"
    readonly property color divider: dark ? "#3e484e" : "#d8dbd8"
    readonly property color accent: "#ffc83d"
    readonly property color accentText: "#181d20"
    readonly property color focus: dark ? "#8cc6f7" : "#276a9b"
    readonly property color danger: dark ? "#ffb5a9" : "#9b382e"
    readonly property color success: dark ? "#a4d3bb" : "#216449"
    readonly property color hover: dark ? "#343e47" : "#eeefeb"
    readonly property color pressed: dark ? "#424f59" : "#e4e6df"

    readonly property string fontFamily: Qt.fontFamilies().includes("Inter") ? "Inter" : "sans-serif"
    readonly property string monoFamily: Qt.fontFamilies().includes("IBM Plex Mono") ? "IBM Plex Mono" : "monospace"
    readonly property int bodySize: 15
    readonly property int secondarySize: 12
    readonly property int headingSize: 18
    readonly property int titleSize: 27
    readonly property int spacing: 4
    readonly property int controlHeight: 44
    readonly property int panelRadius: 28
    readonly property int windowRadius: 24
    readonly property int dockRadius: 32
    readonly property int hoverDuration: reducedMotion ? 0 : 100
    readonly property int pressDuration: reducedMotion ? 0 : 80
    readonly property int panelDuration: reducedMotion ? 0 : 160
    readonly property int controlDuration: reducedMotion ? 0 : 140

    function icon(name, tone = dark ? "light" : "dark") {
        return name ? Qt.resolvedUrl("icons/" + name + "-" + tone + ".svg") : ""
    }
}
