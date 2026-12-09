#!/usr/bin/env python3
"""Native Workflows and Live Projects workspace."""

import argparse
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
import re
import sqlite3
import sys
from threading import Thread
from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QObject, QProcess, Property, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from library import Library, RUNNING, STATES, clean_text, project_intent, report_name, source_name, step_specs, task_steps
from local_rpc import LocalRpc


ERRORS = {
    "service_unavailable": "The system service is unavailable. Try again when it has started.",
    "request_timeout": "The service took too long to reply. Check activity before trying again.",
    "incomplete_reply": "The service restarted or closed the connection. Check activity before trying again.",
    "inference_unavailable": "Set up a local model and authorize a project folder in Intelligence.",
    "method_unavailable": "Authorize a project folder in Intelligence to use this action.",
    "unknown_method": "Authorize a project folder in Intelligence to use this action.",
    "source_unavailable": "The source file is missing or unavailable within the authorized folder.",
    "source_changed": "The inputs changed. Check for changes and review a new copy before saving.",
    "destination_exists": "That filename is already in use. Choose a new name to preserve existing files.",
    "commit_uncertain": "Check the project folder for the output before retrying.",
    "verification_failed": "The amounts must contain one whole number on each line.",
    "intent_not_found": "This Live Project is unavailable in the currently authorized folder.",
    "intent_budget": "This project exceeded its processing limit. Use shorter source files.",
    "task_unavailable": "The system service no longer has this run.",
    "busy": "The service is processing another request. Try again in a moment.",
    "invalid_params": "The input does not match the requirements for this action.",
    "denied": "The approval or permission expired. Review the current request before continuing.",
    "workflow_rejected": "The workflow is invalid or the run queue is full.",
}
TRACE_LABELS = {
    "brief": "Brief file", "summary": "Cleaned brief", "amounts": "Amounts file",
    "total": "Total", "combine": "Combined report", "report": "Report preview",
}
TRACE_REASONS = {
    "reused": "Kept the previous result", "observation_changed": "Source file changed",
    "dependency_changed": "Updated with new input", "no_previous_result": "Calculated for the first time",
    "permission_changed": "Checked changed access", "intent_changed": "Project definition changed",
}


def current_preferences(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        scheme = data.get("scheme", "system")
        return {
            "scheme": scheme if scheme in {"light", "dark", "system"} else "system",
            "reducedMotion": data.get("reducedMotion", False) is True,
        }
    except (OSError, ValueError, AttributeError):
        return {"scheme": "system", "reducedMotion": False}


def render_logs(status, engine, definition):
    if engine == "agent":
        detail = status.get("detail")
        if status.get("state") == "failed" and detail:
            failure = detail.strip().casefold()
            if failure in {
                "document execution timed out",
                "the local model took too long to prepare the report. try a shorter request.",
            }:
                return ["The local model took too long to prepare the report. Try a shorter request."]
            if "model" in failure or "provider" in failure:
                return ["Check the local model in Intelligence and try again."]
            return ["The report could not be prepared. Check the project files and model in Intelligence."]
        receipt = status.get("receipt")
        if isinstance(receipt, dict):
            return [f"Saved {status.get('output', 'the reviewed report')} in the project folder."]
        history = status.get("history")
        if isinstance(history, dict) and type(history.get("model_calls")) is int:
            return [f"Model calls made: {history['model_calls']}"]
        return []
    result = []
    steps = definition["steps"]
    for log in status.get("logs", []):
        number = log.get("step", 0)
        if number == 0:
            result.append("The run was interrupted before completion.")
            continue
        if not 1 <= number <= len(steps):
            continue
        output = log.get("result", {})
        if log.get("outcome") != "succeeded":
            result.append(f"Step {number} could not finish. Check the project index and input words.")
        elif steps[number - 1]["kind"] == "search":
            count = output.get("hit_count", 0)
            result.append(f"Step {number} found {count} matching file{'s' if count != 1 else ''}.")
        else:
            result.append(f"Step {number} confirmed that the system service is ready.")
    return result


def public_draft(payload):
    if not isinstance(payload, dict):
        return {}
    path, body, seal = payload.get("path"), payload.get("text"), payload.get("proposal")
    if not all(isinstance(value, str) and value for value in (path, body, seal)) or not re.fullmatch(r"[a-f0-9]{64}", seal):
        return {}
    sources = payload.get("sources", [])
    names = [entry["path"] for entry in sources if isinstance(entry, dict) and isinstance(entry.get("path"), str)] \
        if isinstance(sources, list) else []
    return {"path": path, "body": body, "sources": names}


def report_model_readiness():
    # Resolve the shared implementation from the application install tree.
    # The current directory and Python's import search path cannot select it.
    path = Path(__file__).resolve().parents[1] / "intelligence/model_setup.py"
    try:
        spec = spec_from_file_location("neinos_report_model_setup", path)
        if spec is None or spec.loader is None:
            raise ImportError
        setup = module_from_spec(spec)
        spec.loader.exec_module(setup)
    except (ImportError, OSError):
        return "The model setup could not open. Check Intelligence Settings."

    try:
        setup.ModelSetup().ensure_ready()
    except setup.SetupError as error:
        return str(error)
    except (OSError, ValueError):
        return "The local model could not start. Check Intelligence Settings."
    return ""


class Workspace(QObject):
    changed = Signal()
    preferencesChanged = Signal()
    reportModelChecked = Signal(str)

    def __init__(self, mode="workflows"):
        super().__init__()
        self.mode = mode
        config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
        self.pref_path = config / "neinos-shell/settings.json"
        self.prefs = current_preferences(self.pref_path)
        self.pref_watch = QFileSystemWatcher(self)
        self.pref_watch.directoryChanged.connect(self.update_preferences)
        self.pref_watch.fileChanged.connect(self.update_preferences)
        self.watch_preferences()
        self.rpc = LocalRpc(self)
        self.poll_rpc = LocalRpc(self)
        self.poll = QTimer(self)
        self.poll.setInterval(1700)
        self.poll.timeout.connect(self.refresh_run)
        self.reportModelChecked.connect(self.start_prepared_report, Qt.ConnectionType.QueuedConnection)
        self._preparing_report = None
        self._busy = False
        self._message = ""
        self._tone = "info"
        self._workflows = []
        self._runs = []
        self._projects = []
        self._workflow = ""
        self._run = ""
        self._project = ""
        self._run_logs = []
        self._run_draft = {}
        self._matches = []
        self._project_info = {}
        self._project_draft = {}
        self._tab = mode
        try:
            self.library = Library()
            self.refresh_library()
        except (OSError, sqlite3.Error, ValueError):
            self.library = None
            self.message("Your saved library could not be opened. Check your local data folder.", "error")

    @Property(str, constant=True)
    def startMode(self):
        return self.mode

    @Property("QVariantMap", notify=preferencesChanged)
    def preferences(self):
        return self.prefs

    def watch_preferences(self):
        for path in (self.pref_path.parent.parent, self.pref_path.parent):
            if path.is_dir() and str(path) not in self.pref_watch.directories():
                self.pref_watch.addPath(str(path))
        if self.pref_path.is_file() and str(self.pref_path) not in self.pref_watch.files():
            self.pref_watch.addPath(str(self.pref_path))

    def update_preferences(self, _path):
        self.watch_preferences()
        latest = current_preferences(self.pref_path)
        if latest != self.prefs:
            self.prefs = latest
            self.preferencesChanged.emit()

    @Slot()
    def shutdown(self):
        self._preparing_report = None
        self.poll.stop()
        self.poll_rpc.discard()
        self.rpc.discard()

    @Property("QVariantMap", notify=changed)
    def view(self):
        run = self.selected_run() or {}
        return {
            "available": self.library is not None, "busy": self._busy,
            "message": self._message, "tone": self._tone,
            "workflows": self._workflows, "activeWorkflow": self._workflow,
            "runs": [{"key": item["key"], "started": item["started"],
                      "label": STATES.get(item["state"], "Checking state")}
                     for item in self._runs],
            "activeRun": self._run, "runLabel": STATES.get(run.get("state"), ""),
            "canCancel": run.get("state") in {"queued", "running", "awaiting_approval"},
            "canReplay": run.get("engine") == "workflow" and run.get("state") in {"succeeded", "failed", "cancelled"},
            "canShowMatches": run.get("state") == "succeeded" and run.get("engine") == "workflow"
            and any(step["kind"] == "search" for step in run.get("definition", {}).get("steps", [])),
            "runLog": self._run_logs, "runDraft": public_draft(self._run_draft), "matches": self._matches,
            "projects": self._projects, "activeProject": self._project,
            "projectInfo": self._project_info, "projectDraft": public_draft(self._project_draft),
        }

    def message(self, text, tone="info"):
        self._message, self._tone = text, tone
        self.changed.emit()

    def selected_run(self):
        return next((run for run in self._runs if run["key"] == self._run), None)

    def selected_project(self):
        return next((project for project in self._projects if project["id"] == self._project), None)

    def refresh_library(self):
        self._workflows = self.library.workflows()
        self._projects = self.library.projects()
        self.refresh_runs()

    def refresh_runs(self):
        self._runs = self.library.runs(self._workflow) if self._workflow else []

    def report_error(self, code):
        self.message(ERRORS.get(code, "The system service could not complete this action."), "error")

    def invoke(self, method, params, receive, timeout=8000, failed=None):
        if self._busy or self.library is None:
            return
        self._busy = True
        self.message("Working…", "busy")

        def complete(payload):
            self._busy = False
            self._message, self._tone = "", "info"
            try:
                receive(payload)
            except (OSError, ValueError, sqlite3.Error):
                self.message("The request returned, but your local library could not be updated. Check activity.", "error")
            self.changed.emit()

        def reject(code):
            self._busy = False
            (failed or self.report_error)(code)

        self.rpc.invoke(method, params, complete, reject, timeout)

    @Slot(str)
    def chooseTab(self, tab):
        self._tab = tab
        if tab == "workflows":
            self.refresh_run()
        else:
            self.poll.stop()
            self.poll_rpc.discard()
        self.changed.emit()

    @Slot(str)
    def selectWorkflow(self, key):
        self._workflow = key
        self.refresh_runs()
        self.selectRun(self._runs[0]["key"] if self._runs else "")

    @Slot(str, str, str, "QVariantList", str, str, result=bool)
    def saveWorkflow(self, key, title, recipe, raw_steps, objective, destination):
        if self.library is None:
            return False
        try:
            name = clean_text(title, 100, "Give the workflow a short name.")
            if recipe == "report":
                definition = {"kind": "report", "objective": clean_text(
                    objective, 1024, "Describe the report in up to 1024 bytes.", multiline=True),
                    "output": report_name(destination)}
            elif recipe == "offline":
                definition = {"kind": "offline", "steps": step_specs(raw_steps)}
            else:
                raise ValueError("Choose a supported workflow type.")
            key = self.library.save(key, name, definition)
            self.refresh_library()
            self.selectWorkflow(key)
            self.message("Workflow saved.", "success")
            return True
        except ValueError as error:
            self.message(str(error), "error")
        except sqlite3.Error:
            self.message("The saved workflow could not be updated.", "error")
        return False

    @Slot(str, result=bool)
    def duplicateWorkflow(self, key):
        item = next((entry for entry in self._workflows if entry["id"] == key), None)
        if item is None:
            return False
        name = ("Copy of " + item["name"]).encode("utf-8")[:100].decode("utf-8", errors="ignore")
        return self.saveWorkflow("", name, item["kind"], item.get("steps", []),
                                 item.get("objective", ""), item.get("output", ""))

    @Slot(str, result=bool)
    def deleteWorkflow(self, key):
        try:
            self.library.delete(key)
            self.refresh_library()
            self.selectWorkflow("")
            self.message("Removed the saved workflow and its local history.", "success")
            return True
        except ValueError as error:
            self.message(str(error), "error")
        except sqlite3.Error:
            self.message("The saved workflow could not be removed.", "error")
        return False

    def record(self, key, definition, engine, reply):
        remote = reply.get("id")
        if type(remote) is not int or remote < 1:
            self.message("The service returned an invalid run reference.", "error")
            return
        state = reply.get("state", "queued")
        run_key = self.library.record_run(key, remote, engine, state, definition)
        if self._workflow == key:
            self.refresh_runs()
            self.selectRun(run_key)
        self.message("Run submitted.", "success")

    @Slot(str, str)
    def runWorkflow(self, key, new_output):
        if self._busy or self.library is None:
            return
        item = next((entry for entry in self._workflows if entry["id"] == key), None)
        if item is None:
            return
        definition = {k: v for k, v in item.items() if k not in {"id", "name"}}
        try:
            if item["kind"] == "report":
                definition["output"] = report_name(new_output or item["output"])
                self._preparing_report = (key, definition)
                self._busy = True
                self.message("Preparing the selected model…", "busy")
                Thread(target=self.check_report_model, daemon=True).start()
            else:
                self.invoke("workflow.submit", {"steps": task_steps(item["steps"])},
                            lambda reply: self.record(key, definition, "workflow", reply))
        except ValueError as error:
            self.message(str(error), "error")

    def check_report_model(self):
        error = report_model_readiness()
        try:
            self.reportModelChecked.emit(error)
        except RuntimeError:
            # The window may close while the user service is loading the model.
            pass

    @Slot(str)
    def start_prepared_report(self, error):
        pending = self._preparing_report
        self._preparing_report = None
        if pending is None:
            return
        self._busy = False
        if error:
            self.message(error, "error")
            return
        key, definition = pending
        self.invoke("agents.start", {"objective": definition["objective"], "output": definition["output"]},
                    lambda reply: self.record(key, definition, "agent", reply))

    @Slot(str)
    def selectRun(self, key):
        self._run = key
        self._run_logs = []
        self._run_draft = {}
        self._matches = []
        self.poll.stop()
        self.poll_rpc.discard()
        self.refresh_run()
        self.changed.emit()

    def refresh_run(self):
        run = self.selected_run()
        if not run or self._tab != "workflows" or self._busy:
            return
        method = "workflow.status" if run["engine"] == "workflow" else "agents.status"
        self.poll_rpc.invoke(method, {"id": run["remote"]},
                             lambda response: self.read_run(run, response),
                             lambda code: self.poll_failed(run, code))

    def poll_failed(self, run, code):
        if run["key"] != self._run:
            return
        self.poll.stop()
        self._run_draft = {}
        if not self._busy:
            self.report_error(code)

    def read_run(self, run, response):
        if self._run != run["key"] or response.get("id") != run["remote"]:
            return
        state = response.get("state")
        if state not in STATES:
            self.message("The system service reported an unknown run state.", "error")
            return
        try:
            if state != run["state"]:
                self.library.change_state(run["key"], state)
                self.refresh_runs()
        except sqlite3.Error:
            self.message("The latest run state could not be saved locally.", "error")
        self._run_logs = render_logs(response, run["engine"], run["definition"])
        self._run_draft = response.get("draft", {}) if state == "awaiting_approval" else {}
        if state in RUNNING:
            self.poll.start()
        else:
            self.poll.stop()
        self.changed.emit()

    @Slot()
    def refreshSelectedRun(self):
        self.refresh_run()

    @Slot()
    def cancelRun(self):
        run = self.selected_run()
        if not run or run["state"] not in {"queued", "running", "awaiting_approval"}:
            return
        method = "workflow.cancel" if run["engine"] == "workflow" else "agents.cancel"
        self.poll_rpc.discard()
        self.invoke(method, {"id": run["remote"]}, lambda reply: self.read_run(run, reply))

    @Slot()
    def replayRun(self):
        run = self.selected_run()
        if not run or run["engine"] != "workflow" or run["state"] not in {"succeeded", "failed", "cancelled"}:
            return
        key = self._workflow
        self.invoke("workflow.replay", {"id": run["remote"]},
                    lambda reply: self.record(key, run["definition"], "workflow", reply))

    @Slot()
    def approveRun(self):
        run = self.selected_run()
        if not run or run["state"] != "awaiting_approval" or not public_draft(self._run_draft):
            return
        seal = self._run_draft["proposal"]
        self._run_draft = {}
        self.poll_rpc.discard()
        self.invoke("agents.approve", {"id": run["remote"], "proposal": seal},
                    lambda reply: self.read_run(run, reply))

    @Slot()
    def currentMatches(self):
        run = self.selected_run()
        if not run or run["engine"] != "workflow" or run["state"] != "succeeded":
            return
        steps = [step for step in run["definition"]["steps"] if step["kind"] == "search"]
        self._matches = []

        def fetch(index):
            if index >= len(steps) or self._run != run["key"]:
                self.message("Current matches checked.", "success")
                return
            step = steps[index]

            def show(payload):
                paths = [hit["path"] for hit in payload.get("hits", []) if isinstance(hit.get("path"), str)]
                self._matches.append({"query": step["query"], "paths": paths})
                fetch(index + 1)

            self.invoke("memory.search", {"query": step["query"], "limit": step["limit"]}, show)

        fetch(0)

    @Slot()
    def openProjectSettings(self):
        started, _ = QProcess.startDetached("neinos-intelligence", ["models"])
        if not started:
            self.message("Intelligence Settings could not be opened.", "error")

    @Slot(str, str, str, result=bool)
    def createProject(self, title, brief, amounts):
        if self.library is None or self._busy:
            return False
        try:
            title = clean_text(title, 100, "Give the Live Project a short name.")
            brief, amounts = source_name(brief), source_name(amounts)
            if brief == amounts:
                raise ValueError("Choose a separate brief and amounts file.")
            self._project = self.library.create_project(title, brief, amounts)
            self.refresh_library()
            self._project_info, self._project_draft = {}, {}
            self.registerProject()
            return True
        except ValueError as error:
            self.message(str(error), "error")
        except sqlite3.Error:
            self.message("The Live Project could not be added to your library.", "error")
        return False

    @Slot()
    def registerProject(self):
        project = self.selected_project()
        if not project or project["registered"]:
            return
        definition = project_intent(project)

        def registered(_reply):
            self.library.register_project(project["id"])
            self.refresh_library()
            self.message("Live Project saved. Check for changes to prepare its first report.", "success")

        def save_if_missing(code):
            if code == "intent_not_found":
                self.invoke("intents.save", {"intent": definition}, registered)
            else:
                self.report_error(code)

        def recover(reply):
            if reply.get("intent") == definition:
                registered(reply)
            else:
                self.message("The service has a different project definition. Create a new Live Project.", "error")

        self.invoke("intents.inspect", {"id": project["id"]}, recover, failed=save_if_missing)

    @Slot(str)
    def selectProject(self, key):
        self._project = key
        self._project_draft, self._project_info = {}, {}
        project = self.selected_project()
        if project and project["registered"]:
            self.inspectProject()
        self.changed.emit()

    @Slot()
    def inspectProject(self):
        project = self.selected_project()
        if not project or not project["registered"]:
            return

        def display(payload):
            if self._project != project["id"]:
                return
            runs = payload.get("previous_runs", [])
            self.read_project_report(runs[0] if runs else {})
            self._project_info["revisions"] = [
                f"{item['metrics']['reused_nodes']} kept · {len(item['trace']) - item['metrics']['reused_nodes']} updated"
                for item in runs
            ]
            self._project_info["outputs"] = [item["destination"] for item in payload.get("effects", [])
                                             if item.get("status") == "committed"]

        self.invoke("intents.inspect", {"id": project["id"]}, display)

    def read_project_report(self, report):
        traces = report.get("trace", [])
        metrics = report.get("metrics", {})
        kept = metrics.get("reused_nodes", 0)
        changed = sum(row["reason"] == "observation_changed" for row in traces)
        summary = ""
        if traces:
            source_change = f"{changed} source {'file' if changed == 1 else 'files'} changed."
            if all(row["reason"] == "no_previous_result" for row in traces):
                source_change = "First project check."
            summary = (f"{source_change} Kept {kept} results and calculated {len(traces) - kept}. "
                       f"Used {metrics.get('model_calls', 0)} model calls.")
        self._project_info.update({"summary": summary, "hasRun": bool(traces), "trace": [
            {"label": TRACE_LABELS.get(row["node"], "Project step"),
             "detail": TRACE_REASONS.get(row["reason"], "Recalculated")}
            for row in traces
        ]})

    @Slot()
    def repairProject(self):
        project = self.selected_project()
        if not project or not project["registered"]:
            return
        self._project_draft = {}

        def repaired(report):
            if self._project == project["id"]:
                self.read_project_report(report)
                self.message("Report calculation is ready for preview.", "success")

        self.invoke("intents.repair", {"id": project["id"]}, repaired, 20000)

    @Slot(str)
    def previewProject(self, destination):
        project = self.selected_project()
        if not project or not self._project_info.get("hasRun"):
            return
        try:
            name = report_name(destination)
        except ValueError as error:
            self.message(str(error), "error")
            return
        self._project_draft = {}

        def display(payload):
            if self._project == project["id"] and public_draft(payload):
                self._project_draft = payload
                self.message("Review the exact content and filename before saving.")

        self.invoke("intents.prepare", {"id": project["id"], "node": "report", "output": name}, display)

    @Slot()
    def approveProject(self):
        project = self.selected_project()
        if not project or not public_draft(self._project_draft):
            return
        seal = self._project_draft["proposal"]
        self._project_draft = {}

        def saved(receipt):
            if self._project != project["id"]:
                return
            name = receipt["destination"]
            self._project_info["outputs"] = [name, *self._project_info.get("outputs", [])]
            self.message(f"Verified and saved {name} in the project folder.", "success")

        self.invoke("intents.approve", {"id": project["id"], "proposal": seal}, saved)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", nargs="?", choices=("workflows", "live-projects"), default="workflows")
    options = parser.parse_args()
    app = QGuiApplication([sys.argv[0]])
    app.setApplicationName("neinOS Workflows")
    app.setDesktopFileName("org.neinos.Workflows")
    engine = QQmlApplicationEngine()
    workspace = Workspace(options.mode)
    workspace.setParent(engine)
    app.aboutToQuit.connect(workspace.shutdown)
    engine.rootContext().setContextProperty("controller", workspace)
    engine.load(QUrl.fromLocalFile(str(Path(__file__).with_name("Workspace.qml").resolve())))
    return app.exec() if engine.rootObjects() else 1


if __name__ == "__main__":
    sys.exit(main())
