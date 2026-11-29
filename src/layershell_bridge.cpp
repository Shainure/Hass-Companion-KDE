#include <QMargins>
#include <QScreen>
#include <QWindow>

#include <LayerShellQt/window.h>

extern "C" {

// Anchors the window to the top-left of its screen and offsets it by
// (left_margin, top_margin) pixels. The caller places the window under
// the tray icon, so no right/bottom anchoring is used. When
// on_demand_keyboard is non-zero the surface can take keyboard focus
// on demand (needed for popups that close on focus loss).
int hass_layershell_configure(
    void *window_ptr,
    void *screen_ptr,
    int left_margin,
    int top_margin,
    int on_demand_keyboard)
{
    if (!window_ptr) {
        return 1;
    }

    QWindow *window = static_cast<QWindow *>(window_ptr);

    LayerShellQt::Window *layer_window =
        LayerShellQt::Window::get(window);

    if (!layer_window) {
        return 2;
    }

    if (screen_ptr) {
        QScreen *screen = static_cast<QScreen *>(screen_ptr);
        layer_window->setScreen(screen);
    }

    layer_window->setLayer(
        LayerShellQt::Window::Layer::LayerTop
    );

    LayerShellQt::Window::Anchors anchors;
    anchors |= LayerShellQt::Window::AnchorTop;
    anchors |= LayerShellQt::Window::AnchorLeft;

    layer_window->setAnchors(anchors);

    layer_window->setMargins(
        QMargins(left_margin, top_margin, 0, 0)
    );

    layer_window->setExclusiveZone(-1);

    layer_window->setKeyboardInteractivity(
        on_demand_keyboard
            ? LayerShellQt::Window::KeyboardInteractivityOnDemand
            : LayerShellQt::Window::KeyboardInteractivityNone
    );

    return 0;
}

}
