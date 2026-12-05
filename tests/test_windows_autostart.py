import unittest

import helpers

from backends.windows import autostart


class Autostart(unittest.TestCase):

    def test_it_starts_the_real_main_script(self):
        self.assertEqual(autostart.MAIN_SCRIPT, helpers.SRC / "main.py")
        self.assertTrue(autostart.MAIN_SCRIPT.is_file())

    def test_the_command_quotes_both_paths(self):
        command = autostart._command()
        self.assertTrue(command.startswith('"'))
        self.assertTrue(command.endswith(f'"{autostart.MAIN_SCRIPT}"'))


if __name__ == "__main__":
    unittest.main()
