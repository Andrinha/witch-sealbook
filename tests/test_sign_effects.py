"""Signs do what the book says they do. Every sign dictionary.lua lists for a carrier (DICTIONARY_BEHAVIORS) changes what
the spell makes, for every element and form; every sign a way of manifesting of its own lists (DICTIONARY_MANIFEST_SIGNS)
changes the effect it spawns; the others are left out of the spell when the seal is read, so its summary doesn't promise
them. Then what the signs on the wave, the field, the cloud and the ring do in the small world.

python tests/test_sign_effects.py
"""
import math
import unittest

from harness import WORLD_FILES, bare_world

SNAPSHOT = r'''
local function ser( v )
	if type( v ) == "table" then
		local keys = {}
		for k in pairs( v ) do keys[#keys + 1] = tostring( k ) end
		table.sort( keys )
		local out = {}
		for _, k in ipairs( keys ) do out[#out + 1] = k .. "=" .. ser( v[k] ) end
		return "{" .. table.concat( out, "," ) .. "}"
	elseif type( v ) == "number" then
		return string.format( "%.3f", v )
	end
	return tostring( v )
end
-- what a cast makes: every entity made, with its place and components
function snapshot_cast( data, manifest, shape )
	W.errors = {}; W.added = {}; W.made = {}
	make_world()
	W.frame = 1000
	GlobalsSetValue( "witch_notebook.window", "0" )
	SetRandomSeed( 1, 1 )
	local first = W.next_id
	local spell = parse_spell_data( data )
	if manifest or shape then
		local ctx = { shooter = PLAYER, spell = spell, x = 0, y = GROUND - 8, aim_x = 0.99, aim_y = -0.13, tx = 150, ty = -20,
			frame = W.frame, power = 1.4 }
		if shape then MANIFESTS.sculpture( ctx ) else MANIFESTS[manifest]( ctx ) end
	else
		cast_spell( PLAYER, spell, 0, GROUND - 8, 0.99, -0.13, 150, -20, W.frame, nil )
	end
	local lines = {}
	for id = first, W.next_id - 1 do
		local e = W.entities[id]
		if e then
			local comps = {}
			for _, cid in ipairs( e.comps ) do
				local c = W.comps[cid]
				if c then comps[#comps + 1] = c.type .. ser( c.values ) end
			end
			table.sort( comps )
			lines[#lines + 1] = string.format( "%s %s@%.0f,%.0f[%s]", e.name, e.file, e.x, e.y, table.concat( comps, ";" ) )
		end
	end
	return table.concat( lines, "\n" )
end
'''

FORMS = [("column", False), ("levitation", False), ("levitation", True), ("dispersion", False), ("burst", False),
         ("field", False), ("rain", False), ("ring", False)]
# the form's own signs, as a read seal has them
FORM_SIGNS = {"column": "thrust:1", "levitation": "float:1"}
WEIGHT = {"spin": 0.8, "pierce": 2}


def world():
    lua = bare_world(WORLD_FILES + ["files/carriers.lua"])
    lua.execute("carriers_create()")
    lua.execute(SNAPSHOT)
    return lua


class SignsOnCarriers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lua = world()

    def test_every_listed_sign_changes_the_spell(self):
        lua = self.lua
        effect = lua.eval("function(e, f, fl) local x = dictionary_effect(e, f, fl) return x and x.carrier, x and x.file end")
        works, snap = lua.eval("dictionary_behavior_works"), lua.eval("snapshot_cast")
        looks = lua.eval("DICTIONARY_LOOKS")
        behaviors = [b["key"] for b in lua.eval("DICTIONARY_BEHAVIORS").values() if b["key"] not in ("thrust", "float")]
        failures, checked = [], 0
        for element in sorted(looks.keys()):
            for form, floats in FORMS:
                carrier, file = effect(element, form, floats or None)
                if file and file.startswith("data/"):
                    continue  # the game's projectiles: the stub can't read all of them
                own = FORM_SIGNS.get(form)
                base = f"element={element};form={form};force=0.5;precision=0.9;stability=1" + (";floats=true" if floats else "")
                before = snap(base + ";b=" + (own or ""), None, None)
                for b in behaviors:
                    if not works(b, carrier) or (b == "scatter" and not looks[element]["material"]):
                        continue
                    checked += 1
                    signs = ",".join(([own] if own else []) + [f"{b}:{WEIGHT.get(b, 1)}"])
                    if snap(base + ";b=" + signs, None, None) == before:
                        failures.append(f"{element} {form}{' floats' if floats else ''} ({carrier}): {b}")
        self.assertGreater(checked, 2000)
        self.assertEqual([], failures)

    def test_every_listed_sign_changes_a_way_of_manifesting(self):
        lua = self.lua
        snap = lua.eval("snapshot_cast")
        shapes = {d["shape"] for d in lua.eval("DICTIONARY_SIGILS").values() if d["shape"]}
        manifests = set(lua.eval("MANIFESTS").keys())
        failures = []
        for key, signs in lua.eval("DICTIONARY_MANIFEST_SIGNS").items():
            self.assertTrue(key in manifests or key in shapes, key)
            shape = key if key in shapes else None
            for sign in signs.keys():
                changed = False
                for element in ("water", "light", "fire", "earth"):
                    base = f"element={element};form=burst;{'shape' if shape else 'manifest'}={key};force=0.5;precision=0.9;stability=1;b="
                    if snap(base + f"{sign}:1", None if shape else key, shape) != snap(base, None if shape else key, shape):
                        changed = True
                        break
                if not changed:
                    failures.append(f"{key}: {sign}")
        self.assertEqual([], failures)


def seal_tree(lua, sigils, signs):
    """a seal tree as parse_seal returns it: sigils in the middle, signs (key, inverted) evenly around"""
    syms = [lua.table_from({"kind": "sigil", "key": k, "angle": 0, "dist": 0.1, "size": 0.45, "score": 0.8, "inverted": False})
            for k in sigils]
    for i, (k, inverted) in enumerate(signs):
        syms.append(lua.table_from({"kind": "sign", "key": k, "angle": 2 * math.pi * i / len(signs), "dist": 0.7, "size": 0.25,
                                    "score": 0.8, "inverted": inverted, "turn": 0}))
    return lua.table_from({"ring": lua.table_from({"x": 0, "y": 0, "r": 70, "roundness": 0.02}), "symbols": lua.table_from(syms),
                           "layers": lua.table(), "frames": lua.table(), "subs": lua.table(), "links": lua.table(), "glaives": 0})


class Reading(unittest.TestCase):
    """A sign that does nothing to what it is drawn round is left out of the spell and its summary"""

    @classmethod
    def setUpClass(cls):
        cls.lua = world()

    def spell(self, sigils, signs):
        res = self.lua.eval("compile_spell")(seal_tree(self.lua, sigils, signs))
        spell = res[0] if isinstance(res, tuple) else res
        self.assertTrue(spell, res)
        return set(spell["behaviors"].keys()), spell["summary"]

    def test_left_out(self):
        cases = [
            (["fire"], [("column", False)] * 2 + [("partition", False)] * 2, "bound"),        # a shot has no edge to keep
            # (Reflection on a shot is no longer left out: it is the Ricochet resonance, tests/test_resonances.py)
            (["whorl"], [("pull", False)] * 2, "pull"),                                      # the whirlwind takes none of it
            (["dragon"], [("crosshair", False)] * 2, "homing"),
            (["light"], [("column", False)] * 2 + [("collection", True)] * 2, "scatter"),   # light has no matter to scatter
            (["water"], [("dispersion", False)] * 2 + [("gathering", False)] * 2, "gather"),  # a wave gathers nothing
        ]
        for sigils, signs, key in cases:
            have, summary = self.spell(sigils, signs)
            self.assertNotIn(key, have, (sigils, summary))
        have, summary = self.spell(["fire"], [("diamond", False)] * 2)
        self.assertEqual(set(), have, summary)

    def test_a_faint_special_sigil_alone_is_no_spell(self):
        """Pieces of a torn element sigil read as a special one (a wind sigil's S as Repetition, 0.55) make no spell; a
        creature's sigil, never matched as closely, takes less"""
        def compiled(key, score):
            tree = seal_tree(self.lua, [key], [("levitation", False)] * 2)
            tree["symbols"][1]["score"] = score
            res = self.lua.eval("compile_spell")(tree)
            return res if isinstance(res, tuple) else (res, None)
        spell, err = compiled("repetition", 0.55)
        self.assertIsNone(spell)
        self.assertEqual("The sigil is too faint", err)
        self.assertIsNotNone(compiled("repetition", 0.62)[0])
        self.assertIsNotNone(compiled("scalewolf", 0.55)[0])

    def test_kept(self):
        # a field round the caster: Dispersion held by Stability
        have, summary = self.spell(["fire"], [("dispersion", False), ("reflection", False), ("stability", False), ("reflection", False)])
        self.assertIn("reflect", have)
        self.assertIn("reflects projectiles", summary)
        self.assertIn("circle around", summary)
        have, summary = self.spell(["dragon"], [("expansion", False)] * 2)
        self.assertIn("grow", have)
        have, summary = self.spell(["water"], [("dispersion", False)] * 2 + [("crush", False)] * 2)
        self.assertIn("crush", have)


class InTheWorld(unittest.TestCase):
    def setUp(self):
        self.lua = world()
        self.lua.execute("W.errors = {}; make_world(); W.frame = 1000")

    def cast(self, data, tx=150, ty=-20):
        g = self.lua.globals()
        g.TEST_DATA, g.TEST_TX, g.TEST_TY = data, tx, ty
        return self.lua.execute('''
            local made = cast_spell( PLAYER, parse_spell_data( TEST_DATA .. ";precision=0.9;stability=1" ), 0, GROUND - 8, 0.99, -0.13,
                TEST_TX, TEST_TY, W.frame, nil )
            local out = {}
            for _, e in ipairs( made ) do if type( e ) == "number" then out[#out + 1] = e end end
            return out
        ''')

    def entity_with(self, kind):
        """the newest entity with a component of this kind"""
        return self.lua.eval(f'''(function()
            local best
            for id, e in pairs( W.entities ) do
                if e.alive and EntityGetFirstComponentIncludingDisabled( id, "{kind}" ) and ( not best or id > best ) then best = id end
            end
            return best end)()''')

    def no_errors(self):
        self.assertEqual([], list(self.lua.eval("W.errors").values()))

    def test_a_gust_does_not_replace_pulling_or_double_itself(self):
        def forces(signs, distance):
            self.cast("element=water;form=column;b=thrust:1," + signs)
            g = self.lua.globals()
            g.SHOT, g.DISTANCE = self.entity_with("ProjectileComponent"), distance
            return self.lua.execute("""
                local x, y = EntityGetTransform(SHOT)
                local id, box = ENEMIES[1], 0
                EntitySetTransform(id, x + DISTANCE, y)
                local char = EntityGetFirstComponent(id, "CharacterDataComponent")
                ComponentSetValue2(char, "mVelocity", 0, 0)
                function PhysicsApplyForceOnArea(fn, ignore, x0, y0, x1, y1)
                    if x + DISTANCE <= x1 then
                        local _, _, fx = fn(123, 1.5, x + DISTANCE, y)
                        box = box + fx
                    end
                end
                for _, c in ipairs(EntityGetComponent(SHOT, "LuaComponent") or {}) do
                    local path = ComponentGetValue2(c, "script_source_file")
                    if path and path:find("pull.lua", 1, true) then run_script(SHOT, path) end
                end
                return ComponentGetValue2(char, "mVelocity"), box
            """)

        # A gust pushes out to 52.5 px. The stronger pull or push reaches 77.5 px.
        for distance in (30, 65):
            gust = forces("gust:1", distance)
            pull = forces("pull:1.5", distance)
            push = forces("push:1.5", distance)
            both = forces("pull:1.5,gust:1", distance)
            outward = forces("push:1.5,gust:1", distance)
            for i in range(2):
                self.assertLess(pull[i], 0)
                self.assertGreater(push[i], 0)
                if distance == 30:
                    self.assertGreater(gust[i], 0)
                else:
                    self.assertEqual(gust[i], 0)
                self.assertAlmostEqual(pull[i] + gust[i], both[i])
                self.assertAlmostEqual(push[i] + gust[i], outward[i])
        self.no_errors()

    def test_asymmetric_push_survives_saving_and_casting(self):
        g = self.lua.globals()
        data = "element=water;form=column;tilt=0.5;push_x=0.3;push_y=-0.4"
        spell = g.parse_spell_data(data + "&sub:" + data + "&link:" + data)
        saved = g.parse_spell_data(g.spell_data(spell))
        for part in (saved, saved.subs[1], saved.links[1]):
            self.assertEqual((0.3, -0.4), (part.push_x, part.push_y))
            self.assertIsNone(part.x)
            self.assertIsNone(part.y)

        def gravity(fields):
            self.cast(fields)
            shot = self.entity_with("ProjectileComponent")
            vel = g.EntityGetFirstComponentIncludingDisabled(shot, "VelocityComponent")
            return tuple(g.ComponentGetValue2(vel, "gravity_" + axis) for axis in "xy")

        straight = gravity("element=water;form=column")
        self.assertEqual(straight, gravity(data + ";directed=true"))
        gx, gy = gravity(data)
        self.assertGreater(gx, straight[0])
        self.assertLess(gy, straight[1])
        self.no_errors()

    def test_flying_watersculptures_uses_both_decorative_sigils(self):
        g = self.lua.globals()
        data = self.lua.eval('seal_page_data({ named = "flying_watersculptures", precision = 1, stability = 1 })')
        for element in ("water", "ice"):
            flock = self.cast(data.replace("element=water", "element=" + element))
            self.assertEqual(4, len(flock))
            members = [g.effect_params(e) for e in flock.values()]
            self.assertCountEqual(["fish", "bird", "fish", "bird"], [p.shape for p in members])
            self.assertEqual({element}, {p.element for p in members})
        school = self.cast("element=water;form=burst;shape=fish")
        self.assertEqual(["fish"] * 3, [g.effect_params(e).shape for e in school.values()])
        g.simulate(12)
        self.no_errors()

    def test_field_reflects_enemy_projectiles(self):
        self.cast("element=fire;form=field;b=reflect:1")
        self.lua.execute('''
            SHOT = EntityCreateNew( "enemy shot" )
            EntitySetTransform( SHOT, 20, GROUND - 8 )
            EntityAddTag( SHOT, "projectile" )
            EntityAddComponent2( SHOT, "ProjectileComponent", { mWhoShot = ENEMIES[1], lifetime = 500 } )
            EntityAddComponent2( SHOT, "VelocityComponent", { mVelocity = { -60, 0 } } )
            simulate( 2 )
        ''')
        who, vx, _ = self.lua.eval('''ComponentGetValue2( EntityGetFirstComponent( SHOT, "ProjectileComponent" ), "mWhoShot" ),
            ComponentGetValue2( EntityGetFirstComponent( SHOT, "VelocityComponent" ), "mVelocity" )''')
        self.assertEqual(who, self.lua.globals().PLAYER)
        self.assertGreater(vx, 0)
        self.no_errors()

    def test_field_keeps_creatures_out(self):
        self.cast("element=fire;form=field;b=bound:1")
        # an enemy just outside the edge of the field round the caster is pushed out, one just inside in
        self.lua.execute('''
            EntitySetTransform( ENEMIES[3], 34, GROUND - 8 )
            EntitySetTransform( ENEMIES[1], 28, GROUND - 8 )
            simulate( 2 )
        ''')
        out_vx = self.lua.eval('ComponentGetValue2( EntityGetFirstComponent( ENEMIES[3], "CharacterDataComponent" ), "mVelocity" )')[0]
        in_vx = self.lua.eval('ComponentGetValue2( EntityGetFirstComponent( ENEMIES[1], "CharacterDataComponent" ), "mVelocity" )')[0]
        self.assertGreater(out_vx, 0)
        self.assertLess(in_vx, 0)
        self.no_errors()

    def test_field_strength_and_time(self):
        def field(data):
            self.cast(data)
            e = self.entity_with("AreaDamageComponent")
            return self.lua.eval(f'''ComponentGetValue2( EntityGetFirstComponent( {e}, "AreaDamageComponent" ), "damage_per_frame" ),
                ComponentGetValue2( EntityGetFirstComponent( {e}, "LifetimeComponent" ), "lifetime" )''')
        weak, short = field("element=fire;form=field;force=0;lifetime=0;b=")
        strong, long = field("element=fire;form=field;force=1;lifetime=1;b=strong:1")
        self.assertGreater(strong, weak * 1.5)
        self.assertGreater(long, short)

    def test_wave_holds_chills_and_turns_the_ground(self):
        self.lua.execute("W.added = {}")
        self.cast("element=water;form=dispersion;force=0.5;b=hold:1,cool:1,crush:1")
        converts = [item[2] for item in self.lua.eval("W.added").values() if item[1] == "MagicConvertMaterialComponent"]
        self.assertTrue(any("rock_static" in (c.from_material_array or "") and not c.loop for c in converts))
        self.assertTrue(any("water" in (c.from_material_array or "") and not c.loop for c in converts))
        self.lua.execute("simulate( 25 )")
        # the enemy 40 px away was struck as the wave passed: held in water
        self.assertTrue(self.lua.eval('held_as( ENEMIES[3], "water" )'))
        self.no_errors()

    def test_wave_reflects(self):
        self.cast("element=wind;form=dispersion;b=reflect:1")
        self.lua.execute('''
            SHOT = EntityCreateNew( "enemy shot" )
            EntitySetTransform( SHOT, 30, GROUND - 8 )
            EntityAddTag( SHOT, "projectile" )
            EntityAddComponent2( SHOT, "ProjectileComponent", { mWhoShot = ENEMIES[1], lifetime = 500 } )
            EntityAddComponent2( SHOT, "VelocityComponent", { mVelocity = { -20, 0 } } )
            simulate( 22 )
        ''')
        self.assertEqual(self.lua.eval('ComponentGetValue2( EntityGetFirstComponent( SHOT, "ProjectileComponent" ), "mWhoShot" )'),
                         self.lua.globals().PLAYER)
        self.no_errors()

    def test_detection_places_the_field_at_the_nearest_enemy(self):
        self.cast("element=fire;form=field;b=sense:1")
        e = self.entity_with("AreaDamageComponent")
        x, y = self.lua.eval(f"EntityGetTransform( {e} )")[:2]
        ex, ey = self.lua.eval("EntityGetTransform( ENEMIES[3] )")[:2]
        self.assertLess(math.hypot(x - ex, y - ey), 6)

    def test_cloud_follows_enemies(self):
        self.cast("element=water;form=rain;b=homing:1", tx=60, ty=-60)
        cloud = self.lua.eval('(function() for id, e in pairs( W.entities ) do if e.file:find( "carriers/cloud_", 1, true ) then return id end end end)()')
        g = self.lua.globals()
        g.CLOUD = cloud
        x0, y0 = self.lua.eval("EntityGetTransform( CLOUD )")[:2]
        ex, ey = self.lua.eval("EntityGetTransform( ENEMIES[3] )")[:2]
        self.lua.execute("simulate( 30 )")
        x1, y1 = self.lua.eval("EntityGetTransform( CLOUD )")[:2]
        self.assertLess(math.hypot(x1 - ex, y1 - (ey - 36)), math.hypot(x0 - ex, y0 - (ey - 36)))
        self.no_errors()

    def test_ring_grows(self):
        def radius(data):
            made = self.cast(data)
            return self.lua.eval(f"effect_params( {list(made.values())[0]} ).radius")
        self.assertGreater(radius("element=fire;form=ring;b=grow:1"), radius("element=fire;form=ring;b="))

    def test_forms_of_the_game_s_own_elements(self):
        effect = self.lua.eval("function(e, f) local x = dictionary_effect(e, f) return x.carrier, x.at end")
        self.assertEqual(effect("thunder", "dispersion")[0], "nova")
        for element in ("vacuum", "beam", "thunder", "ball_lightning"):
            self.assertEqual(effect(element, "ring")[0], "ring", element)
            # the circle round the caster, not the game's electric field at the cursor (a player's report)
            self.assertEqual(effect(element, "field"), ("field", "self"), element)
        for element in ("vacuum", "beam", "ball_lightning"):
            self.assertEqual(effect(element, "rain"), ("cloud", "sky"), element)

    def test_native_projectiles_load_their_base_and_tolerate_repeated_vanilla_attributes(self):
        g = self.lua.globals()
        for name in ("orb_laseremitter_weak", "ball_lightning", "laser", "lightning"):
            shot = g.EntityLoad(f"data/entities/projectiles/deck/{name}.xml", 0, 0)
            self.assertTrue(g.EntityHasTag(shot, "projectile"), name)
            self.assertEqual(1, len(g.EntityGetComponent(shot, "VelocityComponent")), name)
            projectile = g.EntityGetFirstComponent(shot, "ProjectileComponent")
            self.assertTrue(projectile, name)
            self.assertGreater(g.ComponentGetValue2(projectile, "lifetime"), 0)
        self.no_errors()

    def test_native_orbs_hang_in_front_or_fly_from_the_hand_as_drawn(self):
        g = self.lua.globals()
        for element in ("vacuum", "beam", "thunder", "ball_lightning"):
            for hanging in (True, False, True):
                data = f"element={element};form=levitation;" + ("floats=true;" if hanging else "") + "b=float:1"
                self.cast(data, tx=100, ty=g.GROUND - 8)
                shot = self.entity_with("ProjectileComponent")
                vel = g.EntityGetFirstComponent(shot, "VelocityComponent")
                x = g.EntityGetTransform(shot)[0]
                vx = g.ComponentGetValue2(vel, "mVelocity")[0]
                if hanging:
                    self.assertEqual(60, x, element)
                    self.assertEqual(0, vx, element)
                else:
                    self.assertLess(x, 10, element)
                    self.assertGreater(vx, 0, element)
        self.no_errors()

    def record(self):
        """a new world, where the real particles (MATTER) and the cosmetic ones (COSMETIC) made from now on are kept:
        { material, x, y }"""
        self.lua.execute('''
            make_world(); W.frame = 1000; W.damage = 0
            MATTER, COSMETIC = {}, {}
            CREATE_PARTICLE = CREATE_PARTICLE or GameCreateParticle
            function GameCreateParticle( m, x, y, ... )
                MATTER[#MATTER + 1] = { m, x, y }
                return CREATE_PARTICLE( m, x, y, ... )
            end
            CREATE_COSMETIC = CREATE_COSMETIC or GameCreateCosmeticParticle
            function GameCreateCosmeticParticle( m, x, y, ... )
                COSMETIC[#COSMETIC + 1] = { m, x, y }
                return CREATE_COSMETIC( m, x, y, ... )
            end
        ''')

    def field_matter(self, data, frames=150):
        """where a field's matter appeared while it lasted, as distances from its middle; the field (cast alone in a new
        world)"""
        self.record()
        self.cast(data)
        field = self.entity_with("AreaDamageComponent")
        x, y = self.lua.eval(f"EntityGetTransform( {field} )")[:2]
        self.lua.execute(f"simulate( {frames} )")
        matter = [(m[1], math.hypot(m[2] - x, m[3] - y)) for m in self.lua.eval("MATTER").values()]
        return matter, field

    def test_field_keeps_its_matter_on_its_circle(self):
        """Players saw the circle of fire, water, sand, smoke run out as a wave: the game's circle spell it was built on
        grows its ring out to 256 pixels. The field's matter stays on its own circle, where its damage is"""
        # (Earth's matter is soil - a player: "the earth sigil creates sand, not dirt" - Sand's is sand)
        for element, material in (("fire", "fire"), ("water", "water"), ("earth", "soil"), ("sand", "sand"), ("smoke", "smoke")):
            matter, _ = self.field_matter(f"element={element};form=field;b=")
            self.assertGreater(len(matter), 20, element)
            self.assertEqual({material}, {m for m, _ in matter}, element)
            self.assertLess(max(d for _, d in matter), 33, element)
            self.assertGreater(min(d for _, d in matter), 31, element)
        # not through the ground under the caster: the circle's lower part lies in it
        self.field_matter("element=water;form=field;b=")
        ground = self.lua.eval("GROUND")
        self.assertFalse([m[3] for m in self.lua.eval("MATTER").values() if m[3] > ground], "matter under the ground")
        # Crystal's ice would wall the caster in: its circle is sparks alone
        matter, _ = self.field_matter("element=crystal;form=field;b=")
        self.assertEqual([], matter)
        self.no_errors()

    def test_expansion_makes_the_field_s_circle_bigger(self):
        """A player: the circle around isn't affected by Expansion - its damage area grew, its sparks and matter didn't"""
        def circle(data):
            matter, field = self.field_matter(data, frames=60)
            emitter = self.lua.eval(f'EntityGetFirstComponent( {field}, "ParticleEmitterComponent" )')
            lo, hi = self.lua.eval(f'ComponentGetValue2( {emitter}, "area_circle_radius" )')
            return hi, max(d for _, d in matter)
        sparks, matter = circle("element=fire;form=field;b=")
        big_sparks, big_matter = circle("element=fire;form=field;b=grow:1")
        self.assertGreater(big_sparks, sparks * 1.3)
        self.assertGreater(big_matter, matter * 1.3)
        self.no_errors()

    def test_plasma_is_no_fire_in_the_wave_and_the_field(self):
        """A player: Convergence on a fire wave or circle gave a fire wave, not the plasma one the book promised - Plasma's
        wave and field shone with fire's matter. They glow with plasma of their own now, and its wave strikes harder"""
        def wave(element):
            self.record()
            self.cast(f"element={element};form=dispersion;force=0.5;b=")
            self.lua.execute("simulate( 25 )")
            matter = {m[1] for m in self.lua.eval("MATTER").values()}
            glow = [m for m in self.lua.eval("COSMETIC").values() if m[1] == "plasma_fading_pink"]
            return self.lua.eval("W.damage"), matter, len(glow)
        fire, fire_matter, fire_glow = wave("fire")
        plasma, plasma_matter, plasma_glow = wave("plasma")
        self.assertIn("fire", fire_matter)
        self.assertEqual(0, fire_glow)
        self.assertNotIn("fire", plasma_matter)
        self.assertGreater(plasma_glow, 50)
        self.assertGreater(fire, 0)
        self.assertAlmostEqual(plasma, fire * self.lua.eval("DICTIONARY_CONDENSED_WAVE"), places=3)
        # the circle round the caster: plasma glowing on it, no fire
        matter, field = self.field_matter("element=plasma;form=field;b=", frames=60)
        self.assertEqual([], matter)
        x, y = self.lua.eval(f"EntityGetTransform( {field} )")[:2]
        glow = [math.hypot(m[2] - x, m[3] - y) for m in self.lua.eval("COSMETIC").values() if m[1] == "plasma_fading_pink"]
        self.assertGreater(len(glow), 30)
        self.assertLess(max(glow), 33)
        self.no_errors()

    def test_field_gives_its_element_s_touch_to_whom_is_inside(self):
        """The notes say the circle of fire sets on fire, of water wets...: the creatures inside take it"""
        self.lua.execute('''
            TOUCHED = {}
            function LoadGameEffectEntityTo( target, file ) TOUCHED[#TOUCHED + 1] = { target, file } return 0 end
        ''')
        self.lua.execute("EntitySetTransform( ENEMIES[3], 20, GROUND - 4 )")
        self.cast("element=thunder;form=field;b=")
        self.lua.execute("simulate( 90 )")
        touched = [(t[1], t[2]) for t in self.lua.eval("TOUCHED").values()]
        enemy = self.lua.eval("ENEMIES[3]")
        self.assertIn((enemy, "data/entities/misc/effect_electricity.xml"), touched)
        # only the creatures inside: the enemy 120 px away is not
        self.assertNotIn(self.lua.eval("ENEMIES[1]"), [t for t, _ in touched])
        # an element with no touch (wind) gives none
        self.lua.execute("TOUCHED = {}; make_world(); W.frame = 1000; EntitySetTransform( ENEMIES[3], 20, GROUND - 4 )")
        self.cast("element=wind;form=field;b=")
        self.lua.execute("simulate( 90 )")
        self.assertEqual([], list(self.lua.eval("TOUCHED").values()))
        self.no_errors()


if __name__ == "__main__":
    unittest.main(verbosity=2)
