"""Route an explicit tile request to this app's mapped Wayfire window."""
import logging
import os

from PySide6.QtCore import QObject, Property, Slot
from wayfire_ipc import request


class WindowGrid(QObject):
    @Property(bool, constant=True)
    def available(self):
        return bool(os.environ.get("WAYFIRE_SOCKET"))

    @Slot(bool)
    def tile(self, right):
        try:
            views = request("window-rules/list-views", {})
            mine = [v for v in views if v.get("pid") == os.getpid() and v.get("mapped")
                    and v.get("role") == "toplevel" and v.get("parent", -1) == -1]
            if len(mine) == 1:
                request("grid/slot_r" if right else "grid/slot_l", {"view_id": mine[0]["id"]})
        except (OSError, EOFError, ValueError, KeyError) as error:
            logging.warning("Window could not be tiled: %s", error)
