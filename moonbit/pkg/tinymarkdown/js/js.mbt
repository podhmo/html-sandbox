// tinymarkdown for the js target: parse and inlines, returning plain JS
// objects for a JS/TS host to consume.

///|
/// Js is a JS value: what parse and inlines return.
#external
pub type Js

///|
extern "js" fn new_object() -> Js = "() => ({})"

///|
extern "js" fn new_array() -> Js = "() => []"

///|
extern "js" fn set(obj : Js, key : String, value : Js) -> Unit = "(o, k, v) => { o[k] = v; }"

///|
extern "js" fn push(arr : Js, value : Js) -> Unit = "(a, v) => { a.push(v); }"

///|
extern "js" fn of_string(s : String) -> Js = "(s) => s"

///|
extern "js" fn of_int(n : Int32) -> Js = "(n) => n"

///|
extern "js" fn js_null() -> Js = "() => null"

///|
fn[T] array(xs : Array[T], f : (T) -> Js) -> Js {
  let a = new_array()
  for x in xs {
    push(a, f(x))
  }
  a
}

///|
fn strings(xs : Array[String]) -> Js {
  array(xs, of_string)
}

///|
fn object(kind : String, fields : Array[(String, Js)]) -> Js {
  let o = new_object()
  set(o, "kind", of_string(kind))
  for field in fields {
    set(o, field.0, field.1)
  }
  o
}

///|
/// parse is tinymarkdown's parse, returning a Document of the TS port.
#export_name("parse")
pub fn parse(src : String) -> Js {
  let doc = @tinymarkdown.parse(src)
  let o = new_object()
  set(o, "children", blocks(doc.children))
  set(o, "footnotes", footnote_defs(doc.footnotes))
  o
}

///|
fn footnote_defs(defs : Array[@tinymarkdown.FootnoteDef]) -> Js {
  array(defs, d => {
    object("footnote", [
      ("label", of_string(d.label)),
      ("children", blocks(d.children)),
    ])
  })
}

///|
fn blocks(bs : Array[@tinymarkdown.Block]) -> Js {
  array(bs, b => {
    match b {
      Section(level~, title~, children~) =>
        object("section", [
          ("level", of_int(level)),
          ("title", of_string(title)),
          ("children", blocks(children)),
        ])
      Paragraph(text) => object("paragraph", [("text", of_string(text))])
      List(list) => object("list", [("list", item_list(list))])
      Quote(children) => object("quote", [("children", blocks(children))])
      Alert(kind~, children~) =>
        object("alert", [
          ("alert", of_string(kind.name())),
          ("children", blocks(children)),
        ])
      Table(header~, rows~) =>
        object("table", [
          ("header", strings(header)),
          ("rows", array(rows, strings)),
        ])
      CodeBlock(code, ..) => object("code", [("code", of_string(code))])
      Details(summary~, children~) =>
        object("details", [
          (
            "summary",
            match summary {
              Some(s) => of_string(s)
              None => js_null()
            },
          ),
          ("children", blocks(children)),
        ])
    }
  })
}

///|
/// item_list is the JS shape of an ItemList: kind and items, with start
/// added when the list is ordered.
fn item_list(list : @tinymarkdown.ItemList) -> Js {
  let o = new_object()
  match list.kind {
    Bullet => set(o, "kind", of_string("bullet"))
    Ordered(start~) => {
      set(o, "kind", of_string("ordered"))
      set(o, "start", of_int(start))
    }
  }
  set(o, "items", array(list.items, item))
  o
}

///|
fn item(it : @tinymarkdown.Item) -> Js {
  let o = new_object()
  set(o, "text", of_string(it.text))
  match it.children {
    Some(children) => set(o, "children", item_list(children))
    None => set(o, "children", js_null())
  }
  o
}

///|
/// inlines is tinymarkdown's inlines, returning the Inline[] of the TS port.
#export_name("inlines")
pub fn inlines(s : String) -> Js {
  inline_array(@tinymarkdown.inlines(s))
}

///|
fn inline_array(xs : Array[@tinymarkdown.Inline]) -> Js {
  array(xs, i => {
    match i {
      Text(t) => object("text", [("text", of_string(t))])
      Code(t) => object("code", [("text", of_string(t))])
      Link(children~, url~) =>
        object("link", [
          ("children", inline_array(children)),
          ("url", of_string(url)),
        ])
      Footnote(label) => object("footnote", [("label", of_string(label))])
    }
  })
}
