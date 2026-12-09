# Initial compiler on ARM64

These development runs used the original verbose SIS generation grammar, four emulated ARM64 vCPUs, a 4 GiB Debian guest, a NEON CPU profile, software emulation on x86-64, a development shared directory and no NIC. The printing request was identical. Both reached the 360-second deadline. Maximum child RSS was 721,708 KiB with Qwen3.5-0.8B and 1,415,144 KiB with Qwen3.5-2B. Other development guests were running. No executable response was available to score beyond failure within budget. The later formula compiler, sealed offline image trials and Apple Silicon hardware each have separate evidence.

[0.8B raw result](qwen3.5-0.8b-printing.json) · [2B raw result](qwen3.5-2b-printing.json)
