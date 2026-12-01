<div align="center">

<sub>BUILT FROM FIRST PRINCIPLES</sub>

# A Library

**Long-form books that show their working — each one beginning at the beginning,
deriving what it uses, and marking what it does not.**

### [→ Read the library](https://elkhanany.github.io/library/)

</div>

---

## The books

| | | |
|---|---|---|
| **[From Newton to M-Theory](books/newton-to-mtheory/)** | Special relativity through to strings, derived rather than quoted. | 37 of 76 chapters |
| **[The Long Argument](books/the-long-argument/)** | Eight philosophical questions that opened early and never closed, read as conversations across centuries. | index and 117 studies built, 8 chapters planned |
| **[The Ages of Thought](books/the-ages-of-thought/)** | The same 2,600 years drawn rather than told: ten ages, and a line between two philosophers whenever one read or argued with the other. | atlas built |
| **[Breast Cancer](books/breast-cancer/)** | Biology, heterogeneity, and the decisions that follow, for oncologists who have to act on both. | 98 chapters, complete |
| **[The Other End of the Trade](books/the-other-end-of-the-trade/)** | SPX options from the dealer's side: what a market maker takes on with every option, the hedging that forces on it, and the footprint that hedging leaves on the index. Imported from the Dealer Mechanics Lab. | 67 chapters and 54 figures, complete |
| **[Proof of Edge](books/proof-of-edge/)** | A hands-on workshop in quantitative trading: build a tested Python research toolkit on the standard libraries, and use it to decide what a real $100,000 account should hold. | Sessions 0 to 20 drafted, of 34 |

Each book keeps its own conventions, its own register of what it has taken on trust, and its own
plans and review reports, because those are properties of a book rather than of the machinery. What
they share is the machinery.

## Why one repository

The build system is not finished furniture. In a single recent stretch `tagcheck` learned to reject
a macro used with an argument it does not take, `xrefcheck` learned to audit the ledger, and
`book.js` gained a snapshot API so an animated figure could not bake a different frame into every
build. Held in two repositories, each of those improvements would have to be ported by hand, and the
copy that missed one would rot quietly. One repository also means one published site, so the shelf
below is a real front door rather than a third repository pretending to be one.

## Layout

```
tools/                the build system, shared by every book
  library.py          resolves the repository, loads each book.json
  build.py            assembles src/ fragments into whole pages
  make.py             the offline build   → build/<book>/   (self-contained)
  webbuild.py         the website build   → docs/           (GitHub Pages)
                      Name books to render only those: the other books'
                      pages stay as they are, and the hub, the bar and the
                      app layer are still rebuilt over the whole tree.
  nav.py              the library bar, on every page of every book. One
                      producer, so a book cannot offer a page from three of its
                      four fronts. Each book declares what it wants in
                      book.json and the bar is derived from that. A text pass
                      like pwa.py; `--check` asserts docs/ matches.
  pwa.py              the app layer over docs/: manifests, service worker,
                      icons, offline manifests, and the host's 404.html and
                      _redirects. A text pass, no browser, about
                      five seconds -- so adding a meta tag never costs the
                      fifteen-minute rebuild. webbuild.py calls it last;
                      `python3 tools/pwa.py` on its own is the usual way.
                      `--check` asserts docs/ matches what it would emit now.
  verify.py           audits built pages with all network blocked
  throughline.py      extracts the plain-language layer
  xrefcheck.py        proves every cross-reference resolves
  tagcheck.py         malformed HTML, and maths that browsers eat silently
  registercheck.py    proves a prose rewrite changed only prose
  debts.py            collects the promises earlier chapters make
  figcheck.py         loads and exercises every interactive figure
  sitecheck.py        every link in the published site resolves, across books
  bc.py               the clinical book's own front end: outline.yaml into a
                      curriculum, markdown chapters into fragments, and every
                      citation, trial, term and cross-reference resolved or
                      refused. `--check` asserts both outputs are current.
  evidence.py         renders the clinical book's trial tables from its registry.
                      A chapter declares a filter, not a table, so a new readout
                      is entered once and appears in every chapter it bears on.
                      `--check` validates every block; `--orphans` finds trials
                      no block picks up.
  spx.py              the trading book's front end: the Dealer Mechanics Lab's
                      markdown into a curriculum and chapter fragments, with its
                      widgets rewritten as figures. `--check` asserts both are
                      current; `--verify` proves every word of the source reaches
                      the book in order; `--import` refreshes the source.
  spxfig.py           tries one of that book's figures on a page of its own, in
                      seconds, with the checks the build and figcheck will apply
  poe.py              the workshop's front end: PLAN.md's modules and sessions
                      into a curriculum, and the session guides into fragments,
                      with code escaped and kept as written. Sessions with no
                      guide yet are listed as planned. `--through N` holds back
                      guides after Session N; `--check` asserts both outputs
                      are current.

shared/
  assets/             the house style — book.css, book.js
                      nav.css is the bar, kept apart because it has to render
                      on the pages that do not load book.css
  vendor/katex/       KaTeX, vendored so no page needs the network

books/<slug>/
  book.json           title, theme, and which machinery this book wants
  curriculum.json     the chapter list — the plan of record
  src/                the chapters, as HTML fragments. The only hand-edited files.
  CONVENTIONS.md      how this book is written
  plans/ reports/     its curriculum and its independent reviews

docs/                 the published site, committed deliberately
  index.html          the library hub
  <slug>/             one directory per book
  404.html _redirects for the host, written by pwa.py (see Publishing)
```

## Building

```bash
pip install playwright && playwright install chromium
```

```bash
python3 tools/webbuild.py     # the whole library → docs/
python3 tools/verify.py       # audit one book's build, network blocked
python3 tools/sitecheck.py    # every link across the whole site
python3 tools/navcheck.py     # drive the navigation in a real browser
```

The last two are the ones that see across books. `sitecheck` runs `nav.py --check`
and `pwa.py --check` as part of its pass, so a bar that has gone stale fails there
rather than waiting to be noticed; `navcheck` opens the pages and checks the
behaviour a text pass cannot see.

Changing the navigation does not need the full build. `nav.py` and `pwa.py` are
text passes over the finished tree and take about a second each:

```bash
python3 tools/nav.py && python3 tools/pwa.py
```

The breast cancer book keeps its trials in a registry and generates its evidence tables from it,
so it has two more:

```bash
python3 tools/evidence.py --check   # every table's filter, and the registry's own consistency
python3 tools/export.py             # the registry as a spreadsheet, offered for download
```

`pyyaml` is needed for that book; nothing else beyond the standard library is.

The trading book is written as markdown in another repository, the Dealer Mechanics Lab, and
imported. Its chapters and curriculum are generated, as the clinical book's are:

```bash
python3 tools/spx.py --import ../dealer-lab   # copy the app's curriculum into source/
python3 tools/spx.py                          # regenerate curriculum.json and src/
python3 tools/spx.py --verify                 # every source word is in the book, in order
python3 tools/spxfig.py --all                 # every figure, on its own, in both themes
``` The spreadsheet is
written by `tools/xlsx.py` rather than by a library, so a clone can produce it without installing
anything.

The workshop, *Proof of Edge*, is written as one markdown guide per session, and its structure is
read from its `PLAN.md`. Its curriculum and session pages are generated, and one book can be
rebuilt without rendering the other five:

```bash
python3 tools/poe.py --through 14             # PLAN.md and chapters/ into curriculum.json and src/
python3 tools/poe.py --check --through 14     # both are current
python3 tools/webbuild.py proof-of-edge       # that book's pages, then the hub, the bar and the app layer
NMT_BOOK=proof-of-edge python3 tools/make.py   # the Dropbox build, which verify.py audits
```

On Windows, run with `PYTHONUTF8=1`. The chapters contain ⚑ and −, and the platform's default
encoding is cp1252, which cannot read them.

Both builds render the mathematics **at build time** in headless Chromium and write the finished DOM
to disk, so nothing is typeset in the reader's browser: pages paint immediately and work with the
network switched off. All output is written UTF-8 with LF endings regardless of platform, so the
same source builds to the same bytes anywhere.

## Publishing

GitHub Pages serves the site from this repository's `main` branch, `docs/` folder, as a project
page: `docs/` is published at <https://elkhanany.github.io/library/>. `SITE` in `tools/library.py`
records that as `"/library/"`. It is the only absolute path in the library: a manifest's `id`
resolves against the origin, and `offline.html` and `404.html` are served at whatever address was
asked for, so those need it. Every other link is relative. `docs/.nojekyll` stops GitHub Pages
from running Jekyll, which would drop files whose names start with an underscore.

Two files in `docs/` are for the host. `pwa.py` writes both, so `pwa.py --check` and a
regenerate-and-diff of `docs/` cover them like everything else. `_redirects` matters only on
Cloudflare Pages, and GitHub Pages ignores it. It is kept so that a move to Cloudflare needs only
`SITE` changed:

- `_redirects` holds three rewrites. Without them Pages answers every `.html` address with a
  permanent redirect to the same address without the extension. A browser refuses a redirected
  response when the service worker hands it back for a page, so a stored chapter would not open
  offline, and `pwa.js` finds a chapter and keeps the reader's place by its `.html` name. A `200`
  rule is a rewrite, which Pages applies before that redirect, so every `.html` address is served
  as it stands.
- `404.html` is what Pages serves, with status 404, for an address that has no file. Without it
  Pages treats the site as a single-page app and answers every missing address with the hub and
  status 200, which the worker and a book download would then store as the page asked for.

`sitecheck` fails if `404.html` is missing, or if it or `offline.html` has a link that does not
start with `SITE`.

## Adding a book

Create `books/<slug>/` with a `book.json` and a `curriculum.json`, put chapter fragments in `src/`,
and add the slug to `ORDER` in `tools/library.py`. Nothing else needs to know it exists — the hub,
the navigation and the build all read the manifest.

`book.json` declares what the book actually wants:

```json
{
  "slug": "the-long-argument",
  "title": "The Long Argument",
  "shell": "minimal",
  "features": { "math": false, "ledger": false, "throughline": false },
  "theme": { "accent": "#a3232b", "field": "marginalia" }
}
```

A book with no equations in it does not inherit KaTeX, equation numbering, the Math Ledger or the
flag register merely by being a neighbour, and its top bar does not advertise pages it will never
have. The theme drives the hub, where hovering a book on the shelf washes the whole page in its
colour, and it drives the book's own pages: `accent`, `accent_dark`, `ink` and `paper` are appended
to the shared stylesheet as an override, and the washes behind callouts are derived from them, so
changing one accent does not mean hand-tuning eight tints. A book whose theme matches what
`book.css` already declares emits no override at all.

A book whose chapters are not called chapters says what they are called, and the sidebar, the
contents page and the landing page's part rows use its words: the workshop declares
`"names": {"chapter": "Session", "chapters": "sessions", "parts": "modules"}`.

Two other keys are the book's own copy rather than the builder's. `blurb` is what the hub shelf
shows. `arc` is a list of `[kicker, title, blurb]`, one per part, used for the part list on the
book's landing page — the builder holds no book's prose.

### Navigation

Every page of every book carries the same bar, and `tools/nav.py` is the only thing that writes it.
A book does not declare its bar; it declares what it has, and the bar follows. A contents page when
there are chapters to list, `In Plain Terms` and `Math Ledger` when those features are on, one entry
per page in `pages` that names a `nav` label, and `Library` last. The same list becomes the drawer
on a phone and the long-press menu on a home-screen icon, so those three cannot disagree — which
they did, for as long as each was derived separately.

Where the derivation is wrong for a book, `nav` overrides it:

```json
"nav": {
  "items":  ["chapters", "trials", "stories"],
  "labels": { "trials": "Appendix A" }
}
```

`items` is the whole bar and its order, and `labels` renames an entry without restating the list.
Every key has to be one the book actually has, so a typo fails the build rather than quietly
dropping a link. `Library` cannot be dropped: it is the way back to the hub, and on iOS it is also
what keeps a reader inside the installed app, whose scope is the library rather than one book.

## The standard every book is held to

`verify.py` opens every built page at desktop and phone widths **with all network requests blocked**,
and fails if any equation did not typeset, any cross-reference did not resolve, any mathematics
overflows its column, or any page reaches for the internet. `docs/` is committed rather than built at
deploy time, and GitHub Pages runs no build (`.nojekyll`), so what is published is exactly the bytes
that passed.

`navcheck.py` holds the navigation to the same standard, because a bar that is merely present is not
a bar that works. It fails if any page offers something other than what its `book.json` declares, if
the drawer on a phone and the bar above it disagree, if a page whose whole interface fills the window
stops fitting in it, if a page scrolls sideways on a phone, or if a page reached in a home-screen app
has no way back.
