"""The run's clock (run_clock.lua): frames since the run began, going on across Save & Quit - GameGetFrameNum() starts
from 0 again with every session. What the world keeps of when is counted by it: after a game is loaded an effect ends
when it was to, the books cast once the quill of water is done, the Knights Moralis come again, the book's recharge bar
shows. Times kept by an older version (frame numbers far ahead of the clock) are let go.

Run with python tests/test_run_clock.py.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import cast_page, world_runtime  # noqa: E402

BOOK = r'''
dofile_once("mods/witch_notebook/files/carriers.lua")
carriers_create()
GlobalsSetValue( "witch_notebook.active_spell", "element=fire;form=column" )
BOOK = EntityCreateNew( "book" )
EntityAddComponent2( BOOK, "VariableStorageComponent", { name = "witch_notebook_next_cast", value_int = 0 } )
function click() return spellbook_use( BOOK, PLAYER, EntityGetFirstComponent( PLAYER, "ControlsComponent" ), run_frame() ) end
'''


def world():
    lua = world_runtime()
    lua.execute("run_clock_update()")
    return lua, lua.globals()


def step(lua, n):
    """n frames as the game runs them: the world, then the clock looked after (init.lua: before the next one)"""
    lua.execute(f"for _ = 1, {n} do simulate( 1 ) run_clock_update() end")


def reload(lua, frame=3):
    """Save & Quit, then Continue: the world and the run's globals as they were saved, the frame count from the start"""
    lua.execute(f"W.frame = {frame} run_clock_update()")


def skip(lua, n):
    """n frames go by with nothing in the world to update"""
    lua.execute(f"W.frame = W.frame + {n} run_clock_update()")


class RunClock(unittest.TestCase):
    def test_a_spell_born_on_frame_zero_starts_only_once_and_extends_from_now(self):
        lua = world_runtime()
        g = lua.globals()
        g.W.frame = 0
        g.run_clock_update()
        e = lua.eval('effect_spawn("zone", "beastward", 40, GROUND - 8, { frames = 3, r = 30, owner = PLAYER })')
        g.run_script(e, "mods/witch_notebook/files/effects/run.lua")
        step(lua, 2)
        self.assertEqual(1, len(g.EntityGetComponentIncludingDisabled(e, "LightComponent")))
        self.assertEqual(0, g.effect_params(e).born)
        g.effect_extend(e, 3)
        step(lua, 2)
        self.assertTrue(g.EntityGetIsAlive(e))
        step(lua, 1)
        self.assertFalse(g.EntityGetIsAlive(e))
        self.assertEqual([], list(g.W.errors.values()))

    def test_the_clock_goes_on(self):
        lua, G = world()
        self.assertEqual(G.W.frame, G.run_frame())
        step(lua, 300)
        before = G.run_frame()
        reload(lua)
        self.assertEqual(before + 1, G.run_frame())
        step(lua, 50)
        self.assertEqual(before + 51, G.run_frame())
        reload(lua, 0)  # saved and loaded again, sooner than the last session began
        self.assertEqual(before + 52, G.run_frame())
        skip(lua, 10)  # the same session: the frame count goes on, so does the clock
        self.assertEqual(before + 62, G.run_frame())

    def test_an_effect_ends_when_it_was_to(self):
        lua, G = world()
        e = lua.eval('effect_spawn( "zone", "boil", 40, GROUND - 8, { frames = 300, r = 20, owner = PLAYER } )')
        step(lua, 100)
        reload(lua)  # after an hour of play the frame count would have been far ahead of a new session's
        step(lua, 190)
        self.assertTrue(G.EntityGetIsAlive(e))
        step(lua, 20)
        self.assertFalse(G.EntityGetIsAlive(e))

    def test_an_effect_from_an_older_version(self):
        # born by the frame count of a session long gone: its time starts again, it doesn't last that session's length
        lua, G = world()
        e = lua.eval('effect_spawn( "zone", "boil", 40, GROUND - 8, { frames = 120, r = 20, owner = PLAYER } )')
        lua.execute(f"effect_set( {e}, 'born', run_frame() + 200000 )")
        step(lua, 125)
        self.assertFalse(G.EntityGetIsAlive(e))

    def test_only_the_quill_owner_waits_and_only_while_it_exists(self):
        lua, g = world()
        lua.execute(BOOK)
        quill = cast_page(lua, "wand_of_water")
        self.assertIsNone(g.click())
        self.assertFalse(g.book_busy(g.run_frame(), g.EntityCreateNew("other")))
        step(lua, 4)
        reload(lua)
        self.assertIsNone(g.click())
        g.EntityKill(quill)
        self.assertIsNotNone(g.click())
        self.assertEqual([], list(g.W.errors.values()))

    def test_quill_ignores_fire_while_controls_are_disabled_or_inventory_is_open(self):
        lua, g = world()
        cast_page(lua, "wand_of_water")
        lua.execute('''
            drawn = 0
            function GameCreateParticle(m, x, y, n) drawn = drawn + n end
            function GameIsInventoryOpen() return inventory end
            c = EntityGetFirstComponent(PLAYER, "ControlsComponent")
            ComponentSetValue2(c, "mButtonDownFire", true)
            ComponentSetValue2(c, "enabled", false)
        ''')
        step(lua, 4)
        self.assertEqual(0, g.drawn)
        g.ComponentSetValue2(g.c, "enabled", True)
        g.inventory = True
        step(lua, 4)
        self.assertEqual(0, g.drawn)
        g.inventory = False
        step(lua, 4)
        self.assertGreater(g.drawn, 0)
        self.assertEqual([], list(g.W.errors.values()))

    def test_book_casts_when_the_last_of_two_quills_expires(self):
        lua, g = world()
        lua.execute(BOOK)
        first, second = (cast_page(lua, "wand_of_water") for _ in range(2))
        g.effect_set(first, "frames", 6)
        g.effect_set(second, "frames", 2)
        step(lua, 3)
        self.assertFalse(g.EntityGetIsAlive(second))
        self.assertIsNone(g.click())
        step(lua, 4)
        self.assertFalse(g.EntityGetIsAlive(first))
        self.assertIsNotNone(g.click())
        self.assertEqual([], list(g.W.errors.values()))

    def test_the_books_cast_after_the_quill(self):
        # saved while the quill of water drew: loaded, the books cast again once its time is over
        lua, G = world()
        lua.execute(BOOK)
        lua.execute('GlobalsSetValue( "witch_notebook.busy_until", tostring( run_frame() + 600 ) )')
        step(lua, 100)
        reload(lua)
        skip(lua, 480)
        self.assertIsNone(G.click())
        skip(lua, 30)
        self.assertIsNotNone(G.click())
        # a quill's while counted by an older version, far ahead: over
        lua.execute('GlobalsSetValue( "witch_notebook.busy_until", tostring( run_frame() + 300000 ) )')
        skip(lua, 200)
        self.assertIsNotNone(G.click())

    def test_the_knights_come_again(self):
        lua, G = world()
        cast = 'cast_spell( PLAYER, parse_spell_data( "element=fire;form=column;forbidden=true" ), 0, GROUND - 8, 1, 0, 60, GROUND - 8, run_frame(), nil )'
        knights = 'local n = 0 for _, e in pairs( W.entities ) do if e.alive and e.name == "witch_knights_come" then n = n + 1 end end return n'
        lua.execute(cast)
        self.assertEqual(1, lua.execute(knights))
        skip(lua, 3000)
        reload(lua)
        skip(lua, 4000)
        lua.execute(cast)  # 7000 frames since: not yet
        self.assertEqual(1, lua.execute(knights))
        skip(lua, 300)
        lua.execute(cast)
        self.assertEqual(2, lua.execute(knights))
        # their next coming set by an older version, far ahead: they come
        lua.execute('GlobalsSetValue( "witch_notebook.knights_next", tostring( run_frame() + 500000 ) )')
        lua.execute(cast)
        self.assertEqual(3, lua.execute(knights))


if __name__ == "__main__":
    unittest.main()
