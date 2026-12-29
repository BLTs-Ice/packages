#!/usr/bin/env python3
"""Unlocking a session lock re-applies layout geometry for non-floating views (0029).

Run by check(): test-unlock-reapply-layout.py SOURCE. If the output rotates
while the session is locked, occluded clients can miss the configure or time
out; handle_lock_unlock must re-apply layout geometry and xdg_toplevel_view_configure
must retry when pending_configure_serial == 0 and current != target geometry.
"""
from pathlib import Path
import sys

root = Path(sys.argv[1])
session_lock = (root / 'src/session-lock.c').read_text()
xdg = (root / 'src/xdg.c').read_text()

unlock_start = session_lock.index('\nhandle_lock_unlock(')
unlock_body = session_lock[unlock_start:session_lock.index('\n}\n', unlock_start)]
assert 'view_adjust_for_layout_change(view)' in unlock_body, \
    'handle_lock_unlock must re-apply layout geometry on unlock'
assert '!view->minimized' in unlock_body, \
    'handle_lock_unlock must not touch minimized views'

cfg_start = xdg.index('\nxdg_toplevel_view_configure(')
cfg_body = xdg[cfg_start:xdg.index('\n}\n', cfg_start)]
assert '!view->pending_configure_serial' in cfg_body and 'view->current.width' in cfg_body, \
    'xdg_toplevel_view_configure must retry timed-out configures when current != geo'

print('unlock reapply layout: ok')
