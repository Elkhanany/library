#!/usr/bin/env python3
"""
The library: one repository, several books, one build system.

Every tool in tools/ resolves its paths through here rather than assuming it
sits at the repository root, because it no longer does. A book is a directory
under books/ containing book.json — its title, its curriculum, and which
features of the machinery it actually wants. The physics book wants all of
them; a book with no equations in it should not inherit KaTeX, equation
numbering, the Math Ledger or the flag register just because it is a neighbour.

    from library import ROOT, books, book

    for b in books():          # every book in the library, in reading order
        print(b.slug, b.title, len(b.flat))

Paths are absolute so a tool can be run from anywhere:

    python3 tools/webbuild.py
    cd tools && python3 webbuild.py
"""
import html
import io
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOKS = os.path.join(ROOT, "books")
SHARED = os.path.join(ROOT, "shared")
ASSETS = os.path.join(SHARED, "assets")
VENDOR = os.path.join(SHARED, "vendor")
DOCS = os.path.join(ROOT, "docs")

# Reading order of the library itself. A book absent from here still builds; it
# simply sorts after the named ones, so adding a book cannot silently drop it.
ORDER = ["newton-to-mtheory", "the-long-argument", "the-ages-of-thought",
         "breast-cancer", "the-other-end-of-the-trade", "proof-of-edge"]

# Where docs/ is served. GitHub Pages publishes it from main as a PROJECT page,
# https://elkhanany.github.io/library/, so the site root is "/library/". (It was
# set to "/" for a planned move to Cloudflare Pages, which serves at the root of
# a domain; the library never moved, and on GitHub Pages "/" sent 404.html and
# offline.html links, and the apps' ids, outside the library.) It is the only absolute path anywhere in
# the library. A manifest's "id" needs it, because id resolves against the ORIGIN
# rather than against the manifest's own URL, and offline.html and 404.html need
# it because they are served at whatever address was asked for; everything else
# stays document-relative so the tree can be moved or previewed from a file://
# path. Moving the site changes this one line, and docs/_redirects (pwa.py) if
# the new host is not GitHub Pages.
SITE = "/library/"


def plain(text):
    """book.json display strings are HTML fragments -- brand is
    "Newton&nbsp;&rarr;&nbsp;M-Theory". A manifest name is plain text, so the
    markup and the non-breaking spaces have to come out."""
    t = html.unescape(re.sub(r"<[^>]+>", "", text or ""))
    return " ".join(t.replace("\u00a0", " ").split())


def read(path):
    """UTF-8 always. The default encoding is cp1252 on Windows, which cannot
    read a chapter containing ⚑ or −, and that is not a property of the book."""
    with io.open(path, encoding="utf-8") as fh:
        return fh.read()


def write(path, text):
    """UTF-8, and LF regardless of platform. Without newline='' Python rewrites
    every \\n as \\r\\n on Windows, so the same source would build to different
    bytes on different machines and docs/ would churn on every build."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with io.open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)


class Book:
    """One book: where its source lives, what it contains, what it wants built."""

    def __init__(self, slug):
        self.slug = slug
        self.dir = os.path.join(BOOKS, slug)
        cfg = json.loads(read(os.path.join(self.dir, "book.json")))
        self.cfg = cfg
        self.title = cfg["title"]
        self.brand = cfg.get("brand", cfg["title"])
        self.eyebrow = cfg.get("eyebrow", "")
        self.tagline = cfg.get("tagline", "")
        self.thesis = cfg.get("thesis", "")
        self.shell = cfg.get("shell", "full")
        self.features = cfg.get("features", {})
        self.theme = cfg.get("theme", {})
        self.pwa = cfg.get("pwa") or {}   # absent from every book written before the PWA
        # What the book calls a chapter and its parts, wherever the builder
        # writes the noun itself: the sidebar's position line, the contents
        # page's count, a page's description and the landing page's part rows.
        # The workshop's chapters are sessions, in modules:
        #     "names": {"chapter": "Session", "chapters": "sessions", "parts": "modules"}
        # A book that says nothing keeps Chapter, chapters and parts.
        names = cfg.get("names") or {}
        self.chapter_name = names.get("chapter", "Chapter")
        self.chapters_name = names.get("chapters", "chapters")
        self.parts_name = names.get("parts", "parts")

        self.src = os.path.join(self.dir, "src")
        self.reports = os.path.join(self.dir, "reports")
        self.plans = os.path.join(self.dir, "plans")
        self.out = os.path.join(DOCS, slug)

        self.parts = json.loads(read(os.path.join(self.dir, cfg.get("curriculum", "curriculum.json"))))
        # (num, slug, title, part label, is_math) — the shape the build wants.
        self.flat = [
            (c["num"], c["slug"], c["title"], p["label"], bool(c.get("math")))
            for p in self.parts
            for c in p["chapters"]
        ]

    # ---------- the installable-app face of a book ----------
    # Every one of these falls back to something the book already declares, so a
    # book.json written before any of this existed still produces a complete,
    # correct manifest. A new book only overrides what the derivation gets wrong.

    @property
    def app_name(self):
        return self.pwa.get("name") or plain(self.title)

    @property
    def short_name(self):
        """What iOS writes under the home-screen icon. It elides at roughly
        twelve characters, so this is the one key a new book should set by hand;
        the derivation below is a floor, not an answer."""
        s = self.pwa.get("short_name")
        if s:
            return s
        out = ""
        for w in plain(self.brand or self.title).split():
            cand = (out + " " + w).strip()
            if out and len(cand) > 12:
                break
            out = cand
        return out.rstrip(" \u2192-\u2013\u2014:,") or plain(self.title)[:12]

    @property
    def theme_color(self):
        return self.pwa.get("theme_color") or self.theme.get("paper", "#ffffff")

    @property
    def background_color(self):
        return self.pwa.get("background_color") or self.theme.get("paper", "#ffffff")

    @property
    def icon_spec(self):
        ic = dict(self.pwa.get("icon", {}))
        ic.setdefault("bg", self.theme.get("accent", "#333333"))
        ic.setdefault("fg", self.theme.get("paper", "#ffffff"))
        return ic

    # ---------- the navigation a book offers ----------
    # One list, and three surfaces read it: the top bar that nav.py puts on
    # every page, the drawer that pwa.js builds on a phone, and the home-screen
    # shortcut menu above. They used to be three derivations of the same idea,
    # which is how the clinical book came to advertise Stories in its top bar,
    # not in its shortcut menu, and not on its own landing page. A reader cannot
    # see which code wrote which surface. They should not have to.

    def nav_items(self):
        """Where this book will take a reader, in the order it offers them.

        Derived from what the book actually has, so no book can advertise a
        page it never builds. A book that wants a different order, or different
        words, says so in book.json:

            "nav": {"items": ["chapters", "trials", "stories"],
                    "labels": {"trials": "Appendix A"}}

        "items" is the whole bar and its order. "labels" renames an entry
        without restating the list. Every key must be one this method derived,
        so a typo is a build failure rather than a link that quietly vanishes.
        """
        nav = self.cfg.get("nav") or {}
        derived, order = {}, []

        def add(key, label, href):
            derived[key] = {"key": key, "label": label, "href": href}
            order.append(key)

        # The contents page is offered only when there is a chapter on it to
        # read. A contents page of planned titles and nothing else is a dead
        # end (NAV-04): The Long Argument's showed "0 of 8 chapters built" over
        # eight grey rows, and the build no longer writes one for a book with
        # nothing written (webbuild.build_book). One name per destination,
        # everywhere it is offered: "Contents" (DESIGN section 7).
        if self.written():
            add("chapters", "Contents", "contents.html")
        if self.has("throughline"):
            add("throughline", "In Plain Terms", "throughline.html")
        if self.has("ledger"):
            add("ledger", "Math Ledger", "ledger.html")
        # A page the book declares for itself, when it names a label for it.
        # This is the way a book adds a destination: one entry, one place.
        for spec in self.cfg.get("pages") or []:
            if spec.get("nav"):
                add(spec.get("key") or os.path.splitext(spec["out"])[0],
                    spec["nav"], spec["out"])
        add("library", "Library", "../index.html")

        keys = nav.get("items")
        if keys is None:
            keys = list(order)
        else:
            unknown = [k for k in keys if k not in derived]
            if unknown:
                raise SystemExit(
                    "%s: book.json nav.items names %s, which this book does not "
                    "have. It offers: %s" % (self.slug, ", ".join(unknown),
                                             ", ".join(order)))
        # Library is not droppable. It is the only way back to the hub, and on
        # iOS it is also what keeps a reader inside the installed app: the
        # manifest is scoped to the library rather than to one book precisely
        # so this link does not throw them out of it.
        keys = [k for k in keys if k != "library"] + ["library"]

        labels = nav.get("labels") or {}
        unknown = [k for k in labels if k not in derived]
        if unknown:
            raise SystemExit("%s: book.json nav.labels renames %s, which this "
                             "book does not have" % (self.slug, ", ".join(unknown)))
        return [dict(derived[k], label=labels.get(k, derived[k]["label"]))
                for k in keys]

    def shortcuts(self):
        """The home-screen long-press menu, taken from nav_items().

        This used to derive its own list, and the two lists disagreed. The bar
        in the clinical book offered Stories and Trials; the shortcut menu on
        the same book's icon offered neither, because it had never been taught
        that a book can declare pages. A reader has no way to know that the two
        surfaces were written by different code, so they must not be.

        Trimmed to four. Android shows about four and iOS fewer, and a menu
        that is silently truncated should be truncated where the order is
        chosen rather than wherever the platform happens to cut. Continue comes
        first because it is the one entry no page can offer."""
        if "shortcuts" in self.pwa:
            return self.pwa["shortcuts"]
        out = [{"name": "Continue", "url": "../continue.html?b=" + self.slug}]
        for item in self.nav_items():
            if item["key"] == "library":
                continue      # the shortcut menu belongs to one book's icon
            out.append({"name": plain(item["label"]), "url": item["href"]})
        return out[:4]

    def manifest(self, icons):
        # scope is "../" -- the library root -- rather than this book's own
        # directory, because every page carries a "Library" link back to the hub.
        # Scoped to the book, that link would leave the app on iOS and open in a
        # chrome-less in-app browser with none of the app's caches, so moving
        # between books would read as falling out of the app. A library must not
        # do that.
        return {
            "id": SITE + self.slug + "/",
            "name": self.app_name,
            "short_name": self.short_name,
            "description": plain(self.tagline),
            "lang": "en", "dir": "ltr",
            "start_url": "index.html",
            "scope": "../",
            "display": "standalone",
            "display_override": ["standalone"],
            "theme_color": self.theme_color,
            "background_color": self.background_color,
            "categories": self.pwa.get("categories", ["education", "books"]),
            "icons": icons,
            "shortcuts": self.shortcuts(),
        }

    def has(self, feature):
        return bool(self.features.get(feature))

    def chapter_path(self, slug):
        return os.path.join(self.src, slug + ".html")

    def written(self):
        """The chapters that actually exist on disk, in curriculum order."""
        return [f for f in self.flat if os.path.exists(self.chapter_path(f[1]))]

    def __repr__(self):
        return f"<Book {self.slug}: {len(self.written())}/{len(self.flat)} chapters>"


def themecss(bk):
    """The book's own colours, appended to the house stylesheet by both builds.

    A book chooses four colours in book.json "theme" -- paper, ink, accent and
    accent_dark -- and this emits exactly those as the roles book.css derives
    everything else from: --bg (the paper), --ink and --accent on :root, and
    --accent again (accent_dark) under html[data-theme="dark"]. Nothing more
    (DESIGN.md section 3).

    It used to emit static --bg-alt and --accent-soft as well. A later :root
    rule of the same specificity wins in both themes, so the clinical book's
    dark sidebar and drawer kept a light ground under light ink. book.css now
    mixes every other role from these four with color-mix(), in each theme, so
    a book's tint reaches its rules, washes and dark ground without anyone
    hand-tuning a tint.

    Emitted whole for every book that declares a theme, rather than only where
    it differs from book.css's own defaults: the defaults are the house
    stylesheet's business and can change under a book without it noticing.
    webbuild.py appends this to docs/<slug>/assets/book.css; make.py inlines it
    after book.css in every page of the Dropbox build.
    """
    t = bk.theme or {}
    light = ["--%s:%s" % (role, t[key])
             for role, key in (("bg", "paper"), ("ink", "ink"), ("accent", "accent"))
             if t.get(key)]
    dark = ["--accent:%s" % t["accent_dark"]] if t.get("accent_dark") else []
    if not light and not dark:
        return ""
    out = ["\n/* ---------- %s, from book.json ---------- */" % bk.slug]
    if light:
        out.append(":root{%s}" % ";".join(light))
    if dark:
        out.append('html[data-theme="dark"]{%s}' % ";".join(dark))
    return "\n".join(out) + "\n"


def slugs():
    if not os.path.isdir(BOOKS):
        return []
    found = [d for d in sorted(os.listdir(BOOKS))
             if os.path.exists(os.path.join(BOOKS, d, "book.json"))]
    ranked = [s for s in ORDER if s in found]
    # A book absent from ORDER can still place itself with "order" in its
    # book.json, so adding the twentieth book needs no edit to this file.
    rest = sorted((s for s in found if s not in ranked),
                  key=lambda s: (Book(s).cfg.get("order", 10 ** 6), s))
    return ranked + rest


def books():
    return [Book(s) for s in slugs()]


def book(slug):
    return Book(slug)


if __name__ == "__main__":
    print(f"library at {ROOT}")
    for b in books():
        feats = ", ".join(k for k, v in b.features.items() if v) or "none"
        print(f"  {b.slug:20s} {len(b.written()):3d}/{len(b.flat):<3d} chapters   {feats}")
