"""Recasting, overlapping and ending temporary enchantments."""

import unittest
import xml.etree.ElementTree as ET

from harness import cast_page, freeze_enemies, read_game_file, world_runtime


class EffectLifetimes(unittest.TestCase):
    def setUp(self):
        self.lua = world_runtime()
        self.g = self.lua.globals()
        self.platform = self.g.EntityGetFirstComponent(self.g.PLAYER, "CharacterPlatformingComponent")

    def tearDown(self):
        self.assertEqual([], list(self.g.W.errors.values()))

    def gravity(self):
        return self.g.ComponentGetValue2(self.platform, "pixel_gravity")

    def test_curse_and_earth_sounds_use_the_banks_from_the_game_effects(self):
        played = []
        self.g.GamePlaySound = lambda bank, event, x, y: played.append((bank, event))
        for cue, file in (("curse", "misc/effect_polymorph.xml"), ("earth", "projectiles/deck/crumbling_earth.xml")):
            with self.subTest(cue=cue):
                sound = ET.fromstring(read_game_file("data/entities/" + file)).find("AudioComponent")
                self.g.effect_sound(cue, 1, 2)
                self.assertEqual((sound.get("file"), sound.get("event_root") + "/create"), played[-1])

    def test_phantasmal_fire_has_a_bounded_visible_core_and_flickering_tips(self):
        dots = []
        self.g.fx_dot = lambda x, y, color, *args: dots.append((x, y, color))
        for age in range(60):
            dots.clear()
            self.g.fx_flame_ball(0, 0, 6, age, True, .9)
            self.assertLessEqual(len(dots), 32)
            self.assertTrue(any(y < -5 for _, y, _ in dots))
            self.assertTrue(any(abs(x) < 1 and -2 < y < 0 for x, y, _ in dots))
            self.assertGreater(len({c for _, _, c in dots}), 4)

    def test_sylph_wind_circles_the_boots_above_ground_and_trails_in_flight(self):
        g = self.g
        cd = g.EntityGetFirstComponent(g.PLAYER, "CharacterDataComponent")
        cast_page(self.lua, "sylph_shoes")
        dots = []

        def capture(x, y, *args):
            px, py = g.EntityGetTransform(g.PLAYER)[:2]
            dots.append((x - px, y - py))

        g.fx_dot = capture
        for grounded in (True, False, True):
            g.ComponentSetValue2(cd, "is_on_ground", grounded)
            dots.clear()
            g.simulate(20)
            self.assertEqual(len(dots), 40)
            self.assertTrue(all(abs(x) <= 5 for x, _ in dots))
            if grounded:
                # The player's collision box ends at +2.1, the soles at +2.
                self.assertTrue(all(-2 <= y < 2 for _, y in dots))
            else:
                self.assertTrue(all(4 <= y <= 6 for _, y in dots))

    def reduce(self, id, duration):
        effect = self.g.effect_spawn("held", "shrunk", 0, 0, self.lua.table(
            frames=duration, scale=.5, owner=id, hx=0, hy=0))
        self.g.EntityAddChild(id, effect)
        self.g.simulate(1)
        return effect

    def test_reduction_restores_entity_scaling_and_ignores_new_components(self):
        g = self.g
        id = g.ENEMIES[1]
        g.EntitySetTransform(id, 50, -40, 0, 1.5, 2)
        sprite = g.EntityGetFirstComponent(id, "SpriteComponent")
        box = g.EntityGetFirstComponent(id, "HitboxComponent")
        g.ComponentSetValue2(sprite, "special_scale_x", .9)  # dormant while inheriting the entity scale
        width = g.ComponentGetValue2(box, "aabb_max_x")
        self.reduce(id, 3)
        self.assertTrue(g.ComponentGetValue2(sprite, "has_special_scale"))
        self.assertEqual(.75, g.ComponentGetValue2(sprite, "special_scale_x"))
        self.assertEqual(1, g.ComponentGetValue2(sprite, "special_scale_y"))
        self.assertEqual(width / 2, g.ComponentGetValue2(box, "aabb_max_x"))
        extra = g.EntityAddComponent2(id, "SpriteComponent", self.lua.table())
        extra_box = g.EntityAddComponent2(id, "HitboxComponent", self.lua.table(aabb_max_x=5))
        g.simulate(3)
        self.assertFalse(g.ComponentGetValue2(sprite, "has_special_scale"))
        self.assertEqual(.9, g.ComponentGetValue2(sprite, "special_scale_x"))
        self.assertEqual(width, g.ComponentGetValue2(box, "aabb_max_x"))
        self.assertFalse(g.ComponentGetValue2(extra, "has_special_scale"))
        self.assertEqual(1, g.ComponentGetValue2(extra, "special_scale_x"))
        self.assertEqual(5, g.ComponentGetValue2(extra_box, "aabb_max_x"))

    def test_a_reduction_already_applied_does_not_shrink_again_when_the_clock_restarts(self):
        g = self.g
        enemy = g.ENEMIES[1]
        box = g.EntityGetFirstComponent(enemy, "HitboxComponent")
        width = g.ComponentGetValue2(box, "aabb_max_x")
        self.reduce(enemy, 4)
        g.W.frame = 0
        g.simulate(1)
        self.assertEqual(width / 2, g.ComponentGetValue2(box, "aabb_max_x"))
        g.simulate(4)
        self.assertEqual(width, g.ComponentGetValue2(box, "aabb_max_x"))

    def test_removing_an_active_reduction_undoes_only_its_own_scale(self):
        g = self.g
        enemy = g.ENEMIES[1]
        sprite = g.EntityGetFirstComponent(enemy, "SpriteComponent")
        box = g.EntityGetFirstComponent(enemy, "HitboxComponent")
        width = g.ComponentGetValue2(box, "aabb_max_x")
        first = self.reduce(enemy, 4)
        second = self.reduce(enemy, 8)
        g.EntityKill(first)
        self.assertEqual(.5, g.ComponentGetValue2(sprite, "special_scale_x"))
        self.assertEqual(width / 2, g.ComponentGetValue2(box, "aabb_max_x"))
        g.EntityKill(second)
        self.assertFalse(g.ComponentGetValue2(sprite, "has_special_scale"))
        self.assertEqual(width, g.ComponentGetValue2(box, "aabb_max_x"))
        self.assertFalse(g.EntityGetComponent(enemy, "VariableStorageComponent", "witch_reduction_base"))

    def test_reductions_in_either_order_restore_only_the_original_overrides(self):
        g = self.g
        for id, first, second in ((g.ENEMIES[1], 3, 5), (g.ENEMIES[2], 6, 2)):
            with self.subTest(first=first):
                normal = g.EntityGetFirstComponent(id, "SpriteComponent")
                scaled = g.EntityAddComponent2(id, "SpriteComponent",
                    self.lua.table(has_special_scale=True, special_scale_x=1.25, special_scale_y=.75))
                self.reduce(id, first)
                self.reduce(id, second)
                self.assertEqual(.25, g.ComponentGetValue2(normal, "special_scale_x"))
                g.simulate(2)
                self.assertTrue(g.ComponentGetValue2(normal, "has_special_scale"))
                self.assertEqual(.5, g.ComponentGetValue2(normal, "special_scale_x"))
                self.assertEqual(.625, g.ComponentGetValue2(scaled, "special_scale_x"))
                g.simulate(3)
                self.assertFalse(g.ComponentGetValue2(normal, "has_special_scale"))
                self.assertTrue(g.ComponentGetValue2(scaled, "has_special_scale"))
                self.assertEqual(1.25, g.ComponentGetValue2(scaled, "special_scale_x"))
                self.assertEqual(.75, g.ComponentGetValue2(scaled, "special_scale_y"))
                self.assertNotIn("witch_reduction", g.ComponentGetTags(normal) or "")
                self.assertNotIn("witch_reduction", g.ComponentGetTags(scaled) or "")
                self.assertFalse(g.EntityGetComponent(id, "VariableStorageComponent", "witch_reduction_base"))

    def test_looking_glass_recast_keeps_camera_until_latest_expiry(self):
        g = self.g
        self.lua.execute("""
            function GameSetCameraFree(free) camera_free = free end
            function GameSetCameraPos(x, y) camera_x, camera_y = x,y end
        """)
        gaze = cast_page(self.lua, "looking_glass")
        g.simulate(45)
        self.assertTrue(g.camera_free)
        self.assertEqual(320, g.camera_x)
        second = self.lua.execute("""
            return MANIFESTS.scry({shooter=PLAYER, x=0, y=-40, aim_x=-1, aim_y=0, power=1,
                                   spell={behaviors={}}})[1]
        """)
        self.assertEqual(gaze, second)
        g.simulate(110)
        self.assertTrue(g.camera_free)
        self.assertEqual(-320, g.camera_x)
        self.assertEqual(1, len(g.EntityGetComponent(gaze, "FogOfWarRemoverComponent")))
        g.simulate(41)
        self.assertFalse(g.camera_free)
        self.assertFalse(g.EntityGetIsAlive(gaze))

    def test_old_gaze_yields_to_a_new_cast_and_legacy_flight_gets_cleanup(self):
        g = self.g
        self.lua.execute("function GameSetCameraFree(free) camera_free = free end")
        old = g.effect_spawn("scry", "gaze", 0, 0, self.lua.table(owner=g.PLAYER, frames=3, tx=20, ty=10))
        gaze = cast_page(self.lua, "looking_glass")
        flight = cast_page(self.lua, "pegasus_carriage")
        g.EntityRemoveComponent(flight, g.EntityGetFirstComponent(flight, "LuaComponent", "witch_release"))
        g.simulate(5)
        self.assertFalse(g.EntityGetIsAlive(old))
        self.assertTrue(g.camera_free)
        self.assertEqual(flight, cast_page(self.lua, "pegasus_carriage"))
        g.EntityKill(flight)
        g.EntityKill(gaze)
        self.assertEqual(350, self.gravity())
        self.assertFalse(g.camera_free)

    def test_dispelling_gaze_or_flight_releases_camera_and_gravity(self):
        g = self.g
        self.lua.execute("function GameSetCameraFree(free) camera_free = free end")
        gaze = cast_page(self.lua, "looking_glass")
        flight = cast_page(self.lua, "pegasus_carriage")
        g.simulate(2)
        self.assertTrue(g.camera_free)
        self.assertEqual(105, self.gravity())
        g.EntityKill(gaze)
        g.EntityKill(flight)
        self.assertFalse(g.camera_free)
        self.assertEqual(350, self.gravity())

    def test_pegasus_recast_renews_flight_without_compounding_gravity(self):
        flight = cast_page(self.lua, "pegasus_carriage")
        self.g.effect_set(flight, "frames", 6)
        self.g.simulate(2)
        self.assertEqual(105, self.gravity())
        second = cast_page(self.lua, "pegasus_carriage")
        self.g.simulate(6)
        self.assertEqual(105, self.gravity())
        self.assertTrue(self.g.EntityGetIsAlive(second))
        self.g.effect_set(second, "frames", self.g.effect_age(self.g.effect_params(second)))
        self.g.simulate(1)
        self.assertEqual(350, self.gravity())

    def test_pegasus_retains_the_longer_duration_even_before_its_first_frame(self):
        flight = cast_page(self.lua, "pegasus_carriage")
        self.g.effect_set(flight, "frames", 5000)
        cast_page(self.lua, "pegasus_carriage")
        self.g.simulate(1)
        self.assertEqual(5000, self.g.effect_params(flight).frames)
        self.assertEqual(105, self.gravity())

    def test_pegasus_restores_inverted_gravity_on_the_actual_parent(self):
        self.g.ComponentSetValue2(self.platform, "pixel_gravity", -250)
        flight = cast_page(self.lua, "pegasus_carriage")
        self.g.effect_set(flight, "frames", 3)
        self.g.simulate(1)
        self.assertEqual(-75, self.gravity())
        self.g.effect_set(flight, "owner", self.g.ENEMIES[1])  # stale ID after a load
        self.g.simulate(3)
        self.assertEqual(-250, self.gravity())

    def test_pegasus_does_not_overwrite_a_later_change_to_gravity(self):
        flight = cast_page(self.lua, "pegasus_carriage")
        self.g.effect_set(flight, "frames", 3)
        self.g.simulate(1)
        self.g.ComponentSetValue2(self.platform, "pixel_gravity", 50)
        self.g.simulate(3)
        self.assertEqual(50, self.gravity())

    def test_pennant_flies_as_a_continuous_strip_toward_the_body(self):
        g = self.g
        freeze_enemies(self.lua, ((120, -40), (250, -80), (270, -80)))
        # Spearbot spans 30 pixels, with its feet near its entity origin.
        box = g.EntityGetFirstComponent(g.ENEMIES[1], "HitboxComponent")
        g.ComponentSetValue2(box, "aabb_min_y", -28)
        cast_page(self.lua, "capture_pennant", 120, -40)
        points = []
        g.fx_dot = lambda x, y, *args: points.append((x, y))
        for _ in range(21):
            points.clear()
            g.simulate(1)
        self.assertGreater(points[0][0] - points[-1][0], 95)
        self.assertLess(abs(points[0][1] + 53), 4)
        for (x, y), (px, py) in zip(points, points[1:]):
            self.assertLessEqual((x - px) ** 2 + (y - py) ** 2, 1.00001)
        self.assertLess(len(points), 170)

    def test_pennant_wrap_tracks_a_changing_hitbox_and_draws_behind_the_creature(self):
        g = self.g
        enemy = g.ENEMIES[1]
        box = g.EntityGetFirstComponent(enemy, "HitboxComponent")
        g.ComponentSetValue2(box, "aabb_min_x", -10)
        g.ComponentSetValue2(box, "aabb_max_x", 10)
        g.ComponentSetValue2(box, "aabb_min_y", -28)
        x, y = g.EntityGetTransform(enemy)[:2]
        g.hold_creature(enemy, 80, "ribbon")
        g.simulate(22)
        points = []

        def capture(px, py, color, vx, vy, life, gravity=None, front=None):
            if front is not None:
                points.append((px - x, py - y, front))

        g.fx_dot = capture
        for factor in (1, .5, 1):
            if factor == .5:
                self.reduce(enemy, 3)
            points.clear()
            g.simulate(1)
            self.assertEqual({False, True}, {front for _, _, front in points})
            self.assertLessEqual(len(points), 120)
            self.assertAlmostEqual(max(px for px, _, _ in points), 10 * factor + 2, delta=.15)
            center = (points[0][1] + points[-1][1]) / 2
            self.assertAlmostEqual(center, -13 * factor, delta=1.6)
            if factor == .5:
                g.simulate(3)

    def test_binding_particles_follow_the_center_of_a_tall_offset_body(self):
        g = self.g
        freeze_enemies(self.lua, ((120, -40), (250, -80), (270, -80)))
        enemy = g.ENEMIES[1]
        box = g.EntityGetFirstComponent(enemy, "HitboxComponent")
        for field, value in (("min_x", -4), ("max_x", 8), ("min_y", -28), ("max_y", 2)):
            g.ComponentSetValue2(box, "aabb_" + field, value)
        x, y = g.EntityGetTransform(enemy)[:2]
        points = []
        g.fx_dot = lambda px, py, *args: points.append((px - x - 2, py - y + 13))
        for mode in ("time", "wax", "water", "sand"):
            points.clear()
            g.hold_creature(enemy, 1, mode)
            g.simulate(1)
            if mode == "sand":
                self.assertEqual(len(points), 5)
                self.assertTrue(all(abs(px) <= 11 and abs(py) <= 16 for px, py in points))
            else:
                # The twelve clock marks, the golden wax impression, or the water rim without the rising bubble.
                ring = {"time": points[:12], "wax": points[-8:], "water": points[:-1]}[mode]
                self.assertGreaterEqual(len(ring), 8)
                self.assertAlmostEqual(sum(px for px, _ in ring), 0)
                self.assertAlmostEqual(sum(py for _, py in ring), 0)
                if mode == "water":
                    self.assertGreater(ring[0][0], (6 ** 2 + 15 ** 2) ** .5)
            g.simulate(1)

    def test_holding_a_creature_preserves_its_orientation_and_scale(self):
        g = self.g
        id = g.ENEMIES[1]
        g.EntitySetTransform(id, 50, -40, .5, -1.5, 2)
        g.hold_creature(id, 3, "ribbon")
        g.simulate(3)
        self.assertEqual((50, -40, .5, -1.5, 2), g.EntityGetTransform(id))

    def test_breaking_only_the_last_hold_wakes_the_creature(self):
        g = self.g
        enemy = g.ENEMIES[1]
        ai = g.EntityGetFirstComponent(enemy, "AnimalAIComponent")
        dormant = g.EntityAddComponent2(enemy, "AnimalAIComponent", self.lua.table())
        g.EntitySetComponentIsEnabled(enemy, dormant, False)
        first = g.hold_creature(enemy, 10, "ribbon")
        last = g.hold_creature(enemy, 10, "time")
        g.simulate(2)
        g.EntityKill(first)
        self.assertFalse(g.ComponentGetIsEnabled(ai))
        g.EntityKill(last)
        self.assertTrue(g.ComponentGetIsEnabled(ai))
        self.assertFalse(g.ComponentHasTag(ai, "witch_disabled_by_hold"))
        self.assertFalse(g.ComponentGetIsEnabled(dormant))

    def test_only_the_last_hold_wakes_the_creature(self):
        id = self.g.ENEMIES[1]
        ai = self.g.EntityGetFirstComponent(id, "AnimalAIComponent")
        controls = self.g.EntityAddComponent2(id, "ControlsComponent", self.lua.table())
        self.g.hold_creature(id, 3, "ribbon")
        self.g.hold_creature(id, 8, "sand")
        self.g.hold_creature(id, 8, "time")
        self.g.simulate(4)
        self.assertFalse(self.g.ComponentGetIsEnabled(ai))
        self.assertFalse(self.g.ComponentGetIsEnabled(controls))
        self.g.simulate(5)
        self.assertTrue(self.g.ComponentGetIsEnabled(ai))
        self.assertTrue(self.g.ComponentGetIsEnabled(controls))
        self.assertFalse(self.g.ComponentHasTag(ai, "witch_disabled_by_hold"))

    def test_replacing_a_hold_keeps_disabled_components_and_player_controls_untouched(self):
        id = self.g.ENEMIES[1]
        active = self.g.EntityGetFirstComponent(id, "AnimalAIComponent")
        dormant = self.g.EntityAddComponent2(id, "AnimalAIComponent", self.lua.table())
        self.g.EntitySetComponentIsEnabled(id, dormant, False)
        self.g.hold_creature(id, 2, "water")
        self.g.hold_creature(self.g.PLAYER, 4, "sand")
        self.g.simulate(2)
        self.assertTrue(self.g.EntityGetFirstComponent(self.g.PLAYER, "ControlsComponent"))
        self.g.hold_creature(id, 4, "water")
        self.g.simulate(3)
        self.assertFalse(self.g.ComponentGetIsEnabled(active))
        self.g.simulate(2)
        self.assertTrue(self.g.ComponentGetIsEnabled(active))
        self.assertFalse(self.g.ComponentGetIsEnabled(dormant))

    def test_the_hold_stays_on_its_parent_when_saved_ids_change(self):
        id, other = self.g.ENEMIES[1], self.g.ENEMIES[2]
        ai = self.g.EntityGetFirstComponent(id, "AnimalAIComponent")
        hold = self.g.hold_creature(id, 3, "ribbon")
        self.g.simulate(1)
        self.g.effect_set(hold, "owner", other)
        self.g.simulate(3)
        self.assertTrue(self.g.ComponentGetIsEnabled(ai))
        self.assertNotEqual(self.g.EntityGetTransform(id)[0], self.g.EntityGetTransform(other)[0])

    def test_multiple_time_holds_share_the_longest_remaining_duration(self):
        id = self.g.ENEMIES[1]
        ai = self.g.EntityGetFirstComponent(id, "AnimalAIComponent")
        self.g.hold_creature(id, 4, "time")
        self.g.simulate(2)
        self.g.hold_creature(id, 8, "time")
        self.g.simulate(2)
        self.g.hold_creature(id, 1, "time")
        self.g.simulate(5)
        self.assertFalse(self.g.ComponentGetIsEnabled(ai))
        self.g.simulate(1)
        self.assertTrue(self.g.ComponentGetIsEnabled(ai))


class TimeStop(unittest.TestCase):
    def setUp(self):
        self.lua = world_runtime()
        self.g = self.lua.globals()
        self.shot = self.g.EntityGetWithTag("projectile")[1]
        self.g.EntitySetTransform(self.shot, 80, -40)
        self.proj = self.g.EntityGetFirstComponent(self.shot, "ProjectileComponent")
        self.vel = self.g.EntityGetFirstComponent(self.shot, "VelocityComponent")

    def tearDown(self):
        self.assertEqual([], list(self.g.W.errors.values()))

    def stop(self, frames):
        effect = cast_page(self.lua, "time_stop", 80, -40)
        self.g.effect_set(effect, "frames", frames)
        return effect

    def check_after(self, frames, lifetime, velocity):
        self.g.simulate(frames)
        self.assertEqual(lifetime, self.g.ComponentGetValue2(self.proj, "lifetime"))
        self.assertEqual(velocity, self.g.ComponentGetValue2(self.vel, "mVelocity"))

    def test_removing_the_clock_early_releases_the_projectile(self):
        circle = self.stop(8)
        self.check_after(2, 500, (0, 0))
        self.g.EntityKill(circle)
        self.g.EntityKill(self.g.EntityGetAllChildren(self.shot)[1])
        self.check_after(1, 499, (-60, 0))

    def test_intersecting_circles_pause_once_and_release_once(self):
        self.stop(6)
        self.check_after(2, 500, (0, 0))
        self.stop(9)
        self.check_after(4, 500, (0, 0))
        self.check_after(5, 500, (0, 0))
        self.check_after(1, 499, (-60, 0))
        self.assertEqual(0, len(self.g.EntityGetAllChildren(self.shot)))

    def test_a_moving_circle_cannot_strand_a_shot(self):
        self.g.ComponentSetValue2(self.vel, "mVelocity", -58.25, 30)
        circle = self.stop(5)
        self.check_after(2, 500, (0, 0))
        self.g.EntitySetTransform(circle, 600, 150)
        self.check_after(3, 500, (0, 0))
        self.check_after(1, 499, (-58.25, 30))

    def test_unlimited_lifetime_stays_unlimited(self):
        self.g.ComponentSetValue2(self.proj, "lifetime", -1)
        self.stop(5)
        self.check_after(5, -1, (0, 0))
        self.check_after(1, -1, (-60, 0))
        self.assertTrue(self.g.EntityGetIsAlive(self.shot))

    def test_own_shots_keep_flying(self):
        self.g.ComponentSetValue2(self.proj, "mWhoShot", self.g.PLAYER)
        self.stop(4)
        self.check_after(4, 496, (-60, 0))

    def test_a_saved_shot_with_the_legacy_marker_can_resume(self):
        self.g.ComponentSetValue2(self.vel, "mVelocity", 0, 0)
        self.g.EntityAddComponent2(self.shot, "VariableStorageComponent",
                                   self.lua.table(name="witch_stopped", value_string="0.125,-90"))
        self.stop(2)
        self.check_after(3, 499, (0.125, -90))
