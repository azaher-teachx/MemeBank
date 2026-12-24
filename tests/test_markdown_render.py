import unittest

from website.markdown_render import render_comment_markdown, normalize_comment_body


class MarkdownRenderTests(unittest.TestCase):
    def test_renders_basic_markdown(self):
        html = str(render_comment_markdown("**bold** and *italic*"))
        self.assertIn("<strong>bold</strong>", html)
        self.assertIn("<em>italic</em>", html)

    def test_strips_raw_script_tags(self):
        html = str(render_comment_markdown("<script>alert(1)</script> hello"))
        self.assertNotIn("<script>", html.lower())
        self.assertIn("&lt;script&gt;", html)

    def test_strips_event_handler_attributes(self):
        html = str(render_comment_markdown('<p onclick="alert(1)">hi</p>'))
        # Raw HTML is escaped by mistune, so onclick cannot act as an attribute.
        self.assertNotIn('<p onclick', html.lower())
        self.assertIn("hi", html)

    def test_blocks_javascript_links(self):
        html = str(render_comment_markdown("[click](javascript:alert(1))"))
        self.assertNotIn("javascript:", html.lower())
        self.assertNotIn('href="javascript', html.lower())

    def test_allows_http_links_with_rel(self):
        html = str(render_comment_markdown("[ok](https://example.com/path)"))
        self.assertIn('href="https://example.com/path"', html)
        self.assertIn('rel="noopener noreferrer nofollow"', html)

    def test_strips_markdown_images(self):
        html = str(render_comment_markdown("![alt](https://example.com/x.png)"))
        self.assertNotIn("<img", html.lower())
        self.assertNotIn("example.com/x.png", html)

    def test_strikes_and_code(self):
        html = str(render_comment_markdown("~~gone~~ and `code`"))
        self.assertIn("<del>gone</del>", html)
        self.assertIn("<code>code</code>", html)

    def test_normalize_rejects_whitespace(self):
        self.assertIsNone(normalize_comment_body("   \n\t  "))
        self.assertEqual(normalize_comment_body("  hi  "), "hi")
