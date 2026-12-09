#include <LayerShellQt/Shell>
#include <LayerShellQt/Window>
#include <QMargins>
#include <QString>
#include <QWindow>

extern "C" void neinos_shell_enable_layers()
{
    LayerShellQt::Shell::useLayerShell();
}

extern "C" void neinos_shell_configure_layer(QWindow *window, const char *role, int radius,
                                              int anchors, int layer, int keyboard, int exclusiveZone,
                                              int left, int top, int right, int bottom)
{
    using Layer = LayerShellQt::Window;
    const auto name = QString::fromUtf8(role);
    window->setProperty("neinosSurfaceRole", name);
    window->setProperty("neinosRadius", radius);

    auto *surface = Layer::get(window);
    surface->setScope(QStringLiteral("neinos-") + name);
    surface->setAnchors(Layer::Anchors::fromInt(anchors));
    surface->setLayer(static_cast<Layer::Layer>(layer));
    surface->setKeyboardInteractivity(static_cast<Layer::KeyboardInteractivity>(keyboard));
    surface->setExclusiveZone(exclusiveZone);
    surface->setMargins(QMargins(left, top, right, bottom));
}
