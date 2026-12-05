import unittest

import helpers  # noqa: F401

import placement

SCREEN = (0, 0, 1920, 1080)


class TrayOrigin(unittest.TestCase):

    def test_top_bar_centres_under_the_click(self):
        self.assertEqual(
            placement.tray_origin(SCREEN, 960, 10, 400, 300, "top", 50),
            (760, 50),
        )

    def test_bottom_bar_goes_above_the_bar(self):
        self.assertEqual(
            placement.tray_origin(SCREEN, 960, 1070, 400, 300, "bottom", 48),
            (760, 1080 - 48 - 300),
        )

    def test_left_and_right_bars(self):
        self.assertEqual(
            placement.tray_origin(SCREEN, 10, 540, 400, 300, "left", 60),
            (60, 390),
        )
        self.assertEqual(
            placement.tray_origin(SCREEN, 1910, 540, 400, 300, "right", 60),
            (1920 - 60 - 400, 390),
        )

    def test_stays_on_the_screen(self):
        x, y = placement.tray_origin(SCREEN, 1900, 10, 400, 300, "top", 50)
        self.assertEqual(x, 1920 - 400)
        x, y = placement.tray_origin(SCREEN, 5, 10, 400, 300, "top", 50)
        self.assertEqual(x, 0)

    def test_second_screen_offset(self):
        screen = (1920, 0, 1920, 1080)
        x, y = placement.tray_origin(screen, 2880, 10, 400, 300, "top", 50)
        self.assertEqual((x, y), (2680, 50))


class PositionOrigin(unittest.TestCase):

    def test_corners_keep_the_taskbar_clear(self):
        x, y = placement.position_origin(SCREEN, "top-left", 400, 300, "top", 50)
        self.assertEqual((x, y), (20, 50))
        x, y = placement.position_origin(SCREEN, "bottom-right", 400, 300, "bottom", 48)
        self.assertEqual((x, y), (1920 - 400 - 20, 1080 - 300 - 48))

    def test_center(self):
        x, y = placement.position_origin(SCREEN, "center", 400, 300, "top", 50)
        self.assertEqual((x, y), (760, 390))


class DefaultClickPoint(unittest.TestCase):

    def test_middle_of_the_taskbar_edge(self):
        self.assertEqual(placement.default_click_point(SCREEN, "top"), (960, 0))
        self.assertEqual(placement.default_click_point(SCREEN, "bottom"), (960, 1079))
        self.assertEqual(placement.default_click_point(SCREEN, "left"), (0, 540))
        self.assertEqual(placement.default_click_point(SCREEN, "right"), (1919, 540))


class DetectTaskbar(unittest.TestCase):

    def test_bottom_bar(self):
        self.assertEqual(
            placement.detect_taskbar(SCREEN, (0, 0, 1920, 1032)), ("bottom", 48)
        )

    def test_left_bar(self):
        self.assertEqual(
            placement.detect_taskbar(SCREEN, (60, 0, 1860, 1080)), ("left", 60)
        )

    def test_top_bar(self):
        self.assertEqual(
            placement.detect_taskbar(SCREEN, (0, 40, 1920, 1040)), ("top", 40)
        )

    def test_hidden_taskbar_falls_back_to_a_bottom_bar(self):
        self.assertEqual(
            placement.detect_taskbar(SCREEN, SCREEN), ("bottom", 48)
        )


if __name__ == "__main__":
    unittest.main()
