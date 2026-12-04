#!/usr/bin/env python3

from pathlib import Path
import runpy
import unittest
from unittest.mock import patch


HANDLER_PATH = Path(__file__).resolve().parents[1] / ".local/libexec/msga-controller-inquiry"
HANDLER = runpy.run_path(str(HANDLER_PATH))
CAPTURE = HANDLER["capture_composer"]
AGENT = HANDLER["Agent"]("%1", "123", "claude")
DIVIDER = "─" * 80
NAMED_DIVIDER = "─" * 65 + " test session ─"


class ClaudeComposerTest(unittest.TestCase):
    def capture(self, *rows, top=DIVIDER):
        screen = "\n".join(("Previous response", top, *rows, DIVIDER, "footer"))
        with patch.dict(CAPTURE.__globals__, tmux=lambda *args: screen):
            return CAPTURE(AGENT)

    def test_empty_and_suggested_prompts(self):
        for top in (DIVIDER, NAMED_DIVIDER):
            for prompt in ("❯", "❯ \x1b[2mReview changes\x1b[0m"):
                with self.subTest(top=top, prompt=prompt):
                    self.assertEqual(self.capture(prompt, top=top), "")

    def test_preserves_styled_and_unstyled_drafts(self):
        cases = (
            (("❯ Review changes",), "Review changes"),
            (("❯ Review\x1b[2m changes\x1b[0m",), "Review changes"),
            (("❯ \x1b[2mReview changes\x1b[0m before submitting",), "Review changes before submitting"),
            (("❯ \x1b[2mReview changes\x1b[0m", "keep a second line"), "Review changes keep a second line"),
            (("❯ \x1b[38;2;150;150;150mTyped text\x1b[0m",), "Typed text"),
            (("❯ \x1b[2m[Pasted text #1 +20 lines]\x1b[0m",), "[Pasted text #1 +20 lines]"),
            (("❯ \x1b[2m[Image #1]\x1b[0m",), "[Image #1]"),
        )
        for rows, expected in cases:
            with self.subTest(rows=rows):
                self.assertEqual(self.capture(*rows, top=NAMED_DIVIDER), expected)


if __name__ == "__main__":
    unittest.main()
