"""Resonances (files/resonances.lua, files/resonance_cast.lua): seals whose element, form and signs together make something
of their own. Each resonance's recipe resonates and keeps the signs it is made of; a wiki's seal never resonates; the
summary and the notes name it; and in the small world each does what its notes say.

python tests/test_resonances.py
"""
import math
import unittest

from harness import WORLD_FILES, bare_world, load_mod, read_mod_file

FORMS = {  # the Test Book's forms as signs: (sign, inverted) pairs
    "Splash": [],
    "Column": [("column", False)] * 2,
    "Orb": [("levitation", False)] * 2 + [("column", False)],
    "Hanging": [("levitation", False)] * 2,
    "Wave": [("dispersion", False)] * 2,
    "Field": [("dispersion", False), ("stability", False)],
    "Rain": [],
    "Ring": [("regions", False), ("regions", True), ("regions", False), ("regions", True)],
}
SIGILS = {"fire": "fire", "water": "water", "wind": "wind", "earth": "earth", "light": "light", "crystal": "crystal",
          "flicker": "flicker", "sand": "sand", "thunder": "lightning"}


def world():
    lua = bare_world(WORLD_FILES + ["files/carriers.lua"])
    lua.execute("carriers_create()")
    return lua


def tree(lua, sigils, signs, turn=0.0, frame=None):
    """a seal tree as parse_seal returns it: the sigils in the middle, the signs (key, inverted) evenly round the ring, the
    signs of form turned sideways by 'turn'"""
    syms = [lua.table_from({"kind": "sigil", "key": k, "angle": 0, "dist": 0.05, "size": 0.45, "score": 0.9, "inverted": False})
            for k in sigils]
    n = len(signs)
    for i, (k, inverted) in enumerate(signs):
        a = 2 * math.pi * i / max(n, 1)
        t = turn if k in ("column", "levitation", "regions", "pull") else 0.0
        syms.append(lua.table_from({"kind": "sign", "key": k, "angle": a, "dist": 0.7, "size": 0.25, "score": 0.9,
                                    "inverted": inverted, "turn": t, "dir": a - math.pi + (math.pi if inverted else 0) + t}))
    frames = lua.table_from([lua.table_from({"key": frame, "score": 0.9, "size": 0.95})]) if frame else lua.table()
    return lua.table_from({"ring": lua.table_from({"x": 0, "y": 0, "r": 70, "roundness": 0.0}), "symbols": lua.table_from(syms),
                           "layers": lua.table(), "frames": frames, "subs": lua.table(), "links": lua.table(), "glaives": 0})


def recipe_seal(lua, r, element=None):
    """the seal of a resonance's recipe in its first form, drawn round the element's sigil"""
    recipe = r["recipe"]
    form = list(recipe["forms"].values())[0]
    signs = list(FORMS[form])
    for key in recipe["signs"].values():
        signs += [(key.rstrip("~"), key.endswith("~"))] * 2
    element = element or recipe["element"] or "fire"
    turn = math.radians(45) if recipe["turned"] else 0.0
    return tree(lua, [SIGILS.get(element, element)], signs, turn, "rain" if form == "Rain" else None)


def compiled(lua, seal):
    res = lua.eval("compile_spell")(seal)
    spell = res[0] if isinstance(res, tuple) else res
    assert spell, res
    return spell


class Recipes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lua = world()
        cls.resonances = list(cls.lua.eval("RESONANCES").values())

    def test_every_recipe_resonates(self):
        wrong = []
        for r in self.resonances:
            spell = compiled(self.lua, recipe_seal(self.lua, r))
            if spell["resonance"] != r["key"]:
                wrong.append(f"{r['key']}: {spell['resonance']} ({spell['summary']})")
                continue
            self.assertIn(r["name"].split()[0], spell["summary"])
            data = self.lua.eval("serialize_spell")(spell)
            self.assertIn("resonance=" + r["key"], data)
            # the signs it is made of stay in the spell, even those that alone do nothing on its carrier
            for key in r["needs"] or {}:
                self.assertIn(key, spell["behaviors"], r["key"])
            if r["forbidden"]:
                self.assertTrue(spell["forbidden"], r["key"])
        self.assertEqual([], wrong)

    def test_satellite_flies_with_any_column_and_tether_hangs(self):
        lua = self.lua
        # Satellite needs an orb that flies: Link and any Column under the Levitation signs. A hand drawing that adds
        # Levitation, or has only one of a pair of Column signs, is still a flying orb - only Levitation with no
        # Column at all hangs, and that one is Tether.
        for signs in (
            FORMS["Orb"] + [("link", False)] * 2,
            [("levitation", False)] * 3 + [("column", False)] + [("link", False)] * 2,
            [("levitation", False)] * 4 + [("column", False)] + [("link", False)] * 2,
        ):
            spell = compiled(lua, tree(lua, ["fire"], signs))
            self.assertEqual("satellite", spell["resonance"], signs)
            self.assertFalse(spell["floats"], signs)
        tether = compiled(lua, tree(lua, ["light"], FORMS["Hanging"] + [("link", False)] * 2))
        self.assertEqual("tether", tether["resonance"])
        self.assertTrue(tether["floats"])

    def test_mixed_storm_keeps_electric_link_and_wet_rain(self):
        for form, sign, key in [("Wave", "link", "chain_storm"), ("Field", "link", "live_wire"),
                                ("Rain", "entwine", "rain_stitch")]:
            spell = compiled(self.lua, tree(self.lua, ["water", "lightning"], FORMS[form] + [(sign, False)] * 2,
                                            frame="rain" if form == "Rain" else None))
            self.assertEqual("storm", spell["element"])
            self.assertEqual(key, spell["resonance"])

    def test_the_most_particular_resonance_wins(self):
        lua = self.lua
        # a hot drill still bores a tunnel; a hot crushing shot that doesn't spin melts the rock
        drill = compiled(lua, tree(lua, ["fire"], FORMS["Column"] + [("crush", False)] * 2 + [("windsign", False)] * 2))
        self.assertEqual("drill", drill["resonance"])
        magma = compiled(lua, tree(lua, ["fire"], FORMS["Column"] + [("crush", False)] * 2))
        self.assertEqual("magma", magma["resonance"])
        # Crushing on a water shot is no resonance: the sign grinds as it always does
        plain = compiled(lua, tree(lua, ["water"], FORMS["Column"] + [("crush", False)] * 2))
        self.assertIsNone(plain["resonance"])
        # a sawblade needs something hard: a fire shot turned sideways only spins
        spun = compiled(lua, tree(lua, ["fire"], FORMS["Column"], math.radians(45)))
        self.assertIsNone(spun["resonance"])
        self.assertIn("spin", spun["behaviors"])

    def test_a_lone_sign_that_does_nothing_is_still_left_out(self):
        lua = self.lua
        # Reflection on a fire shot is Ricochet; Diamond is nothing, and a field doesn't fly
        spell = compiled(lua, tree(lua, ["fire"], FORMS["Field"] + [("pierce", False)] * 2))
        self.assertIsNone(spell["resonance"])
        self.assertNotIn("pierce", spell["behaviors"])

    def test_a_wiki_seal_never_resonates(self):
        lua = self.lua
        for entry in lua.eval("GRIMOIRE").values():
            self.assertNotIn("resonance=", entry["spell"], entry["key"])

    def test_the_notes_tell_it(self):
        mod = load_mod()
        notes = mod.eval("spell_notes")
        told = [line["text"] for line in notes("element=fire;form=column;force=0.5;precision=1;stability=1;resonance=ricochet;"
                                               "b=thrust:2,reflect:2").values()]
        self.assertTrue(any(t.startswith("Resonance - Ricochet: ") and "6 times" in t for t in told), told)
        self.assertFalse(any(t.startswith("Reflection:") for t in told), told)  # the sign is told by the resonance
        # one that makes magic of its own tells none of the carrier's numbers
        told = [line["text"] for line in notes("element=fire;form=column;force=0.5;precision=1;stability=1;resonance=breath;"
                                               "b=thrust:2,gust:2").values()]
        self.assertTrue(any("Breath of fire" in t and "real flames" in t for t in told), told)
        self.assertFalse(any("hits for" in t for t in told), told)
        lines = list(notes("element=fire;form=column;force=0.5;precision=1;stability=1;resonance=breath;b=thrust:2,gust:2").values())
        self.assertEqual("Breath of fire: a short cone of the element", lines[0]["text"])  # headed by it, not by the shot
        self.assertFalse(any("fire damage" in l["text"] for l in lines))

    def test_new_discovery_drawings_read_back_as_their_own_recipes(self):
        mod = load_mod()
        mod.execute(read_mod_file("files/grimoire.lua"))
        g = mod.globals()
        for key in ("rime_road", "live_wire", "rain_stitch", "kettle", "cistern"):
            with self.subTest(key=key):
                entry = g.TestBook.resonance_entry(key)
                result = g.read_spell(g.TestBook.strokes(entry))
                spell = result[0] if isinstance(result, tuple) else result
                self.assertIsNotNone(spell)
                self.assertEqual(key, spell.resonance, spell.summary)

    def test_the_grimoire_keeps_what_was_found(self):
        """a resonance found is a page of the grimoire's Discoveries, drawn of its recipe; the footer counts them and gives a
        clue to one not found yet"""
        import run_tests as RT
        mod = load_mod()
        mod.execute(read_mod_file("files/grimoire.lua"))
        mod.execute("said = {} function GuiText( g, x, y, text ) said[#said + 1] = text end")
        G = mod.globals()
        G.notebook_on_player_spawned(1)
        RT.open_book(G, to_blank=False)
        mod.eval("resonance_discover")("ricochet")
        RT.press_button(G, 900007)  # [Grimoire]
        for _ in range(30):
            G.notebook_update()
        mod.execute("said = {}")
        G.notebook_update()
        said = " ".join(mod.eval("said").values())
        self.assertIn("Resonances found: 1 of", said)
        self.assertIn("Seals learned: 0 of", said)  # the discoveries are no wiki seals
        self.assertIn("a clue:", said)
        entry = mod.eval("TestBook.resonance_entry")("ricochet")
        self.assertEqual("res:ricochet", entry["key"])
        self.assertIn("resonance=ricochet", entry["spell"])
        self.assertEqual("Column + Reflection", entry["sign"])
        self.assertGreater(len(list(mod.eval("TestBook.strokes")(entry).values())), 3)
        self.assertIn("Ricochet", said)  # its page's title
        for r in mod.eval("RESONANCES").values():
            self.assertTrue(mod.eval("TestBook.resonance_entry")(r["key"]), r["key"])

    def test_found_once(self):
        mod = load_mod()
        discover = mod.eval("resonance_discover")
        self.assertTrue(discover("ricochet"))
        self.assertFalse(discover("ricochet"))
        self.assertTrue(discover("vortex"))
        self.assertEqual({"ricochet", "vortex"}, set(mod.eval("resonance_found()").keys()))
        self.assertFalse(discover("no_such_thing"))


class InTheWorld(unittest.TestCase):
    def setUp(self):
        self.lua = world()
        self.lua.execute("W.errors = {}; make_world(); W.frame = 1000")

    def cast(self, key, element=None, tx=150, ty=-20):
        r = self.lua.eval("RESONANCE_BY_KEY")[key]
        spell = compiled(self.lua, recipe_seal(self.lua, r, element))
        self.assertEqual(key, spell["resonance"])
        g = self.lua.globals()
        g.TEST_DATA, g.TEST_TX, g.TEST_TY = self.lua.eval("serialize_spell")(spell), tx, ty
        self.first = self.lua.eval("W.next_id")
        made = self.lua.execute('''
            local made = cast_spell( PLAYER, parse_spell_data( TEST_DATA ), 0, GROUND - 8, 0.99, -0.13, TEST_TX, TEST_TY, W.frame, nil )
            local out = {}
            for _, e in ipairs( made ) do out[#out + 1] = e end
            return out
        ''')
        return list(made.values())

    def made_files(self):
        return self.lua.eval(f'''(function()
            local out = {{}}
            for id = {self.first}, W.next_id - 1 do local e = W.entities[id] if e then out[#out + 1] = e.file end end
            return out end)()''').values()

    def entities(self, pattern):
        """the entities made since the cast whose file or name holds 'pattern'"""
        return list(self.lua.eval(f'''(function()
            local out = {{}}
            for id = {self.first}, W.next_id - 1 do
                local e = W.entities[id]
                if e and e.alive and ( e.file:find( "{pattern}", 1, true ) or e.name:find( "{pattern}", 1, true ) ) then out[#out + 1] = id end
            end
            return out end)()''').values())

    def value(self, e, kind, field):
        return self.lua.eval(f'ComponentGetValue2( EntityGetFirstComponentIncludingDisabled( {e}, "{kind}" ), "{field}" )')

    def has(self, e, kind):
        return self.lua.eval(f'EntityGetFirstComponentIncludingDisabled( {e}, "{kind}" ) ~= nil')

    def no_errors(self):
        self.assertEqual([], list(self.lua.eval("W.errors").values()))

    def test_cistern_has_one_store_and_bursts_only_when_full(self):
        self.cast("cistern", tx=25, ty=2)
        orb, = self.entities("orb_water")
        g = self.lua.globals()
        inv, = g.EntityGetComponent(orb, "MaterialInventoryComponent").values()
        sucker, = g.EntityGetComponent(orb, "MaterialSuckerComponent").values()
        self.assertTrue(g.ComponentGetValue2(inv, "on_death_spill"))
        n = g.ComponentGetValue2(sucker, "barrel_size")
        self.assertEqual(700, n)
        self.assertEqual(5, g.ComponentGetValue2(sucker, "num_cells_sucked_per_frame"))
        self.assertGreater(g.ComponentGetValue2(g.EntityGetFirstComponent(orb, "ProjectileComponent"), "lifetime"), n / 5)
        for key in ("contain", "gather"):
            self.assertEqual(1024, g.SIGN_AMOUNTS[key](6).cells)
        g.ComponentSetValue2(inv, "count_per_material_type", self.lua.table_from({4: n - 1}))
        g.simulate(3)
        self.assertTrue(g.EntityGetIsAlive(orb))
        g.ComponentSetValue2(inv, "count_per_material_type", self.lua.table_from({4: n - 1, 7: 1}))
        g.simulate(3)
        self.assertFalse(g.EntityGetIsAlive(orb))
        self.assertGreater(g.EntityGetTransform(g.ENEMIES[3])[0], 40)
        self.no_errors()

    def test_legacy_orb_combines_both_liquid_signs_without_a_second_inventory(self):
        self.first = self.lua.eval("W.next_id")
        self.lua.execute("""
            local s = parse_spell_data("element=water;form=levitation;precision=1;b=gather:2,contain:2")
            cast_spell(PLAYER,s,0,2,1,0,20,2,W.frame,nil)
        """)
        orb, = self.entities("orb_water")
        g = self.lua.globals()
        self.assertEqual(1, len(g.EntityGetComponent(orb, "MaterialInventoryComponent")))
        sucker, = g.EntityGetComponent(orb, "MaterialSuckerComponent").values()
        self.assertEqual(900, g.ComponentGetValue2(sucker, "barrel_size"))
        self.no_errors()

    def test_rain_refreshes_brief_wet_effects_but_never_shortens_them(self):
        self.cast("rain_stitch", tx=40, ty=6)
        g = self.lua.globals()
        self.lua.execute("""
            old_wet = EntityAddComponent2(ENEMIES[3], "GameEffectComponent", {effect="WET", frames=2})
            function GameGetGameEffect(id, name)
                if id == ENEMIES[3] and name == "WET" then return old_wet end
                return 0
            end
            simulate(1)
        """)
        self.assertEqual(180, g.ComponentGetValue2(g.old_wet, "frames"))
        for left in (400, -1):
            g.ComponentSetValue2(g.old_wet, "frames", left)
            g.simulate(30)
            self.assertEqual(left, g.ComponentGetValue2(g.old_wet, "frames"))
        self.assertFalse(self.entities("effect_wet.xml"))
        self.no_errors()

    def test_road_freezes_water_stops_at_walls_and_crumbles(self):
        road, = self.cast("rime_road")
        self.lua.execute("""
            local ray = RaytraceSurfaces
            function RaytraceSurfaces(x,y,tx,ty)
                if tx >= 27 then return true, 27, ty end
                return ray(x,y,tx,ty)
            end
            simulate(1)
        """)
        self.assertIn("water", self.value(road, "MagicConvertMaterialComponent", "from_material_array"))
        self.assertIn("ice_static", self.value(road, "MagicConvertMaterialComponent", "to_material_array"))
        self.lua.execute("simulate(40)")
        self.assertFalse(self.lua.globals().EntityGetIsAlive(road))
        pieces = self.entities("ice_block.xml")
        self.assertEqual([6, 12, 18], [self.lua.globals().EntityGetTransform(e)[0] for e in pieces])
        self.lua.execute("simulate(370)")
        self.assertFalse(self.entities("ice_block.xml"))
        self.no_errors()

    def test_rain_follows_target_respects_roofs_then_runs_out(self):
        cloud, = self.cast("rain_stitch", tx=40, ty=6)
        g = self.lua.globals()
        self.lua.execute("""
            open_sky = RaytraceSurfaces
            RaytraceSurfaces = function() return true, 40, -8 end
            simulate(5)
        """)
        self.assertFalse(self.entities("effect_wet.xml"))
        self.lua.execute("RaytraceSurfaces = open_sky; EntitySetTransform(ENEMIES[3], 65, 6); simulate(30)")
        self.assertEqual(65, g.EntityGetTransform(cloud)[0])
        wet, = self.entities("effect_wet.xml")
        self.assertEqual(g.ENEMIES[3], g.EntityGetParent(wet))
        self.lua.execute("EntityKill(ENEMIES[3]); simulate(210)")
        self.assertFalse(g.EntityGetIsAlive(cloud))
        self.no_errors()

    def test_rain_and_kettle_scald_only_once_even_when_wet_again(self):
        self.lua.execute("""
            W.damage = 0
            function GameGetGameEffectCount(id, name)
                if name == "WET" then
                    for _, child in ipairs(EntityGetAllChildren(id) or {}) do
                        if W.entities[child].file:find("effect_wet.xml",1,true) then return 1 end
                    end
                end
                return 0
            end
            EntitySetTransform(ENEMIES[3], 22, 6)
        """)
        kettle, = self.cast("kettle")
        g = self.lua.globals()
        g.simulate(5)
        self.assertIn("steam", self.value(kettle, "MagicConvertMaterialComponent", "to_material_array"))
        self.assertEqual(0, g.W.damage)
        self.cast("rain_stitch", tx=22, ty=6)
        g.simulate(12)
        self.assertGreater(g.W.damage, 0)
        first = g.W.damage
        self.assertLess(g.EntityGetTransform(g.ENEMIES[3])[1], 6)
        g.simulate(185)
        self.assertFalse(g.EntityGetIsAlive(kettle))
        self.assertEqual(first, g.W.damage)
        self.no_errors()

    def test_wire_reaches_wet_targets_but_not_through_rock_and_snaps(self):
        self.lua.execute("W.damage = 0")
        wire, = self.cast("live_wire", tx=80, ty=-28)
        g = self.lua.globals()
        g.simulate(7)
        self.assertEqual(0, g.W.damage)
        self.lua.execute("""
            function GameGetGameEffectCount(id, name) return name == "WET" and 1 or 0 end
            open_path = RaytraceSurfaces
            RaytraceSurfaces = function() return true, 8, -1 end
            simulate(12)
        """)
        self.assertEqual(0, g.W.damage)
        self.lua.execute("RaytraceSurfaces = open_path; simulate(15)")
        self.assertGreater(g.W.damage, 0)
        self.lua.execute("EntitySetTransform(PLAYER, -90, 6); simulate(5)")
        self.assertFalse(g.EntityGetIsAlive(wire))
        self.no_errors()

    def test_ricochet_bounces(self):
        self.cast("ricochet", "fire")
        shot = self.entities("bolt_fire")[0]
        self.assertGreaterEqual(self.value(shot, "ProjectileComponent", "bounces_left"), 6)
        self.assertTrue(self.value(shot, "ProjectileComponent", "bounce_always"))
        self.no_errors()

    def test_drill_bores_wide(self):
        self.lua.execute("W.added = {}")
        self.cast("drill", "earth")
        shot = self.entities("bolt_earth")[0]
        self.assertTrue(self.value(shot, "ProjectileComponent", "penetrate_world"))
        radii = [c[2]["radius"] for c in self.lua.eval("W.added").values() if c[1] == "MagicConvertMaterialComponent"]
        self.assertGreater(max(radii), 15)
        # it doesn't curl round as a spinning shot does
        self.assertFalse(any("spin.lua" in str(c[2]["script_source_file"]) for c in self.lua.eval("W.added").values()
                             if c[1] == "LuaComponent"))
        self.no_errors()

    def test_boomerang_keeps_its_launch_speed_from_frame_zero(self):
        self.lua.execute("W.frame = 0")
        self.cast("boomerang", "water")
        shot = self.entities("bolt_water")[0]
        g = self.lua.globals()
        g.run_script(shot, "mods/witch_notebook/files/behaviors/boomerang.lua")
        speed = g.effect_params(shot).witch_boomerang_speed
        self.assertGreater(speed, 0)
        g.ComponentSetValue2(g.EntityGetFirstComponent(shot, "VelocityComponent"), "mVelocity", 7, 0)
        g.simulate(1)
        self.assertEqual(0, g.effect_params(shot).witch_boomerang_born)
        self.assertEqual(speed, g.effect_params(shot).witch_boomerang_speed)
        self.no_errors()

    def test_boomerang_comes_back(self):
        self.cast("boomerang", "water")
        shot = self.entities("bolt_water")[0]
        far = 0
        for _ in range(120):
            self.lua.execute("simulate( 1 )")
            if not self.lua.eval(f"EntityGetIsAlive( {shot} )"):
                break
            x, y = self.lua.eval(f"EntityGetTransform( {shot} )")[:2]
            far = max(far, math.hypot(x, y - 2))
        self.assertGreater(far, 30)
        self.assertFalse(self.lua.eval(f"EntityGetIsAlive( {shot} )"), "it should be caught again")
        self.no_errors()

    def test_grapple_pulls_the_caster_to_a_wall(self):
        self.cast("grapple", "light")
        shot = self.entities("bolt_light")[0]
        self.lua.execute(f"EntitySetTransform( {shot}, 60, GROUND - 2 ); EntityKill( {shot} )")
        reel = self.entities("witch_resonance_reel")
        self.assertTrue(reel)
        self.lua.execute("simulate( 6 )")
        vx = self.lua.eval('ComponentGetValue2( EntityGetFirstComponent( PLAYER, "CharacterDataComponent" ), "mVelocity" )')[0]
        self.assertGreater(vx, 50)
        self.no_errors()

    def test_grapple_drags_an_enemy(self):
        self.cast("grapple", "light")
        shot = self.entities("bolt_light")[0]
        self.lua.execute(f"local x, y = EntityGetTransform( ENEMIES[1] ) EntitySetTransform( {shot}, x, y - 4 ); EntityKill( {shot} )")
        self.assertTrue(self.entities("witch_resonance_tow"))
        self.lua.execute("simulate( 3 )")
        vx = self.lua.eval('ComponentGetValue2( EntityGetFirstComponent( ENEMIES[1], "CharacterDataComponent" ), "mVelocity" )')[0]
        self.assertLess(vx, -50)
        self.no_errors()

    def test_blink_carries_the_caster(self):
        self.cast("blink", "wind")
        shot = self.entities("bolt_wind")[0]
        self.assertTrue(self.has(shot, "TeleportProjectileComponent"))
        self.no_errors()

    def test_swarm_fans_out_seeking(self):
        made = self.cast("swarm", "fire")
        self.assertEqual(4, len(made))
        shots = self.entities("bolt_fire")
        angles = []
        for s in shots:
            self.assertTrue(self.has(s, "HomingComponent"))
            self.assertFalse(self.value(s, "ProjectileComponent", "penetrate_entities"))  # each mote stops at its enemy
            vx, vy = self.lua.eval(f'ComponentGetValue2( EntityGetFirstComponent( {s}, "VelocityComponent" ), "mVelocity" )')
            angles.append(math.degrees(math.atan2(vy, vx)))
        self.assertGreater(max(angles) - min(angles), 90)
        self.no_errors()

    def test_cluster_bursts(self):
        made = self.cast("cluster", "earth")
        self.assertEqual(1, len(made))  # one big shot, not one for each Piercing sign
        shot = self.entities("bolt_earth")[0]
        self.lua.execute(f"EntityKill( {shot} )")
        self.assertEqual(4, len(self.entities("splash_earth")))
        self.no_errors()

    def test_breath_of_each_nature(self):
        self.assertEqual(["data/entities/projectiles/deck/flamethrower.xml"] * 3, self.cast("breath", "fire"))
        self.lua.execute("make_world()")
        self.assertEqual(["data/entities/projectiles/deck/freezing_gaze_beam.xml"] * 5, self.cast("breath", "crystal"))
        self.lua.execute("make_world()")
        made = self.cast("breath", "sand")
        self.assertEqual(9, len(made))
        self.assertTrue(all("splash_sand" in f for f in made))
        self.no_errors()

    def test_lance_passes_through(self):
        self.cast("lance", "light")
        shot = self.entities("bolt_light")[0]
        self.assertTrue(self.value(shot, "ProjectileComponent", "penetrate_entities"))
        self.assertGreater(self.value(shot, "ProjectileComponent", "ground_penetration_coeff"), 0)
        self.no_errors()

    def test_sawblade(self):
        self.assertEqual(["data/entities/projectiles/deck/disc_bullet.xml"], self.cast("sawblade", "crystal"))
        disc = self.entities("disc_bullet")[0]
        self.assertIn("frozen", self.value(disc, "ProjectileComponent", "damage_game_effect_entities"))
        self.no_errors()

    def test_magma_melts(self):
        self.lua.execute("W.added = {}")
        self.cast("magma", "fire")
        converts = [c[2] for c in self.lua.eval("W.added").values() if c[1] == "MagicConvertMaterialComponent"]
        self.assertTrue(any("lava" in (c["to_material_array"] or "") for c in converts))
        self.lua.execute("make_world(); W.added = {}")
        self.cast("magma", "fire")  # the recipe's first form is the shot; the wave melts too
        self.no_errors()

    def test_frostfire_freezes(self):
        self.cast("frostfire", "fire")
        shot = self.entities("bolt_fire")[0]
        p = f'EntityGetFirstComponentIncludingDisabled( {shot}, "ProjectileComponent" )'
        self.assertEqual(0, self.lua.eval(f'ComponentObjectGetValue2( {p}, "damage_by_type", "fire" )'))
        self.assertGreater(self.lua.eval(f'ComponentObjectGetValue2( {p}, "damage_by_type", "ice" )'), 0)
        effects = self.lua.eval(f'ComponentGetValue2( {p}, "damage_game_effect_entities" )')
        self.assertNotIn("on_fire", effects)
        self.assertIn("frozen", effects)
        self.no_errors()

    def test_sentry_shoots_at_an_enemy(self):
        self.cast("sentry", "fire", tx=40, ty=-10)
        orb = self.entities("orb_fire")[0]
        self.lua.execute(f"EntitySetTransform( {orb}, 30, -10 ); EntitySetTransform( ENEMIES[3], 60, -10 )")
        before = len(self.entities("bolt_fire"))
        self.lua.execute("simulate( 10 )")
        self.assertGreater(len(self.entities("bolt_fire")), before)
        self.no_errors()

    def test_mine_waits_then_bursts(self):
        self.cast("mine", "fire", tx=80, ty=-40)
        orb = self.entities("orb_fire")[0]
        self.lua.execute(f"EntitySetTransform( {orb}, 80, -40 )")
        self.lua.execute("simulate( 9 )")
        self.assertTrue(self.lua.eval(f"EntityGetIsAlive( {orb} )"))
        self.lua.execute(f"EntitySetTransform( ENEMIES[2], 84, -40 ); simulate( 4 )")
        self.assertFalse(self.lua.eval(f"EntityGetIsAlive( {orb} )"))
        self.assertTrue(self.entities("witch_nova_nova"))
        self.no_errors()

    def test_vortex_draws_in_and_round(self):
        self.cast("vortex", "wind", tx=60, ty=-20)
        orb = self.entities("orb_wind")[0]
        self.lua.execute(f'''
            EntitySetTransform( {orb}, 60, -20 )
            EntitySetTransform( ENEMIES[2], 100, -20 )
            EntityRemoveComponent( ENEMIES[2], EntityGetFirstComponent( ENEMIES[2], "CharacterDataComponent" ) )
            EntityAddComponent2( ENEMIES[2], "CharacterDataComponent", {{}} )
            simulate( 1 )
        ''')
        vx, vy = self.lua.eval('ComponentGetValue2( EntityGetFirstComponent( ENEMIES[2], "CharacterDataComponent" ), "mVelocity" )')
        self.assertLess(vx, 0)       # drawn in
        self.assertNotEqual(vy, 0)   # and round
        self.no_errors()

    def test_quake_shakes_the_ground(self):
        self.lua.execute("W.damage = 0")
        made = self.cast("quake", "earth")
        self.assertEqual(2, len(made))
        self.assertTrue(self.entities("witch_resonance_quake"))
        self.lua.execute("simulate( 30 )")
        self.assertGreater(self.lua.eval("W.damage"), 0)
        self.no_errors()

    def test_collapse_draws_in_then_bursts(self):
        self.cast("collapse", "fire")
        wave = self.entities("witch_nova_nova")[0]
        self.lua.execute("simulate( 26 )")
        self.assertFalse(self.lua.eval(f"EntityGetIsAlive( {wave} )"))
        burst = [e for e in self.entities("witch_nova_nova") if e != wave]
        self.assertTrue(burst)
        r_in = self.lua.eval(f"effect_params( {wave} ).r")
        self.assertGreater(self.lua.eval(f"effect_params( {burst[0]} ).r"), r_in * 1.3)
        self.no_errors()

    def test_tide_rolls_both_ways(self):
        self.cast("tide", "water")
        waves = self.entities("witch_mover_wave")
        self.assertEqual(2, len(waves))
        self.assertEqual({-1, 1}, {int(self.lua.eval(f"effect_params( {w} ).dx")) for w in waves})
        self.no_errors()

    def test_tide_starts_both_waves_at_the_placed_seal(self):
        g = self.lua.globals()
        for key, target, center in (("sights", 120, 120), ("crosshair", -80, -80),
                                    ("projection", 300, 180), ("detection", 120, 40)):
            with self.subTest(key=key):
                signs = FORMS["Wave"] + [("aeriform", False)] * 2 + [(key, False)]
                spell = compiled(self.lua, tree(self.lua, ["water"], signs))
                self.assertEqual("tide", spell.resonance)
                self.first = g.W.next_id
                y = g.GROUND - 8
                g.cast_spell(g.PLAYER, spell, 0, y, 1, 0, target, y, g.W.frame, None)
                nova, = self.entities("witch_nova_nova")
                self.assertEqual(center, g.EntityGetTransform(nova)[0])
                waves = self.entities("witch_mover_wave")
                self.assertEqual([center - 6, center + 6], sorted(g.EntityGetTransform(e)[0] for e in waves))
        self.no_errors()

    def test_forbidden_fields(self):
        for key, element, file in (("healing_spring", "water", "regeneration_field"), ("frenzy", "fire", "berserk_field"),
                                   ("charm", "flicker", "charm_field")):
            self.lua.execute("make_world(); W.globals = {}")
            self.assertEqual([f"data/entities/projectiles/deck/{file}.xml"], self.cast(key, element))
            self.assertTrue(self.entities("witch_knights_come"), key)  # the Knights Moralis come
        self.no_errors()

    def test_rain_of_meteors_and_acid(self):
        made = self.cast("meteors", "earth")
        self.assertEqual(1, len(made))
        self.lua.execute("simulate( 61 )")
        meteors = self.entities("meteor_rain_meteor")
        self.assertTrue(meteors)
        for m in meteors:  # the caster is spared
            self.assertTrue(self.value(m, "ProjectileComponent", "explosion_dont_damage_shooter"))
        self.lua.execute("simulate( 300 )")
        self.assertFalse(self.entities("witch_resonance_meteors"))  # it is over after a few seconds
        self.lua.execute("make_world()")
        self.assertEqual(["data/entities/projectiles/deck/cloud_acid.xml"], self.cast("acid_rain", "water"))
        cloud = self.entities("cloud_acid")[0]
        self.assertLess(self.value(cloud, "ProjectileComponent", "lifetime"), 999)
        self.no_errors()

    def test_halo_turns_shots_back(self):
        self.cast("halo", "fire")
        self.lua.execute('''
            SHOT = EntityCreateNew( "enemy shot" )
            EntitySetTransform( SHOT, 30, GROUND - 10 )
            EntityAddTag( SHOT, "projectile" )
            EntityAddComponent2( SHOT, "ProjectileComponent", { mWhoShot = ENEMIES[1], lifetime = 500 } )
            EntityAddComponent2( SHOT, "VelocityComponent", { mVelocity = { -60, 0 } } )
            simulate( 40 )
        ''')
        who = self.lua.eval('ComponentGetValue2( EntityGetFirstComponent( SHOT, "ProjectileComponent" ), "mWhoShot" )')
        self.assertEqual(who, self.lua.globals().PLAYER)
        self.no_errors()

    def test_blades_cut(self):
        self.lua.execute('''
            W.cuts = 0
            local damage = EntityInflictDamage
            function EntityInflictDamage( id, amount, kind, ... )
                if kind == "DAMAGE_SLICE" then W.cuts = W.cuts + 1 end
                return damage( id, amount, kind, ... )
            end
        ''')
        self.cast("blades", "fire")
        self.lua.execute("EntitySetTransform( ENEMIES[3], 22, GROUND - 10 ); simulate( 60 )")
        self.assertGreater(self.lua.eval("W.cuts"), 0)
        self.no_errors()


    def test_exchange_swaps(self):
        self.cast("exchange", "light")
        shot = self.entities("bolt_light")[0]
        self.assertEqual("SWAPPER", self.value(shot, "HitEffectComponent", "effect_hit"))
        self.no_errors()

    def test_limpet_sticks_then_bursts(self):
        self.cast("limpet", "fire")
        shot = self.entities("bolt_fire")[0]
        self.lua.execute(f"local x, y = EntityGetTransform( ENEMIES[1] ) EntitySetTransform( {shot}, x, y - 4 ); EntityKill( {shot} )")
        limpet = self.entities("witch_resonance_limpet")
        self.assertTrue(limpet)
        self.lua.execute("EntitySetTransform( ENEMIES[1], 100, GROUND - 4 ); simulate( 2 )")
        x = self.lua.eval(f"EntityGetTransform( {limpet[0]} )")[0]
        self.assertLess(abs(x - 100), 3)  # it went with the creature
        self.lua.execute("simulate( 80 )")
        self.assertTrue(self.entities("witch_nova_nova"))
        self.no_errors()

    def test_satellite_circles_the_caster(self):
        self.cast("satellite", "fire")
        orb = self.entities("orb_fire")[0]
        seen = []
        for _ in range(40):
            self.lua.execute("simulate( 1 )")
            x, y = self.lua.eval(f"EntityGetTransform( {orb} )")[:2]
            seen.append((x, y))
        px, py = self.lua.eval("EntityGetTransform( PLAYER )")[:2]
        dists = [math.hypot(x - px, y - (py - 6)) for x, y in seen[20:]]
        self.assertLess(max(dists), 40)
        self.assertGreater(min(dists), 15)
        angles = {round(math.degrees(math.atan2(y - py, x - px)) / 45) for x, y in seen[20:]}
        self.assertGreater(len(angles), 3)  # it goes round
        self.no_errors()

    def test_fountain_pours(self):
        self.cast("fountain", "water", tx=40, ty=-30)
        orb = self.entities("orb_water")[0]
        emitters = self.lua.eval(f'''(function()
            local out = {{}}
            for _, c in ipairs( EntityGetComponentIncludingDisabled( {orb}, "ParticleEmitterComponent" ) or {{}} ) do
                if ComponentGetValue2( c, "create_real_particles" ) == true and ComponentGetValue2( c, "y_vel_min" ) == 10 then
                    out[#out + 1] = ComponentGetValue2( c, "emitted_material_name" )
                end
            end
            return out end)()''')
        self.assertIn("water", list(emitters.values()))
        # an element of no matter has nothing to pour: no fountain
        r = self.lua.eval("RESONANCE_BY_KEY")["fountain"]
        light = compiled(self.lua, recipe_seal(self.lua, r, "light"))
        self.assertNotEqual("fountain", light["resonance"])
        self.no_errors()

    def test_tether_holds(self):
        self.cast("tether", "light", tx=40, ty=-10)
        orb = self.entities("orb_light")[0]
        self.lua.execute(f"EntitySetTransform( {orb}, 40, -10 ); EntitySetTransform( ENEMIES[1], 100, -10 ); simulate( 2 )")
        vx = self.lua.eval('ComponentGetValue2( EntityGetFirstComponent( ENEMIES[1], "CharacterDataComponent" ), "mVelocity" )')[0]
        self.assertLess(vx, -20)  # pulled back towards the orb
        self.no_errors()

    def test_updraft_lifts(self):
        self.cast("updraft", "wind")
        self.assertTrue(self.entities("witch_resonance_updraft"))
        self.lua.execute('''
            local cd = EntityGetFirstComponent( PLAYER, "CharacterDataComponent" )
            ComponentSetValue2( cd, "mFlyingTimeLeft", 0 )
            EntitySetTransform( ENEMIES[3], 20, GROUND - 4 )
            simulate( 3 )
        ''')
        self.assertEqual(self.lua.eval('ComponentGetValue2( EntityGetFirstComponent( PLAYER, "CharacterDataComponent" ), "fly_time_max" )'),
                         self.lua.eval('ComponentGetValue2( EntityGetFirstComponent( PLAYER, "CharacterDataComponent" ), "mFlyingTimeLeft" )'))
        self.no_errors()

    def test_barrage_falls(self):
        made = self.cast("barrage", "crystal", tx=80, ty=-10)
        self.assertEqual(1, len(made))
        self.lua.execute("simulate( 60 )")
        self.assertEqual(10, len([f for f in self.made_files() if "bolt_crystal" in f]))  # a pair of Piercing: 4 + 3 x 2
        self.no_errors()

    def test_fissure_runs_and_throws(self):
        self.lua.execute("W.damage = 0; EntitySetTransform( ENEMIES[3], 40, GROUND - 4 )")
        made = self.cast("fissure", "earth")
        self.assertEqual(1, len(made))
        crack = self.entities("witch_resonance_fissure")[0]
        x0 = self.lua.eval(f"EntityGetTransform( {crack} )")[0]
        self.lua.execute("simulate( 20 )")
        x1 = self.lua.eval(f"EntityGetTransform( {crack} )")[0]
        self.assertGreater(x1, x0 + 30)
        self.assertGreater(self.lua.eval("W.damage"), 0)
        self.no_errors()

    def test_chain_storm_leaps(self):
        self.lua.execute("W.damage = 0")
        self.cast("chain_storm", "thunder")
        self.assertTrue(self.entities("witch_resonance_arcs"))
        self.lua.execute("simulate( 30 )")
        self.assertGreater(self.lua.eval("W.damage"), 0)
        self.no_errors()

    def test_rampart_sets_a_ring(self):
        self.cast("rampart", "earth")
        pieces = [f for f in self.made_files() if "/solid/stone_block" in f]
        self.assertGreaterEqual(len(pieces), 6)  # not into the ground under the caster
        self.no_errors()

    def test_guardian_lights_fly_at_enemies(self):
        self.cast("guardian", "light")
        ring = self.entities("witch_orbit_ring")[0]
        lights = self.lua.eval(f"effect_params( {ring} ).count")
        self.lua.execute("EntitySetTransform( ENEMIES[3], 50, GROUND - 4 ); simulate( 40 )")
        self.assertGreater(len(self.entities("bolt_light")), 0)
        self.assertLess(self.lua.eval(f"effect_params( {ring} ).count"), lights)
        self.no_errors()

    def test_a_guardian_fires_from_a_visible_light_even_when_the_enemy_is_at_the_center(self):
        for offset in (0, 24, 40):
            with self.subTest(offset=offset):
                g = self.lua.globals()
                g.make_world()
                self.cast("guardian", "light")
                ring, = self.entities("witch_orbit_ring")
                enemy = g.ENEMIES[3]
                x, y = g.EntityGetTransform(g.PLAYER)[:2]
                tx, ty = x + offset, y - 6
                g.EntitySetTransform(enemy, tx, ty - g.creature_body(enemy)[0])
                lights = []
                g.fx_dot = lambda px, py, *rest: lights.append((px, py))
                g.effect_set(ring, "born", g.run_frame() - 30)
                g.run_script(ring, "mods/witch_notebook/files/effects/run.lua")
                shot, = self.entities("bolt_light")
                sx, sy = g.EntityGetTransform(shot)[:2]
                vx, vy = self.value(shot, "VelocityComponent", "mVelocity")
                self.assertTrue(all(map(math.isfinite, (sx, sy, vx, vy))))
                self.assertIn((sx, sy), lights)
                self.assertGreater((tx - sx) * vx + (ty - sy) * vy, 0)
                self.no_errors()

    def test_guardian_does_not_spend_a_light_when_the_ring_is_behind_rock(self):
        self.cast("guardian", "light")
        ring, = self.entities("witch_orbit_ring")
        g = self.lua.globals()
        count = g.effect_params(ring).count
        # A visible enemy in the same tiny pocket as the caster. Every light lies beyond a wall.
        self.lua.execute("""
            EntitySetTransform(ENEMIES[3], 8, GROUND - 4)
            function RaytraceSurfaces(x, y, tx, ty) return x*x + y*y > 144 or tx*tx + ty*ty > 144 end
        """)
        g.effect_set(ring, "born", g.run_frame() - 30)
        g.run_script(ring, "mods/witch_notebook/files/effects/run.lua")
        self.assertEqual([], self.entities("bolt_light"))
        self.assertEqual(count, g.effect_params(ring).count)
        self.no_errors()

    def strike(self, file_part, enemy=1):
        """the shot ends on an enemy"""
        shot = self.entities(file_part)[0]
        self.lua.execute(f"local x, y = EntityGetTransform( ENEMIES[{enemy}] ) EntitySetTransform( {shot}, x, y - 4 ); EntityKill( {shot} )")

    def has_effect(self, enemy, name):
        return self.lua.eval(f'''(function() for _, c in ipairs( EntityGetAllChildren( ENEMIES[{enemy}] ) or {{}} ) do
            if EntityGetFilename( c ):find( "{name}", 1, true ) or EntityGetName( c ):find( "{name}", 1, true ) then return true end
            end return false end)()''')

    def test_ice_coffin_freezes(self):
        self.cast("ice_coffin", "crystal")
        self.strike("bolt_crystal")
        self.assertTrue(self.has_effect(1, "effect_frozen.xml"))
        self.assertTrue(self.has_effect(1, "witch_held_"))
        self.no_errors()

    def test_entomb_walls_in(self):
        self.lua.execute("EntitySetTransform( ENEMIES[2], 150, -30 )")
        self.cast("entomb", "earth")
        self.strike("bolt_earth", 2)
        self.assertGreaterEqual(len([f for f in self.made_files() if "/solid/stone_block" in f]), 4)
        self.assertTrue(self.has_effect(2, "witch_held_"))
        self.no_errors()

    def test_cyclone_lifts(self):
        self.cast("cyclone", "wind")
        y0 = self.lua.eval("EntityGetTransform( ENEMIES[1] )")[1]
        self.strike("bolt_wind")
        self.assertTrue(self.entities("witch_resonance_cyclone"))
        self.lua.execute("simulate( 30 )")
        self.assertLess(self.lua.eval("EntityGetTransform( ENEMIES[1] )")[1], y0 - 15)
        self.no_errors()

    def test_wisp_hunts_through_walls(self):
        self.cast("wisp", "unburning")
        wisp = self.entities("bolt_phantasm")[0]
        self.assertTrue(self.has(wisp, "HomingComponent"))
        self.assertFalse(self.value(wisp, "ProjectileComponent", "collide_with_world"))
        self.assertGreater(self.value(wisp, "ProjectileComponent", "lifetime"), 200)
        self.lua.execute(f"local x, y = EntityGetTransform( {wisp} ) EntitySetTransform( ENEMIES[3], x, y ); simulate( 4 )")
        self.assertTrue(self.has_effect(3, "effect_confusion"))
        self.no_errors()

    def test_fireworks(self):
        made = self.cast("fireworks", "flicker")
        self.assertEqual(2, len(made))
        self.assertTrue(all("/fireworks/firework_" in f for f in made))
        self.no_errors()

    def test_pillar_rises(self):
        self.cast("pillar", "earth")
        shot = self.entities("bolt_earth")[0]
        self.lua.execute(f"EntitySetTransform( {shot}, 60, GROUND - 5 ); EntityKill( {shot} )")
        blocks = [e for e in self.entities("/solid/stone_block")]
        self.assertGreaterEqual(len(blocks), 3)
        ys = sorted(self.lua.eval(f"EntityGetTransform( {b} )")[1] for b in blocks)
        self.assertGreater(ys[-1] - ys[0], 15)  # one over another
        self.no_errors()

    def test_sunburst_blinds(self):
        self.cast("sunburst", "light")
        self.strike("bolt_light")
        self.assertTrue(self.has_effect(1, "effect_blindness"))
        self.no_errors()


if __name__ == "__main__":
    unittest.main(verbosity=2)
