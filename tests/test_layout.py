import unittest

from claudex import layout, restore


class LayoutTest(unittest.TestCase):
    def test_windows_reserved_names_in_any_case(self):
        self.assertEqual(len(layout.WINDOWS_RESERVED), 24)
        for name in ("con", "PRN", "Aux", "nul", "com0", "COM9", "lpt0", "Lpt9"):
            self.assertTrue(layout.reserved_name(name), name)
        for name in ("console", "auxiliary", "com10", "lpt", "con-notes", "general"):
            self.assertFalse(layout.reserved_name(name), name)

    def test_restore_paths_share_reserved_names(self):
        for path in ("skills/com0/SKILL.md", "skills/check/LPT0.md", "skills/aux.txt/x.md"):
            with self.assertRaises(ValueError):
                restore._relative(path)
        self.assertEqual(restore._relative("skills/com10/SKILL.md"), ["skills", "com10", "SKILL.md"])
