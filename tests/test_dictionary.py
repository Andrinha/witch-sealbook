"""Check the published dictionary against the Spellbook and read back the actual SVG examples."""
import re
import unittest
from xml.etree import ElementTree

from harness import load_reader, read_mod_file
import make_dictionary as guide
from make_grimoire import compile_page, dense


class Dictionary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = read_mod_file("docs/dictionary.html")

    def test_dictionary_matches_the_mod(self):
        self.assertTrue(self.page == guide.build(), "Regenerate docs/dictionary.html with tools/make_dictionary.py")
        book = guide.BOOK
        count = len(book.DICTIONARY_CENTER_ORDER) + len(book.DICTIONARY_SIGN_ORDER) + len(book.DICTIONARY_FRAME_ORDER)
        self.assertEqual(count, self.page.count('<figure class="card">'))
        for target in re.findall(r'href="#([^"]+)"', self.page):
            self.assertIn(f'id="{target}"', self.page)

    def test_examples_are_castable_as_printed(self):
        lua = load_reader()
        expected = {
            "Fire Column": ("fire", "column"),
            "Water Orb": ("water", "levitation"),
            "Water Wave": ("water", "dispersion"),
            "Water Field": ("water", "field"),
            "Ice Spear": ("ice", "column"),
            "Steam Blast": ("steamblast", "burst"),
            "Funnel": ("wind", "levitation"),
            "Wall Breaker": ("earth", "column"),
            "Directed Column": ("earth", "column"),
        }
        examples = re.findall(r'<figure class="seal">.*?</figure>', self.page, re.S)
        self.assertEqual(len(expected), len(examples))
        for example in examples:
            figure = ElementTree.fromstring(example)
            name, svg = figure.findtext("figcaption/b"), figure.find("svg")
            with self.subTest(seal=name):
                scale = 180 / float(svg.get("viewBox").split()[2])
                strokes = []
                for path in svg.findall("polyline"):
                    points = [tuple(float(n) * scale for n in pair.split(",")) for pair in path.get("points").split()]
                    strokes.append(dense(points))
                spell, data, _ = compile_page(lua, strokes)
                self.assertIsNotNone(spell, data)
                self.assertEqual(expected.pop(name), (spell.element, spell.form))
                if spell.form == "levitation":
                    self.assertTrue(spell.floats)
                if name == "Wall Breaker":
                    self.assertEqual("wall_breaker", spell.named)
                if name == "Directed Column":
                    self.assertTrue(spell.directed)
                if name == "Funnel":
                    self.assertGreater(spell.behaviors.pull, 0)
        self.assertFalse(expected)


if __name__ == "__main__":
    unittest.main()
