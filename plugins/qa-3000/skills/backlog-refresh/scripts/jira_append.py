#!/usr/bin/env python3
"""Build Jira edit payloads that append a paragraph to a rich-text field.

Rewriting a rich Jira field from markdown drops its images, tables and
mentions, so the re-check paragraph is appended to the field's HTML instead:
the Atlassian MCP v2 reads and writes rich fields as HTML (it has no ADF) and
keeps the media and mentions of a body fetched as HTML.

Usage:
  jira_append.py PAGE.json [PAGE.json ...] --notes NOTES.json --field FIELD
                 --out DIR [--priority PRIO.json]

  PAGE.json  saved results of searchJiraIssuesUsingJql with
             responseContentFormat=html and FIELD in `fields`, fetched right
             before the write (one file per page). A page whose
             appliedContentFormat is not html is refused: markdown read as
             HTML would flatten the field. A ticket whose page does not carry
             FIELD at all is refused too — only a field the search returned
             without a value counts as empty.
  NOTES      {"KEY": "paragraph text", ...}; `code` in backticks and **bold**
             become <code> and <strong>; an unpaired marker stays literal text
  FIELD      the field id from profile -> Jira (e.g. customfield_12345)
  PRIO       optional {"KEY": "High", ...}; added to the ticket's payload,
             or a priority-only payload for a ticket without a note

Writes one DIR/<KEY>.json per ticket, ready to pass as `fields` to
editJiraIssue with contentFormat=html. A ticket whose field already ends with
a paragraph of the same text (trailing empty paragraphs aside) gets no second
copy, so a re-run after a partial write does not append twice; its priority is
still written, unless the page shows the ticket already has it. Exits 1 when notes,
priorities and tickets do not match, or an input is malformed, so the count in
the draft can be trusted.
"""
import argparse
import html
import json
import pathlib
import re
import sys

MARK = re.compile(r"`([^`]+)`|\*\*([^*]+?)\*\*")
LAST_P = re.compile(r"<p(?:\s[^>]*)?>((?:(?!<p[\s>]).)*?)</p>\s*$", re.S)
EMPTY_TAIL = re.compile(r"(?:<p(?:\s[^>]*)?>(?:\s|&nbsp;|<br\s*/?>)*</p>\s*)+$", re.S)
TAG = re.compile(r"<[^>]+>")


class Malformed(Exception):
    pass


def paragraph(text):
    out, pos = [], 0
    for m in MARK.finditer(text):
        out.append(html.escape(text[pos:m.start()], quote=False))
        if m.group(1) is not None:
            out.append(f"<code>{html.escape(m.group(1), quote=False)}</code>")
        else:
            out.append(f"<strong>{html.escape(m.group(2), quote=False)}</strong>")
        pos = m.end()
    out.append(html.escape(text[pos:], quote=False))
    return "<p>" + "".join(out) + "</p>"


def plain(text):
    """The text the paragraph renders: the note without its markers."""
    return MARK.sub(lambda m: m.group(1) if m.group(1) is not None else m.group(2), text)


def squash(text):
    return " ".join(text.split())


def last_paragraph_text(body):
    """The text of the last non-empty paragraph, when the body ends with paragraphs."""
    m = LAST_P.search(EMPTY_TAIL.sub("", body))
    return squash(html.unescape(TAG.sub("", m.group(1)))) if m else None


def page_issues(data, page):
    """The `issues` of a v2 search page, refused unless the page says it is HTML."""
    if isinstance(data, dict) and isinstance(data.get("data"), dict):
        data = data["data"]
    if not isinstance(data, dict):
        raise Malformed(f"{page}: not a search page")
    fmt = data.get("appliedContentFormat")
    if fmt != "html":
        raise Malformed(f"{page}: appliedContentFormat is {fmt!r}, not 'html' — "
                        "fetch with responseContentFormat=html")
    items = data.get("issues")
    if not isinstance(items, list):
        raise Malformed(f"{page}: no `issues` list")
    return items


def field_value(fields, field_id):
    """The field's value, "" for a field returned empty; Malformed when it is absent.

    A system field sits in `fields`; v2 puts a custom one under `customFields`,
    keyed by its name, and leaves out `value` when the field is empty.
    """
    if field_id in fields:
        value = fields[field_id]
        return "" if value is None else value
    custom = fields.get("customFields")
    if custom is not None and not isinstance(custom, dict):
        raise Malformed(f"`customFields` is a {type(custom).__name__}, not an object")
    for entry in (custom or {}).values():
        if isinstance(entry, dict) and entry.get("id") == field_id:
            value = entry.get("value")
            return "" if value is None else value
    raise Malformed(f"{field_id} is not in the page — add it to the search's `fields`")


def fail(msg):
    print(f"error: {msg}", file=sys.stderr)
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pages", nargs="+")
    ap.add_argument("--notes", required=True)
    ap.add_argument("--field", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--priority")
    a = ap.parse_args()

    notes = json.load(open(a.notes))
    prios = json.load(open(a.priority)) if a.priority else {}
    if not isinstance(notes, dict) or not all(isinstance(v, str) and v.strip() for v in notes.values()):
        return fail("notes must be an object of non-empty strings")

    issues = {}
    for page in a.pages:
        try:
            items = page_issues(json.load(open(page)), page)
        except Malformed as e:
            return fail(str(e))
        for issue in items:
            if not isinstance(issue, dict) or "key" not in issue:
                return fail(f"{page}: an issue without a key")
            issues[issue["key"]] = issue

    errors = 0
    for key in sorted(set(notes) - set(issues)):
        print(f"note without a ticket in the pages: {key}", file=sys.stderr); errors += 1
    for key in sorted(set(prios) - set(issues)):
        print(f"priority without a ticket in the pages: {key}", file=sys.stderr); errors += 1
    for key in sorted(set(issues) - set(notes) - set(prios)):
        print(f"ticket without a note (skipped): {key}", file=sys.stderr)

    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    written = skipped = 0
    for key in sorted((set(notes) | set(prios)) & set(issues)):
        if key not in notes:
            (out / f"{key}.json").write_text(json.dumps({"priority": {"name": prios[key]}}))
            written += 1; continue
        fields = issues[key].get("fields")
        if not isinstance(fields, dict):
            print(f"{key}: no `fields` object", file=sys.stderr); errors += 1; continue
        try:
            body = field_value(fields, a.field)
        except Malformed as e:
            print(f"{key}: {e}", file=sys.stderr); errors += 1; continue
        if not isinstance(body, str):
            print(f"{key}: {a.field} is not HTML — fetch with responseContentFormat=html", file=sys.stderr)
            errors += 1; continue
        if last_paragraph_text(body) == squash(plain(notes[key])):
            # The paragraph is in; the priority may not be (a write that stopped half way, or a priority
            # changed since). It is skipped only when the page shows the ticket already has it.
            current = fields.get("priority")
            if key in prios and not (isinstance(current, dict) and current.get("name") == prios[key]):
                print(f"{key}: already ends with this paragraph (priority only)", file=sys.stderr)
                (out / f"{key}.json").write_text(json.dumps({"priority": {"name": prios[key]}}))
                written += 1; continue
            print(f"{key}: already ends with this paragraph (skipped)", file=sys.stderr)
            skipped += 1; continue
        payload = {a.field: body + paragraph(notes[key])}
        if key in prios:
            payload["priority"] = {"name": prios[key]}
        (out / f"{key}.json").write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
        written += 1
    print(f"{written} payloads in {out}, {skipped} already up to date, {errors} errors")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
