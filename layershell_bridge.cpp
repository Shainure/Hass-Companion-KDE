#include <QMargins>
#include <QScreen>
#include <QWindow>

#include <LayerShellQt/window.h>


extern "C" {


int hass_layershell_configure(
    void *window_ptr,
    void *screen_ptr,
    int top_margin,
    int right_margin)
{
    if (!window_ptr) {
        return 1;
    }

    QWindow *window =
        static_cast<QWindow *>(window_ptr);

    LayerShellQt::Window *layer_window =
        LayerShellQt::Window::get(window);

    if (!layer_window) {
        return 2;
    }

    if (screen_ptr) {
        QScreen *screen =
            static_cast<QScreen *>(screen_ptr);

        layer_window->setScreen(screen);
    }

    layer_window->setLayer(
        LayerShellQt::Window::Layer::LayerTop
    );

    LayerShellQt::Window::Anchors anchors;

    anchors |= LayerShellQt::Window::AnchorTop;
    anchors |= LayerShellQt::Window::AnchorRight;

    layer_window->setAnchors(anchors);

    layer_window->setMargins(
        QMargins(
            0,
            top_margin,
            right_margin,
            0
        )
    );

    layer_window->setExclusiveZone(-1);

    return 0;
}


}