# JSON IPC v1

Connect to `$XDG_RUNTIME_DIR/neinos/core.sock`. The parent directory is mode 0700,
and the socket is 0600. Use a single UTF-8 JSON request and response per
connection, each terminated by LF and limited to 64 KiB including LF.
Request example:

```json
{"v":1,"id":"a","method":"system.ping","params":{}}
```

A response is {"v":1,"id":"a","result":{...}} or
{"v":1,"id":"a","error":{"code":"denied","message":"..."}}.
Invalid framing can close the connection. Methods are exact strings and unknown
fields in capability arguments are rejected. No implicit approval on model output.

Initial methods: system.ping ({}), capability.list ({}),
memory.search ({query,limit}), app.launch ({app}), inference.ask ({prompt}),
workflow.submit ({steps:[{method,params}]}), workflow.status ({id}),
workflow.cancel ({id}). Unsupported methods return method_unavailable.
memory.search returns {hits:[{path,snippet}]}; inference.ask returns {text}.
No approval tokens are accepted from an untrusted request. Keep consequential
operations disabled without independent verified authorization.

Workflow IDs are unsigned 64-bit integers. Submission returns {id}. Status and
cancellation return {id,state,logs}. States are queued, running, cancelling,
cancelled, succeeded and failed. Logs contain {step,outcome,result?}.
The replay dispatcher accepts system.ping and memory.search steps.
`workflow.replay` ({id}) enqueues a copy of the stored workflow and returns its
new {id}. Application launch is direct-only and accepts fixed `files` and
`terminal` IDs. The browser ID is unavailable until profile isolation is verified.
Persisted memory.search workflow logs store the hit count. Use direct
memory.search to retrieve snippets under the current scope.
