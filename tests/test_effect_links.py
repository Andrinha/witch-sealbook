"""Saved spell links must survive entity renumbering without targeting a stranger."""

import unittest

from harness import cast_page, freeze_enemies, world_runtime


class EffectLinks(unittest.TestCase):
    def setUp(self):
        self.lua = world_runtime()
        self.g = self.lua.globals()

    def tearDown(self):
        self.assertEqual([], list(self.g.W.errors.values()))

    def swap_ids(self, first, second):
        """Two entities come back from a save under each other's IDs."""
        self.lua.execute("""
            local a, b = ...
            W.entities[a], W.entities[b] = W.entities[b], W.entities[a]
            for _, id in ipairs({a, b}) do
                local actor = W.entities[id]
                actor.id = id
                for _, c in ipairs(actor.comps) do W.comps[c].entity = id end
                for _, child in ipairs(actor.children) do W.entities[child].parent = id end
            end
        """, first, second)

    def swap_enemy_ids(self):
        enemies = self.g.ENEMIES
        self.swap_ids(enemies[1], enemies[2])
        enemies[1], enemies[2] = enemies[2], enemies[1]

    def test_tracer_marks_stay_together_after_the_caster_changes_id(self):
        from test_light_spells import item
        g = self.g
        a = item(self.lua, "first", -80, -40)
        b = item(self.lua, "next", -150, -40)
        c = item(self.lua, "third", -220, -40)
        tracer = cast_page(self.lua, "light_tracer", -80)
        self.swap_ids(g.PLAYER, g.ENEMIES[1])
        g.PLAYER, g.ENEMIES[1] = g.ENEMIES[1], g.PLAYER
        self.assertEqual(tracer, cast_page(self.lua, "light_tracer", -150))
        self.assertEqual(g.effect_params(a).witch_fragment_group, g.effect_params(b).witch_fragment_group)
        # A different caster with the original ID must start a separate set.
        g.PLAYER = g.ENEMIES[1]
        self.assertNotEqual(tracer, cast_page(self.lua, "light_tracer", -220))
        self.assertNotEqual(g.effect_params(a).witch_fragment_group, g.effect_params(c).witch_fragment_group)

    def test_legacy_tracer_renews_a_live_set_after_loading(self):
        from test_light_spells import item
        a = item(self.lua, "first", -80, -40, "caster:999")
        b = item(self.lua, "next", -150, -40)
        tracer = cast_page(self.lua, "light_tracer", -80)
        self.assertEqual(tracer, cast_page(self.lua, "light_tracer", -150))
        self.assertEqual(self.g.effect_params(a).witch_fragment_group, self.g.effect_params(b).witch_fragment_group)

    def test_spiraling_flame_requires_the_original_book_after_loading(self):
        from test_spiraling_flame import book_cast
        self.check_held_book(book_cast(self.lua))

    def test_watershot_requires_the_original_book_after_loading(self):
        from test_watershot import book_pour
        self.check_held_book(book_pour(self.lua))

    def check_held_book(self, stream):
        g = self.g
        book, other = g.BOOK_ITEM, g.EntityCreateNew("unrelated item")
        g.EntityAddChild(g.PLAYER, other)
        self.swap_ids(book, other)
        g.ComponentSetValue2(g.INV, "mActiveItem", other)
        g.simulate(1)
        self.assertTrue(g.EntityGetIsAlive(stream))
        self.assertEqual(other, g.effect_params(stream).channel_book)
        g.EntityKill(other)
        g.ComponentSetValue2(g.INV, "mActiveItem", book)
        g.simulate(1)
        self.assertFalse(g.EntityGetIsAlive(stream))

    def test_labyrinth_only_returns_the_creature_that_was_inside(self):
        g = self.g
        freeze_enemies(self.lua, ((120, -33), (270, -33), (400, -33)))
        maze = cast_page(self.lua, "dragons_labyrinth", 120, -33)
        g.simulate(1)
        radius = g.effect_params(maze).r
        self.swap_enemy_ids()
        for i in (1, 2):
            g.EntitySetTransform(g.ENEMIES[i], 120 + radius + 5, -33)
        g.simulate(1)
        self.assertAlmostEqual(120 - radius + 4, g.EntityGetTransform(g.ENEMIES[1])[0])
        self.assertAlmostEqual(120 + radius + 5, g.EntityGetTransform(g.ENEMIES[2])[0])

    def test_a_wave_cannot_hit_the_same_creature_twice_after_loading(self):
        g = self.g
        freeze_enemies(self.lua, ((120, -33), (270, -33), (400, -33)))
        g.effect_spawn("nova", "nova", 120, -33, self.lua.table_from(
            {"owner": g.PLAYER, "element": "fire", "grow": 30, "r": 45}))
        g.simulate(1)
        initial = g.W.damage
        self.assertGreater(initial, 0)
        self.swap_enemy_ids()
        g.simulate(1)
        self.assertEqual(initial, g.W.damage)
        g.EntitySetTransform(g.ENEMIES[2], 123, -33)
        g.simulate(1)
        self.assertAlmostEqual(2 * initial, g.W.damage)

    def test_memory_erasure_smoke_stays_with_the_enchanted_creature(self):
        g = self.g
        freeze_enemies(self.lua, ((120, -33), (270, -33), (400, -33)))
        g.effect_spawn("zone", "oblivion", 120, -33, self.lua.table_from(
            {"owner": g.PLAYER, "r": 70, "hold": 90, "frames": 90}))
        g.simulate(1)
        self.swap_enemy_ids()
        g.simulate(35)
        self.lua.execute("drawn = {}; function fx_dot(x, y) drawn[#drawn + 1] = {x, y} end")
        g.simulate(1)
        self.assertEqual(1, len(g.drawn))
        self.assertAlmostEqual(120, g.drawn[1][1], delta=3)
        self.assertEqual(-47, g.drawn[1][2])

    def test_a_protective_aura_cannot_follow_a_stranger_with_the_casters_old_id(self):
        g = self.g
        freeze_enemies(self.lua, ((120, -33), (190, -38), (210, -44)))
        aura = cast_page(self.lua, "mirror")
        g.effect_set(aura, "owner", g.ENEMIES[1])
        g.simulate(1)
        self.assertEqual(g.PLAYER, g.effect_params(aura).owner)
        self.assertEqual(g.EntityGetTransform(g.PLAYER)[0], g.EntityGetTransform(aura)[0])
        # A second aura on the same player must reuse the stable key.
        ward = cast_page(self.lua, "rainwarding")
        self.assertTrue(g.effect_params(ward).owner_key)
        self.assertEqual(g.effect_params(aura).owner_key, g.effect_params(ward).owner_key)
        self.assertEqual(1, len(g.EntityGetComponentIncludingDisabled(g.PLAYER, "VariableStorageComponent", "witch_effect_link")))

    def test_lost_owner_is_never_replaced_by_an_unrelated_live_creature(self):
        g = self.g
        aura = cast_page(self.lua, "rainwarding")
        g.effect_set(aura, "owner", g.ENEMIES[1])
        g.EntityKill(g.PLAYER)
        g.simulate(1)
        self.assertFalse(g.EntityGetIsAlive(aura))

    def test_capture_pennant_tracks_the_original_creature_or_no_one(self):
        g = self.g
        freeze_enemies(self.lua, ((120, -33), (190, -38), (210, -44)))
        a = cast_page(self.lua, "capture_pennant", 120, -33)
        g.effect_set(a, "target", g.ENEMIES[2])
        self.assertEqual(g.ENEMIES[1], g.effect_params(a).target)
        g.EntityKill(g.ENEMIES[1])
        g.effect_set(a, "target", g.ENEMIES[2])
        self.assertEqual(0, g.effect_params(a).target)

    def test_envelopment_keeps_the_caster_and_victim_separate(self):
        g = self.g
        a = g.effect_spawn("orbit", "envelop", 0, 0, self.lua.table_from(
            {"owner": g.ENEMIES[2], "caster": g.PLAYER, "element": "light", "frames": 45}))
        g.effect_set(a, "owner", g.PLAYER)
        g.effect_set(a, "caster", g.ENEMIES[2])
        params = g.effect_params(a)
        self.assertEqual((g.ENEMIES[2], g.PLAYER), (params.owner, params.caster))

    def test_magic_cookpot_never_pours_the_snapshot_into_another_flask(self):
        g = self.g
        self.lua.execute("pours = {}; function AddMaterialInventoryMaterial(id, m, n) pours[id] = n end")
        pot = cast_page(self.lua, "magic_cookpot")
        g.simulate(1)
        flask, empty = g.INVENTORY[1], g.INVENTORY[2]
        self.assertEqual(flask, g.effect_params(pot).item)
        content = g.EntityGetFirstComponentIncludingDisabled(flask, "MaterialInventoryComponent")
        g.ComponentSetValue2(content, "count_per_material_type", self.lua.table_from({4: 250}))
        g.effect_set(pot, "item", empty)
        g.simulate(3)
        self.assertEqual({flask: 500}, dict(g.pours))

    def test_an_old_pending_window_id_cannot_turn_a_creature_into_a_portal(self):
        other = self.g.ENEMIES[1]
        self.g.GlobalsSetValue("witch_notebook.window", str(other))
        a = cast_page(self.lua, "windowway", 80, -40)
        self.assertIsNone(self.g.effect_params(a).partner)
        self.assertIsNone(self.g.effect_params(other).partner)
        b = cast_page(self.lua, "windowway", -90, -40)
        self.assertEqual(b, self.g.effect_params(a).partner)
        self.assertEqual(a, self.g.effect_params(b).partner)

    def test_standing_in_a_window_is_one_crossing_until_the_creature_leaves(self):
        g = self.g
        g.EntityRemoveComponent(g.PLAYER, g.EntityGetFirstComponent(g.PLAYER, "CharacterDataComponent"))
        cast_page(self.lua, "windowway", 80, -40)
        cast_page(self.lua, "windowway", -90, -40)
        g.EntitySetTransform(g.PLAYER, 80, -40, .75, -1.25, .6)
        g.simulate(75)
        self.assertEqual((-90, -40, .75, -1.25, .6), g.EntityGetTransform(g.PLAYER))
        self.reload_windows()
        g.simulate(1)
        self.assertEqual(-90, g.EntityGetTransform(g.PLAYER)[0])
        g.EntitySetTransform(g.PLAYER, -65, -40)
        g.simulate(2)
        g.EntitySetTransform(g.PLAYER, -90, -40)
        g.simulate(1)
        self.assertEqual(80, g.EntityGetTransform(g.PLAYER)[0])

    def reload_windows(self):
        self.lua.execute("""
            run_clock_update()
            W.frame = 1
            run_clock_update()
            W.frame = 0 -- simulate() increments first, so the first update runs on frame 1
            PORTAL_COOLDOWN = nil
            EFFECT_MODES.portal = nil
            dofile("mods/witch_notebook/files/effects/portal.lua")
        """)

    def test_a_window_cooldown_stays_with_its_traveller_after_loading(self):
        g = self.g
        freeze_enemies(self.lua, ((80, -40), (280, -40), (380, -40)))
        cast_page(self.lua, "windowway", 80, -40)
        cast_page(self.lua, "windowway", -90, -40)
        g.simulate(1)
        self.assertEqual(-90, g.EntityGetTransform(g.ENEMIES[1])[0])
        self.swap_enemy_ids()
        self.reload_windows()
        g.EntitySetTransform(g.ENEMIES[2], 80, -40)
        g.simulate(1)
        for i in (1, 2):
            self.assertEqual(-90, g.EntityGetTransform(g.ENEMIES[i])[0])

    def test_handheld_windows_forget_expired_cooldowns(self):
        g = self.g
        cast_page(self.lua, "handheld_windowway", 95, -44)
        shots = []
        for i in range(40):
            shot = g.EntityCreateNew("shot")
            g.EntityAddTag(shot, "projectile")
            g.EntitySetTransform(shot, 15, -44, .25, 1.5, 2)
            shots.append(shot)
        g.simulate(1)
        self.assertEqual((96, -44, .25, 1.5, 2), g.EntityGetTransform(shots[0]))  # one pixel off-center
        self.reload_windows()
        g.simulate(12)
        self.assertEqual(96, g.EntityGetTransform(shots[0])[0])
        for shot in shots:
            saved = g.EntityGetComponentIncludingDisabled(shot, "VariableStorageComponent", "witch_window_ready")
            self.assertEqual(1, len(saved))
        for shot in shots:
            g.EntityKill(shot)
        g.simulate(65)
        self.assertFalse(g.PORTAL_COOLDOWN and any(g.PORTAL_COOLDOWN[shot] for shot in shots))

    def test_a_slain_double_does_not_leave_its_trail_in_the_shared_vm(self):
        g = self.g
        for _ in range(10):
            double = cast_page(self.lua, "smokesculpture")
            g.simulate(2)
            g.EntityKill(double)
        last = cast_page(self.lua, "smokesculpture")
        g.simulate(1)
        self.assertEqual([last], list(g.TRAILS.keys()))
        self.assertEqual(1, len(g.TRAILS[last]))

    def test_a_lost_window_does_not_consume_the_next_cast(self):
        a = cast_page(self.lua, "windowway", 80, -40)
        self.g.EntityKill(a)
        b = cast_page(self.lua, "windowway", -90, -40)
        self.assertIsNone(self.g.effect_params(b).partner)
        c = cast_page(self.lua, "windowway", -40, -40)
        self.assertEqual(c, self.g.effect_params(b).partner)

    def test_windows_recover_the_correct_pair_even_if_another_window_has_the_old_id(self):
        a = cast_page(self.lua, "windowway", 80, -40)
        b = cast_page(self.lua, "windowway", -90, -40)
        c = cast_page(self.lua, "windowway", 130, -40)
        cast_page(self.lua, "windowway", -150, -40)
        self.g.effect_set(a, "partner", c)
        self.g.effect_set(b, "partner", self.g.ENEMIES[1])
        self.g.EntitySetTransform(self.g.PLAYER, 80, -40)
        self.g.simulate(1)
        self.assertEqual(b, self.g.effect_params(a).partner)
        self.assertEqual(a, self.g.effect_params(b).partner)
        self.assertEqual(-90, self.g.EntityGetTransform(self.g.PLAYER)[0])

    def test_an_intact_legacy_pair_is_upgraded_and_a_broken_pair_is_ignored(self):
        spawn = self.g.effect_spawn
        a = spawn("portal", "window", 80, -40, self.lua.table(frames=40, element="light"))
        b = spawn("portal", "window", -90, -40, self.lua.table(frames=40, element="light"))
        self.g.effect_set(a, "partner", b)
        self.g.EntitySetTransform(self.g.PLAYER, 80, -40)
        self.g.simulate(1)
        self.assertEqual(80, self.g.EntityGetTransform(self.g.PLAYER)[0])
        self.g.effect_set(b, "partner", a)
        self.g.simulate(1)
        self.assertEqual(-90, self.g.EntityGetTransform(self.g.PLAYER)[0])
        self.assertEqual(self.g.effect_link(b), self.g.effect_params(a).partner_key)

    def test_handheld_windows_also_recover_their_partner(self):
        a = cast_page(self.lua, "handheld_windowway", 95, -44)
        b = self.g.effect_params(a).partner
        self.g.effect_set(a, "partner", self.g.ENEMIES[1])
        shot = self.g.EntityGetWithTag("projectile")[1]
        self.g.EntitySetTransform(shot, 15, -44)
        self.g.simulate(1)
        self.assertEqual(b, self.g.effect_params(a).partner)
        self.assertAlmostEqual(95, self.g.EntityGetTransform(shot)[0], delta=2)

    def test_a_caged_enemy_is_bound_to_the_actual_sphere(self):
        freeze_enemies(self.lua, ((150, -20),))
        cage = cast_page(self.lua, "water_cage", 150, -20)
        self.g.simulate(2)
        hold = self.g.held_as(self.g.ENEMIES[1], "water")
        self.g.effect_set(hold, "cage", self.g.ENEMIES[2])
        self.g.simulate(1)
        self.assertEqual(cage, self.g.effect_params(hold).cage)
        self.g.EntityKill(cage)
        self.g.simulate(1)
        self.assertFalse(self.g.EntityGetIsAlive(hold))

    def test_only_the_casters_newest_living_cloak_directs_a_spell(self):
        first = cast_page(self.lua, "sasaran_cloak")
        self.g.simulate(3)
        second = cast_page(self.lua, "sasaran_cloak")
        self.g.effect_set(second, "frames", 4)
        self.g.simulate(1)
        self.assertEqual(second, self.g.effect_remote(self.g.PLAYER))
        self.assertIsNone(self.g.effect_remote(self.g.ENEMIES[1]))
        self.g.simulate(4)
        self.assertEqual(first, self.g.effect_remote(self.g.PLAYER))

    def test_a_cloak_follows_its_parent_even_with_a_stale_saved_owner(self):
        cloak = cast_page(self.lua, "sasaran_cloak")
        self.g.effect_set(cloak, "owner", self.g.ENEMIES[1])
        self.g.simulate(30)
        self.assertEqual(cloak, self.g.effect_remote(self.g.PLAYER))
        self.assertGreater(self.g.EntityGetTransform(cloak)[0], 100)

    def rewind(self):
        freeze_enemies(self.lua, ((60, -30), (400, -30), (450, -30)))
        clock = cast_page(self.lua, "leech_counterclock", 80, -30)
        self.g.effect_set(clock, "frames", 30)
        return clock, self.g.ENEMIES[1]

    def reload_zone(self):
        self.lua.execute('''
            REWIND = nil
            EFFECT_MODES.zone = nil
            dofile("mods/witch_notebook/files/effects/zone.lua")
        ''')

    def test_counterclock_keeps_the_path_across_reload_and_id_changes(self):
        clock, enemy = self.rewind()
        for n in range(18):
            self.g.EntitySetTransform(enemy, 60 + n, -30.5)
            self.g.simulate(1)
            if n == 7:
                self.reload_zone()
        path = self.g.EntityGetAllChildren(enemy, "witch_rewind_path")[1]
        self.g.effect_set(path, "source", self.g.ENEMIES[2])
        self.reload_zone()
        for x in (75, 75, 72, 72, 69, 69, 66, 66, 63, 63, 60, 60):
            self.g.simulate(1)
            self.assertEqual((x, -30.5), self.g.EntityGetTransform(enemy)[:2])
        self.g.simulate(1)
        self.assertFalse(self.g.EntityGetIsAlive(clock))
        self.assertFalse(self.g.EntityGetIsAlive(path))

    def test_counterclock_skips_time_outside_the_circle_and_does_not_outlive_its_source(self):
        clock, enemy = self.rewind()
        for x in (60, 65, 70, 75, 350, 85):
            self.g.EntitySetTransform(enemy, x, -30)
            self.g.simulate(3)
        self.g.simulate(2)
        self.assertEqual(85, self.g.EntityGetTransform(enemy)[0])
        self.g.EntitySetTransform(enemy, 88, -30)
        self.g.simulate(2)
        self.assertEqual(88, self.g.EntityGetTransform(enemy)[0])
        self.g.simulate(1)
        self.assertEqual(75, self.g.EntityGetTransform(enemy)[0])
        self.g.EntityKill(clock)
        self.g.simulate(6)
        self.assertEqual(75, self.g.EntityGetTransform(enemy)[0])
        self.assertEqual(0, len(self.g.EntityGetAllChildren(enemy, "witch_rewind_path")))
