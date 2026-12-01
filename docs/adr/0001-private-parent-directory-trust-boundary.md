# 1. The private parent directory is the local storage trust boundary

## Context

The notification store (`_storage.py`, `notification_persistence.py`) and
attachment files (`files.py`) write to local disk on POSIX and Windows
(`_windows_filesystem.py`). The code has to decide whom it defends against.

## Decision

The trust boundary is a private immediate parent directory, owned by the
current user and closed to other OS principals: POSIX permissions there, a
protected NTFS DACL with only the user and trusted system SIDs on Windows.
The code pins that parent (by handle on Windows, by directory descriptor on
POSIX) before opening anything in it, and commits by owned handles or atomic
no-replace links, never by a path checked earlier.

Out of scope on both platforms:

- a malicious writer running as the same user;
- network and other filesystems that do not keep these guarantees.

## Consequences

- Another OS user cannot replace or read the store or a saved attachment.
- A same-user process can; that matches the documented storage contract
  (API.md: no hostile same-user filesystem isolation claim).
- Checks that only make sense against other principals (sidecar replacement,
  ancestor renames) are written for those, not for same-user writers.
