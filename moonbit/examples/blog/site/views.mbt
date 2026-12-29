// The pages: a port of the Go blog's views.go.

///|
const SITE_NAME = "blog"

///|
const SITE_DESCRIPTION = "Notes rendered with Wasm."

///|
/// REPO_HOME_URL is the repository's top page, linked from the header.
const REPO_HOME_URL = "https://github.com/podhmo/html-sandbox"

///|
/// PageMeta describes a page for <head>. title and description may hold
/// inline Markdown, which layout reduces to plain text.
priv struct PageMeta {
  title : String? // page title without the site name; None for the top page
  description : String
  // og is the page's Open Graph data; error pages have none, so they
  // carry no OGP tags.
  og : Og?
}

///|
/// Og is a page's Open Graph data: its absolute URL and type.
priv struct Og {
  url : String
  type_ : OgType
}

///|
/// OgType is the og:type of a page.
priv enum OgType {
  Website
  Article
}

///|
/// OgType::name is the og:type content: "website" or "article".
fn OgType::name(self : OgType) -> String {
  match self {
    Website => "website"
    Article => "article"
  }
}

///|
/// site_css_path carries a hash of site.css, so browsers may cache it for
/// long and still pick up a new version right after a deploy.
fn site_css_path() -> String {
  "/site.css?v=\{@assets.site_css_version}"
}

///|
/// code_copy_js_path carries a hash of code-copy.js, like site_css_path.
fn code_copy_js_path() -> String {
  "/code-copy.js?v=\{@assets.code_copy_js_version}"
}

///|
/// layout is the frame shared by every page. The doctype is written by
/// Response::page.
fn layout(meta : PageMeta, body : Array[@el.Node]) -> @el.Node {
  let title = meta.title.map(plain_text)
  let description = plain_text(meta.description)
  let head = [
    @picoel.title(document_title(title)),
    @picoel.meta_name("description", content=description),
    ..ogp({ ..meta, title, description, }),
    @picoel.stylesheet(site_css_path()),
    @picoel.icon("/favicon.svg", mime_type="image/svg+xml"),
    @picoel.script(code_copy_js_path()),
  ]
  @picoel.document("ja", head~, [
    @picoel.header([
      @picoel.spread(
        [
          @picoel.a("/", [@picoel.text("slops")]),
          @picoel.a("/posts/", [@picoel.text("posts")]),
          @picoel.a("/docs/", [@picoel.text("docs")]),
        ],
        end=[more_tools(), @picoel.a(REPO_HOME_URL, [@picoel.text("github")])],
      ),
    ]),
    @picoel.main_(body),
    @picoel.footer([@picoel.small([@picoel.text("Rendered with Wasm.")])]),
  ])
}

///|
/// more_tools is the header's dropdown of the pages that work on text in
/// the browser: preview, listen, and skim. pico draws a details.dropdown
/// in a nav as a menu, and role="link" draws its summary like the links
/// beside it rather than as a form field. site.css opens the menu under
/// the summary's right edge.
fn more_tools() -> @el.Node {
  @el.el(@el.Tag("details"), [
    @el.Attr(@el.class, "dropdown"),
    @el.el(@el.Tag("summary"), [
      @el.Attr(@el.AttrName("role"), "link"),
      @picoel.text("more tools"),
    ]),
    @el.el(@el.ul, [
      @picoel.li([@picoel.a("/preview", [@picoel.text("preview")])]),
      @picoel.li([@picoel.a("/listen", [@picoel.text("listen")])]),
      @picoel.li([@picoel.a("/skim", [@picoel.text("skim")])]),
    ]),
  ])
}

///|
/// document_title is the <title> text: the page title followed by the site
/// name.
fn document_title(title : String?) -> String {
  match title {
    Some(title) => "\{title} - \{SITE_NAME}"
    None => SITE_NAME
  }
}

///|
/// ogp returns Open Graph <meta> tags, or none when the page has no OGP
/// data.
fn ogp(meta : PageMeta) -> Array[@el.Node] {
  guard meta.og is Some(og) else { return [] }
  [
    @picoel.meta_property("og:title", content=meta.title.unwrap_or(SITE_NAME)),
    @picoel.meta_property("og:type", content=og.type_.name()),
    @picoel.meta_property("og:url", content=og.url),
    @picoel.meta_property("og:description", content=meta.description),
    @picoel.meta_property("og:site_name", content=SITE_NAME),
  ]
}

///|
/// post_list shows each post as a card: the title links to the post and
/// the date below it is muted by hgroup. Each collection identifies its authors.
fn Site::post_list(
  self : Site,
  collection~ : Collection = Posts,
  list_path~ : String = "/",
) -> @el.Node {
  let (title, subtitle) = match collection {
    Slops => ("Slops", "blog by AI")
    Posts => ("Posts", "blog by human")
  }
  let body = [
    @picoel.hgroup([
      @picoel.h1([@picoel.text(title)]),
      @picoel.p([@picoel.text(subtitle)]),
    ]),
  ]
  for p in self.posts {
    if p.collection != collection {
      continue
    }
    let info = [@picoel.date(p.date)]
    if collection == Slops {
      for label in p.list_labels() {
        info.push(@picoel.text(" "))
        info.push(
          @el.el(@el.span, [
            @el.Attr(@el.class, "post-label"),
            @picoel.text(label),
          ]),
        )
      }
    }
    body.push(
      @picoel.article([
        @picoel.hgroup([
          @picoel.h2([@picoel.a(p.page_path(), linked_title(p.title))]),
          @picoel.p(info),
        ]),
      ]),
    )
  }
  layout(
    {
      title: if list_path == "/" {
        None
      } else {
        Some(title)
      },
      description: if list_path == "/" {
        SITE_DESCRIPTION
      } else {
        subtitle
      },
      og: Some({ url: "\{self.base_url}\{list_path}", type_: Website, }),
    },
    body,
  )
}

///|
fn Site::post_page(self : Site, p : Post) -> @el.Node {
  let link = self.linker(p.link_base())
  let gen = AnchorIds::new()
  let body = []
  if first_title(p.doc) is None {
    // The title came from front matter only, so the body has no heading.
    let id = gen.id(plain_text(p.title))
    body.push(
      heading(1, id, render_inlines(@tinymarkdown.inlines(p.title), link)),
    )
  }
  body.push_iter(render_face(link, p.members, p.doc, gen).iter())
  let meta = PageMeta::{
    title: Some(p.title),
    description: p.description,
    og: Some({ url: "\{self.base_url}\{p.page_path()}", type_: Article, }),
  }
  let page = [
    page_header(@picoel.date(p.date), href=p.markdown_path(), filename=p.file),
    @picoel.article(body),
  ]
  for i = 1; i < p.members.length(); i = i + 1 {
    let m = p.members[i]
    page.push(member_section(self.linker(m.source), p.page_path(), m, gen))
  }
  match rel_nav(p.prev_nav, p.next_nav) {
    Some(nav) => page.push(nav)
    None => ()
  }
  layout(meta, page)
}

///|
/// doc_list links to every repository document, showing its file path
/// below the title.
fn Site::doc_list(self : Site) -> @el.Node {
  let body = [@picoel.h1([@picoel.text("Docs")])]
  for d in self.docs {
    body.push(
      @picoel.article([
        @picoel.hgroup([
          @picoel.h2([@picoel.a(d.page_path(), linked_title(d.title))]),
          @picoel.p([@picoel.text(d.source)]),
        ]),
      ]),
    )
  }
  let meta = PageMeta::{
    title: Some("Docs"),
    description: "Documents of this repository.",
    og: Some({ url: "\{self.base_url}/docs/", type_: Website, }),
  }
  layout(meta, body)
}

///|
fn Site::doc_page(self : Site, d : Doc) -> @el.Node {
  let link = self.linker(d.link_base())
  let gen = AnchorIds::new()
  let body = []
  if first_title(d.doc) is None {
    let id = gen.id(plain_text(d.title))
    body.push(
      heading(1, id, render_inlines(@tinymarkdown.inlines(d.title), link)),
    )
  }
  body.push_iter(render_face(link, d.members, d.doc, gen).iter())
  let meta = PageMeta::{
    title: Some(d.title),
    description: d.description,
    og: Some({ url: "\{self.base_url}\{d.page_path()}", type_: Article, }),
  }
  let page = [
    page_header(
      @picoel.small([@picoel.text(d.source)]),
      href=d.markdown_path(),
      filename=base(d.source),
    ),
    @picoel.article(body),
  ]
  for i = 1; i < d.members.length(); i = i + 1 {
    let m = d.members[i]
    page.push(member_section(self.linker(m.source), d.page_path(), m, gen))
  }
  match rel_nav(d.prev_nav, d.next_nav) {
    Some(nav) => page.push(nav)
    None => ()
  }
  layout(meta, page)
}

///|
/// render_face renders the page body: the face member's document, or its
/// raw text in a pre block when the face is not a Markdown file.
fn render_face(
  link : Linker,
  members : Array[Member],
  doc : @tinymarkdown.Document,
  gen : AnchorIds,
) -> Array[@el.Node] {
  if members is [face, ..] && !(face.body is Markdown(..)) {
    return [@picoel.pre(face.raw)]
  }
  render_document(doc, link, gen)
}

///|
/// render_document renders a document's blocks, followed by its footnote
/// section when a footnote reference was rendered. Each document gets its
/// own footnotes: the face and the members of a bundle number and anchor
/// theirs apart, so the same [^label] may mean a different note in each.
fn render_document(
  doc : @tinymarkdown.Document,
  link : Linker,
  gen : AnchorIds,
) -> Array[@el.Node] {
  let notes = Footnotes::new(gen, doc)
  let out = render_blocks(doc.children, link, gen, notes)
  if notes.section(link) is Some(sec) {
    out.push(sec)
  }
  out
}

///|
/// Footnotes numbers the [^label] references of one document as they
/// render, and writes the footnote section after it. The anchors it makes
/// are prefixed by scope, an id drawn from the page's AnchorIds, so two
/// documents on one page cannot share an anchor.
priv struct Footnotes {
  gen : AnchorIds
  mut scope : String? // assigned lazily, only once a defined reference renders
  defs : Map[String, Array[@tinymarkdown.Block]]
  order : Array[String] // labels in first-reference order
  num : Map[String, Int32] // label -> its number
  refs : Map[String, Int32] // label -> how many times it was referenced
}

///|
fn Footnotes::new(gen : AnchorIds, doc : @tinymarkdown.Document) -> Footnotes {
  let defs = Map([])
  for d in doc.footnotes {
    defs[d.label] = d.children
  }
  { gen, scope: None, defs, order: [], num: {}, refs: {}, }
}

///|
/// Footnotes::prefix is the anchor prefix of this document's footnotes,
/// drawn from the page's anchor generator so every rendered document's
/// are distinct.
fn Footnotes::prefix(self : Footnotes) -> String {
  match self.scope {
    Some(scope) => scope
    None => {
      let scope = self.gen.id("fn")
      self.scope = Some(scope)
      scope
    }
  }
}

///|
/// Footnotes::reference renders a [^label] reference: a superscript
/// number, anchored so the note can link back to it and linking to the
/// note. It returns None when the label names no definition, and the
/// caller writes the source text.
fn Footnotes::reference(self : Footnotes, label : String) -> @el.Node? {
  if !self.defs.contains(label) {
    return None
  }
  let n = match self.num.get(label) {
    Some(n) => n
    None => {
      self.order.push(label)
      let n = self.order.length()
      self.num[label] = n
      n
    }
  }
  let k = self.refs.get(label).unwrap_or(0) + 1
  self.refs[label] = k
  let mut id = "\{self.prefix()}:ref:\{n}"
  if k > 1 {
    id += ":\{k}"
  }
  Some(
    @el.el(@el.sup, [
      @el.Attr(@el.class, "footnote-ref"),
      @el.el(@el.a, [
        @el.Attr(@el.href, "#\{self.prefix()}:\{n}"),
        @el.Attr(@el.id, id),
        @picoel.text("\{n}"),
      ]),
    ]),
  )
}

///|
/// Footnotes::section is the footnote section of the document: an <ol> of
/// every note referenced, in the order the references appear. It returns
/// None when no reference rendered. A reference inside a note's body
/// registers while the section renders, so the range over order is read
/// live.
fn Footnotes::section(self : Footnotes, link : Linker) -> @el.Node? {
  if self.order.is_empty() {
    return None
  }
  let items = []
  for i = 0; i < self.order.length(); i = i + 1 {
    let label = self.order[i]
    let n = i + 1
    let back = @el.el(@el.a, [
      @el.Attr(@el.href, "#\{self.prefix()}:ref:\{n}"),
      @el.Attr(@el.class, "footnote-backref"),
      @el.Attr(@el.AttrName("aria-label"), "Back to reference \{n}"),
      @picoel.text("↩︎"),
    ])
    let body = self.defs[label]
    // The backref joins the note's last paragraph when it has one;
    // without one it is a paragraph of its own.
    let children = if !body.is_empty() &&
      body[body.length() - 1] is Paragraph(text) {
      let children = render_blocks(
        body[:body.length() - 1].to_owned(),
        link,
        self.gen,
        self,
      )
      children.push(
        @picoel.p(
          [
            ..render_inlines(
              @tinymarkdown.inlines(text),
              link,
              notes=Some(self),
            ),
            @picoel.text(" "),
            back,
          ],
        ),
      )
      children
    } else {
      let children = render_blocks(body, link, self.gen, self)
      children.push(@picoel.p([back]))
      children
    }
    items.push(
      @el.el(@el.li, [@el.Attr(@el.id, "\{self.prefix()}:\{n}"), ..children]),
    )
  }
  Some(
    @el.el(@el.section, [
      @el.Attr(@el.class, "footnotes"),
      @el.el(@el.hr, []),
      @el.el(@el.ol, items),
    ]),
  )
}

///|
/// member_section renders one member of a bundle below the face: an
/// article headed by its file name, which links to the raw file served
/// at <page>/<name>. A .md member renders as Markdown, an .svg member
/// shows as an image, and any other member is shown as a pre block.
fn member_section(
  link : Linker,
  base : String,
  m : Member,
  gen : AnchorIds,
) -> @el.Node {
  let id = gen.id(m.name)
  let body = [
    @el.el(@el.h2, [
      @el.Attr(@el.id, id),
      @picoel.a("\{base}/\{m.name}", [@picoel.code(m.name)]),
      permalink(id),
    ]),
  ]
  match m.body {
    Markdown(doc~, ..) => body.push_iter(render_document(doc, link, gen).iter())
    Svg =>
      body.push(
        @el.el(@el.img, [
          @el.Attr(@el.src, "\{base}/\{m.name}"),
          @el.Attr(@el.alt, m.name),
        ]),
      )
    Text => body.push(@picoel.pre(m.raw))
  }
  @picoel.article(body)
}

///|
/// rel_nav is the prev/next navigation below the article: prev on the
/// left and next on the right, split like the "Download .md" row above
/// it. A None item leaves its side empty; when both are None there is no
/// nav.
fn rel_nav(prev : NavItem?, next : NavItem?) -> @el.Node? {
  if prev is None && next is None {
    return None
  }
  let side = (heading : String, it : NavItem?) => {
    match it {
      None => @el.el(@el.ul, [])
      Some(it) => {
        let children = [
          @picoel.small([@picoel.text(heading)]),
          @el.el(@el.br, []),
        ]
        let label = render_inlines(it.label, no_links)
        match it.href {
          Some(href) => children.push(@picoel.a(href, label))
          None => children.push_iter(label.iter())
        }
        @el.el(@el.ul, [@el.el(@el.li, children)])
      }
    }
  }
  Some(@el.el(@el.nav, [side("← Previous", prev), side("Next →", next)]))
}

///|
/// no_links resolves no URL: a nav label renders its text only, since a
/// link cannot sit inside another link.
let no_links : Linker = _ => None

///|
fn Post::page_path(self : Post) -> String {
  "/\{self.collection.name()}/\{self.slug}"
}

///|
/// Post::markdown_path is where the post's Markdown source is served.
fn Post::markdown_path(self : Post) -> String {
  "\{self.page_path()}.md"
}

///|
fn Doc::page_path(self : Doc) -> String {
  "/docs/\{self.path}"
}

///|
/// Doc::markdown_path is where the document's Markdown source is served.
fn Doc::markdown_path(self : Doc) -> String {
  "\{self.page_path()}.md"
}

///|
/// page_header is the row above the article: info on the left and, on the
/// right, a small link that downloads the page's Markdown source. It sits
/// in main rather than in the article, where pico would pad it into a
/// band.
fn page_header(info : @el.Node, href~ : String, filename~ : String) -> @el.Node {
  let download = @picoel.small([
    @picoel.download_link(href, filename~, [@picoel.text("Download .md")]),
  ])
  @picoel.inner_header([@picoel.spread([info], end=[download])])
}

///|
/// status_text is Go's http.StatusText for the statuses the site sends.
fn status_text(status : Int32) -> String {
  match status {
    404 => "Not Found"
    500 => "Internal Server Error"
    _ => ""
  }
}

///|
fn error_page(status : Int32, message : String) -> @el.Node {
  let title = "\{status} \{status_text(status)}"
  layout({ title: Some(title), description: message, og: None, }, [
    @picoel.h1([@picoel.text(title)]),
    @picoel.p([@picoel.text(message)]),
    @picoel.p([@picoel.a("/", [@picoel.text("Back to all posts")])]),
  ])
}

///|
/// heading returns the heading element of level anchored at id.
fn heading(level : Int32, id : String, children : Array[@el.Node]) -> @el.Node {
  let tag = match level {
    1 => @el.h1
    2 => @el.h2
    3 => @el.h3
    4 => @el.h4
    _ => @el.h5
  }
  @el.el(tag, [@el.Attr(@el.id, id), ..children, permalink(id)])
}

///|
/// render_blocks converts the Markdown tree into nodes. Every piece of text
/// goes through @picoel.text, so HTML in posts is escaped. link resolves
/// the URLs of links. notes resolves footnote references.
fn render_blocks(
  bs : Array[@tinymarkdown.Block],
  link : Linker,
  gen : AnchorIds,
  notes : Footnotes,
) -> Array[@el.Node] {
  let inlines = (s : String) => {
    render_inlines(@tinymarkdown.inlines(s), link, notes=Some(notes))
  }
  bs.map(b => {
    match b {
      Section(level~, title~, children~) => {
        let id = gen.id(plain_text(title))
        @picoel.section(
          [
            heading(level, id, inlines(title)),
            ..render_blocks(children, link, gen, notes),
          ],
        )
      }
      Paragraph(text) => @picoel.p(inlines(text))
      List(list) => render_list(list, link, notes)
      Quote(children) =>
        @picoel.blockquote(render_blocks(children, link, gen, notes))
      Alert(kind~, children~) =>
        @el.el(
          @el.blockquote,
          [
            @el.Attr(@el.class, "markdown-alert markdown-alert-\{kind.name()}"),
            @el.el(@el.p, [
              @el.Attr(@el.class, "markdown-alert-title"),
              @picoel.text(alert_title(kind)),
            ]),
            ..render_blocks(children, link, gen, notes),
          ],
        )
      Table(header~, rows~) => {
        let cells = (row : Array[String]) => [ for c in row => inlines(c) ]
        @picoel.table(cells(header), [ for r in rows => cells(r) ])
      }
      CodeBlock(code, info~) =>
        // A ```svg block is the image itself: its content is
        // author-controlled markup, so it may be written out raw.
        if info is Some("svg") {
          @el.Raw(code)
        } else {
          @picoel.pre(code)
        }
      Details(summary~, children~) => {
        let body = render_blocks(children, link, gen, notes)
        if summary is Some(summary) {
          body.insert(
            0,
            @el.el(
              @el.Tag("summary"),
              render_inlines(
                @tinymarkdown.inlines(summary),
                link,
                notes=Some(notes),
              ),
            ),
          )
        }
        @el.el(@el.Tag("details"), body)
      }
    }
  })
}

///|
/// alert_title is the heading text of an alert block — the kind with its
/// first letter capitalized, as GitHub writes it.
fn alert_title(kind : @tinymarkdown.AlertKind) -> String {
  match kind {
    Note => "Note"
    Tip => "Tip"
    Important => "Important"
    Warning => "Warning"
    Caution => "Caution"
  }
}

///|
/// render_list renders a list — an <ol> for an ordered kind, a <ul> for a
/// bullet — with the nested list of an item inside its <li>.
fn render_list(
  list : @tinymarkdown.ItemList,
  link : Linker,
  notes : Footnotes,
) -> @el.Node {
  let lis = list.items.map(it => {
    let li = render_inlines(
      @tinymarkdown.inlines(it.text),
      link,
      notes=Some(notes),
    )
    if it.children is Some(children) {
      li.push(render_list(children, link, notes))
    }
    @picoel.li(li)
  })
  match list.kind {
    Ordered(start=1) => @el.el(@el.ol, lis)
    Ordered(start~) =>
      @el.el(@el.ol, [@el.Attr(@el.AttrName("start"), "\{start}"), ..lis])
    Bullet => @picoel.list(lis)
  }
}

///|
/// linked_title renders a title written in Markdown inside the link to its
/// page. Links in the title show only their text, as links cannot nest.
fn linked_title(title : String) -> Array[@el.Node] {
  render_inlines(@tinymarkdown.inlines(title), no_links, notes=None)
}

///|
/// plain_text drops the markup of inline Markdown: code spans and links
/// keep only their text, and a footnote reference keeps its source form.
/// It is for places that hold no HTML, such as <title>.
fn plain_text(s : String) -> String {
  let sb = StringBuilder()
  fn walk(ins : Array[@tinymarkdown.Inline]) {
    for i in ins {
      match i {
        Text(t) | Code(t) => sb.write_string(t)
        Link(children~, ..) => walk(children)
        Footnote(label) => sb.write_string("[^\{label}]")
      }
    }
  }

  walk(@tinymarkdown.inlines(s))
  sb.to_string()
}

///|
/// render_inlines turns code spans into <code> and links into <a>; the
/// rest is text. A link whose URL link rejects shows only its text. A
/// footnote reference whose label has no definition — or any reference
/// when notes is None — keeps its source text.
fn render_inlines(
  ins : Array[@tinymarkdown.Inline],
  link : Linker,
  notes~ : Footnotes? = None,
) -> Array[@el.Node] {
  let out = []
  for i in ins {
    match i {
      Text(t) => out.push(@picoel.text(t))
      Code(t) => out.push(@picoel.code(t))
      Link(children~, url~) => {
        let children = render_inlines(children, link, notes~)
        match link(url) {
          Some(href) => out.push(@picoel.a(href, children))
          None => out.push_iter(children.iter())
        }
      }
      Footnote(label) =>
        match notes {
          Some(notes) =>
            match notes.reference(label) {
              Some(r) => out.push(r)
              None => out.push(@picoel.text("[^\{label}]"))
            }
          None => out.push(@picoel.text("[^\{label}]"))
        }
    }
  }
  out
}
