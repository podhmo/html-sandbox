package site

import (
	"fmt"
	"slices"
	"strings"
	"unicode"

	"github.com/podhmo/html-sandbox/go/pkg/tinymarkdown"
)

// audienceValues are the positive markers a post may carry in its front
// matter. They are not a partition: a post may carry several of them, and
// no marker means only that none was claimed.
var audienceValues = []string{"self", "developers", "niche", "general"}

var audienceLabels = map[string]string{
	"self":       "自分用",
	"developers": "開発者向け",
	"niche":      "狭め",
	"general":    "広め",
}

// parseAudience reads the comma-separated audience front matter value,
// keeping the order the author wrote.
func parseAudience(name, value string) ([]string, error) {
	if value == "" {
		return nil, nil
	}
	var out []string
	seen := map[string]bool{}
	for _, part := range strings.Split(value, ",") {
		v := strings.Trim(part, " \t")
		if v == "" {
			return nil, fmt.Errorf("%s: audience has an empty value", name)
		}
		if !slices.Contains(audienceValues, v) {
			return nil, fmt.Errorf("%s: unknown audience %q (want one of %v)", name, v, audienceValues)
		}
		if seen[v] {
			return nil, fmt.Errorf("%s: duplicate audience %q", name, v)
		}
		seen[v] = true
		out = append(out, v)
	}
	return out, nil
}

// postListLabels are the small metadata labels of a slops list card: the
// author-chosen audience first, then the computed size, bundle shape, and
// whether curated navigation connects it to a series.
func postListLabels(p Post) []string {
	labels := make([]string, 0, len(p.Audience)+3)
	for _, a := range p.Audience {
		label, ok := audienceLabels[a]
		if !ok {
			label = a
		}
		labels = append(labels, label)
	}
	labels = append(labels, lengthLabel(postProseChars(p)))
	if len(p.Members) > 0 {
		labels = append(labels, fmt.Sprintf("bundle %d", len(p.Members)))
	}
	if p.prevRaw != "" || p.nextRaw != "" {
		labels = append(labels, "続きもの")
	}
	return labels
}

// lengthLabel is the rough amount of prose, not a reading time. The
// boundaries come from the distribution of the existing slops.
func lengthLabel(chars int) string {
	if chars < 4000 {
		return "短い"
	}
	if chars < 12000 {
		return "中くらい"
	}
	return "長い"
}

// postProseChars counts the prose of the post's Markdown without code
// fences. A bundle is counted as a whole, across its Markdown members.
func postProseChars(p Post) int {
	if len(p.Members) == 0 {
		return documentProseChars(p.Doc)
	}
	n := 0
	for _, m := range p.Members {
		if m.Markdown {
			n += documentProseChars(m.Doc)
		}
	}
	return n
}

func documentProseChars(doc tinymarkdown.Document) int {
	n := blocksProseChars(doc.Children)
	for _, def := range doc.Footnotes {
		n += blocksProseChars(def.Children)
	}
	return n
}

func blocksProseChars(bs []tinymarkdown.Block) int {
	n := 0
	for _, b := range bs {
		switch b := b.(type) {
		case tinymarkdown.Section:
			n += textChars(b.Title) + blocksProseChars(b.Children)
		case tinymarkdown.Paragraph:
			n += textChars(b.Text)
		case tinymarkdown.List:
			n += itemsProseChars(b.Items)
		case tinymarkdown.Quote:
			n += blocksProseChars(b.Children)
		case tinymarkdown.Alert:
			n += blocksProseChars(b.Children)
		case tinymarkdown.Table:
			for _, row := range append([][]string{b.Header}, b.Rows...) {
				for _, cell := range row {
					n += textChars(cell)
				}
			}
		case tinymarkdown.CodeBlock:
			// Code and inline SVG are not prose.
		case tinymarkdown.Details:
			n += textChars(b.Summary) + blocksProseChars(b.Children)
		}
	}
	return n
}

func itemsProseChars(items []tinymarkdown.Item) int {
	n := 0
	for _, it := range items {
		n += textChars(it.Text) + itemsProseChars(it.Children)
	}
	return n
}

// textChars counts non-whitespace runes. The label is only a rough amount,
// so combining marks and astral characters need no special treatment beyond
// counting runes rather than bytes.
func textChars(s string) int {
	n := 0
	for _, r := range s {
		if !unicode.IsSpace(r) {
			n++
		}
	}
	return n
}
