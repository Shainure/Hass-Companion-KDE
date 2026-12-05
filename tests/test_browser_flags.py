import unittest

import helpers  # noqa: F401

import browser_flags as flags

ON = {"limit_browser_memory": True, "browser_memory_mb": 512}


class Build(unittest.TestCase):

    def test_limit_on(self):
        self.assertEqual(flags.build(ON), "--js-flags=--max-old-space-size=512")

    def test_limit_off_or_unknown_adds_nothing(self):
        self.assertEqual(flags.build({"limit_browser_memory": False}), "")
        self.assertEqual(flags.build({}), "")

    def test_flags_from_the_environment_are_kept(self):
        self.assertEqual(
            flags.build(ON, "--disable-gpu"),
            "--disable-gpu --js-flags=--max-old-space-size=512",
        )

    def test_a_js_flags_set_by_the_user_wins(self):
        self.assertEqual(
            flags.build(ON, "--js-flags=--max-old-space-size=64"),
            "--js-flags=--max-old-space-size=64",
        )

    def test_value_is_kept_in_range(self):
        low = {"limit_browser_memory": True, "browser_memory_mb": 10}
        high = {"limit_browser_memory": True, "browser_memory_mb": 10**9}
        self.assertTrue(flags.build(low).endswith(f"={flags.MIN_MEMORY_MB}"))
        self.assertTrue(flags.build(high).endswith(f"={flags.MAX_MEMORY_MB}"))

    def test_a_bad_value_falls_back_to_the_default(self):
        bad = {"limit_browser_memory": True, "browser_memory_mb": "abc"}
        self.assertTrue(flags.build(bad).endswith(f"={flags.DEFAULT_MEMORY_MB}"))


if __name__ == "__main__":
    unittest.main()
