"""The Test Book (files/test_book.lua): every seal on its pages compiles and casts, the pages hold every sign that does
something with every element and form (the pairs tests/test_sign_effects.py checks) and every sign each way of
manifesting takes, its sections lead to their pages, and a click on a page in the open book makes that seal the one the
book casts. The notes beside its pages (files/spell_notes.lua) tell every sign, and their numbers are what is cast; a
seal drawn in a book has them too, under the book while the mouse is over it.

python tests/test_test_book.py
"""
import collections
import unittest

from harness import WORLD_FILES, bare_world, load_cast, load_mod, load_reader
import run_tests as R


def spell_fields(data):
    """'element=fire;...;b=pull:2' -> ({field: value}, {behavior: weight}) of the seal itself (not those inside it)"""
    fields = dict(kv.split("=", 1) for kv in data.split("&")[0].split(";") if "=" in kv)
    behaviors = {}
    for part in filter(None, fields.get("b", "").split(",")):
        key, w = part.split(":")
        behaviors[key] = float(w)
    return fields, behaviors


class Pages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lua = lua = load_reader()
        lua.execute('dofile_once( "mods/witch_notebook/files/sigils.lua" )')
        lua.execute('dofile_once( "mods/witch_notebook/files/test_book.lua" )')
        cls.pages = list(lua.eval("TestBook.pages()").values())

    def test_every_page_compiles(self):
        self.assertEqual([], list(self.lua.eval("TestBook.errors").values()))
        self.assertGreater(len(self.pages), 5000)
        keys = [p["key"] for p in self.pages]
        self.assertEqual(len(keys), len(set(keys)))
        strokes = self.lua.eval("TestBook.strokes")
        for p in self.pages[::97]:
            self.assertGreater(len(strokes(p)), 2, p["key"])

    def test_sections_lead_to_their_pages(self):
        """groups, items and parts begin in the order of the pages and each holds the pages of its own title"""
        starts = []
        for g in self.lua.eval("TestBook.sections()").values():
            items = list(g["items"].values())
            self.assertEqual(g["page"], items[0]["page"])
            for item in items:
                parts = list(item["parts"].values())
                self.assertEqual(item["page"], parts[0]["page"])
                for part in parts:
                    starts.append(part["page"])
                    self.assertEqual(self.pages[part["page"] - 1]["title"], item["name"] + " - " + part["name"])
        self.assertEqual(starts, sorted(starts))
        self.assertEqual(1, starts[0])

    def test_every_sign_with_every_element_and_form(self):
        """each sign's behavior that works on what an element makes in a form has a page there (the empty ring takes no
        signs); each way of manifesting has a page with each sign it takes"""
        lua = self.lua
        carrier_of = lua.eval("function(e, f, fl) local x = dictionary_effect(e, f, fl) return x and x.carrier end")
        works = lua.eval("dictionary_behavior_works")
        looks = lua.eval("DICTIONARY_LOOKS")
        behaviors = [b["key"] for b in lua.eval("DICTIONARY_BEHAVIORS").values() if b["key"] not in ("thrust", "float")]
        have, own = collections.defaultdict(set), collections.defaultdict(set)
        for p in self.pages:
            f, b = spell_fields(p["spell"])
            if f.get("manifest") or f.get("shape"):
                own[f.get("manifest") or f.get("shape")] |= set(b)
            elif f["element"] != "shockwave":
                have[(f["element"], carrier_of(f["element"], f["form"], True if f.get("floats") == "true" else None))] |= set(b)
        missing = [f"{element}/{carrier}: {k}" for (element, carrier), got in sorted(have.items()) for k in behaviors
                   if works(k, carrier) and k not in got and not (k == "scatter" and not (looks[element] and looks[element]["material"]))]
        self.assertGreater(len(have), 150)
        self.assertEqual([], missing)
        signs = lua.eval("DICTIONARY_MANIFEST_SIGNS")
        missing = [f"{key}: {sorted(set(signs[key].keys()) - got)}" for key, got in own.items()
                   if signs[key] and set(signs[key].keys()) - got]
        self.assertEqual([], missing)


class Casting(unittest.TestCase):
    """Every page's seal is cast with the Test Book in hand and makes something; the seals that manifest in a way of
    their own are cast in the small world (as tests/test_sign_effects.py does) and run a few frames without an error"""

    @classmethod
    def setUpClass(cls):
        reader = load_reader()
        reader.execute('dofile_once( "mods/witch_notebook/files/sigils.lua" )')
        reader.execute('dofile_once( "mods/witch_notebook/files/test_book.lua" )')
        spells = sorted({p["spell"] for p in reader.eval("TestBook.pages()").values()})
        cls.own = [d for d in spells if "manifest=" in d or "shape=" in d]
        cls.carried = [d for d in spells if d not in cls.own]

    def test_every_page_casts(self):
        lua = load_cast()
        G = lua.globals()
        errors = []
        for data in self.carried:
            # what one seal leaves in the run's globals (a quill drawing, a cloak casting) doesn't hold the next one back
            lua.execute("for k in pairs( globals ) do globals[k] = nil end")
            G.shots = lua.table()
            book = G.make_book(data, "test")
            controls, holder = G.make_controls(1, 0, 100, 0)
            try:
                made = G.spellbook_use(book, holder, controls, 100)
                if not list(G.shots.values()) and not (made and list(made.values())):
                    errors.append(f"{data}: nothing cast")
            except Exception as e:  # noqa: BLE001
                errors.append(f"{data}: {str(e).splitlines()[0]}")
        self.assertGreater(len(self.carried), 4000)
        self.assertEqual([], errors[:10], f"{len(errors)} of {len(self.carried)}")

    def test_every_way_of_manifesting_casts(self):
        lua = bare_world(WORLD_FILES + ["files/carriers.lua"])
        lua.execute("carriers_create()")
        cast = lua.eval('''function( data )
            W.errors = {}; make_world(); W.frame = 1000
            cast_spell( PLAYER, parse_spell_data( data ), 0, GROUND - 8, 0.99, -0.13, 150, -20, W.frame, nil )
            simulate( 5 )
            local errors = {}
            for _, e in ipairs( W.errors ) do errors[#errors + 1] = tostring( e ) end
            return table.concat( errors, "; " )
        end''')
        errors = []
        for data in self.own:
            try:
                err = cast(data)
                if err:
                    errors.append(f"{data}: {err}")
            except Exception as e:  # noqa: BLE001
                errors.append(f"{data}: {str(e).splitlines()[0]}")
        self.assertGreater(len(self.own), 300)
        self.assertEqual([], errors[:10], f"{len(errors)} of {len(self.own)}")


class Notes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_mod()
        cls.pages = list(cls.mod.eval("TestBook.pages()").values())

    def test_carousel_gains_two_lights_per_piercing_sign_up_to_eight(self):
        for n in (1, 3, 5):
            notes = self.mod.globals().spell_notes(f"element=light;form=levitation;manifest=carousel;b=pierce:{n}")
            self.assertIn(f"Piercing: adds {min(8, n * 2)} lights", [line.text for line in notes.values()])

    def test_native_orbs_describe_their_actual_origin(self):
        for element in ("vacuum", "beam", "thunder", "ball_lightning"):
            page = f"element={element};form=levitation;b=float:1"
            for flag, text in ((";floats=true", "hangs before you"), ("", "flies from the hand")):
                self.assertIn(text, self.mod.eval("spell_notes")(page + flag)[1].text, element)

    def test_wave_notes_describe_where_the_wave_starts_and_which_way_it_runs(self):
        notes = self.mod.eval("spell_notes")
        for signs, phrase in (("", "from you"), ("aim:1", "from the cursor"), ("sense:1", "from the nearest enemy"),
                              ("pull:1", "in towards you"), ("pull:1,project:1", "in towards the cursor")):
            title = notes("element=water;form=dispersion;b=" + signs)[1].text
            self.assertIn(phrase, title)
            if "from you" != phrase:
                self.assertNotIn("from you", title)
        shock = notes("element=shockwave;form=burst")[1].text
        self.assertIn("damage", shock)
        self.assertNotIn("harms nothing", shock)

    def test_detection_moves_a_rain_of_shots_without_turning_it_into_a_cloud(self):
        g = self.mod.globals()
        sky = "element=wind;form=rain;b=sense:1,homing:1"
        self.assertEqual(7, g.spell_numbers(sky).shots)
        told = " ".join(line.text for line in g.spell_notes(sky).values())
        self.assertIn("above the nearest enemy", told)
        self.assertIn("turns towards enemies", told)
        self.assertNotIn("A cloud", told)
        self.assertIn("A cloud over the nearest enemy", g.spell_notes("element=water;form=rain;b=sense:1")[1].text)

    def test_wave_and_ring_signs_use_their_own_scaling(self):
        notes = self.mod.eval("spell_notes")
        for form in ("dispersion", "ring"):
            for key, factor in (("grow", "x1.7"), ("shrink", "x0.59")):
                page = f"element=fire;form={form};b={key}:3,strong:6"
                signs = " ".join(line.text for line in notes(page).values() if line.kind == "sign")
                self.assertIn(factor, signs)
                self.assertIn("hits x1.6", signs)
                self.assertNotIn("lasts", signs)
        field = notes("element=fire;form=field;b=grow:2,strong:1")
        signs = " ".join(line.text for line in field.values() if line.kind == "sign")
        self.assertIn("bigger, x2.0", signs)
        self.assertIn("hits x1.3, lasts x1.25", signs)

    def test_piercing_describes_the_actual_number_of_shots(self):
        for form, count, text in (("burst", 1, "3 shots at once"), ("column", 1, "the shot passes"),
                                  ("burst", 5, "5 shots at once")):
            page = f"element=earth;form={form};b=pierce:{count}"
            notes = self.mod.eval("spell_notes")(page)
            self.assertIn(text, " ".join(line.text for line in notes.values() if line.kind == "sign"))

    def test_aimed_effects_describe_detection_priority_and_rampart_origin(self):
        notes = self.mod.eval("spell_notes")
        for carrier in ("field", "dispersion"):
            for aim in ("aim", "homing", "project"):
                page = f"element=water;form={carrier};b=sense:1,{aim}:1"
                lines = notes(page)
                self.assertIn("nearest enemy", lines[1].text)
                self.assertIn("at the cursor if no enemy is in reach", " ".join(line.text for line in lines.values()))
        for form in ("rain", "burst"):
            self.assertIn("nearest enemy", notes(f"element=thunder;form={form};b=sense:1")[1].text)
        rampart = notes("element=earth;form=dispersion;resonance=rampart;b=aim:1,solid:1")
        self.assertIn("wave's center", " ".join(line.text for line in rampart.values()))

    def test_blade_dance_cuts_without_applying_the_rings_elemental_status(self):
        def told(extra):
            page = "element=fire;form=ring" + extra
            return " ".join(line.text for line in self.mod.eval("spell_notes")(page).values())

        self.assertIn("sets on fire", told(""))
        blades = told(";resonance=blades;b=point:1")
        self.assertIn("slice damage", blades)
        self.assertNotIn("sets on fire", blades)

    def test_notes_distinguish_direct_damage_from_material_rain(self):
        def told(element, form):
            return " ".join(line.text for line in self.mod.globals().spell_notes(f"element={element};form={form}").values())

        for form in ("field", "dispersion"):
            self.assertIn("slice damage", told("crystal", form))
            self.assertNotIn("ice+slice", told("crystal", form))
        self.assertIn("ice+slice damage", told("crystal", "column"))
        self.assertNotIn("knocks back", told("wind", "field"))
        self.assertNotIn("projectile damage", told("water", "rain"))
        self.assertIn("projectile damage", told("wind", "rain"))
        self.assertIn("soil", told("earth", "rain"))

    def test_named_seals_describe_only_the_magic_the_page_casts(self):
        g = self.mod.globals()
        self.mod.execute('dofile_once("mods/witch_notebook/files/grimoire.lua")')

        def told(data):
            return " ".join(line.text for line in g.spell_notes(data).values())

        heal = g.GRIMOIRE_BY_KEY.healingcraft.spell
        self.assertNotIn("Purification:", told(heal))
        pouch = g.GRIMOIRE_BY_KEY.pouch_guidance.spell
        self.assertNotIn("Inside it,", told(pouch))
        self.assertNotIn("Cooling:", told(pouch))
        self.assertNotIn("Linked,", told(g.GRIMOIRE_BY_KEY.boilfire_dragon.spell))
        dragon = g.GRIMOIRE_BY_KEY.water_dragon.spell
        self.assertNotIn("Purification:", told(dragon))
        self.assertIn("lasts longer", told(dragon))
        # A player can still add a working sign, including to a page from an earlier version.
        old = "element=crystal;form=column;named=water_dragon;b=grow:2,purify:2"
        self.assertIn("Expansion:", told(old))
        self.assertNotIn("Purification:", told(old))
        self.assertIsNone(g.spell_numbers(old).hit)
        free = "element=water;form=column;b=purify:1&sub:element=wind&link:element=fire"
        for phrase in ("Inside it,", "Linked,", "Purification:"):
            self.assertIn(phrase, told(free))

    def test_swift_ink_notes_give_the_actual_delay_for_each_book(self):
        g = self.mod.globals()
        for key in ("book", "tome", "quire"):
            for form in ("column", "field"):
                page = "element=fire;form=" + form + ";ink=swift:1"
                book = g.BOOKS[key]
                frames = g.seal_cast_delay(book, g.parse_spell_data(page))
                text = " ".join(line.text for line in g.spell_notes(page, None, book).values())
                self.assertIn(f"Recharges in {frames / 60:.2f} s", text)
                self.assertNotIn("beyond the book", text)

    def test_forbidden_warning_follows_the_cast_and_the_ink_of_each_seal(self):
        g = self.mod.globals()
        def lines(data):
            return list(g.spell_notes(data).values())

        free = "element=fire;form=column"
        marked = free + ";glaives=2;forbidden=true"
        frenzy = "element=fire;form=field;resonance=frenzy;b=strong:1;forbidden=true"
        for data in (marked, frenzy, "element=ice;named=healingcraft", "element=smoke;named=memory_erasure",
                     "element=stone;named=petrification"):
            for share in (.49, .5):
                with self.subTest(data=data, share=share):
                    notes = lines(f"{data};ink=clear:{share}")
                    warning = [line.text for line in notes if line.kind == "warning"]
                    self.assertEqual(1, len(warning))
                    self.assertIn("Forbidden", warning[0])
                    self.assertIn("Knights Moralis", warning[0])
                    self.assertEqual(share >= .5, "hidden" in warning[0])
                    if share >= .5:
                        self.assertNotIn("will come", " ".join(line.text for line in notes))
                        self.assertNotIn("come for it", " ".join(line.text for line in notes))
        for tag in ("sub", "link"):
            nested = f"&{tag}:element=light;named=petrification"
            for base, hidden in ((free, False), (free + ";ink=clear:1", True)):
                warning = [line.text for line in lines(base + nested) if line.kind == "warning"]
                self.assertEqual(1, len(warning))
                self.assertEqual(hidden, "hidden" in warning[0])
            self.assertFalse(any(line.kind == "warning" for line in lines("element=light;named=carousel" + nested)))
        self.assertFalse(any(line.kind == "warning" for line in lines(free)))

    def test_mixed_ink_notes_tell_when_the_knights_can_see_a_seal(self):
        notes = self.mod.eval("spell_notes")

        def told(mix):
            page = "element=fire;form=column;ink=" + mix
            return " ".join(line.text for line in notes(page).values() if line.kind == "ink")

        self.assertIn("still visible to the Knights (needs 50%)", told("clear:0.49"))
        self.assertIn("hides the seal from the Knights", told("clear:0.5"))
        self.assertIn("reduces the loss", told("oil:0.2"))
        self.assertIn("Oil Ink (97%)", told("oil:0.97"))
        self.assertIn("does not run", told("oil:0.95"))
        self.assertNotIn("twice", told("blood:0.6,azure:0.4"))

    def test_rounding_ink_shares_keeps_the_total_and_cannot_unlock_protection(self):
        g = self.mod.globals()
        def saved(**shares):
            return dict(g.ink_mix(g.ink_mix_data(self.mod.table(**shares))))

        self.assertLess(saved(clear=.4999)["clear"], .5)
        self.assertEqual(.5, saved(clear=.5)["clear"])
        self.assertLess(saved(oil=.9499)["oil"], .95)
        self.assertEqual(.95, saved(oil=.95)["oil"])
        for mix in (saved(clear=.498, gold=.502), saved(blood=.335, azure=.335, swift=.33),
                    saved(azure=1/3, gold=1/3, swift=1/3)):
            self.assertAlmostEqual(1, sum(mix.values()), msg=mix)
        self.assertEqual({"gold": .6}, saved(ink=.36, gold=.6, clear=.04))

    def test_every_page_tells_its_sign(self):
        notes = self.mod.eval("TestBook.notes")
        missing = []
        for p in self.pages:
            lines = list(notes(p).values())
            self.assertEqual("head", lines[0]["kind"], p["key"])
            # a resonance tells the signs it is made of in its own line (files/resonances.lua)
            signs = [l["text"] for l in lines if l["kind"] in ("sign", "resonance")]
            if p["sign"] not in ("plain", "alone", "nothing inside") and not p["sign"].startswith("with ") and not signs:
                missing.append(p["name"])
        self.assertEqual([], missing[:10], len(missing))

    def test_the_numbers_are_what_is_cast(self):
        """lifetime, speed, damage, blast, a field's radius and damage, the number of shots: as the small world has them"""
        numbers = self.mod.eval("spell_numbers")
        looks = self.mod.eval("DICTIONARY_LOOKS")
        lua = bare_world(WORLD_FILES + ["files/carriers.lua"])
        lua.execute("carriers_create()")
        measure = lua.eval('''function( data )
            W.errors = {}; make_world(); W.frame = 1000
            local first = W.next_id
            cast_spell( PLAYER, parse_spell_data( data ), 0, GROUND - 8, 0.99, -0.13, 150, -20, W.frame, nil )
            local out = { shots = 0 }
            for id = first, W.next_id - 1 do
                local e = W.entities[id]
                local p = e and e.file:find( "/carriers/", 1, true ) and EntityGetFirstComponentIncludingDisabled( id, "ProjectileComponent" )
                local a = e and e.file:find( "/carriers/", 1, true ) and EntityGetFirstComponentIncludingDisabled( id, "AreaDamageComponent" )
                if p then
                    local vx, vy = ComponentGetValue2( EntityGetFirstComponentIncludingDisabled( id, "VelocityComponent" ), "mVelocity" )
                    local r = ComponentObjectGetValue2( p, "config_explosion", "explosion_radius" )
                    out.shots, out.lasts, out.speed = out.shots + 1, ComponentGetValue2( p, "lifetime" ), math.sqrt( vx * vx + vy * vy )
                    out.generic, out.blast = ComponentGetValue2( p, "damage" ), r and r > 0 and r or nil
                    out.splash = e.file:find( "/splash_", 1, true ) ~= nil
                elseif a then
                    out.radius, out.dpf = ComponentGetValue2( a, "circle_radius" ), ComponentGetValue2( a, "damage_per_frame" )
                    out.lasts = ComponentGetValue2( EntityGetFirstComponentIncludingDisabled( id, "LifetimeComponent" ), "lifetime" )
                end
            end
            return out
        end''')
        base = self.mod.eval("DICTIONARY_CARRIER_BASE")
        every = base["field_every"]
        wrong, checked = [], 0
        for p in self.pages:
            n = numbers(p["spell"])
            if not n["lasts"] or n["lights"]:
                continue  # told only for the shots, the orbs and the fields the mod builds itself
            m = measure(p["spell"])
            look = looks[spell_fields(p["spell"])[0]["element"]]
            pairs = [("lasts", n["lasts"], m["lasts"]), ("speed", n["speed"] or 0, m["speed"] or 0), ("blast", n["blast"], m["blast"]),
                     ("radius", n["radius"], m["radius"])]
            if n["hit"] is not None:
                # a splash's drop deals a share of the element's damage (carriers.lua)
                share = base["splash_damage"] if m["splash"] else 1
                pairs.append(("hit", n["hit"], (m["generic"] + share * sum((look["damage"] or {}).values())) * 25))
            if n["dps"] is not None:
                pairs.append(("dps", n["dps"], m["dpf"] * 60 / every * 25))
            if n["shots"] is not None:
                pairs.append(("shots", n["shots"], m["shots"]))
            for key, told, cast in pairs:
                if not told and not cast:
                    continue
                checked += 1
                if told is None or cast is None or abs(told - cast) > 0.02 * max(abs(told), abs(cast), 1) + 0.6:
                    wrong.append(f"{p['name']}: {key} told {told}, cast {cast}")
        self.assertGreater(checked, 10000)
        self.assertEqual([], wrong[:10], len(wrong))


class DrawnSeals(unittest.TestCase):
    def test_the_notes_of_a_drawn_seal_under_the_mouse(self):
        import random
        lua = load_mod()
        lua.execute(R.CARRY_ALL + "said = {} function GuiText( g, x, y, text ) said[#said + 1] = text end")
        G = lua.globals()
        R.open_book(G)
        random.seed(3)
        R.draw_on_blank(G, R.column_seal(lua, "fire"))
        for _ in range(30):
            G.notebook_update()
        view = G.notebook_view()[0]
        G.mouse[1], G.mouse[2] = view.back.x + 90, view.back.y + 90
        lua.execute("said = {}")
        G.notebook_update()
        text = " ".join(lua.eval("said").values())
        self.assertIn("A shot of fire flies from the hand", text)
        self.assertIn("hits for", text)
        # the part under the mouse: what it was read as and what it does, written under it - one part at a time
        named = set()
        for dx in range(-40, 41, 4):
            for dy in range(-60, 61, 4):
                G.mouse[1], G.mouse[2] = view.back.x + 90 + dx, view.back.y + 90 + dy
                lua.execute("said = {}")
                G.notebook_update()
                parts = [t for t in lua.eval("said").values() if t.startswith(("Fire:", "Column:"))]
                self.assertLessEqual(len(parts), 1, parts)
                named.update(parts)
        self.assertEqual({"Fire: the element", "Column: flies"}, named)
        # ... over the ring's edge, away from any part: no part named
        G.mouse[1], G.mouse[2] = view.back.x + 90, view.back.y + 2
        lua.execute("said = {}")
        G.notebook_update()
        self.assertFalse([t for t in lua.eval("said").values() if t.startswith(("Fire:", "Column:"))])
        # the inks a seal is drawn with: the blood's numbers are its average, the golden glows
        notes = lua.eval("spell_notes")
        plain = "element=fire;form=column;force=0.6;focus=0.7;spread=-0.4;range=0.4;lifetime=0;stability=1;precision=1;b=thrust:2"
        told = [l["text"] for l in notes(plain + ";ink=blood:0.7,gold:0.3").values()]
        self.assertTrue(any(t.startswith("Blood Ink (70%)") for t in told), told)
        numbers = lua.eval("spell_numbers")
        self.assertGreater(numbers(plain + ";ink=blood:1")["hit"], numbers(plain)["hit"])
        self.assertGreater(numbers(plain + ";ink=azure:1")["lasts"], numbers(plain)["lasts"])


class InTheBook(unittest.TestCase):
    def test_click_a_page_and_jump_to_a_section(self):
        lua = load_mod()
        lua.execute(R.CARRY_ALL + '''
            books_carried[#books_carried + 1] = 14
            book_keys[14] = "test"
        ''')
        G = lua.globals()
        R.open_book(G)
        for _ in range(100):
            G.notebook_update()
        G.buttons[900104] = True; G.notebook_update(); G.buttons[900104] = False  # the Test Book's name over the book
        for _ in range(40):
            G.notebook_update()
        view, blank = G.notebook_view()
        self.assertIsNone(blank)  # nothing to draw on
        pages = lua.eval("TestBook.pages()")
        R.click(G, view.front.x + 90, view.front.y + 90)
        self.assertEqual(G.globals["witch_notebook.test.active_wiki"], pages[2]["key"])
        self.assertEqual(G.globals["witch_notebook.test.active_spell"], pages[2]["spell"])
        self.assertTrue(G.globals["witch_notebook.test.active_strokes"])
        # the third group, Mixes: the book turns to its first page
        mixes = lua.eval("TestBook.sections()")[3]
        G.buttons[900203] = True; G.notebook_update(); G.buttons[900203] = False
        for _ in range(120):
            G.notebook_update()
        G.key_b = True; G.notebook_update(); G.key_b = False
        spread = int(G.globals["witch_notebook.test.spread"])
        self.assertEqual(spread, (mixes["page"] + 1) // 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
