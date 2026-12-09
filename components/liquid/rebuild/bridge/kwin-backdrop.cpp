#include <KWindowEffects>
#include <QRegion>
#include <QWindow>

#include <algorithm>
#include <cmath>

namespace {

QRegion interior(const QSize &size, int radius)
{
    const int width = size.width();
    const int height = size.height();
    const int corner = std::clamp(radius, 0, std::min(width, height) / 2);
    QRegion region(0, corner, width, height - 2 * corner);

    // Sample the quartic corner on each row. This region matches the tray's
    // interior while leaving its antialiased edge outside the blur request.
    for (int row = 0; row < corner; ++row) {
        const double ordinate = (corner - row - 0.5) / corner;
        const double abscissa = std::pow(1.0 - std::pow(ordinate, 4), 0.25);
        const int inset = static_cast<int>(std::ceil(corner * (1.0 - abscissa)));
        region += QRect(inset, row, width - 2 * inset, 1);
        region += QRect(inset, height - 1 - row, width - 2 * inset, 1);
    }
    return region;
}

} // namespace

extern "C" int neinos_backdrop_available()
{
    return KWindowEffects::isEffectAvailable(KWindowEffects::BlurBehind);
}

extern "C" void neinos_backdrop_set(QWindow *window, int radius, int enabled)
{
    if (window == nullptr || window->size().isEmpty()) {
        return;
    }
    KWindowEffects::enableBlurBehind(window, enabled != 0, interior(window->size(), radius));
}
