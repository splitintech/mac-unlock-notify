#!/usr/bin/python3
"""Read the current user's foreground macOS console session from ioreg -a."""
import os
import plistlib
import sys
from xml.parsers.expat import ExpatError


def lock_state(data, uid):
    if isinstance(data, list) and len(data) == 1:
        data = data[0]
    if not isinstance(data, dict) or not isinstance(data.get("IOConsoleUsers"), list):
        return None
    current = [
        session for session in data["IOConsoleUsers"]
        if isinstance(session, dict)
        and session.get("kCGSSessionOnConsoleKey") is True
        and session.get("kCGSSessionUserIDKey") == uid
    ]
    if len(current) != 1:
        return None
    # macOS omits the lock property for an active, unlocked session.
    locked = current[0].get("CGSSessionScreenIsLocked", False)
    if isinstance(locked, bool):
        return "locked" if locked else "unlocked"
    return None


if __name__ == "__main__":
    try:
        result = lock_state(plistlib.loads(sys.stdin.buffer.read()), os.getuid())
    except (ValueError, plistlib.InvalidFileException, EOFError, ExpatError):
        result = None
    if result is None:
        sys.exit(1)
    print(result)
