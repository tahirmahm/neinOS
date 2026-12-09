import QtQuick

// Integration and settling adapted from MacShell Spring.qml, revision a4144b3.
QtObject {
    id: spring

    property real target: 1
    property real value: target
    property bool animated: true
    property real response: 0.20
    property real velocity: 0
    readonly property real epsilon: 0.001

    onTargetChanged: {
        if (animated)
            frameAnimation.start()
        else
            snap()
    }
    onAnimatedChanged: {
        if (!animated)
            snap()
    }

    function snap() {
        frameAnimation.stop()
        value = target
        velocity = 0
    }

    function advance(frameTime) {
        const dt = Math.min(Math.max(frameTime, 0), 0.05)
        const frequency = 2 * Math.PI / Math.max(response, 0.02)
        const samples = Math.max(1, Math.ceil(dt / 0.004))
        const step = dt / samples
        let nextVelocity = velocity
        let nextValue = value
        for (let i = 0; i < samples; i++) {
            nextVelocity += (frequency * frequency * (target - nextValue) - 2 * frequency * nextVelocity) * step
            nextValue += nextVelocity * step
        }
        velocity = nextVelocity
        value = nextValue
        if (Math.abs(target - value) < epsilon && Math.abs(velocity) < epsilon * 10)
            snap()
    }

    property FrameAnimation frameAnimation: FrameAnimation {
        onTriggered: spring.advance(frameTime)
    }
}
