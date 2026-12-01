# 2. Accept the HTML repairs libxml2 2.11 reports, only below 2.14

## Context

lxml's Windows wheels bundle libxml2 2.11.9; the Linux and macOS wheels have
2.14. libxml2 2.14 parses HTML as HTML5 does and repairs malformed markup
silently, the way a browser does. 2.11 reports the same repairs as errors, so
every page read failed with `PARSE` on Windows (krzysztofbury/librus-mcp#121,
fixed in 1.10.3). Browser HTML also commonly holds stray closing tags, which
every libxml2 version reports (`ERR_TAG_NAME_MISMATCH`).

## Decision

`parsers.HTML_RECOVERIES` accepts `ERR_TAG_NAME_MISMATCH` on every version.
`parsers.HTML_RECOVERIES_BEFORE_2_14` adds, only when `etree.LIBXML_VERSION`
is below 2.14, the repairs a browser also makes:

| libxml2 error | Markup that causes it |
|---|---|
| `ERR_ATTRIBUTE_REDEFINED` | a repeated attribute; the first one is kept |
| `ERR_NAME_REQUIRED` | a stray character where a name belongs |
| `ERR_ENTITYREF_SEMICOL_MISSING` | `&nbsp` without its `;` |
| `HTML_UNKNOWN_TAG` | an element HTML 4 does not list, such as `nobr` |
| `ERR_INVALID_CHAR` | a control character, dropped (2.14 keeps it) |
| `ERR_SPACE_REQUIRED` | `<?` without an XML processing instruction |
| `ERR_GT_REQUIRED` | a start tag the document ends inside |
| `ERR_COMMENT_ABRUPTLY_ENDED` | `<!-->` |
| `HTML_INCORRECTLY_OPENED_COMMENT` | `<!` that starts no comment |
| `HTML_STRUCURE_ERROR` | a misplaced DOCTYPE, `html`, `head` or `body` tag |

The first four were seen on live pages; the rest in the suite's fixtures and
message bodies under 2.11. A misplaced `html`, `head` or `body` tag, which
2.14 rejects too, is accepted only below 2.14.

A text reference without its `;`, which 2.11 keeps as text, is decoded as
2.14 decodes it; an escaped `&` before a name (`&amp;para`) looks the same
once parsed, so a text holding both still fails.

## Consequences

- Linux and macOS (2.14) behave exactly as before.
- Any other parser error, such as a failed allocation or a duplicate ID,
  still fails; semantic tables, spans, IDs and bounds validate independently.
