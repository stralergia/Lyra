import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Effects

ApplicationWindow {
    id: win
    property int _themeTick: 0
    property int _themeRev: 0
    property real _baseAlpha: 0.92
    property real _layerAlpha: 0.78
    property string _liveAccent: theme.accent_color()
    Connections {
        target: theme
        function onChanged() {
            win._themeRev += 1
            win._liveAccent = theme.accent_color()
        }
    }

    visible: true
    width: 1260
    height: 780
    minimumWidth: 880
    minimumHeight: 580
    flags: Qt.platform.os === "windows" ? (Qt.Window | Qt.FramelessWindowHint) : Qt.Window
    title: "Lyra"
    color: win.cBg

    property string activeTab: "Home"
    readonly property string appDir: Qt.resolvedUrl("..").toString().replace("file://", "")
    property real uiScale: 1.0
    Component.onCompleted: {
        if (typeof music !== "undefined" && music.zoom) {
            win.uiScale = music.zoom
        }
    }
    readonly property var zoomSteps: [0.5, 0.67, 0.75, 0.8, 0.9, 1.0, 1.1, 1.25, 1.5, 1.75, 2.0]

    function setZoom(val) {
        const clamped = Math.max(0.5, Math.min(2.0, Math.round(val * 100) / 100))
        win.uiScale = clamped
        if (typeof music !== "undefined" && music.set_zoom) {
            music.set_zoom(clamped)
        }
    }

    function stepZoom(dir) {
        let bestIdx = 0
        let bestDiff = 999
        for (let i = 0; i < win.zoomSteps.length; i++) {
            const d = Math.abs(win.zoomSteps[i] - win.uiScale)
            if (d < bestDiff) { bestDiff = d; bestIdx = i }
        }
        const nextIdx = Math.max(0, Math.min(win.zoomSteps.length - 1, bestIdx + dir))
        win.setZoom(win.zoomSteps[nextIdx])
    }

    Shortcut {
        sequence: "Space"
        context: Qt.ApplicationShortcut
        onActivated: {
            const f = win.activeFocusItem
            if (f && (f instanceof TextInput || f instanceof TextEdit)) return
            if (typeof music !== "undefined" && music && music.toggle_play) music.toggle_play()
        }
    }
    Shortcut {
        sequence: "Left"
        context: Qt.ApplicationShortcut
        onActivated: {
            const f = win.activeFocusItem
            if (f && (f instanceof TextInput || f instanceof TextEdit)) return
            if (typeof music !== "undefined" && music && music.seek_seconds) {
                music.seek_seconds(Math.max(0, (music.position || 0) - 5))
            }
        }
    }
    Shortcut {
        sequence: "Right"
        context: Qt.ApplicationShortcut
        onActivated: {
            const f = win.activeFocusItem
            if (f && (f instanceof TextInput || f instanceof TextEdit)) return
            if (typeof music !== "undefined" && music && music.seek_seconds) {
                music.seek_seconds((music.position || 0) + 5)
            }
        }
    }

    Shortcut {
        sequence: "Up"
        context: Qt.ApplicationShortcut
        onActivated: {
            const f = win.activeFocusItem
            if (f && (f instanceof TextInput || f instanceof TextEdit)) return
            if (typeof music !== "undefined" && music) {
                const cur = Number(music.volume || 0)
                const isNorm = cur <= 1.0 && cur >= 0.0
                const step = isNorm ? 0.05 : 5
                const maxV = isNorm ? 1.0 : 100
                const nextV = Math.min(maxV, Math.round((cur + step) * 100) / 100)
                if (typeof music.set_volume === "function") music.set_volume(nextV)
                else if (typeof music.setVolume === "function") music.setVolume(nextV)
                else music.volume = nextV
            }
        }
    }
    Shortcut {
        sequence: "Down"
        context: Qt.ApplicationShortcut
        onActivated: {
            const f = win.activeFocusItem
            if (f && (f instanceof TextInput || f instanceof TextEdit)) return
            if (typeof music !== "undefined" && music) {
                const cur = Number(music.volume || 0)
                const isNorm = cur <= 1.0 && cur >= 0.0
                const step = isNorm ? 0.05 : 5
                const nextV = Math.max(0, Math.round((cur - step) * 100) / 100)
                if (typeof music.set_volume === "function") music.set_volume(nextV)
                else if (typeof music.setVolume === "function") music.setVolume(nextV)
                else music.volume = nextV
            }
        }
    }
    Shortcut { sequence: "Ctrl++"; onActivated: win.stepZoom(1) }
    Shortcut { sequence: "Ctrl+="; onActivated: win.stepZoom(1) }
    Shortcut { sequence: "Ctrl+-"; onActivated: win.stepZoom(-1) }
    Shortcut { sequence: "Ctrl+0"; onActivated: win.setZoom(1.0) }
    property bool showHomeSections: true
    property bool showSettings: false
    property bool showPlaylists: false
    property bool showLyrics: false
    Connections {
        target: music
        function onNowPlayingChanged() {
            if (win.showLyrics) {
                music.load_lyrics("")
            }
        }
    }

    property var navHistory: [{ tab: "Home", home: true, playlists: false, settings: false }]
    property int navIndex: 0
    property bool _navLock: false

    function pushNav(tab, home, playlists, settings) {
        if (win._navLock) return
        var cur = win.navHistory[win.navIndex]
        if (cur && cur.tab === tab && cur.home === home && cur.playlists === playlists && cur.settings === settings) return
        var next = win.navHistory.slice(0, win.navIndex + 1)
        next.push({ tab: tab, home: home, playlists: playlists, settings: settings })
        win.navHistory = next
        win.navIndex = next.length - 1
    }

    function applyNav(state) {
        if (!state) return
        win._navLock = true
        win.activeTab = state.tab
        win.showHomeSections = state.home
        win.showPlaylists = state.playlists
        win.showSettings = state.settings
        win._navLock = false
    }

    function goBack() {
        if (win.navIndex > 0) {
            win.navIndex -= 1
            win.applyNav(win.navHistory[win.navIndex])
        }
    }

    function goForward() {
        if (win.navIndex + 1 < win.navHistory.length) {
            win.navIndex += 1
            win.applyNav(win.navHistory[win.navIndex])
        }
    }

    property bool showQueue: true

    function _withAlpha(hexStr, a) {
        const c = Qt.color(hexStr)
        return theme.transparency ? Qt.rgba(c.r, c.g, c.b, a) : c
    }
    readonly property color cBg: (win._themeRev, win._withAlpha(theme.col("background", "#1a1a1a"), win._baseAlpha))
    readonly property color cSurface: (win._themeRev, win._withAlpha(theme.col("surfaceContainer", "#252525"), win._layerAlpha))
    readonly property color cSurfaceLow: (win._themeRev, win._withAlpha(theme.col("surfaceContainerLow", "#202020"), win._layerAlpha))
    readonly property color cSurfaceHigh: (win._themeRev, win._withAlpha(theme.col("surfaceContainerHigh", "#303030"), Math.min(1.0, win._layerAlpha + 0.12)))
    readonly property color cOnSurface: (win._themeRev, theme.preset === "dark" ? "#f2f2f5" : (theme.preset === "light" ? "#1d1d1f" : theme.col("onSurface", "#eeeeee")))
    readonly property color cMuted: (win._themeRev, theme.preset === "dark" ? "#a8a8b3" : (theme.preset === "light" ? "#68686e" : theme.col("onSurfaceVariant", "#aaaaaa")))
    readonly property color cPrimary: (win._themeRev, (theme.preset === "dark" || theme.preset === "light") ? win._liveAccent : theme.col("primary", "#6aa84f"))
    readonly property color cOnPrimary: (win._themeRev, theme.col("onPrimary", "#ffffff"))
    // theme.preset / theme.transparency degisince QML renk bindinglerini tetikle
    
    Connections {
        target: theme
        function onThemeChanged() {
            win._themeTick++
            win._themeRev++
        }
    }
    
    // theme.preset / theme.transparency degisince QML renk bindinglerini tetikle
    readonly property color cPrimaryCont: (win._themeRev, theme.col("primaryContainer", "#335522"))
    readonly property color cOnPrimaryCont: (win._themeRev, theme.col("onPrimaryContainer", "#eeffd7"))


    Connections {
        target: music
        function onPlaylistOpened(pid, title) {
            win.showHomeSections = false
            win.showSettings = false
            win.showPlaylists = false
            win.activeTab = title || "Playlist"
            win.pushNav(win.activeTab, false, false, false)
        }
    }

    function fmtTime(sec) {
        var s = Math.max(0, Math.floor(sec || 0))
        var m = Math.floor(s / 60)
        var r = s % 60
        return m + ":" + (r < 10 ? "0" + r : r)
    }

    Item {
        id: zoomRoot
        width: parent.width / win.uiScale
        height: parent.height / win.uiScale
        scale: win.uiScale
        transformOrigin: Item.TopLeft

        ColumnLayout {
        anchors.fill: parent
        anchors.margins: win.visibility === Window.Maximized ? 6 : 12
        spacing: 8

        Item {
            visible: Qt.platform.os === "windows"
            Layout.fillWidth: true
            Layout.preferredHeight: 28

            Rectangle {
                anchors.fill: parent
                radius: 10
                color: win.cSurface
                border.width: 1
                border.color: Qt.rgba(win._liveAccent.r, win._liveAccent.g, win._liveAccent.b, 0.18)
            }

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 12
                anchors.rightMargin: 6
                spacing: 6

                Rectangle {
                    width: 7; height: 7; radius: 4
                    color: win._liveAccent
                }
                Text {
                    text: "Lyra"
                    font.pixelSize: 11
                    font.bold: true
                    color: win.cOnSurface
                }

                Item { Layout.fillWidth: true }

                Rectangle {
                    width: 34; height: 22; radius: 6
                    color: minMa.containsMouse ? win.cSurfaceHigh : "transparent"
                    Rectangle { anchors.centerIn: parent; width: 10; height: 1.5; color: win.cOnSurface }
                    MouseArea { id: minMa; anchors.fill: parent; hoverEnabled: true; onClicked: win.showMinimized() }
                }
                Rectangle {
                    width: 34; height: 22; radius: 6
                    color: maxMa.containsMouse ? win.cSurfaceHigh : "transparent"
                    Item {
                        anchors.centerIn: parent; width: 10; height: 10
                        Rectangle {
                            visible: win.visibility !== Window.Maximized
                            anchors.fill: parent; color: "transparent"; border.width: 1.4; border.color: win.cOnSurface
                        }
                        Rectangle {
                            visible: win.visibility === Window.Maximized
                            width: 7; height: 7; x: 2.5; y: 0.5; color: "transparent"; border.width: 1.2; border.color: win.cOnSurface
                        }
                        Rectangle {
                            visible: win.visibility === Window.Maximized
                            width: 7; height: 7; x: 0.5; y: 2.5; color: win.cSurface; border.width: 1.2; border.color: win.cOnSurface
                        }
                    }
                    MouseArea { id: maxMa; anchors.fill: parent; hoverEnabled: true; onClicked: win.visibility === Window.Maximized ? win.showNormal() : win.showMaximized() }
                }
                Rectangle {
                    width: 34; height: 22; radius: 6
                    color: closeMa.containsMouse ? "#e81123" : "transparent"
                    Item {
                        anchors.centerIn: parent; width: 10; height: 10
                        property color ic: closeMa.containsMouse ? "#ffffff" : win.cOnSurface
                        Rectangle { anchors.centerIn: parent; width: 12; height: 1.5; rotation: 45; color: parent.ic }
                        Rectangle { anchors.centerIn: parent; width: 12; height: 1.5; rotation: -45; color: parent.ic }
                    }
                    MouseArea { id: closeMa; anchors.fill: parent; hoverEnabled: true; onClicked: win.close() }
                }
            }

            MouseArea {
                anchors.fill: parent
                anchors.rightMargin: 116
                z: -1
                onDoubleClicked: win.visibility === Window.Maximized ? win.showNormal() : win.showMaximized()
                DragHandler { target: null; onActiveChanged: if (active) win.startSystemMove() }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 12

            // SOL SIDEBAR
            Rectangle {
                Layout.preferredWidth: 220
                Layout.fillHeight: true
                radius: 20
                color: win.cSurface
                clip: true

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 12
                    spacing: 5

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.leftMargin: 10
                        Layout.rightMargin: 4
                        Layout.bottomMargin: 6

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 7

                            Text {
                                text: "Lyra"
                                font.pixelSize: 22
                                font.bold: true
                                color: win.cPrimary
                            }

                            Item {
                                Layout.preferredWidth: 22
                                Layout.preferredHeight: 22

                                Canvas {
                                    anchors.fill: parent
                                    layer.enabled: true
                                    layer.smooth: true
                                    layer.textureSize: Qt.size(66, 66)
                                    property color waveColor: win.cPrimary
                                    onWaveColorChanged: requestPaint()
                                    onPaint: {
                                        var ctx = getContext("2d");
                                        ctx.reset();
                                        ctx.scale(width / 64, height / 64);
                                        ctx.strokeStyle = waveColor;
                                        ctx.lineWidth = 6.5;
                                        ctx.lineCap = "round";
                                        ctx.lineJoin = "round";
                                        ctx.beginPath();
                                        ctx.moveTo(10, 32);
                                        ctx.bezierCurveTo(17, 14, 24, 14, 29, 32);
                                        ctx.bezierCurveTo(34, 50, 41, 50, 46, 32);
                                        ctx.bezierCurveTo(49, 20, 52, 20, 54, 32);
                                        ctx.stroke();
                                    }
                                }
                            }

                            Item { Layout.fillWidth: true }
                        }

                        // Settings Gear Icon (Vector)
                        Rectangle {
                            Layout.preferredWidth: 32
                            Layout.preferredHeight: 32
                            radius: 16
                            color: win.showSettings ? win.cPrimary : (gearMa.containsMouse ? win.cSurfaceHigh : "transparent")
                            Behavior on color { ColorAnimation { duration: 150 } }

                            Canvas {
                                layer.enabled: true
                                layer.smooth: true
                                layer.textureSize: Qt.size(Math.max(1, Math.round(width * 3)), Math.max(1, Math.round(height * 3)))
                                anchors.centerIn: parent
                                width: 18
                                height: 18
                                property color c: win.showSettings ? win.cOnPrimary : (gearMa.containsMouse ? win.cOnSurface : win.cMuted)
                                onCChanged: requestPaint()
                                onPaint: {
                                    var ctx = getContext("2d")
                                    ctx.clearRect(0, 0, width, height)
                                    var cx = width / 2, cy = height / 2
                                    ctx.fillStyle = c
                                    // Dişliler
                                    for (var i = 0; i < 8; i++) {
                                        ctx.save()
                                        ctx.translate(cx, cy)
                                        ctx.rotate(i * Math.PI / 4)
                                        ctx.fillRect(-1.7, -8.2, 3.4, 3.2)
                                        ctx.restore()
                                    }
                                    // Ana gövde
                                    ctx.beginPath()
                                    ctx.arc(cx, cy, 5.8, 0, Math.PI * 2)
                                    ctx.fill()
                                    // Orta delik
                                    ctx.globalCompositeOperation = "destination-out"
                                    ctx.beginPath()
                                    ctx.arc(cx, cy, 2.5, 0, Math.PI * 2)
                                    ctx.fill()
                                    ctx.globalCompositeOperation = "source-over"
                                }
                            }

                            MouseArea {
                                id: gearMa
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    win.activeTab = "Settings"
                                    win.showHomeSections = false
                                    win.showPlaylists = false
                                    win.showSettings = true
                                    win.pushNav("Settings", false, false, true)
                                }
                            }
                        }
                    }

                    Repeater {
                        model: [
                            { name: "Home", icon: "⌂" },
                            { name: "Liked Music", icon: "♥" },
                            { name: "Playlists", icon: "▤" }
                        ]
                        delegate: Rectangle {
                            required property var modelData
                            Layout.fillWidth: true
                            Layout.preferredHeight: 38
                            radius: 19
                            property bool isActive: win.activeTab === modelData.name
                            color: isActive ? win.cPrimary : (ma.containsMouse ? win.cSurfaceHigh : "transparent")
                            Behavior on color { ColorAnimation { duration: 150 } }

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 14
                                anchors.rightMargin: 14
                                spacing: 10
                                Canvas {
                                    layer.enabled: true
                                    layer.smooth: true
                                    layer.textureSize: Qt.size(Math.max(1, Math.round(width * 3)), Math.max(1, Math.round(height * 3)))
                                    Layout.preferredWidth: 18
                                    Layout.preferredHeight: 18
                                    property string kind: modelData.name
                                    property color c: isActive ? win.cOnPrimary : (ma.containsMouse ? win.cOnSurface : win.cMuted)
                                    onCChanged: requestPaint()
                                    onKindChanged: requestPaint()
                                    onPaint: {
                                        var ctx = getContext("2d")
                                        ctx.clearRect(0, 0, width, height)
                                        ctx.fillStyle = c
                                        ctx.strokeStyle = c
                                        if (kind === "Home") {
                                            // İçi dolu modern ev
                                            ctx.beginPath()
                                            ctx.moveTo(9, 1.8)
                                            ctx.lineTo(1.5, 8)
                                            ctx.lineTo(3.5, 8)
                                            ctx.lineTo(3.5, 16)
                                            ctx.lineTo(7.2, 16)
                                            ctx.lineTo(7.2, 11.2)
                                            ctx.lineTo(10.8, 11.2)
                                            ctx.lineTo(10.8, 16)
                                            ctx.lineTo(14.5, 16)
                                            ctx.lineTo(14.5, 8)
                                            ctx.lineTo(16.5, 8)
                                            ctx.closePath()
                                            ctx.fill()
                                        } else if (kind === "Liked Music") {
                                            // İçi dolu modern kalp
                                            ctx.beginPath()
                                            ctx.moveTo(9, 15.8)
                                            ctx.bezierCurveTo(1.5, 11.2, 1.5, 5.2, 5.4, 3.6)
                                            ctx.bezierCurveTo(7.2, 2.9, 8.6, 3.8, 9, 5.1)
                                            ctx.bezierCurveTo(9.4, 3.8, 10.8, 2.9, 12.6, 3.6)
                                            ctx.bezierCurveTo(16.5, 5.2, 16.5, 11.2, 9, 15.8)
                                            ctx.closePath()
                                            ctx.fill()
                                        } else {
                                            // İçi dolu modern playlist (kalın yuvarlatılmış çizgiler + nota)
                                            ctx.lineWidth = 2.0
                                            ctx.lineCap = "round"
                                            ctx.beginPath(); ctx.moveTo(2, 4.5); ctx.lineTo(12, 4.5); ctx.stroke()
                                            ctx.beginPath(); ctx.moveTo(2, 9); ctx.lineTo(12, 9); ctx.stroke()
                                            ctx.beginPath(); ctx.moveTo(2, 13.5); ctx.lineTo(8.5, 13.5); ctx.stroke()
                                            ctx.beginPath(); ctx.arc(13, 13.5, 2.4, 0, Math.PI * 2); ctx.fill()
                                            ctx.beginPath(); ctx.moveTo(15, 13.5); ctx.lineTo(15, 5.5); ctx.lineTo(17.2, 6.6); ctx.stroke()
                                        }
                                    }
                                }
                                Text {
                                    text: modelData.name
                                    font.pixelSize: 13
                                    font.weight: isActive ? Font.DemiBold : Font.Normal
                                    color: isActive ? win.cOnPrimary : win.cOnSurface
                                    Layout.fillWidth: true
                                    elide: Text.ElideRight
                                }
                            }

                            MouseArea {
                                id: ma
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    win.activeTab = modelData.name
                                    if (modelData.name === "Home") {
                                        win.showSettings = false
                                        win.showPlaylists = false
                                        win.showHomeSections = true
                                        win.pushNav("Home", true, false, false)
                                        music.load_home()
                                    } else if (modelData.name === "Liked Music") {
                                        win.showSettings = false
                                        win.showPlaylists = false
                                        win.showHomeSections = false
                                        win.pushNav("Liked Music", false, false, false)
                                        music.load_liked()
                                    } else if (modelData.name === "Playlists") {
                                        win.showSettings = false
                                        win.showHomeSections = false
                                        win.showPlaylists = true
                                        win.pushNav("Playlists", false, true, false)
                                        music.load_playlists()
                                    }
                                }
                            }
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 1
                        Layout.topMargin: 6
                        Layout.bottomMargin: 4
                        color: win.cSurfaceHigh
                    }

                    Text {
                        text: "Your Playlists"
                        font.pixelSize: 11
                        font.bold: true
                        color: win.cMuted
                        Layout.leftMargin: 10
                    }

                    ListView {
                        id: plList
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        spacing: 2
                        boundsBehavior: Flickable.StopAtBounds
                        model: (music.playlists || []).filter(pl => {
                            const title = (pl.title || "").trim().toLowerCase();
                            const pid = (pl.playlistId || pl.id || "").trim();
                            return title !== "liked music" && pid !== "LM";
                        })
                        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AlwaysOff }

                        delegate: Rectangle {
                            required property var modelData
                            readonly property bool isActive: win.activeTab === modelData.title
                            width: plList.width
                            height: 34
                            radius: 17
                            color: isActive ? win.cPrimary : (pma.containsMouse ? win.cSurfaceHigh : "transparent")

                            Text {
                                anchors.verticalCenter: parent.verticalCenter
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.leftMargin: 12
                                anchors.rightMargin: 10
                                text: modelData.title
                                font.pixelSize: 12
                                font.weight: parent.isActive ? Font.DemiBold : Font.Normal
                                color: parent.isActive ? win.cOnPrimary : win.cOnSurface
                                elide: Text.ElideRight
                            }

                            MouseArea {
                                id: pma
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    win.activeTab = modelData.title
                                    win.showSettings = false
                                    win.showPlaylists = false
                                    win.showHomeSections = false
                                    music.open_playlist(modelData.playlistId)
                                }
                            }
                        }
                    }


                }
            }

            // ORTA ALAN
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                radius: 20
                color: win.cSurfaceLow
                clip: true

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 18
                    spacing: 12

                    RowLayout {

                        // BACK BUTTON (Vector)
                        Rectangle {
                            Layout.preferredWidth: 34
                            Layout.preferredHeight: 34
                            radius: 17
                            color: (win.navIndex > 0 && backMa.containsMouse) ? win.cSurfaceHigh : "transparent"
                            opacity: win.navIndex > 0 ? 1.0 : 0.3
                            Behavior on color { ColorAnimation { duration: 120 } }
                            Canvas {
                                layer.enabled: true
                                layer.smooth: true
                                layer.textureSize: Qt.size(Math.max(1, Math.round(width * 3)), Math.max(1, Math.round(height * 3)))
                                anchors.centerIn: parent
                                width: 14; height: 14
                                property color c: win.cOnSurface
                                onCChanged: requestPaint()
                                onPaint: {
                                    var ctx = getContext("2d"); ctx.clearRect(0, 0, width, height)
                                    ctx.strokeStyle = c; ctx.lineWidth = 1.8; ctx.lineCap = "round"; ctx.lineJoin = "round"
                                    ctx.beginPath(); ctx.moveTo(9.5, 2.5); ctx.lineTo(4.5, 7); ctx.lineTo(9.5, 11.5); ctx.stroke()
                                }
                            }
                            MouseArea {
                                id: backMa
                                anchors.fill: parent
                                hoverEnabled: true
                                enabled: win.navIndex > 0
                                cursorShape: win.navIndex > 0 ? Qt.PointingHandCursor : Qt.ArrowCursor
                                onClicked: win.goBack()
                            }
                        }

                        // FORWARD BUTTON (Vector)
                        Rectangle {
                            Layout.preferredWidth: 34
                            Layout.preferredHeight: 34
                            radius: 17
                            color: (win.navIndex + 1 < win.navHistory.length && fwdMa.containsMouse) ? win.cSurfaceHigh : "transparent"
                            opacity: (win.navIndex + 1 < win.navHistory.length) ? 1.0 : 0.3
                            Behavior on color { ColorAnimation { duration: 120 } }
                            Canvas {
                                layer.enabled: true
                                layer.smooth: true
                                layer.textureSize: Qt.size(Math.max(1, Math.round(width * 3)), Math.max(1, Math.round(height * 3)))
                                anchors.centerIn: parent
                                width: 14; height: 14
                                property color c: win.cOnSurface
                                onCChanged: requestPaint()
                                onPaint: {
                                    var ctx = getContext("2d"); ctx.clearRect(0, 0, width, height)
                                    ctx.strokeStyle = c; ctx.lineWidth = 1.8; ctx.lineCap = "round"; ctx.lineJoin = "round"
                                    ctx.beginPath(); ctx.moveTo(4.5, 2.5); ctx.lineTo(9.5, 7); ctx.lineTo(4.5, 11.5); ctx.stroke()
                                }
                            }
                            MouseArea {
                                id: fwdMa
                                anchors.fill: parent
                                hoverEnabled: true
                                enabled: win.navIndex + 1 < win.navHistory.length
                                cursorShape: (win.navIndex + 1 < win.navHistory.length) ? Qt.PointingHandCursor : Qt.ArrowCursor
                                onClicked: win.goForward()
                            }
                        }

                        Layout.fillWidth: true
                        spacing: 10

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 42
                            radius: 21
                            color: win.cSurface

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 16
                                anchors.rightMargin: 16
                                spacing: 8
                                Text {
                                    text: "⌕"
                                    color: win.cMuted
                                    font.pixelSize: 15
                                    Layout.preferredWidth: 18
                                    horizontalAlignment: Text.AlignHCenter
                                    verticalAlignment: Text.AlignVCenter
                                }
                                TextInput {
                                    id: searchInput
                                    Layout.fillWidth: true
                                    color: win.cOnSurface
                                    font.pixelSize: 13
                                    verticalAlignment: TextInput.AlignVCenter
                                    clip: true
                                    onAccepted: {
                                        if (text.trim().length > 0) {
                                            win.activeTab = "Search: " + text
                                            win.showSettings = false
                                        win.showHomeSections = false
                                            music.search(text)
                                        }
                                    }
                                    Text {
                                        anchors.verticalCenter: parent.verticalCenter
                                        visible: !searchInput.text && !searchInput.activeFocus
                                        text: "Search songs, artists, or albums..."
                                        color: win.cMuted
                                        font.pixelSize: 13
                                    }
                                }
                            }
                        }


                    }

                    RowLayout {
                        Layout.fillWidth: true
                        Text {
                            visible: !win.showHomeSections
                            text: win.activeTab
                            font.pixelSize: 20
                            font.bold: true
                            color: win.cOnSurface
                            elide: Text.ElideRight
                            Layout.fillWidth: true
                        }
                        Rectangle {
                            visible: !win.showHomeSections && !win.showSettings && !win.showPlaylists && win.activeTab !== "Liked Music" && music.currentPlaylistId !== "" && win.activeTab.indexOf("Search:") !== 0
                            Layout.preferredWidth: 88
                            Layout.preferredHeight: 32
                            radius: 16
                            color: music.isCurrentPlaylistSaved ? win.cSurfaceHigh : win.cPrimary
                            Behavior on color { ColorAnimation { duration: 150 } }
                            Text {
                                anchors.centerIn: parent
                                text: music.isCurrentPlaylistSaved ? "✓ Saved" : "+ Save"
                                font.pixelSize: 12
                                font.weight: Font.DemiBold
                                color: music.isCurrentPlaylistSaved ? win.cOnSurface : win.cOnPrimary
                            }
                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: music.toggle_save_playlist()
                            }
                        }
                        Rectangle {
                            visible: win.showPlaylists
                            Layout.preferredWidth: 74
                            Layout.preferredHeight: 32
                            radius: 16
                            color: win.cPrimary
                            Text {
                                anchors.centerIn: parent
                                text: "+ New"
                                font.pixelSize: 12
                                font.weight: Font.DemiBold
                                color: win.cOnPrimary
                            }
                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    playlistDialog.mode = "create";
                                    playlistDialog.targetId = "";
                                    playlistTitleInput.text = "";
                                    playlistDialog.open();
                                    playlistTitleInput.forceActiveFocus();
                                }
                            }
                        }
                        Rectangle {
                            visible: !win.showHomeSections && !win.showSettings && !win.showPlaylists && win.activeTab !== "Liked Music" && music.currentPlaylistId !== "" && win.activeTab.indexOf("Search:") !== 0
                            Layout.preferredWidth: 74
                            Layout.preferredHeight: 32
                            radius: 16
                            color: win.cSurfaceHigh
                            Text {
                                anchors.centerIn: parent
                                text: "+ Add"
                                font.pixelSize: 12
                                font.weight: Font.DemiBold
                                color: win.cOnSurface
                            }
                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: music.add_current_to_playlist(music.currentPlaylistId)
                            }
                        }
                        Rectangle {
                            visible: !win.showHomeSections && !win.showSettings && !win.showPlaylists && win.activeTab !== "Liked Music" && music.currentPlaylistId !== "" && win.activeTab.indexOf("Search:") !== 0
                            Layout.preferredWidth: 78
                            Layout.preferredHeight: 32
                            radius: 16
                            color: win.cSurfaceHigh
                            Text {
                                anchors.centerIn: parent
                                text: "Rename"
                                font.pixelSize: 12
                                font.weight: Font.DemiBold
                                color: win.cOnSurface
                            }
                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    playlistDialog.mode = "rename";
                                    playlistDialog.targetId = music.currentPlaylistId;
                                    playlistTitleInput.text = win.activeTab;
                                    playlistDialog.open();
                                    playlistTitleInput.selectAll();
                                    playlistTitleInput.forceActiveFocus();
                                }
                            }
                        }
                        Rectangle {
                            visible: !win.showHomeSections && !win.showSettings && !win.showPlaylists && win.activeTab !== "Liked Music" && music.currentPlaylistId !== "" && win.activeTab.indexOf("Search:") !== 0
                            Layout.preferredWidth: 68
                            Layout.preferredHeight: 32
                            radius: 16
                            color: Qt.rgba(win.cPrimary.r, win.cPrimary.g, win.cPrimary.b, 0.16)
                            Text {
                                anchors.centerIn: parent
                                text: "Delete"
                                font.pixelSize: 12
                                font.weight: Font.DemiBold
                                color: win.cPrimary
                            }
                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    music.delete_playlist(music.currentPlaylistId);
                                    win.showPlaylists = true;
                                    win.pushNav("Playlists", false, true, false);
                                }
                            }
                        }
                        Item { visible: win.showHomeSections && !win.showSettings; Layout.fillWidth: true }
                        
                    }

                    RowLayout {
                        id: searchFilterBar
                        visible: !win.showHomeSections && !win.showSettings && !win.showPlaylists && win.activeTab.indexOf("Search:") === 0
                        Layout.fillWidth: true
                        spacing: 6

                        Repeater {
                            model: [
                                { key: "all", label: "All" },
                                { key: "songs", label: "Songs" },
                                { key: "albums", label: "Albums" },
                                { key: "artists", label: "Artists" },
                                { key: "playlists", label: "Playlists" }
                            ]

                            delegate: Rectangle {
                                required property var modelData
                                readonly property bool selected: (music && music.searchFilter ? music.searchFilter : "all") === modelData.key
                                height: 28
                                width: pillTxt.implicitWidth + 22
                                radius: 14
                                color: selected ? win.cPrimary : win.cSurfaceHigh
                                border.width: 1
                                border.color: selected ? win.cPrimary : Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.12)

                                Text {
                                    id: pillTxt
                                    anchors.centerIn: parent
                                    text: modelData.label
                                    font.pixelSize: 12
                                    font.weight: selected ? Font.DemiBold : Font.Normal
                                    color: selected ? win.cOnPrimary : win.cOnSurface
                                }

                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        searchInput.focus = false;
                                        var q = searchInput.text.trim();
                                        if (!q && win.activeTab.indexOf("Search:") === 0) {
                                            q = win.activeTab.slice(7).trim();
                                        }
                                        music.search_with_filter(q, modelData.key);
                                    }
                                }
                            }
                        }
                        Item { Layout.fillWidth: true }
                    }

                    // HOME EMPTY STATE: Giriş yapılmamışsa karşılama kartı
                    Item {
                        visible: win.showHomeSections && !win.showSettings && !music.loggedIn
                        Layout.fillWidth: true
                        Layout.fillHeight: true

                        Column {
                            anchors.centerIn: parent
                            width: Math.min(parent.width - 48, 420)
                            spacing: 14

                            Text {
                                width: parent.width
                                horizontalAlignment: Text.AlignHCenter
                                text: "Welcome to Lyra"
                                font.pixelSize: 26
                                font.bold: true
                                color: win.cOnSurface
                            }

                            Text {
                                width: parent.width
                                horizontalAlignment: Text.AlignHCenter
                                wrapMode: Text.WordWrap
                                text: "Connect your YouTube Music account in Settings to browse, search, and play your music."
                                font.pixelSize: 14
                                color: win.cMuted
                            }

                            Item { width: 1; height: 6 }

                            Rectangle {
                                anchors.horizontalCenter: parent.horizontalCenter
                                width: 156
                                height: 40
                                radius: 20
                                color: emptySetMa.containsMouse ? Qt.lighter(win.cPrimary, 1.08) : win.cPrimary

                                Text {
                                    anchors.centerIn: parent
                                    text: "Open Settings"
                                    font.pixelSize: 14
                                    font.bold: true
                                    color: win.cOnPrimary
                                }

                                MouseArea {
                                    id: emptySetMa
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        win.activeTab = "Settings"
                                        win.showHomeSections = false
                                        win.showPlaylists = false
                                        win.showSettings = true
                                        win.pushNav("Settings", false, false, true)
                                    }
                                }
                            }
                        }
                    }

                    // HOME: YouTube Music Bölümleri (Hızlı seçimler, Kütüphanem, Unutulan favoriler...)
                    ListView {
                        visible: win.showHomeSections && !win.showSettings && music.loggedIn
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        spacing: 18
                        boundsBehavior: Flickable.StopAtBounds
                        model: music.sections
                        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AlwaysOff }

                        delegate: Column {
                            required property var modelData
                            width: ListView.view.width
                            spacing: 10

                            Text {
                                text: modelData.title
                                font.pixelSize: 19
                                font.bold: true
                                color: win.cOnSurface
                            }

                            ListView {
                                id: hList
                                width: parent.width
                                height: 175
                                orientation: ListView.Horizontal
                                clip: true
                                spacing: 12
                                boundsBehavior: Flickable.StopAtBounds
                                model: modelData.items

                                delegate: Rectangle {
                                    required property var modelData
                                    required property int index
                                    width: 136
                                    height: 172
                                    radius: 14
                                    color: hma.containsMouse ? win.cSurfaceHigh : win.cSurface
                                    Behavior on color { ColorAnimation { duration: 120 } }

                                    Column {
                                        anchors.fill: parent
                                        anchors.margins: 8
                                        spacing: 6

                                        Rectangle {
                                            width: 120
                                            height: 120
                                            radius: 10
                                            color: win.cPrimaryCont
                                            clip: true
                                            Image {
                                                anchors.fill: parent
                                                source: modelData.thumb
                                                fillMode: Image.PreserveAspectCrop
                                                asynchronous: true
                                            }
                                        }

                                        Text {
                                            width: 120
                                            text: modelData.title
                                            font.pixelSize: 12
                                            font.weight: Font.DemiBold
                                            color: win.cOnSurface
                                            elide: Text.ElideRight
                                        }
                                        Text {
                                            width: 120
                                            text: modelData.artist
                                            font.pixelSize: 10
                                            color: win.cMuted
                                            elide: Text.ElideRight
                                        }
                                    }

                                    MouseArea {
                                        id: hma
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: music.play_list_item(hList.model, index)
                                    }
                                }
                            }
                        }
                    }



                    // PLAYLISTS PAGE
                    GridView {
                        id: plGrid
                        visible: win.showPlaylists && !win.showSettings
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        boundsBehavior: Flickable.StopAtBounds
                        model: music.playlists
                        property int cols: width >= 720 ? 4 : (width >= 480 ? 3 : 2)
                        cellWidth: Math.floor(width / cols)
                        cellHeight: cellWidth + 32
                        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AlwaysOff }

                        delegate: Item {
                            required property var modelData
                            width: plGrid.cellWidth
                            height: plGrid.cellHeight

                            Rectangle {
                                anchors.fill: parent
                                anchors.margins: 6
                                radius: 14
                                color: plCardMa.containsMouse ? win.cSurfaceHigh : win.cSurface
                                Behavior on color { ColorAnimation { duration: 120 } }

                                ColumnLayout {
                                    anchors.fill: parent
                                    anchors.margins: 8
                                    spacing: 6

                                    Rectangle {
                                        Layout.fillWidth: true
                                        Layout.fillHeight: true
                                        radius: 10
                                        color: win.cPrimaryCont
                                        clip: true
                                        Image {
                                            anchors.fill: parent
                                            source: modelData.thumb
                                            fillMode: Image.PreserveAspectCrop
                                            asynchronous: true
                                        }
                                    }

                                    Text {
                                        text: modelData.title
                                        font.pixelSize: 12
                                        font.weight: Font.DemiBold
                                        color: win.cOnSurface
                                        elide: Text.ElideRight
                                        Layout.fillWidth: true
                                    }
                                }

                                MouseArea {
                                    id: plCardMa
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        win.activeTab = modelData.title
                                        win.showPlaylists = false
                                        win.showHomeSections = false
                                        music.open_playlist(modelData.playlistId)
                                    }
                                }
                            }
                        }
                    }

                    // SETTINGS PAGE
                    ScrollView {
                        id: settingsScroll
                        visible: win.showSettings
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        contentWidth: availableWidth
                        contentHeight: settingsCol.implicitHeight + 64
                        background: Item {}
                        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                        ColumnLayout {
                            id: settingsCol
                            width: settingsScroll.availableWidth
                            spacing: 16

                        Text {
                            text: "Account"
                            font.pixelSize: 15
                            font.bold: true
                            color: win.cMuted
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 88
                            radius: 16
                            color: win.cSurface

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 20
                                anchors.rightMargin: 20
                                spacing: 16

                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 4
                                    Text {
                                        text: "YouTube Music"
                                        font.pixelSize: 16
                                        font.bold: true
                                        color: win.cOnSurface
                                    }
                                    Text {
                                        text: music.loggedIn ? "Connected — syncing playlists and likes" : "Not connected"
                                        font.pixelSize: 12
                                        color: music.loggedIn ? win.cPrimary : win.cMuted
                                    }
                                }

                                Item { Layout.fillWidth: true }
                                Rectangle {
                                    Layout.preferredWidth: 112
                                    Layout.preferredHeight: 38
                                    radius: 19
                                    color: music.loggedIn ? win.cSurfaceHigh : win.cPrimary

                                    Text {
                                        anchors.centerIn: parent
                                        text: music.loggedIn ? "Disconnect" : "Connect"
                                        font.pixelSize: 13
                                        font.weight: Font.DemiBold
                                        color: music.loggedIn ? win.cOnSurface : win.cOnPrimary
                                    }

                                    MouseArea {
                                        anchors.fill: parent
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: {
                                            if (music.loggedIn) music.logout()
                                            else music.open_login()
                                        }
                                    }
                                }
                            }
                        }

                        Text {
                            text: "Interface"
                            font.pixelSize: 13
                            font.bold: true
                            color: win.cMuted
                            Layout.topMargin: 16
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            implicitHeight: zoomCardCol.implicitHeight + 32
                            radius: 14
                            color: win.cSurface

                            ColumnLayout {
                                id: zoomCardCol
                                anchors.fill: parent
                                anchors.margins: 16
                                spacing: 8

                                Text {
                                    text: "Zoom level"
                                    font.pixelSize: 15
                                    font.bold: true
                                    color: win.cOnSurface
                                }
                                Text {
                                    text: "Adjust the size of the interface. You can also change this with ctrl +/-."
                                    font.pixelSize: 12
                                    color: win.cMuted
                                }

                                Item {
                                    id: zoomTrackArea
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: 54
                                    Layout.topMargin: 4

                                    function xForVal(v) {
                                        const pad = 10
                                        const frac = (v - 0.5) / 1.5
                                        return pad + frac * (width - pad * 2)
                                    }

                                    function valFromX(px) {
                                        const pad = 10
                                        const frac = Math.max(0, Math.min(1, (px - pad) / Math.max(1, width - pad * 2)))
                                        const raw = 0.5 + frac * 1.5
                                        let best = 1.0
                                        let bestDiff = 999
                                        for (let i = 0; i < win.zoomSteps.length; i++) {
                                            const d = Math.abs(win.zoomSteps[i] - raw)
                                            if (d < bestDiff) { bestDiff = d; best = win.zoomSteps[i] }
                                        }
                                        return best
                                    }

                                    Repeater {
                                        model: win.zoomSteps
                                        delegate: Text {
                                            required property var modelData
                                            x: zoomTrackArea.xForVal(modelData) - width / 2
                                            y: 0
                                            text: Math.round(modelData * 100)
                                            font.pixelSize: 11
                                            font.bold: Math.abs(win.uiScale - modelData) < 0.01
                                            color: Math.abs(win.uiScale - modelData) < 0.01 ? win.cOnSurface : win.cMuted
                                        }
                                    }

                                    Rectangle {
                                        anchors.left: parent.left
                                        anchors.right: parent.right
                                        y: 30
                                        height: 12
                                        radius: 6
                                        color: win.cSurfaceHigh
                                    }

                                    Rectangle {
                                        anchors.left: parent.left
                                        y: 30
                                        height: 12
                                        width: Math.max(12, zoomTrackArea.xForVal(win.uiScale))
                                        radius: 6
                                        color: win.cPrimary
                                    }

                                    Repeater {
                                        model: win.zoomSteps
                                        delegate: Rectangle {
                                            required property var modelData
                                            width: 5
                                            height: 5
                                            radius: 2.5
                                            x: zoomTrackArea.xForVal(modelData) - width / 2
                                            y: 33.5
                                            color: modelData <= win.uiScale ? win.cOnPrimary : win.cMuted
                                            opacity: 0.75
                                        }
                                    }

                                    Rectangle {
                                        width: 5
                                        height: 24
                                        radius: 2.5
                                        x: zoomTrackArea.xForVal(win.uiScale) - width / 2
                                        y: 24
                                        color: win.cOnSurface
                                    }

                                    MouseArea {
                                        anchors.fill: parent
                                        cursorShape: Qt.PointingHandCursor
                                        onPressed: (mouse) => win.setZoom(zoomTrackArea.valFromX(mouse.x))
                                        onPositionChanged: (mouse) => {
                                            if (pressed) win.setZoom(zoomTrackArea.valFromX(mouse.x))
                                        }
                                    }
                                }
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            implicitHeight: themeCardCol.implicitHeight + 32
                            radius: 14
                            color: Qt.rgba(1, 1, 1, 0.04)
                            border.color: Qt.rgba(1, 1, 1, 0.08)

                            ColumnLayout {
                                id: themeCardCol
                                anchors.fill: parent
                                anchors.margins: 16
                                spacing: 14

                                Text {
                                    text: "Appearance"
                                    font.pixelSize: 15
                                    font.bold: true
                                    color: win.cOnSurface
                                }

                                GridLayout {
                                    Layout.fillWidth: true
                                    columns: 3
                                    columnSpacing: 12

                                    Repeater {
                                        model: [
                                            { id: "caelestia", label: "Caelestia", bg: theme.dynamic_col("background") || "#14191f", side: theme.dynamic_col("surfaceContainer") || "#1d242d", accent: theme.dynamic_col("primary") || "#7fb5e6", muted: theme.dynamic_col("onSurfaceVariant") || "#58687a" },
                                            { id: "dark",      label: "Dark",      bg: "#0e0e11", side: "#16161a", accent: win._liveAccent, muted: "#52525e" },
                                            { id: "light",     label: "Light",     bg: "#f2f2f0", side: "#e9e9e5", accent: win._liveAccent, muted: "#8c8c96" }
                                        ]

                                        delegate: ColumnLayout {
                                            Layout.fillWidth: true
                                            Layout.preferredWidth: 0
                                            spacing: 6

                                            Rectangle {
                                                Layout.fillWidth: true
                                                Layout.preferredHeight: 68
                                                radius: 10
                                                color: modelData.bg
                                                border.width: theme.preset === modelData.id ? 2 : 1
                                                border.color: theme.preset === modelData.id ? modelData.accent : Qt.rgba(0.5, 0.5, 0.5, 0.25)

                                                RowLayout {
                                                    anchors.fill: parent
                                                    spacing: 0

                                                    Rectangle {
                                                        Layout.preferredWidth: 24
                                                        Layout.fillHeight: true
                                                        radius: 9
                                                        color: modelData.side
                                                        ColumnLayout {
                                                            anchors.centerIn: parent
                                                            spacing: 4
                                                            Rectangle { width: 10; height: 3; radius: 1.5; color: modelData.muted }
                                                            Rectangle { width: 8; height: 3; radius: 1.5; color: modelData.muted }
                                                            Rectangle { width: 10; height: 3; radius: 1.5; color: modelData.muted }
                                                        }
                                                    }

                                                    Item {
                                                        Layout.fillWidth: true
                                                        Layout.fillHeight: true
                                                        RowLayout {
                                                            anchors.centerIn: parent
                                                            spacing: 5
                                                            Rectangle { width: 16; height: 16; radius: 4; color: modelData.accent }
                                                            Rectangle { width: 16; height: 16; radius: 4; color: modelData.muted; opacity: 0.45 }
                                                        }
                                                    }
                                                }

                                                MouseArea {
                                                    anchors.fill: parent
                                                    cursorShape: Qt.PointingHandCursor
                                                    onClicked: theme.set_preset(modelData.id)
                                                }
                                            }

                                            Text {
                                                text: modelData.label
                                                font.pixelSize: 12
                                                font.bold: theme.preset === modelData.id
                                                color: theme.preset === modelData.id ? win.cOnSurface : win.cMuted
                                                Layout.alignment: Qt.AlignHCenter
                                                elide: Text.ElideRight
                                            }
                                        }
                                    }
                                }

                                // Tek Accent Color bari (Dark veya Light seciliyken gorunur)
                                RowLayout {
                                    visible: theme.preset === "dark" || theme.preset === "light"
                                    Layout.fillWidth: true
                                    spacing: 12

                                    Text {
                                        text: "Accent"
                                        font.pixelSize: 13
                                        color: win.cOnSurface
                                        Layout.preferredWidth: 58
                                    }

                                    Rectangle {
                                        width: 22; height: 22; radius: 6
                                        color: win._liveAccent
                                        border.width: 1
                                        border.color: Qt.rgba(0.5, 0.5, 0.5, 0.45)
                                    }

                                    Rectangle {
                                        id: accentBar
                                        Layout.fillWidth: true
                                        height: 18
                                        radius: 6
                                        border.width: 1
                                        border.color: Qt.rgba(0.5, 0.5, 0.5, 0.35)
                                        property real posT: {
                                            win._themeRev
                                            const c = Qt.color(theme.accent_color())
                                            return c.hslHue < 0 ? 0.5 : c.hslHue
                                        }
                                        property bool dragging: false

                                        gradient: Gradient {
                                            orientation: Gradient.Horizontal
                                            GradientStop { position: 0.00; color: "#ff453a" }
                                            GradientStop { position: 0.17; color: "#ffd60a" }
                                            GradientStop { position: 0.33; color: "#30d158" }
                                            GradientStop { position: 0.50; color: "#64d2ff" }
                                            GradientStop { position: 0.67; color: "#0a84ff" }
                                            GradientStop { position: 0.83; color: "#bf5af2" }
                                            GradientStop { position: 1.00; color: "#ff375f" }
                                        }

                                        function applyAt(mx) {
                                            const t = Math.max(0, Math.min(1, mx / Math.max(1, accentBar.width)))
                                            posT = t
                                            const c = Qt.hsla(t, 0.80, theme.preset === "light" ? 0.48 : 0.68, 1.0)
                                            const hex = "#" +
                                                Math.round(c.r * 255).toString(16).padStart(2, "0") +
                                                Math.round(c.g * 255).toString(16).padStart(2, "0") +
                                                Math.round(c.b * 255).toString(16).padStart(2, "0")
                                            win._liveAccent = hex
                                            theme.set_accent_color(hex)
                                            win._themeTick++
                                        }

                                        Rectangle {
                                            width: 8
                                            height: parent.height + 6
                                            y: -3
                                            radius: 4
                                            color: "#ffffff"
                                            border.width: 2
                                            border.color: "#111111"
                                            x: Math.max(0, Math.min(accentBar.width - width, accentBar.posT * accentBar.width - width / 2))
                                        }

                                        MouseArea {
                                            anchors.fill: parent
                                            cursorShape: Qt.PointingHandCursor
                                            preventStealing: true
                                            onPressed: (m) => { accentBar.dragging = true; accentBar.applyAt(m.x) }
                                            onPositionChanged: (m) => { if (accentBar.dragging) accentBar.applyAt(m.x) }
                                            onReleased: accentBar.dragging = false
                                            onCanceled: accentBar.dragging = false
                                        }
                                    }
                                }

                                // Transparency toggle (Caelestia tarzi)
                                RowLayout {
                                    Layout.fillWidth: true
                                    Layout.topMargin: 2
                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 1
                                        Text {
                                            text: "Transparency"
                                            font.pixelSize: 13
                                            color: win.cOnSurface
                                        }
                                        Text {
                                            text: "Base " + win._baseAlpha.toFixed(2) + ", layers " + win._layerAlpha.toFixed(2)
                                            font.pixelSize: 11
                                            color: win.cMuted
                                        }
                                    }
                                    Rectangle {
                                        width: 44; height: 24; radius: 12
                                        color: theme.transparency ? theme.col("primary", "#7fb5e6") : Qt.rgba(0.5, 0.5, 0.5, 0.30)
                                        Behavior on color { ColorAnimation { duration: 150 } }
                                        Rectangle {
                                            width: 18; height: 18; radius: 9
                                            color: "#ffffff"
                                            y: 3
                                            x: theme.transparency ? 23 : 3
                                            Behavior on x { NumberAnimation { duration: 150 } }
                                        }
                                        MouseArea {
                                            anchors.fill: parent
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: theme.set_transparency(!theme.transparency)
                                        }
                                    }
                                }

                                // Base & Layers Opacity Sliders (Lyra temasiyla birebir uyumlu)
                                ColumnLayout {
                                    visible: theme.transparency
                                    Layout.fillWidth: true
                                    spacing: 10
                                    Layout.topMargin: 4

                                    Repeater {
                                        model: [
                                            { label: "Base opacity",   isBase: true,  minV: 0.40 },
                                            { label: "Layers opacity", isBase: false, minV: 0.30 }
                                        ]
                                        delegate: RowLayout {
                                            Layout.fillWidth: true
                                            spacing: 12
                                            readonly property bool isBase: modelData.isBase
                                            readonly property real minV: modelData.minV
                                            readonly property real curV: isBase ? win._baseAlpha : win._layerAlpha
                                            readonly property real norm: Math.max(0, Math.min(1, (curV - minV) / (1.0 - minV)))

                                            Text {
                                                text: modelData.label
                                                font.pixelSize: 12
                                                color: win.cMuted
                                                Layout.preferredWidth: 88
                                            }

                                            // Ozel Lyra stili ince slider
                                            Item {
                                                id: opTrack
                                                Layout.fillWidth: true
                                                height: 22

                                                // Arka plan izi
                                                Rectangle {
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    width: parent.width
                                                    height: 6
                                                    radius: 3
                                                    color: win.cPrimary
                                                    opacity: 0.18
                                                }

                                                // Dolu kisim
                                                Rectangle {
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    width: parent.width * norm
                                                    height: 6
                                                    radius: 3
                                                    color: win.cPrimary
                                                }

                                                // Dikey modern tutamac (Zoom slider ile uyumlu)
                                                Rectangle {
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    x: Math.max(0, Math.min(parent.width - width, parent.width * norm - width / 2))
                                                    width: 4
                                                    height: 16
                                                    radius: 2
                                                    color: win.cOnSurface
                                                }

                                                function applyAt(mx) {
                                                    const t = Math.max(0, Math.min(1, mx / Math.max(1, opTrack.width)))
                                                    const v = minV + t * (1.0 - minV)
                                                    if (isBase) win._baseAlpha = v
                                                    else win._layerAlpha = v
                                                    win._themeTick++
                                                }

                                                MouseArea {
                                                    anchors.fill: parent
                                                    cursorShape: Qt.PointingHandCursor
                                                    preventStealing: true
                                                    onPressed: (m) => opTrack.applyAt(m.x)
                                                    onPositionChanged: (m) => { if (pressed) opTrack.applyAt(m.x) }
                                                }
                                            }

                                            Text {
                                                text: Math.round(curV * 100) + "%"
                                                font.pixelSize: 12
                                                color: win.cOnSurface
                                                Layout.preferredWidth: 36
                                                horizontalAlignment: Text.AlignRight
                                            }
                                        }
                                    }
                                }
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            implicitHeight: scCardCol.implicitHeight + 32
                            radius: 12
                            color: Qt.rgba(1, 1, 1, 0.04)
                            border.color: Qt.rgba(1, 1, 1, 0.08)

                            ColumnLayout {
                                id: scCardCol
                                anchors.fill: parent
                                anchors.margins: 16
                                spacing: 6

                                Text {
                                    text: "Keyboard shortcuts"
                                    font.pixelSize: 15
                                    font.bold: true
                                    color: win.cOnSurface
                                }
                                Text { text: "Space — Play / Pause"; font.pixelSize: 13; color: win.cMuted }
                                Text { text: "Left / Right — Seek -5s / +5s"; font.pixelSize: 13; color: win.cMuted }
                                Text { text: "Up / Down — Volume +5% / -5%"; font.pixelSize: 13; color: win.cMuted }
                                Text { text: "Ctrl + / Ctrl - / Ctrl 0 — Zoom"; font.pixelSize: 13; color: win.cMuted }
                            }
                        }

                        // About
                        ColumnLayout {
                            Layout.fillWidth: true
                            Layout.topMargin: 8
                            spacing: 8

                            Text {
                                text: "About"
                                font.pixelSize: 13
                                font.bold: true
                                color: win.cMuted
                                Layout.leftMargin: 4
                            }

                            Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: aboutCol.implicitHeight
                                radius: 14
                                color: Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.04)
                                border.color: Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.08)
                                clip: true

                                ColumnLayout {
                                    id: aboutCol
                                    width: parent.width
                                    spacing: 0

                                    // Satir 1: Version
                                    RowLayout {
                                        Layout.fillWidth: true
                                        Layout.preferredHeight: 50
                                        Layout.leftMargin: 16
                                        Layout.rightMargin: 16
                                        spacing: 12

                                        Text {
                                            text: "Lyra version"
                                            font.pixelSize: 13
                                            color: win.cOnSurface
                                            Layout.fillWidth: true
                                        }

                                        Text {
                                            text: "1.0.1"
                                            font.pixelSize: 13
                                            color: win.cMuted
                                        }
                                    }

                                    // Ince ayirici cizgi
                                    Rectangle {
                                        Layout.fillWidth: true
                                        height: 1
                                        color: Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.07)
                                    }

                                    // Satir 2: Developer & GitHub (tiklanabilir)
                                    Rectangle {
                                        Layout.fillWidth: true
                                        Layout.preferredHeight: 56
                                        color: aboutMa.containsMouse ? Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.05) : "transparent"

                                        RowLayout {
                                            anchors.fill: parent
                                            anchors.leftMargin: 16
                                            anchors.rightMargin: 16
                                            spacing: 12

                                            ColumnLayout {
                                                Layout.fillWidth: true
                                                spacing: 2
                                                Text {
                                                    text: "Stralergia"
                                                    font.pixelSize: 13
                                                    color: win.cOnSurface
                                                }
                                                Text {
                                                    text: "Source code & releases on GitHub"
                                                    font.pixelSize: 11
                                                    color: win.cMuted
                                                }
                                            }

                                            Text {
                                                text: "↗"
                                                font.pixelSize: 15
                                                color: win.cMuted
                                            }
                                        }

                                        MouseArea {
                                            id: aboutMa
                                            anchors.fill: parent
                                            hoverEnabled: true
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: Qt.openUrlExternally("https://github.com/")
                                        }
                                    }
                                }
                            }
                        }

                        Item { Layout.fillHeight: true }
                    }
                    }

                    // LİSTE GÖRÜNÜMÜ (Beğenilenler, Playlist, Arama)
                    GridView {
                        id: trackGrid
                        visible: !win.showHomeSections && !win.showSettings && !win.showPlaylists
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        boundsBehavior: Flickable.StopAtBounds
                        model: music.tracks
                        property int cols: width >= 720 ? 3 : (width >= 440 ? 2 : 1)
                        cellWidth: Math.floor(width / cols)
                        cellHeight: 74
                        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AlwaysOff }

                        delegate: Item {
                            required property var modelData
                            required property int index
                            width: trackGrid.cellWidth
                            height: trackGrid.cellHeight

                            Rectangle {
                                anchors.fill: parent
                                anchors.margins: 4
                                radius: 14
                                color: tma.containsMouse ? win.cSurfaceHigh : win.cSurface
                                Behavior on color { ColorAnimation { duration: 120 } }

                                RowLayout {
                                    anchors.fill: parent
                                    anchors.margins: 8
                                    spacing: 10

                                    Rectangle {
                                        Layout.preferredWidth: 48
                                        Layout.preferredHeight: 48
                                        radius: 10
                                        color: win.cPrimaryCont
                                        clip: true
                                        Image {
                                            anchors.fill: parent
                                            source: modelData.thumb
                                            fillMode: Image.PreserveAspectCrop
                                            asynchronous: true
                                        }
                                    }

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 2
                                        Text {
                                            text: modelData.title
                                            font.pixelSize: 13
                                            font.weight: Font.DemiBold
                                            color: win.cOnSurface
                                            elide: Text.ElideRight
                                            Layout.fillWidth: true
                                        }
                                        Text {
                                            text: modelData.artist
                                            font.pixelSize: 11
                                            color: win.cMuted
                                            elide: Text.ElideRight
                                            Layout.fillWidth: true
                                        }
                                    }
                                }

                                MouseArea {
                                    id: tma
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: music.play_index(index)
                                }
                            }
                        }
                        }
                }

            }

            // SAĞ PANEL: Now Playing + Up Next
            Rectangle {
                visible: win.showQueue
                Layout.preferredWidth: 250
                Layout.fillHeight: true
                radius: 20
                color: win.cSurface
                clip: true

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 16
                    spacing: 10

                    Text {
                        text: "Now Playing"
                        font.pixelSize: 15
                        font.bold: true
                        color: win.cOnSurface
                    }

                    Rectangle {
                        visible: music.currentTrack.thumb !== ""
                        Layout.fillWidth: true
                        Layout.preferredHeight: 160
                        radius: 14
                        color: win.cPrimaryCont
                        clip: true
                        Image {
                            anchors.fill: parent
                            source: music.currentTrack.thumb
                            fillMode: Image.PreserveAspectCrop
                        }
                    }

                    Text {
                        text: music.currentTrack.title
                        font.pixelSize: 13
                        font.weight: Font.DemiBold
                        color: win.cPrimary
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }
                    Text {
                        text: music.currentTrack.artist
                        font.pixelSize: 11
                        color: win.cMuted
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 1
                        color: win.cSurfaceHigh
                    }

                    Text {
                        text: win.showLyrics ? "Lyrics" : "Up Next"
                        font.pixelSize: 13
                        font.bold: true
                        color: win.cOnSurface
                    }

                    Item {
                        id: lyricsContainer
                        visible: win.showLyrics
                        Layout.fillWidth: true
                        Layout.fillHeight: true

                        readonly property bool hasSynced: (typeof music !== "undefined" && music.lyricsLines && music.lyricsLines.length > 0)
                        property int activeIdx: {
                            if (!hasSynced) return -1
                            var pos = music.position
                            var arr = music.lyricsLines
                            var idx = -1
                            for (var i = 0; i < arr.length; i++) {
                                if (pos >= arr[i].time) idx = i
                                else break
                            }
                            return idx
                        }

                        onActiveIdxChanged: {
                            if (hasSynced && activeIdx >= 0) {
                                syncedList.positionViewAtIndex(activeIdx, ListView.Center)
                            }
                        }

                        ListView {
                            id: syncedList
                            anchors.fill: parent
                            visible: lyricsContainer.hasSynced
                            clip: true
                            spacing: 10
                            model: lyricsContainer.hasSynced ? music.lyricsLines : []
                            highlightMoveDuration: 250
                            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AlwaysOff }

                            delegate: Rectangle {
                                required property int index
                                required property var modelData
                                width: syncedList.width - 10
                                height: lyricLineText.implicitHeight + 10
                                radius: 8
                                readonly property bool isActive: index === lyricsContainer.activeIdx
                                color: isActive ? Qt.rgba(win.cPrimary.r, win.cPrimary.g, win.cPrimary.b, 0.16)
                                                : (lyricMouse.containsMouse ? Qt.rgba(win.cSurfaceHigh.r, win.cSurfaceHigh.g, win.cSurfaceHigh.b, 0.55) : "transparent")
                                scale: isActive ? 1.02 : 1.0
                                transformOrigin: Item.Left

                                Behavior on color { ColorAnimation { duration: 180 } }
                                Behavior on scale { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }

                                Text {
                                    id: lyricLineText
                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    anchors.verticalCenter: parent.verticalCenter
                                    anchors.leftMargin: 8
                                    anchors.rightMargin: 8
                                    text: modelData.text
                                    wrapMode: Text.WordWrap
                                    color: parent.isActive ? win.cPrimary : win.cOnSurface
                                    opacity: parent.isActive ? 1.0 : (index < lyricsContainer.activeIdx ? 0.52 : 0.70)
                                    font.pixelSize: parent.isActive ? 15 : 13
                                    font.bold: parent.isActive
                                    lineHeight: 1.35

                                    Behavior on opacity { NumberAnimation { duration: 180 } }
                                    Behavior on font.pixelSize { NumberAnimation { duration: 150 } }
                                }

                                MouseArea {
                                    id: lyricMouse
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        var d = modelData;
                                        if (!d) return;
                                        var sec = null;
                                        if (d.time !== undefined && d.time !== null) sec = Number(d.time);
                                        else if (d.start !== undefined && d.start !== null) sec = Number(d.start);
                                        else if (d.seconds !== undefined && d.seconds !== null) sec = Number(d.seconds);
                                        else if (d.ms !== undefined && d.ms !== null) sec = Number(d.ms) / 1000.0;
                                        if (sec !== null && !isNaN(sec) && typeof music !== "undefined" && music.seek_seconds) {
                                            music.seek_seconds(sec);
                                        }
                                    }
                                }
                            }
                        }

                        Flickable {
                            id: lyricsScroll
                            anchors.fill: parent
                            visible: !lyricsContainer.hasSynced
                            clip: true
                            contentHeight: lyricsText.implicitHeight + 16
                            boundsBehavior: Flickable.StopAtBounds
                            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AlwaysOff }

                            Text {
                                id: lyricsText
                                width: lyricsScroll.width - 8
                                text: (typeof music !== "undefined" && music.lyrics) ? music.lyrics : "No lyrics loaded."
                                color: win.cOnSurface
                                font.pixelSize: 13
                                lineHeight: 1.45
                                wrapMode: Text.WordWrap
                            }
                        }
                    }

                    ListView {
                        id: qList
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        spacing: 4
                        boundsBehavior: Flickable.StopAtBounds
visible: !win.showLyrics
                        model: music.queue
                        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AlwaysOff }

                        delegate: Rectangle {
                            required property var modelData
                            required property int index
                            width: qList.width
                            height: 46
                            radius: 10
                            color: index === music.queueIndex ? win.cPrimaryCont : (qma.containsMouse ? win.cSurfaceHigh : "transparent")

                            RowLayout {
                                anchors.fill: parent
                                anchors.margins: 6
                                spacing: 8
                                Rectangle {
                                    Layout.preferredWidth: 34
                                    Layout.preferredHeight: 34
                                    radius: 7
                                    color: win.cSurfaceHigh
                                    clip: true
                                    Image {
                                        anchors.fill: parent
                                        source: modelData.thumb
                                        fillMode: Image.PreserveAspectCrop
                                        asynchronous: true
                                    }
                                }
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 1
                                    Text {
                                        text: modelData.title
                                        font.pixelSize: 11
                                        font.weight: index === music.queueIndex ? Font.Bold : Font.Normal
                                        color: index === music.queueIndex ? win.cOnPrimaryCont : win.cOnSurface
                                        elide: Text.ElideRight
                                        Layout.fillWidth: true
                                    }
                                    Text {
                                        text: modelData.artist
                                        font.pixelSize: 10
                                        color: win.cMuted
                                        elide: Text.ElideRight
                                        Layout.fillWidth: true
                                    }
                                }
                            }

                            MouseArea {
                                id: qma
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: music.play_queue_index(index)
                            }
                        }
                    }
                }
            }
        }

        // ALT OYNATICI BARI (nest stili dalgalı ilerleme çubuğu ile)
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 84
            radius: 20
            color: win.cSurface

            ColumnLayout {
                anchors.fill: parent
                anchors.leftMargin: 16
                anchors.rightMargin: 16
                anchors.topMargin: 8
                anchors.bottomMargin: 8
                spacing: 4

                // Üst: Süre + Dalgalı Bar (nest stili) + Toplam Süre
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10

                    Text {
                        text: win.fmtTime(music.position)
                        font.pixelSize: 11
                        color: win.cMuted
                        Layout.preferredWidth: 34
                    }

                    Item {
                        id: waveBar
                        Layout.fillWidth: true
                        Layout.preferredHeight: 16
                        property real progress: music.duration > 0 ? Math.min(1, music.position / music.duration) : 0

                        Canvas {
                            layer.enabled: true
                            layer.smooth: true
                            layer.textureSize: Qt.size(Math.max(1, Math.round(width * 3)), Math.max(1, Math.round(height * 3)))
                            id: waveCanvas
                            anchors.fill: parent
                            property real p: waveBar.progress
                            property color colActive: win.cPrimary
                            property color colTrack: win.cSurfaceHigh
                            onPChanged: requestPaint()
                            onColActiveChanged: requestPaint()
                            onColTrackChanged: requestPaint()
                            onWidthChanged: requestPaint()

                            onPaint: {
                                var ctx = getContext("2d")
                                ctx.clearRect(0, 0, width, height)
                                var mid = height / 2
                                var splitX = width * p

                                var gap = 6
                                var handleX = Math.max(4, Math.min(width - 4, splitX))
                                var waveEnd = handleX - gap
                                var trackStart = handleX + gap

                                // Kalan kısım (sağda boşluklu düz çizgi)
                                if (trackStart < width - 2) {
                                    ctx.strokeStyle = colTrack
                                    ctx.lineWidth = 3.5
                                    ctx.lineCap = "round"
                                    ctx.beginPath()
                                    ctx.moveTo(trackStart, mid)
                                    ctx.lineTo(width - 2, mid)
                                    ctx.stroke()

                                    // En sağdaki küçük bitiş noktası (Nest tarzı)
                                    ctx.fillStyle = colActive
                                    ctx.beginPath()
                                    ctx.arc(width - 2, mid, 1.8, 0, Math.PI * 2)
                                    ctx.fill()
                                }

                                // Çalınan kısım (solda boşluklu smooth dalga)
                                if (waveEnd > 2) {
                                    ctx.strokeStyle = colActive
                                    ctx.lineWidth = 3.5
                                    ctx.lineCap = "round"
                                    ctx.lineJoin = "round"
                                    ctx.beginPath()
                                    for (var x = 2; x <= waveEnd; x += 1.5) {
                                        var y = mid + Math.sin(x * 0.24) * 3.2
                                        if (x === 2) ctx.moveTo(x, y)
                                        else ctx.lineTo(x, y)
                                    }
                                    ctx.stroke()
                                }

                                // Ortadaki yumuşak kenarlı pill (handle - garanti yuvarlak uçlu)
                                var pw = 4.4
                                var ph = 16.0
                                var r = pw / 2
                                ctx.fillStyle = colActive
                                ctx.beginPath()
                                ctx.arc(handleX, mid - ph / 2 + r, r, Math.PI, 0, false)
                                ctx.lineTo(handleX + r, mid + ph / 2 - r)
                                ctx.arc(handleX, mid + ph / 2 - r, r, 0, Math.PI, false)
                                ctx.closePath()
                                ctx.fill()
                            }
                        }

                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: (mouse) => music.seek_ratio(mouse.x / waveBar.width)
                        }
                    }

                    Text {
                        text: win.fmtTime(music.duration)
                        font.pixelSize: 11
                        color: win.cMuted
                        Layout.preferredWidth: 34
                        horizontalAlignment: Text.AlignRight
                    }
                }

                // Alt: Kapak + Şarkı Bilgisi + Kontroller + Ses
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12

                    Rectangle {
                        Layout.preferredWidth: 42
                        Layout.preferredHeight: 42
                        radius: 10
                        color: win.cPrimaryCont
                        clip: true
                        Image {
                            anchors.fill: parent
                            source: music.currentTrack.thumb
                            fillMode: Image.PreserveAspectCrop
                        }
                    }

                    ColumnLayout {
                        spacing: 1
                        Layout.fillWidth: true
                        Layout.maximumWidth: 260
                        Text {
                            text: music.currentTrack.title
                            font.pixelSize: 13
                            font.weight: Font.DemiBold
                            color: win.cOnSurface
                            elide: Text.ElideRight
                            Layout.fillWidth: true
                        }
                        Text {
                            text: music.currentTrack.artist
                            font.pixelSize: 11
                            color: win.cMuted
                            elide: Text.ElideRight
                            Layout.fillWidth: true
                        }
                    }

                    Text {
                        id: heartBtn
                        text: music.currentTrack.liked ? "♥" : "♡"
                        font.pixelSize: 19
                        color: music.currentTrack.liked ? win.cPrimary : win.cMuted
                        transformOrigin: Item.Center
                        scale: 1.0

                        SequentialAnimation {
                            id: heartPulse
                            NumberAnimation { target: heartBtn; property: "scale"; to: 1.32; duration: 110; easing.type: Easing.OutCubic }
                            NumberAnimation { target: heartBtn; property: "scale"; to: 1.0; duration: 160; easing.type: Easing.OutBack }
                        }

                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                music.toggle_like()
                                heartPulse.restart()
                            }
                        }
                    }

                    Item { Layout.fillWidth: true }

                    RowLayout {
                        spacing: 18
                        // PREV (Vektör)
                        Item {
                            Layout.preferredWidth: 22
                            Layout.preferredHeight: 22
                            Canvas {
                                layer.enabled: true
                                layer.smooth: true
                                layer.textureSize: Qt.size(Math.max(1, Math.round(width * 3)), Math.max(1, Math.round(height * 3)))
                                anchors.fill: parent
                                property color c: win.cOnSurface
                                onCChanged: requestPaint()
                                onPaint: {
                                    var ctx = getContext("2d"); ctx.clearRect(0, 0, width, height)
                                    ctx.fillStyle = c
                                    ctx.fillRect(3, 4, 2.5, 14)
                                    ctx.beginPath()
                                    ctx.moveTo(18, 4); ctx.lineTo(7, 11); ctx.lineTo(18, 18); ctx.closePath(); ctx.fill()
                                }
                            }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: music.prev_track() }
                        }
                        // PLAY / PAUSE (Vektör)
                        Rectangle {
                            Layout.preferredWidth: 40
                            Layout.preferredHeight: 40
                            radius: 20
                            color: win.cPrimary
                            Canvas {
                                layer.enabled: true
                                layer.smooth: true
                                layer.textureSize: Qt.size(Math.max(1, Math.round(width * 3)), Math.max(1, Math.round(height * 3)))
                                anchors.centerIn: parent
                                width: 16; height: 16
                                property bool playing: music.isPlaying
                                property color c: win.cOnPrimary
                                onPlayingChanged: requestPaint()
                                onCChanged: requestPaint()
                                onPaint: {
                                    var ctx = getContext("2d"); ctx.clearRect(0, 0, width, height)
                                    ctx.fillStyle = c
                                    if (playing) {
                                        ctx.fillRect(2, 1.5, 4, 13)
                                        ctx.fillRect(10, 1.5, 4, 13)
                                    } else {
                                        ctx.beginPath()
                                        ctx.moveTo(3, 1); ctx.lineTo(15, 8); ctx.lineTo(3, 15); ctx.closePath(); ctx.fill()
                                    }
                                }
                            }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: music.toggle_play() }
                        }
                        // NEXT (Vektör)
                        Item {
                            Layout.preferredWidth: 22
                            Layout.preferredHeight: 22
                            Canvas {
                                layer.enabled: true
                                layer.smooth: true
                                layer.textureSize: Qt.size(Math.max(1, Math.round(width * 3)), Math.max(1, Math.round(height * 3)))
                                anchors.fill: parent
                                property color c: win.cOnSurface
                                onCChanged: requestPaint()
                                onPaint: {
                                    var ctx = getContext("2d"); ctx.clearRect(0, 0, width, height)
                                    ctx.fillStyle = c
                                    ctx.beginPath()
                                    ctx.moveTo(4, 4); ctx.lineTo(15, 11); ctx.lineTo(4, 18); ctx.closePath(); ctx.fill()
                                    ctx.fillRect(16.5, 4, 2.5, 14)
                                }
                            }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: music.next_track() }
                        }
                    }

                    Item { Layout.fillWidth: true }

                    RowLayout {
                        spacing: 10
                        // VOLUME (Vektör)
                        Item {
                            Layout.preferredWidth: 18
                            Layout.preferredHeight: 18
                            Canvas {
                                layer.enabled: true
                                layer.smooth: true
                                layer.textureSize: Qt.size(Math.max(1, Math.round(width * 3)), Math.max(1, Math.round(height * 3)))
                                anchors.fill: parent
                                property color c: win.cMuted
                                onCChanged: requestPaint()
                                onPaint: {
                                    var ctx = getContext("2d"); ctx.clearRect(0, 0, width, height)
                                    ctx.fillStyle = c; ctx.strokeStyle = c; ctx.lineWidth = 1.6; ctx.lineCap = "round"
                                    ctx.beginPath()
                                    ctx.moveTo(2, 6); ctx.lineTo(5.5, 6); ctx.lineTo(10, 2.5)
                                    ctx.lineTo(10, 15.5); ctx.lineTo(5.5, 12); ctx.lineTo(2, 12); ctx.closePath(); ctx.fill()
                                    ctx.beginPath(); ctx.arc(10.5, 9, 3.2, -0.8, 0.8); ctx.stroke()
                                    ctx.beginPath(); ctx.arc(10.5, 9, 5.8, -0.7, 0.7); ctx.stroke()
                                }
                            }
                        }
                        Slider {
                            id: volSlider
                            from: 0
                            to: 100
                            value: music.volume
                            Layout.preferredWidth: 96
                            Layout.preferredHeight: 20
                            onMoved: music.set_volume(Math.round(value))

                            background: Rectangle {
                                x: volSlider.leftPadding
                                y: volSlider.topPadding + volSlider.availableHeight / 2 - height / 2
                                width: volSlider.availableWidth
                                height: 3
                                radius: 2
                                color: win.cSurfaceHigh
                                Rectangle {
                                    width: volSlider.visualPosition * parent.width
                                    height: parent.height
                                    radius: 2
                                    color: win.cPrimary
                                }
                            }
                            handle: Rectangle {
                                x: volSlider.leftPadding + volSlider.visualPosition * (volSlider.availableWidth - width)
                                y: volSlider.topPadding + volSlider.availableHeight / 2 - height / 2
                                width: 12
                                height: 12
                                radius: 6
                                color: win.cPrimary
                            }
                        }
                        // REPEAT (Vektör - çift yönlü dönen ok)
                        Item {
                            Layout.preferredWidth: 20
                            Layout.preferredHeight: 20
                            Canvas {
                                layer.enabled: true
                                layer.smooth: true
                                layer.textureSize: Qt.size(Math.max(1, Math.round(width * 3)), Math.max(1, Math.round(height * 3)))
                                anchors.fill: parent
                                property color c: music.repeat ? win.cPrimary : win.cMuted
                                onCChanged: requestPaint()
                                onPaint: {
                                    var ctx = getContext("2d"); ctx.clearRect(0, 0, width, height)
                                    ctx.strokeStyle = c; ctx.fillStyle = c; ctx.lineWidth = 1.7; ctx.lineCap = "round"; ctx.lineJoin = "round"
                                    // Üst ok
                                    ctx.beginPath()
                                    ctx.moveTo(4, 9); ctx.lineTo(4, 6.5); ctx.lineTo(15, 6.5)
                                    ctx.stroke()
                                    ctx.beginPath()
                                    ctx.moveTo(13, 4); ctx.lineTo(16, 6.5); ctx.lineTo(13, 9)
                                    ctx.stroke()
                                    // Alt ok
                                    ctx.beginPath()
                                    ctx.moveTo(16, 11); ctx.lineTo(16, 13.5); ctx.lineTo(5, 13.5)
                                    ctx.stroke()
                                    ctx.beginPath()
                                    ctx.moveTo(7, 11); ctx.lineTo(4, 13.5); ctx.lineTo(7, 16)
                                    ctx.stroke()
                                }
                            }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: music.toggle_repeat() }
                        }
                        // SHUFFLE (Vektör - çapraz oklar)
                        Item {
                            Layout.preferredWidth: 20
                            Layout.preferredHeight: 20
                            Canvas {
                                layer.enabled: true
                                layer.smooth: true
                                layer.textureSize: Qt.size(Math.max(1, Math.round(width * 3)), Math.max(1, Math.round(height * 3)))
                                anchors.fill: parent
                                property color c: music.shuffle ? win.cPrimary : win.cMuted
                                onCChanged: requestPaint()
                                onPaint: {
                                    var ctx = getContext("2d"); ctx.clearRect(0, 0, width, height)
                                    ctx.strokeStyle = c; ctx.lineWidth = 1.7; ctx.lineCap = "round"; ctx.lineJoin = "round"
                                    // Sol üstten sağ alta
                                    ctx.beginPath()
                                    ctx.moveTo(3, 6); ctx.lineTo(7, 6); ctx.lineTo(13, 14); ctx.lineTo(16.5, 14)
                                    ctx.stroke()
                                    ctx.beginPath()
                                    ctx.moveTo(14.5, 11.5); ctx.lineTo(17, 14); ctx.lineTo(14.5, 16.5)
                                    ctx.stroke()
                                    // Sol alttan sağ üste
                                    ctx.beginPath()
                                    ctx.moveTo(3, 14); ctx.lineTo(7, 14); ctx.lineTo(13, 6); ctx.lineTo(16.5, 6)
                                    ctx.stroke()
                                    ctx.beginPath()
                                    ctx.moveTo(14.5, 3.5); ctx.lineTo(17, 6); ctx.lineTo(14.5, 8.5)
                                    ctx.stroke()
                                }
                            }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: music.toggle_shuffle() }
                        }
                        // --- Spotify Tarzi Lyrics (Mikrofon) Ikona ---
                        Rectangle {
                            width: 30; height: 30; radius: 15
                            color: lyricMa.containsMouse ? win.cSurfaceHigh : "transparent"

                            Canvas {
                                layer.enabled: true
                                layer.smooth: true
                                layer.textureSize: Qt.size(Math.max(1, Math.round(width * 3)), Math.max(1, Math.round(height * 3)))
                                id: lyricBtnCanvas
                                anchors.centerIn: parent
                                width: 16; height: 16
                                property color c: win.showLyrics ? win.cPrimary : win.cMuted
                                onCChanged: requestPaint()
                                onPaint: {
                                    var ctx = getContext("2d")
                                    ctx.clearRect(0, 0, width, height)
                                    ctx.strokeStyle = c
                                    ctx.fillStyle = c
                                    ctx.lineWidth = 1.6
                                    ctx.lineCap = "round"
                                    ctx.lineJoin = "round"
                                    // Mikrofon kapsulu
                                    ctx.beginPath()
                                    ctx.roundedRect(5.5, 1.5, 5, 8.2, 2.5, 2.5)
                                    ctx.stroke()
                                    // Alt yay
                                    ctx.beginPath()
                                    ctx.arc(8, 7.5, 4.6, 0.1 * Math.PI, 0.9 * Math.PI, false)
                                    ctx.stroke()
                                    // Ayak
                                    ctx.beginPath()
                                    ctx.moveTo(8, 12.1)
                                    ctx.lineTo(8, 14.5)
                                    ctx.moveTo(5.5, 14.5)
                                    ctx.lineTo(10.5, 14.5)
                                    ctx.stroke()
                                }
                            }

                            MouseArea {
                                id: lyricMa
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    win.showLyrics = !win.showLyrics
                                    if (win.showLyrics && typeof music !== "undefined" && music.load_lyrics) {
                                        music.load_lyrics("")
                                    }
                                }
                            }
                        }

                        // QUEUE / MENU (Vektör - 3 çizgi + nota)
                        Item {
                            Layout.preferredWidth: 20
                            Layout.preferredHeight: 20
                            Canvas {
                                layer.enabled: true
                                layer.smooth: true
                                layer.textureSize: Qt.size(Math.max(1, Math.round(width * 3)), Math.max(1, Math.round(height * 3)))
                                anchors.fill: parent
                                property color c: win.showQueue ? win.cPrimary : win.cMuted
                                onCChanged: requestPaint()
                                onPaint: {
                                    var ctx = getContext("2d"); ctx.clearRect(0, 0, width, height)
                                    ctx.strokeStyle = c; ctx.fillStyle = c; ctx.lineWidth = 1.7; ctx.lineCap = "round"
                                    // 3 yatay çizgi
                                    ctx.beginPath(); ctx.moveTo(3, 6); ctx.lineTo(11.5, 6); ctx.stroke()
                                    ctx.beginPath(); ctx.moveTo(3, 10); ctx.lineTo(11.5, 10); ctx.stroke()
                                    ctx.beginPath(); ctx.moveTo(3, 14); ctx.lineTo(8.5, 14); ctx.stroke()
                                    // Sağdaki nota
                                    ctx.beginPath(); ctx.arc(13, 14, 2.1, 0, Math.PI * 2); ctx.fill()
                                    ctx.beginPath(); ctx.moveTo(14.8, 14); ctx.lineTo(14.8, 6); ctx.lineTo(18, 7.2); ctx.stroke()
                                }
                            }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: win.showQueue = !win.showQueue }
                        }
                    }
                }
            }
        }
    }
    }

    Popup {
        id: playlistDialog
        modal: true
        focus: true
        anchors.centerIn: Overlay.overlay
        width: 360
        padding: 18
        property string mode: "create"
        property string targetId: ""

        background: Rectangle {
            color: win.cSurfaceHigh
            radius: 14
            border.width: 1
            border.color: Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.14)
        }

        ColumnLayout {
            width: parent.width
            spacing: 12

            Text {
                text: playlistDialog.mode === "create" ? "New Playlist" : "Rename Playlist"
                color: win.cOnSurface
                font.pixelSize: 16
                font.bold: true
            }

            Rectangle {
                Layout.fillWidth: true
                height: 38
                radius: 8
                color: win.cSurface
                border.width: 1
                border.color: win.cPrimary

                TextInput {
                    id: playlistTitleInput
                    anchors.fill: parent
                    anchors.leftMargin: 10
                    anchors.rightMargin: 10
                    verticalAlignment: TextInput.AlignVCenter
                    color: win.cOnSurface
                    selectByMouse: true
                    onAccepted: playlistSaveBtn.clicked()
                }
            }

            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                Rectangle {
                    width: 82; height: 32; radius: 8
                    color: "transparent"
                    Text { anchors.centerIn: parent; text: "Cancel"; color: win.cMuted }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: playlistDialog.close() }
                }
                Rectangle {
                    id: playlistSaveBtn
                    width: 86; height: 32; radius: 8
                    color: win.cPrimary
                    Text { anchors.centerIn: parent; text: "Save"; color: win.cOnPrimary; font.bold: true }
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            var val = playlistTitleInput.text.trim();
                            if (!val) return;
                            if (playlistDialog.mode === "create") {
                                music.create_playlist(val, "");
                            } else {
                                music.rename_playlist(playlistDialog.targetId, val);
                            }
                            playlistDialog.close();
                        }
                    }
                }
            }
        }
    }

}
