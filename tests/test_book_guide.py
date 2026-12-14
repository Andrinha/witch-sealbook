"""Redraw the examples printed in the Spellbook at normal casting size."""

import unittest

from harness import load_mod


class BookGuide(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        lua = load_mod()
        lua.execute('dofile_once("mods/witch_notebook/files/grimoire.lua")')
        # Capture the actual pen paths, leaving out the gold arrows, headings and notes.
        cls.example = staticmethod(lua.eval("""
            function(page, cx, cy)
                local lines, draw = {}, BookPages.strokes
                BookPages.strokes = function(_, strokes, color)
                    if color == BookPages.GOLD_INK or color == BookPages.NOTE_COLOR or color == BookPages.TITLE_COLOR then return end
                    for _, stroke in ipairs(strokes) do
                        local dx, dy = stroke[1].x - cx, stroke[1].y - cy
                        if dx * dx + dy * dy < 18 * 18 then
                            local line = {}
                            for _, p in ipairs(stroke) do
                                line[#line + 1] = { x = 90 + (p.x - cx) * 4, y = 90 + (p.y - cy) * 4 }
                            end
                            lines[#lines + 1] = line
                        end
                    end
                end
                BookPages.begin(180)
                BookPages.hint_page({ text = function() end }, page)
                BookPages.strokes = draw
                return (read_spell(lines))
            end
        """))

    def test_examples_do_what_their_captions_say(self):
        self.assertEqual("pyreball", self.example(1, 134, 109).named)
        self.assertGreater(self.example(6, 46, 47).heavy, 0)
        shot = self.example(6, 134, 47)
        self.assertEqual("column", shot.form)
        self.assertGreater(shot.behaviors.spin, 0)
        self.assertEqual("holding", self.example(6, 134, 110).frame)


if __name__ == "__main__":
    unittest.main()
