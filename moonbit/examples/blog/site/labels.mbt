// The metadata labels of the slops list: a port of the Go blog's
// labels.go.

///|
/// audience_values are the positive markers a post may carry in its front
/// matter. They are not a partition: a post may carry several of them, and
/// no marker means only that none was claimed.
let audience_values : ReadOnlyArray[String] = [
  "self", "developers", "niche", "general",
]

///|
/// parse_audience reads the comma-separated audience front matter value,
/// keeping the order the author wrote.
fn parse_audience(
  name : String,
  value : String,
) -> Array[String] raise LoadError {
  let out = []
  if value == "" {
    return out
  }
  for part in value.split(",") {
    let v = part.trim(chars=" \t").to_owned()
    if v == "" {
      raise LoadError(message="\{name}: audience has an empty value")
    }
    if !audience_values.contains(v) {
      raise LoadError(
        message="\{name}: unknown audience \{v.escape()} (want one of [\{audience_values.join(" ")}])",
      )
    }
    if out.contains(v) {
      raise LoadError(message="\{name}: duplicate audience \{v.escape()}")
    }
    out.push(v)
  }
  out
}

///|
/// audience_label is the Japanese display name of one audience marker.
fn audience_label(audience : String) -> String {
  match audience {
    "self" => "自分用"
    "developers" => "開発者向け"
    "niche" => "狭め"
    "general" => "広め"
    _ => audience
  }
}

///|
/// Post::list_labels are the small metadata labels of a slops list card:
/// the author-chosen audience first, then the computed size, bundle shape,
/// and whether curated navigation connects it to a series.
fn Post::list_labels(self : Post) -> Array[String] {
  let labels = []
  for a in self.audience {
    labels.push(audience_label(a))
  }
  labels.push(length_label(self.prose_chars()))
  if self.members.length() > 0 {
    labels.push("bundle \{self.members.length()}")
  }
  if self.prev is Some(_) || self.next is Some(_) {
    labels.push("続きもの")
  }
  labels
}

///|
/// length_label is the rough amount of prose, not a reading time. The
/// boundaries come from the distribution of the existing slops.
fn length_label(chars : Int32) -> String {
  if chars < 4000 {
    "短い"
  } else if chars < 12000 {
    "中くらい"
  } else {
    "長い"
  }
}

///|
/// Post::prose_chars counts the prose of the post's Markdown without code
/// fences. A bundle is counted as a whole, across its Markdown members.
fn Post::prose_chars(self : Post) -> Int32 {
  if self.members.is_empty() {
    return document_prose_chars(self.doc)
  }
  let mut n = 0
  for m in self.members {
    if m.markdown() is Some((_, doc)) {
      n += document_prose_chars(doc)
    }
  }
  n
}

///|
fn document_prose_chars(doc : @tinymarkdown.Document) -> Int32 {
  let mut n = blocks_prose_chars(doc.children)
  for def in doc.footnotes {
    n += blocks_prose_chars(def.children)
  }
  n
}

///|
fn blocks_prose_chars(bs : Array[@tinymarkdown.Block]) -> Int32 {
  let mut n = 0
  for b in bs {
    n += match b {
      Section(title~, children~, ..) =>
        text_chars(title) + blocks_prose_chars(children)
      Paragraph(text) => text_chars(text)
      List(list) => list_prose_chars(list)
      Quote(children) => blocks_prose_chars(children)
      Alert(children~, ..) => blocks_prose_chars(children)
      Table(header~, rows~) => {
        let mut cells = 0
        for row in [header, ..rows] {
          for cell in row {
            cells += text_chars(cell)
          }
        }
        cells
      }
      CodeBlock(_, ..) => 0
      Details(summary~, children~) => {
        let summary_chars = match summary {
          Some(s) => text_chars(s)
          None => 0
        }
        summary_chars + blocks_prose_chars(children)
      }
    }
  }
  n
}

///|
fn list_prose_chars(list : @tinymarkdown.ItemList) -> Int32 {
  items_prose_chars(list.items)
}

///|
fn items_prose_chars(items : Array[@tinymarkdown.Item]) -> Int32 {
  let mut n = 0
  for it in items {
    n += text_chars(it.text)
    if it.children is Some(children) {
      n += list_prose_chars(children)
    }
  }
  n
}

///|
/// text_chars counts non-whitespace characters. The label is only a rough
/// amount, so combining marks need no special treatment beyond iterating
/// characters rather than bytes or UTF-16 code units.
fn text_chars(s : String) -> Int32 {
  let mut n = 0
  for c in s.iter() {
    if !c.is_whitespace() {
      n += 1
    }
  }
  n
}
