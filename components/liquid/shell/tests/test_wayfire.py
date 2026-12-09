"""Profile switching, popup placement, and recovery before a compositor is available."""
import contextlib
import io
import os
from pathlib import Path
import socket
import struct
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import wayfire_ipc as ipc
import wayfire_session as session


class WindowRules(unittest.TestCase):
    def test_control_uses_output_relative_workarea(self):
        work = dict(x=10, y=32, width=1410, height=754)
        client = dict(width=398, height=412)
        self.assertEqual(ipc.place_geometry(ipc.CONTROL, client, work),
                         dict(x=1014, y=40, width=398, height=412))

    def test_searchlight_scales_and_leaves_small_window_reachable(self):
        work = dict(x=0, y=34, width=1440, height=742)
        client = dict(width=770, height=417)
        self.assertEqual(ipc.place_geometry(ipc.SEARCH, client, work),
                         dict(x=335, y=130, width=770, height=417))
        self.assertEqual(ipc.place_geometry(ipc.SEARCH, dict(width=700, height=530),
                                            dict(x=0, y=32, width=640, height=480))["y"], 32)
        self.assertIsNone(ipc.place_geometry("foot", client, work))

    def test_wide_files_window_and_compact_control_have_a_gap(self):
        work = dict(x=0, y=33, width=1440, height=757)
        folder = ipc.place_geometry("thunar", dict(width=878, height=586), work)
        control = ipc.place_geometry(ipc.CONTROL, dict(width=353, height=372), work)
        self.assertGreaterEqual(control["x"] - folder["x"] - folder["width"], 24)
        self.assertIsNone(ipc.place_geometry("thunar", dict(width=1300, height=620), work))
        self.assertIsNone(ipc.place_geometry("thunar", dict(width=640, height=450),
                                            dict(x=0, y=20, width=1000, height=700)))

    def test_frame_reads_split_messages_and_rejects_truncation(self):
        client, server = socket.socketpair()
        with client, server, client.makefile("rb") as reader:
            def respond():
                with server.makefile("rb") as peer:
                    self.assertEqual(ipc.read_message(peer), {"method": "test", "data": {"v": 7}})
                payload = b'{"value":7}'
                server.sendall(struct.pack("=I", len(payload)))
                server.sendall(payload[:2])
                server.sendall(payload[2:])
            sender = threading.Thread(target=respond)
            sender.start()
            self.assertEqual(ipc.exchange(client, reader, "test", {"v": 7}), {"value": 7})
            sender.join()
        with self.assertRaises(EOFError):
            ipc.read_message(io.BytesIO(struct.pack("=I", 10) + b"{}"))
        with self.assertRaises(ValueError):
            ipc.read_message(io.BytesIO(struct.pack("=I", ipc.MAX_MESSAGE + 1)))


class Material(unittest.TestCase):
    def select(self, profile, patched, plugins, mapped):
        calls = []
        def reply(_channel, _reader, method, data):
            if method == "wayfire/get-config-option":
                return {"value": plugins}
            calls.append(data)
            return {"result": "ok"}
        with patch.object(ipc, "connection", return_value=contextlib.nullcontext((None, None))), \
             patch.object(ipc, "peer_pid", return_value=123), patch.object(ipc, "exchange", side_effect=reply), \
             patch.object(ipc, "verified_refraction", return_value=patched), \
             patch.object(ipc, "mapped_refraction", return_value=mapped):
            ipc.set_material(profile)
        return calls

    def test_stock_frost_and_opaque_live_toggles(self):
        self.assertEqual(self.select("Auto", False, "ipc grid", False), [{"core/plugins": "ipc grid blur"}])
        self.assertEqual(self.select("Solid", False, "ipc grid blur", False), [{"core/plugins": "ipc grid"}])
        self.assertEqual(self.select("Translucent", False, "ipc grid blur", False), [{"core/plugins": "ipc grid"}])
        self.assertEqual(self.select("Liquid", False, "ipc grid", False), [])

    def test_explicit_refraction_only_on_verified_mapping(self):
        self.assertEqual(self.select("Liquid", True, "ipc blur", True),
                         [{"neinos-optics/refraction": False}, {"neinos-optics/refraction": True}])
        self.assertEqual(self.select("Auto", True, "ipc blur", True), [{"neinos-optics/refraction": False}])


class Recovery(unittest.TestCase):
    def test_explicit_solid_and_pixman_fallback(self):
        with patch.dict(os.environ, {"WLR_RENDERER": "", "NEINOS_DESKTOP_BACKEND": ""}):
            self.assertIn("Solid", session.unavailable_reason({"appearance": "Solid"}))
        with patch.dict(os.environ, {"WLR_RENDERER": "pixman", "NEINOS_DESKTOP_BACKEND": ""}):
            self.assertIn("software", session.unavailable_reason({}))

    def run_child(self, body):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            child = folder / "wayfire"
            child.write_text("#!/bin/sh\n" + body)
            child.chmod(0o700)
            with patch.dict(os.environ, {"XDG_RUNTIME_DIR": work, "XDG_STATE_HOME": work,
                                         "PATH": f"{work}:{os.defpath}"}), \
                 patch.object(session, "unavailable_reason", return_value=""), \
                 patch.object(session, "STARTUP_SECONDS", .65):
                result = session.run({}, folder / "wayfire.ini")
            return result, (folder / "neinos-shell/session.log").read_text()

    def test_failed_launch_recovers(self):
        result, log = self.run_child("exit 7\n")
        self.assertIsNone(result)
        self.assertIn("exit status 7", log)
        self.assertIn("Starting labwc", log)

    def test_native_panel_failure_recovers(self):
        result, log = self.run_child('touch "$(dirname "$NEINOS_WAYFIRE_READY")/failed"\nsleep 8\n')
        self.assertIsNone(result)
        self.assertIn("native panel exited", log)

    def test_ready_clean_logout(self):
        result, log = self.run_child('touch "$NEINOS_WAYFIRE_READY"\nexit 0\n')
        self.assertEqual(result, 0)
        self.assertIn("session closed", log)

    def test_unresponsive_start_recovers(self):
        result, log = self.run_child("sleep 8\n")
        self.assertIsNone(result)
        self.assertIn("timed out", log)
