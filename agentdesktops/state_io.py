"""Atomic state replacement with bounded Windows reader-sharing retries."""
import os
from pathlib import Path
import time
import uuid


def atomic(path, content):
    path = Path(path)
    if os.name=='nt':
        raw=str(path.absolute())
        if not raw.startswith('\\\\?\\') and len(raw)>200:
            path=Path('\\\\?\\UNC\\'+raw[2:] if raw.startswith('\\\\') else '\\\\?\\'+raw)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
    try:
        temporary.write_bytes(content if isinstance(content, bytes) else content.encode('utf-8'))
        deadline = time.monotonic() + 2
        while True:
            try:
                os.replace(temporary, path)
                return
            except PermissionError:
                # Python readers briefly deny FILE_SHARE_DELETE on Windows.
                if time.monotonic() >= deadline:
                    raise
                time.sleep(.01)
    finally:
        temporary.unlink(missing_ok=True)
