import os
import unittest
import unittest.mock

import url_daily_digest as digest


class ExtractionHelpersTest(unittest.TestCase):
    def test_canonical_x_url_removes_tracking_query(self):
        self.assertEqual(
            digest.canonical_x_url("https://twitter.com/jack/status/20?s=20&t=abc#replies"),
            "https://x.com/jack/status/20",
        )

    def test_canonical_x_url_preserves_search_query(self):
        url = "https://x.com/search?q=url-digest&src=typed_query"
        self.assertEqual(digest.canonical_x_url(url), url)


    def test_dedupe_key_canonicalizes_x_status_tracking_query(self):
        shortened = {"input_url": "https://t.co/abc", "fetch": {"final_url": "https://x.com/jack/status/20?s=20&t=abc"}}
        direct = {"input_url": "https://x.com/jack/status/20", "fetch": {"final_url": "https://x.com/jack/status/20"}}
        self.assertEqual(digest.dedupe_key(shortened), digest.dedupe_key(direct))


    def test_canonical_x_url_removes_article_tracking_query(self):
        self.assertEqual(
            digest.canonical_x_url("https://x.com/i/articles/123456?s=20&t=abc"),
            "https://x.com/i/articles/123456",
        )


    def test_host_kind_routing(self):
        self.assertEqual(digest.host_kind("https://x.com/jack/status/20"), "x")
        self.assertEqual(digest.host_kind("https://youtu.be/dQw4w9WgXcQ"), "youtube")
        self.assertEqual(digest.host_kind("https://www.youtube.com/watch?v=dQw4w9WgXcQ"), "youtube")
        self.assertEqual(digest.host_kind("https://github.com/podhmo/html-sandbox"), "github")
        self.assertEqual(digest.host_kind("https://example.com/"), "web")

    def test_clean_x_markdown_keeps_only_first_post_text(self):
        markdown = """[X](https://x.com/)

## Post

- [jack](https://x.com/jack)

  [@jack](https://x.com/jack)

  just setting up my twttr

  [8:50 PM · Mar 21, 2006](https://x.com/jack/status/20)

  19K

  133K

- [someone](https://x.com/someone)

  reply text

## Log in or sign up for X

[Continue with phone](https://x.com/i/jf/onboarding/web?mode=signup)
"""
        self.assertEqual(digest.clean_x_markdown(markdown), "just setting up my twttr")

    def test_short_successful_specialized_extraction_is_not_thin(self):
        result = {
            "ok": True,
            "extraction": "blood_browser",
            "final_url": "https://x.com/jack/status/20",
            "text": "just setting up my twttr",
        }
        self.assertFalse(digest.extraction_is_thin(result))
        result["extraction"] = "direct"
        self.assertTrue(digest.extraction_is_thin(result))

    def test_caption_track_json_is_decoded(self):
        html_text = 'before "captionTracks":[{"baseUrl":"https://www.youtube.com/api/timedtext?v=abc\\u0026lang=en","languageCode":"en","kind":"asr"}] after'
        tracks = digest.caption_tracks_from_html(html_text)
        self.assertEqual(len(tracks), 1)
        self.assertIn("&lang=en", tracks[0]["baseUrl"])

    def test_timed_text_to_text_normalizes_caption_lines(self):
        root = digest.timed_text_to_text(b'<transcript><text start="0">Never gonna give you up</text><text start="1">Never gonna let you down</text></transcript>')
        self.assertEqual(root, "Never gonna give you up\nNever gonna let you down")

    def test_blood_browser_routing(self):
        thin = {"ok": True, "extraction": "direct", "final_url": "https://example.com/", "text": "short"}
        self.assertTrue(digest.should_use_blood_browser(thin, thin["final_url"]))
        sufficient = dict(thin, text="x" * 500)
        self.assertFalse(digest.should_use_blood_browser(sufficient, sufficient["final_url"]))
        github = dict(thin, final_url="https://github.com/podhmo/html-sandbox")
        self.assertFalse(digest.should_use_blood_browser(github, github["final_url"]))
        youtube = dict(thin, final_url="https://www.youtube.com/watch?v=abc")
        self.assertFalse(digest.should_use_blood_browser(youtube, youtube["final_url"]))
        xpost = dict(sufficient, final_url="https://x.com/jack/status/20")
        self.assertFalse(digest.should_use_blood_browser(xpost, xpost["final_url"]))
        thin_xpost = dict(thin, final_url="https://x.com/jack/status/20")
        self.assertTrue(digest.should_use_blood_browser(thin_xpost, thin_xpost["final_url"]))

    def test_markdown_links_are_extracted_without_fetching(self):
        links = digest.markdown_links("see [spec](https://example.com/spec) and [bad](ftp://example.com/x)", "https://example.com/base")
        self.assertEqual(links, [{"url": "https://example.com/spec", "text": "spec"}])

    def test_markdown_links_keep_balanced_parentheses_in_url(self):
        links = digest.markdown_links("[spec](https://example.com/article_(2026))", "https://example.com/base")
        self.assertEqual(links[0]["url"], "https://example.com/article_(2026)")


    def test_blood_browser_env_does_not_inherit_api_tokens(self):
        with unittest.mock.patch.dict(os.environ, {"PATH": "/bin", "HOME": "/tmp/home", "CLOUDFLARE_API_TOKEN": "secret"}, clear=True):
            self.assertEqual(digest.blood_browser_env(), {"PATH": "/bin", "HOME": "/tmp/home"})

    def test_blood_browser_env_keeps_nonsecret_npm_registry_config(self):
        with unittest.mock.patch.dict(
            os.environ,
            {"npm_config_registry": "https://npm.example.test/", "npm_config__authToken": "secret", "npm_config_strict_ssl": "false"},
            clear=True,
        ):
            self.assertEqual(digest.blood_browser_env(), {"npm_config_registry": "https://npm.example.test/"})



if __name__ == "__main__":
    unittest.main()
