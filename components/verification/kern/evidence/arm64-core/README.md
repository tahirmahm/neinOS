# Normal EFI boot of the sealed ARM64 Core image

The Core image booted from its own disk without networking in ARM64 QEMU on an x86-64 Linux host. The 2D session reached the graphical first-run setup and then the desktop. I opened the native terminal from the dock under the ordinary neinos account. The two full-resolution frames show the setup and desktop. [Setup](setup.png) · [Desktop and terminal](desktop-terminal.png)

The standalone QCOW2 passed structural checks and retained the same digest after shutdown. [Integrity results](integrity.json)

The inspected standalone QCOW2 has SHA-256 `44c9bdc437820d97f6e10bde6216d72d6af02915a1f01fff5edeca7df58496cb`. Its installed release record identifies Core, source commit `d8a97ab500813ec153803bdcfc8b56485996e2ae`, and an empty model ID. I ran no inference. The graphical model manager, complete absence of weights, and cold replay of a previously generated printing Objective remained unverified at the release cutoff. The replay input did not complete successfully in the ordinary terminal. [Installed release record](image-release.json)

Each run used a fresh writable child of the sealed image, four emulated CPUs and 4096 MiB RAM. The firmware loaded the system volume through the normal EFI boot path. Actual arguments record no NIC, shared directories, seed, optical media or direct kernel boot. The SSH generator reported that a local AF_VSOCK CID was unavailable. The guest reached the login prompt on SDL VirGL and 2D. [Boot arguments and logs](boot-attempts.json)

| Graphics configuration | Observed outcome |
| --- | --- |
| GTK with VirGL | Disk boot reached a clean root filesystem. Host EGL returned `EGL_BAD_ACCESS`, then libepoxy aborted QEMU with exit code 134. |
| SDL with VirGL | The installed session log records Wayfire startup and native panel/dock mapping. The material-change call timed out. QMP returned no capture surface and the host SDL window was gray. The guest powered down normally. |
| Headless VirtIO 2D | The guest displayed first-run setup, the dock, wallpaper and native terminal. Its session log records Wayfire startup and mapped native surfaces. Material selection and window positioning timed out. The guest powered down normally. |

The ARM64 stock Wayfire plugin, stock shader base and private shader base matched their respective installed manifest digests when extracted read-only from Core. This proves which files shipped. The active shader remains unverified in all three runs. Host GL used Mesa llvmpipe under Xvfb. No physical M1 was tested. [Installed materials manifest](image-wayfire-materials.json)

The separate supervised Wayfire review compares the development guest with the original founder artboards. [Independent visual review](supervised-review.md)
