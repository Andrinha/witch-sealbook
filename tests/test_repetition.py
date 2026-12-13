"""The Repetition sigil (manifest.lua M.repeat, effects/repeat.lua): the seal it is drawn in casts once, as any seal
does, and the sigil brings it again, as many times as it is drawn ('repeats='), each time from where the caster is
and aims at that moment - one sigil, twice in all; two sigils, three times. A Repetition in a small seal inside the
seal or linked to it works the same way on its own small seal, never on the seal around it, so repeats within
repeats stay bounded (a Workshop player's game froze when a repeat cast the whole seal again, 2026-10).

Run with python tests/test_repetition.py.
"""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import world_runtime  # noqa: E402

COUNT_CASTS = '''
fire_casts, light_casts = 0, 0
local cast = cast_spell
function cast_spell( shooter, spell, ... )
    if spell.element == "fire" then fire_casts = fire_casts + 1 end
    if spell.element == "light" then light_casts = light_casts + 1 end
    return cast( shooter, spell, ... )
end
'''

CAST_FROM_BOOK = '''
GlobalsSetValue( "witch_notebook.active_spell", TEST_SPELL )
local book = EntityCreateNew( "book" )
EntityAddComponent2( book, "VariableStorageComponent", { name = "witch_notebook_next_cast", value_int = 0 } )
spellbook_use( book, PLAYER, EntityGetFirstComponent( PLAYER, "ControlsComponent" ), W.frame )
'''


class RepetitionSeal(unittest.TestCase):
    def world(self):
        lua = world_runtime()
        lua.execute('dofile_once("mods/witch_notebook/files/carriers.lua"); carriers_create()')
        return lua

    def casts(self, spell, frames=300):
        lua = self.world()
        lua.execute(COUNT_CASTS)
        lua.globals().TEST_SPELL = spell
        lua.execute(CAST_FROM_BOOK)
        lua.execute(f"simulate( {frames} )")
        self.assertEqual([], list(lua.eval("W.errors").values()))
        return lua.eval("fire_casts"), lua.eval("light_casts")

    def test_repeated_projectiles_keep_the_original_tuning_and_only_spend_one_amplification(self):
        for ink in ("azure:1", "swift:1", "blood:1", "gold:0.5,swift:0.5"):
            lua = self.world()
            g = lua.globals()
            g.GlobalsSetValue(g.AMPLIFY_VAR, "3")
            g.TEST_SPELL = "element=fire;form=column;manifest=repeat;repeats=2;precision=1;stability=1;ink=" + ink
            lua.execute(CAST_FROM_BOOK)

            def shot():
                id = max(i for i, e in g.W.entities.items() if e.file.endswith("bolt_fire.xml"))
                proj = g.EntityGetFirstComponent(id, "ProjectileComponent")
                vel = g.EntityGetFirstComponent(id, "VelocityComponent")
                return (id, g.ComponentGetValue2(proj, "lifetime"), math.hypot(*g.ComponentGetValue2(vel, "mVelocity")),
                        g.ComponentGetValue2(proj, "damage"), len(g.EntityGetComponent(id, "LightComponent") or []))

            initial = shot()
            for frames in (21, 20):
                g.simulate(frames)
                copy = shot()
                self.assertGreater(copy[0], initial[0])
                for actual, expected in zip(copy[1:], initial[1:]):
                    self.assertAlmostEqual(expected, actual, places=5, msg=ink)
            self.assertEqual("2", g.GlobalsGetValue(g.AMPLIFY_VAR, ""))
            self.assertEqual([], list(g.W.errors.values()))

    def test_one_sigil_brings_the_seal_once_more(self):
        # the seal's own cast, and the sigil's one repeat of it
        self.assertEqual((2, 0), self.casts("element=fire;form=column;manifest=repeat;repeats=1"))

    def test_two_sigils_bring_the_seal_twice_more(self):
        self.assertEqual((3, 0), self.casts("element=fire;form=column;manifest=repeat;repeats=2"))

    def test_a_page_drawn_before_the_count_was_kept_still_repeats_once(self):
        # an older page keeps no 'repeats': one sigil was drawn to make it, so it comes once more
        self.assertEqual((2, 0), self.casts("element=fire;form=column;manifest=repeat"))

    def test_repetition_linked_to_the_seal_repeats_the_seal_it_is_drawn_in(self):
        self.assertEqual((1, 3),
            self.casts("element=fire;form=column&link:element=light;form=burst;manifest=repeat;repeats=2"))

    def test_repetition_inside_the_seal_repeats_the_seal_it_is_drawn_in(self):
        self.assertEqual((1, 3),
            self.casts("element=fire;form=column&sub:element=light;form=burst;manifest=repeat;repeats=2"))

    def test_repeats_within_repeats_stay_bounded(self):
        spell = ("element=fire;form=column;manifest=repeat;repeats=2"
                 "&link:element=light;form=burst;manifest=repeat;repeats=2")
        self.assertEqual((3, 9), self.casts(spell))

    def test_only_the_outer_seals_precision_and_balance_are_replaced_on_a_named_page(self):
        lua = self.world()
        g = lua.globals()
        for key in ("raincleaver", "pouch_guidance", "boilfire_dragon"):
            page = g.GRIMOIRE_BY_KEY[key]
            data = g.seal_page_data(lua.table(named=key, precision=0.6, stability=0.75))
            outer, nested = data.split("&", 1)
            self.assertIn("precision=0.6", outer)
            self.assertIn("stability=0.75", outer)
            self.assertEqual(page.spell.split("&", 1)[1], nested)

    def test_an_explicit_forbidden_mark_survives_naming_and_casting(self):
        lua = self.world()
        g = lua.globals()
        g.TEST_SPELL = g.seal_page_data(lua.table(named="watershot", forbidden=True, precision=1, stability=1))
        lua.execute(CAST_FROM_BOOK)
        self.assertIn(";forbidden=true", g.TEST_SPELL)
        self.assertTrue(g.GlobalsGetValue("witch_notebook.knights_next", ""))
        self.assertEqual([], list(g.W.errors.values()))

    def test_a_forbidden_inner_seal_alerts_the_knights_once_unless_hidden(self):
        for link in ("sub", "link"):
            for ink, count in (("ink", 1), ("clear", 0)):
                lua = self.world()
                g = lua.globals()
                g.TEST_SPELL = (f"element=fire;form=column;manifest=repeat;repeats=1;precision=1;ink={ink}:1"
                                f"&{link}:element=light;form=burst;named=petrification;precision=1")
                lua.execute(CAST_FROM_BOOK)
                self.assertEqual(count, sum(e.name == "witch_knights_come" for e in g.W.entities.values()))
                g.GlobalsSetValue("witch_notebook.knights_next", "0")
                g.simulate(21)
                self.assertEqual(count, sum(e.name == "witch_knights_come" for e in g.W.entities.values()))
                self.assertEqual([], list(g.W.errors.values()))


if __name__ == "__main__":
    unittest.main()
