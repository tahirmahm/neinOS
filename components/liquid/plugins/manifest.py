"""Screen a selected Fabric declaration before showing its access review."""

import json
import os
from pathlib import Path
import re
import stat
import unicodedata


MAX_MANIFEST = 4096
MAX_TEXT = 8192
EXAMPLE_ID = "org.neinos.normalize-whitespace"
OPERATIONS = {
    "normalize_whitespace": ("Normalize whitespace", "Clean up extra spaces and line breaks in pasted text."),
    "word_count": ("Count words", "Count words, lines and UTF-8 bytes in pasted text."),
}
SCOPES = ("dependencies", "filesystem_scopes", "network_scopes", "credentials")
FIELDS = {
    "manifest_version", "api_version", "id", "version", "publisher", "provenance",
    "role", "operation", "requested_capabilities", "budgets", "lifecycle", *SCOPES,
}
IDENTIFIER = re.compile(r"[a-z](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z](?:[a-z0-9-]*[a-z0-9])?){2,}")
VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")


def display_label(value):
    return "".join(character for character in value
                   if unicodedata.category(character) not in {"Cc", "Cf", "Cs"})


def _unique_object(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Duplicate manifest field")
    return data


def load_manifest(path: Path):
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as file:
        if not stat.S_ISREG(os.fstat(file.fileno()).st_mode):
            raise ValueError("Choose a regular JSON file.")
        raw = file.read(MAX_MANIFEST + 1)
    if len(raw) > MAX_MANIFEST:
        raise ValueError("The manifest must be 4 KiB or smaller.")
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    except (ValueError, RecursionError) as error:
        raise ValueError("Choose a valid UTF-8 JSON manifest.") from error
    if not isinstance(data, dict) or data.keys() != FIELDS:
        raise ValueError("The manifest fields do not match the Fabric v1 format.")
    if any(type(data[field]) is not int or data[field] != 1 for field in ("manifest_version", "api_version")):
        raise ValueError("Choose a Fabric v1 manifest.")
    if data["requested_capabilities"] != ["caller_text"] or any(data[scope] != [] for scope in SCOPES):
        raise ValueError("Plugins can request access only to text entered in this window.")
    operation = data["operation"]
    if (not isinstance(operation, str) or operation not in OPERATIONS
            or data["role"] != "document" or data["lifecycle"] != "manual"):
        raise ValueError("Choose a manual text plugin with a supported document action.")
    identifier = data["id"]
    if not isinstance(identifier, str) or len(identifier) > 96 or not IDENTIFIER.fullmatch(identifier):
        raise ValueError("The plugin identifier is invalid.")
    version = data["version"]
    if (not isinstance(version, str) or len(version) > 32 or not VERSION.fullmatch(version)
            or any(int(part) > 2**32 - 1 for part in version.split("."))):
        raise ValueError("The plugin version must have three valid number groups.")
    for key, limit in (("publisher", 96), ("provenance", 240)):
        value = data[key]
        if (not isinstance(value, str) or not value.strip() or display_label(value) != value
                or len(value.encode("utf-8")) > limit):
            raise ValueError("Check the publisher and source labels in the manifest.")
    budgets = data["budgets"]
    if (not isinstance(budgets, dict) or budgets.keys() != {"input_bytes", "output_bytes"}
            or any(type(value) is not int or not 1 <= value <= MAX_TEXT for value in budgets.values())):
        raise ValueError("Each text limit must be between 1 and 8,192 bytes.")
    return data
