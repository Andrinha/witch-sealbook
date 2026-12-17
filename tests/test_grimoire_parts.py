"""The parts of the wiki's seals (files/grimoire_parts.lua, made by tools/make_grimoire_parts.py): every one names a
symbol of the dictionary and strokes its page has; a seal made of the dictionary's symbols names only those; and on a
grimoire page the part under the mouse is named (notebook.lua draw_parts)."""
import unittest
from collections import Counter

import run_tests as R
from harness import load_mod, load_reader, read_mod_file
import grimoire as recipes


def template_names(symbols):
    for symbol in symbols or ():
        kind = symbol[0]
        if kind in ("sigil", "sign", "frame"):
            yield kind + ":" + symbol[1]
        elif kind == "glaive":
            yield "glaive:glaive"
        elif kind in ("sub", "link"):
            yield from template_names(symbol[-1])


class GrimoireParts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lua = load_reader()
        cls.lua.execute('dofile_once( "mods/witch_notebook/files/grimoire_parts.lua" )')

    def test_every_part_is_a_symbol_on_its_page(self):
        lua = self.lua
        by_key = lua.eval("GRIMOIRE_BY_KEY")
        dictionaries = {k: lua.eval("DICTIONARY_" + k.upper() + "S") for k in ("sigil", "sign", "frame")}
        dictionaries["glaive"] = {"glaive": lua.eval("TEMPLATES_GLAIVE")}
        count = lua.eval("function( e ) return #grimoire_strokes( e ) end")
        wrong, parts = [], 0
        for key, text in lua.eval("GRIMOIRE_PARTS").items():
            entry = by_key[key]
            if entry is None:
                wrong.append(f"{key}: no such seal")
                continue
            known = set(template_names(recipes.BY_KEY[key].symbols))
            for signature in (entry["symbols"] or "", entry["recipe"] or ""):
                known |= {p.split("=")[0] for p in signature.split(",") if "=" in p}
            n = count(entry)
            for item in text.split(";"):
                kind, name, inverted, ids = item.split(":")
                parts += 1
                if kind not in dictionaries and kind != "mark":
                    wrong.append(f"{key}: a part of kind {kind}")
                elif kind != "mark" and name not in dictionaries[kind]:
                    wrong.append(f"{key}: {kind} {name} isn't in the dictionary")
                if known and kind != "mark" and f"{kind}:{name}" not in known:
                    wrong.append(f"{key}: {kind} {name} isn't in its recipe")
                if not all(1 <= int(i) <= n for i in ids.split(",")):
                    wrong.append(f"{key}: strokes {ids} past its {n} (make_grimoire_parts.py after make_grimoire.py)")
        self.assertGreater(parts, 1500)
        self.assertEqual([], wrong[:10], len(wrong))

    def test_exact_recipes_keep_repeated_symbols_frames_and_inner_seals(self):
        parts = self.lua.eval("GRIMOIRE_PARTS")
        for spell in recipes.SPELLS:
            if not spell.symbols or any(s[0] == "raw" for s in spell.symbols):
                continue
            text = parts[spell.key] or ""
            actual, used = Counter(), set()
            for item in filter(None, text.split(";")):
                kind, key, inverted, ids = item.split(":")
                actual[kind + ":" + key] += 1
                strokes = set(map(int, ids.split(",")))
                self.assertFalse(used & strokes, spell.key)
                used.update(strokes)
            self.assertEqual(Counter(template_names(spell.symbols)), actual, spell.key)
        self.assertIn("sign:sights:0:10,11,12", parts.water_bolt_27)
        self.assertIn("sign:stability:0:10,11", parts.earth_lift)
        self.assertIn("sigil:crystal:0:8,9,10,11,12,13", parts.frozen_path)
        self.assertIn("sigil:water:0:20,21,22,23", parts.raincleaver)
        self.assertEqual(4, parts.snow_walking.count("sign:levitation:1:"))
        self.assertEqual(2, parts.sourcewater.count("sign:gathering:0:"))

    def test_every_glyph_of_a_traced_seal_has_a_part(self):
        # Snowfending, traced from the wiki: its fire, two Stillness and four Crosshairs named, its waves and curls its
        # own marks - every stroke but the ring
        lua = self.lua
        parts = lua.eval("GRIMOIRE_PARTS").snowfending.split(";")
        n = lua.eval("function( e ) return #grimoire_strokes( e ) end")(lua.eval("GRIMOIRE_BY_KEY").snowfending)
        covered = {int(i) for p in parts for i in p.split(":")[3].split(",")}
        kinds = [":".join(p.split(":")[:2]) for p in parts]
        self.assertEqual(n - 1, len(covered))
        self.assertEqual((1, 2, 4), (kinds.count("sigil:fire"), kinds.count("sign:stillness"), kinds.count("sign:crosshair")))


    def test_water_dragon_has_four_water_sigils_and_a_flower_around_the_dragon(self):
        g = self.lua.globals()
        parts = g.GRIMOIRE_PARTS.water_dragon.split(";")
        # All 75 strokes inside the ring, once each, including the little drops of the Flower.
        used, names = [], Counter()
        for item in parts:
            kind, key, inverted, ids = item.split(":")
            used.extend(map(int, ids.split(",")))
            names[kind + ":" + key] += 1
            self.assertEqual("0", inverted, item)
        self.assertEqual(list(range(2, len(g.grimoire_strokes(g.GRIMOIRE_BY_KEY.water_dragon)) + 1)), sorted(used))
        self.assertEqual({"sigil:water": 4, "sigil:dragon": 1, "frame:flower": 1,
                          "sign:convergence": 4, "sign:expansion": 4, "sign:column": 8}, names)

    def test_twins_round_the_ring_are_named_alike(self):
        # Glowstone Path: the two waves at its top mirror each other - the right one, torn in its strokes, is joined up
        # and named like the left one; the three lines down two diagonals are Detection (the wiki's one seal that uses
        # it); its own glyphs - a bar with an arc at each side - are whole, one mark each
        parts = self.lua.eval("GRIMOIRE_PARTS").glowstone_path.split(";")
        kinds = [":".join(p.split(":")[:2]) for p in parts]
        self.assertEqual(2, kinds.count("sign:stability"))
        self.assertEqual(2, kinds.count("sign:detection"))
        marks = [p.split(":")[3].split(",") for p in parts if p.startswith("mark")]
        self.assertEqual([3, 3], [len(ids) for ids in marks])


class GrimoirePageUnderTheMouse(unittest.TestCase):
    def test_hover_uses_the_effect_of_the_sign_on_this_seal(self):
        lua = load_mod()
        lua.execute(R.CARRY_ALL + """
            function BookPages.hover_note(_, text) part_text = text end
            globals["witch_notebook.seals"] = "1"
            globals["witch_notebook.seal_1_spell"] = "element=fire;form=ring"
            globals["witch_notebook.seal_1_strokes"] = "90,90 96,90"
            globals["witch_notebook.seal_1_name"] = "Test"
        """)
        g = lua.globals()
        R.open_book(g)
        st = g.BookStore.load("book")
        st.spread = st["def"].intro // 2 + 1
        page = g.notebook_view()[0].back
        g.mouse[1], g.mouse[2] = page.x + 90, page.y + 90
        for data, key, expected in (
                ("ring;b=pierce:1", "pierce", "Piercing: more lights"),
                ("ring;b=still:1", "stability", "Stability: lasts longer"),
                ("column;b=pierce:1", "pierce", "Piercing: pierces"),
                ("rain;b=homing:1", "crosshair", "Crosshair: follows enemies"),
                ("field;b=homing:1", "crosshair", "Crosshair: at the target"),
                ("field;b=project:1", "stillness", "Stillness: holds a wave as a field"),
                ("dispersion;b=pull:1", "pull", "Pulling: rushes in"),
                ("dispersion", "pierce", "Piercing: does nothing in this seal")):
            with self.subTest(data=data, key=key):
                seal = st.seals[1]
                seal.spell = seal.parts_data = "element=fire;form=" + data
                seal.parts_of = seal.strokes
                seal.parts = lua.table_from([lua.table_from(dict(kind="sign", key=key, strokes=seal.strokes))])
                g.part_text = None
                g.notebook_update()
                self.assertEqual(expected, g.part_text)

    def open_learned_page(self, key):
        lua = load_mod()
        lua.execute(read_mod_file("files/grimoire.lua"))
        lua.execute(R.CARRY_ALL + "said = {} function GuiText( g, x, y, text, ... ) said[#said + 1] = text end")
        g = lua.globals()
        g.book_learn_seal(key)
        R.open_book(g)
        g.buttons[900007] = True
        g.notebook_update()
        g.buttons[900007] = False
        for _ in range(60):
            g.notebook_update()
        page = g.notebook_view()[0].back

        def hover(x, y):
            g.mouse[1], g.mouse[2] = page.x + x, page.y + y
            lua.execute("said = {}")
            g.notebook_update()
            return list(g.said.values())

        return hover

    def test_outward_levitation_opposes_lift(self):
        hover = self.open_learned_page("snow_walking")
        for x, y in ((50, 50), (120, 60), (60, 120), (120, 120)):
            self.assertIn("Levitation (facing out): opposes lift", hover(x, y))

    def test_water_and_dragon_are_named_on_the_traced_page(self):
        hover = self.open_learned_page("water_dragon")
        for x, y in ((90, 32), (38, 89), (91, 150), (142, 88)):
            self.assertIn("Water: the element", hover(x, y))
        self.assertIn("Dragon: winds through the air", hover(90, 90))
        self.assertIn("Expansion: big", hover(50, 50))
        self.assertIn("Column: flies", hover(65, 36))
        self.assertIn("Convergence: compresses the element", hover(88, 64))

    def test_the_part_under_the_mouse_is_named(self):
        lua = load_mod()
        lua.execute(read_mod_file("files/grimoire.lua"))
        lua.execute(R.CARRY_ALL + "said = {} local t = GuiText function GuiText( g, x, y, text, ... ) said[#said + 1] = text end")
        G = lua.globals()
        G.settings["witch_notebook.full_grimoire"] = True
        R.open_book(G)
        G.buttons[900007] = True; G.notebook_update(); G.buttons[900007] = False
        for _ in range(60):
            G.notebook_update()
        view = G.notebook_view()[0]
        named = set()
        for dx in range(10, 171, 4):
            for dy in range(10, 171, 4):
                G.mouse[1], G.mouse[2] = view.back.x + dx, view.back.y + dy
                lua.execute("said = {}")
                G.notebook_update()
                parts = [t for t in lua.eval("said").values() if t.startswith(("Fire:", "Levitation:", "A sign of "))]
                self.assertLessEqual(len(parts), 1, parts)
                named.update(parts)
        # the first page: Pyreball, a fire sigil and four levitations
        self.assertEqual({"Fire: the element", "Levitation: floats"}, named)

    def test_a_wiki_seal_drawn_by_hand_is_told_like_its_page(self):
        # Snowfending copied onto a blank page: the book knows it as the wiki's seal and tells its parts the way its
        # grimoire page does (seal.lua seal_parts) - its fire and Crosshairs, and its own waves and curls (a copy is a
        # drawing of its own: a part read on the edge of sure may be named on one and not the other)
        lua = load_mod()
        lua.execute(read_mod_file("files/grimoire.lua"))
        lua.execute(R.CARRY_ALL + "said = {} local t = GuiText function GuiText( g, x, y, text, ... ) said[#said + 1] = text end")
        G = lua.globals()
        R.open_book(G)
        entry = lua.eval("GRIMOIRE_BY_KEY").snowfending
        strokes = [[(p["x"], p["y"]) for p in st.values()] for st in lua.eval("grimoire_strokes")(entry).values()]
        # the ring drawn last, as the book's guide teaches (a ring closed first wakes empty: the shockwave)
        span = lambda s: max(max(x for x, _ in s) - min(x for x, _ in s), max(y for _, y in s) - min(y for _, y in s))
        strokes.sort(key=span)
        R.draw_on_blank(G, strokes)
        for _ in range(30):
            G.notebook_update()
        view = G.notebook_view()[0]
        told = set()
        for dx in range(10, 171, 3):
            for dy in range(10, 171, 3):
                G.mouse[1], G.mouse[2] = view.back.x + dx, view.back.y + dy
                lua.execute("said = {}")
                G.notebook_update()
                told.update(t.split(":")[0] for t in lua.eval("said").values() if t.startswith(("Fire:", "Stillness:", "Crosshair:", "A sign of ")))
        self.assertLessEqual({"Fire", "Crosshair", "A sign of Snowfending's own"}, told)
        self.assertLessEqual(told, {"Fire", "Stillness", "Crosshair", "A sign of Snowfending's own"})


if __name__ == "__main__":
    unittest.main()
