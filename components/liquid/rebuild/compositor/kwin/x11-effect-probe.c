/* SPDX-License-Identifier: MIT */

#include <X11/Xatom.h>
#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <X11/extensions/Xrender.h>
#include <errno.h>
#include <math.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static unsigned long rgb(unsigned long red, unsigned long green, unsigned long blue)
{
    return (red << 16) | (green << 8) | blue;
}

static unsigned long backdrop(int x, int y)
{
    if (y < 132 || y > 660) {
        return rgb(27, 38, 51);
    }
    if (abs(x - (510 + y - 270)) < 3) {
        return rgb(251, 177, 52);
    }
    if (abs(x - 640) <= 2 || abs(y - 401) <= 2) {
        return rgb(245, 251, 255);
    }
    if ((x / 20) % 2 == 0) {
        return rgb(30, 43, 64);
    }
    return rgb(177, 212, 240);
}

static double corner_distance(int x, int y, int width, int height, int radius)
{
    double dx = fmax(radius - x, x - (width - radius - 1));
    double dy = fmax(radius - y, y - (height - radius - 1));
    return hypot(fmax(dx, 0), fmax(dy, 0)) - radius;
}

static unsigned long panel_color(int x, int y, int width, int height)
{
    double distance = corner_distance(x, y, width, height, 23);
    double coverage = fmin(1.0, fmax(0.0, 0.5 - distance));
    unsigned long alpha = (unsigned long)((distance >= -1.5 ? 116.0 : 44.0) * coverage);
    return (alpha << 24) | rgb(alpha * 224 / 255, alpha * 237 / 255, alpha * 250 / 255);
}

static Visual *panel_visual(Display *display, int screen)
{
    XVisualInfo criteria = {.screen = screen, .depth = 32, .class = TrueColor};
    int count = 0;
    XVisualInfo *matches = XGetVisualInfo(display, VisualScreenMask | VisualDepthMask | VisualClassMask,
                                         &criteria, &count);
    Visual *result = NULL;
    for (int i = 0; i < count; ++i) {
        XRenderPictFormat *format = XRenderFindVisualFormat(display, matches[i].visual);
        if (format && format->direct.alphaMask == 255) {
            result = matches[i].visual;
            break;
        }
    }
    if (matches) {
        XFree(matches);
    }
    return result;
}

static int set_blur_region(Display *display, const char *id)
{
    char *end = NULL;
    errno = 0;
    Window window = strtoul(id, &end, 0);
    XWindowAttributes attr;
    if (errno || *end || !window || !XGetWindowAttributes(display, window, &attr)
        || attr.width < 47 || attr.height < 47) {
        return EXIT_FAILURE;
    }

    const double radius = 23.0;
    unsigned long *region = calloc((size_t)attr.height * 4, sizeof(*region));
    if (!region) {
        return EXIT_FAILURE;
    }
    size_t count = 0;
    for (int row = 0; row < attr.height; ++row) {
        double dy = fmax(0.0, fmax(radius - row, row - (attr.height - radius - 1)));
        unsigned long inset = (unsigned long)ceil(radius - sqrt(radius * radius - dy * dy));
        if (count && region[count - 4] == inset) {
            region[count - 1]++;
        } else {
            region[count++] = inset;
            region[count++] = row;
            region[count++] = attr.width - 2 * inset;
            region[count++] = 1;
        }
    }
    Atom blur = XInternAtom(display, "_KDE_NET_WM_BLUR_BEHIND_REGION", False);
    XChangeProperty(display, window, blur, XA_CARDINAL, 32, PropModeReplace,
                    (const unsigned char *)region, (int)count);
    XSync(display, False);
    free(region);
    return EXIT_SUCCESS;
}

int main(int argc, char **argv)
{
    bool region = argc == 3 && strcmp(argv[1], "region") == 0;
    if (!region && (argc != 2 || (strcmp(argv[1], "backdrop") && strcmp(argv[1], "panel")))) {
        fprintf(stderr, "usage: %s backdrop | panel | region PANEL_WINDOW_ID\n", argv[0]);
        return EXIT_FAILURE;
    }
    bool panel = strcmp(argv[1], "panel") == 0;
    Display *display = XOpenDisplay(NULL);
    if (!display) {
        fputs("cannot open the isolated X11 display\n", stderr);
        return EXIT_FAILURE;
    }
    if (region) {
        int result = set_blur_region(display, argv[2]);
        XCloseDisplay(display);
        return result;
    }
    int screen = DefaultScreen(display);
    int width = panel ? 480 : DisplayWidth(display, screen);
    int height = panel ? 228 : DisplayHeight(display, screen);
    int x = (DisplayWidth(display, screen) - width) / 2;
    int y = (DisplayHeight(display, screen) - height) / 2;
    int depth = panel ? 32 : DefaultDepth(display, screen);
    Visual *visual = panel ? panel_visual(display, screen) : DefaultVisual(display, screen);
    if (!visual) {
        fputs("the X11 display has no ARGB visual\n", stderr);
        XCloseDisplay(display);
        return EXIT_FAILURE;
    }

    XSetWindowAttributes attributes = {
        .colormap = XCreateColormap(display, RootWindow(display, screen), visual, AllocNone),
        .border_pixel = 0,
        .background_pixel = 0,
        .event_mask = ExposureMask,
    };
    Window window = XCreateWindow(display, RootWindow(display, screen), x, y, width, height, 0,
                                  depth, InputOutput, visual,
                                  CWColormap | CWBorderPixel | CWBackPixel | CWEventMask, &attributes);
    XSizeHints hints = {.flags = USPosition | USSize, .x = x, .y = y, .width = width, .height = height};
    XSetWMNormalHints(display, window, &hints);
    Atom window_type = XInternAtom(display, "_NET_WM_WINDOW_TYPE", False);
    Atom role = XInternAtom(display, panel ? "_NET_WM_WINDOW_TYPE_DOCK" : "_NET_WM_WINDOW_TYPE_DESKTOP", False);
    XChangeProperty(display, window, window_type, XA_ATOM, 32, PropModeReplace,
                    (const unsigned char *)&role, 1);
    XStoreName(display, window, panel ? "neinOS native material probe" : "Independent test backdrop");

    char *data = calloc((size_t)width * height, 4);
    XImage *image = data ? XCreateImage(display, visual, depth, ZPixmap, 0, data, width, height, 32, 0) : NULL;
    if (!image) {
        free(data);
        XCloseDisplay(display);
        return EXIT_FAILURE;
    }
    for (int py = 0; py < height; ++py) {
        for (int px = 0; px < width; ++px) {
            XPutPixel(image, px, py, panel ? panel_color(px, py, width, height) : backdrop(px, py));
        }
    }
    XMapWindow(display, window);
    XFlush(display);
    printf("0x%lx\n", window);
    fflush(stdout);

    GC gc = XCreateGC(display, window, 0, NULL);
    while (true) {
        XEvent event;
        XNextEvent(display, &event);
        if (event.type == Expose && event.xexpose.count == 0) {
            XPutImage(display, window, gc, image, 0, 0, 0, 0, width, height);
            XFlush(display);
        }
    }
}
