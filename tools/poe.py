#!/usr/bin/env python3
"""
Proof of Edge: the workshop's plan and session guides into the shape the library builds.

The workshop is written as markdown, one guide a session, in the shape
books/proof-of-edge/CONVENTIONS.md describes, and its structure lives in
PLAN.md, the plan of record. This turns the two into the formats the library
already understands, the way tools/bc.py does for the clinical book:

    PLAN.md               ->  curriculum.json        modules, sessions, numbers
    chapters/NN-*.md      ->  src/session-NN.html    the session guides

A module is a part and a session is a chapter. The display number is the
session number, so Session 13 is "13" on the contents page and in the sidebar,
and its page is session-13.html. Every session in PLAN.md is listed. A session
with no guide yet is listed as planned: its title from PLAN.md, in italic and
with no link, which is how the library shows a chapter not yet written
(bc.py, build.py). A session gets its page when its guide exists. Its title
is then the guide's own, so the contents row and the page agree.

What the markdown becomes:

    # Session N: Title          the page title, under "Module X · Name · Session N"
    ## Heading, ### Heading     a section and a subsection, with an id from the words
    **bold** *italic* `code`    the same, with HTML in code and prose escaped
    [text](https://...)         a link; [text](NN-name.md) goes to that session
    - item, 1. item             lists, nested by indentation, holding any block
    ```python ... ```           a code block, kept exactly as written; it scrolls
                                sideways rather than wrapping (pre.aligned.code)
    | a | b |                   the house data table (.evidence), as in spx.py
    > quotation                 an aside (callout brick), as in bc.py and spx.py
    <details><summary>          a block to open. Under a numbered question, as in
                                "Check your understanding", the list becomes the
                                house problem block (.problems, .prob, .sol), the
                                same markup as the trading book's "Check yourself".
                                Anywhere else it is a grind box (details.grind).

Nothing in a guide reaches the page as HTML except <details> and <summary>,
which become the markup above. Every other < is text, so neither code nor prose
can open a tag by accident. A construct this file does not know is refused,
with its file and the text it was found in, and nothing is written.

    python3 tools/poe.py                 regenerate curriculum.json and src/
    python3 tools/poe.py --through 14    publish only the guides of Sessions 0 to 14
    python3 tools/poe.py --check         fail if either is stale, for CI

--through holds back guides that exist but are not ready, for example while
they are still being written. Their sessions stay listed as planned. It
applies to --check as well, so check with the number you built with.

src/ is generated for this book, apart from src/_landing.html, the front door,
which is written by hand. The hand-edited files are PLAN.md, chapters/*.md,
book.json and src/_landing.html. An edit to a session fragment in src/ is lost
on the next run.
"""
import argparse
import html as htmlmod
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import library

SLUG = "proof-of-edge"
DIR = os.path.join(library.BOOKS, SLUG)
CHAPTERS = os.path.join(DIR, "chapters")
SRC = os.path.join(DIR, "src")
PLAN = os.path.join(DIR, "PLAN.md")
BOOKJSON = os.path.join(DIR, "book.json")

GUIDE = re.compile(r"^(\d{2})-[a-z0-9][a-z0-9-]*\.md$")
FRAG = re.compile(r"^session-\d{2}\.html$")
TITLE = re.compile(r"^#\s+Session\s+(\d+):\s+(.+?)\s*$")
MODULE = re.compile(r"^###\s+Module\s+(0|[IVXL]+):\s+(.+?)\s*$")
GOAL = re.compile(r"^\*\*Goal\.\*\*\s+(.*)$")

FENCE = re.compile(r"^( {0,3})(`{3,})([^`]*)$")
LIST = re.compile(r"^( {0,3})([-*+]|\d{1,9}[.)])(?:( +)(.*))?$")
HEADING = re.compile(r"^ {0,3}(#{1,6})(?:\s+(.*?))?\s*$")
QUOTE = re.compile(r"^ {0,3}> ?(.*)$")
HR = re.compile(r"^ {0,3}([-*_])(?:\s*\1){2,}\s*$")
DETAILS = re.compile(r"^\s*<details>\s*(?:<summary>(.*?)</summary>)?\s*$")
SUMMARY = re.compile(r"^\s*<summary>(.*?)</summary>\s*$")
DETAILS_END = re.compile(r"^\s*</details>\s*$")
RAWTAG = re.compile(r"^\s*</?[A-Za-z]")
LINK = re.compile(r"\[([^\[\]]+)\]\(([^()\s]+)\)")
CODE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)")

# The ids the page itself uses: the skip link's target, the sidebar's list,
# the phone's drawer and the bar's menu. A heading must not take one.
RESERVED = {"text", "sb-toc", "mnav", "nav-dest", "references"}


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def attr(t):
    return esc(t).replace('"', "&quot;")


def plain(md):
    """Markdown inline text as plain text: a title or a goal for the curriculum,
    which build.py escapes itself."""
    t = LINK.sub(r"\1", md)
    t = CODE.sub(lambda mo: mo.group(2).strip(), t)
    t = re.sub(r"\*\*(.+?)\*\*", r"\1", t)
    t = re.sub(r"(?<![*\w])\*(?!\s)([^*\n]+?)(?<!\s)\*(?![*\w])", r"\1", t)
    return " ".join(t.split())


def text_of(fragment):
    """The visible text of an HTML fragment."""
    return htmlmod.unescape(re.sub(r"<[^>]+>", "", fragment))


def slugify(text):
    t = text_of(text).lower()
    t = re.sub(r"[^a-z0-9\s-]", "", t)
    t = re.sub(r"\s+", "-", t.strip())
    return re.sub(r"-+", "-", t).strip("-") or "section"


def split_row(row):
    """A table row's cells. A pipe inside a code span or after a backslash is
    part of the cell."""
    s = row.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    out, cur, i, tick = [], [], 0, 0
    while i < len(s):
        ch = s[i]
        if ch == "\\" and s[i + 1:i + 2] == "|":
            cur.append("\\|")
            i += 2
            continue
        if ch == "`":
            n = len(s[i:]) - len(s[i:].lstrip("`"))
            tick = 0 if tick == n else (n if not tick else tick)
            cur.append("`" * n)
            i += n
            continue
        if ch == "|" and not tick:
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
        i += 1
    out.append("".join(cur).strip())
    return out


def fence_close(line, ticks):
    """Whether line closes a fence opened with `ticks` backticks."""
    mo = re.match(r"^ {0,3}(`{3,})\s*$", line)
    return bool(mo) and len(mo.group(1)) >= len(ticks)


# ------------------------------------------------------------------- the plan

def plan():
    """PLAN.md's modules, in order: [{key, title, goal, sessions: [(n, title)]}].

    Read from the "## Modules" section: each "### Module X: Name" heading, its
    "**Goal.**" paragraph, and every table in it whose first column is Session
    and which has a Title column. A title's trailing note in parentheses, such
    as "(the Kalman filter section is an optional deep dive)", is advice for
    whoever teaches it and is left out of the contents."""
    lines = library.read(PLAN).split("\n")
    errs = []
    try:
        a = lines.index("## Modules")
    except ValueError:
        sys.exit("poe: PLAN.md has no '## Modules' section, which is where the "
                 "modules and their sessions are read from")
    end = next((j for j in range(a + 1, len(lines)) if lines[j].startswith("## ")),
               len(lines))
    mods, cur, j = [], None, a + 1
    while j < end:
        line = lines[j]
        mo = MODULE.match(line)
        if mo:
            cur = {"key": mo.group(1), "title": plain(mo.group(2)), "goal": None,
                   "sessions": []}
            mods.append(cur)
            j += 1
            continue
        if cur is None:
            j += 1
            continue
        g = GOAL.match(line)
        if g and cur["goal"] is None:
            buf = [g.group(1)]
            j += 1
            while j < end and lines[j].strip() and not lines[j].lstrip().startswith(("|", "#", "-", "*")):
                buf.append(lines[j].strip())
                j += 1
            cur["goal"] = plain(" ".join(buf))
            continue
        if line.lstrip().startswith("|"):
            rows = []
            while j < end and lines[j].lstrip().startswith("|"):
                rows.append(lines[j])
                j += 1
            head = split_row(rows[0])
            if head and head[0] == "Session" and "Title" in head:
                ti = head.index("Title")
                for r in rows[2:]:
                    cells = split_row(r)
                    if not re.fullmatch(r"\d+", cells[0]):
                        errs.append("PLAN.md: Module %s lists a session %r, which is not a number"
                                    % (cur["key"], cells[0]))
                        continue
                    t = plain(cells[ti]) if ti < len(cells) else ""
                    t = re.sub(r"\s*\([^()]*\)\s*$", "", t)
                    cur["sessions"].append((int(cells[0]), t))
            continue
        j += 1

    nums = [n for m in mods for n, _t in m["sessions"]]
    if not mods:
        errs.append("PLAN.md: no '### Module X: Name' headings under '## Modules'")
    if nums != list(range(len(nums))):
        errs.append("PLAN.md: the sessions are numbered %s; they must run 0, 1, 2 and on, "
                    "once each, in module order" % nums)
    for m in mods:
        if not m["goal"]:
            errs.append("PLAN.md: Module %s has no **Goal.** paragraph" % m["key"])
        if not m["sessions"]:
            errs.append("PLAN.md: Module %s has no session table (first column Session, "
                        "and a Title column)" % m["key"])
    if errs:
        for e in errs:
            print("  error  " + e)
        sys.exit("poe: PLAN.md cannot be read as the plan. Nothing written.")
    return mods


def arc_errors(mods):
    """The landing page lists the modules from book.json's arc. It is the book's
    own copy, so it is not written from here, but it has to say what PLAN.md
    says: one entry per module, in order, with the module's goal."""
    arc = json.loads(library.read(BOOKJSON)).get("arc") or []
    errs = []
    if len(arc) != len(mods):
        errs.append("book.json has %d arc entries for %d modules in PLAN.md"
                    % (len(arc), len(mods)))
    for i, (row, m) in enumerate(zip(arc, mods)):
        want = ["Module %s" % m["key"], m["title"], m["goal"]]
        if [" ".join(htmlmod.unescape(x).split()) for x in row] != want:
            errs.append("book.json arc[%d] does not match PLAN.md. It should read %s"
                        % (i, json.dumps([esc(x) for x in want], ensure_ascii=False)))
    return errs


# ------------------------------------------------------------------ one guide

class Guide:
    """One session guide, on its way to being one HTML fragment."""

    def __init__(self, n, fname, module, published):
        self.n, self.fname, self.module, self.published = n, fname, module, published
        self.errs, self.ids = [], set()
        self.title = None
        self.line = 0               # the line being read, for messages

    def fail(self, msg):
        line = "chapters/%s: %s" % (self.fname, msg)
        if line not in self.errs:
            self.errs.append(line)

    def uid(self, base):
        hid, k = base, 1
        while hid in self.ids or hid in RESERVED:
            k += 1
            hid = "%s-%d" % (base, k)
        self.ids.add(hid)
        return hid

    # ---------------------------------------------------------------- inline
    def href(self, url):
        """Where a link goes on the site, or None for a session not yet
        published. Only absolute links and links to other guides are allowed:
        the site carries no copy of the repository's other files, so any other
        relative link would be dead on it."""
        if re.match(r"^https?://", url) or url.startswith("mailto:"):
            return url
        mo = re.match(r"^(?:\./)?(\d{2})-[a-z0-9-]+\.md(#[A-Za-z0-9_-]+)?$", url)
        if mo:
            n = int(mo.group(1))
            if n == self.n:
                return mo.group(2) or "#"
            return ("session-%02d.html%s" % (n, mo.group(2) or "")) if n in self.published else None
        if url.startswith("#"):
            return url
        self.fail("link to %r: use a full https address, or another guide's file "
                  "name (NN-name.md)" % url)
        return None

    def inline(self, t):
        if "\x00" in t:
            self.fail("a NUL character in the text")
            t = t.replace("\x00", "")
        stash = []

        def keep(h):
            stash.append(h)
            return "\x00%d\x00" % (len(stash) - 1)

        def code(mo):
            c = mo.group(2)
            if c.startswith(" ") and c.endswith(" ") and c.strip():
                c = c[1:-1]
            return keep("<code>%s</code>" % esc(c))

        def emph(s):
            s = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<strong>\1</strong>", s)
            return re.sub(r"(?<![*\w])\*(?!\s)([^*\n]+?)(?<!\s)\*(?![*\w])", r"<em>\1</em>", s)

        def link(mo):
            words, url = emph(esc(mo.group(1))), mo.group(2)
            where = self.href(url)
            if where is None:
                return keep('<span class="xref pending" title="Not published yet">%s</span>' % words)
            return keep('<a href="%s">%s</a>' % (attr(where), words))

        t = CODE.sub(code, t)
        if "`" in t:
            self.fail("an unmatched backtick: %r" % t[:70])
        t = re.sub(r"\\([\\`*_{}\[\]()#+\-.!|<>])", lambda mo: keep(esc(mo.group(1))), t)
        t = re.sub(r"<(https?://[^>\s]+)>",
                   lambda mo: keep('<a href="%s">%s</a>' % (attr(mo.group(1)), esc(mo.group(1)))), t)
        t = LINK.sub(link, t)
        t = emph(esc(t))
        if "**" in t or re.search(r"(?<![\w*])\*(?=[^\s*])", t):
            self.fail("an asterisk survived emphasis: %r" % text_of(t)[:70])
        while "\x00" in t:
            t = re.sub(r"\x00(\d+)\x00", lambda mo: stash[int(mo.group(1))], t)
        return t

    # ---------------------------------------------------------------- blocks
    # parse() turns lines into nodes, and render() nodes into HTML, so that a
    # list can decide how to draw its items once it knows what they hold:
    #   ("p", html)                      a paragraph's inline HTML
    #   ("html", html)                   a finished block
    #   ("details", summary, nodes)      a <details> block
    #   ("list", ordered, start, items, loose)

    @staticmethod
    def starts_block(line):
        return bool(FENCE.match(line) or HEADING.match(line) or QUOTE.match(line)
                    or HR.match(line) or line.lstrip().startswith("|")
                    or LIST.match(line) or DETAILS.match(line) or DETAILS_END.match(line))

    def parse(self, lines):
        nodes, i, n = [], 0, len(lines)
        while i < n:
            line = lines[i]
            if not line.strip():
                i += 1
                continue
            mo = FENCE.match(line)
            if mo:
                i = self.fence(lines, i, mo, nodes)
                continue
            if DETAILS.match(line):
                i = self.details(lines, i, nodes)
                continue
            if DETAILS_END.match(line):
                self.fail("a </details> that closes nothing")
                i += 1
                continue
            mo = HEADING.match(line)
            if mo:
                nodes.append(("html", self.heading(len(mo.group(1)), mo.group(2) or "")))
                i += 1
                continue
            if HR.match(line):
                nodes.append(("html", "<hr>"))
                i += 1
                continue
            if QUOTE.match(line):
                buf = []
                while i < n and QUOTE.match(lines[i]):
                    buf.append(QUOTE.match(lines[i]).group(1))
                    i += 1
                nodes.append(("html", '<div class="callout brick">\n%s\n</div>'
                              % self.render(self.parse(buf))))
                continue
            if line.lstrip().startswith("|"):
                buf = []
                while i < n and lines[i].lstrip().startswith("|"):
                    buf.append(lines[i])
                    i += 1
                nodes.append(("html", self.table(buf)))
                continue
            if LIST.match(line):
                i = self.list_(lines, i, nodes)
                continue
            if re.match(r"^ {4,}\S", line):
                self.fail("an indented block outside a list: %r. Fence code with ```, "
                          "and indent a list item's blocks to its text" % line.strip()[:60])
                i += 1
                continue
            if RAWTAG.match(line):
                self.fail("raw HTML %r: only <details> and <summary> are allowed"
                          % line.strip()[:60])
                i += 1
                continue
            buf = []
            while i < n and lines[i].strip():
                l = lines[i]
                if buf and self.starts_block(l):
                    lm = LIST.match(l)
                    # An ordered list interrupts a paragraph only when it
                    # starts at 1, as in CommonMark.
                    if not (lm and lm.group(2)[0].isdigit() and int(lm.group(2)[:-1]) != 1):
                        break
                buf.append(l.strip())
                i += 1
            nodes.append(("p", self.inline(" ".join(buf))))
        return nodes

    def fence(self, lines, i, mo, nodes):
        pad, ticks, info = len(mo.group(1)), mo.group(2), mo.group(3).strip()
        lang = info.split()[0] if info else ""
        if lang and not re.fullmatch(r"[A-Za-z0-9_+-]+", lang):
            self.fail("a code block's language %r" % lang)
            lang = ""
        buf, i = [], i + 1
        while i < len(lines) and not fence_close(lines[i], ticks):
            l = lines[i]
            k = 0
            while k < pad and k < len(l) and l[k] == " ":
                k += 1
            buf.append(l[k:])
            i += 1
        if i >= len(lines):
            self.fail("a ``` block that is never closed, after %r" % (buf[0][:50] if buf else ""))
        while buf and not buf[0].strip():
            buf.pop(0)
        while buf and not buf[-1].strip():
            buf.pop()
        # pre.aligned keeps every line as written and scrolls sideways on a
        # narrow screen. Code wrapped onto a second line loses its indentation,
        # which in Python is the meaning, and an output table loses its columns.
        nodes.append(("html", '<pre class="aligned code"%s>%s</pre>' % (
            ' data-lang="%s"' % lang.lower() if lang else "", esc("\n".join(buf)))))
        return i + 1

    def details(self, lines, i, nodes):
        mo = DETAILS.match(lines[i])
        summary = mo.group(1)
        i += 1
        if summary is None:
            while i < len(lines) and not lines[i].strip():
                i += 1
            sm = SUMMARY.match(lines[i]) if i < len(lines) else None
            if not sm:
                self.fail("a <details> without a <summary>")
                summary = "Details"
            else:
                summary = sm.group(1)
                i += 1
        depth, buf, ticks = 1, [], None
        while i < len(lines):
            l = lines[i]
            if ticks:
                if fence_close(l, ticks):
                    ticks = None
            elif FENCE.match(l):
                ticks = FENCE.match(l).group(2)
            elif DETAILS.match(l):
                depth += 1
            elif DETAILS_END.match(l):
                depth -= 1
                if depth == 0:
                    break
            buf.append(l)
            i += 1
        if i >= len(lines):
            self.fail("a <details> that is never closed")
        if not summary.strip():
            self.fail("a <details> with an empty <summary>")
        nodes.append(("details", self.inline(summary), self.parse(buf)))
        return i + 1

    def list_(self, lines, i, nodes):
        first = LIST.match(lines[i])

        def kind(mo):
            mk = mo.group(2)
            return ("ol", mk[-1]) if mk[0].isdigit() else ("ul", mk)

        want = kind(first)
        ordered = want[0] == "ol"
        start = int(first.group(2)[:-1]) if ordered else 1
        items, loose, n = [], False, len(lines)
        while i < n:
            mo = LIST.match(lines[i])
            if not mo or kind(mo) != want:
                break
            pad, mk, sp, rest = len(mo.group(1)), mo.group(2), mo.group(3) or "", mo.group(4) or ""
            # The item's content column. Past four spaces the content is code
            # indented inside the item, so the column is one space after the marker.
            width = pad + len(mk) + (len(sp) if 0 < len(sp) <= 4 else 1)
            body = [(" " * (len(sp) - 1) + rest) if len(sp) > 4 else rest] if rest else []
            i += 1
            while i < n:
                l = lines[i]
                if not l.strip():
                    body.append("")
                    i += 1
                    continue
                if len(l) - len(l.lstrip(" ")) >= width:
                    body.append(l[width:])
                    i += 1
                    continue
                # a lazy continuation of the item's last paragraph
                if body and body[-1].strip() and not self.starts_block(l):
                    body.append(l.strip())
                    i += 1
                    continue
                break
            blank = 0
            while body and not body[-1].strip():
                body.pop()
                blank += 1
            if self.blank_between(body):
                loose = True
            items.append(self.parse(body))
            nxt = LIST.match(lines[i]) if i < n else None
            if nxt and kind(nxt) == want:
                if blank:
                    loose = True
                continue
            break
        nodes.append(("list", ordered, start, items, loose))
        return i

    @staticmethod
    def blank_between(body):
        """Whether an item has a blank line between two of its blocks. A blank
        line inside a fenced code block does not count."""
        ticks, seen, gap = None, False, False
        for l in body:
            if ticks:
                if fence_close(l, ticks):
                    ticks = None
                continue
            if not l.strip():
                gap = seen
                continue
            if gap:
                return True
            seen = True
            mo = FENCE.match(l)
            if mo:
                ticks = mo.group(2)
        return False

    def heading(self, level, text):
        if level == 1:
            self.fail("a second # heading %r: the session's title is its only one" % text[:50])
            level = 2
        if level > 4:
            self.fail("a heading of %d #s %r: use ## to ####" % (level, text[:50]))
            level = 4
        if not text.strip():
            self.fail("an empty heading")
        shown = self.inline(text)
        return '<h%d id="%s">%s</h%d>' % (level, self.uid(slugify(shown)), shown, level)

    def table(self, rows):
        """A markdown table as the house data table, the way spx.py draws the
        trading book's: the first column pinned, each cell named on a phone,
        and a sideways scroll inside its own box."""
        cells = [split_row(r) for r in rows]
        if len(cells) < 2 or not all(re.fullmatch(r":?-+:?", c or "") for c in cells[1]):
            self.fail("a table without a |---| row under its header: %r" % rows[0].strip()[:60])
            return ""
        head, rule, rest = cells[0], cells[1], cells[2:]
        width = len(head)
        if len(rule) != width:
            self.fail("a table whose |---| row has %d cells under %d heads" % (len(rule), width))
        for r in rest:
            if len(r) != width:
                self.fail("a table row with %d cells under %d heads: %r"
                          % (len(r), width, "|".join(r)[:60]))
        align = ["right" if x.endswith(":") and not x.startswith(":") else
                 "center" if x.startswith(":") and x.endswith(":") and len(x) > 1 else ""
                 for x in rule] + [""] * width
        shown = [[self.inline(c) for c in r] for r in [head] + rest]
        head_html, body_html = shown[0], shown[1:]
        cls = []
        for j in range(width):
            if j == 0:
                cls.append("c-trial")
                continue
            lens = [len(text_of(r[j])) for r in body_html if j < len(r)]
            avg = sum(lens) / len(lens) if lens else 0
            cls.append("c-result" if avg >= 45 else "c-endpoint" if avg >= 22
                       else "c-other" if avg >= 10 else "")
        labels = [text_of(h) for h in head_html]

        def attrs(j, label=None):
            a = ' class="%s"' % cls[j] if cls[j] else ""
            if label is not None:
                a += ' data-label="%s"' % attr(label)
            if align[j]:
                a += ' style="text-align:%s"' % align[j]
            return a

        out = ['<div class="evidence"><div class="ev-scroll"><table class="trials"><thead><tr>']
        out += ["<th%s>%s</th>" % (attrs(j), h) for j, h in enumerate(head_html)]
        out.append("</tr></thead><tbody>")
        for r in body_html:
            out.append("<tr>" + "".join(
                "<td%s>%s</td>" % (attrs(j, labels[j] if width >= 3 else None), r[j])
                for j in range(min(width, len(r)))) + "</tr>")
        out.append("</tbody></table></div></div>")
        return "".join(out)

    # --------------------------------------------------------------- render
    def render(self, nodes, tight=False, sep="\n"):
        """Nodes as HTML. The page's own blocks are a blank line apart, as bc.py
        writes them; blocks inside a list item or a quotation sit on the next
        line."""
        out = []
        for nd in nodes:
            if nd[0] == "p":
                out.append(nd[1] if tight else "<p>%s</p>" % nd[1])
            elif nd[0] == "html":
                out.append(nd[1])
            elif nd[0] == "details":
                out.append('<details class="grind"><summary>%s</summary><div class="grind-body">\n'
                           '%s\n</div></details>' % (nd[1], self.render(nd[2])))
            elif nd[0] == "list":
                out.append(self.render_list(*nd[1:]))
        return sep.join(o for o in out if o)

    def render_list(self, ordered, start, items, loose):
        # Questions with their answers hidden: every item of a numbered list
        # ends in a <details>. This is "Check your understanding", and it takes
        # the house problem block, so it reads like the trading book's
        # "Check yourself" and needs nothing new in the stylesheet.
        if ordered and items and all(len(it) >= 2 and it[-1][0] == "details" for it in items):
            out = ['<div class="problems">']
            for k, it in enumerate(items, start):
                ask, ans = it[:-1], it[-1]
                out.append('<div class="prob">\n<p class="pnum">Question %d</p>\n%s\n'
                           '<details><summary>%s</summary><div class="sol">\n%s\n</div></details>\n</div>'
                           % (k, self.render(ask), ans[1], self.render(ans[2])))
            out.append("</div>")
            return "\n".join(out)
        tag = "ol" if ordered else "ul"
        att = ' start="%d"' % start if ordered and start != 1 else ""
        lis = []
        for it in items:
            inner = self.render(it, tight=not loose)
            lis.append("<li>%s</li>" % (("\n%s\n" % inner) if "\n" in inner or loose else inner))
        return "<%s%s>\n%s\n</%s>" % (tag, att, "\n".join(lis), tag)

    # ---------------------------------------------------------------- whole
    def page(self, text):
        lines = text.replace("\r\n", "\n").replace("\t", "    ").split("\n")
        k = 0
        while k < len(lines) and not lines[k].strip():
            k += 1
        mo = TITLE.match(lines[k]) if k < len(lines) else None
        if not mo:
            self.fail("the first line must be '# Session %d: Title'" % self.n)
            self.title = "Session %d" % self.n
        else:
            if int(mo.group(1)) != self.n:
                self.fail("the title says Session %s and the file name says %d"
                          % (mo.group(1), self.n))
            self.title = mo.group(2)
            k += 1
        key, mname = self.module
        head = ['<p class="eyebrow">Module %s · %s · Session %d</p>' % (key, esc(mname), self.n),
                "<h1>%s</h1>" % self.inline(self.title)]
        body = self.render(self.parse(lines[k:]), sep="\n\n")
        return "\n\n".join(head + [body]) + "\n"


# ------------------------------------------------------------------- the pass

def generate(through=None):
    """Everything this tool owns, as {path: text}, with the errors, notes and
    held-back sessions. Nothing is written here, so --check and a real run
    cannot disagree about the result."""
    mods = plan()
    errs = arc_errors(mods)
    notes = []
    module_of, plan_title = {}, {}
    for m in mods:
        for n, t in m["sessions"]:
            module_of[n] = (m["key"], m["title"])
            plan_title[n] = t

    guides = {}
    for f in sorted(os.listdir(CHAPTERS)):
        if not f.endswith(".md"):
            continue
        mo = GUIDE.match(f)
        if not mo:
            errs.append("chapters/%s: a guide's file name is NN-words.md" % f)
            continue
        n = int(mo.group(1))
        if n in guides:
            errs.append("chapters/%s and chapters/%s are both Session %d" % (guides[n], f, n))
            continue
        if n not in module_of:
            errs.append("chapters/%s: PLAN.md has no Session %d" % (f, n))
            continue
        guides[n] = f
    held = sorted(n for n in guides if through is not None and n > through)
    published = {n: f for n, f in guides.items() if n not in held}

    out, title = {}, {}
    for n, f in sorted(published.items()):
        g = Guide(n, f, module_of[n], set(published))
        out[os.path.join(SRC, "session-%02d.html" % n)] = g.page(
            library.read(os.path.join(CHAPTERS, f)))
        errs += g.errs
        title[n] = plain(g.title)
        if title[n] != plan_title[n]:
            notes.append("Session %d: the guide's title %r is used; PLAN.md says %r"
                         % (n, title[n], plan_title[n]))

    parts = [{"label": "Module %s · %s" % (m["key"], m["title"]),
              "subtitle": m["goal"],
              "chapters": [{"num": str(n), "slug": "session-%02d" % n,
                            "title": title.get(n, t), "math": False}
                           for n, t in m["sessions"]]}
             for m in mods]
    out[os.path.join(DIR, "curriculum.json")] = json.dumps(
        parts, indent=1, ensure_ascii=False) + "\n"
    return out, errs, notes, held, mods


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true",
                    help="exit 1 if anything on disk is out of date")
    ap.add_argument("--through", type=int, metavar="N",
                    help="publish only the guides of Sessions 0 to N")
    args = ap.parse_args()
    if args.through is not None and args.through < 0:
        ap.error("--through takes a session number, 0 or more")

    out, errs, notes, held, mods = generate(args.through)
    if errs:
        for e in errs:
            print("  error  " + e)
        sys.exit("%d problem%s. Nothing written." % (len(errs), "s" * (len(errs) != 1)))

    stale = [p for p, text in sorted(out.items())
             if not os.path.exists(p) or library.read(p) != text]
    # A fragment whose guide was removed, renamed or held back is stale the
    # other way, and would otherwise go on being built.
    orphans = [os.path.join(SRC, f) for f in sorted(os.listdir(SRC))
               if FRAG.match(f) and os.path.join(SRC, f) not in out] \
        if os.path.isdir(SRC) else []
    nsess = sum(len(m["sessions"]) for m in mods)
    npub = len(out) - 1
    hold = ("; held back by --through %d: Session%s %s" % (
        args.through, "s" * (len(held) != 1), ", ".join(str(n) for n in held))) if held else ""

    if args.check:
        for p in stale + orphans:
            print("  stale  " + os.path.relpath(p, library.ROOT))
        if stale or orphans:
            sys.exit("out of date. Run: python3 tools/poe.py"
                     + (" --through %d" % args.through if args.through is not None else ""))
        print("poe: curriculum.json and %d session fragment%s are current%s"
              % (npub, "s" * (npub != 1), hold))
        return

    for p in orphans:
        os.remove(p)
    for p, text in sorted(out.items()):
        library.write(p, text)
    print("poe: %d modules, %d sessions, %d published%s"
          % (len(mods), nsess, npub, hold))
    for t in notes:
        print("  note   " + t)
    for p in stale:
        print("  wrote  " + os.path.relpath(p, library.ROOT))
    for p in orphans:
        print("  removed " + os.path.relpath(p, library.ROOT))


if __name__ == "__main__":
    main()
