# 3. Synergia's logged-out page counts as session expiry

## Context

For a session it no longer knows, Synergia answers every page read with
status 200 and a page whose only heading is "Brak dostępu" (`h2.inside`),
without the signed-in menu (`graphic-menu`), not with a 401 or a login
redirect (observed 2026-10-29). A signed-in user's timetable page has no menu
either, so the missing menu alone proves nothing. Some reads end the session
themselves: a GET of `/eusprawiedliwienia` did on 2026-11-23, and on a login
without that module the request ends the session every time
(librus-mcp#136).

The recovery policy users see is in API.md, Errors.

## Decision

- `config.is_logged_out_page` requires both the missing menu and the
  heading; the transport (`transport.py`) and the read path (`service.py`)
  raise `SessionExpiredError` with the private `_logged_out_page` flag set.
- The page proves the request was not applied, so a read without an account
  effect (`SideEffect.NONE` or `SELECT_VIEW`) signs in and repeats once. A
  read with an account effect, such as opening a received message, is not
  repeated; the next call signs in.
- A session that has just signed in and still gets the page is a layout, not
  expiry. For e-Justifications it means the module is off for this login:
  the read fails as `VIEW_DISABLED` and drops the session it ended.
- A send never signs in again by itself, whatever ended the session; the
  caller decides whether to send again.

## Consequences

- A page that stays logged out fails as `ParseError` and cools down instead
  of signing in on every call.
- A multi-page read repeated after the page posts its earlier view
  selections again, within the same budget.
