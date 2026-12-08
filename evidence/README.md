# Verification evidence

The three palette captures came from the native Qt frontend talking to the
integrated x86-64 Linux daemon through its real Unix socket. The test clicked
the palette, searched an authorized directory with a synthetic document,
executed a workflow and replayed the stored workflow. Qt used the offscreen
platform and software renderer. See `components/liquid/tests/live_palette.py`
for reproduction.
