import QtQuick
import QtQuick.Shapes
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Effects

ApplicationWindow {
    id: win

    property string updateStatus: "idle" // idle, checking, up_to_date, update_available, error
    property string latestVersion: ""
    property string releaseUrl: "https://github.com/stralergia/Lyra/releases"

    Connections {
        target: music
        function onUpdateCheckFinished(status, latestVer, url) {
            win.updateStatus = status
            win.latestVersion = latestVer
            if (url && url.length > 0) win.releaseUrl = url
        }
    }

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
    title: "Lyra"
    color: win.cBg

    property string activeTab: "Home"
    onActiveTabChanged: {
        trackFilterQuery = ""
        trackSortMode = "default"
    }
    property string trackFilterQuery: ""
    property string trackSortMode: "default" // "default" | "title" | "artist"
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
    property int _preMuteVolume: 70
    function isTextFocused() {
        const f = win.activeFocusItem
        return !!(f && (f instanceof TextInput || f instanceof TextEdit))
    }
    function toggleMute() {
        if (typeof music === "undefined" || !music) return
        const cur = Math.round(Number(music.volume || 0))
        if (cur > 0) {
            win._preMuteVolume = cur
            music.set_volume(0)
        } else {
            const restore = win._preMuteVolume > 0 ? win._preMuteVolume : 70
            music.set_volume(restore)
        }
    }

    Shortcut { sequence: "Ctrl++"; onActivated: win.stepZoom(1) }
    Shortcut { sequence: "Ctrl+="; onActivated: win.stepZoom(1) }
    Shortcut { sequence: "Ctrl+-"; onActivated: win.stepZoom(-1) }
    Shortcut { sequence: "Ctrl+0"; onActivated: win.setZoom(1.0) }
    Shortcut {
        sequence: "M"
        context: Qt.ApplicationShortcut
        onActivated: {
            if (win.isTextFocused()) return
            win.toggleMute()
        }
    }
    Shortcut {
        sequence: "Ctrl+Right"
        context: Qt.ApplicationShortcut
        onActivated: {
            if (win.isTextFocused()) return
            if (typeof music !== "undefined" && music && music.next_track) music.next_track()
        }
    }
    Shortcut {
        sequence: "Shift+N"
        context: Qt.ApplicationShortcut
        onActivated: {
            if (win.isTextFocused()) return
            if (typeof music !== "undefined" && music && music.next_track) music.next_track()
        }
    }
    Shortcut {
        sequence: "Ctrl+Left"
        context: Qt.ApplicationShortcut
        onActivated: {
            if (win.isTextFocused()) return
            if (typeof music !== "undefined" && music && music.prev_track) music.prev_track()
        }
    }
    Shortcut {
        sequence: "Shift+P"
        context: Qt.ApplicationShortcut
        onActivated: {
            if (win.isTextFocused()) return
            if (typeof music !== "undefined" && music && music.prev_track) music.prev_track()
        }
    }
    Shortcut {
        sequence: "L"
        context: Qt.ApplicationShortcut
        onActivated: {
            if (win.isTextFocused()) return
            if (typeof music !== "undefined" && music && music.toggle_like) music.toggle_like()
        }
    }
    Shortcut {
        sequence: "Ctrl+K"
        context: Qt.ApplicationShortcut
        onActivated: {
            searchInput.forceActiveFocus()
            searchInput.selectAll()
        }
    }
    Shortcut {
        sequence: "/"
        context: Qt.ApplicationShortcut
        onActivated: {
            if (win.isTextFocused()) return
            searchInput.forceActiveFocus()
            searchInput.selectAll()
        }
    }
    property bool showHomeSections: true
    property bool showSettings: false
    property string progressStyle: music.progressStyle // "wave" | "line" | "bars" (Equalizer)
    onVisibleChanged: music.set_window_visible(win.visible)
    property bool showPlaylists: false
    property bool showArtist: false
    property bool showAlbum: false
    property bool showLyrics: false

    function openTrackArtist(track) {
        if (!track) return
        const aid = String(track.artistId || "").trim()
        const aname = String(track.artist || "").trim()
        if (aid) {
            music.open_artist(aid, aname)
        } else if (aname) {
            music.open_artist_by_name(aname)
        }
    }

    function openTrackAlbum(track) {
        if (!track) return
        const alid = String(track.albumId || "").trim()
        const alname = String(track.album || "").trim()
        const aname = String(track.artist || "").trim()
        if (alid) {
            music.open_album(alid, alname)
        } else if (alname) {
            music.open_album_by_name(alname, aname)
        }
    }
    Connections {
        target: music
        function onNowPlayingChanged() {
            if (win.showLyrics) {
                music.load_lyrics("")
            }
        }
    }

    property var navHistory: [{ tab: "Home", home: true, playlists: false, settings: false, artist: false, album: false, type: "home", id: "", query: "", filter: "" }]
    property int navIndex: 0
    property bool _navLock: false

    function pushNav(tab, home, playlists, settings, artist, album, extra) {
        if (win._navLock) return
        const a = !!artist
        const al = !!album
        const ex = extra || {}
        const typ = ex.type || (home ? "home" : (playlists ? "playlists" : (settings ? "settings" : (a ? "artist" : (al ? "album" : (tab === "Liked Music" ? "liked" : (String(tab || "").indexOf("Search:") === 0 ? "search" : "playlist")))))))
        const eid = String(ex.id || "")
        const eq = String(ex.query || (typ === "search" ? String(tab || "").replace(/^Search:\s*/, "") : ""))
        const ef = String(ex.filter || "")
        var cur = win.navHistory[win.navIndex]
        if (cur && cur.tab === tab && cur.home === home && cur.playlists === playlists && cur.settings === settings
            && !!cur.artist === a && !!cur.album === al && (cur.type || "") === typ
            && (cur.id || "") === eid && (cur.query || "") === eq && (cur.filter || "") === ef) return
        var next = win.navHistory.slice(0, win.navIndex + 1)
        next.push({ tab: tab, home: home, playlists: playlists, settings: settings, artist: a, album: al, type: typ, id: eid, query: eq, filter: ef })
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
        win.showArtist = !!state.artist
        win.showAlbum = !!state.album
        const typ = state.type || ""
        if (typ === "search" || String(state.tab || "").indexOf("Search:") === 0) {
            const q = String(state.query || String(state.tab || "").replace(/^Search:\s*/, "")).trim()
            if (typeof searchInput !== "undefined") searchInput.text = q
            if (q) music.search_with_filter(q, state.filter || "all")
        } else if (typ === "liked" || state.tab === "Liked Music") {
            music.load_liked()
        } else if (typ === "playlist" && state.id) {
            music.open_playlist(state.id, state.tab)
        } else if (typ === "artist" && state.id) {
            music.open_artist(state.id, state.tab)
        } else if (typ === "album" && state.id) {
            music.open_album(state.id, state.tab)
        } else if (typ === "playlists") {
            music.load_playlists()
        } else if (typ === "home") {
            music.load_home()
        }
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

    component FastWheel: WheelHandler {
        target: null
        property var flickable: null
        acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
        onWheel: (event) => {
            const fl = flickable
                || (parent && parent.contentY !== undefined ? parent : null)
                || (parent && parent.parent && parent.parent.contentY !== undefined ? parent.parent : null)
            if (!fl || (event.modifiers & Qt.ControlModifier)) {
                event.accepted = false
                return
            }
            const hasPx = event.pixelDelta && (event.pixelDelta.x !== 0 || event.pixelDelta.y !== 0)
            const dx = hasPx ? event.pixelDelta.x : event.angleDelta.x
            const dyRaw = hasPx ? event.pixelDelta.y : event.angleDelta.y
            if (Math.abs(dx) > Math.abs(dyRaw) || dyRaw === 0) {
                event.accepted = false
                return
            }
            const dy = hasPx ? (dyRaw * 1.9) : (dyRaw * 0.95)
            const minY = fl.originY
            const maxY = Math.max(minY, minY + fl.contentHeight - fl.height)
            fl.contentY = Math.max(minY, Math.min(maxY, fl.contentY - dy))
            event.accepted = true
        }
    }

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
    // Trigger QML color bindings when theme.preset / theme.transparency changes
    
    Connections {
        target: theme
        function onThemeChanged() {
            win._themeTick++
            win._themeRev++
        }
    }
    
    // Trigger QML color bindings when theme.preset / theme.transparency changes
    readonly property color cPrimaryCont: (win._themeRev, theme.col("primaryContainer", "#335522"))
    readonly property color cOnPrimaryCont: (win._themeRev, theme.col("onPrimaryContainer", "#eeffd7"))


    Connections {
        target: music
        function onPlaylistOpened(pid, title) {
            win.showHomeSections = false
            win.showSettings = false
            win.showPlaylists = false
            win.showArtist = false
            win.showAlbum = false
            win.activeTab = title || "Playlist"
            win.pushNav(win.activeTab, false, false, false, false, false, { type: "playlist", id: pid || "" })
        }
        function onArtistOpened(name) {
            win.showHomeSections = false
            win.showSettings = false
            win.showPlaylists = false
            win.showAlbum = false
            win.showArtist = true
            win.activeTab = name || "Artist"
            const bid = (music.artistDetail && music.artistDetail.browseId) ? music.artistDetail.browseId : ""
            win.pushNav(win.activeTab, false, false, false, true, false, { type: "artist", id: bid })
        }
        function onAlbumOpened(title) {
            win.showHomeSections = false
            win.showSettings = false
            win.showPlaylists = false
            win.showArtist = false
            win.showAlbum = true
            win.activeTab = title || "Album"
            const bid = (music.albumDetail && music.albumDetail.browseId) ? music.albumDetail.browseId : ""
            win.pushNav(win.activeTab, false, false, false, false, true, { type: "album", id: bid })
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
        anchors.margins: 12
        spacing: 12

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 12

            // LEFT SIDEBAR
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

Image {
                                    anchors.fill: parent
                                    sourceSize: Qt.size(132, 132)
                                    smooth: true
                                    mipmap: true
                                    property color waveColor: win.cPrimary
                                    source: "data:image/svg+xml;utf8," + encodeURIComponent(
                                        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">' +
                                        '<path d="M10 32 C17 14, 24 14, 29 32 C34 50, 41 50, 46 32 C49 20, 52 20, 54 32" ' +
                                        'stroke="' + waveColor + '" stroke-width="6.5" stroke-linecap="round" stroke-linejoin="round"/>' +
                                        '</svg>'
                                    )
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
                            Behavior on color { ColorAnimation { duration: 200 } }

Image {
                                anchors.centerIn: parent
                                width: 18
                                height: 18
                                sourceSize: Qt.size(54, 54)
                                smooth: true
                                mipmap: true
                                property color c: win.showSettings ? win.cOnPrimary : (gearMa.containsMouse ? win.cOnSurface : win.cMuted)
                                source: "data:image/svg+xml;utf8," + encodeURIComponent(
                                    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="' + c + '">' +
                                    '<path d="M19.14 12.94c.04-.31.06-.63.06-.94s-.02-.63-.06-.94l2.03-1.58a.5.5 0 0 0 .12-.61l-1.92-3.32a.5.5 0 0 0-.59-.22l-2.39.96a7.14 7.14 0 0 0-1.62-.94l-.36-2.54a.48.48 0 0 0-.48-.41h-3.84a.48.48 0 0 0-.48.41l-.36 2.54c-.59.24-1.13.57-1.62.94l-2.39-.96a.5.5 0 0 0-.59.22L2.74 8.87a.5.5 0 0 0 .12.61l2.03 1.58c-.04.31-.06.63-.06.94s.02.63.06.94l-2.03 1.58a.5.5 0 0 0-.12.61l1.92 3.32c.13.22.39.31.59.22l2.39-.96c.49.37 1.03.7 1.62.94l.36 2.54c.05.24.24.41.48.41h3.84c.24 0 .44-.17.47-.41l.36-2.54c.59-.24 1.13-.56 1.62-.94l2.39.96c.22.08.47 0 .59-.22l1.92-3.32a.5.5 0 0 0-.12-.61l-2.03-1.58zM12 15.6A3.6 3.6 0 1 1 15.6 12 3.6 3.6 0 0 1 12 15.6z"/>' +
                                    '</svg>'
                                )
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
                            Behavior on color { ColorAnimation { duration: 200 } }

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 14
                                anchors.rightMargin: 14
                                spacing: 10
                                Item {
                                    Layout.preferredWidth: 18
                                    Layout.preferredHeight: 18
                                    Layout.alignment: Qt.AlignVCenter

                                    Image {
                                        anchors.fill: parent
                                        sourceSize: Qt.size(54, 54)
                                        smooth: true
                                        mipmap: true
                                        property color c: isActive ? win.cOnPrimary : (ma.containsMouse ? win.cOnSurface : win.cMuted)
                                        property string svgBody: {
                                            if (modelData.name === "Liked Music") {
                                                return '<path d="M9 15.2l-1.1-1C4.3 11 2 8.9 2 6.3 2 4.2 3.6 2.6 5.7 2.6c1.2 0 2.4.6 3.3 1.6.9-1 2.1-1.6 3.3-1.6 2.1 0 3.7 1.6 3.7 3.7 0 2.6-2.3 4.7-5.9 7.9L9 15.2z"/>'
                                            }
                                            if (modelData.name === "Playlists") {
                                                return '<path d="M2 4.2h8.8v1.8H2zm0 4.1h8.8v1.8H2zm0 4.1h5.6v1.8H2zm10.4-8.5h1.8v1.2l3.3 1.2v1.8l-3.3-1.1v5.9a2.5 2.5 0 1 1-1.8-2.4V3.9z"/>'
                                            }
                                            return '<path d="M9 1.8L1.5 8h2v8h3.7v-4.8h3.6V16h3.7V8h2z"/>'
                                        }
                                        source: "data:image/svg+xml;utf8," + encodeURIComponent(
                                            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 18 18" fill="' + c + '">' +
                                            svgBody +
                                            '</svg>'
                                        )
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
                                    win.showArtist = false
                                    win.showAlbum = false
                                    if (modelData.name === "Home") {
                                        win.showSettings = false
                                        win.showPlaylists = false
                                        win.showHomeSections = true
                                        win.pushNav("Home", true, false, false, false, false)
                                        music.load_home()
                                    } else if (modelData.name === "Liked Music") {
                                        win.showSettings = false
                                        win.showPlaylists = false
                                        win.showHomeSections = false
                                        win.pushNav("Liked Music", false, false, false, false, false)
                                        music.load_liked()
                                    } else if (modelData.name === "Playlists") {
                                        win.showSettings = false
                                        win.showHomeSections = false
                                        win.showPlaylists = true
                                        win.pushNav("Playlists", false, true, false, false, false)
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
                        FastWheel {}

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

            // CENTER AREA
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
                            Behavior on color { ColorAnimation { duration: 200 } }
                            Image {
                                anchors.centerIn: parent
                                width: 14
                                height: 14
                                sourceSize: Qt.size(42, 42)
                                smooth: true
                                mipmap: true
                                property color c: win.cOnSurface
                                source: "data:image/svg+xml;utf8," + encodeURIComponent(
                                    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 14 14" fill="none">' +
                                    '<path d="M9.5 2.5L4.5 7L9.5 11.5" stroke="' + c + '" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>' +
                                    '</svg>'
                                )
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
                            Behavior on color { ColorAnimation { duration: 200 } }
                            Image {
                                anchors.centerIn: parent
                                width: 14
                                height: 14
                                sourceSize: Qt.size(42, 42)
                                smooth: true
                                mipmap: true
                                property color c: win.cOnSurface
                                source: "data:image/svg+xml;utf8," + encodeURIComponent(
                                    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 14 14" fill="none">' +
                                    '<path d="M4.5 2.5L9.5 7L4.5 11.5" stroke="' + c + '" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>' +
                                    '</svg>'
                                )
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
                                        const q = text.trim()
                                        if (q.length > 0) {
                                            win.activeTab = "Search: " + q
                                            win.showSettings = false
                                            win.showPlaylists = false
                                            win.showHomeSections = false
                                            win.showArtist = false
                                            win.showAlbum = false
                                            win.pushNav(win.activeTab, false, false, false, false, false, { type: "search", query: q, filter: music.searchFilter || "all" })
                                            music.search(q)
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
                        visible: !win.showArtist && !win.showAlbum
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
                            Behavior on color { ColorAnimation { duration: 200 } }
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
                                    deletePlaylistDialog.targetId = music.currentPlaylistId;
                                    deletePlaylistDialog.targetTitle = win.activeTab;
                                    deletePlaylistDialog.open();
                                }
                            }
                        }
                        Item { visible: win.showHomeSections && !win.showSettings; Layout.fillWidth: true }
                        Rectangle {
                            id: viewModeSwitch
                            readonly property bool isPlaylistsPage: win.showPlaylists
                            readonly property string currentMode: isPlaylistsPage ? music.playlistsViewMode : music.tracksViewMode
                            visible: win.showPlaylists || (!win.showHomeSections && !win.showSettings && !win.showPlaylists)
                            Layout.preferredWidth: 68
                            Layout.preferredHeight: 32
                            radius: 16
                            color: win.cSurface
                            border.width: 1
                            border.color: Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.12)

                            Row {
                                anchors.centerIn: parent
                                spacing: 2

                                Rectangle {
                                    width: 30
                                    height: 26
                                    radius: 13
                                    color: viewModeSwitch.currentMode === "list" ? win.cPrimary : (listSwitchMa.containsMouse ? win.cSurfaceHigh : "transparent")
                                    Behavior on color { ColorAnimation { duration: 200 } }
                                    Image {
                                        anchors.centerIn: parent
                                        width: 14
                                        height: 14
                                        sourceSize: Qt.size(42, 42)
                                        smooth: true
                                        mipmap: true
                                        property color c: viewModeSwitch.currentMode === "list" ? win.cOnPrimary : win.cMuted
                                        source: "data:image/svg+xml;utf8," + encodeURIComponent(
                                            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="none">' +
                                            '<path d="M2.5 4h11M2.5 8h11M2.5 12h11" stroke="' + c + '" stroke-width="1.6" stroke-linecap="round"/>' +
                                            '</svg>'
                                        )
                                    }
                                    MouseArea {
                                        id: listSwitchMa
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: {
                                            if (viewModeSwitch.isPlaylistsPage)
                                                music.set_playlists_view_mode("list")
                                            else
                                                music.set_tracks_view_mode("list")
                                        }
                                    }
                                }

                                Rectangle {
                                    width: 30
                                    height: 26
                                    radius: 13
                                    color: viewModeSwitch.currentMode === "grid" ? win.cPrimary : (gridSwitchMa.containsMouse ? win.cSurfaceHigh : "transparent")
                                    Behavior on color { ColorAnimation { duration: 200 } }
                                    Image {
                                        anchors.centerIn: parent
                                        width: 14
                                        height: 14
                                        sourceSize: Qt.size(42, 42)
                                        smooth: true
                                        mipmap: true
                                        property color c: viewModeSwitch.currentMode === "grid" ? win.cOnPrimary : win.cMuted
                                        source: "data:image/svg+xml;utf8," + encodeURIComponent(
                                            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="' + c + '">' +
                                            '<rect x="2" y="2" width="5" height="5" rx="1.2"/>' +
                                            '<rect x="9" y="2" width="5" height="5" rx="1.2"/>' +
                                            '<rect x="2" y="9" width="5" height="5" rx="1.2"/>' +
                                            '<rect x="9" y="9" width="5" height="5" rx="1.2"/>' +
                                            '</svg>'
                                        )
                                    }
                                    MouseArea {
                                        id: gridSwitchMa
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: {
                                            if (viewModeSwitch.isPlaylistsPage)
                                                music.set_playlists_view_mode("grid")
                                            else
                                                music.set_tracks_view_mode("grid")
                                        }
                                    }
                                }
                            }
                        }
                        
                    }

                    RowLayout {
                        id: searchFilterBar
                        visible: !win.showHomeSections && !win.showSettings && !win.showPlaylists && !win.showArtist && !win.showAlbum && win.activeTab.indexOf("Search:") === 0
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

                    // HOME EMPTY STATE: Welcome card when signed out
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

                    // HOME: YouTube Music sections (Quick picks, Library, Forgotten favorites...)
                    ListView {
                        visible: win.showHomeSections && !win.showSettings && !win.showArtist && !win.showAlbum && music.loggedIn
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        cacheBuffer: 900
                        spacing: 18
                        boundsBehavior: Flickable.StopAtBounds
                        model: music.sections
                        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AlwaysOff }
                        FastWheel {}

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
                                    Behavior on color { ColorAnimation { duration: 200 } }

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
                                                id: _roundedThumb1
                                                visible: false
                                                layer.enabled: true
                                                anchors.fill: parent
                                                source: modelData.thumb || ""
                                                sourceSize: Qt.size(160, 160)
                                                fillMode: Image.PreserveAspectCrop
                                                asynchronous: true
                                            }
                                            Rectangle {
                                                id: _roundedThumb1Mask
                                                anchors.fill: parent
                                                radius: 10
                                                visible: false
                                                layer.enabled: true
                                                antialiasing: true
                                                layer.smooth: true
                                            }
                                            MultiEffect {
                                                anchors.fill: parent
                                            anchors.margins: 1
                                                source: _roundedThumb1
                                                maskEnabled: true
                                                maskSource: _roundedThumb1Mask
                                                maskThresholdMin: 0.5
                                                maskSpreadAtMin: 0.1
                                            }

                                            Rectangle {

                                                anchors.fill: parent

                                                radius: parent.radius

                                                color: "transparent"

                                                antialiasing: true

                                                border.width: 1.5

                                                border.color: Qt.rgba(win.cPrimary.r, win.cPrimary.g, win.cPrimary.b, 0.60)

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
                                        acceptedButtons: Qt.LeftButton | Qt.RightButton
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: (mouse) => {
                                            if (mouse.button === Qt.RightButton) {
                                                trackContextMenu.openFor(modelData, hma, mouse.x, mouse.y)
                                            } else {
                                                music.play_list_item(hList.model, index)
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }



                    // PLAYLISTS PAGE
                    GridView {
                        id: plGrid
                        visible: win.showPlaylists && !win.showSettings && !win.showArtist && !win.showAlbum
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        boundsBehavior: Flickable.StopAtBounds
                        model: music.playlists
                        readonly property bool isList: music.playlistsViewMode === "list"
                        property int cols: isList ? 1 : Math.max(2, Math.floor(width / 170))
                        cellWidth: Math.floor(width / cols)
                        cellHeight: isList ? 64 : (cellWidth + 32)
                        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AlwaysOff }
                        FastWheel {}

                        delegate: Item {
                            id: plDel
                            required property var modelData
                            width: plGrid.cellWidth
                            height: plGrid.cellHeight

                            Rectangle {
                                anchors.fill: parent
                                anchors.margins: plGrid.isList ? 3 : 6
                                radius: 14
                                color: plCardMa.containsMouse ? win.cSurfaceHigh : win.cSurface
                                Behavior on color { ColorAnimation { duration: 200 } }

                                Loader {
                                    anchors.fill: parent
                                    anchors.margins: plGrid.isList ? 7 : 8
                                    sourceComponent: plGrid.isList ? plListRowComp : plGridCardComp
                                }

                                Component {
                                    id: plGridCardComp
                                    ColumnLayout {
                                        spacing: 6
                                        Rectangle {
                                            Layout.fillWidth: true
                                            Layout.fillHeight: true
                                            radius: 10
                                            color: win.cPrimaryCont
                                            clip: true
                                            Image {
                                                id: _roundedThumb2
                                                visible: false
                                                layer.enabled: true
                                                anchors.fill: parent
                                                source: plDel.modelData.thumb
                                                sourceSize: Qt.size(160, 160)
                                                fillMode: Image.PreserveAspectCrop
                                                asynchronous: true
                                            }
                                            Rectangle {
                                                id: _roundedThumb2Mask
                                                anchors.fill: parent
                                                radius: 10
                                                visible: false
                                                layer.enabled: true
                                                antialiasing: true
                                                layer.smooth: true
                                            }
                                            MultiEffect {
                                                anchors.fill: parent
                                                anchors.margins: 1
                                                source: _roundedThumb2
                                                maskEnabled: true
                                                maskSource: _roundedThumb2Mask
                                                maskThresholdMin: 0.5
                                                maskSpreadAtMin: 0.1
                                            }
                                            Rectangle {
                                                anchors.fill: parent
                                                radius: parent.radius
                                                color: "transparent"
                                                antialiasing: true
                                                border.width: 1.5
                                                border.color: Qt.rgba(win.cPrimary.r, win.cPrimary.g, win.cPrimary.b, 0.60)
                                            }
                                        }
                                        Text {
                                            text: plDel.modelData.title
                                            font.pixelSize: 12
                                            font.weight: Font.DemiBold
                                            color: win.cOnSurface
                                            elide: Text.ElideRight
                                            Layout.fillWidth: true
                                        }
                                    }
                                }

                                Component {
                                    id: plListRowComp
                                    RowLayout {
                                        spacing: 12
                                        Rectangle {
                                            Layout.preferredWidth: 44
                                            Layout.preferredHeight: 44
                                            radius: 8
                                            color: win.cPrimaryCont
                                            clip: true
                                            Image {
                                                id: _roundedThumbPlRow
                                                visible: false
                                                layer.enabled: true
                                                anchors.fill: parent
                                                source: plDel.modelData.thumb
                                                sourceSize: Qt.size(128, 128)
                                                fillMode: Image.PreserveAspectCrop
                                                asynchronous: true
                                            }
                                            Rectangle {
                                                id: _roundedThumbPlRowMask
                                                anchors.fill: parent
                                                radius: 8
                                                visible: false
                                                layer.enabled: true
                                                antialiasing: true
                                                layer.smooth: true
                                            }
                                            MultiEffect {
                                                anchors.fill: parent
                                                anchors.margins: 1
                                                source: _roundedThumbPlRow
                                                maskEnabled: true
                                                maskSource: _roundedThumbPlRowMask
                                                maskThresholdMin: 0.5
                                                maskSpreadAtMin: 0.1
                                            }
                                            Rectangle {
                                                anchors.fill: parent
                                                radius: parent.radius
                                                color: "transparent"
                                                antialiasing: true
                                                border.width: 1.2
                                                border.color: Qt.rgba(win.cPrimary.r, win.cPrimary.g, win.cPrimary.b, 0.55)
                                            }
                                        }
                                        Text {
                                            text: plDel.modelData.title
                                            font.pixelSize: 13
                                            font.weight: Font.DemiBold
                                            color: win.cOnSurface
                                            elide: Text.ElideRight
                                            Layout.fillWidth: true
                                        }
                                        Text {
                                            readonly property string cnt: String(plDel.modelData.count || "").trim()
                                            visible: cnt.length > 0
                                            text: /^\d+$/.test(cnt) ? (cnt + " tracks") : cnt
                                            font.pixelSize: 11
                                            color: win.cMuted
                                            Layout.rightMargin: 6
                                        }
                                    }
                                }

                                MouseArea {
                                    id: plCardMa
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        win.activeTab = plDel.modelData.title
                                        win.showPlaylists = false
                                        win.showHomeSections = false
                                        music.open_playlist(plDel.modelData.playlistId)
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
                        ScrollBar.vertical.policy: ScrollBar.AlwaysOff
                        FastWheel { flickable: settingsScroll.contentItem }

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
                            text: "Playback"
                            font.pixelSize: 15
                            font.bold: true
                            color: win.cMuted
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 156
                            radius: 16
                            color: win.cSurface

                            ColumnLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 20
                                anchors.rightMargin: 20
                                anchors.topMargin: 14
                                anchors.bottomMargin: 14
                                spacing: 12

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 16

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 4
                                        Text {
                                            text: "Progress Bar Style"
                                            font.pixelSize: 16
                                            font.bold: true
                                            color: win.cOnSurface
                                        }
                                        Text {
                                            text: "Choose between Wave, Line, or Equalizer"
                                            font.pixelSize: 12
                                            color: win.cMuted
                                        }
                                    }

                                    RowLayout {
                                        Layout.alignment: Qt.AlignRight | Qt.AlignVCenter
                                        spacing: 8
                                        Repeater {
                                            model: [
                                                { key: "wave", label: "Wave" },
                                                { key: "line", label: "Line" },
                                                { key: "bars", label: "Equalizer" }
                                            ]
                                            delegate: Rectangle {
                                                readonly property bool active: win.progressStyle === modelData.key
                                                Layout.preferredHeight: 34
                                                Layout.preferredWidth: modeLabel.implicitWidth + 24
                                                radius: 17
                                                color: active ? win.cPrimary : (modeMa.containsMouse ? win.cSurfaceHigh : "transparent")
                                                border.width: 1
                                                border.color: active ? win.cPrimary : win.cSurfaceHigh
                                                Behavior on color { ColorAnimation { duration: 140 } }

                                                Text {
                                                    id: modeLabel
                                                    anchors.centerIn: parent
                                                    text: modelData.label
                                                    font.pixelSize: 12
                                                    font.bold: active
                                                    color: active ? win.cOnPrimary : win.cOnSurface
                                                }
                                                MouseArea {
                                                    id: modeMa
                                                    anchors.fill: parent
                                                    hoverEnabled: true
                                                    cursorShape: Qt.PointingHandCursor
                                                    onClicked: music.set_progress_style(modelData.key)
                                                }
                                            }
                                        }
                                    }
                                }

                                Rectangle {
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: 1
                                    color: Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.08)
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 16

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 2
                                        Text {
                                            text: "Live Audio Spectrum"
                                            font.pixelSize: 15
                                            font.bold: true
                                            color: win.cOnSurface
                                        }
                                        Text {
                                            text: "Sync Equalizer bars to real-time PipeWire audio (auto-pauses when idle)"
                                            font.pixelSize: 12
                                            color: win.cMuted
                                            elide: Text.ElideRight
                                            Layout.fillWidth: true
                                        }
                                    }

                                    Rectangle {
                                        Layout.preferredWidth: 46
                                        Layout.preferredHeight: 26
                                        radius: 13
                                        color: music.liveSpectrumEnabled ? win.cPrimary : win.cSurfaceHigh
                                        Behavior on color { ColorAnimation { duration: 150 } }

                                        Rectangle {
                                            width: 20
                                            height: 20
                                            radius: 10
                                            y: 3
                                            x: music.liveSpectrumEnabled ? 23 : 3
                                            color: music.liveSpectrumEnabled ? win.cOnPrimary : win.cMuted
                                            Behavior on x { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
                                        }
                                        MouseArea {
                                            anchors.fill: parent
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: music.set_live_spectrum_enabled(!music.liveSpectrumEnabled)
                                        }
                                    }
                                }
                            }
                        }

                        Text {
                            text: "Integrations"
                            font.pixelSize: 13
                            font.bold: true
                            color: win.cMuted
                            Layout.topMargin: 16
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            implicitHeight: rpcCardCol.implicitHeight + 32
                            radius: 16
                            color: win.cSurface

                            ColumnLayout {
                                id: rpcCardCol
                                anchors.fill: parent
                                anchors.margins: 16
                                spacing: 12

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 12

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 2
                                        Text {
                                            text: "Discord Rich Presence"
                                            font.pixelSize: 15
                                            font.bold: true
                                            color: win.cOnSurface
                                        }
                                        Text {
                                            text: "Show currently playing track in Discord (Listening status)"
                                            font.pixelSize: 12
                                            color: win.cMuted
                                        }
                                    }

                                    Rectangle {
                                        Layout.preferredWidth: 46
                                        Layout.preferredHeight: 26
                                        radius: 13
                                        color: music.discordRpcEnabled ? win.cPrimary : win.cSurfaceHigh
                                        Behavior on color { ColorAnimation { duration: 160 } }

                                        Rectangle {
                                            width: 20
                                            height: 20
                                            radius: 10
                                            anchors.verticalCenter: parent.verticalCenter
                                            x: music.discordRpcEnabled ? parent.width - width - 3 : 3
                                            color: music.discordRpcEnabled ? win.cOnPrimary : win.cMuted
                                            Behavior on x { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
                                        }

                                        MouseArea {
                                            anchors.fill: parent
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: music.set_discord_rpc_enabled(!music.discordRpcEnabled)
                                        }
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 8
                                    opacity: music.discordRpcEnabled ? 1.0 : 0.45
                                    enabled: music.discordRpcEnabled

                                    Rectangle {
                                        Layout.fillWidth: true
                                        Layout.preferredHeight: 36
                                        radius: 12
                                        color: win.cBg
                                        border.width: 1
                                        border.color: rpcAppIdInput.activeFocus ? win.cPrimary : Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.10)

                                        TextInput {
                                            id: rpcAppIdInput
                                            anchors.fill: parent
                                            anchors.leftMargin: 12
                                            anchors.rightMargin: 12
                                            verticalAlignment: TextInput.AlignVCenter
                                            color: win.cOnSurface
                                            font.pixelSize: 12
                                            selectByMouse: true
                                            text: music.discordAppId
                                            onAccepted: music.set_discord_app_id(text)
                                            Text {
                                                anchors.fill: parent
                                                verticalAlignment: Text.AlignVCenter
                                                text: "Custom Discord App ID (optional — blank for default)"
                                                color: win.cMuted
                                                font.pixelSize: 12
                                                visible: rpcAppIdInput.text.length === 0
                                            }
                                        }
                                    }

                                    Rectangle {
                                        Layout.preferredWidth: 74
                                        Layout.preferredHeight: 36
                                        radius: 18
                                        color: rpcSaveMa.containsMouse ? win.cPrimary : win.cPrimaryCont
                                        Behavior on color { ColorAnimation { duration: 150 } }
                                        Text {
                                            anchors.centerIn: parent
                                            text: "Apply"
                                            font.pixelSize: 12
                                            font.weight: Font.DemiBold
                                            color: rpcSaveMa.containsMouse ? win.cOnPrimary : win.cOnPrimaryCont
                                        }
                                        MouseArea {
                                            id: rpcSaveMa
                                            anchors.fill: parent
                                            hoverEnabled: true
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: music.set_discord_app_id(rpcAppIdInput.text)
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
                            color: Qt.rgba(1, 1, 1, 0.04)
                            border.color: Qt.rgba(1, 1, 1, 0.08)
                            border.width: 1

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
                                    columns: 4
                                    columnSpacing: 12

                                    Repeater {
                                        model: [
                                            { id: "caelestia", label: "Caelestia" },
                                            { id: "dark",      label: "Dark" },
                                            { id: "light",     label: "Light" },
                                            { id: "custom",    label: "Custom" }
                                        ]

                                        delegate: ColumnLayout {
                                            Layout.fillWidth: true
                                            Layout.preferredWidth: 0
                                            spacing: 6

                                            readonly property bool isCaelestia: modelData.id === "caelestia"
                                            readonly property bool isCustom: modelData.id === "custom"
                                            readonly property bool isDark: modelData.id === "dark"
                                            readonly property bool isSelected: theme.preset === modelData.id

                                            readonly property color pBg: isCaelestia
                                                ? (isSelected ? win.cBg : (theme.dynamic_col("background") || "#14191f"))
                                                : (isCustom ? (win._themeRev, Qt.hsla(theme.custom_bg_hue()/360.0, 0.20, theme.custom_bg_tone()/100.0, 1.0)) : (isDark ? "#0e0e11" : "#f2f2f0"))
                                            readonly property color pSide: isCaelestia
                                                ? (isSelected ? win.cSurface : (theme.dynamic_col("surfaceContainer") || "#1d242d"))
                                                : (isCustom ? (win._themeRev, Qt.hsla(theme.custom_bg_hue()/360.0, 0.18, Math.min(0.96, Math.max(0.08, theme.custom_bg_tone()/100.0 + (theme.custom_bg_tone() >= 58 ? -0.07 : 0.08))), 1.0)) : (isDark ? "#16161a" : "#e7e7e2"))
                                            readonly property color pAccent: isCaelestia
                                                ? (isSelected ? win.cPrimary : (theme.dynamic_col("primary") || "#7fb5e6"))
                                                : win._liveAccent
                                            readonly property color pMuted: isCaelestia
                                                ? (isSelected ? win.cMuted : (theme.dynamic_col("onSurfaceVariant") || "#58687a"))
                                                : (isCustom ? (win._themeRev, Qt.hsla(theme.custom_bg_hue()/360.0, 0.10, theme.custom_bg_tone() >= 58 ? 0.34 : 0.68, 1.0)) : (isDark ? "#52525e" : "#9c9ca6"))

                                            Rectangle {
                                                Layout.fillWidth: true
                                                Layout.preferredHeight: 92
                                                radius: 11
                                                color: pBg
                                                clip: true
                                                border.width: isSelected ? 2 : 1
                                                border.color: isSelected ? pAccent : Qt.rgba(0.5, 0.5, 0.5, 0.22)

                                                ColumnLayout {
                                                    anchors.fill: parent
                                                    anchors.margins: 6
                                                    spacing: 5

                                                    RowLayout {
                                                        Layout.fillWidth: true
                                                        Layout.fillHeight: true
                                                        spacing: 5

                                                        // Mini Sidebar
                                                        Rectangle {
                                                            Layout.preferredWidth: 30
                                                            Layout.fillHeight: true
                                                            radius: 6
                                                            color: pSide

                                                            ColumnLayout {
                                                                anchors.fill: parent
                                                                anchors.margins: 5
                                                                spacing: 4

                                                                Rectangle { Layout.fillWidth: true; height: 7; radius: 3.5; color: pAccent }
                                                                Rectangle { Layout.preferredWidth: 16; height: 3; radius: 1.5; color: pMuted; opacity: 0.7 }
                                                                Rectangle { Layout.preferredWidth: 12; height: 3; radius: 1.5; color: pMuted; opacity: 0.45 }
                                                                Rectangle { Layout.preferredWidth: 18; height: 3; radius: 1.5; color: pMuted; opacity: 0.45 }
                                                                Item { Layout.fillHeight: true }
                                                            }
                                                        }

                                                        // Mini Center Feed
                                                        ColumnLayout {
                                                            Layout.fillWidth: true
                                                            Layout.fillHeight: true
                                                            spacing: 5

                                                            // Mini Search Bar
                                                            Rectangle {
                                                                Layout.fillWidth: true
                                                                height: 9
                                                                radius: 4.5
                                                                color: pSide
                                                                Rectangle {
                                                                    width: 24; height: 3; radius: 1.5
                                                                    anchors.verticalCenter: parent.verticalCenter
                                                                    anchors.left: parent.left; anchors.leftMargin: 5
                                                                    color: pMuted; opacity: 0.5
                                                                }
                                                            }

                                                            // Mini Card Grid
                                                            RowLayout {
                                                                Layout.fillWidth: true
                                                                Layout.fillHeight: true
                                                                spacing: 4

                                                                Rectangle { Layout.fillWidth: true; Layout.fillHeight: true; radius: 5; color: pSide
                                                                    Rectangle { anchors.fill: parent; anchors.margins: 3; anchors.bottomMargin: 10; radius: 3; color: pAccent; opacity: 0.8 }
                                                                    Rectangle { width: 16; height: 3; radius: 1.5; anchors.bottom: parent.bottom; anchors.bottomMargin: 4; anchors.left: parent.left; anchors.leftMargin: 3; color: pMuted; opacity: 0.7 }
                                                                }
                                                                Rectangle { Layout.fillWidth: true; Layout.fillHeight: true; radius: 5; color: pSide
                                                                    Rectangle { anchors.fill: parent; anchors.margins: 3; anchors.bottomMargin: 10; radius: 3; color: pMuted; opacity: 0.35 }
                                                                    Rectangle { width: 14; height: 3; radius: 1.5; anchors.bottom: parent.bottom; anchors.bottomMargin: 4; anchors.left: parent.left; anchors.leftMargin: 3; color: pMuted; opacity: 0.5 }
                                                                }
                                                                Rectangle { Layout.fillWidth: true; Layout.fillHeight: true; radius: 5; color: pSide
                                                                    Rectangle { anchors.fill: parent; anchors.margins: 3; anchors.bottomMargin: 10; radius: 3; color: pMuted; opacity: 0.25 }
                                                                    Rectangle { width: 18; height: 3; radius: 1.5; anchors.bottom: parent.bottom; anchors.bottomMargin: 4; anchors.left: parent.left; anchors.leftMargin: 3; color: pMuted; opacity: 0.5 }
                                                                }
                                                            }
                                                        }

                                                        // Mini Now Playing
                                                        Rectangle {
                                                            Layout.preferredWidth: 32
                                                            Layout.fillHeight: true
                                                            radius: 6
                                                            color: pSide

                                                            ColumnLayout {
                                                                anchors.fill: parent
                                                                anchors.margins: 4
                                                                spacing: 3

                                                                Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 24; radius: 4; color: pAccent; opacity: 0.65 }
                                                                Rectangle { Layout.fillWidth: true; height: 3; radius: 1.5; color: pMuted; opacity: 0.7 }
                                                                Rectangle { Layout.preferredWidth: 16; height: 3; radius: 1.5; color: pMuted; opacity: 0.4 }
                                                                Item { Layout.fillHeight: true }
                                                            }
                                                        }
                                                    }

                                                    // Mini Bottom Player Bar
                                                    Rectangle {
                                                        Layout.fillWidth: true
                                                        height: 11
                                                        radius: 5.5
                                                        color: pSide

                                                        RowLayout {
                                                            anchors.fill: parent
                                                            anchors.leftMargin: 6
                                                            anchors.rightMargin: 6
                                                            spacing: 5

                                                            Rectangle { width: 16; height: 3; radius: 1.5; color: pMuted; opacity: 0.6 }
                                                            Rectangle {
                                                                Layout.fillWidth: true; height: 3; radius: 1.5; color: pMuted; opacity: 0.25
                                                                Rectangle { width: parent.width * 0.45; height: 3; radius: 1.5; color: pAccent }
                                                            }
                                                            Rectangle { width: 6; height: 6; radius: 3; color: pAccent }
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
                                                font.bold: isSelected
                                                color: isSelected ? win.cOnSurface : win.cMuted
                                                Layout.alignment: Qt.AlignHCenter
                                                elide: Text.ElideRight
                                            }
                                        }
                                    }
                                }

                                // Single Accent Color bar (visible when Dark or Light is selected)
                                // --- Accent Group (Color + Tone) ---
                                Rectangle {
                                    visible: theme.preset === "dark" || theme.preset === "light" || theme.preset === "custom"
                                    Layout.fillWidth: true
                                    implicitHeight: accentGroupCol.implicitHeight + 20
                                    radius: 10
                                    color: Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.04)
                                    border.width: 1
                                    border.color: Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.10)

                                    ColumnLayout {
                                        id: accentGroupCol
                                        anchors.fill: parent
                                        anchors.margins: 12
                                        spacing: 10

                                        Text {
                                            text: "Accent"
                                            font.pixelSize: 12
                                            font.bold: true
                                            color: win.cMuted
                                        }

                                        // Accent Color (Hue)
                                        RowLayout {
                                            Layout.fillWidth: true
                                            spacing: 12

                                            Text {
                                                text: "Color"
                                                font.pixelSize: 13
                                                color: win.cOnSurface
                                                Layout.preferredWidth: 58
                                            }

                                            Rectangle {
                                                width: 22; height: 22; radius: 6
                                                color: Qt.hsla(accentBar.posT, 0.80, 0.55, 1.0)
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

                                                function applyAccent() {
                                                    const light = 0.25 + accentToneBar.posT * 0.60 // 0.25..0.85
                                                    const c = Qt.hsla(accentBar.posT, 0.80, light, 1.0)
                                                    const hex = "#" +
                                                        Math.round(c.r * 255).toString(16).padStart(2, "0") +
                                                        Math.round(c.g * 255).toString(16).padStart(2, "0") +
                                                        Math.round(c.b * 255).toString(16).padStart(2, "0")
                                                    win._liveAccent = hex
                                                    theme.set_accent_color(hex)
                                                    win._themeTick++
                                                }

                                                function applyAt(mx) {
                                                    posT = Math.max(0, Math.min(1, mx / Math.max(1, accentBar.width)))
                                                    applyAccent()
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

                                        // Accent Tone (Lightness)
                                        RowLayout {
                                            Layout.fillWidth: true
                                            spacing: 12

                                            Text {
                                                text: "Tone"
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
                                                id: accentToneBar
                                                Layout.fillWidth: true
                                                height: 18
                                                radius: 6
                                                border.width: 1
                                                border.color: Qt.rgba(0.5, 0.5, 0.5, 0.35)
                                                property real posT: {
                                                    win._themeRev
                                                    const c = Qt.color(theme.accent_color())
                                                    return Math.max(0, Math.min(1, (c.hslLightness - 0.25) / 0.60))
                                                }
                                                property bool dragging: false

                                                gradient: Gradient {
                                                    orientation: Gradient.Horizontal
                                                    GradientStop { position: 0.00; color: Qt.hsla(accentBar.posT, 0.80, 0.25, 1.0) }
                                                    GradientStop { position: 0.50; color: Qt.hsla(accentBar.posT, 0.80, 0.55, 1.0) }
                                                    GradientStop { position: 1.00; color: Qt.hsla(accentBar.posT, 0.80, 0.85, 1.0) }
                                                }

                                                function applyAt(mx) {
                                                    posT = Math.max(0, Math.min(1, mx / Math.max(1, accentToneBar.width)))
                                                    accentBar.applyAccent()
                                                }

                                                Rectangle {
                                                    width: 8
                                                    height: parent.height + 6
                                                    y: -3
                                                    radius: 4
                                                    color: "#ffffff"
                                                    border.width: 2
                                                    border.color: "#111111"
                                                    x: Math.max(0, Math.min(accentToneBar.width - width, accentToneBar.posT * accentToneBar.width - width / 2))
                                                }

                                                MouseArea {
                                                    anchors.fill: parent
                                                    cursorShape: Qt.PointingHandCursor
                                                    preventStealing: true
                                                    onPressed: (m) => { accentToneBar.dragging = true; accentToneBar.applyAt(m.x) }
                                                    onPositionChanged: (m) => { if (accentToneBar.dragging) accentToneBar.applyAt(m.x) }
                                                    onReleased: accentToneBar.dragging = false
                                                    onCanceled: accentToneBar.dragging = false
                                                }
                                            }
                                        }
                                    }
                                }

                                // --- Custom Theme: Background Group (Color + Tone) ---
                                Rectangle {
                                    visible: theme.preset === "custom"
                                    Layout.fillWidth: true
                                    implicitHeight: bgGroupCol.implicitHeight + 20
                                    radius: 10
                                    color: Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.04)
                                    border.width: 1
                                    border.color: Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.10)

                                    ColumnLayout {
                                        id: bgGroupCol
                                        anchors.fill: parent
                                        anchors.margins: 12
                                        spacing: 10

                                        Text {
                                            text: "Background"
                                            font.pixelSize: 12
                                            font.bold: true
                                            color: win.cMuted
                                        }

                                        // --- Custom Theme: Background Hue Slider ---
                                        RowLayout {
                                            Layout.fillWidth: true
                                            spacing: 12

                                            Text {
                                                text: "Color"
                                                font.pixelSize: 13
                                                color: win.cOnSurface
                                                Layout.preferredWidth: 58
                                            }

                                            Rectangle {
                                                width: 22; height: 22; radius: 6
                                                color: Qt.hsla(customHueBar.posT, 0.28, 0.50, 1.0)
                                                border.width: 1
                                                border.color: Qt.rgba(0.5, 0.5, 0.5, 0.45)
                                            }

                                            Rectangle {
                                                id: customHueBar
                                                Layout.fillWidth: true
                                                height: 18
                                                radius: 6
                                                border.width: 1
                                                border.color: Qt.rgba(0.5, 0.5, 0.5, 0.35)
                                                property real posT: {
                                                    win._themeRev
                                                    return theme.custom_bg_hue() / 360.0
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
                                                    const t = Math.max(0, Math.min(1, mx / Math.max(1, customHueBar.width)))
                                                    posT = t
                                                    theme.set_custom_bg(t * 360.0, customToneBar.posT * 92.0 + 4.0)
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
                                                    x: Math.max(0, Math.min(customHueBar.width - width, customHueBar.posT * customHueBar.width - width / 2))
                                                }

                                                MouseArea {
                                                    anchors.fill: parent
                                                    cursorShape: Qt.PointingHandCursor
                                                    preventStealing: true
                                                    onPressed: (m) => { customHueBar.dragging = true; customHueBar.applyAt(m.x) }
                                                    onPositionChanged: (m) => { if (customHueBar.dragging) customHueBar.applyAt(m.x) }
                                                    onReleased: customHueBar.dragging = false
                                                    onCanceled: customHueBar.dragging = false
                                                }
                                            }
                                        }

                                        // --- Custom Theme: Background Tone (Dark <-> Light) Slider ---
                                        RowLayout {
                                            Layout.fillWidth: true
                                            spacing: 12

                                            Text {
                                                text: "Tone"
                                                font.pixelSize: 13
                                                color: win.cOnSurface
                                                Layout.preferredWidth: 58
                                            }

                                            Rectangle {
                                                width: 22; height: 22; radius: 6
                                                color: win.cBg
                                                border.width: 1
                                                border.color: Qt.rgba(0.5, 0.5, 0.5, 0.45)
                                            }

                                            Rectangle {
                                                id: customToneBar
                                                Layout.fillWidth: true
                                                height: 18
                                                radius: 6
                                                border.width: 1
                                                border.color: Qt.rgba(0.5, 0.5, 0.5, 0.35)
                                                property real posT: {
                                                    win._themeRev
                                                    return Math.max(0, Math.min(1, (theme.custom_bg_tone() - 4.0) / 92.0))
                                                }
                                                property bool dragging: false

                                                gradient: Gradient {
                                                    orientation: Gradient.Horizontal
                                                    GradientStop { position: 0.00; color: Qt.hsla(customHueBar.posT, 0.28, 0.06, 1.0) }
                                                    GradientStop { position: 0.50; color: Qt.hsla(customHueBar.posT, 0.25, 0.48, 1.0) }
                                                    GradientStop { position: 1.00; color: Qt.hsla(customHueBar.posT, 0.20, 0.94, 1.0) }
                                                }

                                                function applyAt(mx) {
                                                    const t = Math.max(0, Math.min(1, mx / Math.max(1, customToneBar.width)))
                                                    posT = t
                                                    theme.set_custom_bg(customHueBar.posT * 360.0, t * 92.0 + 4.0)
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
                                                    x: Math.max(0, Math.min(customToneBar.width - width, customToneBar.posT * customToneBar.width - width / 2))
                                                }

                                                MouseArea {
                                                    anchors.fill: parent
                                                    cursorShape: Qt.PointingHandCursor
                                                    preventStealing: true
                                                    onPressed: (m) => { customToneBar.dragging = true; customToneBar.applyAt(m.x) }
                                                    onPositionChanged: (m) => { if (customToneBar.dragging) customToneBar.applyAt(m.x) }
                                                    onReleased: customToneBar.dragging = false
                                                    onCanceled: customToneBar.dragging = false
                                                }
                                            }
                                        }
                                    }
                                }

                                // Transparency toggle (Caelestia style)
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
                                        Behavior on color { ColorAnimation { duration: 200 } }
                                        Rectangle {
                                            width: 18; height: 18; radius: 9
                                            color: "#ffffff"
                                            y: 3
                                            x: theme.transparency ? 23 : 3
                                            Behavior on x { NumberAnimation { duration: 200 } }
                                        }
                                        MouseArea {
                                            anchors.fill: parent
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: theme.set_transparency(!theme.transparency)
                                        }
                                    }
                                }

                                // Base & Layers Opacity Sliders (matches Lyra theme)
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

                                            // Custom Lyra-style slim slider
                                            Item {
                                                id: opTrack
                                                Layout.fillWidth: true
                                                height: 22

                                                // Background track
                                                Rectangle {
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    width: parent.width
                                                    height: 6
                                                    radius: 3
                                                    color: win.cPrimary
                                                    opacity: 0.18
                                                }

                                                // Filled portion
                                                Rectangle {
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    width: parent.width * norm
                                                    height: 6
                                                    radius: 3
                                                    color: win.cPrimary
                                                }

                                                // Modern vertical handle (matches Zoom slider)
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
                            radius: 14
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
                                Text { text: "Ctrl+Left / Ctrl+Right (or Shift+P / Shift+N) — Previous / Next track"; font.pixelSize: 13; color: win.cMuted }
                                Text { text: "Up / Down — Volume +5% / -5%"; font.pixelSize: 13; color: win.cMuted }
                                Text { text: "M — Mute / Unmute"; font.pixelSize: 13; color: win.cMuted }
                                Text { text: "L — Like / Unlike current track"; font.pixelSize: 13; color: win.cMuted }
                                Text { text: "Ctrl+K or / — Focus search"; font.pixelSize: 13; color: win.cMuted }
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

                                    // Row 1: Version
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
                                            text: "1.7.0"
                                            font.pixelSize: 13
                                            color: win.cMuted
                                        }
                                    }

                                    // Thin divider line
                                    Rectangle {
                                        Layout.fillWidth: true
                                        height: 1
                                        color: Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.07)
                                    }

                                    // Row 2: Developer & GitHub (clickable)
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
                                                    Layout.fillWidth: true
                                                    elide: Text.ElideRight
                                                    text: win.updateStatus === "checking" ? "Checking for updates..." :
                                                          win.updateStatus === "up_to_date" ? "Up to date" :
                                                          win.updateStatus === "update_available" ? "Update available: " + win.latestVersion :
                                                          win.updateStatus === "error" ? "Could not check for updates" :
                                                          "Check for updates"
                                                    font.pixelSize: 13
                                                    color: win.cOnSurface
                                                }
                                                Text {
                                                    Layout.fillWidth: true
                                                    elide: Text.ElideRight
                                                    text: win.updateStatus === "checking" ? "Contacting GitHub releases..." :
                                                          win.updateStatus === "up_to_date" ? "Latest version installed" :
                                                          win.updateStatus === "update_available" ? "Click to open release page on GitHub" :
                                                          win.updateStatus === "error" ? "Check your connection and try again" :
                                                          "Check GitHub for the latest Lyra release"
                                                    font.pixelSize: 11
                                                    color: win.cMuted
                                                }
                                            }

                                            Rectangle {
                                                Layout.alignment: Qt.AlignVCenter | Qt.AlignRight
                                                Layout.preferredHeight: 30
                                                Layout.minimumWidth: Math.max(72, updBtnText.implicitWidth + 28)
                                                Layout.preferredWidth: Math.max(72, updBtnText.implicitWidth + 28)
                                                radius: 15
                                                color: win.updateStatus === "update_available"
                                                       ? win.cAccent
                                                       : (updBtnMa.containsMouse
                                                          ? Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.08)
                                                          : "transparent")
                                                border.width: win.updateStatus === "update_available" ? 0 : 1
                                                border.color: Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.18)
                                                opacity: win.updateStatus === "checking" ? 0.6 : 1.0

                                                Text {
                                                    id: updBtnText
                                                    anchors.centerIn: parent
                                                    text: win.updateStatus === "checking" ? "Checking..." :
                                                          win.updateStatus === "up_to_date" ? "Up to date" :
                                                          win.updateStatus === "update_available" ? "Update" :
                                                          win.updateStatus === "error" ? "Retry" :
                                                          "Check"
                                                    font.pixelSize: 12
                                                    font.weight: Font.Medium
                                                    color: win.updateStatus === "update_available" ? "#111111" : win.cOnSurface
                                                }

                                                MouseArea {
                                                    id: updBtnMa
                                                    z: 10
                                                    anchors.fill: parent
                                                    hoverEnabled: true
                                                    cursorShape: Qt.PointingHandCursor
                                                    onClicked: {
                                                        if (win.updateStatus === "update_available") {
                                                            Qt.openUrlExternally(win.releaseUrl)
                                                        } else if (win.updateStatus !== "checking") {
                                                            win.updateStatus = "checking"
                                                            music.checkForUpdates()
                                                        }
                                                    }
                                                }
                                            }
                                        }

                                        MouseArea {
                                            id: aboutMa
                                            enabled: false
                                            visible: false
                                            anchors.fill: parent
                                            hoverEnabled: true
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: {}
                                        }
                                    }
                                }
                            }
                        }

                        Item { Layout.fillHeight: true }
                    }
                    }

                    RowLayout {
                        id: trackFilterBar
                        visible: !win.showHomeSections && !win.showSettings && !win.showPlaylists && !win.showArtist && !win.showAlbum && win.activeTab.indexOf("Search:") !== 0 && music.tracks.length > 0
                        Layout.fillWidth: true
                        Layout.leftMargin: 3
                        Layout.rightMargin: 3
                        spacing: 8

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.maximumWidth: 280
                            Layout.preferredHeight: 34
                            radius: 17
                            color: win.cSurface
                            border.width: 1
                            border.color: trackFilterInput.activeFocus ? win.cPrimary : Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.10)

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 12
                                anchors.rightMargin: 8
                                spacing: 8

                                Image {
                                    Layout.preferredWidth: 13
                                    Layout.preferredHeight: 13
                                    sourceSize: Qt.size(39, 39)
                                    smooth: true
                                    mipmap: true
                                    property color c: trackFilterInput.activeFocus ? win.cPrimary : win.cMuted
                                    source: "data:image/svg+xml;utf8," + encodeURIComponent(
                                        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none">' +
                                        '<circle cx="11" cy="11" r="7" stroke="' + c + '" stroke-width="2"/>' +
                                        '<path d="M20 20l-3.8-3.8" stroke="' + c + '" stroke-width="2" stroke-linecap="round"/>' +
                                        '</svg>'
                                    )
                                }

                                TextInput {
                                    id: trackFilterInput
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    color: win.cOnSurface
                                    font.pixelSize: 12
                                    verticalAlignment: TextInput.AlignVCenter
                                    clip: true
                                    text: win.trackFilterQuery
                                    onTextChanged: if (win.trackFilterQuery !== text) win.trackFilterQuery = text
                                    Text {
                                        anchors.fill: parent
                                        verticalAlignment: Text.AlignVCenter
                                        text: "Filter in list..."
                                        color: win.cMuted
                                        font.pixelSize: 12
                                        visible: trackFilterInput.text.length === 0
                                    }
                                }

                                Rectangle {
                                    visible: trackFilterInput.text.length > 0
                                    Layout.preferredWidth: 20
                                    Layout.preferredHeight: 20
                                    radius: 10
                                    color: clearFilterMa.containsMouse ? win.cSurfaceHigh : "transparent"
                                    Text {
                                        anchors.centerIn: parent
                                        text: "✕"
                                        font.pixelSize: 10
                                        color: win.cMuted
                                    }
                                    MouseArea {
                                        id: clearFilterMa
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: win.trackFilterQuery = ""
                                    }
                                }
                            }
                        }

                        Item { Layout.fillWidth: true }

                        RowLayout {
                            spacing: 4
                            Repeater {
                                model: [
                                    { key: "default", label: "Default" },
                                    { key: "title", label: "Title" },
                                    { key: "artist", label: "Artist" }
                                ]
                                delegate: Rectangle {
                                    readonly property bool active: win.trackSortMode === modelData.key
                                    Layout.preferredHeight: 28
                                    Layout.preferredWidth: sortLbl.implicitWidth + 18
                                    radius: 14
                                    color: active ? win.cPrimaryCont : (sortMa.containsMouse ? win.cSurfaceHigh : win.cSurface)
                                    Behavior on color { ColorAnimation { duration: 150 } }
                                    Text {
                                        id: sortLbl
                                        anchors.centerIn: parent
                                        text: modelData.label
                                        font.pixelSize: 11
                                        font.weight: active ? Font.DemiBold : Font.Normal
                                        color: active ? win.cOnPrimaryCont : win.cMuted
                                    }
                                    MouseArea {
                                        id: sortMa
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: win.trackSortMode = modelData.key
                                    }
                                }
                            }
                        }
                    }

                    // LIST / GRID VIEW (Liked Music, Playlist, Search)
                    GridView {
                        id: trackGrid
                        visible: !win.showHomeSections && !win.showSettings && !win.showPlaylists && !win.showArtist && !win.showAlbum
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        boundsBehavior: Flickable.StopAtBounds
                        readonly property var filteredTracks: {
                            const src = music.tracks || []
                            const q = (win.trackFilterQuery || "").trim().toLowerCase()
                            let out = src
                            if (q.length > 0 && win.activeTab.indexOf("Search:") !== 0) {
                                out = src.filter(function(item) {
                                    const t = String(item.title || "").toLowerCase()
                                    const a = String(item.artist || "").toLowerCase()
                                    const al = String(item.album || "").toLowerCase()
                                    return t.indexOf(q) !== -1 || a.indexOf(q) !== -1 || al.indexOf(q) !== -1
                                })
                            } else {
                                out = src.slice()
                            }
                            if (win.trackSortMode === "title" && win.activeTab.indexOf("Search:") !== 0) {
                                out.sort(function(x, y) { return String(x.title || "").localeCompare(String(y.title || "")) })
                            } else if (win.trackSortMode === "artist" && win.activeTab.indexOf("Search:") !== 0) {
                                out.sort(function(x, y) {
                                    const c = String(x.artist || "").localeCompare(String(y.artist || ""))
                                    return c !== 0 ? c : String(x.title || "").localeCompare(String(y.title || ""))
                                })
                            }
                            return out
                        }
                        model: filteredTracks
                        readonly property bool isGrid: music.tracksViewMode === "grid"
                        property int cols: isGrid ? Math.max(2, Math.floor(width / 164)) : 1
                        cellWidth: Math.floor(width / cols)
                        cellHeight: isGrid ? (cellWidth + 46) : 60
                        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AlwaysOff }
                        FastWheel {}

                        delegate: Item {
                            id: trkDel
                            required property var modelData
                            required property int index
                            width: trackGrid.cellWidth
                            height: trackGrid.cellHeight

                            Rectangle {
                                anchors.fill: parent
                                anchors.margins: trackGrid.isGrid ? 6 : 3
                                radius: 14
                                color: tma.containsMouse ? win.cSurfaceHigh : win.cSurface
                                Behavior on color { ColorAnimation { duration: 200 } }

                                Loader {
                                    anchors.fill: parent
                                    anchors.margins: 8
                                    sourceComponent: trackGrid.isGrid ? trackGridCardComp : trackListRowComp
                                }

                                Component {
                                    id: trackListRowComp
                                    RowLayout {
                                        spacing: 10

                                        Text {
                                            Layout.preferredWidth: 24
                                            horizontalAlignment: Text.AlignHCenter
                                            text: trkDel.index + 1
                                            font.pixelSize: 11
                                            color: win.cMuted
                                        }

                                        Rectangle {
                                            Layout.preferredWidth: 40
                                            Layout.preferredHeight: 40
                                            radius: 8
                                            color: win.cPrimaryCont
                                            clip: true
                                            Image {
                                                id: _roundedThumb3
                                                visible: false
                                                layer.enabled: true
                                                anchors.fill: parent
                                                source: trkDel.modelData.thumb || ""
                                                sourceSize: Qt.size(128, 128)
                                                fillMode: Image.PreserveAspectCrop
                                                asynchronous: true
                                            }
                                            Rectangle {
                                                id: _roundedThumb3Mask
                                                anchors.fill: parent
                                                radius: 8
                                                visible: false
                                                layer.enabled: true
                                                antialiasing: true
                                                layer.smooth: true
                                            }
                                            MultiEffect {
                                                anchors.fill: parent
                                                anchors.margins: 1
                                                source: _roundedThumb3
                                                maskEnabled: true
                                                maskSource: _roundedThumb3Mask
                                                maskThresholdMin: 0.5
                                                maskSpreadAtMin: 0.1
                                            }
                                            Rectangle {
                                                anchors.fill: parent
                                                radius: parent.radius
                                                color: "transparent"
                                                antialiasing: true
                                                border.width: 1.2
                                                border.color: Qt.rgba(win.cPrimary.r, win.cPrimary.g, win.cPrimary.b, 0.55)
                                            }
                                        }

                                        ColumnLayout {
                                            Layout.fillWidth: true
                                            spacing: 1
                                            Text {
                                                text: trkDel.modelData.title
                                                font.pixelSize: 13
                                                font.weight: Font.DemiBold
                                                color: win.cOnSurface
                                                elide: Text.ElideRight
                                                Layout.fillWidth: true
                                            }
                                            Text {
                                                text: trkDel.modelData.artist
                                                font.pixelSize: 11
                                                color: artistRowMa.containsMouse ? win.cPrimary : win.cMuted
                                                font.underline: artistRowMa.containsMouse
                                                elide: Text.ElideRight
                                                Layout.fillWidth: true
                                                MouseArea {
                                                    id: artistRowMa
                                                    anchors.fill: parent
                                                    hoverEnabled: true
                                                    cursorShape: Qt.PointingHandCursor
                                                    onClicked: (mouse) => {
                                                        mouse.accepted = true
                                                        win.openTrackArtist(trkDel.modelData)
                                                    }
                                                }
                                            }
                                        }

                                        Text {
                                            readonly property string alb: String(trkDel.modelData.album || "").trim()
                                            visible: alb.length > 0 && trackGrid.width >= 620
                                            Layout.preferredWidth: Math.min(200, Math.floor(trackGrid.width * 0.24))
                                            text: alb
                                            font.pixelSize: 12
                                            color: albumRowMa.containsMouse ? win.cPrimary : win.cMuted
                                            font.underline: albumRowMa.containsMouse
                                            elide: Text.ElideRight
                                            MouseArea {
                                                id: albumRowMa
                                                anchors.fill: parent
                                                hoverEnabled: true
                                                cursorShape: Qt.PointingHandCursor
                                                onClicked: (mouse) => {
                                                    mouse.accepted = true
                                                    win.openTrackAlbum(trkDel.modelData)
                                                }
                                            }
                                        }

                                        Text {
                                            readonly property string dur: String(trkDel.modelData.duration || "").trim()
                                            readonly property bool removeShown: !!(trkDel.modelData.setVideoId && music.currentPlaylistId) && (tma.containsMouse || rmMa.containsMouse)
                                            visible: dur.length > 0 && !removeShown
                                            Layout.preferredWidth: 46
                                            Layout.rightMargin: 6
                                            horizontalAlignment: Text.AlignRight
                                            text: dur
                                            font.pixelSize: 12
                                            color: win.cMuted
                                        }
                                    }
                                }

                                Component {
                                    id: trackGridCardComp
                                    ColumnLayout {
                                        spacing: 6
                                        Rectangle {
                                            Layout.fillWidth: true
                                            Layout.fillHeight: true
                                            radius: 10
                                            color: win.cPrimaryCont
                                            clip: true
                                            Image {
                                                id: _roundedThumb3G
                                                visible: false
                                                layer.enabled: true
                                                anchors.fill: parent
                                                source: trkDel.modelData.thumb || ""
                                                sourceSize: Qt.size(220, 220)
                                                fillMode: Image.PreserveAspectCrop
                                                asynchronous: true
                                            }
                                            Rectangle {
                                                id: _roundedThumb3GMask
                                                anchors.fill: parent
                                                radius: 10
                                                visible: false
                                                layer.enabled: true
                                                antialiasing: true
                                                layer.smooth: true
                                            }
                                            MultiEffect {
                                                anchors.fill: parent
                                                anchors.margins: 1
                                                source: _roundedThumb3G
                                                maskEnabled: true
                                                maskSource: _roundedThumb3GMask
                                                maskThresholdMin: 0.5
                                                maskSpreadAtMin: 0.1
                                            }
                                            Rectangle {
                                                anchors.fill: parent
                                                radius: parent.radius
                                                color: "transparent"
                                                antialiasing: true
                                                border.width: 1.5
                                                border.color: Qt.rgba(win.cPrimary.r, win.cPrimary.g, win.cPrimary.b, 0.60)
                                            }
                                        }
                                        ColumnLayout {
                                            Layout.fillWidth: true
                                            spacing: 1
                                            Text {
                                                text: trkDel.modelData.title
                                                font.pixelSize: 12
                                                font.weight: Font.DemiBold
                                                color: win.cOnSurface
                                                elide: Text.ElideRight
                                                Layout.fillWidth: true
                                            }
                                            Text {
                                                text: trkDel.modelData.artist
                                                font.pixelSize: 11
                                                color: win.cMuted
                                                elide: Text.ElideRight
                                                Layout.fillWidth: true
                                            }
                                        }
                                    }
                                }

                                MouseArea {
                                    id: tma
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    acceptedButtons: Qt.LeftButton | Qt.RightButton
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: (mouse) => {
                                        if (mouse.button === Qt.RightButton) {
                                            trackContextMenu.openFor(trkDel.modelData, tma, mouse.x, mouse.y)
                                        } else {
                                            const item = trkDel.modelData
                                            if (item && !item.videoId) {
                                                if (item.resultType === "artist" && (item.browseId || item.artistId)) {
                                                    music.open_artist(item.browseId || item.artistId, item.title || "")
                                                    return
                                                }
                                                if (item.resultType === "album" && (item.browseId || item.albumId)) {
                                                    music.open_album(item.browseId || item.albumId, item.title || "")
                                                    return
                                                }
                                                if (item.playlistId) {
                                                    music.open_playlist(item.playlistId, item.title || "Playlist")
                                                    return
                                                }
                                            }
                                            music.play_list_item(trackGrid.filteredTracks, trkDel.index)
                                        }
                                    }
                                }

                                Rectangle {
                                    visible: !!(trkDel.modelData.setVideoId && music.currentPlaylistId) && (tma.containsMouse || rmMa.containsMouse)
                                    width: 26
                                    height: 26
                                    radius: 13
                                    z: 2
                                    anchors.right: parent.right
                                    anchors.rightMargin: trackGrid.isGrid ? 12 : 8
                                    anchors.top: trackGrid.isGrid ? parent.top : undefined
                                    anchors.topMargin: trackGrid.isGrid ? 12 : 0
                                    anchors.verticalCenter: trackGrid.isGrid ? undefined : parent.verticalCenter
                                    color: rmMa.containsMouse ? win.cPrimaryCont : win.cSurfaceHigh

                                    Text {
                                        anchors.centerIn: parent
                                        text: "✕"
                                        font.pixelSize: 12
                                        color: rmMa.containsMouse ? win.cOnSurface : win.cMuted
                                    }

                                    MouseArea {
                                        id: rmMa
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: (mouse) => {
                                            mouse.accepted = true
                                            music.remove_from_playlist(music.currentPlaylistId, trkDel.modelData.videoId, trkDel.modelData.setVideoId)
                                        }
                                    }
                                }
                            }
                        }
                    }

                    // ALBUM DETAIL VIEW (Material 3 Hero + Track List)
                    ScrollView {
                        id: albumScroll
                        visible: win.showAlbum && !win.showSettings
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        contentWidth: availableWidth
                        background: Item {}
                        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AlwaysOff }
                        FastWheel { flickable: albumScroll.contentItem }

                        ColumnLayout {
                            width: albumScroll.availableWidth
                            spacing: 16

                            // Hero Card
                            Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: albumHeroRow.implicitHeight + 36
                                radius: 20
                                color: win.cSurface

                                RowLayout {
                                    id: albumHeroRow
                                    anchors.fill: parent
                                    anchors.margins: 18
                                    spacing: 18

                                    Rectangle {
                                        Layout.preferredWidth: 136
                                        Layout.preferredHeight: 136
                                        radius: 14
                                        color: win.cPrimaryCont
                                        clip: true
                                        Image {
                                            id: albumHeroImg
                                            visible: false
                                            layer.enabled: true
                                            anchors.fill: parent
                                            source: (music.albumDetail && music.albumDetail.thumb) ? music.albumDetail.thumb : ""
                                            sourceSize: Qt.size(272, 272)
                                            fillMode: Image.PreserveAspectCrop
                                            asynchronous: true
                                        }
                                        Rectangle {
                                            id: albumHeroMask
                                            anchors.fill: parent
                                            radius: 14
                                            visible: false
                                            layer.enabled: true
                                            antialiasing: true
                                            layer.smooth: true
                                        }
                                        MultiEffect {
                                            anchors.fill: parent
                                            anchors.margins: 1
                                            source: albumHeroImg
                                            maskEnabled: true
                                            maskSource: albumHeroMask
                                            maskThresholdMin: 0.5
                                            maskSpreadAtMin: 0.1
                                        }
                                        Rectangle {
                                            anchors.fill: parent
                                            radius: parent.radius
                                            color: "transparent"
                                            antialiasing: true
                                            border.width: 1.5
                                            border.color: Qt.rgba(win.cPrimary.r, win.cPrimary.g, win.cPrimary.b, 0.55)
                                        }
                                    }

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        Layout.alignment: Qt.AlignVCenter
                                        spacing: 6

                                        Text {
                                            text: "ALBUM"
                                            font.pixelSize: 10
                                            font.bold: true
                                            color: win.cPrimary
                                        }

                                        Text {
                                            Layout.fillWidth: true
                                            text: (music.albumDetail && music.albumDetail.title) ? music.albumDetail.title : "Album"
                                            font.pixelSize: 22
                                            font.bold: true
                                            color: win.cOnSurface
                                            elide: Text.ElideRight
                                        }

                                        Text {
                                            Layout.fillWidth: true
                                            text: (music.albumDetail && music.albumDetail.artist) ? music.albumDetail.artist : ""
                                            font.pixelSize: 13
                                            font.weight: Font.Medium
                                            color: albumHeroArtistMa.containsMouse ? win.cPrimary : win.cOnSurface
                                            font.underline: albumHeroArtistMa.containsMouse
                                            elide: Text.ElideRight
                                            MouseArea {
                                                id: albumHeroArtistMa
                                                anchors.fill: parent
                                                hoverEnabled: true
                                                cursorShape: Qt.PointingHandCursor
                                                onClicked: {
                                                    const ad = music.albumDetail
                                                    if (ad && ad.artistId) music.open_artist(ad.artistId, ad.artist || "")
                                                    else if (ad && ad.artist) music.open_artist_by_name(ad.artist)
                                                }
                                            }
                                        }

                                        Text {
                                            Layout.fillWidth: true
                                            text: {
                                                const ad = music.albumDetail || {}
                                                let parts = []
                                                if (ad.year) parts.push(ad.year)
                                                if (ad.trackCount) parts.push(ad.trackCount + " tracks")
                                                if (ad.duration) parts.push(ad.duration)
                                                return parts.join(" • ")
                                            }
                                            font.pixelSize: 12
                                            color: win.cMuted
                                            elide: Text.ElideRight
                                        }

                                        RowLayout {
                                            Layout.topMargin: 6
                                            spacing: 10

                                            Rectangle {
                                                Layout.preferredWidth: 96
                                                Layout.preferredHeight: 36
                                                radius: 18
                                                color: win.cPrimary
                                                opacity: albumPlayMa.containsMouse ? 0.90 : 1.0
                                                Text {
                                                    anchors.centerIn: parent
                                                    text: "▶  Play"
                                                    font.pixelSize: 13
                                                    font.weight: Font.DemiBold
                                                    color: win.cOnPrimary
                                                }
                                                MouseArea {
                                                    id: albumPlayMa
                                                    anchors.fill: parent
                                                    hoverEnabled: true
                                                    cursorShape: Qt.PointingHandCursor
                                                    onClicked: {
                                                        const tr = (music.albumDetail && music.albumDetail.tracks) ? music.albumDetail.tracks : []
                                                        if (tr.length > 0) music.play_list_item(tr, 0)
                                                    }
                                                }
                                            }

                                            Rectangle {
                                                Layout.preferredWidth: 98
                                                Layout.preferredHeight: 36
                                                radius: 18
                                                color: albumShufMa.containsMouse ? win.cPrimaryCont : win.cSurfaceHigh
                                                Behavior on color { ColorAnimation { duration: 150 } }
                                                Text {
                                                    anchors.centerIn: parent
                                                    text: "Shuffle"
                                                    font.pixelSize: 13
                                                    font.weight: Font.Medium
                                                    color: win.cOnSurface
                                                }
                                                MouseArea {
                                                    id: albumShufMa
                                                    anchors.fill: parent
                                                    hoverEnabled: true
                                                    cursorShape: Qt.PointingHandCursor
                                                    onClicked: {
                                                        const tr = (music.albumDetail && music.albumDetail.tracks) ? music.albumDetail.tracks : []
                                                        if (tr.length > 0) music.play_list_shuffled(tr)
                                                    }
                                                }
                                            }
                                        }
                                    }
                                }
                            }

                            // Album Track Rows
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 4
                                Repeater {
                                    model: (music.albumDetail && music.albumDetail.tracks) ? music.albumDetail.tracks : []
                                    delegate: Rectangle {
                                        required property var modelData
                                        required property int index
                                        Layout.fillWidth: true
                                        Layout.preferredHeight: 54
                                        radius: 14
                                        color: alRowMa.containsMouse ? win.cSurfaceHigh : win.cSurface
                                        Behavior on color { ColorAnimation { duration: 150 } }

                                        RowLayout {
                                            anchors.fill: parent
                                            anchors.leftMargin: 12
                                            anchors.rightMargin: 14
                                            spacing: 12

                                            Text {
                                                Layout.preferredWidth: 24
                                                horizontalAlignment: Text.AlignHCenter
                                                text: index + 1
                                                font.pixelSize: 12
                                                color: win.cMuted
                                            }

                                            ColumnLayout {
                                                Layout.fillWidth: true
                                                spacing: 1
                                                Text {
                                                    Layout.fillWidth: true
                                                    text: modelData.title
                                                    font.pixelSize: 13
                                                    font.weight: Font.DemiBold
                                                    color: win.cOnSurface
                                                    elide: Text.ElideRight
                                                }
                                                Text {
                                                    Layout.fillWidth: true
                                                    text: modelData.artist
                                                    font.pixelSize: 11
                                                    color: win.cMuted
                                                    elide: Text.ElideRight
                                                }
                                            }

                                            Text {
                                                text: String(modelData.duration || "")
                                                font.pixelSize: 12
                                                color: win.cMuted
                                            }
                                        }

                                        MouseArea {
                                            id: alRowMa
                                            anchors.fill: parent
                                            hoverEnabled: true
                                            acceptedButtons: Qt.LeftButton | Qt.RightButton
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: (mouse) => {
                                                if (mouse.button === Qt.RightButton) {
                                                    trackContextMenu.openFor(modelData, alRowMa, mouse.x, mouse.y)
                                                } else {
                                                    music.play_list_item(music.albumDetail.tracks, index)
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                            Item { Layout.preferredHeight: 16 }
                        }
                    }

                    // ARTIST DETAIL VIEW (Material 3 Hero + Top Songs + Albums & Singles)
                    ScrollView {
                        id: artistScroll
                        visible: win.showArtist && !win.showSettings
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        contentWidth: availableWidth
                        background: Item {}
                        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AlwaysOff }
                        FastWheel { flickable: artistScroll.contentItem }

                        ColumnLayout {
                            width: artistScroll.availableWidth
                            spacing: 18

                            // Artist Hero Card
                            Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: artistHeroRow.implicitHeight + 36
                                radius: 20
                                color: win.cSurface

                                RowLayout {
                                    id: artistHeroRow
                                    anchors.fill: parent
                                    anchors.margins: 18
                                    spacing: 18

                                    Rectangle {
                                        Layout.preferredWidth: 124
                                        Layout.preferredHeight: 124
                                        radius: 62
                                        color: win.cPrimaryCont
                                        clip: true
                                        Image {
                                            id: artistHeroImg
                                            visible: false
                                            layer.enabled: true
                                            anchors.fill: parent
                                            source: (music.artistDetail && music.artistDetail.thumb) ? music.artistDetail.thumb : ""
                                            sourceSize: Qt.size(256, 256)
                                            fillMode: Image.PreserveAspectCrop
                                            asynchronous: true
                                        }
                                        Rectangle {
                                            id: artistHeroMask
                                            anchors.fill: parent
                                            radius: 62
                                            visible: false
                                            layer.enabled: true
                                            antialiasing: true
                                            layer.smooth: true
                                        }
                                        MultiEffect {
                                            anchors.fill: parent
                                            anchors.margins: 1
                                            source: artistHeroImg
                                            maskEnabled: true
                                            maskSource: artistHeroMask
                                            maskThresholdMin: 0.5
                                            maskSpreadAtMin: 0.1
                                        }
                                        Rectangle {
                                            anchors.fill: parent
                                            radius: 62
                                            color: "transparent"
                                            antialiasing: true
                                            border.width: 2
                                            border.color: Qt.rgba(win.cPrimary.r, win.cPrimary.g, win.cPrimary.b, 0.55)
                                        }
                                    }

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        Layout.alignment: Qt.AlignVCenter
                                        spacing: 5

                                        Text {
                                            text: "ARTIST"
                                            font.pixelSize: 10
                                            font.bold: true
                                            color: win.cPrimary
                                        }

                                        Text {
                                            Layout.fillWidth: true
                                            text: (music.artistDetail && music.artistDetail.name) ? music.artistDetail.name : "Artist"
                                            font.pixelSize: 24
                                            font.bold: true
                                            color: win.cOnSurface
                                            elide: Text.ElideRight
                                        }

                                        Text {
                                            visible: text.length > 0
                                            text: (music.artistDetail && music.artistDetail.subscribers) ? (music.artistDetail.subscribers + " subscribers") : ""
                                            font.pixelSize: 12
                                            color: win.cMuted
                                        }

                                        Text {
                                            Layout.fillWidth: true
                                            visible: text.length > 0
                                            text: (music.artistDetail && music.artistDetail.description) ? music.artistDetail.description : ""
                                            font.pixelSize: 12
                                            color: win.cMuted
                                            maximumLineCount: 2
                                            elide: Text.ElideRight
                                            wrapMode: Text.WordWrap
                                        }

                                        Rectangle {
                                            Layout.topMargin: 6
                                            Layout.preferredWidth: 144
                                            Layout.preferredHeight: 36
                                            radius: 18
                                            color: win.cPrimary
                                            opacity: artPlayMa.containsMouse ? 0.90 : 1.0
                                            Text {
                                                anchors.centerIn: parent
                                                text: "▶  Play Top Songs"
                                                font.pixelSize: 13
                                                font.weight: Font.DemiBold
                                                color: win.cOnPrimary
                                            }
                                            MouseArea {
                                                id: artPlayMa
                                                anchors.fill: parent
                                                hoverEnabled: true
                                                cursorShape: Qt.PointingHandCursor
                                                onClicked: {
                                                    const ts = (music.artistDetail && music.artistDetail.topSongs) ? music.artistDetail.topSongs : []
                                                    if (ts.length > 0) music.play_list_item(ts, 0)
                                                }
                                            }
                                        }
                                    }
                                }
                            }

                            // Top Songs
                            Text {
                                visible: !!(music.artistDetail && music.artistDetail.topSongs && music.artistDetail.topSongs.length > 0)
                                text: "Top Songs"
                                font.pixelSize: 17
                                font.bold: true
                                color: win.cOnSurface
                            }

                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 4
                                Repeater {
                                    model: (music.artistDetail && music.artistDetail.topSongs) ? music.artistDetail.topSongs : []
                                    delegate: Rectangle {
                                        required property var modelData
                                        required property int index
                                        Layout.fillWidth: true
                                        Layout.preferredHeight: 56
                                        radius: 14
                                        color: tsRowMa.containsMouse ? win.cSurfaceHigh : win.cSurface
                                        Behavior on color { ColorAnimation { duration: 150 } }

                                        RowLayout {
                                            anchors.fill: parent
                                            anchors.leftMargin: 10
                                            anchors.rightMargin: 14
                                            spacing: 10

                                            Text {
                                                Layout.preferredWidth: 22
                                                horizontalAlignment: Text.AlignHCenter
                                                text: index + 1
                                                font.pixelSize: 11
                                                color: win.cMuted
                                            }

                                            Rectangle {
                                                Layout.preferredWidth: 38
                                                Layout.preferredHeight: 38
                                                radius: 8
                                                color: win.cPrimaryCont
                                                clip: true
                                                Image {
                                                    anchors.fill: parent
                                                    source: modelData.thumb || ""
                                                    sourceSize: Qt.size(96, 96)
                                                    fillMode: Image.PreserveAspectCrop
                                                    asynchronous: true
                                                }
                                            }

                                            ColumnLayout {
                                                Layout.fillWidth: true
                                                spacing: 1
                                                Text {
                                                    Layout.fillWidth: true
                                                    text: modelData.title
                                                    font.pixelSize: 13
                                                    font.weight: Font.DemiBold
                                                    color: win.cOnSurface
                                                    elide: Text.ElideRight
                                                }
                                                Text {
                                                    Layout.fillWidth: true
                                                    text: modelData.album || modelData.artist
                                                    font.pixelSize: 11
                                                    color: win.cMuted
                                                    elide: Text.ElideRight
                                                }
                                            }

                                            Text {
                                                text: String(modelData.duration || "")
                                                font.pixelSize: 12
                                                color: win.cMuted
                                            }
                                        }

                                        MouseArea {
                                            id: tsRowMa
                                            anchors.fill: parent
                                            hoverEnabled: true
                                            acceptedButtons: Qt.LeftButton | Qt.RightButton
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: (mouse) => {
                                                if (mouse.button === Qt.RightButton) {
                                                    trackContextMenu.openFor(modelData, tsRowMa, mouse.x, mouse.y)
                                                } else {
                                                    music.play_list_item(music.artistDetail.topSongs, index)
                                                }
                                            }
                                        }
                                    }
                                }
                            }

                            // Albums & Singles (Horizontal Shelf)
                            Text {
                                visible: !!(music.artistDetail && music.artistDetail.albums && music.artistDetail.albums.length > 0)
                                text: "Albums & Singles"
                                font.pixelSize: 17
                                font.bold: true
                                color: win.cOnSurface
                                Layout.topMargin: 4
                            }

                            ListView {
                                visible: !!(music.artistDetail && music.artistDetail.albums && music.artistDetail.albums.length > 0)
                                Layout.fillWidth: true
                                Layout.preferredHeight: 184
                                orientation: ListView.Horizontal
                                clip: true
                                spacing: 12
                                boundsBehavior: Flickable.StopAtBounds
                                model: (music.artistDetail && music.artistDetail.albums) ? music.artistDetail.albums : []
                                ScrollBar.horizontal: ScrollBar { policy: ScrollBar.AlwaysOff }

                                delegate: Rectangle {
                                    required property var modelData
                                    width: 140
                                    height: 180
                                    radius: 14
                                    color: artAlbMa.containsMouse ? win.cSurfaceHigh : win.cSurface
                                    Behavior on color { ColorAnimation { duration: 180 } }

                                    Column {
                                        anchors.fill: parent
                                        anchors.margins: 8
                                        spacing: 6

                                        Rectangle {
                                            width: 124
                                            height: 124
                                            radius: 10
                                            color: win.cPrimaryCont
                                            clip: true
                                            Image {
                                                anchors.fill: parent
                                                source: modelData.thumb || ""
                                                sourceSize: Qt.size(200, 200)
                                                fillMode: Image.PreserveAspectCrop
                                                asynchronous: true
                                            }
                                        }
                                        Text {
                                            width: 124
                                            text: modelData.title
                                            font.pixelSize: 12
                                            font.weight: Font.DemiBold
                                            color: win.cOnSurface
                                            elide: Text.ElideRight
                                        }
                                        Text {
                                            width: 124
                                            text: modelData.year ? (modelData.type + " • " + modelData.year) : modelData.type
                                            font.pixelSize: 10
                                            color: win.cMuted
                                            elide: Text.ElideRight
                                        }
                                    }

                                    MouseArea {
                                        id: artAlbMa
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: music.open_album(modelData.browseId, modelData.title)
                                    }
                                }
                            }
                            Item { Layout.preferredHeight: 16 }
                        }
                    }
                }

            }

            // RIGHT PANEL: Now Playing + Up Next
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
                        Layout.preferredHeight: 280
                        radius: 14
                        color: win.cPrimaryCont
                        clip: true
                        Image {
                            id: nowPlayingImg
                            anchors.fill: parent
                            visible: false
                            layer.enabled: true
                            source: {
                                const u = music.currentTrack.thumb || "";
                                return u.replace(/=(w\d+-h\d+|s\d+)([^&?]*)$/, "=w512-h512$2");
                            }
                            fillMode: Image.PreserveAspectCrop
                            smooth: true
                            mipmap: true
                            asynchronous: true
                            cache: true
                            sourceSize: Qt.size(
                                Math.max(512, Math.round(width * 2)),
                                Math.max(512, Math.round(height * 2))
                            )
                        }

                        Rectangle {
                            id: nowPlayingMask
                            anchors.fill: parent
                            anchors.margins: 1
                            radius: parent.radius - 1
                            visible: false
                            layer.enabled: true
                            antialiasing: true
                            layer.smooth: true
                        }

                        MultiEffect {
                            anchors.fill: parent
                            anchors.margins: 1
                            source: nowPlayingImg
                            maskEnabled: true
                            maskSource: nowPlayingMask
                            maskThresholdMin: 0.5
                            maskSpreadAtMin: 0.1
                        }

                        Rectangle {
                            anchors.fill: parent
                            radius: parent.radius
                            color: "transparent"
                            antialiasing: true
                            border.width: 1.5
                            border.color: Qt.rgba(win.cPrimary.r, win.cPrimary.g, win.cPrimary.b, 0.60)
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
                        color: npArtistMa.containsMouse ? win.cPrimary : win.cMuted
                        font.underline: npArtistMa.containsMouse
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                        MouseArea {
                            id: npArtistMa
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: win.openTrackArtist(music.currentTrack)
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 1
                        color: win.cSurfaceHigh
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6
                        Text {
                            text: win.showLyrics ? "Lyrics" : "Up Next"
                            font.pixelSize: 13
                            font.bold: true
                            color: win.cOnSurface
                            Layout.fillWidth: true
                        }
                        Rectangle {
                            visible: !win.showLyrics && music.queue.length > 1
                            Layout.preferredWidth: clearQLbl.implicitWidth + 16
                            Layout.preferredHeight: 22
                            radius: 11
                            color: clearQMa.containsMouse ? win.cSurfaceHigh : "transparent"
                            Behavior on color { ColorAnimation { duration: 150 } }
                            Text {
                                id: clearQLbl
                                anchors.centerIn: parent
                                text: "Clear"
                                font.pixelSize: 11
                                color: clearQMa.containsMouse ? win.cOnSurface : win.cMuted
                            }
                            MouseArea {
                                id: clearQMa
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: music.clear_queue()
                            }
                        }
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
                                syncedList.currentIndex = activeIdx
                            }
                        }

                        ListView {
                            id: syncedList
                            anchors.fill: parent
                            visible: lyricsContainer.hasSynced
                            clip: true
                            spacing: 10
                            model: lyricsContainer.hasSynced ? music.lyricsLines : []
                            highlightMoveDuration: 70
                            preferredHighlightBegin: height * 0.42
                            preferredHighlightEnd: height * 0.58
                            highlightRangeMode: ListView.StrictlyEnforceRange
                            snapMode: ListView.NoSnap
                            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AlwaysOff }
                            FastWheel {}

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

                                Behavior on color { ColorAnimation { duration: 200 } }
                                Behavior on scale { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }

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

                                    Behavior on opacity { NumberAnimation { duration: 200 } }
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
                            FastWheel {}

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
                        property int dragFromIdx: -1
                        property int dragToIdx: -1
                        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AlwaysOff }
                        FastWheel {}

                        delegate: Rectangle {
                            id: qDel
                            required property var modelData
                            required property int index
                            width: qList.width
                            height: 46
                            radius: 10
                            readonly property bool isBeingDragged: qList.dragFromIdx === index
                            readonly property bool isDropTarget: qList.dragFromIdx !== -1 && qList.dragToIdx === index && qList.dragFromIdx !== index
                            opacity: isBeingDragged ? 0.55 : 1.0
                            color: index === music.queueIndex ? win.cPrimaryCont : (qma.containsMouse ? win.cSurfaceHigh : "transparent")
                            Behavior on opacity { NumberAnimation { duration: 120 } }

                            Rectangle {
                                visible: qDel.isDropTarget
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.top: qList.dragFromIdx > index ? parent.top : undefined
                                anchors.bottom: qList.dragFromIdx < index ? parent.bottom : undefined
                                height: 2
                                radius: 1
                                color: win.cPrimary
                                z: 5
                            }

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
                                        id: _roundedThumb4
                                        visible: false
                                        layer.enabled: true
                                        anchors.fill: parent
                                        source: modelData.thumb || ""
                                        sourceSize: Qt.size(96, 96)
                                        fillMode: Image.PreserveAspectCrop
                                        asynchronous: true
                                    }
                                    Rectangle {
                                        id: _roundedThumb4Mask
                                        anchors.fill: parent
                                        radius: 7
                                        visible: false
                                        layer.enabled: true
                                                antialiasing: true
                                                layer.smooth: true
                                    }
                                    MultiEffect {
                                        anchors.fill: parent
                                            anchors.margins: 1
                                        source: _roundedThumb4
                                        maskEnabled: true
                                        maskSource: _roundedThumb4Mask
                                        maskThresholdMin: 0.5
                                        maskSpreadAtMin: 0.1
                                    }

                                    Rectangle {

                                        anchors.fill: parent

                                        radius: parent.radius

                                        color: "transparent"

                                        antialiasing: true

                                        border.width: 1.5

                                        border.color: Qt.rgba(win.cPrimary.r, win.cPrimary.g, win.cPrimary.b, 0.60)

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
                                preventStealing: dragging
                                property real pressY: 0
                                property bool dragging: false
                                cursorShape: dragging ? Qt.ClosedHandCursor : Qt.PointingHandCursor
                                onPressed: (mouse) => {
                                    pressY = mouse.y
                                    dragging = false
                                }
                                onPositionChanged: (mouse) => {
                                    if (!(mouse.buttons & Qt.LeftButton)) return
                                    if (!dragging && Math.abs(mouse.y - pressY) > 6) {
                                        dragging = true
                                        qList.dragFromIdx = index
                                        qList.dragToIdx = index
                                    }
                                    if (dragging) {
                                        const pt = qma.mapToItem(qList, mouse.x, mouse.y)
                                        const step = 50
                                        const target = Math.max(0, Math.min(qList.count - 1, Math.floor((pt.y + qList.contentY) / step)))
                                        qList.dragToIdx = target
                                    }
                                }
                                onReleased: {
                                    if (dragging) {
                                        const fromI = qList.dragFromIdx
                                        const toI = qList.dragToIdx
                                        qList.dragFromIdx = -1
                                        qList.dragToIdx = -1
                                        dragging = false
                                        if (fromI !== -1 && toI !== -1 && fromI !== toI) {
                                            music.move_queue_item(fromI, toI)
                                        }
                                    } else {
                                        music.play_queue_index(index)
                                    }
                                }
                                onCanceled: {
                                    qList.dragFromIdx = -1
                                    qList.dragToIdx = -1
                                    dragging = false
                                }
                            }

                            Rectangle {
                                visible: (qma.containsMouse || qRmMa.containsMouse) && index !== music.queueIndex
                                width: 22
                                height: 22
                                radius: 11
                                z: 2
                                anchors.right: parent.right
                                anchors.rightMargin: 6
                                anchors.verticalCenter: parent.verticalCenter
                                color: qRmMa.containsMouse ? win.cPrimaryCont : win.cSurfaceHigh
                                Text {
                                    anchors.centerIn: parent
                                    text: "✕"
                                    font.pixelSize: 10
                                    color: qRmMa.containsMouse ? win.cOnSurface : win.cMuted
                                }
                                MouseArea {
                                    id: qRmMa
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: (mouse) => {
                                        mouse.accepted = true
                                        music.remove_from_queue(index)
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        // BOTTOM PLAYER BAR (with nest-style wavy progress bar)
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

                // Top: Elapsed + Wavy Bar (nest style) + Total Duration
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
                        Layout.preferredHeight: 26
                        property bool holdingSeek: false
                        property real progress: (waveSeekMa.dragging || holdingSeek) ? waveSeekMa.dragRatio : (music.duration > 0 ? Math.min(1, music.position / music.duration) : 0)
                        Connections {
                            target: music
                            function onPositionChanged() {
                                if (waveBar.holdingSeek && music.duration > 0) {
                                    var cur = music.position / music.duration
                                    if (Math.abs(cur - waveSeekMa.dragRatio) < 0.04) {
                                        waveBar.holdingSeek = false
                                    }
                                }
                            }
                        }
                        Behavior on progress {
                            enabled: false
                        }

                        Item {
                            id: waveCanvas
                            anchors.fill: parent
                            clip: true

                            readonly property string styleMode: (typeof win !== "undefined" && (win.progressStyle === "line" || win.progressStyle === "bars")) ? win.progressStyle : "wave"
                            property real p: waveBar.progress
                            property color colActive: win.cPrimary
                            property color colTrack: win.cSurfaceHigh
                            property real phase: 0
                            property real amp: (music.isPlaying && waveCanvas.styleMode === "wave") ? 4.2 : 0
                            readonly property real mid: height / 2
                            readonly property real splitX: width * p
                            readonly property real gap: 6
                            readonly property real handleX: Math.max(6, Math.min(width - 6, splitX))
                            readonly property real waveEnd: handleX - gap
                            readonly property real trackStart: handleX + gap

                            Behavior on amp { NumberAnimation { duration: 250; easing.type: Easing.InOutQuad } }
                            NumberAnimation on phase {
                                from: 0
                                to: Math.PI * 2
                                duration: 2000
                                loops: Animation.Infinite
                                running: music.isPlaying && waveCanvas.visible && waveCanvas.styleMode === "wave"
                            }

                            // Remaining portion (flat track + end dot on the right)
                            Item {
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.verticalCenter: parent.verticalCenter
                                height: parent.height
                                visible: waveCanvas.styleMode !== "bars" && waveCanvas.trackStart < waveCanvas.width - 4

                                Rectangle {
                                    x: waveCanvas.trackStart
                                    anchors.verticalCenter: parent.verticalCenter
                                    width: Math.max(0, parent.width - waveCanvas.trackStart - 2)
                                    height: 4.5
                                    radius: height / 2
                                    color: waveCanvas.colTrack
                                }

                                Rectangle {
                                    anchors.right: parent.right
                                    anchors.rightMargin: 1
                                    anchors.verticalCenter: parent.verticalCenter
                                    width: 4
                                    height: 4
                                    radius: 2
                                    color: waveCanvas.colActive
                                }
                            }

                            // Elapsed portion: "wave" -> HEAD Shape wiggle, "line"/"eq" -> straight line
                            Shape {
                                id: waveShape
                                x: 0
                                y: 0
                                width: Math.max(0, waveCanvas.waveEnd)
                                height: waveCanvas.height
                                preferredRendererType: Shape.CurveRenderer
                                visible: (waveCanvas.styleMode === "wave" || waveCanvas.styleMode === "line") && waveCanvas.waveEnd > 14

                                ShapePath {
                                    fillColor: "transparent"
                                    strokeColor: waveCanvas.colActive
                                    strokeWidth: 4.0
                                    capStyle: ShapePath.RoundCap
                                    joinStyle: ShapePath.RoundJoin

                                    PathSvg {
                                        path: {
                                            const lw = 4.0;
                                            const pad = lw * 0.5 + 2.0;
                                            const xStart = pad;
                                            const xEnd = waveShape.width - pad;
                                            const span = xEnd - xStart;
                                            if (span <= 12)
                                                return "";

                                            const midY = waveCanvas.mid;
                                            if (waveCanvas.styleMode !== "wave") {
                                                return `M ${xStart.toFixed(2)},${midY.toFixed(2)} L ${xEnd.toFixed(2)},${midY.toFixed(2)}`;
                                            }

                                            const wl = 36.0;
                                            const k = (Math.PI * 2) / wl;
                                            const baseAmp = Math.min(waveCanvas.amp, (waveCanvas.height - lw) * 0.42);
                                            const taperLen = Math.min(18.0, span * 0.16);

                                            let d = `M ${xStart.toFixed(2)},${midY.toFixed(2)} `;
                                            const step = 2.0;
                                            for (let x = xStart + step; x < xEnd; x += step) {
                                                const edge = Math.min(
                                                    (x - xStart) / taperLen,
                                                    (xEnd - x) / taperLen
                                                );
                                                const t = Math.max(0, Math.min(1, edge));
                                                const env = t * t * (3 - 2 * t);
                                                const y = midY + Math.sin(x * k - waveCanvas.phase) * baseAmp * env;
                                                d += `L ${x.toFixed(2)},${y.toFixed(2)} `;
                                            }
                                            d += `L ${xEnd.toFixed(2)},${midY.toFixed(2)}`;
                                            return d;
                                        }
                                    }
                                }
                            }

                            // "bars" mode: Bottom-aligned GPU Equalizer bars
                            Item {
                                id: barsCanvas
                                anchors.fill: parent
                                visible: waveCanvas.styleMode === "bars"
                                property real barPhase: 0
                                readonly property real barW: 4.0
                                readonly property real gap: 3.0
                                readonly property real stepX: barW + gap
                                readonly property int barCount: Math.max(16, Math.floor((width + gap) / stepX))
                                readonly property real totalW: barCount * barW + (barCount - 1) * gap
                                readonly property real offsetX: (width - totalW) * 0.5
                                readonly property real activeX: width * Math.max(0, Math.min(1, waveCanvas.p))
                                readonly property int passedCount: Math.max(1, Math.min(barCount, Math.floor((activeX - offsetX) / stepX) + 1))
                                readonly property real maxH: Math.max(14, height - 2)

                                Timer {
                                    interval: 80
                                    running: barsCanvas.visible && music.isPlaying && !music.spectrumActive
                                    repeat: true
                                    onTriggered: barsCanvas.barPhase += 0.34
                                }

                                Repeater {
                                    model: barsCanvas.visible ? barsCanvas.barCount : 0
                                    Rectangle {
                                        required property int index
                                        readonly property real bx: barsCanvas.offsetX + index * barsCanvas.stepX
                                        readonly property bool passed: (bx + width * 0.5) <= barsCanvas.activeX
                                        readonly property real eqEnergy: {
                                            if (music.spectrumActive && music.spectrumBands && music.spectrumBands.length > 0) {
                                                const bands = music.spectrumBands
                                                const n = bands.length
                                                const span = Math.max(1, barsCanvas.passedCount - 1)
                                                const pos = (barsCanvas.passedCount > 1) ? Math.min(n - 1, index * (n - 1) / span) : 0
                                                const i0 = Math.floor(pos)
                                                const i1 = Math.min(n - 1, i0 + 1)
                                                const frac = pos - i0
                                                const v = Number(bands[i0] || 0) * (1 - frac) + Number(bands[i1] || 0) * frac
                                                return 0.12 + 0.88 * Math.max(0, Math.min(1, v))
                                            }
                                            const ph = barsCanvas.barPhase
                                            const w1 = 0.5 + 0.5 * Math.sin(ph * 1.15 + index * 0.55)
                                            const w2 = 0.5 + 0.5 * Math.sin(ph * 2.05 - index * 0.92 + 1.4)
                                            const w3 = 0.5 + 0.5 * Math.cos(ph * 0.72 + index * 0.27)
                                            return 0.22 + 0.78 * (0.48 * w1 + 0.34 * w2 + 0.18 * w3)
                                        }
                                        x: bx
                                        anchors.bottom: parent.bottom
                                        anchors.bottomMargin: 1
                                        width: barsCanvas.barW
                                        height: {
                                            if (!passed) return 3.0
                                            if (!music.isPlaying) return Math.max(4.0, barsCanvas.maxH * 0.20)
                                            return Math.max(3.5, barsCanvas.maxH * eqEnergy)
                                        }
                                        radius: 2
                                        color: {
                                            const c = passed ? waveCanvas.colActive : waveCanvas.colTrack
                                            return Qt.rgba(c.r, c.g, c.b, passed ? 0.95 : 0.32)
                                        }
                                        Behavior on height { NumberAnimation { duration: music.spectrumActive ? 42 : 110; easing.type: Easing.OutQuad } }
                                    }
                                }
                            }

                            // Vertical position handle
                            Rectangle {
                                visible: waveCanvas.styleMode !== "bars"
                                x: waveCanvas.handleX - width / 2
                                anchors.verticalCenter: parent.verticalCenter
                                width: 3.5
                                height: Math.min(parent.height - 4, 18)
                                radius: width / 2
                                color: waveCanvas.colActive
                            }
                        }

                        MouseArea {
                            id: waveSeekMa
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            preventStealing: true
                            property bool dragging: false
                            property real dragRatio: 0
                            onPressed: (mouse) => {
                                dragging = true
                                dragRatio = Math.max(0, Math.min(1, mouse.x / waveBar.width))
                            }
                            onPositionChanged: (mouse) => {
                                if (pressed) {
                                    dragRatio = Math.max(0, Math.min(1, mouse.x / waveBar.width))
                                }
                            }
                            onReleased: (mouse) => {
                                var r = Math.max(0, Math.min(1, mouse.x / waveBar.width))
                                dragRatio = r
                                waveBar.holdingSeek = true
                                if (!music.isPlaying) {
                                    music.toggle_play()
                                }
                                music.seek_ratio(r)
                                dragging = false
                            }
                            onCanceled: dragging = false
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

                // Bottom: Cover Art + Track Info + Controls + Volume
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
                            id: _roundedThumb5
                            visible: false
                            layer.enabled: true
                            anchors.fill: parent
                            source: music.currentTrack.thumb
                            sourceSize: Qt.size(96, 96)
                            fillMode: Image.PreserveAspectCrop
                            asynchronous: true
                        }
                        Rectangle {
                            id: _roundedThumb5Mask
                            anchors.fill: parent
                            radius: 10
                            visible: false
                            layer.enabled: true
                                                antialiasing: true
                                                layer.smooth: true
                        }
                        MultiEffect {
                            anchors.fill: parent
                                            anchors.margins: 1
                            source: _roundedThumb5
                            maskEnabled: true
                            maskSource: _roundedThumb5Mask
                            maskThresholdMin: 0.5
                            maskSpreadAtMin: 0.1
                        }

                        Rectangle {

                            anchors.fill: parent

                            radius: parent.radius

                            color: "transparent"

                            antialiasing: true

                            border.width: 1.5

                            border.color: Qt.rgba(win.cPrimary.r, win.cPrimary.g, win.cPrimary.b, 0.60)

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
                            NumberAnimation { target: heartBtn; property: "scale"; to: 1.32; duration: 150; easing.type: Easing.OutCubic }
                            NumberAnimation { target: heartBtn; property: "scale"; to: 1.0; duration: 200; easing.type: Easing.OutBack }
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
                        spacing: 14
                        // PREV (Vector - Rounded)
                        Rectangle {
                            Layout.preferredWidth: 34
                            Layout.preferredHeight: 34
                            radius: 17
                            color: prevMa.containsMouse ? Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.14)
                                                        : Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.06)
                            border.width: 1
                            border.color: prevMa.containsMouse ? Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.24)
                                                               : Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.12)
                            Behavior on color { ColorAnimation { duration: 140 } }
                            Behavior on border.color { ColorAnimation { duration: 140 } }

                            Image {
                                anchors.centerIn: parent
                                width: 16
                                height: 16
                                sourceSize: Qt.size(48, 48)
                                smooth: true
                                mipmap: true
                                property color c: win.cOnSurface
                                source: "data:image/svg+xml;utf8," + encodeURIComponent(
                                    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none">' +
                                    '<rect x="5" y="5" width="2.4" height="14" rx="1.2" fill="' + c + '"/>' +
                                    '<path d="M18.2 6.6L10 11.4a0.7 0.7 0 0 0 0 1.2l8.2 4.8c0.5 0.3 1.1-0.1 1.1-0.6V7.2c0-0.5-0.6-0.9-1.1-0.6z" fill="' + c + '" stroke="' + c + '" stroke-width="1" stroke-linejoin="round"/>' +
                                    '</svg>'
                                )
                            }
                            MouseArea {
                                id: prevMa
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: music.prev_track()
                            }
                        }

                        // PLAY / PAUSE (Vector - Rounded)
                        Rectangle {
                            Layout.preferredWidth: 42
                            Layout.preferredHeight: 42
                            radius: 21
                            color: win.cPrimary
                            Image {
                                anchors.centerIn: parent
                                anchors.horizontalCenterOffset: playing ? 0 : 1
                                width: 18
                                height: 18
                                sourceSize: Qt.size(54, 54)
                                smooth: true
                                mipmap: true
                                property bool playing: (typeof music !== "undefined" && music.isPlaying !== undefined) ? music.isPlaying : false
                                property color c: win.cOnPrimary
                                source: "data:image/svg+xml;utf8," + encodeURIComponent(
                                    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="' + c + '">' +
                                    (playing
                                        ? '<rect x="6" y="5" width="4" height="14" rx="1.5"/><rect x="14" y="5" width="4" height="14" rx="1.5"/>'
                                        : '<path d="M7.5 5.8l11 5.6a0.7 0.7 0 0 1 0 1.2l-11 5.6c-0.5 0.3-1-0.1-1-0.6V6.4c0-0.5 0.5-0.9 1-0.6z" stroke="' + c + '" stroke-width="1.2" stroke-linejoin="round"/>') +
                                    '</svg>'
                                )
                            }
                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: music.toggle_play()
                            }
                        }

                        // NEXT (Vector - Rounded)
                        Rectangle {
                            Layout.preferredWidth: 34
                            Layout.preferredHeight: 34
                            radius: 17
                            color: nextMa.containsMouse ? Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.14)
                                                        : Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.06)
                            border.width: 1
                            border.color: nextMa.containsMouse ? Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.24)
                                                               : Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.12)
                            Behavior on color { ColorAnimation { duration: 140 } }
                            Behavior on border.color { ColorAnimation { duration: 140 } }

                            Image {
                                anchors.centerIn: parent
                                width: 16
                                height: 16
                                sourceSize: Qt.size(48, 48)
                                smooth: true
                                mipmap: true
                                property color c: win.cOnSurface
                                source: "data:image/svg+xml;utf8," + encodeURIComponent(
                                    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none">' +
                                    '<path d="M5.8 6.6L14 11.4a0.7 0.7 0 0 1 0 1.2l-8.2 4.8c-0.5 0.3-1.1-0.1-1.1-0.6V7.2c0-0.5 0.6-0.9 1.1-0.6z" fill="' + c + '" stroke="' + c + '" stroke-width="1" stroke-linejoin="round"/>' +
                                    '<rect x="16.6" y="5" width="2.4" height="14" rx="1.2" fill="' + c + '"/>' +
                                    '</svg>'
                                )
                            }
                            MouseArea {
                                id: nextMa
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: music.next_track()
                            }
                        }
                    }


                    Item { Layout.fillWidth: true }

                    RowLayout {
                        spacing: 10
                        // VOLUME (Vector)

                        // Output Device Selector (Material 3 dialog trigger)
                        Item {
                            id: audioDevBtn
                            width: 24
                            height: 24

                            function isHeadphoneName(name) {
                                const n = (name || "").toLowerCase()
                                return n.indexOf("airpod") !== -1
                                    || n.indexOf("headphone") !== -1
                                    || n.indexOf("headset") !== -1
                                    || n.indexOf("earbud") !== -1
                                    || n.indexOf("buds") !== -1
                                    || n.indexOf("g435") !== -1
                                    || n.indexOf("bluetooth") !== -1
                                    || n.indexOf("bluez") !== -1
                            }

                            function activeDeviceName() {
                                const cur = music.currentAudioDeviceId
                                const arr = music.audioDevices || []
                                if (!cur) {
                                    for (let i = 0; i < arr.length; i++) {
                                        if ((arr[i].name || "").indexOf("(Default)") !== -1) return arr[i].name
                                    }
                                    return "System Default"
                                }
                                for (let i = 0; i < arr.length; i++) {
                                    if (arr[i].id === cur) return arr[i].name
                                }
                                return "System Default"
                            }

                            readonly property bool activeIsHeadphone: isHeadphoneName(activeDeviceName())

                            Rectangle {
                                anchors.fill: parent
                                radius: parent.width / 2
                                color: audioDeviceDialog.opened
                                    ? Qt.rgba(win.cPrimary.r, win.cPrimary.g, win.cPrimary.b, 0.16)
                                    : (devBtnMouse.containsMouse ? Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.08) : "transparent")
                                Behavior on color { ColorAnimation { duration: 140 } }
                            }

                            Item {
                                anchors.centerIn: parent
                                width: 18
                                height: 18
                                Image {
                                    anchors.fill: parent
                                    sourceSize: Qt.size(54, 54)
                                    smooth: true
                                    mipmap: true
                                    property color c: (audioDeviceDialog.opened || music.currentAudioDeviceId !== "") ? win.cPrimary : win.cMuted
                                    source: audioDevBtn.activeIsHeadphone
                                        ? "data:image/svg+xml;utf8," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="' + c + '" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M3 18v-6a9 9 0 0 1 18 0v6"/><path d="M21 19a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3z"/><path d="M3 19a2 2 0 0 0 2 2h1a2 2 0 0 0 2-2v-3a2 2 0 0 0-2-2H3z"/></svg>')
                                        : "data:image/svg+xml;utf8," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="' + c + '" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="2" width="16" height="20" rx="3"/><circle cx="12" cy="14" r="4"/><line x1="12" y1="6" x2="12.01" y2="6"/></svg>')
                                }
                            }

                            MouseArea {
                                id: devBtnMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    if (audioDeviceDialog.opened || audioDeviceDialog.visible) {
                                        audioDeviceDialog.close()
                                    } else if (Date.now() - audioDeviceDialog.lastClosedMs > 300) {
                                        audioDeviceDialog.openAnchored(audioDevBtn)
                                    }
                                }
                            }
                        }
                        Item {
                            Layout.preferredWidth: 18
                            Layout.preferredHeight: 18
                            Layout.alignment: Qt.AlignVCenter
                            Item {
                                anchors.centerIn: parent
                                width: 19
                                height: 19
                                Image {
                                anchors.fill: parent
                                sourceSize: Qt.size(54, 54)
                                smooth: true
                                mipmap: true
                                property color c: win.cMuted
                                source: "data:image/svg+xml;utf8," + encodeURIComponent(
                                    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="' + c + '" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">' +
                                    '<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/>' +
                                    (volSlider.value <= 0.001
                                        ? '<line x1="23" y1="9" x2="17" y2="15"/><line x1="17" y1="9" x2="23" y2="15"/>'
                                        : (volSlider.value < 50
                                            ? '<path d="M15.54 8.46a5 5 0 0 1 0 7.07"/>'
                                            : '<path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/>')) +
                                    '</svg>'
                                )
                            }
                            }
                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: win.toggleMute()
                            }
                        }
                        Slider {
                            id: volSlider
                            from: 0
                            to: 100
                            value: music.volume
                            Layout.preferredWidth: 96
                            Layout.leftMargin: -6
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
                                                // REPEAT (Vector - loop arrows)
                        Item {
                            Layout.preferredWidth: 20
                            Layout.preferredHeight: 20
                            Item {
                                anchors.centerIn: parent
                                width: 18
                                height: 18
                                Image {
                                    anchors.fill: parent
                                    sourceSize: Qt.size(54, 54)
                                    smooth: true
                                    mipmap: true
                                    property color c: music.repeatMode > 0 ? win.cPrimary : win.cMuted
                                    source: "data:image/svg+xml;utf8," + encodeURIComponent(
                                    music.repeatMode === 2
                                    ? '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="' + c + '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m17 2 4 4-4 4"/><path d="M3 11v-1a4 4 0 0 1 4-4h14"/><path d="m7 22-4-4 4-4"/><path d="M21 13v1a4 4 0 0 1-4 4H3"/><path d="M11 10h1v4"/></svg>'
                                    : '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="' + c + '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m17 2 4 4-4 4"/><path d="M3 11v-1a4 4 0 0 1 4-4h14"/><path d="m7 22-4-4 4-4"/><path d="M21 13v1a4 4 0 0 1-4 4H3"/></svg>'
                                )
                                }
                            }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: music.toggle_repeat() }
                        }
                                                // SHUFFLE (Vector - crossed arrows)
                        Item {
                            Layout.preferredWidth: 20
                            Layout.preferredHeight: 20
                            Item {
                                anchors.centerIn: parent
                                width: 18
                                height: 18
                                Image {
                                    anchors.fill: parent
                                    sourceSize: Qt.size(54, 54)
                                    smooth: true
                                    mipmap: true
                                    property color c: music.shuffle ? win.cPrimary : win.cMuted
                                    source: "data:image/svg+xml;utf8," + encodeURIComponent(
                                        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="none" stroke="' + c + '" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' +
                                        '<path d="M3 6h4l6 8h3.5M14.5 11.5L17 14l-2.5 2.5M3 14h4l6-8h3.5M14.5 3.5L17 6l-2.5 2.5"/>' +
                                        '</svg>'
                                    )
                                }
                            }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: music.toggle_shuffle() }
                        }
                        // --- Spotify-style Lyrics (Microphone) Icon ---
                        Rectangle {
                            width: 26; height: 26; radius: 13
                            color: lyricMa.containsMouse ? win.cSurfaceHigh : "transparent"
                            Item {
                                anchors.centerIn: parent
                                width: 16
                                height: 16
                                Image {
                                    anchors.fill: parent
                                    sourceSize: Qt.size(54, 54)
                                    smooth: true
                                    mipmap: true
                                    property color c: win.showLyrics ? win.cPrimary : win.cMuted
                                    source: "data:image/svg+xml;utf8," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="none" stroke="' + c + '" stroke-width="1.45" stroke-linecap="round" stroke-linejoin="round"><rect x="5.5" y="1.5" width="5" height="8.2" rx="2.5"/><path d="M 3.54 8.92 A 4.6 4.6 0 0 0 12.46 8.92"/><line x1="8" y1="12.1" x2="8" y2="14.5"/><line x1="5.5" y1="14.5" x2="10.5" y2="14.5"/></svg>')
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
                        // QUEUE / MENU (Vector - 3 lines + note)
                        Item {
                            Layout.preferredWidth: 20
                            Layout.preferredHeight: 20
                            Item {
                                anchors.centerIn: parent
                                width: 18
                                height: 18
                                Image {
                                    anchors.fill: parent
                                    sourceSize: Qt.size(54, 54)
                                    smooth: true
                                    mipmap: true
                                    property color c: win.showQueue ? win.cPrimary : win.cMuted
                                    source: "data:image/svg+xml;utf8," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="none" stroke="' + c + '" stroke-width="1.7" stroke-linecap="round"><line x1="3" y1="6" x2="11.5" y2="6"/><line x1="3" y1="10" x2="11.5" y2="10"/><line x1="3" y1="14" x2="8.5" y2="14"/><circle cx="13" cy="14" r="2.1" fill="' + c + '" stroke="none"/><polyline points="14.8,14 14.8,6 18,7.2"/></svg>')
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
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
        anchors.centerIn: Overlay.overlay
        width: 360
        padding: 24
        property string mode: "create"
        property string targetId: ""

        Overlay.modal: Rectangle {
            color: Qt.rgba(0, 0, 0, 0.36)
        }

        enter: Transition {
            ParallelAnimation {
                NumberAnimation { property: "opacity"; from: 0.0; to: 1.0; duration: 180; easing.type: Easing.OutCubic }
                NumberAnimation { property: "scale"; from: 0.94; to: 1.0; duration: 180; easing.type: Easing.OutCubic }
            }
        }
        exit: Transition {
            ParallelAnimation {
                NumberAnimation { property: "opacity"; from: 1.0; to: 0.0; duration: 130; easing.type: Easing.InCubic }
                NumberAnimation { property: "scale"; from: 1.0; to: 0.96; duration: 130; easing.type: Easing.InCubic }
            }
        }

        background: Rectangle {
            color: win.cBg
            radius: 28
            border.width: 1
            border.color: Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.10)
        }

        ColumnLayout {
            width: parent.width
            spacing: 14

            Rectangle {
                Layout.alignment: Qt.AlignHCenter
                Layout.preferredWidth: 44
                Layout.preferredHeight: 44
                radius: 22
                color: win.cPrimaryCont
                Image {
                    anchors.centerIn: parent
                    width: 20
                    height: 20
                    sourceSize: Qt.size(60, 60)
                    smooth: true
                    mipmap: true
                    property color c: win.cOnPrimaryCont
                    source: "data:image/svg+xml;utf8," + encodeURIComponent(
                        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none">' +
                        '<path d="M4 6h12M4 12h12M4 18h8M19 13v6M16 16h6" stroke="' + c + '" stroke-width="1.9" stroke-linecap="round"/>' +
                        '</svg>'
                    )
                }
            }

            Text {
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignHCenter
                text: playlistDialog.mode === "create" ? "New playlist" : "Rename playlist"
                color: win.cOnSurface
                font.pixelSize: 18
                font.weight: Font.DemiBold
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 42
                radius: 14
                color: win.cSurface
                border.width: 1.5
                border.color: playlistTitleInput.activeFocus ? win.cPrimary : Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.12)

                TextInput {
                    id: playlistTitleInput
                    anchors.fill: parent
                    anchors.leftMargin: 14
                    anchors.rightMargin: 14
                    verticalAlignment: TextInput.AlignVCenter
                    color: win.cOnSurface
                    font.pixelSize: 13
                    selectByMouse: true
                    onAccepted: playlistSaveArea.clicked(null)
                }
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 4
                spacing: 10
                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 38
                    radius: 19
                    color: plCancelMa.containsMouse ? win.cSurfaceHigh : win.cSurface
                    Behavior on color { ColorAnimation { duration: 150 } }
                    Text { anchors.centerIn: parent; text: "Cancel"; color: win.cOnSurface; font.pixelSize: 13; font.weight: Font.Medium }
                    MouseArea { id: plCancelMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: playlistDialog.close() }
                }
                Rectangle {
                    id: playlistSaveBtn
                    Layout.fillWidth: true
                    Layout.preferredHeight: 38
                    radius: 19
                    color: win.cPrimary
                    opacity: playlistSaveArea.containsMouse ? 0.90 : 1.0
                    Behavior on opacity { NumberAnimation { duration: 140 } }
                    Text { anchors.centerIn: parent; text: "Save"; color: win.cOnPrimary; font.pixelSize: 13; font.weight: Font.DemiBold }
                    MouseArea {
                        id: playlistSaveArea
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            const val = playlistTitleInput.text.trim();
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

    // Material 3 Anchored Audio Output Device popup (opens right above the button)
    Popup {
        id: audioDeviceDialog
        modal: false
        focus: true
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
        parent: Overlay.overlay
        width: 310
        padding: 16
        transformOrigin: Item.BottomRight
        property double lastClosedMs: 0
        onAboutToHide: lastClosedMs = Date.now()
        onClosed: lastClosedMs = Date.now()

        function openAnchored(anchorItem) {
            const ovW = Overlay.overlay ? Overlay.overlay.width : win.width
            const ovH = Overlay.overlay ? Overlay.overlay.height : win.height
            const pt = anchorItem.mapToItem(Overlay.overlay, 0, 0)
            const listRows = Math.min(5, Math.max(1, music.audioDevices ? music.audioDevices.length : 1))
            const estH = 62 + listRows * 50 + 32
            const targetX = pt.x + anchorItem.width - width + 24
            const targetY = pt.y - estH - 12
            x = Math.max(12, Math.min(Math.max(12, ovW - width - 12), Math.round(targetX)))
            y = Math.max(12, Math.min(Math.max(12, ovH - estH - 12), Math.round(targetY)))
            open()
        }

        enter: Transition {
            ParallelAnimation {
                NumberAnimation { property: "opacity"; from: 0.0; to: 1.0; duration: 150; easing.type: Easing.OutCubic }
                NumberAnimation { property: "scale"; from: 0.94; to: 1.0; duration: 150; easing.type: Easing.OutCubic }
            }
        }
        exit: Transition {
            ParallelAnimation {
                NumberAnimation { property: "opacity"; from: 1.0; to: 0.0; duration: 110; easing.type: Easing.InCubic }
                NumberAnimation { property: "scale"; from: 1.0; to: 0.96; duration: 110; easing.type: Easing.InCubic }
            }
        }

        background: Rectangle {
            color: Qt.rgba(win.cBg.r, win.cBg.g, win.cBg.b, 0.97)
            radius: 22
            border.width: 1
            border.color: Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.12)
        }

        ColumnLayout {
            width: parent.width
            spacing: 10

            RowLayout {
                Layout.fillWidth: true
                spacing: 10

                Rectangle {
                    Layout.preferredWidth: 34
                    Layout.preferredHeight: 34
                    radius: 17
                    color: win.cPrimaryCont
                    Image {
                        anchors.centerIn: parent
                        width: 18
                        height: 18
                        sourceSize: Qt.size(54, 54)
                        smooth: true
                        mipmap: true
                        property color c: win.cOnPrimaryCont
                        source: audioDevBtn.activeIsHeadphone
                            ? "data:image/svg+xml;utf8," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="' + c + '" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M3 18v-6a9 9 0 0 1 18 0v6"/><path d="M21 19a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3z"/><path d="M3 19a2 2 0 0 0 2 2h1a2 2 0 0 0 2-2v-3a2 2 0 0 0-2-2H3z"/></svg>')
                            : "data:image/svg+xml;utf8," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="' + c + '" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="2" width="16" height="20" rx="3"/><circle cx="12" cy="14" r="4"/><line x1="12" y1="6" x2="12.01" y2="6"/></svg>')
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 1
                    Text {
                        Layout.fillWidth: true
                        text: "Audio Output"
                        color: win.cOnSurface
                        font.pixelSize: 14
                        font.weight: Font.DemiBold
                    }
                    Text {
                        Layout.fillWidth: true
                        text: audioDevBtn.activeDeviceName().replace(" (Default)", "")
                        color: win.cMuted
                        font.pixelSize: 11
                        elide: Text.ElideRight
                    }
                }
            }

            ListView {
                id: audioDeviceList
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(240, Math.max(46, (music.audioDevices ? music.audioDevices.length : 1) * 48))
                clip: true
                spacing: 4
                boundsBehavior: Flickable.StopAtBounds
                model: music.audioDevices
                ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                FastWheel {}

                delegate: Rectangle {
                    required property var modelData
                    width: audioDeviceList.width
                    height: 44
                    radius: 14
                    readonly property bool isActive: music.currentAudioDeviceId === modelData.id
                    readonly property bool rowIsHeadphone: audioDevBtn.isHeadphoneName(modelData.name)
                    readonly property string cleanName: (modelData.name || "").replace(" (Default)", "")
                    readonly property bool isSysDef: modelData.id === ""
                    readonly property bool isDefHint: (modelData.name || "").indexOf("(Default)") !== -1

                    color: isActive
                        ? win.cPrimaryCont
                        : (devRowMa.containsMouse ? win.cSurfaceHigh : win.cSurface)
                    Behavior on color { ColorAnimation { duration: 140 } }

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 12
                        anchors.rightMargin: 12
                        spacing: 10

                        Image {
                            Layout.preferredWidth: 18
                            Layout.preferredHeight: 18
                            sourceSize: Qt.size(54, 54)
                            smooth: true
                            mipmap: true
                            property color ic: isActive ? win.cOnPrimaryCont : win.cMuted
                            source: isSysDef
                                ? "data:image/svg+xml;utf8," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="' + ic + '" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="3" width="20" height="14" rx="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/></svg>')
                                : (rowIsHeadphone
                                    ? "data:image/svg+xml;utf8," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="' + ic + '" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M3 18v-6a9 9 0 0 1 18 0v6"/><path d="M21 19a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3z"/><path d="M3 19a2 2 0 0 0 2 2h1a2 2 0 0 0 2-2v-3a2 2 0 0 0-2-2H3z"/></svg>')
                                    : "data:image/svg+xml;utf8," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="' + ic + '" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="2" width="16" height="20" rx="3"/><circle cx="12" cy="14" r="4"/><line x1="12" y1="6" x2="12.01" y2="6"/></svg>'))
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 0
                            Text {
                                Layout.fillWidth: true
                                text: cleanName
                                font.pixelSize: 12
                                font.weight: isActive ? Font.DemiBold : Font.Normal
                                color: isActive ? win.cOnPrimaryCont : win.cOnSurface
                                elide: Text.ElideRight
                            }
                            Text {
                                visible: isDefHint && !isSysDef
                                text: "System default"
                                font.pixelSize: 10
                                color: isActive ? win.cOnPrimaryCont : win.cMuted
                                opacity: 0.8
                            }
                        }

                        Rectangle {
                            visible: isActive
                            Layout.preferredWidth: 18
                            Layout.preferredHeight: 18
                            radius: 9
                            color: win.cPrimary
                            Text {
                                anchors.centerIn: parent
                                text: "✓"
                                font.pixelSize: 10
                                font.bold: true
                                color: win.cOnPrimary
                            }
                        }
                    }

                    MouseArea {
                        id: devRowMa
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            music.setAudioDevice(modelData.id)
                            audioDeviceDialog.close()
                        }
                    }
                }
            }
        }
    }

    // Material 3 Track Context Menu (Right-click on Liked Music / Playlist / Search)
    Popup {
        id: trackContextMenu
        modal: false
        focus: true
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
        parent: Overlay.overlay
        width: 224
        padding: 6
        property var targetTrack: null

        function openFor(track, item, mx, my) {
            if (!track || !track.videoId) return
            targetTrack = track
            const pt = item.mapToItem(Overlay.overlay, mx, my)
            const maxX = Math.max(8, (Overlay.overlay ? Overlay.overlay.width : win.width) - width - 8)
            const estH = 160
            const maxY = Math.max(8, (Overlay.overlay ? Overlay.overlay.height : win.height) - estH - 8)
            x = Math.max(8, Math.min(maxX, Math.round(pt.x)))
            y = Math.max(8, Math.min(maxY, Math.round(pt.y)))
            open()
        }

        enter: Transition {
            ParallelAnimation {
                NumberAnimation { property: "opacity"; from: 0.0; to: 1.0; duration: 130; easing.type: Easing.OutCubic }
                NumberAnimation { property: "scale"; from: 0.95; to: 1.0; duration: 130; easing.type: Easing.OutCubic }
            }
        }
        exit: Transition {
            NumberAnimation { property: "opacity"; from: 1.0; to: 0.0; duration: 100 }
        }

        background: Rectangle {
            color: win.cBg
            radius: 18
            border.width: 1
            border.color: Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.12)
        }

        ColumnLayout {
            width: parent.width
            spacing: 2

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 36
                radius: 12
                color: ctxNextMa.containsMouse ? win.cSurfaceHigh : "transparent"
                Behavior on color { ColorAnimation { duration: 120 } }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.leftMargin: 12
                    text: "Play Next"
                    font.pixelSize: 13
                    color: win.cOnSurface
                }
                MouseArea {
                    id: ctxNextMa
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        music.play_next(trackContextMenu.targetTrack)
                        trackContextMenu.close()
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 36
                radius: 12
                color: ctxQueueMa.containsMouse ? win.cSurfaceHigh : "transparent"
                Behavior on color { ColorAnimation { duration: 120 } }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.leftMargin: 12
                    text: "Add to Queue"
                    font.pixelSize: 13
                    color: win.cOnSurface
                }
                MouseArea {
                    id: ctxQueueMa
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        music.add_to_queue(trackContextMenu.targetTrack)
                        trackContextMenu.close()
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 36
                radius: 12
                color: ctxArtMa.containsMouse ? win.cSurfaceHigh : "transparent"
                Behavior on color { ColorAnimation { duration: 120 } }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.leftMargin: 12
                    text: "Go to Artist"
                    font.pixelSize: 13
                    color: win.cOnSurface
                }
                MouseArea {
                    id: ctxArtMa
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        const t = trackContextMenu.targetTrack
                        trackContextMenu.close()
                        win.openTrackArtist(t)
                    }
                }
            }

            Rectangle {
                visible: !!(trackContextMenu.targetTrack && (trackContextMenu.targetTrack.albumId || trackContextMenu.targetTrack.album))
                Layout.fillWidth: true
                Layout.preferredHeight: 36
                radius: 12
                color: ctxAlbMa.containsMouse ? win.cSurfaceHigh : "transparent"
                Behavior on color { ColorAnimation { duration: 120 } }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.leftMargin: 12
                    text: "Go to Album"
                    font.pixelSize: 13
                    color: win.cOnSurface
                }
                MouseArea {
                    id: ctxAlbMa
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        const t = trackContextMenu.targetTrack
                        trackContextMenu.close()
                        win.openTrackAlbum(t)
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 36
                radius: 12
                color: ctxCopyMa.containsMouse ? win.cSurfaceHigh : "transparent"
                Behavior on color { ColorAnimation { duration: 120 } }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.leftMargin: 12
                    text: "Copy YouTube Music Link"
                    font.pixelSize: 13
                    color: win.cOnSurface
                }
                MouseArea {
                    id: ctxCopyMa
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        if (trackContextMenu.targetTrack)
                            music.copy_track_link(trackContextMenu.targetTrack.videoId)
                        trackContextMenu.close()
                    }
                }
            }

            Rectangle {
                visible: !!(trackContextMenu.targetTrack && trackContextMenu.targetTrack.setVideoId && music.currentPlaylistId)
                Layout.fillWidth: true
                Layout.preferredHeight: 36
                radius: 12
                color: ctxRmMa.containsMouse ? Qt.rgba(deletePlaylistDialog.cErr.r, deletePlaylistDialog.cErr.g, deletePlaylistDialog.cErr.b, 0.14) : "transparent"
                Behavior on color { ColorAnimation { duration: 120 } }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.leftMargin: 12
                    text: "Remove from Playlist"
                    font.pixelSize: 13
                    color: deletePlaylistDialog.cErr
                }
                MouseArea {
                    id: ctxRmMa
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        const t = trackContextMenu.targetTrack
                        trackContextMenu.close()
                        if (t && t.setVideoId && music.currentPlaylistId)
                            music.remove_from_playlist(music.currentPlaylistId, t.videoId, t.setVideoId)
                    }
                }
            }
        }
    }

    Popup {
        id: deletePlaylistDialog
        modal: true
        focus: true
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
        anchors.centerIn: Overlay.overlay
        width: 340
        padding: 24
        property string targetId: ""
        property string targetTitle: ""
        readonly property color cErr: theme.col("error", "#b3261e")
        readonly property color cOnErr: theme.col("onError", "#ffffff")
        readonly property color cErrCont: theme.col("errorContainer", Qt.rgba(cErr.r, cErr.g, cErr.b, 0.14))

        Overlay.modal: Rectangle {
            color: Qt.rgba(0, 0, 0, 0.36)
        }

        enter: Transition {
            ParallelAnimation {
                NumberAnimation { property: "opacity"; from: 0.0; to: 1.0; duration: 180; easing.type: Easing.OutCubic }
                NumberAnimation { property: "scale"; from: 0.94; to: 1.0; duration: 180; easing.type: Easing.OutCubic }
            }
        }
        exit: Transition {
            ParallelAnimation {
                NumberAnimation { property: "opacity"; from: 1.0; to: 0.0; duration: 130; easing.type: Easing.InCubic }
                NumberAnimation { property: "scale"; from: 1.0; to: 0.96; duration: 130; easing.type: Easing.InCubic }
            }
        }

        background: Rectangle {
            color: win.cBg
            radius: 28
            border.width: 1
            border.color: Qt.rgba(win.cOnSurface.r, win.cOnSurface.g, win.cOnSurface.b, 0.10)
        }

        ColumnLayout {
            width: parent.width
            spacing: 14

            // Material 3 centered icon badge
            Rectangle {
                Layout.alignment: Qt.AlignHCenter
                Layout.preferredWidth: 44
                Layout.preferredHeight: 44
                radius: 22
                color: deletePlaylistDialog.cErrCont

                Image {
                    anchors.centerIn: parent
                    width: 20
                    height: 20
                    sourceSize: Qt.size(60, 60)
                    smooth: true
                    mipmap: true
                    property color c: deletePlaylistDialog.cErr
                    source: "data:image/svg+xml;utf8," + encodeURIComponent(
                        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none">' +
                        '<path d="M4 7h16M9 7V5a1.5 1.5 0 0 1 1.5-1.5h3A1.5 1.5 0 0 1 15 5v2m2.5 0-.8 12.2A2 2 0 0 1 14.7 21H9.3a2 2 0 0 1-2-1.8L6.5 7" stroke="' + c + '" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>' +
                        '</svg>'
                    )
                }
            }

            Text {
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignHCenter
                text: "Delete playlist?"
                color: win.cOnSurface
                font.pixelSize: 18
                font.weight: Font.DemiBold
            }

            Text {
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignHCenter
                text: '"' + deletePlaylistDialog.targetTitle + '" will be permanently removed from your YouTube Music library.'
                color: win.cMuted
                font.pixelSize: 13
                lineHeight: 1.35
                wrapMode: Text.WordWrap
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 6
                spacing: 10

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 38
                    radius: 19
                    color: delCancelMa.containsMouse ? win.cSurfaceHigh : win.cSurface
                    Behavior on color { ColorAnimation { duration: 160 } }
                    Text {
                        anchors.centerIn: parent
                        text: "Cancel"
                        color: win.cOnSurface
                        font.pixelSize: 13
                        font.weight: Font.Medium
                    }
                    MouseArea {
                        id: delCancelMa
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: deletePlaylistDialog.close()
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 38
                    radius: 19
                    color: deletePlaylistDialog.cErr
                    opacity: delConfirmMa.containsMouse ? 0.88 : 1.0
                    Behavior on opacity { NumberAnimation { duration: 140 } }
                    Text {
                        anchors.centerIn: parent
                        text: "Delete"
                        color: deletePlaylistDialog.cOnErr
                        font.pixelSize: 13
                        font.weight: Font.DemiBold
                    }
                    MouseArea {
                        id: delConfirmMa
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            const pid = deletePlaylistDialog.targetId;
                            deletePlaylistDialog.close();
                            if (pid) {
                                music.delete_playlist(pid);
                                win.showPlaylists = true;
                                win.pushNav("Playlists", false, true, false);
                            }
                        }
                    }
                }
            }
        }
    }

    // Transient action/error toast notification
    Rectangle {
        id: statusToast
        parent: Overlay.overlay
        z: 99
        property string toastText: ""
        property bool shown: false
        anchors.horizontalCenter: parent ? parent.horizontalCenter : undefined
        anchors.bottom: parent ? parent.bottom : undefined
        anchors.bottomMargin: 104
        width: Math.min(460, toastLabel.implicitWidth + 32)
        height: 36
        radius: 18
        color: win.cSurfaceHigh
        border.width: 1
        border.color: Qt.rgba(win.cPrimary.r, win.cPrimary.g, win.cPrimary.b, 0.35)
        opacity: shown ? 0.96 : 0.0
        visible: opacity > 0.01
        Behavior on opacity { NumberAnimation { duration: 200 } }

        Text {
            id: toastLabel
            anchors.centerIn: parent
            width: Math.min(428, implicitWidth)
            text: statusToast.toastText
            color: win.cOnSurface
            font.pixelSize: 12
            font.weight: Font.Medium
            elide: Text.ElideRight
            horizontalAlignment: Text.AlignHCenter
        }

        Timer {
            id: toastHideTimer
            interval: 2600
            repeat: false
            onTriggered: statusToast.shown = false
        }

        Connections {
            target: music
            function onStatusChanged() {
                const msg = String(music.status || "").trim();
                if (!msg) return;
                const silent = ["Ready", "Connected", "Refreshing...", "Loading liked music...", "Opening playlist...", "Loading artist...", "Loading album...", "Deleting playlist...", "Creating playlist...", "Renaming playlist...", "Adding track to playlist...", "Removing track from playlist..."];
                if (silent.indexOf(msg) !== -1 || msg.indexOf("Searching") === 0) return;
                statusToast.toastText = msg;
                statusToast.shown = true;
                toastHideTimer.restart();
            }
        }
    }

}
