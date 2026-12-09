# Sealed EC2 native desktop and optics

KERN Complete EC2, source `957a189`, is a 2,239,758,336-byte ARM64 QCOW2 with SHA-256 `aca19c8e9f292f942658536cfbf57bb3c433b8c8fe70417d503623bd217eea59`. A fresh writable child booted ordinary UEFI with four vCPUs, 4 GiB RAM and the guest network disconnected. The guest reported only loopback. Debian QEMU 10.0.13 used the SDL OpenGL frontend on X11 with Xvfb and software Mesa. `host-args.txt` records the successful QEMU arguments. The ordinary graphical terminal mounted read-only QA media. It contained screenshot instrumentation and a separate native calibration client. The operating system, compositor, native application code and inference model came from EC2.

## Native frames

| Frame | Observed state |
| --- | --- |
| `clean-desktop.png` | Normal desktop on the supplied alpine wallpaper |
| `clean-control.png` | Upper-right Control Centre over the desktop |
| `clean-files-control.png` | Upstream Thunar and Control Centre at the same time |
| `files-preview-final.png` | Selected real alpine image, grid thumbnail and standalone right-side preview |
| `clean-searchlight.png` | Searchlight command entry, suggestions, desktop and dock |
| `clean-settings.png` | Floating native Settings |
| `retina-searchlight.png` | 2560×1600 virtual output, Qt Wayland at 1280×800 logical and DPR 2 |

The six ordinary visual states use an actual 1440×900 output at 100%. The unadvertised 2560×1600 custom mode passed the virtual compositor’s dry run. The observer applied it at 60 Hz with scale 2, captured Searchlight, then restored and read back 1440×900 at 59.887 Hz and scale 1. `retina.json` contains both output states. These measurements cover the virtual machine. Physical Mac/UTM presentation and founder visual approval remain outstanding.

Installed Tumbler 4.20.0-1 generated an 866,452-byte XXL thumbnail. The preview observer deliberately enabled two upstream preferences before opening Files and restored both to their original absence. The screenshot demonstrates the available native preview. First-use default visibility needs its own qualification. The home Files capture includes the observer’s real working directory.

## Moving-window measurements

The authenticated IPC peer was `/usr/bin/wayfire`. Direct measurement on `/dev/dri/renderD128` identified virgl backed by llvmpipe 19.1.7 and Mesa 25.0.7 with GLES 3.2 and EGL 1.5. Auto reported Frost. `results.json` identifies the mapped plugin and private blur-library hashes. For the separate native calibration surface, a 17 px move of the real background window produced 17.0 px measured motion in all three material states. Translucent had a 1.50 px edge spread between the selected luminance thresholds, and Frost and Liquid each measured 20.65 px. Five pixels inside the upper and lower boundaries, Liquid shifted the fitted edge by −2.11 px and +1.89 px relative to Frost. The central 300×80 pixels matched.

On the first launch of the actual Control Centre, 95,352 of 111,860 interior pixels changed by at least three gray levels after the move. The repeated stable Control Centre and dock had mean absolute gray-level changes of 13.77 and 14.37 in the fixed chrome regions specified in `measurements.json`. The user-facing screenshots above and the calibration frames serve different observations. The latter include the test windows and terminal.

The GitHub runner and separate local GTK/QEMU trial both reached the sealed root filesystem and then failed in the host GL frontend before graphical login. Their EGL_BAD_ACCESS diagnostics are preserved under `hosted` and `local-gtk`. The initial Qt scale observer could not import QtTest from this image. The subsequent observation in `scale.json` records the opening geometry only. Neither observer qualified floating 150% Settings, Keep or cold reboot persistence. Those are independent image gates.

Run `sha256sum --check SHA256SUMS` from this directory. The clean captures also carry their in-guest hashes in `compositions.json`. `results.json` and `repeat.json` contain the in-guest calibration hashes. `observer/` holds the measurement clients supplied on read-only media.
