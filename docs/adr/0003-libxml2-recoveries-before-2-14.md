# 3. Accept browser repairs reported by libxml2 before 2.14

Status: accepted (2026-12-02, #214)

## Context

libxml2 2.14 parses HTML as HTML5 does and reports none of the recoverable
errors listed in `parsers.HTML_RECOVERIES_BEFORE_2_14`. The lxml wheels for
Windows bundle libxml2 2.11.9 (#121), which reports each of them where a
browser silently repairs the markup. Live Librus pages produced the first four
codes in that set; the rest came from the suite's fixtures and message bodies
under 2.11. A misplaced html, head or body tag is rejected by 2.14 too.

## Decision

- Every libxml2 version accepts `ERR_TAG_NAME_MISMATCH` (stray closing tags).
- Below libxml2 2.14 only, the parser also accepts the listed codes, each a
  repair a browser makes, including the misplaced html, head or body tag.
- Any other parser error, such as an exhausted allocation, still fails the
  parse. Tables, spans, IDs and bounds are validated on their own afterwards.

## Consequences

- Windows installs parse the same pages as Linux and macOS installs.
- Newer libxml2 behaves as before; the extra set never applies to it.
- A new code seen on an older libxml2 fails as a parse error until it is shown
  to be a browser repair and added to the set.
