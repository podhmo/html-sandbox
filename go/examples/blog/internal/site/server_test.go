package site

import (
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"testing/fstest"

	pe "github.com/podhmo/html-sandbox/go/pkg/picoel"
)

func newTestServer(t *testing.T, fsys fstest.MapFS) *Server {
	t.Helper()
	posts, err := LoadPosts(fsys)
	if err != nil {
		t.Fatal(err)
	}
	docs, err := LoadDocs(testDocs)
	if err != nil {
		t.Fatal(err)
	}
	h, err := NewServer("https://example.com", posts, docs)
	if err != nil {
		t.Fatal(err)
	}
	return h
}

func get(t *testing.T, h http.Handler, path string) (*http.Response, string) {
	t.Helper()
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, path, nil))
	res := rec.Result()
	body, err := io.ReadAll(res.Body)
	if err != nil {
		t.Fatal(err)
	}
	return res, string(body)
}

var testPosts = fstest.MapFS{
	"2026-10-01-old.md":   file("# Old post\nold body"),
	"2026-10-14-hello.md": file("# Hello <script>\n\nfirst\n## Points\n- one\n  - one.1\n- two\n```\nx := <1>\n```"),
}

func TestList(t *testing.T) {
	res, body := get(t, newTestServer(t, testPosts), "/posts/")
	if res.StatusCode != http.StatusOK {
		t.Fatalf("status %d", res.StatusCode)
	}
	if ct := res.Header.Get("Content-Type"); ct != "text/html; charset=utf-8" {
		t.Errorf("Content-Type %q", ct)
	}
	if !strings.HasPrefix(body, "<!doctype html>") {
		t.Errorf("missing doctype: %.40q", body)
	}
	if !strings.Contains(body, `<hgroup><h1>Posts</h1><p>blog by human</p></hgroup>`) {
		t.Error("want the heading with its subtitle")
	}
	hello := strings.Index(body, `<a href="/posts/hello">`)
	old := strings.Index(body, `<a href="/posts/old">`)
	if hello < 0 || old < 0 || hello > old {
		t.Errorf("want links to hello then old, got indexes %d, %d", hello, old)
	}
	if strings.Contains(body, "<script>") {
		t.Error("title must be escaped")
	}
}

func TestPicoOnly(t *testing.T) {
	_, body := get(t, newTestServer(t, testPosts), "/posts/hello")
	pico := strings.Index(body, `<link rel="stylesheet" href="`+pe.StylesheetURL+`">`)
	site := strings.Index(body, `<link rel="stylesheet" href="`+siteCSSPath+`">`)
	if pico < 0 || site < pico {
		t.Errorf("want pico, then site.css; got indexes %d, %d", pico, site)
	}
	if n := strings.Count(body, `rel="stylesheet"`); n != 2 {
		t.Errorf("want only pico and site.css, got %d stylesheets", n)
	}
	if strings.Contains(body, "<style") || strings.Contains(body, " style=") {
		t.Error("want no inline CSS")
	}
	for _, want := range []string{
		`<header class="container">`, `<main class="container">`, `<footer class="container">`,
		`<ul><li><details class="dropdown"><summary role="link">more tools</summary><ul><li><a href="/preview">preview</a></li><li><a href="/listen">listen</a></li><li><a href="/skim">skim</a></li></ul></details></li><li><a href="https://github.com/podhmo/html-sandbox">github</a></li></ul></nav></header>`,
	} {
		if !strings.Contains(body, want) {
			t.Errorf("body does not contain %q", want)
		}
	}
}

func TestPost(t *testing.T) {
	res, body := get(t, newTestServer(t, testPosts), "/posts/hello")
	if res.StatusCode != http.StatusOK {
		t.Fatalf("status %d", res.StatusCode)
	}
	for _, want := range []string{
		`<title>Hello &lt;script&gt; - blog</title>`,
		`<time datetime="2026-10-14">2026-10-14</time>`,
		`<section><h1 id="hello-script">Hello &lt;script&gt;<a class="heading-permalink" href="#hello-script" aria-label="permalink"> #</a></h1><p>first</p><section><h2 id="points">Points<a class="heading-permalink" href="#points" aria-label="permalink"> #</a></h2><ul><li>one<ul><li>one.1</li></ul></li><li>two</li></ul><pre><code>x := &lt;1&gt;</code></pre></section></section>`,
	} {
		if !strings.Contains(body, want) {
			t.Errorf("body does not contain %q", want)
		}
	}
}

func TestPostNumberedList(t *testing.T) {
	// A list is an <ol> when its first item is a "N. " item; a start number
	// other than 1 becomes the start attribute. Nested lists check their
	// own first item.
	h := newTestServer(t, fstest.MapFS{
		"2026-10-14-n.md": file("# T\n1. a\n2. b\n\n3. c\n   1. x\n   - y\n   - z"),
	})
	_, body := get(t, h, "/posts/n")
	for _, want := range []string{
		`<ol><li>a</li><li>b</li></ol>`,
		`<ol start="3"><li>c<ol><li>x</li><li>y</li><li>z</li></ol></li></ol>`,
	} {
		if !strings.Contains(body, want) {
			t.Errorf("body does not contain %q", want)
		}
	}
}

func TestPostPageText(t *testing.T) {
	posts, err := LoadPosts(testPosts)
	if err != nil {
		t.Fatal(err)
	}
	var b strings.Builder
	if err := pe.Render(&b, postPage(pageEnv{BaseURL: "https://example.com"}, newSite(posts, nil), posts[0]), pe.PlainRenderer{}); err != nil {
		t.Fatal(err)
	}
	want := `Hello <script> - blog
slops
posts
docs
more tools
preview
listen
skim
github
2026-10-14
Download .md
Hello <script>
first
Points
one
one.1
two
x := <1>
Rendered with Wasm.
`
	if got := b.String(); got != want {
		t.Errorf("got\n%s\nwant\n%s", got, want)
	}
}

func TestPreview(t *testing.T) {
	res, body := get(t, newTestServer(t, testPosts), "/preview")
	if res.StatusCode != http.StatusOK {
		t.Fatalf("status %d", res.StatusCode)
	}
	for _, want := range []string{
		`<title>Preview - blog</title>`,
		`<div class="preview-view" role="group" aria-label="preview layout"><button type="button" data-view="both" aria-pressed="true">Both</button><button type="button" data-view="edit" aria-pressed="false" class="outline">Edit</button><button type="button" data-view="preview" aria-pressed="false" class="outline">Preview</button></div>`,
		`<textarea id="preview-src"`,
		`<script id="preview-data" type="text/plain"`,
		`data-wasm="/preview.wasm?v=`,
		`data-files="`,
		"posts/2026-10-14-hello.md",
	} {
		if !strings.Contains(body, want) {
			t.Errorf("body does not contain %q", want)
		}
	}
}

func TestListen(t *testing.T) {
	res, body := get(t, newTestServer(t, testPosts), "/listen")
	if res.StatusCode != http.StatusOK {
		t.Fatalf("status %d", res.StatusCode)
	}
	for _, want := range []string{
		`<title>Listen - blog</title>`,
		`<input type="search" id="listen-pick" autocomplete="off"`,
		`<ul id="listen-files"><li><a href="/posts/hello" data-source="posts/2026-10-14-hello.md">posts/2026-10-14-hello.md</a> <small>Hello &lt;script&gt;</small></li>`,
		`<div class="grid"><button type="button" id="listen-play">Play</button><button type="button" id="listen-pause" class="outline">Pause</button>`,
		`<select id="listen-voice"></select>`,
		`<input type="range" id="listen-rate" min="0.5" max="3" step="0.1" value="1">`,
		`<textarea id="listen-src"`,
		`<textarea id="listen-rules"`,
		`data-wasm="/preview.wasm?v=`,
		`<script src="` + listenJSPath + `"`,
	} {
		if !strings.Contains(body, want) {
			t.Errorf("body does not contain %q", want)
		}
	}
	res, body = get(t, newTestServer(t, testPosts), listenJSPath)
	if res.StatusCode != http.StatusOK || body != string(listenJS) {
		t.Errorf("status %d, body %.40q", res.StatusCode, body)
	}
	if ct := res.Header.Get("Content-Type"); ct != "text/javascript; charset=utf-8" {
		t.Errorf("Content-Type %q", ct)
	}
}

func TestSkim(t *testing.T) {
	res, body := get(t, newTestServer(t, testPosts), "/skim")
	if res.StatusCode != http.StatusOK {
		t.Fatalf("status %d", res.StatusCode)
	}
	for _, want := range []string{
		`<title>Skim - blog</title>`,
		`<input type="search" id="skim-pick" autocomplete="off"`,
		`<ul id="skim-files"><li><a href="/posts/hello" data-source="posts/2026-10-14-hello.md">posts/2026-10-14-hello.md</a> <small>Hello &lt;script&gt;</small></li>`,
		`<textarea id="skim-src"`,
		`<label>Speed <output id="skim-cpm-out">600</output>/min<input type="range" id="skim-cpm" data-setting="cpm" min="300" max="3000" step="50" value="600"></label>`,
		`<label>Pace<select id="skim-pace"><option value="steady" selected="">Steady</option><option value="balanced">Balanced</option><option value="length">By length</option></select></label>`,
		`<input type="checkbox" role="switch" id="skim-around" data-setting="around" checked="">`,
		`<div id="skim-prev" aria-hidden="true"></div><div id="skim-word"></div><div id="skim-next" aria-hidden="true"></div>`,
		`<input type="range" id="skim-speed" data-setting="cpm"`,
		`<input type="checkbox" role="switch" id="skim-around-stage" data-setting="around" checked="">`,
		`<button type="button" id="skim-start">Start</button>`,
		`<section id="skim-stage" hidden="" aria-label="skim">`,
		`<div class="skim-progress" aria-hidden="true"><div id="skim-progress"></div></div>`,
		`<button type="button" id="skim-toggle">Pause</button>`,
		`data-wasm="/preview.wasm?v=`,
		`<script src="` + skimJSPath + `"`,
	} {
		if !strings.Contains(body, want) {
			t.Errorf("body does not contain %q", want)
		}
	}
	res, body = get(t, newTestServer(t, testPosts), skimJSPath)
	if res.StatusCode != http.StatusOK || body != string(skimJS) {
		t.Errorf("status %d, body %.40q", res.StatusCode, body)
	}
	if ct := res.Header.Get("Content-Type"); ct != "text/javascript; charset=utf-8" {
		t.Errorf("Content-Type %q", ct)
	}
}

func TestSiteCSS(t *testing.T) {
	if !strings.HasPrefix(siteCSSPath, "/site.css?v=") {
		t.Fatalf("siteCSSPath %q", siteCSSPath)
	}
	res, body := get(t, newTestServer(t, testPosts), siteCSSPath)
	if res.StatusCode != http.StatusOK || body != string(siteCSS) {
		t.Errorf("status %d, body %.40q", res.StatusCode, body)
	}
	if ct := res.Header.Get("Content-Type"); ct != "text/css; charset=utf-8" {
		t.Errorf("Content-Type %q", ct)
	}
	if !strings.Contains(body, "scroll-margin-top") {
		t.Errorf("site.css does not keep fragment targets below the sticky header")
	}
}

func TestPostMarkdown(t *testing.T) {
	h := newTestServer(t, testPosts)
	res, body := get(t, h, "/posts/hello.md")
	if res.StatusCode != http.StatusOK {
		t.Fatalf("status %d", res.StatusCode)
	}
	if want := string(testPosts["2026-10-14-hello.md"].Data); body != want {
		t.Errorf("got %q, want %q", body, want)
	}
	for k, want := range map[string]string{
		"Content-Type":           "text/markdown; charset=utf-8",
		"X-Content-Type-Options": "nosniff",
	} {
		if got := res.Header.Get(k); got != want {
			t.Errorf("%s %q, want %q", k, got, want)
		}
	}

	_, body = get(t, h, "/posts/hello")
	if want := `<header><nav><ul><li><time datetime="2026-10-14">2026-10-14</time></li></ul><ul><li><small><a href="/posts/hello.md" download="2026-10-14-hello.md" class="secondary">Download .md</a></small></li></ul></nav></header><article>`; !strings.Contains(body, want) {
		t.Errorf("body does not contain %q", want)
	}
}

func TestNotFoundPages(t *testing.T) {
	h := newTestServer(t, testPosts)
	cases := []struct{ path, message string }{
		{"/posts/nope", "Post not found."},
		{"/nope", "Page not found."},
		{"/posts/hello/extra", "Page not found."},
		{"/posts/nope.md", "Post not found."},
		{"/posts/hello/extra.md", "Page not found."},
	}
	for _, c := range cases {
		t.Run(c.path, func(t *testing.T) {
			res, body := get(t, h, c.path)
			if res.StatusCode != http.StatusNotFound {
				t.Errorf("status %d", res.StatusCode)
			}
			if ct := res.Header.Get("Content-Type"); ct != "text/html; charset=utf-8" {
				t.Errorf("Content-Type %q", ct)
			}
			for _, want := range []string{"<h1>404 Not Found</h1>", c.message, `<a href="/">Back to all posts</a>`} {
				if !strings.Contains(body, want) {
					t.Errorf("body does not contain %q", want)
				}
			}
		})
	}
}

func TestPanicBecomes500Page(t *testing.T) {
	s, err := NewServer("https://example.com", nil, nil)
	if err != nil {
		t.Fatal(err)
	}
	h := s.recoverer(http.HandlerFunc(func(http.ResponseWriter, *http.Request) {
		panic("secret: /etc/internal/path")
	}))
	res, body := get(t, h, "/")
	if res.StatusCode != http.StatusInternalServerError {
		t.Errorf("status %d", res.StatusCode)
	}
	if !strings.Contains(body, "<h1>500 Internal Server Error</h1>") || !strings.Contains(body, "Something went wrong.") {
		t.Errorf("not an error page: %s", body)
	}
	if strings.Contains(body, "secret") {
		t.Error("error page leaks the panic value")
	}
}

func TestFavicon(t *testing.T) {
	res, body := get(t, newTestServer(t, testPosts), "/favicon.svg")
	if res.StatusCode != http.StatusOK {
		t.Fatalf("status %d", res.StatusCode)
	}
	for k, want := range map[string]string{
		"Content-Type":  "image/svg+xml",
		"Cache-Control": "public, max-age=86400",
	} {
		if got := res.Header.Get(k); got != want {
			t.Errorf("%s: got %q, want %q", k, got, want)
		}
	}
	if !strings.HasPrefix(body, "<svg") {
		t.Errorf("not an SVG: %.20q", body)
	}
}

func TestPostPageHeading(t *testing.T) {
	h := newTestServer(t, fstest.MapFS{
		"2026-10-14-fm.md":   file("---\ntitle: From <FM>\ndescription: Short & sweet\n---\nbody"),
		"2026-10-14-both.md": file("---\ntitle: FM title\n---\n# Body heading\nbody"),
	})
	_, body := get(t, h, "/posts/fm")
	for _, want := range []string{
		`<title>From &lt;FM&gt; - blog</title>`,
		`<meta name="description" content="Short &amp; sweet">`,
		`<h1 id="from-fm">From &lt;FM&gt;<a class="heading-permalink" href="#from-fm" aria-label="permalink"> #</a></h1><p>body</p>`,
	} {
		if !strings.Contains(body, want) {
			t.Errorf("fm: body does not contain %q", want)
		}
	}
	_, body = get(t, h, "/posts/both")
	if !strings.Contains(body, "<title>FM title - blog</title>") {
		t.Error("both: title should come from front matter")
	}
	if strings.Count(body, "<h1") != 1 || !strings.Contains(body, `<h1 id="body-heading">Body heading`) {
		t.Error("both: want exactly the body heading as <h1>")
	}
}

func TestOGP(t *testing.T) {
	h := newTestServer(t, fstest.MapFS{
		"2026-10-14-hello.md": file("---\ndescription: Say \"hi\" & more\n---\n# Hello\nbody"),
	})
	cases := []struct {
		path string
		want []string
	}{
		{"/", []string{
			`<title>blog</title>`,
			`<meta property="og:title" content="blog">`,
			`<meta property="og:type" content="website">`,
			`<meta property="og:url" content="https://example.com/">`,
			`<meta property="og:description" content="Notes rendered with Wasm.">`,
			`<meta property="og:site_name" content="blog">`,
		}},
		{"/posts/hello", []string{
			`<meta property="og:title" content="Hello">`,
			`<meta property="og:type" content="article">`,
			`<meta property="og:url" content="https://example.com/posts/hello">`,
			`<meta property="og:description" content="Say &#34;hi&#34; &amp; more">`,
		}},
	}
	for _, c := range cases {
		t.Run(c.path, func(t *testing.T) {
			_, body := get(t, h, c.path)
			for _, want := range c.want {
				if !strings.Contains(body, want) {
					t.Errorf("body does not contain %q", want)
				}
			}
		})
	}
	t.Run("error pages have no OGP", func(t *testing.T) {
		_, body := get(t, h, "/nope")
		if strings.Contains(body, "og:") {
			t.Error("404 page should not have OGP tags")
		}
	})
}

func TestBaseURL(t *testing.T) {
	cases := []struct {
		in, wantURL string // wantURL empty means an error
	}{
		{"https://example.com", "https://example.com/posts/x"},
		{"https://example.com/", "https://example.com/posts/x"},
		{"https://example.com/blog/", ""},
		{"http://localhost:8080", "http://localhost:8080/posts/x"},
		{"example.com", ""},
		{"ftp://example.com", ""},
		{"https://example.com/?q=1", ""},
		{"", ""},
	}
	posts, err := LoadPosts(fstest.MapFS{"2026-10-14-x.md": file("# x")})
	if err != nil {
		t.Fatal(err)
	}
	for _, c := range cases {
		t.Run(c.in, func(t *testing.T) {
			h, err := NewServer(c.in, posts, nil)
			if c.wantURL == "" {
				if err == nil {
					t.Error("want error")
				}
				return
			}
			if err != nil {
				t.Fatal(err)
			}
			_, body := get(t, h, "/posts/x")
			if want := `<meta property="og:url" content="` + c.wantURL + `">`; !strings.Contains(body, want) {
				t.Errorf("body does not contain %q", want)
			}
		})
	}
}

func TestRedirects(t *testing.T) {
	h := newTestServer(t, testPosts)
	cases := []struct{ path, location string }{
		{"/docs", "/docs/"},
		{"/docs?x=1", "/docs/?x=1"},
		{"//posts/hello", "/posts/hello"},
		{"/posts/../docs/", "/docs/"},
		{"/docs/ja/../TODO", "/docs/TODO"},
	}
	for _, c := range cases {
		t.Run(c.path, func(t *testing.T) {
			rec := httptest.NewRecorder()
			h.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, c.path, nil))
			if rec.Code != http.StatusTemporaryRedirect {
				t.Errorf("status %d", rec.Code)
			}
			if got := rec.Header().Get("Location"); got != c.location {
				t.Errorf("Location %q, want %q", got, c.location)
			}
		})
	}
}

func TestFootnotes(t *testing.T) {
	h := newTestServer(t, fstest.MapFS{
		"2026-10-14-fn.md":          file("# T\ntext[^a] and again[^a] and[^none]\n\n[^a]: the note"),
		"2026-10-15-b.md/README.md": file("# B\nface[^1]\n\n[^1]: face note"),
		"2026-10-15-b.md/x.md":      file("member[^1]\n\n[^1]: member note"),
	})
	_, body := get(t, h, "/posts/fn")
	for _, want := range []string{
		`<p>text<sup class="footnote-ref"><a href="#fn:1" id="fn:ref:1">1</a></sup> and again<sup class="footnote-ref"><a href="#fn:1" id="fn:ref:1:2">1</a></sup> and[^none]</p>`,
		`<section class="footnotes"><hr><ol><li id="fn:1"><p>the note <a href="#fn:ref:1" class="footnote-backref" aria-label="Back to reference 1">↩︎</a></p></li></ol></section>`,
	} {
		if !strings.Contains(body, want) {
			t.Errorf("body does not contain %q", want)
		}
	}
	// The same [^1] in the face and a member is a different note in each:
	// they number apart and anchor under their own prefix.
	_, body = get(t, h, "/posts/b")
	for _, want := range []string{
		`<p>face<sup class="footnote-ref"><a href="#fn:1" id="fn:ref:1">1</a></sup></p>`,
		`<li id="fn:1"><p>face note <a href="#fn:ref:1" class="footnote-backref" aria-label="Back to reference 1">↩︎</a></p></li>`,
		`<p>member<sup class="footnote-ref"><a href="#fn-1:1" id="fn-1:ref:1">1</a></sup></p>`,
		`<li id="fn-1:1"><p>member note <a href="#fn-1:ref:1" class="footnote-backref" aria-label="Back to reference 1">↩︎</a></p></li>`,
	} {
		if !strings.Contains(body, want) {
			t.Errorf("bundle: body does not contain %q", want)
		}
	}
}

func TestFootnotesNested(t *testing.T) {
	h := newTestServer(t, fstest.MapFS{
		// [^b] is referenced only from inside [^a]'s body: it is numbered
		// while the footnote section renders, after the refs in the text.
		"2026-10-14-fn.md": file("# T\na[^a] b[^B] c[^no] d[^list]\n\n[^a]: outer[^b]\n\n[^b]: inner\n\n[^idle]: never used\n\n[^list]: a note\n    - not a paragraph"),
	})
	_, body := get(t, h, "/posts/fn")
	for _, want := range []string{
		`b[^B]`, // labels are case-sensitive: [^b] is defined, [^B] is not
		`<li id="fn:1"><p>outer<sup class="footnote-ref"><a href="#fn:3" id="fn:ref:3">3</a></sup> <a href="#fn:ref:1" class="footnote-backref" aria-label="Back to reference 1">↩︎</a></p></li>`,
		// a note ending in a non-paragraph block gets the backref in its own p
		`<li id="fn:2"><p>a note</p><ul><li>not a paragraph</li></ul><p><a href="#fn:ref:2" class="footnote-backref" aria-label="Back to reference 2">↩︎</a></p></li>`,
		`<li id="fn:3"><p>inner <a href="#fn:ref:3" class="footnote-backref" aria-label="Back to reference 3">↩︎</a></p></li>`,
	} {
		if !strings.Contains(body, want) {
			t.Errorf("body does not contain %q", want)
		}
	}
	// [^idle] is defined but never referenced, and [^no] is referenced but
	// never defined: neither reaches the section.
	for _, unwanted := range []string{`never used`, `id="fn:4"`} {
		if strings.Contains(body, unwanted) {
			t.Errorf("body contains %q", unwanted)
		}
	}
}

func TestSVGCodeBlock(t *testing.T) {
	h := newTestServer(t, fstest.MapFS{
		"2026-10-14-fig.md": file("# Fig\n```svg\n<svg><rect/></svg>\n```\n```xml\n<svg/>\n```"),
	})
	_, body := get(t, h, "/posts/fig")
	if !strings.Contains(body, "<svg><rect/></svg>") {
		t.Error("a ```svg block must render as markup, not a pre block")
	}
	if !strings.Contains(body, "<pre><code>&lt;svg/&gt;</code></pre>") {
		t.Error("a non-svg block must stay an escaped pre block")
	}
}

func TestTablesAndDeepHeadings(t *testing.T) {
	h := newTestServer(t, fstest.MapFS{
		"2026-10-14-hello.md": file("# Hello\n#### Four\n##### Five\n| a | `b` |\n| --- | --- |\n| [x](#x) | <i> |"),
	})
	_, body := get(t, h, "/posts/hello")
	want := `<section><h4 id="four">Four<a class="heading-permalink" href="#four" aria-label="permalink"> #</a></h4><section><h5 id="five">Five<a class="heading-permalink" href="#five" aria-label="permalink"> #</a></h5>` +
		`<div class="overflow-auto"><table><thead><tr><th>a</th><th><code>b</code></th></tr></thead>` +
		`<tbody><tr><td><a href="#x">x</a></td><td>&lt;i&gt;</td></tr></tbody></table></div></section></section>`
	if !strings.Contains(body, want) {
		t.Errorf("body does not contain %q", want)
	}
}

func TestMarkdownInTitles(t *testing.T) {
	h := newTestServer(t, fstest.MapFS{
		"2026-10-14-t.md":  file("# Put `x` on [Workers](https://example.com/)\nUse `go` and [docs](https://example.com/docs)."),
		"2026-10-13-fm.md": file("---\ntitle: Run `go test`\n---\nbody"),
	})
	_, body := get(t, h, "/posts/")
	for _, want := range []string{
		`<a href="/posts/t">Put <code>x</code> on Workers</a>`,
		`<a href="/posts/fm">Run <code>go test</code></a>`,
	} {
		if !strings.Contains(body, want) {
			t.Errorf("list: body does not contain %q", want)
		}
	}
	_, body = get(t, h, "/posts/t")
	for _, want := range []string{
		`<title>Put x on Workers - blog</title>`,
		`<meta property="og:title" content="Put x on Workers">`,
		`<meta name="description" content="Use go and docs.">`,
	} {
		if !strings.Contains(body, want) {
			t.Errorf("post: body does not contain %q", want)
		}
	}
	_, body = get(t, h, "/posts/fm")
	for _, want := range []string{
		`<title>Run go test - blog</title>`,
		`<h1 id="run-go-test">Run <code>go test</code><a class="heading-permalink" href="#run-go-test" aria-label="permalink"> #</a></h1>`,
	} {
		if !strings.Contains(body, want) {
			t.Errorf("fm: body does not contain %q", want)
		}
	}
}
