// A pixel plant that grows from your git commits. Run with: qs -p ~/Coding/code-plant
// Sits above the wallpaper and below every window; hover it for stats.
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Services.UPower
import Quickshell.Wayland
import "plant.js" as Plant

ShellRoot {
    id: root
    property real cell: 3.2          // size of one "pixel"; 3.2 is crisp at 1.25 scale
    property int marginRight: 40
    property int fps: 3
    property bool pauseOnBattery: true
    property int scanSeconds: 60

    property var plant: null
    property bool watering: false
    readonly property bool swaying: watering || !(pauseOnBattery && UPower.onBattery)

    Process {
        id: scan
        command: ["python3", Quickshell.shellDir + "/scan.py"]
        stdout: StdioCollector {
            onStreamFinished: {
                let next;
                try { next = JSON.parse(text); } catch (e) { console.warn("scan.py gave no usable output"); return; }
                if (root.plant && next.last > root.plant.last) { root.watering = true; dryOff.restart(); }
                root.plant = next;
            }
        }
        stderr: StdioCollector { onStreamFinished: if (text) console.warn(text) }
    }
    Timer { interval: root.scanSeconds * 1000; running: true; repeat: true; triggeredOnStart: true; onTriggered: scan.running = true }
    Timer { id: dryOff; interval: 8000; onTriggered: root.watering = false }

    PanelWindow {
        id: win
        WlrLayershell.layer: WlrLayer.Bottom
        WlrLayershell.namespace: "code-plant"
        exclusionMode: ExclusionMode.Ignore
        anchors { bottom: true; right: true }
        margins.right: root.marginRight
        implicitWidth: Math.round(Plant.W * root.cell)
        implicitHeight: Math.round(Plant.H * root.cell) + 64
        color: "transparent"

        Canvas {
            id: canvas
            anchors { bottom: parent.bottom; left: parent.left; right: parent.right }
            height: Math.round(Plant.H * root.cell)
            antialiasing: false
            onPaint: {
                const ctx = getContext("2d");
                ctx.clearRect(0, 0, width, height);
                if (!root.plant) return;
                const c = root.cell;
                const s = Object.assign({}, root.plant, { watering: root.watering });
                for (const r of Plant.render(s, Date.now() / 1000 % 10000)) {
                    ctx.fillStyle = r[3];
                    ctx.fillRect(r[0] * c, r[1] * c, r[2] * c, c);
                }
            }
            Timer { interval: 1000 / root.fps; running: root.swaying; repeat: true; onTriggered: canvas.requestPaint() }
            // While paused, still redraw whenever the plant itself changes.
            Connections {
                target: root
                function onPlantChanged() { canvas.requestPaint(); }
                function onWateringChanged() { canvas.requestPaint(); }
            }
            HoverHandler { id: hover }
        }

        Rectangle {
            visible: hover.hovered && root.plant !== null
            anchors { top: parent.top; horizontalCenter: parent.horizontalCenter }
            width: label.implicitWidth + 24; height: label.implicitHeight + 14
            radius: 10; color: "#e61c1f26"
            Text {
                id: label
                anchors.centerIn: parent
                horizontalAlignment: Text.AlignHCenter
                color: "#f0f0f0"; font.pixelSize: 12
                text: {
                    const p = root.plant;
                    if (!p) return "";
                    const mood = p.health > 0.8 ? "Happy" : p.health > 0.4 ? "Thirsty" : p.health > 0 ? "Wilting" : "Bone dry";
                    return `${mood} · ${Math.round(p.growth * 100)}% grown\n${p.today} today · ${p.streak}-day streak · ${p.total} total`;
                }
            }
        }
    }
}
