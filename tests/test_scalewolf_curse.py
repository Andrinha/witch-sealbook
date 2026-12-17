"""The curse and its counterspell must refer to the same polymorph."""
import unittest

from harness import cast_page, freeze_enemies, world_runtime


class ScalewolfCurse(unittest.TestCase):
    def setUp(self):
        self.lua = world_runtime()
        self.g = self.lua.globals()
        freeze_enemies(self.lua, ((25, -40), (185, -40), (340, -40)))
        # Expose the GameEffectComponent loaded from XML as the game does.
        # The engine itself handles the change of body and its reversal.
        self.lua.execute("""
            function GameGetGameEffect(id, name)
                for _, child in ipairs(EntityGetAllChildren(id) or {}) do
                    local c = EntityGetFirstComponent(child, "GameEffectComponent")
                    if c and ComponentGetValue2(c, "effect") == name then return c end
                end
                return 0
            end
        """)

    def tearDown(self):
        self.assertEqual([], list(self.g.W.errors.values()))

    def curse(self, i):
        g = self.g
        enemy = g.ENEMIES[i]
        cast_page(self.lua, "scalewolf_curse", *g.EntityGetTransform(enemy)[:2])
        g.simulate(2)
        self.assertTrue(g.EntityGetIsAlive(enemy), "deleting the original creature makes the curse irreversible")
        return g.GameGetGameEffect(enemy, "POLYMORPH")

    def test_anti_curse_can_break_the_permanent_wolf_transformation_in_reach(self):
        g = self.g
        near, far = self.curse(1), self.curse(2)
        for c in (near, far):
            self.assertTrue(c)
            self.assertEqual("data/entities/animals/wolf.xml", g.ComponentGetValue2(c, "polymorph_target"))
            self.assertEqual(-1, g.ComponentGetValue2(c, "frames"))
        self.assertNotIn("data/entities/animals/wolf.xml", list(g.W.made.values()))
        cast_page(self.lua, "anti_scalewolf")
        g.simulate(2)
        self.assertEqual(1, g.ComponentGetValue2(near, "frames"))
        self.assertEqual(-1, g.ComponentGetValue2(far, "frames"))

    def test_a_second_curse_does_not_bury_the_original_under_another_wolf(self):
        g = self.g
        original = self.curse(1)
        self.assertTrue(original)
        self.assertEqual(original, self.curse(1))
        children = g.EntityGetAllChildren(g.ENEMIES[1])
        self.assertEqual(1, sum(bool(g.EntityGetFirstComponent(c, "GameEffectComponent")) for c in children.values()))

    def test_bosses_are_still_immune(self):
        self.g.EntityAddTag(self.g.ENEMIES[1], "boss")
        self.assertFalse(self.curse(1))


if __name__ == "__main__":
    unittest.main()
