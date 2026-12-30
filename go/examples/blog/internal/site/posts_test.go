package site

import (
	"strings"
	"testing"
	"testing/fstest"
	"time"
)

func file(s string) *fstest.MapFile { return &fstest.MapFile{Data: []byte(s)} }

func TestLoadPosts(t *testing.T) {
	fsys := fstest.MapFS{
		"2026-10-01-old.md":      file("# Old\nbody"),
		"2026-10-14-hello.md":    file("intro\n# Hello\n## Sub\n# Second"),
		"2026-10-14-another.md":  file("# Another"),
		"README.txt":             file("ignored: not *.md"),
		"drafts/2026-10-15-x.md": file("ignored: not at the top level"),
	}
	posts, err := LoadPosts(fsys)
	if err != nil {
		t.Fatal(err)
	}
	var got []string
	for _, p := range posts {
		got = append(got, p.Date.Format(time.DateOnly)+" "+p.Slug+" "+p.Title)
	}
	want := []string{
		"2026-10-14 another Another",
		"2026-10-14 hello Hello",
		"2026-10-01 old Old",
	}
	if strings.Join(got, "\n") != strings.Join(want, "\n") {
		t.Errorf("got\n%s\nwant\n%s", strings.Join(got, "\n"), strings.Join(want, "\n"))
	}
}

// The .order file lists entry names in addition order, newest first;
// same-day posts follow it instead of slug order, and an entry it does
// not name counts as the newest of its day.
func TestLoadPostsOrderFile(t *testing.T) {
	fsys := fstest.MapFS{
		".order":                         file("2026-10-14-hello.md\n2026-10-14-another.md\n"),
		"2026-10-01-old.md":              file("# Old\nbody"),
		"2026-10-14-hello.md":            file("# Hello"),
		"2026-10-14-another.md":          file("# Another"),
		"2026-10-14-extra.md":            file("# Extra"),
		"2026-10-14-bundle.md/README.md": file("# Bundle"),
	}
	posts, err := LoadPosts(fsys)
	if err != nil {
		t.Fatal(err)
	}
	var got []string
	for _, p := range posts {
		got = append(got, p.Date.Format(time.DateOnly)+" "+p.Slug+" "+p.Title)
	}
	want := []string{
		"2026-10-14 bundle Bundle",
		"2026-10-14 extra Extra",
		"2026-10-14 hello Hello",
		"2026-10-14 another Another",
		"2026-10-01 old Old",
	}
	if strings.Join(got, "\n") != strings.Join(want, "\n") {
		t.Errorf("got\n%s\nwant\n%s", strings.Join(got, "\n"), strings.Join(want, "\n"))
	}
}

func TestLoadPostsErrors(t *testing.T) {
	cases := []struct {
		name    string
		fsys    fstest.MapFS
		wantErr string
	}{
		{"no date", fstest.MapFS{"hello.md": file("# x")}, "YYYY-MM-DD-slug.md"},
		{"no slug", fstest.MapFS{"2026-10-14.md": file("# x")}, "YYYY-MM-DD-slug.md"},
		{"uppercase slug", fstest.MapFS{"2026-10-14-Hello.md": file("# x")}, "YYYY-MM-DD-slug.md"},
		{"invalid date", fstest.MapFS{"2026-13-01-x.md": file("# x")}, "month out of range"},
		{"duplicate slug", fstest.MapFS{
			"2026-10-01-same.md": file("# a"),
			"2026-10-14-same.md": file("# b"),
		}, `slug "same" is already used`},
		{"no title", fstest.MapFS{"2026-10-14-x.md": file("## only h2")}, "no title"},
		{"bad front matter", fstest.MapFS{"2026-10-14-x.md": file("---\ntitle: x\n")}, "2026-10-14-x.md: tinyfrontmatter: no closing"},
		{"unknown front matter key", fstest.MapFS{"2026-10-14-x.md": file("---\ntitel: x\n---\n# x")}, `unknown front matter key "titel"`},
		{"unknown audience", fstest.MapFS{"2026-10-14-x.md": file("---\naudience: team\n---\n# x")}, `unknown audience "team"`},
		{"empty audience", fstest.MapFS{"2026-10-14-x.md": file("---\naudience: self,\n---\n# x")}, "audience has an empty value"},
		{"duplicate audience", fstest.MapFS{"2026-10-14-x.md": file("---\naudience: self,self\n---\n# x")}, `duplicate audience "self"`},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			_, err := LoadPosts(c.fsys)
			if err == nil || !strings.Contains(err.Error(), c.wantErr) {
				t.Errorf("got error %v, want it to contain %q", err, c.wantErr)
			}
		})
	}
}

func TestLoadPostsFrontMatter(t *testing.T) {
	cases := []struct {
		name, src   string
		title, desc string
	}{
		{"from body", "intro\n# Heading\nfirst\nline\n\nsecond", "Heading", "intro"},
		{"paragraph inside a section", "# Heading\n## Sub\n- list\n\nnested\nline", "Heading", "nested line"},
		{"no paragraph", "# Heading\n- only a list", "Heading", ""},
		{"front matter wins", "---\ntitle: FM title\ndescription: FM desc\n---\n# Heading\nbody", "FM title", "FM desc"},
		{"front matter title without heading", "---\ntitle: Only FM\n---\nbody", "Only FM", "body"},
		{"empty values fall back", "---\ntitle:\ndescription:\n---\n# Heading\nbody", "Heading", "body"},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			posts, err := LoadPosts(fstest.MapFS{"2026-10-14-x.md": file(c.src)})
			if err != nil {
				t.Fatal(err)
			}
			if p := posts[0]; p.Title != c.title || p.Description != c.desc {
				t.Errorf("got (%q, %q), want (%q, %q)", p.Title, p.Description, c.title, c.desc)
			}
		})
	}
}

func TestLoadPostsAudience(t *testing.T) {
	posts, err := LoadPosts(fstest.MapFS{
		"2026-10-14-x.md": file("---\naudience: self, developers,niche\n---\n# x"),
	})
	if err != nil {
		t.Fatal(err)
	}
	if got := strings.Join(posts[0].Audience, ","); got != "self,developers,niche" {
		t.Errorf("audience %q", got)
	}
}

func TestLengthLabel(t *testing.T) {
	for chars, want := range map[int]string{
		0:     "短い",
		3999:  "短い",
		4000:  "中くらい",
		11999: "中くらい",
		12000: "長い",
	} {
		if got := lengthLabel(chars); got != want {
			t.Errorf("lengthLabel(%d) = %q, want %q", chars, got, want)
		}
	}
}

func TestPostListLabels(t *testing.T) {
	posts, err := LoadPosts(fstest.MapFS{
		"2026-10-14-x.md":   file("---\naudience: developers,niche\nnext: 2026-10-01-old.md\n---\n# x\n\n" + strings.Repeat("x", 5000)),
		"2026-10-01-old.md": file("# old"),
	})
	if err != nil {
		t.Fatal(err)
	}
	var x Post
	for _, p := range posts {
		if p.Slug == "x" {
			x = p
		}
	}
	if got, want := strings.Join(postListLabels(x), ","), "開発者向け,狭め,中くらい,続きもの"; got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}

func TestPostListLabelsBundle(t *testing.T) {
	posts, err := LoadPosts(fstest.MapFS{
		"2026-10-14-x.md/README.md": file("---\naudience: general\n---\n# x\n\nshort"),
		"2026-10-14-x.md/01.md":     file("# chapter"),
		"2026-10-14-x.md/icon.svg":  file("<svg/>"),
	})
	if err != nil {
		t.Fatal(err)
	}
	if got, want := strings.Join(postListLabels(posts[0]), ","), "広め,短い,bundle 3"; got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}

func TestPostProseCharsSkipCodeFences(t *testing.T) {
	posts, err := LoadPosts(fstest.MapFS{
		"2026-10-14-x.md": file("# x\n\nprose\n\n```svg\n<svg>not prose</svg>\n```\n\n```\ncode\n```"),
	})
	if err != nil {
		t.Fatal(err)
	}
	// The heading and paragraph count; both fenced blocks do not.
	if got, want := postProseChars(posts[0]), len("x")+len("prose"); got != want {
		t.Errorf("got %d, want %d", got, want)
	}
}
