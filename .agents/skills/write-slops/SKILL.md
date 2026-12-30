---
name: write-slops
description: Write or revise AI-authored articles in html-sandbox's slops/, or Markdown for its preview, using its small Markdown dialect, inline SVG, and flat article bundles.
---

# Write slops articles

Use the requested language and topic. Keep the question, observed results,
untried ideas, and decisions distinguishable. Do not invent the author's
preferences, measurements, or future commitments to complete a narrative.
Do not cite papers or books in the author's voice; put references the
author has not read in a separate member labelled as AI-written, and state
per item what was checked (e.g. the arXiv abstract) and what is from memory.

## Markdown for this site

This is tinymarkdown, not full CommonMark. For a preview request, return
one Markdown document, without a chat introduction or an outer code fence.
Read the [ready-to-paste preview prompt](../../../slops/2026-10-27-writing-slops.md/01-preview-prompt.md)
when a reusable instruction for another LLM is needed.

- Use headings `#` through `#####`, paragraphs, `- ` or `* ` lists and
  `1. ` numbered lists, indented list continuations, quotes, tables with
  a delimiter row, inline code, and `[label](URL)` links.
- Code fences use exactly three backticks. Other fence lengths and `~~~`
  are not supported. A literal HTML fragment outside an SVG fence is text.
- Never use `*` for bold or emphasis (`**bold**`, `*em*`, `***both***`),
  in prose, lists, tables, or quotes. tinymarkdown will not support it and
  the literal asterisks are hard to read. A `* ` list marker is fine.
- Do not rely on other emphasis, `![]()` images, `data:` images,
  Mermaid rendering, or syntax highlighting. Explain or simplify instead
  of extending the renderer as part of an article-writing task.
- Footnotes are supported: write `[^label]` in the text and a definition
  line `[^label]: text` anywhere in the document (conventionally at the
  end). Numbering follows the order of first reference, not definition
  position. See the implementation-notes article
  [2026-10-31-footnotes](../../../slops/2026-10-31-footnotes.md) for the
  exact edge behavior (undefined references stay literal, unreferenced
  definitions are dropped, bundle members are numbered per document).
- Front matter, if used, is simple `key: value`, not general YAML.
  Only `title`, `description`, `audience`, `prev`, and `next` are allowed.
  Give a single-file article or bundle face a title there or in a `#`
  heading.
- Turn repository, issue, and pull-request references into Markdown
  links the reader can follow — a bare `owner/repo` or `#123` in prose
  does not autolink. Use `[podhmo/minigo](https://github.com/podhmo/minigo)`,
  `[#1378](https://github.com/podhmo/minigo/pull/1378)`, and
  `[#65](https://github.com/podhmo/html-sandbox/issues/65)` shapes.
  Repeat the link when the same reference comes up again later in the
  article rather than only on first mention.

## Audience metadata

A slops article may carry one `audience` line in its front matter. The
value is a comma-separated list of fixed positive markers, written in the
order they should be read:

| marker | use when |
| - | - |
| `self` | the future author or the author's own working environment is the first reader |
| `developers` | the article assumes a software development context |
| `niche` | reading it well needs interest in a specific repository, technology, or problem |
| `general` | it can be read without being in a technical profession or having specific prerequisites |

The markers are independent, not a partition. A debugging note for the
author's own repository can be `audience: self,developers,niche`; a
general software technique can be only `audience: developers`. `general`
and `niche` rarely meet, but a narrow subject explained for a broad
readership may carry both.

Use a marker only as a positive claim. Leave `audience` out when no marker
is honestly useful, when the article is being labelled only because empty
metadata feels wrong, or when the choice depends on forcing a borderline
classification. Missing metadata means only that no audience was claimed;
it does not mean the opposite audience. In particular, do not use
`general` as the default for everything that is not `niche`, and do not
use `self` merely because the article is a note.

Do not add `form`. It remains a design candidate, but the first-stage list
uses only `audience` and the automatic size, bundle, and series labels.

## Series navigation metadata

`prev` and `next` are semantic navigation links, not publication-order
metadata. Add one only when the target is genuinely part of the same line of
thought — a prerequisite, continuation, or deliberate sequel. Never derive
one from the chronologically adjacent article, backfill links across slops,
or require reciprocal pairs. Missing metadata means only that no curated
relation exists. A follow-up usually needs only `prev`; use `next` only when
that forward path is maintained deliberately.

## Try SVG illustrations in slops articles

When authoring articles in `slops/`, actively try SVG illustrations to
explore what helps explain the subject and where diagrams fail. This is
an experimental preference for this authoring skill, not an additional
requirement for the reusable preview-format prompt or every article.

Use visual properties to carry meaning: position, scale, shape, overlap,
or change across states. For example, show a concrete object's structure,
a spatial relationship, or a before/after difference. Do not turn prose
sentences into nodes connected by arrows or lines, as in a slide that
merely rearranges the text. Arrows can show an actual movement or relation
in the subject; they should not substitute for an explanation.

Judge the rendered attempt by what it makes easier to see than the prose
alone. Revise or omit it if it adds no insight. When a failed attempt is
useful evidence for an article about diagramming, retain it as an explicitly
labelled counterexample and explain the concrete failure; do not present
it as a successful illustration or add a bad example to every article.

## Generate figures with tools/svg-gen rather than hand-writing SVG

Hand-written SVG breaks in predictable ways (lines that miss their box,
labels clipped by the viewBox). This repo keeps `tools/svg-gen`, a
zero-dependency MoonBit kit for small concept figures: write
`examples/fig-<name>.mbtx` there, run `make -C tools/svg-gen` to emit `build/*.svg`
and lint them with `check.mbtx`, then embed the output in an `svg` fence.
Anchors and auto-sized boxes keep lines attached to shapes, so prefer it
whenever the figure is more than a handful of elements. See
`tools/svg-gen/README.md` and the gallery article
`slops/2026-10-31-svg-gen-figures.md` for examples.

The generator stays in `examples/` — do not attach `fig-*.mbtx` sources to
the article bundle; the article carries the rendered figure, not its code.

For data figures (statistical charts), the same package has `chart.mbt`:
a `Plot` with axes, nice ticks, `series`/`step`/`dots`/`vline`/`hline`,
and a constructor that requires `{title, subtitle, footnote}` — the
figure guideline's mandatory metadata as mandatory arguments. Seeded
`rng`/`gauss` produce reproducible virtual data; label it as such.
`examples/fig-chart-*.mbtx` are the examples.

Figures are colorless (`currentColor`) by default. The colorful option
is `color: c.color(i)` on strokes/fills, drawing from `PALETTE` — six
categorical hues adjusted to read on both light and dark themes. Keep
text `currentColor`; let hue distinguish only data marks, and keep a
dash/width fallback so the figure still reads without color. `check.mbtx`
warns on literal colors outside `PALETTE`.

When figure work hits a new failure mode — a lint false positive, a
label collision, a mark that reads as what it is not — record it in
`slops/2026-10-27-writing-slops.md/03-svg-pitfalls.md` alongside the
existing entries so the pitfall list stays current.

## SVG is an image only with the svg fence label

For inline images, the opening fence must be exactly three backticks
followed by lowercase `svg`: ` ```svg ` (without the surrounding spaces).
Put a complete `<svg xmlns="http://www.w3.org/2000/svg" viewBox="…">`
element inside and close with a line containing three backticks.

An unlabelled fence, `xml`, `html`, or `SVG` displays the source as code;
it does not display an image. Do not put the whole answer in an outer fence.
The [example article](../../../slops/2026-10-27-writing-slops.md/README.md)
contains an actual inline SVG and an unlabelled counterexample.

Keep diagrams small and understandable: ordinary shapes, short `<text>`
labels, and a `viewBox`; set a modest `width`/`height` to avoid stretching
a small diagram across a desktop column. The site's CSS scales it down
on narrow screens. A plain `font-size` or `text-anchor` is enough
when needed. Use the available default/inherited font; do not embed WOFF,
base64 font data, external fonts, or convert labels to paths merely to
polish typography. Prefer `currentColor` for a diagram drawn inline on
both light and dark pages; standalone SVG members need their own legible
colors. With `currentColor`, refer to marks in legends and prose by weight,
fill strength, or dash ("thick line"), not by color names ("black line"),
because a dark theme flips them. Inline SVGs share one HTML document, and a
bundle puts every member on one page, so give `id`s for `<pattern>` or
`<linearGradient>` a figure-specific name.
Use a short `aria-label` or `<title>` for the image's meaning.

SVG fences are inserted as raw markup, not sanitized. Author simple,
self-contained SVG without scripts, event handlers, `foreignObject`,
or remote resources. Do not copy opaque generated SVG exports blindly.

## One file or one flat bundle

Use `slops/YYYY-MM-DD-slug.md` for a single article, or a directory with
that same naming pattern for a bundle. Use the user's date/timezone;
slugs contain lowercase ASCII letters, digits, and hyphens.

For a bundle, `README.md` is the face and supplies title/description and
optional `prev`/`next`. It may be the main text or an introduction, as the
request requires. The site assembles one page from that face and every
other member, in filename order; `01-`, `02-` prefixes control this order.
Keep the files separate rather than concatenating them into README.

Other `.md` members render as Markdown sections; `.svg` members appear
as images; other text files appear as code. Each member also has a raw
route at `/slops/<slug>/<filename>`. Subdirectories are rejected, and
binary PNG/JPEG members are not supported. Prefer simple ASCII filenames
without spaces, `#`, or `?`.

Write relative links from the member's own location. `[notes](01-notes.md)`
links to that member's raw file; use a page fragment such as `#01-notesmd`
to jump to its rendered section in the combined page. Inline SVG belongs
in a labelled fence; an `.svg` member is shown automatically without
unsupported Markdown image syntax.

Use a bundle for supplemental explanations, alternative treatments, or
source files, not as a mandatory structure for every article. Read the
[bundle prompt](../../../slops/2026-10-27-writing-slops.md/02-bundle-prompt.md)
when asking an agent to create several files.

## Normalize the draft with tools/slops-fmt

After writing — an article member or the Markdown for `/preview` — pass the
result through `tools/slops-fmt`, which fixes the two artifacts that keep
slipping in: stray `*` emphasis is unwrapped, and an unlabelled fence whose
body starts with `<svg` gains the `svg` label. The tool is its own Go module:
from the repository root, `cd tools/slops-fmt && go run .` reads stdin and
writes to stdout (pipe a draft through it before pasting into `/preview`),
and `cd tools/slops-fmt && go run . -w ../../slops/<file-or-dir>` rewrites
article files in place.

A literal `*` belongs in a `code span`; to keep an intentionally
unlabelled fence unlabelled, as a counterexample does, start its body
with a comment rather than `<svg`.

## Check the intended output

Use `/preview` for one document's actual rendering; paste raw Markdown or
load its `.md` file. It does not upload a directory or assemble a bundle.
Preview relative links resolve as if the text were `posts/preview.md`,
so check bundle links and combined sections on the local blog as well.

`make -C go watch` serves the current source files. Verify that SVG is an
image, unlabelled examples remain code, and supplemental files appear in
order and can be fetched individually. Refresh embedded content before
using a built server (`make -C go generate`). For a committed content
change, `make test-go` checks loading and routes. Use MoonBit checks when
checking that implementation; do not claim TypeScript parity from those
results. The current TypeScript view does not render SVG fences as images.

Report which renderer and checks were used. Article authoring alone does
not request deployment or permission to publish to an external service.
