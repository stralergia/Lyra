import QtQuick

Item {
    id: root
    property string source: ""
    property color color: "#ffffff"
    property int renderScale: 4

    Image {
        id: srcImg
        anchors.fill: parent
        source: root.source
        sourceSize: Qt.size(
            Math.max(32, Math.round(root.width * root.renderScale)),
            Math.max(32, Math.round(root.height * root.renderScale))
        )
        smooth: true
        mipmap: true
        visible: false
    }

    ShaderEffect {
        anchors.fill: parent
        property variant src: srcImg
        property color tint: root.color
        fragmentShader: "
            varying highp vec2 qt_TexCoord0;
            uniform sampler2D src;
            uniform lowp vec4 tint;
            uniform lowp float qt_Opacity;
            void main() {
                lowp vec4 tex = texture2D(src, qt_TexCoord0);
                gl_FragColor = vec4(tint.rgb * tex.a, tex.a) * qt_Opacity;
            }
        "
    }
}
