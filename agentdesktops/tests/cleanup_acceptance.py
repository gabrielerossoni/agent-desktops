"""Close only recorded owned acceptance fixtures and their empty test desktops."""
import json
import time

from agentdesktops import native
from agentdesktops.broker import ROOT


def main():
    desktops = native.Desktops(ROOT / ".tools/downloads/VirtualDesktopAccessor.dll")
    removed = 0
    # Test runs are isolated. Never rewrite a live broker's production jobs.json.
    for path in (ROOT / "data/agentdesktops/acceptance/runs").glob("*/jobs.json"):
        for job in json.loads(path.read_text(encoding="utf-8")):
            if not job["activity"].startswith("acceptance-"):
                continue
            for pid, token in job["processes"].items():
                try:
                    native.require_identity(int(pid), token)
                except (OSError, RuntimeError):
                    continue
                for window in native.windows({int(pid)}, include_hidden=True):
                    try:
                        if desktops.window_desktop(window["hwnd"]) == job["desktop"]:
                            native.USER.PostMessageW(window["hwnd"], 0x10, 0, 0)
                    except OSError:
                        continue
            time.sleep(0.3)
            try:
                removed += int(desktops.remove_if_empty(job["desktop"]))
            except RuntimeError:
                pass
    print(json.dumps({"empty_test_desktops_removed": removed, "desktop_count": desktops.inspect()["count"]}))


if __name__ == "__main__":
    main()
