# DELTA desktop and image acceptance

Use a fresh disposable installed guest and synthetic test data. Before boot
record the image SHA-256, build commit, platform, hypervisor/version,
acceleration, CPU model/count, RAM, guest and host swap/pressure, firmware,
graphics device, renderer, resolution, scaling, network and host workload.
Run comparable upstream, Genesis and DELTA measurements only under identical
hardware and task conditions. Record deviations with the measurements.

## Candidate run

| Check | Observation that earns a pass |
| --- | --- |
| Cold boot ×3 | Power off fully between boots. Each start reaches a visible desktop whose launcher opens and responds. Save timings/boot IDs and note first-run versus later boots. |
| First-run configuration | Complete ordinary user onboarding with the actual GUI. Log in and out, then verify the configured account and appearance; identify any developer or terminal steps separately. |
| Branding and scale | Capture original framebuffer with stock/founder default resolution. Verify readable text, comfortably targetable controls, visible branding, and absence of inherited installer/welcome prompts. Capture after changing scale. |
| Dock and launcher | Click each visible primary control, open a real app from the launcher and repeat interactions after other apps start. Verify unavailable actions report that state. |
| File manager and editor | Navigate synthetic directories in the real file manager. Open an existing document, edit through GUI, save, reopen and verify byte content. |
| Browser | Use a new ordinary browser profile. Launch and reopen twice. Record process, profile path, and the actual rendered page. Test a local fixture offline and a known benign URL separately with network. Observe absence/presence of profile errors. Keep agent/browser sandbox proof separate. |
| Terminal and palette | Open both from their ordinary user entry points and by documented shortcuts. Exercise harmless terminal input and palette/agent status. Confirm no-AI startup and helpful unavailable reporting. |
| Window and workspace | Open overlapping windows, move, resize, maximize and close, switch between apps, switch workspace, move a window to another workspace and back. |
| Settings and devices | Change scale and appearance; exercise audio and network controls on actual configured VM devices. Record unavailable devices and offline services as off or unverified. |
| Offline and connected | Observe ordinary desktop operations without network or AI. Repeat ordinary browsing and model work with separately configured connectivity. Update or package UI should time out or show unavailable without freezing the desktop. |
| Persistence | Save a GUI setting, approved indexed document and workflow. Cleanly shut down, cold boot the same installed disk, visually verify setting, check search and replay prior workflow. Run the persistence probe with its actual memory scope. |
| Performance | With startup settled, sample idle RAM and CPU for an equal time interval across guests. Measure cold boot through first visible launcher response and input-to-visible response for launcher, palette and ordinary apps. Report distribution, repeats and active-AI impact when tested. |
| Compatibility | Repeat the founder's standard run on an Apple Silicon UTM VM with documented hardware-assisted settings and gather the same visible evidence. Record lack of physical hardware as unverified. |

Bind timings to an observed visible action. For boot, start the timer immediately
before power-on and stop when a launcher summoned by the ordinary GUI first
accepts input. For launch responsiveness, capture video or elapsed frames
from input through first usable paint. Keep steady idle measurements separate
from initial systemd service contention, model execution and synthetic shell
or disk commands. Use multiple repeats and report medians, tails and failures.

For each check retain explicit **pass**, **fail**, or **unverified** plus a short
observation, reproducible action, capture path/checksum, and candidate lineage.
Store raw timings and verbose logs outside the source tree where appropriate.
Do not recycle captures across image versions or report headless Qt offscreen
renders as guest desktop evidence.
