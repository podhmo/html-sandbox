// svg.mbt -- a tiny builder for small concept figures (port of svg.ts).
//
// The point is not a DSL: it is that no coordinate is ever written twice.
// A box owns its position, an arrow takes anchors (`anchor(shape, E)`),
// so a line endpoint cannot drift away from the shape it is meant to
// touch. The canvas derives its own viewBox from what was drawn, so a
// label cannot silently fall outside it.

///|
#derive(Eq)
pub(all) enum Side {
  N
  S
  E
  W
}

///|
pub type Point = (Double, Double)

///|
#derive(Debug)
pub(all) struct Shape {
  x : Double
  y : Double
  w : Double
  h : Double
}

///|
/// Explicit output viewport for figures that must keep a fixed
/// coordinate system (small-multiple thumbnails, reference probes).
/// When omitted, `render` keeps deriving the viewBox from drawn content.
#derive(Debug)
pub(all) struct ViewBox {
  x : Double
  y : Double
  w : Double
  h : Double
}

///|
#derive(Debug)
pub(all) enum Sizing {
  Auto
  Fixed(Double)
}

///|
#derive(Eq)
pub(all) enum TextAnchor {
  Start
  Middle
  End
}

///|
#derive(Eq)
pub(all) enum Heads {
  End
  Start
  Both
  NoHead
}

///|
/// Shape of arrowheads. `Open` is the historical two-stroke V; `Closed`
/// is a filled triangle used by diagram and flow notation.
#derive(Eq)
pub(all) enum ArrowHead {
  Open
  Closed
}

///|
/// Orthogonal connector routing: horizontal-then-vertical, vertical-then-
/// horizontal, or a straight line.
#derive(Eq)
pub(all) enum Elbow {
  HV
  VH
  Direct
}

///|
/// Underline style for text, porting the TS `boolean | number` option:
/// `No` draws nothing, `Yes` draws the default 2px rule, `Custom(w)`
/// draws a rule of width `w`. As a sum type the off/on/custom cases are
/// exhaustive in `match`, rather than a magic `0` inside a Double.
#derive(Eq)
pub(all) enum Underline {
  No
  Yes
  Custom(Double)
}

///|
/// What sits at the ends of an `arrow` call: a single polyline with
/// its `Heads` decoration, or a parallel request/response pair at the
/// given offset. In the TS kit `heads` and `split` were independent
/// options, so `heads=Both` together with `split` silently ignored the
/// heads choice; folding them into one enum removes that state.
#derive(Eq)
pub(all) enum Ends {
  Single(Heads)
  Pair(Double)
}

///|
#derive(Eq)
pub(all) enum HighlightMode {
  Wash
  Ring
}

///|
/// Categorical palette for the "colorful" option: Okabe-Ito-derived
/// hues with lightness adjusted to stay legible on both light and dark
/// backgrounds. The default figure is colorless (currentColor only);
/// pass `color=c.color(i)` on strokes/fills when series distinction
/// needs hue — six categories max, per the figure guideline.
pub let palette : Array[String] = [
  "#3B82C4", // blue
   "#E69F00", // orange
   "#00A876", // bluish green
   "#D55E00", // vermillion
   "#CC79A7", // reddish purple
   "#56B4E9", // sky blue
]

///|
let ascii_w : Double = 0.55

///|
let cjk_w : Double = 1.0

///|
pub fn text_width(s : String, size~ : Double) -> Double {
  s
  .iter()
  .fold(init=0.0, fn(w, ch) {
    w + (if ch.to_int() > 0x2e80 { cjk_w } else { ascii_w }) * size
  })
}

///|
fn esc(s : String) -> String {
  s
  .replace_all(old="&", new="&amp;")
  .replace_all(old="<", new="&lt;")
  .replace_all(old=">", new="&gt;")
}

///|
fn num(v : Double) -> String {
  // Match JS String(v): integral values print without a fraction
  // (up to 1e21, where JS switches to exponential notation).
  if v == v.trunc() && v.abs() < 9.0e18 {
    v.to_int64().to_string()
  } else {
    v.to_string()
  }
}

/// Pull a polyline's ends toward its middle by `start`/`end` px.

///|
fn trim_ends(pts : Array[Point], start : Double, end : Double) -> Array[Point] {
  let out = pts.copy()
  if start > 0 && out.length() > 1 {
    let d = @math.hypot(out[1].0 - out[0].0, out[1].1 - out[0].1)
    let dd = if d == 0 { 1.0 } else { d }
    out[0] = (
      out[0].0 + (out[1].0 - out[0].0) / dd * start,
      out[0].1 + (out[1].1 - out[0].1) / dd * start,
    )
  }
  let n = out.length()
  if end > 0 && n > 1 {
    let d = @math.hypot(
      out[n - 1].0 - out[n - 2].0,
      out[n - 1].1 - out[n - 2].1,
    )
    let dd = if d == 0 { 1.0 } else { d }
    out[n - 1] = (
      out[n - 1].0 - (out[n - 1].0 - out[n - 2].0) / dd * end,
      out[n - 1].1 - (out[n - 1].1 - out[n - 2].1) / dd * end,
    )
  }
  out
}

///|
fn side_point(b : Shape, side : Side) -> Point {
  match side {
    N => (b.x + b.w / 2.0, b.y)
    S => (b.x + b.w / 2.0, b.y + b.h)
    W => (b.x, b.y + b.h / 2.0)
    E => (b.x + b.w, b.y + b.h / 2.0)
  }
}

///|
/// One node of the picture tree. A leaf (`El`) is an emitted SVG
/// fragment plus the points it covers; a `Group` bundles nodes that
/// logically form one figure (a box and its label, an arrow line and
/// its heads) so bounds and rendering are folds over the tree rather
/// than state threaded through every draw call.
priv enum Node {
  El(String, Array[Point])
  Group(Array[Node])
}

///|
fn Node::emit(self : Node) -> String {
  match self {
    El(s, _) => s
    Group(ns) => ns.map(Node::emit).join("\n")
  }
}

///|
fn Node::bounds(self : Node) -> Bounds? {
  match self {
    El(_, covered) =>
      covered.fold(init=None, fn(b, p) { Some(extend_bounds(b, p)) })
    Group(ns) => ns.fold(init=None, fn(b, n) { merge_bounds(b, n.bounds()) })
  }
}

///|
fn merge_bounds(a : Bounds?, b : Bounds?) -> Bounds? {
  match (a, b) {
    (None, x) => x
    (x, None) => x
    (Some(a), Some(b)) =>
      Some({
        min_x: if a.min_x < b.min_x {
          a.min_x
        } else {
          b.min_x
        },
        min_y: if a.min_y < b.min_y {
          a.min_y
        } else {
          b.min_y
        },
        max_x: if a.max_x > b.max_x {
          a.max_x
        } else {
          b.max_x
        },
        max_y: if a.max_y > b.max_y {
          a.max_y
        } else {
          b.max_y
        },
      })
  }
}

///|
fn extend_bounds(b : Bounds?, p : Point) -> Bounds {
  match b {
    None => { min_x: p.0, min_y: p.1, max_x: p.0, max_y: p.1, }
    Some(b) => b.cover(p)
  }
}

///|
fn nodes_bounds(ns : Array[Node]) -> Bounds? {
  ns.fold(init=None, fn(b, n) { merge_bounds(b, n.bounds()) })
}

///|
fn emit_nodes(ns : Array[Node]) -> String {
  ns.map(Node::emit).join("\n")
}

///|
/// The document is one tree: a backdrop layer (highlight washes and
/// rings, painted first) and a content layer. Draw calls append nodes;
/// `render` folds the tree into the SVG element.
pub struct Canvas {
  margin : Double
  priv backdrop : Array[Node]
  priv parts : Array[Node]
}

///|
pub fn Canvas::Canvas(margin~ : Double = 10) -> Canvas {
  { margin, backdrop: [], parts: [], }
}

///|
priv struct Bounds {
  min_x : Double
  min_y : Double
  max_x : Double
  max_y : Double
}

///|
fn Bounds::cover(self : Bounds, p : Point) -> Bounds {
  {
    min_x: if p.0 < self.min_x {
      p.0
    } else {
      self.min_x
    },
    min_y: if p.1 < self.min_y {
      p.1
    } else {
      self.min_y
    },
    max_x: if p.0 > self.max_x {
      p.0
    } else {
      self.max_x
    },
    max_y: if p.1 > self.max_y {
      p.1
    } else {
      self.max_y
    },
  }
}

///|
fn Canvas::push(self : Canvas, node : Node) -> Unit {
  self.parts.push(node)
}

///|
fn stroke_attrs(
  dash~ : String?,
  opacity~ : Double?,
  width~ : Double,
  color~ : String,
  stroke_opacity~ : Double? = None,
) -> String {
  let w = " stroke-width=\"\{num(width)}\""
  let d = match dash {
    None => ""
    Some(p) => " stroke-dasharray=\"\{p}\""
  }
  let o = match opacity {
    Some(v) => " opacity=\"\{num(v)}\""
    None => ""
  }
  let so = match stroke_opacity {
    Some(v) => " stroke-opacity=\"\{num(v)}\""
    None => ""
  }
  " stroke=\"\{esc(color)}\"" + w + d + o + so
}

///|
fn fill_attrs(fill~ : String, fill_opacity~ : Double?) -> String {
  let fo = match fill_opacity {
    Some(v) => " fill-opacity=\"\{num(v)}\""
    None => ""
  }
  " fill=\"\{esc(fill)}\"" + fo
}

///|
/// Typed SVG path assembly. Unlike raw `d` strings, every command also
/// records the points needed for bounds: endpoints for straight lines,
/// endpoints plus control hull points for Bézier curves, and sampled
/// points for elliptical arcs.
pub struct PathBuilder {
  priv cmds : Array[String]
  priv covered_pts : Array[Point]
  mut current : Point?
  mut start : Point?
}

///|
pub fn PathBuilder::PathBuilder() -> PathBuilder {
  { cmds: [], covered_pts: [], current: None, start: None, }
}

///|
fn fmt_pt(p : Point) -> String {
  "\{num(p.0)} \{num(p.1)}"
}

///|
fn PathBuilder::need_current(self : PathBuilder) -> Point {
  match self.current {
    Some(p) => p
    None => abort("path command needs move_to first")
  }
}

///|
fn PathBuilder::cover(self : PathBuilder, p : Point) -> Unit {
  self.covered_pts.push(p)
}

///|
pub fn PathBuilder::move_to(self : PathBuilder, p : Point) -> Unit {
  self.cmds.push("M\{fmt_pt(p)}")
  self.current = Some(p)
  self.start = Some(p)
  self.cover(p)
}

///|
pub fn PathBuilder::line_to(self : PathBuilder, p : Point) -> Unit {
  self.need_current() |> ignore
  self.cmds.push("L\{fmt_pt(p)}")
  self.current = Some(p)
  self.cover(p)
}

///|
pub fn PathBuilder::cubic_to(
  self : PathBuilder,
  c1 : Point,
  c2 : Point,
  p : Point,
) -> Unit {
  self.need_current() |> ignore
  self.cmds.push("C\{fmt_pt(c1)} \{fmt_pt(c2)} \{fmt_pt(p)}")
  // A cubic Bézier is contained in its control-point convex hull, so
  // these four points are a conservative bound without solving extrema.
  self.cover(c1)
  self.cover(c2)
  self.cover(p)
  self.current = Some(p)
}

///|
pub fn PathBuilder::quadratic_to(
  self : PathBuilder,
  c : Point,
  p : Point,
) -> Unit {
  self.need_current() |> ignore
  self.cmds.push("Q\{fmt_pt(c)} \{fmt_pt(p)}")
  self.cover(c)
  self.cover(p)
  self.current = Some(p)
}

///|
fn angle_point(
  cx : Double,
  cy : Double,
  rx : Double,
  ry : Double,
  phi : Double,
  theta : Double,
) -> Point {
  let cp = @math.cos(phi)
  let sp = @math.sin(phi)
  let ct = @math.cos(theta)
  let st = @math.sin(theta)
  (cx + rx * cp * ct - ry * sp * st, cy + rx * sp * ct + ry * cp * st)
}

///|
/// Add an SVG elliptical arc command. `rotation` is in degrees. Bounds
/// are sampled along the arc; this is slightly conservative for very
/// small steps and avoids exposing endpoint-parameterization math to
/// callers.
pub fn PathBuilder::arc_to(
  self : PathBuilder,
  rx : Double,
  ry : Double,
  to : Point,
  rotation~ : Double = 0,
  large_arc~ : Bool = false,
  sweep~ : Bool = true,
) -> Unit {
  let from = self.need_current()
  let mut arx = rx.abs()
  let mut ary = ry.abs()
  if arx == 0.0 || ary == 0.0 || (from.0 == to.0 && from.1 == to.1) {
    self.line_to(to)
    return
  }
  let phi = rotation * @math.PI / 180.0
  let cp = @math.cos(phi)
  let sp = @math.sin(phi)
  let dx = (from.0 - to.0) / 2.0
  let dy = (from.1 - to.1) / 2.0
  let x1p = cp * dx + sp * dy
  let y1p = -sp * dx + cp * dy
  let lambda = x1p * x1p / (arx * arx) + y1p * y1p / (ary * ary)
  if lambda > 1.0 {
    let scale = lambda.sqrt()
    arx *= scale
    ary *= scale
  }
  let rx2 = arx * arx
  let ry2 = ary * ary
  let x1p2 = x1p * x1p
  let y1p2 = y1p * y1p
  let den = rx2 * y1p2 + ry2 * x1p2
  let num0 = rx2 * ry2 - rx2 * y1p2 - ry2 * x1p2
  let ratio = if den == 0.0 { 0.0 } else { @cmp.maximum(0.0, num0 / den) }
  let sign = if large_arc == sweep { -1.0 } else { 1.0 }
  let coef = sign * ratio.sqrt()
  let cxp = coef * arx * y1p / ary
  let cyp = coef * -ary * x1p / arx
  let cx = cp * cxp - sp * cyp + (from.0 + to.0) / 2.0
  let cy = sp * cxp + cp * cyp + (from.1 + to.1) / 2.0
  let theta = @math.atan2((y1p - cyp) / ary, (x1p - cxp) / arx)
  let end_theta = @math.atan2((-y1p - cyp) / ary, (-x1p - cxp) / arx)
  let mut delta = end_theta - theta
  if sweep && delta < 0.0 {
    delta += 2.0 * @math.PI
  } else if !sweep && delta > 0.0 {
    delta -= 2.0 * @math.PI
  }
  self.cmds.push(
    "A\{num(arx)} \{num(ary)} \{num(rotation)} " +
    (if large_arc { "1" } else { "0" }) +
    " " +
    (if sweep { "1" } else { "0" }) +
    " \{fmt_pt(to)}",
  )
  let steps = 32
  for i in 1..<=steps {
    let t = theta + delta * i.to_double() / steps.to_double()
    self.cover(angle_point(cx, cy, arx, ary, phi, t))
  }
  self.current = Some(to)
}

///|
pub fn PathBuilder::close(self : PathBuilder) -> Unit {
  match self.start {
    Some(p) => {
      self.cmds.push("Z")
      self.current = Some(p)
      self.cover(p)
    }
    None => abort("close needs move_to first")
  }
}

///|
pub fn PathBuilder::d(self : PathBuilder) -> String {
  self.cmds.join(" ")
}

///|
pub fn PathBuilder::covered(self : PathBuilder) -> Array[Point] {
  self.covered_pts.copy()
}

///|
/// Straight polyline as a typed path.
pub fn polyline_path(pts : Array[Point]) -> PathBuilder {
  if pts.length() == 0 {
    abort("polyline_path needs at least one point")
  }
  let b = PathBuilder::PathBuilder()
  b.move_to(pts[0])
  for i in 1..<pts.length() {
    b.line_to(pts[i])
  }
  b
}

///|
/// Catmull-Rom spline through every input point, emitted as cubic
/// Bézier segments. This keeps authors in data coordinates instead of
/// hand-writing control points for smooth density/area curves.
pub fn smooth_path(pts : Array[Point]) -> PathBuilder {
  if pts.length() < 2 {
    abort("smooth_path needs at least two points")
  }
  let b = PathBuilder::PathBuilder()
  b.move_to(pts[0])
  for i in 0..<(pts.length() - 1) {
    let p0 = if i == 0 { pts[0] } else { pts[i - 1] }
    let p1 = pts[i]
    let p2 = pts[i + 1]
    let p3 = if i + 2 < pts.length() { pts[i + 2] } else { p2 }
    let c1 = (p1.0 + (p2.0 - p0.0) / 6.0, p1.1 + (p2.1 - p0.1) / 6.0)
    let c2 = (p2.0 - (p3.0 - p1.0) / 6.0, p2.1 - (p3.1 - p1.1) / 6.0)
    b.cubic_to(c1, c2, p2)
  }
  b
}

///|
fn polar(cx : Double, cy : Double, r : Double, deg : Double) -> Point {
  let a = deg * @math.PI / 180.0
  (cx + r * @math.cos(a), cy + r * @math.sin(a))
}

///|
/// Pie slice path. Angles are degrees in screen coordinates: 0 is east,
/// positive angles move clockwise. Use a negative/positive delta across
/// 180 degrees for a large slice.
pub fn pie_slice(
  cx : Double,
  cy : Double,
  r : Double,
  start~ : Double,
  end~ : Double,
) -> PathBuilder {
  let b = PathBuilder::PathBuilder()
  let p0 = polar(cx, cy, r, start)
  let p1 = polar(cx, cy, r, end)
  let delta = end - start
  b.move_to((cx, cy))
  b.line_to(p0)
  b.arc_to(r, r, p1, large_arc=delta.abs() > 180.0, sweep=delta >= 0.0)
  b.close()
  b
}

///|
/// Donut slice path. Angle convention follows `pie_slice`.
pub fn donut_slice(
  cx : Double,
  cy : Double,
  inner : Double,
  outer : Double,
  start~ : Double,
  end~ : Double,
) -> PathBuilder {
  let b = PathBuilder::PathBuilder()
  let outer0 = polar(cx, cy, outer, start)
  let outer1 = polar(cx, cy, outer, end)
  let inner1 = polar(cx, cy, inner, end)
  let inner0 = polar(cx, cy, inner, start)
  let delta = end - start
  let large = delta.abs() > 180.0
  let forward = delta >= 0.0
  b.move_to(outer0)
  b.arc_to(outer, outer, outer1, large_arc=large, sweep=forward)
  b.line_to(inner1)
  b.arc_to(inner, inner, inner0, large_arc=large, sweep=!forward)
  b.close()
  b
}

/// Palette color for the colorful option. Indexes wrap around, but
/// the guideline caps categorical color use at six anyway.

///|
pub fn Canvas::color(_self : Canvas, i : Int32) -> String {
  let n = palette.length()
  palette[(i % n + n) % n]
}

///|
fn Canvas::label_lines(
  self : Canvas,
  cx : Double,
  cy : Double,
  label : String,
  size : Double,
  opacity~ : Double?,
  underline~ : Underline,
) -> Node {
  let lines = [ for s in label.split("\n") => s.to_owned() ]
  let lh = size * 1.3
  let k = lines.length()
  Group(
    lines.mapi(fn(i, s) {
      self.text_node(
        cx,
        cy + (i.to_double() - (k - 1).to_double() / 2.0) * lh,
        s,
        anchor=Middle,
        central=true,
        size~,
        opacity~,
        underline~,
      )
    }),
  )
}

/// Shapes return {x, y, w, h}; anchors and placement read from it.
/// Pass `Auto` for `w` to size the box to its widest label line
/// (+pad_x each side).

///|
pub fn Canvas::box(
  self : Canvas,
  x : Double,
  y : Double,
  w : Sizing,
  h : Double,
  label~ : String? = None,
  rx~ : Double = 8,
  pad_x~ : Double = 16,
  size~ : Double = 14,
  dash~ : String? = None,
  opacity~ : Double? = None,
  width~ : Double = 1.5,
  color~ : String = "currentColor",
  underline~ : Underline = No,
) -> Shape {
  let ww = match w {
    Auto =>
      match label {
        None => abort("box w=Auto needs a label")
        Some(l) =>
          l
          .split("\n")
          .fold(init=0.0, fn(m, s) {
            @cmp.maximum(m, text_width(s.to_owned(), size~))
          }) +
          2.0 * pad_x
      }
    Fixed(v) => v
  }
  let rect = El(
    "<rect x=\"\{num(x)}\" y=\"\{num(y)}\" width=\"\{num(ww)}\" height=\"\{num(h)}\" rx=\"\{num(rx)}\"" +
    " fill=\"none\"\{stroke_attrs(dash~, opacity~, width~, color~)}/>",
    [(x, y), (x + ww, y + h)],
  )
  let node = match label {
    Some(l) =>
      Group([
        rect,
        self.label_lines(
          x + ww / 2.0,
          y + h / 2.0,
          l,
          size,
          opacity~,
          underline~,
        ),
      ])
    None => rect
  }
  self.push(node)
  { x, y, w: ww, h, }
}

/// Low-level rectangle primitive. Unlike `box`, this is for diagram
/// marks rather than label containers: dimensions are explicit and fill
/// is available. A label can still be attached when the rectangle is a
/// node in a conceptual diagram.
///

///|
pub fn Canvas::rect(
  self : Canvas,
  x : Double,
  y : Double,
  w : Double,
  h : Double,
  label~ : String? = None,
  rx~ : Double = 0,
  size~ : Double = 14,
  dash~ : String? = None,
  opacity~ : Double? = None,
  width~ : Double = 1.5,
  color~ : String = "currentColor",
  fill~ : String = "none",
  fill_opacity~ : Double? = None,
  stroke_opacity~ : Double? = None,
  underline~ : Underline = No,
) -> Shape {
  let rect = El(
    "<rect x=\"\{num(x)}\" y=\"\{num(y)}\" width=\"\{num(w)}\" height=\"\{num(h)}\" rx=\"\{num(rx)}\"" +
    "\{fill_attrs(fill~, fill_opacity~)}\{stroke_attrs(dash~, opacity~, width~, color~, stroke_opacity~)}/>",
    [(x, y), (x + w, y + h)],
  )
  let node = match label {
    Some(l) =>
      Group([
        rect,
        self.label_lines(
          x + w / 2.0,
          y + h / 2.0,
          l,
          size,
          opacity~,
          underline~,
        ),
      ])
    None => rect
  }
  self.push(node)
  { x, y, w, h, }
}

///|
pub fn Canvas::circle(
  self : Canvas,
  cx : Double,
  cy : Double,
  r : Double,
  label~ : String? = None,
  size~ : Double = 14,
  dash~ : String? = None,
  opacity~ : Double? = None,
  width~ : Double = 1.5,
  color~ : String = "currentColor",
  fill~ : String = "none",
  fill_opacity~ : Double? = None,
  stroke_opacity~ : Double? = None,
  underline~ : Underline = No,
) -> Shape {
  let ring = El(
    "<circle cx=\"\{num(cx)}\" cy=\"\{num(cy)}\" r=\"\{num(r)}\"" +
    "\{fill_attrs(fill~, fill_opacity~)}\{stroke_attrs(dash~, opacity~, width~, color~, stroke_opacity~)}/>",
    [(cx - r, cy - r), (cx + r, cy + r)],
  )
  let node = match label {
    Some(l) =>
      Group([ring, self.label_lines(cx, cy, l, size, opacity~, underline~)])
    None => ring
  }
  self.push(node)
  { x: cx - r, y: cy - r, w: 2.0 * r, h: 2.0 * r, }
}

///|
pub fn Canvas::ellipse(
  self : Canvas,
  cx : Double,
  cy : Double,
  rx : Double,
  ry : Double,
  dash~ : String? = None,
  opacity~ : Double? = None,
  width~ : Double = 1.5,
  color~ : String = "currentColor",
  fill~ : String = "none",
  fill_opacity~ : Double? = None,
  stroke_opacity~ : Double? = None,
) -> Shape {
  self.push(
    El(
      "<ellipse cx=\"\{num(cx)}\" cy=\"\{num(cy)}\" rx=\"\{num(rx)}\" ry=\"\{num(ry)}\"" +
      "\{fill_attrs(fill~, fill_opacity~)}\{stroke_attrs(dash~, opacity~, width~, color~, stroke_opacity~)}/>",
      [(cx - rx, cy - ry), (cx + rx, cy + ry)],
    ),
  )
  { x: cx - rx, y: cy - ry, w: 2.0 * rx, h: 2.0 * ry, }
}

///|
fn points_attr(pts : Array[Point]) -> String {
  pts.map(fn(p) { "\{num(p.0)},\{num(p.1)}" }).join(" ")
}

///|
pub fn Canvas::polyline(
  self : Canvas,
  pts : Array[Point],
  dash~ : String? = None,
  opacity~ : Double? = None,
  width~ : Double = 1.5,
  color~ : String = "currentColor",
  fill~ : String = "none",
  fill_opacity~ : Double? = None,
  stroke_opacity~ : Double? = None,
) -> Unit {
  self.push(
    El(
      "<polyline points=\"\{points_attr(pts)}\"" +
      "\{fill_attrs(fill~, fill_opacity~)}\{stroke_attrs(dash~, opacity~, width~, color~, stroke_opacity~)}/>",
      pts,
    ),
  )
}

///|
pub fn Canvas::polygon(
  self : Canvas,
  pts : Array[Point],
  dash~ : String? = None,
  opacity~ : Double? = None,
  width~ : Double = 1.5,
  color~ : String = "currentColor",
  fill~ : String = "none",
  fill_opacity~ : Double? = None,
  stroke_opacity~ : Double? = None,
) -> Unit {
  self.push(
    El(
      "<polygon points=\"\{points_attr(pts)}\"" +
      "\{fill_attrs(fill~, fill_opacity~)}\{stroke_attrs(dash~, opacity~, width~, color~, stroke_opacity~)}/>",
      pts,
    ),
  )
}

///|
pub fn Canvas::text(
  self : Canvas,
  x : Double,
  y : Double,
  s : String,
  anchor~ : TextAnchor = Start,
  central~ : Bool = false,
  size~ : Double = 14,
  opacity~ : Double? = None,
  color~ : String = "currentColor",
  underline~ : Underline = No,
) -> Unit {
  self.push(
    self.text_node(
      x,
      y,
      s,
      anchor~,
      central~,
      size~,
      opacity~,
      color~,
      underline~,
    ),
  )
}

///|
fn Canvas::text_node(
  _self : Canvas,
  x : Double,
  y : Double,
  s : String,
  anchor~ : TextAnchor = Start,
  central~ : Bool = false,
  size~ : Double = 14,
  opacity~ : Double? = None,
  color~ : String = "currentColor",
  underline~ : Underline = No,
) -> Node {
  let a = match anchor {
    Start => ""
    Middle => " text-anchor=\"middle\""
    End => " text-anchor=\"end\""
  }
  let bl = if central { " dominant-baseline=\"central\"" } else { "" }
  let o = match opacity {
    Some(v) => " opacity=\"\{num(v)}\""
    None => ""
  }
  let w = text_width(s, size~)
  let lx = match anchor {
    Middle => x - w / 2.0
    End => x - w
    Start => x
  }
  let ty = if central { y - size / 2.0 } else { y - size }
  let by = ty + size * 1.2
  let uw = match underline {
    No => 0.0
    Yes => 2.0
    Custom(w) => w
  }
  let leaf = El(
    "<text x=\"\{num(x)}\" y=\"\{num(y)}\" font-size=\"\{num(size)}\"\{a}\{bl} fill=\"\{esc(color)}\"\{o}>\{esc(s)}</text>",
    [(lx, ty), (lx + w, by)],
  )
  if uw > 0.0 {
    Group([
      leaf,
      El(
        "<path d=\"M\{num(lx)} \{num(by + 2.0)} L\{num(lx + w)} \{num(by + 2.0)}\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"\{num(uw)}\"\{o}/>",
        [(lx, by + 2.0 + uw / 2.0)],
      ),
    ])
  } else {
    leaf
  }
}

///|
pub fn Canvas::anchor(_self : Canvas, shape : Shape, side : Side) -> Point {
  side_point(shape, side)
}

///|
/// Estimated text metrics. Width uses the same deterministic CJK/ASCII
/// estimate as the canvas bounds; ascent and descent use the SVG font-size
/// heuristics already used for text coverage.
pub(all) struct TextMetrics {
  width : Double
  ascent : Double
  descent : Double
  height : Double
}

///|
pub fn text_metrics(s : String, size~ : Double) -> TextMetrics {
  let ascent = size
  let descent = size * 0.2
  { width: text_width(s, size~), ascent, descent, height: ascent + descent, }
}

///|
/// Metrics for a `\n`-separated text block. Width is the widest line;
/// height uses the same 1.2em line box as single-line text coverage.
pub fn text_block_metrics(s : String, size~ : Double) -> TextMetrics {
  let lines = s.split("\n").to_array()
  let ascent = size
  let descent = size * 0.2
  let width = lines.fold(init=0.0, fn(w, line) {
    w.max(text_width(line.to_owned(), size~))
  })
  { width, ascent, descent, height: lines.length().to_double() * size * 1.2, }
}

///|
/// Place a possibly multi-line label beside a connector polyline. `t` is
/// normalized arc length; `offset` is clearance between the connector
/// and the nearest edge of the label's estimated box, measured
/// perpendicular to the local segment. The block is vertically centered
/// using baseline-aware ascent and descent rather than treating the
/// first baseline as the box top.
pub fn Canvas::label_edge(
  self : Canvas,
  pts : Array[Point],
  t~ : Double,
  s : String,
  offset~ : Double = 10.0,
  size~ : Double = 12.0,
  opacity~ : Double? = None,
  color~ : String = "currentColor",
) -> Unit {
  let p = self.point_along(pts, t)
  let lens = []
  let mut total = 0.0
  for i = 0; i < pts.length() - 1; i = i + 1 {
    let l = @math.hypot(pts[i + 1].0 - pts[i].0, pts[i + 1].1 - pts[i].1)
    lens.push(l)
    total += l
  }
  let mut want = total * t
  let mut seg = 0
  for i = 0; i < lens.length(); i = i + 1 {
    if want <= lens[i] || i == lens.length() - 1 {
      seg = i
      break
    }
    want -= lens[i]
  }
  let (dx, dy) = if pts.length() < 2 {
    (1.0, 0.0)
  } else {
    let dx0 = pts[seg + 1].0 - pts[seg].0
    let dy0 = pts[seg + 1].1 - pts[seg].1
    let len0 = @math.hypot(dx0, dy0)
    let len = if len0 == 0.0 { 1.0 } else { len0 }
    (dx0 / len, dy0 / len)
  }
  let nx = -dy
  let ny = dx
  let m = text_block_metrics(s, size~)
  let normal_half = nx.abs() * m.width / 2.0 + ny.abs() * m.height / 2.0
  let clearance = offset + normal_half
  let cx = p.0 + nx * clearance
  let top_center = p.1 + ny * clearance - m.height / 2.0
  let lines = s.split("\n").to_array()
  for i = 0; i < lines.length(); i = i + 1 {
    self.text(
      cx,
      top_center + i.to_double() * size * 1.2 + m.ascent,
      lines[i].to_owned(),
      anchor=Middle,
      size~,
      opacity~,
      color~,
    )
  }
}

///|
/// Place a single-line label outside a shape with a real gap measured
/// from the glyph bounding box. In particular, a south label's baseline
/// is moved down by its ascent instead of letting the glyph top overlap
/// the shape.
pub fn Canvas::label_side(
  self : Canvas,
  shape : Shape,
  side : Side,
  s : String,
  gap~ : Double = 6.0,
  size~ : Double = 12.0,
  opacity~ : Double? = None,
  color~ : String = "currentColor",
) -> Unit {
  let m = text_metrics(s, size~)
  let cx = shape.x + shape.w / 2.0
  let cy = shape.y + shape.h / 2.0
  match side {
    N =>
      self.text(
        cx,
        shape.y - gap - m.descent,
        s,
        anchor=Middle,
        size~,
        opacity~,
        color~,
      )
    S =>
      self.text(
        cx,
        shape.y + shape.h + gap + m.ascent,
        s,
        anchor=Middle,
        size~,
        opacity~,
        color~,
      )
    W =>
      self.text(
        shape.x - gap,
        cy + (m.ascent - m.descent) / 2.0,
        s,
        anchor=End,
        size~,
        opacity~,
        color~,
      )
    E =>
      self.text(
        shape.x + shape.w + gap,
        cy + (m.ascent - m.descent) / 2.0,
        s,
        anchor=Start,
        size~,
        opacity~,
        color~,
      )
  }
}

///|
pub fn Canvas::center(_self : Canvas, shape : Shape) -> Point {
  (shape.x + shape.w / 2.0, shape.y + shape.h / 2.0)
}

/// Placement helpers: coordinates for a shape next to another.

///|
pub fn Canvas::right_of(_self : Canvas, shape : Shape, gap : Double) -> Double {
  shape.x + shape.w + gap
}

///|
pub fn Canvas::left_of(
  _self : Canvas,
  shape : Shape,
  gap : Double,
  w : Double,
) -> Double {
  shape.x - gap - w
}

///|
pub fn Canvas::below(_self : Canvas, shape : Shape, gap : Double) -> Double {
  shape.y + shape.h + gap
}

///|
pub fn Canvas::above(
  _self : Canvas,
  shape : Shape,
  gap : Double,
  h : Double,
) -> Double {
  shape.y - gap - h
}

///|
pub fn Canvas::arrow(
  self : Canvas,
  from : Point,
  to : Point,
  via~ : Array[Point] = [],
  head~ : Double = 9,
  ends~ : Ends = Single(End),
  gap~ : Double = 3,
  gap_start~ : Double? = None,
  gap_end~ : Double? = None,
  dash~ : String? = None,
  opacity~ : Double? = None,
  width~ : Double = 1.5,
  color~ : String = "currentColor",
  head_kind~ : ArrowHead = Open,
) -> Unit {
  match ends {
    Pair(split) => {
      let dx = to.0 - from.0
      let dy = to.1 - from.1
      let dlen = @math.hypot(dx, dy)
      let len = if dlen == 0 { 1.0 } else { dlen }
      let nx = -dy / len * (split / 2.0)
      let ny = dx / len * (split / 2.0)
      let shift = fn(p : Point, s : Double) -> Point {
        (p.0 + nx * s, p.1 + ny * s)
      }
      // The forward arrow takes the "above/left of travel" side, like a
      // sequence diagram: request on top, response below.
      self.arrow(
        shift(from, -1.0),
        shift(to, -1.0),
        via=via.map(fn(p) { shift(p, -1.0) }),
        head~,
        ends=Single(End),
        gap~,
        gap_start~,
        gap_end~,
        dash~,
        opacity~,
        width~,
        color~,
        head_kind~,
      )
      self.arrow(
        shift(to, 1.0),
        shift(from, 1.0),
        via=via.rev().map(fn(p) { shift(p, 1.0) }),
        head~,
        ends=Single(End),
        gap~,
        gap_start~,
        gap_end~,
        dash~,
        opacity~,
        width~,
        color~,
        head_kind~,
      )
    }
    Single(heads) => {
      let pts = trim_ends(
        [from] + via + [to],
        gap_start.unwrap_or(gap),
        gap_end.unwrap_or(gap),
      )
      let d = "M" + pts.map(fn(p) { "\{num(p.0)} \{num(p.1)}" }).join(" L")
      // A head is an open V at `tip`, pointing along (ux, uy).
      let head_at = fn(tip : Point, seg : Point) -> (String, Array[Point]) {
        let (qx, qy) = tip
        let dlen = @math.hypot(tip.0 - seg.0, tip.1 - seg.1)
        let len = if dlen == 0 { 1.0 } else { dlen }
        let ux = (tip.0 - seg.0) / len
        let uy = (tip.1 - seg.1) / len
        let bx = qx - head * ux
        let by = qy - head * uy
        let pxn = -uy * head * 0.45
        let pyn = ux * head * 0.45
        let (tail, fill) = if head_kind is Closed {
          (" Z", " fill=\"\{color}\"")
        } else {
          ("", " fill=\"none\"")
        }
        (
          "<path d=\"M\{num(bx + pxn)} \{num(by + pyn)} L\{num(qx)} \{num(qy)} L\{num(bx - pxn)} \{num(by - pyn)}\{tail}\"" +
          "\{fill}\{stroke_attrs(dash~, opacity~, width~, color~)}/>",
          [(bx + pxn, by + pyn), (bx - pxn, by - pyn)],
        )
      }
      let heads_out = match heads {
        NoHead => ("", [])
        _ => {
          let end = if heads is (End | Both) {
            head_at(pts[pts.length() - 1], pts[pts.length() - 2])
          } else {
            ("", [])
          }
          let start = if heads is (Start | Both) {
            head_at(pts[0], pts[1])
          } else {
            ("", [])
          }
          (end.0 + start.0, end.1 + start.1)
        }
      }
      self.push(
        El(
          "<path d=\"\{d}\" fill=\"none\"\{stroke_attrs(dash~, opacity~, width~, color~)}/>" +
          heads_out.0,
          pts + heads_out.1,
        ),
      )
    }
  }
}

///|
pub fn Canvas::midpoint(_self : Canvas, from : Point, to : Point) -> Point {
  ((from.0 + to.0) / 2.0, (from.1 + to.1) / 2.0)
}

///|
/// Point on a shape edge. `t` moves along the edge from left-to-right or
/// top-to-bottom; `0.5` is the side's port centre. Ports are defined on
/// the shape's bounding box, so circular and elliptical outlines use the
/// box edge rather than their curved outline.
pub fn Canvas::port(
  _self : Canvas,
  shape : Shape,
  side : Side,
  t~ : Double = 0.5,
) -> Point {
  match side {
    N => (shape.x + shape.w * t, shape.y)
    S => (shape.x + shape.w * t, shape.y + shape.h)
    W => (shape.x, shape.y + shape.h * t)
    E => (shape.x + shape.w, shape.y + shape.h * t)
  }
}

///|
fn elbow_via(from : Point, to : Point, style : Elbow) -> Array[Point] {
  let candidate = match style {
    Direct => None
    HV => Some((to.0, from.1))
    VH => Some((from.0, to.1))
  }
  match candidate {
    Some(p) => {
      let at_from = (p.0 - from.0).abs() < 0.0001 &&
        (p.1 - from.1).abs() < 0.0001
      let at_to = (p.0 - to.0).abs() < 0.0001 && (p.1 - to.1).abs() < 0.0001
      if at_from || at_to {
        []
      } else {
        [p]
      }
    }
    None => []
  }
}

///|
/// Arrow with an optional orthogonal elbow. `via` can still be supplied
/// for explicit extra bends after the automatic corner.
pub fn Canvas::elbow_arrow(
  self : Canvas,
  from : Point,
  to : Point,
  style~ : Elbow = HV,
  via~ : Array[Point] = [],
  head~ : Double = 9,
  ends~ : Ends = Single(End),
  gap~ : Double = 3,
  dash~ : String? = None,
  opacity~ : Double? = None,
  width~ : Double = 1.5,
  color~ : String = "currentColor",
  head_kind~ : ArrowHead = Closed,
) -> Unit {
  self.arrow(
    from,
    to,
    via=elbow_via(from, to, style) + via,
    head~,
    ends~,
    gap~,
    dash~,
    opacity~,
    width~,
    color~,
    head_kind~,
  )
}

///|
/// Connect two shape ports. The first side decides whether the connector
/// leaves horizontally (`HV`) or vertically (`VH`); the end side picks
/// the arrival port. When `label` is present it is centred at the elbow.
pub fn Canvas::connect(
  self : Canvas,
  from_shape : Shape,
  from_side : Side,
  to_shape : Shape,
  to_side : Side,
  label~ : String? = None,
  t_from~ : Double = 0.5,
  t_to~ : Double = 0.5,
  head~ : Double = 9,
  gap~ : Double = 3,
  dash~ : String? = None,
  opacity~ : Double? = None,
  width~ : Double = 1.5,
  color~ : String = "currentColor",
  label_offset~ : Double = 10.0,
) -> Unit {
  let from = self.port(from_shape, from_side, t=t_from)
  let to = self.port(to_shape, to_side, t=t_to)
  let style = match from_side {
    E | W => HV
    N | S => VH
  }
  let bends = elbow_via(from, to, style)
  self.elbow_arrow(
    from,
    to,
    style~,
    head~,
    gap~,
    dash~,
    opacity~,
    width~,
    color~,
  )
  match label {
    Some(s) =>
      self.label_edge(
        [from] + bends + [to],
        t=0.5,
        s,
        offset=label_offset,
        size=12.0,
      )
    None => ()
  }
}

///|
/// Point at normalized length `t` along a connector polyline. Useful as a
/// stable label anchor when edges gain or lose bend points.
pub fn Canvas::point_along(
  _self : Canvas,
  pts : Array[Point],
  t : Double,
) -> Point {
  if pts.length() == 0 {
    abort("point_along needs at least one point")
  }
  if pts.length() == 1 {
    return pts[0]
  }
  let lens = []
  let mut total = 0.0
  for i = 0; i < pts.length() - 1; i = i + 1 {
    let l = @math.hypot(pts[i + 1].0 - pts[i].0, pts[i + 1].1 - pts[i].1)
    lens.push(l)
    total += l
  }
  let mut want = total * t
  for i = 0; i < lens.length(); i = i + 1 {
    if want <= lens[i] || i == lens.length() - 1 {
      let r = if lens[i] == 0.0 { 0.0 } else { want / lens[i] }
      return (
        pts[i].0 + (pts[i + 1].0 - pts[i].0) * r,
        pts[i].1 + (pts[i + 1].1 - pts[i].1) * r,
      )
    }
    want -= lens[i]
  }
  pts[pts.length() - 1]
}

///|
pub(all) struct Hbar {
  label : String
  value : Double
}

/// Horizontal bars for tiny benchmark-style numbers. Bar lengths come
/// from the values, so a wrong length is impossible by construction.

///|
pub fn Canvas::hbars(
  self : Canvas,
  items : Array[Hbar],
  x~ : Double = 0,
  y~ : Double = 0,
  bar_h~ : Double = 20,
  row_gap~ : Double = 12,
  max_w~ : Double = 280,
  label_w~ : Double? = None,
  size~ : Double = 12,
  value_fmt~ : (Double) -> String = num,
  fill_opacity~ : Double = 0.45,
  highlight~ : Int32? = None,
  colors~ : Array[String]? = None,
) -> Unit {
  let lw = match label_w {
    Some(v) => v
    None =>
      items.fold(init=0.0, fn(m, it) {
        @cmp.maximum(m, text_width(it.label, size~))
      }) +
      16.0
  }
  let mv = items.fold(init=0.0, fn(m, it) { @cmp.maximum(m, it.value) })
  let scale = max_w / mv
  for i, item in items {
    let by = y + i.to_double() * (bar_h + row_gap)
    let w = item.value * scale
    let label = self.text_node(
      x + lw - 8.0,
      by + bar_h / 2.0,
      item.label,
      anchor=End,
      central=true,
      size~,
    )
    let bar = Shape::{ x: x + lw, y: by, w, h: bar_h, }
    if highlight is Some(h) && h == i {
      self.highlight(bar, pad=4.0)
    }
    let color = match colors {
      Some(cs) if i < cs.length() => cs[i]
      _ => "currentColor"
    }
    let rect = El(
      "<rect x=\"\{num(bar.x)}\" y=\"\{num(by)}\" width=\"\{num(w)}\" height=\"\{num(bar_h)}\"" +
      " fill=\"\{color}\" fill-opacity=\"\{num(fill_opacity)}\" stroke=\"\{color}\" stroke-width=\"1\"/>",
      [(x + lw, by), (x + lw + w, by + bar_h)],
    )
    let value = self.text_node(
      x + lw + w + 6.0,
      by + bar_h / 2.0,
      value_fmt(item.value),
      central=true,
      size=size - 1.0,
      opacity=Some(0.7),
    )
    self.push(Group([label, rect, value]))
  }
}

/// A low-key emphasis zone behind a shape. `Wash` is a translucent
/// currentColor fill (a grey wash in light theme, a light veil in dark
/// theme); `Ring` is a dashed enclosure; both render behind the shape
/// so they never cover its label.

///|
pub fn Canvas::highlight(
  self : Canvas,
  shape : Shape,
  pad~ : Double = 7,
  opacity~ : Double = 0.08,
  mode~ : HighlightMode = Wash,
  rx~ : Double? = None,
) -> Unit {
  let x = shape.x - pad
  let y = shape.y - pad
  let w = shape.w + 2.0 * pad
  let h = shape.h + 2.0 * pad
  let r = rx.unwrap_or(pad + 4.0)
  let el = match mode {
    Ring =>
      "<rect x=\"\{num(x)}\" y=\"\{num(y)}\" width=\"\{num(w)}\" height=\"\{num(h)}\" rx=\"\{num(r)}\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.5\" stroke-dasharray=\"4 3\"/>"
    Wash =>
      "<rect x=\"\{num(x)}\" y=\"\{num(y)}\" width=\"\{num(w)}\" height=\"\{num(h)}\" rx=\"\{num(r)}\" fill=\"currentColor\" fill-opacity=\"\{num(opacity)}\" stroke=\"none\"/>"
  }
  self.backdrop.push(El(el, [(x, y), (x + w, y + h)]))
}

///|
pub fn Canvas::line(
  self : Canvas,
  from : Point,
  to : Point,
  via~ : Array[Point] = [],
  gap~ : Double = 0,
  gap_start~ : Double? = None,
  gap_end~ : Double? = None,
  dash~ : String? = None,
  opacity~ : Double? = None,
  width~ : Double = 1.5,
  color~ : String = "currentColor",
  stroke_opacity~ : Double? = None,
) -> Unit {
  let pts = trim_ends(
    [from] + via + [to],
    gap_start.unwrap_or(gap),
    gap_end.unwrap_or(gap),
  )
  let d = "M" + pts.map(fn(p) { "\{num(p.0)} \{num(p.1)}" }).join(" L")
  self.push(
    El(
      "<path d=\"\{d}\" fill=\"none\"\{stroke_attrs(dash~, opacity~, width~, color~, stroke_opacity~)}/>",
      pts,
    ),
  )
}

/// Draw a typed path. Prefer this over `path` for new figures: the
/// builder tracks the points needed for the derived viewBox while it
/// assembles the SVG commands.
///
/// Example:
///
/// ```moonbit
/// let p = @svg.PathBuilder::PathBuilder()
/// p.move_to((0.0, 0.0))
/// p.cubic_to((20.0, -20.0), (40.0, 20.0), (60.0, 0.0))
/// c.draw_path(p, width=2.0)
/// ```
///

///|
pub fn Canvas::draw_path(
  self : Canvas,
  path : PathBuilder,
  dash~ : String? = None,
  opacity~ : Double? = None,
  width~ : Double = 1.5,
  color~ : String = "currentColor",
  fill~ : String = "none",
  fill_opacity~ : Double? = None,
  stroke_opacity~ : Double? = None,
) -> Unit {
  self.path(
    path.d(),
    path.covered(),
    dash~,
    opacity~,
    width~,
    color~,
    fill~,
    fill_opacity~,
    stroke_opacity~,
  )
}

/// raw(el) is an escape hatch for elements the builder does not know
/// (chart.mbt uses it for scatter dots); caller lists the covered points.

///|
pub fn Canvas::raw(
  self : Canvas,
  el : String,
  covered~ : Array[Point] = [],
) -> Unit {
  self.push(El(el, covered))
}

/// path(d) is an escape hatch for curves; caller lists the covered points.

///|
pub fn Canvas::path(
  self : Canvas,
  d : String,
  covered : Array[Point],
  dash~ : String? = None,
  opacity~ : Double? = None,
  width~ : Double = 1.5,
  color~ : String = "currentColor",
  fill~ : String = "none",
  fill_opacity~ : Double? = None,
  stroke_opacity~ : Double? = None,
) -> Unit {
  self.push(
    El(
      "<path d=\"\{d}\"" +
      "\{fill_attrs(fill~, fill_opacity~)}\{stroke_attrs(dash~, opacity~, width~, color~, stroke_opacity~)}/>",
      covered,
    ),
  )
}

///|
pub fn Canvas::render(
  self : Canvas,
  width~ : Double? = None,
  height~ : Double? = None,
  label~ : String? = None,
  viewbox~ : ViewBox? = None,
) -> String {
  let m = self.margin
  let bounds = merge_bounds(
    nodes_bounds(self.backdrop),
    nodes_bounds(self.parts),
  )
  let derived = match bounds {
    Some(b) => {
      let w = b.max_x - b.min_x + 2.0 * m
      let h = b.max_y - b.min_y + 2.0 * m
      ViewBox::{ x: b.min_x - m, y: b.min_y - m, w, h, }
    }
    None => ViewBox::{ x: 0.0, y: 0.0, w: 0.0, h: 0.0, }
  }
  let frame = viewbox.unwrap_or(derived)
  let vb = "\{num(frame.x)} \{num(frame.y)} \{num(frame.w)} \{num(frame.h)}"
  let w = frame.w
  let h = frame.h
  let wv = match width {
    Some(v) => num(v)
    None => w.round().to_int64().to_string()
  }
  let hv = match height {
    Some(v) => num(v)
    None => h.round().to_int64().to_string()
  }
  let size = " width=\"\{wv}\" height=\"\{hv}\""
  let aria = match label {
    Some(l) => " role=\"img\" aria-label=\"\{esc(l)}\""
    None => ""
  }
  "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"\{vb}\"\{size}\{aria}>\n" +
  emit_nodes(self.backdrop) +
  (if self.backdrop.length() > 0 { "\n" } else { "" }) +
  emit_nodes(self.parts) +
  "\n</svg>\n"
}
