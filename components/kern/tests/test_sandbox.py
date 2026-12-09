import errno
import os
from pathlib import Path
import socket
import subprocess
import sys
import unittest
from unittest import mock


KERN = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KERN))
import sandbox


def estimate():
    return {
        "version": 1, "title": "Estimate",
        "fields": [{"id": "n", "label": "Count", "kind": "number", "default": 3}],
        "outputs": [{"id": "cost", "label": "Cost", "op": "multiply", "args": ["n", "n"]}],
    }


def inspect_filter():
    # This separate test process doesn't accept a graph or execute user code.
    # Its harmless reads distinguish a working filter (EPERM) from exhaustion
    # of the descriptor limit (EMFILE) or an invalid descriptor (EBADF).
    from _kern_worker import _lock_down

    with open(__file__, "rb") as stream:
        assert stream.read(1)
    _lock_down()
    operations = (
        lambda: os.open(__file__, os.O_RDONLY),
        lambda: socket.socket(socket.AF_UNIX, socket.SOCK_STREAM),
        lambda: os.write(2, b""),
        lambda: os.read(1, 0),
    )
    for operation in operations:
        try:
            operation()
        except OSError as exc:
            if exc.errno == errno.EPERM:
                continue
        os._exit(1)
    os.write(1, b"four denied calls")
    os._exit(0)


def inspect_missing_filter():
    import _kern_worker

    load_library = _kern_worker.ctypes.CDLL

    def without_seccomp(name, *args, **kwargs):
        if name == "libseccomp.so.2":
            raise OSError("test system has no libseccomp")
        return load_library(name, *args, **kwargs)

    with mock.patch.object(_kern_worker.ctypes, "CDLL", without_seccomp):
        with mock.patch.object(_kern_worker, "_serve") as serve:
            try:
                _kern_worker.main()
            except OSError as exc:
                if str(exc) != "test system has no libseccomp":
                    raise
                serve.assert_not_called()
                return
    raise AssertionError("worker accepted a missing containment dependency")


class SandboxTests(unittest.TestCase):
    def test_graph_runs_with_fixed_interpreter_and_clean_descriptors(self):
        with mock.patch.object(subprocess, "Popen", wraps=subprocess.Popen) as launch:
            self.assertEqual(sandbox.run(estimate(), {"n": 5}), {"cost": 25})
        args, kwargs = launch.call_args
        self.assertEqual(args[0], ["/usr/bin/python3", "-I", "-B", "-S", str(sandbox._WORKER)])
        self.assertEqual(kwargs["env"], {})
        self.assertEqual(kwargs["cwd"], "/")
        self.assertIs(kwargs["close_fds"], True)
        self.assertNotIn("pass_fds", kwargs)
        self.assertIs(kwargs["start_new_session"], True)
        self.assertEqual(kwargs["stderr"], subprocess.DEVNULL)

    def test_denies_file_socket_and_other_descriptor_access(self):
        result = subprocess.run(
            ["/usr/bin/python3", "-I", "-B", "-S", __file__, "--inspect-filter"],
            cwd="/", env={}, close_fds=True, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=8, check=True,
        )
        self.assertEqual(result.stdout, b"four denied calls")

    def test_worker_validation_error_preserves_reason(self):
        graph = estimate()
        graph["outputs"][0]["op"] = "unknown"
        with self.assertRaisesRegex(ValueError, "unknown semantic operation"):
            sandbox.run(graph, {})

    def test_large_valid_graph_crosses_pipe_capacity(self):
        value = "\x00" * 1024
        fields = [{"id": f"v{i}", "label": "Text", "kind": "text", "default": value}
                  for i in range(63)]
        graph = {"version": 1, "title": "Text comparison", "fields": fields, "outputs": [
            {"id": "match", "label": "Match", "op": "equals", "args": ["v0", "v62"]}]}
        self.assertEqual(sandbox.run(graph, {f["id"]: value for f in fields}), {"match": True})

    def test_large_valid_response_crosses_pipe_capacity(self):
        value = "\x00" * 512
        graph = {"version": 1, "title": "Text", "fields": [
            {"id": "v", "label": "Text", "kind": "text", "default": value}], "outputs": [
                {"id": f"r{i}", "label": "Copy", "op": "concat", "args": ["v", "v"]}
                for i in range(63)]}
        self.assertEqual(sandbox.run(graph, {}), {f"r{i}": value * 2 for i in range(63)})

    def test_parent_bounds_request_and_response(self):
        with self.assertRaisesRegex(ValueError, "request exceeds"):
            sandbox.run("x" * sandbox.REQUEST_BYTES, {})
        with mock.patch.object(sandbox, "RESPONSE_BYTES", 8):
            with self.assertRaisesRegex(ValueError, "response exceeds"):
                sandbox.run(estimate(), {})

    def test_expired_deadline_terminates_and_reaps_worker(self):
        with mock.patch.object(sandbox, "WALL_SECONDS", 0):
            with self.assertRaisesRegex(ValueError, "timed out"):
                sandbox.run(estimate(), {})
        self.assertEqual(sandbox.run(estimate(), {}), {"cost": 9})

    def test_worker_start_failure_fails_closed(self):
        with mock.patch.object(sandbox, "_PYTHON", "/nonexistent/kern-python"):
            with self.assertRaisesRegex(ValueError, "evaluator is unavailable"):
                sandbox.run(estimate(), {})

    def test_missing_seccomp_fails_before_reading_input(self):
        subprocess.run(
            ["/usr/bin/python3", "-I", "-B", "-S", __file__, "--without-filter"],
            cwd="/", env={}, close_fds=True, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=8, check=True,
        )


if __name__ == "__main__":
    if sys.argv[1:] == ["--inspect-filter"]:
        inspect_filter()
    if sys.argv[1:] == ["--without-filter"]:
        inspect_missing_filter()
        sys.exit(0)
    unittest.main()
