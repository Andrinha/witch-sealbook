"""The held book's seal wheel, driven through notebook_update with the book and its real saved pages.

    python tests/test_book_wheel.py
"""
import math
import random
import unittest

import run_tests as R
from harness import bare_runtime, load_cast, load_mod, read_mod_file, STUBS

PREFIX = "witch_notebook."
KEY = 21  # R
SHEETS = "flame_shot:blood;watershot:azure;grasping_wind:ink;light_beam:ink;spell_of_reduction:ink;" \
         "wall_breaker:ink;sylph_shoes:swift;crystal_shard:ink;water_dragon:ink;ring_of_fire:gold;"


def runtime(sheets="", saved=None):
    lua = load_mod()
    lua.execute('dofile_once("mods/witch_notebook/files/grimoire.lua")')
    lua.execute(R.CARRY_ALL + """
        held_item = 11
        SW, SH = 640, 360
        for _, key in ipairs(BOOK_ORDER) do book_set_owned(key) end
        local click = InputIsMouseButtonJustDown
        function InputIsMouseButtonJustDown(b) return clicked == b or click(b) end
        function InputGetMousePosOnScreen() return mouse[1] * 720 / SH, mouse[2] * 720 / SH end
        function GameIsInventoryOpen() return inventory == true end
        function ModImageMakeEditable() error("image creation after initialization") end
        function ModImageSetPixel() error("painting after initialization") end
        sounds = {}
        function GamePlaySound(bank, event) sounds[#sounds+1] = event end
        function GuiStartFrame() texts, calls = {}, 0 end
        function GuiZSetForNextWidget(g, z) depth = z end
        function GuiImage(g, id, x, y, file, a, sx, sy)
            assert(a >= 0 and a <= 1 and sx > 0 and sy > 0 and file, tostring(file))
            if BookWheel.current then assert(depth < -1000, file) end
            calls = calls + 1
        end
        function GuiGetTextDimensions(g, t, k) return #t * 4 * (k or 1), 9 * (k or 1) end
        function GuiText(g, x, y, text, k)
            texts[#texts+1] = text
            if BookWheel.current then
                local width, height = GuiGetTextDimensions(g, text, k)
                assert(x >= 0 and x+width <= SW and y >= 0 and y+height <= SH, text .. " off screen")
            end
        end
    """)
    g = lua.globals()
    if saved:
        for k, v in saved.items():
            g.globals[k] = v
    if sheets:
        g.globals[g.SHEET_PENDING_VAR] = sheets
    g.notebook_update()
    return lua, g


def star_sheets(g, count=10):
    """Put SHEETS in clockwise order, with the last two at the top and right of the next ring."""
    st = g.BookStore.load("book")
    for i in (1, 3, 5, 7, 2, 4, 6, 8, 9, 10)[:count]:
        g.BookStore.toggle_star(st, i)


def stocked():
    lua, g = runtime(SHEETS)
    star_sheets(g)
    return lua, g


def click_star(g, side="back", scale=1):
    view, _ = g.notebook_view()
    if view.labels:
        x, y = view.labels.x, view.labels.y
    else:
        x = view[side].x
        y = view[side].y + view.size + g.BOOK_LOOKS[view["def"].key].label_gap
    R.click(g, (x + 6) * scale, (y + 5) * scale)


def hold(g, key=KEY, x=320, y=160):
    g.mouse[1], g.mouse[2] = x, y
    g.keys_down[key] = g.pressed[key] = True
    g.notebook_update()
    g.pressed[key] = False
    return g.BookWheel.current


def release(g, key=KEY):
    g.keys_down[key] = False
    g.notebook_update()


def press(g, key=None, button=None):
    if key:
        g.pressed[key] = True
    g.clicked = button
    g.notebook_update()
    g.clicked = None
    if key:
        g.pressed[key] = False


def point(g, dx, dy):
    w = g.BookWheel.current
    g.mouse[1], g.mouse[2] = (w.x + dx) * w.scale, (w.y + dy) * w.scale
    g.notebook_update()
    return w.focus


def bearing(g, degrees, radius=78):
    a = math.radians(degrees)
    return point(g, radius * math.sin(a), -radius * math.cos(a))


class Wheel(unittest.TestCase):
    def test_idle_book_name_uses_unshadowed_ink_only_on_parchment(self):
        lua, g = runtime()
        lua.execute("""
            local draw = GuiText
            fonts = {}
            function GuiText(gui, x, y, text, scale, font)
                fonts[text] = font
                draw(gui, x, y, text, scale)
            end
        """)
        for item, name in ((11, "Spellbook"), (12, "Palm Quire"), (13, "Great Tome")):
            g.held_item = item
            hold(g)
            self.assertEqual(g.BOOK_PAPER_FONT, g.fonts[name])
            self.assertEqual("", g.fonts["No seals yet"])
            release(g)

    def test_book_and_wheel_share_one_full_screen_fade_behind_everything(self):
        lua, g = stocked()
        lua.execute("""
            local begin, image = GuiStartFrame, GuiImage
            function GuiStartFrame(...)
                begin(...)
                shade, back = nil, -math.huge
            end
            function GuiColorSetForNextWidget(_, r, g, b, a) tint = {r, g, b, a} end
            function GuiImage(gui, id, x, y, file, a, sx, sy)
                image(gui, id, x, y, file, a, sx, sy)
                if file == NOTEBOOK_INK_IMAGE and x == 0 and y == 0 then
                    assert(not shade, "two dimming layers")
                    shade = {w=sx*2, h=sy*2, tint=tint, alpha=a, z=depth}
                else
                    back = math.max(back, depth)
                end
            end
        """)

        def capture():
            shade = g.shade
            self.assertIsNotNone(shade)
            self.assertAlmostEqual(g.SW, shade.w)
            self.assertAlmostEqual(g.SH, shade.h)
            self.assertGreater(shade.z, g.back)
            self.assertLess(shade.z, -1000)
            return shade.alpha, tuple(shade.tint[i] for i in range(1, 5))

        g.settings[PREFIX + "ui_scale"] = 75
        hold(g)
        wheel = [capture()]
        for _ in range(10):
            g.notebook_update()
            wheel.append(capture())
        self.assertLess(wheel[0][0], wheel[-1][0])
        self.assertEqual(.53, wheel[-1][0])
        release(g)
        for _ in range(8):
            g.notebook_update()
        self.assertIsNone(g.shade)

        for key in ("book", "tome", "quire"):
            g.GlobalsSetValue(g.book_var(key, "opened"), "1")
        R.toggle_book(g)
        book = [capture()]
        for _ in range(10):
            g.notebook_update()
            book.append(capture())
        self.assertEqual(wheel, book)
        for w, h, percent, button, key in ((427, 240, 125, 900103, "tome"), (853.5, 360, 50, 900101, "quire"),
                                           (640, 360, 100, 900007, "quire"), (640, 360, 75, 900002, "quire")):
            g.SW, g.SH = w, h
            g.settings[PREFIX + "ui_scale"] = percent
            R.press_button(g, button)
            g.notebook_update()
            self.assertEqual(key, g.notebook_view()[0]["def"].key)
            self.assertEqual(wheel[-1], capture())
        self.assertTrue(g.BookMouse.calibrating)
        R.toggle_book(g)
        self.assertIsNone(g.shade)

    def test_elements_on_sheets_wheel_and_old_pages_agree_with_the_spell(self):
        _, g = runtime("water_dragon:ink;raincleaver:ink;flame_shot:ink;")
        rows = {r.key: r.element for r in g.sheets_rank(g.GRIMOIRE).values()}
        for element, keys in (("water", ("water_dragon", "raincleaver")),
                              ("wind", ("skysoaring", "wayward_whorlwind")),
                              ("sand", ("sand_cage", "serpents_bed"))):
            for key in keys:
                self.assertEqual(element, rows[key], key)
        st = g.BookStore.load("book")
        saved = dict(g.globals)
        # A Water Dragon from a previous run, the water in Raincleaver's sub-seals,
        # and a Flame Shot in another element, drawn by the player.
        for i, old in enumerate(("crystal", "light", "fire"), 1):
            saved[g.BookStore.seal_var(st, i, "color")] = old
            saved[g.BookStore.seal_var(st, i, "starred")] = str(i)
        dragon = g.BookStore.seal_var(st, 1, "spell")
        saved[dragon] = saved[dragon].replace("element=water", "element=crystal")
        shot = g.BookStore.seal_var(st, 3, "spell")
        saved[shot] = saved[shot].replace("element=fire", "element=earth")

        _, g = runtime(saved=saved)
        w = hold(g)
        for i, element in enumerate(("water", "water", "earth"), 1):
            self.assertEqual(element, w.st.seals[i].color)
            self.assertEqual(g.DICTIONARY_ELEMENTS[element].name, w.slots[i].element)
        self.assertEqual("Water Dragon", g.spell_notes(saved[dragon])[1].text)
        self.assertIn("Earth", g.spell_notes(saved[shot])[1].text)
        self.assertEqual(saved[dragon], g.globals[dragon])

    def test_dye_ties_follow_the_palette_in_any_save_order(self):
        _, g = runtime("flame_shot:ink;")
        st = g.BookStore.load("book")
        star_sheets(g, 1)
        spell = st.seals[1].spell
        for mix, key, share in (("gold:0.5,blood:0.5", "blood", 0.5),
                                ("blood:0.5,gold:0.5", "blood", 0.5),
                                ("blood:0.49,gold:0.51", "gold", 0.51)):
            dye, amount = g.ink_main_dye(g.ink_mix(mix))
            self.assertEqual((key, share), (dye.key, amount))
            st.seals[1].spell = spell + ";ink=" + mix
            w = hold(g)
            self.assertTrue(w.slots[1].drop.endswith("drop_" + key + ".png"))
            release(g)
        self.assertEqual((None, 0), g.ink_main_dye(g.ink_mix("ink:1")))

    def test_game_entrypoint_prepares_the_sheet_images_before_play(self):
        lua = bare_runtime()
        lua.execute(STUBS + """
            function ModLuaFileAppend() end
            function ModMaterialsFileAdd() end
            function EntitySetComponentIsEnabled() end
            dofile_once("mods/witch_notebook/init.lua")
        """ + R.CARRY_ALL + """
            held_item = 11
            function ModImageMakeEditable() error("creating a texture during play") end
            function ModImageSetPixel() error("writing a texture during play") end
            function GuiStartFrame() sheets = 0 end
            function GuiImage(gui, id, x, y, file)
                if file:find("wheel_sheet_") then
                    assert(names[file], file)
                    sheets = sheets + 1
                end
            end
        """)
        g = lua.globals()
        g.OnPlayerSpawned(1)
        g.globals[g.SHEET_PENDING_VAR] = SHEETS
        g.OnWorldPreUpdate()
        g.OnWorldPostUpdate()
        star_sheets(g)
        g.mouse[1], g.mouse[2] = 400, 160
        g.pressed[KEY] = g.keys_down[KEY] = True
        g.OnWorldPreUpdate()
        g.OnWorldPostUpdate()
        self.assertEqual(8, g.sheets)
        self.assertFalse(g.controls_enabled)
        g.pressed[KEY] = False
        g.mouse[1], g.mouse[2] = 460, 100
        g.OnWorldPostUpdate()
        self.assertIn("wheel_sheet_watershot.png", g.BookWheel.current.slots[2].small[3])
        g.OnPausedChanged(True, False)
        self.assertIsNone(g.BookWheel.current)
        self.assertTrue(g.controls_enabled)

    def test_wheel_names_resonances_and_warns_about_forbidden_magic(self):
        _, g = stocked()
        st = g.BookStore.load("book")
        page = st.seals[1]
        saved_name = page.name
        page.spell = "element=fire;form=field;resonance=frenzy;forbidden=true;b=strong:2"
        st.seals[2].spell = "element=water;form=rain;resonance=rain_stitch;b=bind:2"
        hold(g)
        point(g, 0, -70)
        self.assertIn("Forbidden - Frenzy", g.texts.values())
        point(g, 50, -50)
        self.assertIn("Rain Stitch", g.texts.values())
        self.assertEqual(saved_name, page.name)

    def test_wheel_checks_saved_inner_spells_and_ignores_decorative_circles(self):
        _, g = stocked()
        pages = g.BookStore.load("book").seals
        pages[1].spell = "element=water;form=column&sub:element=light;named=petrification"
        pages[2].spell = "element=water;named=water_dragon&sub:element=fire;forbidden=true"
        wheel = hold(g)
        self.assertTrue(wheel.slots[1].forbidden)
        self.assertFalse(wheel.slots[2].forbidden)

    def test_release_uses_real_page_and_keeps_spread_and_ink(self):
        _, g = stocked()
        st = g.BookStore.load("book")
        before = dict(g.globals)
        w = hold(g)
        self.assertFalse(g.controls_enabled)
        self.assertEqual((10, 2, 8), (w.count, w.groups, len(w.slots)))
        self.assertEqual(1, point(g, 0, -60))
        self.assertIn("Page 13", g.texts.values())
        self.assertIn("blood ink", g.texts.values())
        self.assertTrue(w.slots[1].drop.endswith("drop_blood.png"))
        self.assertTrue(w.slots[2].drop.endswith("drop_azure.png"))
        self.assertIsNone(w.slots[3].drop)
        self.assertEqual(before, dict(g.globals))
        # A quick flick: the direction can change even on the last frame.
        g.mouse[1], g.mouse[2] = 390, 90
        release(g)
        self.assertTrue(g.controls_enabled)
        self.assertEqual(2, st.active)
        self.assertEqual("2", g.globals[PREFIX + "active"])
        self.assertEqual(st.seals[2].spell, g.globals[PREFIX + "active_spell"])
        self.assertIn("ink=azure:1", st.seals[2].spell)
        self.assertEqual(g.strokes_encode(g.strokes_thin(st.seals[2].strokes, 3)), g.globals[PREFIX + "active_strokes"])
        self.assertEqual("Spellbook: Watershot", g.component_values.item_name)
        self.assertEqual(before[PREFIX + "spread"], g.globals[PREFIX + "spread"])
        self.assertEqual(1000, g.flask.witch_ink)
        self.assertEqual("ui/item_equipped", g.sounds[len(g.sounds)])
        self.assertIsNone(g.notebook_view())
        # The confirmation fades out on its own without retaining the input.
        for _ in range(27):
            g.notebook_update()
        self.assertEqual((0, 0), (g.calls, len(g.texts)))

    def test_drawn_page_and_drafts_in_a_saved_quire(self):
        _, g = runtime()
        g.held_item = 12
        g.globals[g.BOOK_OPEN_VAR] = "tome"
        # A real, off-center drawing, a draft that used to cast, an unfinished reading and an empty page.
        st = g.BookStore.load("quire")
        data = "element=fire;form=column;stability=1;precision=1;ink=swift:1"
        g.globals[g.book_var("quire", "seals")] = "4"
        for i in range(1, 5):
            g.globals[g.BookStore.seal_var(st, i, "strokes")] = "10,20 20,30 10,40 0,30 10,20"
            g.globals[g.BookStore.seal_var(st, i, "name")] = "My seal"
            g.globals[g.BookStore.seal_var(st, i, "starred")] = str((3, 1, 5, 7)[i-1])
            if i != 4:
                g.globals[g.BookStore.seal_var(st, i, "spell")] = data
        g.globals[g.BookStore.seal_var(st, 1, "draft")] = "1"
        g.globals[g.BookStore.seal_var(st, 3, "reading")] = "1"
        _, g = runtime(saved=dict(g.globals))
        g.held_item = 12
        w = hold(g)
        self.assertEqual((1, 2), (w.count, w.slots[1].index))
        self.assertIsNone(point(g, 60, 0))
        self.assertEqual(1, point(g, 0, -60))
        self.assertIn("Leaf 2", g.texts.values())
        release(g)
        self.assertEqual("tome", g.globals[g.BOOK_OPEN_VAR])
        self.assertEqual(data, g.globals[g.book_var("quire", "active_spell")])
        self.assertIn("15.0,30.0", g.globals[g.book_var("quire", "active_strokes")])
        self.assertIsNone(g.globals[PREFIX + "active"])

    def test_an_earlier_drawing_awakens_without_stealing_the_new_selection(self):
        lua, g = runtime("flame_shot:blood;watershot:ink;")
        for i in (1, 2):
            g.BookStore.toggle_star(g.BookStore.load("book"), i)
        lua.execute("""
            local t = 0
            function GameGetRealWorldTimeSinceStarted() t = t + 0.001 return t end
        """)
        R.open_book(g)
        random.seed(3)
        R.draw_on_blank(g, R.column_seal(lua, "fire"), pause=0)
        R.toggle_book(g)
        w = hold(g)
        self.assertEqual(2, w.count)
        point(g, 70, 0)
        release(g)
        self.assertEqual(1, g.BookReading.waiting())
        saved = dict(g.globals)
        for _ in range(5000):
            if not g.BookReading.waiting():
                break
            g.notebook_update()
        self.assertEqual(0, g.BookReading.waiting())
        self.assertEqual(2, w.st.active)
        self.assertEqual(w.st.seals[2].spell, g.globals[PREFIX + "active_spell"])
        self.assertEqual(2, hold(g).count)
        release(g)
        g.BookStore.toggle_star(w.st, 3)
        w = hold(g)
        self.assertEqual(3, w.count)
        self.assertEqual(5, point(g, 0, 70))
        self.assertIn("Fire, column", g.texts.values())
        release(g)
        self.assertEqual(3, w.st.active)
        self.assertEqual(w.st.seals[3].spell, g.globals[PREFIX + "active_spell"])

        # Save & Quit before the earlier drawing finishes. Opening the book resumes its reading.
        _, g = runtime(saved=saved)
        R.toggle_book(g)
        st = g.BookStore.load("book")
        self.assertIn("element=fire", st.seals[3].spell)
        self.assertEqual(2, st.active)
        self.assertEqual(st.seals[2].spell, g.globals[PREFIX + "active_spell"])
        self.assertEqual("", g.globals[PREFIX + "seal_3_keep_selection"])

    def test_a_star_survives_editing_and_awakening_the_same_drawing(self):
        lua, g = runtime()
        random.seed(3)
        R.open_book(g)
        R.draw_on_blank(g, R.column_seal(lua, "fire"), pause=0)
        click_star(g)
        R.toggle_book(g)
        w = hold(g)
        self.assertEqual(1, point(g, 0, -80))
        release(g)
        R.toggle_book(g)
        page = g.notebook_view()[0].back
        g.mouse[1], g.mouse[2] = page.x + 90, page.y + 90
        g.buttons[900300] = True  # edit the left page
        g.notebook_update()
        g.buttons[900300] = False
        self.assertEqual("1", w.st.seals[1].draft)
        R.press_button(g, 900098)  # Try seal
        self.assertEqual("", w.st.seals[1].draft)
        self.assertEqual("1", w.st.seals[1].starred)
        self.assertEqual("1", g.globals[PREFIX + "seal_1_starred"])

    def test_one_to_eight_slots_and_pickups_during_a_gesture(self):
        _, g = runtime("flame_shot:blood;")
        st = g.BookStore.load("book")
        order = (1, 3, 5, 7, 2, 4, 6, 8)
        for n in range(1, 9):
            self.assertEqual(order[n-1], g.BookStore.toggle_star(st, n))
            w = hold(g)
            self.assertEqual(n, w.count)
            for i, direction in enumerate(order[:n], 1):
                angle = -math.pi / 2 + math.pi * (direction - 1) / 4
                self.assertEqual(direction, point(g, 78 * math.cos(angle), 78 * math.sin(angle)))
                self.assertEqual(i, w.slots[direction].index)
            g.globals[g.SHEET_PENDING_VAR] = "flame_shot:swift;"
            g.notebook_update()
            self.assertEqual(n + 1, len(w.st.seals))
            self.assertEqual((n, order[n-1]), (w.count, w.focus))
            release(g)
            self.assertEqual(n, w.st.active)
            self.assertIn("ink=blood" if n == 1 else "ink=swift", g.globals[PREFIX + "active_spell"])

    def test_only_favorites_even_if_the_book_has_an_active_seal(self):
        _, g = runtime("flame_shot:blood;watershot:ink;")
        g.globals[PREFIX + "opened"] = "1"
        R.toggle_book(g)
        view, _ = g.notebook_view()
        R.click(g, view.back.x + 90, view.back.y + 90)
        R.toggle_book(g)
        w = hold(g)
        self.assertEqual((0, 1), (w.count, w.st.active))
        self.assertIn("No favorites yet", g.texts.values())
        self.assertIn("Star a page in the book [B].", g.texts.values())
        point(g, 0, -80)
        press(g, key=79)
        release(g)
        self.assertEqual(1, w.st.active)
        R.toggle_book(g)
        click_star(g, "front")
        self.assertIn("Unstar", g.texts.values())
        self.assertEqual(1, w.st.active)
        R.toggle_book(g)
        g.globals[g.SHEET_PENDING_VAR] = "grasping_wind:ink;"
        w = hold(g)
        self.assertEqual((1, 2), (w.count, w.slots[1].index))
        self.assertIsNone(point(g, 0, 80))
        release(g)
        self.assertEqual(1, w.st.active)

    def test_free_spots_are_reused_without_reordering_or_merging_copies(self):
        _, g = runtime("watershot:ink;watershot:azure;flame_shot:ink;grasping_wind:ink;")
        st = g.BookStore.load("book")
        for i in (3, 2, 1):
            g.BookStore.toggle_star(st, i)
        self.assertIsNone(g.BookStore.toggle_star(st, 3))
        w = hold(g)
        self.assertEqual(2, w.count)
        self.assertIsNone(point(g, 0, -70))
        self.assertEqual(3, point(g, 70, 0))
        self.assertEqual(2, w.slots[3].index)
        self.assertEqual(1, w.slots[5].index)
        release(g)
        self.assertIn("ink=azure:1", g.globals[PREFIX + "active_spell"])
        self.assertEqual(1, g.BookStore.toggle_star(st, 4))
        _, g = runtime(saved=dict(g.globals))
        w = hold(g)
        self.assertEqual([4, 2, 1], [w.slots[i].index for i in (1, 3, 5)])
        self.assertEqual(3, w.active)
        press(g, key=7)
        self.assertEqual(5, w.focus)
        release(g)
        self.assertEqual(1, w.st.active)

    def test_old_boolean_stars_and_entirely_empty_rings(self):
        _, g = runtime(SHEETS)
        saved = dict(g.globals)
        for i in range(1, 11):
            saved[PREFIX + f"seal_{i}_starred"] = "1"
        _, g = runtime(saved=saved)
        w = hold(g)
        self.assertEqual((10, 2), (w.count, w.groups))
        self.assertEqual([1, 3, 5, 7, 2, 4, 6, 8, 9, 11], [int(w.st.seals[i].starred) for i in range(1, 11)])
        release(g)
        for i in range(1, 9):
            g.BookStore.toggle_star(w.st, i)
        _, g = runtime(saved=dict(g.globals))
        w = hold(g)
        self.assertEqual((2, 1, 9, 10), (w.count, w.groups, w.slots[1].index, w.slots[3].index))
        press(g, key=80)
        self.assertEqual(3, w.focus)
        release(g)
        self.assertEqual(10, w.st.active)

    def test_duplicate_grimoire_stars_are_repaired_around_existing_slots_even_while_hidden(self):
        _, g = runtime("watershot:ink;")
        saved = dict(g.globals)
        saved[PREFIX + "seal_1_starred"] = "3"
        saved[PREFIX + "wiki_stars"] = "pyreball=1,flame_shot=1,water_cage=5"
        _, g = runtime(saved=saved)
        w = hold(g)
        self.assertEqual(1, w.count)
        self.assertEqual(1, w.slots[3].index)
        self.assertEqual("flame_shot=7,pyreball=1,water_cage=5", g.globals[PREFIX + "wiki_stars"])
        _, g = runtime(saved=dict(g.globals))
        g.settings[PREFIX + "full_grimoire"] = True
        w = hold(g)
        self.assertEqual(4, w.count)
        self.assertEqual("pyreball", w.slots[1].page.key)
        self.assertEqual("Fire", w.slots[1].element)
        self.assertEqual("water_cage", w.slots[5].page.key)
        self.assertEqual("flame_shot", w.slots[7].page.key)

    def test_page_stars_use_the_scaled_book_layout(self):
        _, g = runtime("flame_shot:blood;watershot:ink;")
        g.SW, g.SH = 1280, 720
        g.globals[PREFIX + "opened"] = "1"
        st = g.BookStore.load("book")
        for scale in (0.50, 1, 1.25):
            g.settings[PREFIX + "ui_scale"] = int(100 * scale)
            R.toggle_book(g)
            click_star(g, scale=scale)
            self.assertEqual((0, "1"), (st.active, st.seals[1].starred))
            click_star(g, scale=scale)
            self.assertEqual("", st.seals[1].starred)
            R.toggle_book(g)

    def test_star_message_counts_only_visible_rings_and_hidden_slots_survive_a_reload(self):
        _, g = runtime("flame_shot:blood;watershot:ink;")
        g.globals[PREFIX + "opened"] = "1"
        g.settings[PREFIX + "full_grimoire"] = True
        w = hold(g)
        keys = [w.entries[i].key for i in range(1, 8)]
        keys.append(next(p.key for p in w.entries.values() if p.key.startswith("res:")))
        release(g)
        for key in keys:
            g.BookStore.toggle_star(w.st, key)
        g.settings[PREFIX + "full_grimoire"] = False
        R.toggle_book(g)
        click_star(g)
        self.assertIn("Added to favorites. Ring 1, top.", g.texts.values())
        R.toggle_book(g)
        w = hold(g)
        self.assertEqual((1, 1, "9"), (w.groups, w.count, w.slots[1].page.starred))
        release(g)

        _, g = runtime(saved=dict(g.globals))
        g.settings[PREFIX + "full_grimoire"] = True
        R.toggle_book(g)
        click_star(g, "front")
        self.assertIn("Added to favorites. Ring 2, right.", g.texts.values())
        R.toggle_book(g)
        w = hold(g)
        self.assertEqual((2, 10), (w.groups, w.count))
        self.assertEqual(set(keys), {s.page.key for s in w.slots.values()})
        press(g, button=5)
        self.assertEqual([1, 2], [w.slots[i].index for i in (1, 3)])
        release(g)

    def test_no_accidental_selection_at_center_or_edges_and_no_chatter(self):
        _, g = stocked()
        for width, height, percent in ((854, 360, 50), (640, 360, 100), (390, 210, 125), (1280, 720, 125)):
            g.SW, g.SH = width, height
            g.settings[PREFIX + "ui_scale"] = percent
            for x, y in ((0, 0), (width, height)):
                w = hold(g, x=x, y=y)
                self.assertIsNone(w.focus)
                self.assertLessEqual(w.scale, percent / 100)
                release(g)
                self.assertEqual(0, w.st.active)
                hold(g, x=x, y=y)
                for angle, expected in ((19, 1), (23, 1), (27, 2), (21, 2), (0, 1), (357, 1), (315, 8)):
                    a = math.radians(angle)
                    self.assertEqual(expected, point(g, 80 * math.sin(a), -80 * math.cos(a)))
                self.assertIsNone(point(g, 5, 6))
                release(g)
                self.assertEqual(0, w.st.active)

    def test_scroll_and_keys_wrap_and_reopen_on_first_ring(self):
        _, g = stocked()
        w = hold(g)
        press(g, button=4)
        self.assertEqual((2, 2), (w.group, len(list(w.slots.values()))))
        self.assertEqual(3, point(g, 75, 0))
        press(g, button=5)
        self.assertEqual((1, 3), (w.group, w.focus))
        press(g, key=79)
        self.assertEqual(4, w.focus)
        g.notebook_update()
        self.assertEqual(4, w.focus)
        press(g, button=5)
        self.assertEqual((2, None), (w.group, w.focus))
        press(g, key=80)
        self.assertEqual(3, w.focus)
        release(g)
        self.assertEqual(10, w.st.active)
        w = hold(g)
        self.assertEqual(1, w.group)
        press(g, key=7)
        self.assertEqual((1, 1), (w.group, w.focus))
        press(g, key=80)
        self.assertEqual((2, 3), (w.group, w.focus))
        self.assertIsNone(point(g, -80, 0))
        point(g, 0, -80)
        release(g)
        self.assertEqual(9, w.st.active)

    def test_a_revolution_starts_where_the_pointer_lands_and_works_both_ways(self):
        _, g = runtime(SHEETS * 2)
        st = g.BookStore.load("book")
        for i in range(1, 21):
            g.BookStore.toggle_star(st, i)
        w = hold(g)
        self.assertEqual(3, w.groups)
        # Start off-axis, cross both north and the atan2 seam, and stop one degree short.
        for a in range(37, 397, 12):
            bearing(g, a)
            self.assertEqual(1, w.group)
        bearing(g, 396)
        self.assertEqual(1, w.group)
        bearing(g, 397)
        self.assertEqual((2, 2, 13), (w.group, w.focus, w.slots[w.focus].index))
        self.assertEqual("ui/button_click", g.sounds[len(g.sounds)])
        self.assertEqual(0, st.active)
        # Reverse by one turn, then wrap to the last ring. At 37 degrees this one has a hole.
        for a in range(397, 36, -45):
            bearing(g, a)
        self.assertEqual((1, 2), (w.group, w.focus))
        for a in range(37, -324, -30):
            bearing(g, a)
        self.assertEqual((3, None), (w.group, w.focus))
        self.assertIn("3/3", g.texts.values())
        self.assertTrue(any("to cancel" in text for text in g.texts.values()))
        self.assertAlmostEqual(0, w.sweep)
        self.assertEqual(1, bearing(g, 0))
        self.assertTrue(any("to select" in text for text in g.texts.values()))
        release(g)
        self.assertEqual(17, st.active)

    def test_turn_on_release_and_fast_continuous_turns_keep_the_final_direction(self):
        _, g = stocked()
        w = hold(g)
        for a in range(0, 360, 45):
            bearing(g, a)
        g.mouse[1], g.mouse[2] = w.x * w.scale, (w.y - 78) * w.scale
        release(g)
        self.assertEqual((2, 9), (w.group, w.st.active))
        w = hold(g)
        # Sample across a page boundary. Throwing away the extra 40 degrees would miss turn two.
        for a in range(0, 721, 80):
            bearing(g, a)
            self.assertEqual(1 + (a // 360) % 2, w.group)
        self.assertEqual(1, w.focus)
        self.assertAlmostEqual(0, w.sweep)
        self.assertEqual(9, w.st.active)
        press(g, button=2)
        release(g)
        self.assertEqual(9, w.st.active)

    def test_jitter_backtracking_center_crossings_and_tiny_circles_do_not_page(self):
        _, g = stocked()
        w = hold(g)
        for a in (269, 271, 265, 273, 269) * 50:
            bearing(g, a)
        self.assertAlmostEqual(0, w.sweep)
        for a in list(range(269, 570, 30)) + list(range(569, 268, -30)):
            bearing(g, a)
            self.assertEqual(1, w.group)
        self.assertAlmostEqual(0, w.sweep)
        for a in range(269, 570, 30):
            bearing(g, a)
        point(g, 1, 2)
        self.assertIsNone(w.angle)
        self.assertEqual(0, w.sweep)
        for a in (210, 270, 330, 30, 90, 240):  # jump 150 degrees across the middle
            bearing(g, a)
        self.assertEqual(0, w.sweep)
        for a in range(0, 721, 15):
            bearing(g, a, 24)
        self.assertEqual((1, 0), (w.group, w.sweep))
        point(g, 0, 0)
        release(g)
        self.assertEqual(0, w.st.active)

    def test_scroll_arrows_and_new_gestures_reset_an_unfinished_turn(self):
        _, g = stocked()
        w = hold(g)
        for a in range(0, 316, 45):
            bearing(g, a)
        press(g, button=5)
        self.assertEqual((2, 0), (w.group, w.sweep))
        for a in range(315, 451, 45):  # cross north, stop on the right
            bearing(g, a)
        self.assertEqual((2, 3), (w.group, w.focus))
        press(g, key=79)
        self.assertEqual((1, 1, 0, None), (w.group, w.focus, w.sweep, w.angle))
        for a in range(0, 316, 45):
            bearing(g, a)
        press(g, button=2)
        release(g)
        w = hold(g)
        self.assertEqual((1, None, 0), (w.group, w.angle, w.sweep))
        bearing(g, 0)
        release(g)
        self.assertEqual(1, w.st.active)

    def test_fast_scroll_moves_every_frame_without_a_burst_of_clicks(self):
        _, g = stocked()
        w = hold(g)
        bearing(g, 0)
        for i in range(9):
            press(g, button=5)
            self.assertEqual(2 - i % 2, w.group)
            self.assertEqual(1 + i // 4, list(g.sounds.values()).count("ui/button_click"))
        release(g)
        self.assertEqual(9, w.st.active)
        self.assertEqual("ui/item_equipped", g.sounds[len(g.sounds)])

    def test_no_trace_for_one_ring_and_turns_across_empty_sectors(self):
        _, g = stocked()
        st = g.BookStore.load("book")
        for i in range(2, 11):
            g.BookStore.toggle_star(st, i)
        w = hold(g)
        for a in range(0, 721, 30):
            bearing(g, a)
        self.assertEqual((1, 0, None), (w.group, w.sweep, w.angle))
        release(g)
        for i in range(2, 10):
            g.BookStore.toggle_star(st, i)
        for i in range(2, 9):
            g.BookStore.toggle_star(st, i)
        w = hold(g, x=640, y=0)
        for a in range(0, 361, 30):
            bearing(g, a)
        self.assertEqual((2, 1, 9), (w.group, w.focus, w.slots[1].index))
        release(g)
        self.assertEqual(9, st.active)

    def test_drawn_trail_unwinds_and_the_spiral_keeps_input_live(self):
        lua, g = stocked()
        lua.execute("""
            local begin, image = GuiStartFrame, GuiImage
            function GuiStartFrame(...)
                begin(...)
                arcs, seals = 0, {}
            end
            function GuiImage(gui, id, x, y, file, a, sx, sy)
                image(gui, id, x, y, file, a, sx, sy)
                if file:find("wheel_arc_") then
                    assert(names[file], file)
                    arcs = arcs + 1
                end
                -- Each seal has a single enamel face, even when its art comes from a drawing.
                if file:find("wheel_enamel.png", 1, true) then
                    seals[#seals + 1] = { x = x + 18.5*sx, y = y + 18.5*sy }
                end
            end
        """)
        for by in (1, -1):
            w = hold(g)
            for _ in range(12):
                g.notebook_update()
            self.assertEqual(0, g.arcs)
            for a in (0, 90, 180, 90):
                bearing(g, by*a)
                self.assertEqual(a*64 // 360, g.arcs)
            for a in (180, 270, 360):
                bearing(g, by*a)
            self.assertEqual((2, 0, 1), (w.group, g.arcs, w.focus))
            self.assertIn("Water Dragon", g.texts.values())
            g.notebook_update()
            self.assertEqual(8, len(g.seals))
            self.assertGreater((g.seals[1].x - w.x) * by, 0)
            for _ in range(5):
                g.notebook_update()
            self.assertEqual(2, len(g.seals))
            self.assertLess((g.seals[1].x - w.x) * by, 0)
            self.assertEqual(3, bearing(g, 90))
            release(g)
            self.assertEqual(10, w.st.active)
            self.assertTrue(g.controls_enabled)

    def test_a_star_in_the_book_follows_a_page_past_a_tear(self):
        _, g = runtime("flame_shot:ink;watershot:ink;")
        g.globals[PREFIX + "opened"] = "1"
        R.toggle_book(g)
        click_star(g, "front")
        R.toggle_book(g)
        _, g = runtime(saved=dict(g.globals))
        w = hold(g)
        self.assertEqual(0, w.st.active)
        self.assertEqual(1, w.count)
        self.assertEqual(2, w.slots[1].index)
        point(g, 0, -70)
        release(g)
        self.assertEqual(2, w.st.active)
        g.globals[PREFIX + "opened"] = "1"
        g.mouse[1], g.mouse[2] = 0, 0
        R.toggle_book(g)
        for _ in range(2):
            R.press_button(g, 900005)
        R.toggle_book(g)
        w = hold(g)
        self.assertEqual((1, 1), (w.count, w.st.active))
        self.assertEqual("Watershot", w.slots[1].page.name)
        self.assertEqual("1", g.globals[PREFIX + "seal_1_starred"])
        self.assertEqual("", g.globals[PREFIX + "seal_2_starred"])
        release(g)
        R.toggle_book(g)
        page = g.notebook_view()[0].back
        g.mouse[1], g.mouse[2] = page.x + 90, page.y + 90
        press(g, button=3)
        self.assertEqual("", g.globals[PREFIX + "seal_1_starred"])
        self.assertEqual(1, w.st.active)
        R.toggle_book(g)
        self.assertEqual(0, hold(g).count)

    def test_empty_learned_and_testing_grimoires(self):
        _, g = runtime()
        g.book_learn_seal("pyreball")
        g.settings[g.BOOK_LEARNED_EVER_SETTING] = "watershot"
        w = hold(g)
        self.assertEqual(0, w.count)
        self.assertIn("No seals yet", g.texts.values())
        point(g, 40, 0)
        release(g)
        self.assertFalse(g.globals[PREFIX + "active_spell"])
        g.settings[PREFIX + "full_grimoire"] = True
        g.held_item = 12
        w = hold(g)
        self.assertEqual(0, w.count)
        self.assertGreater(len(w.entries), 8)
        self.assertNotIn("petrification", [p.key for p in w.entries.values()])
        release(g)
        R.toggle_book(g)
        R.press_button(g, 900007)
        click_star(g, "front")
        R.toggle_book(g)
        w = hold(g)
        self.assertEqual(1, w.count)
        point(g, 0, -80)
        release(g)
        self.assertEqual("pyreball", w.st.active_wiki)
        self.assertIn("named=pyreball", g.globals[g.book_var("quire", "active_spell")])
        g.settings[PREFIX + "full_grimoire"] = False
        w = hold(g)
        self.assertEqual(0, w.count)
        self.assertIn("Active: Pyreball", g.texts.values())
        release(g)
        g.globals[g.BOOK_OPEN_VAR] = "quire"
        g.globals[g.SHEET_PENDING_VAR] = "everflow:gold;"
        g.notebook_update()
        g.BookStore.toggle_star(w.st, 1)
        w = hold(g)
        self.assertEqual(1, w.count)
        point(g, 80, 0)
        release(g)
        self.assertEqual("", w.st.active_wiki)
        self.assertIn("ink=gold:1", g.globals[g.book_var("quire", "active_spell")])
        _, g = runtime(saved=dict(g.globals))
        g.settings[PREFIX + "full_grimoire"] = True
        self.assertEqual(0, hold(g).count)  # stars in the quire don't leak to the Spellbook
        release(g)
        g.held_item = 12
        w = hold(g)
        self.assertEqual((2, "pyreball", 1), (w.count, w.slots[1].page.key, w.slots[3].index))
        release(g)
        g.settings[PREFIX + "full_grimoire"] = False
        R.toggle_book(g)
        R.press_button(g, 900007)
        click_star(g, "front")  # no star button on a page for study only
        self.assertEqual(1, g.BookStore.star_slot(w.st, "pyreball"))
        R.toggle_book(g)
        self.assertEqual(1, hold(g).count)
        self.assertIsNone(point(g, 0, -80))
        release(g)
        self.assertEqual(1, w.st.active)

    def test_test_book_uses_only_visible_drawings(self):
        lua, g = runtime()
        lua.execute('book_keys[14] = "test"; table.insert(books_carried, 14); held_item = 14')
        w = hold(g)
        self.assertGreater(w.count, 5000)
        self.assertIsNone(w.entries[9].strokes)
        point(g, 0, -70)
        release(g)
        self.assertEqual(w.entries[1].key, w.st.active_wiki)
        self.assertEqual(w.entries[1].spell, g.globals[g.book_var("test", "active_spell")])

    def test_interruptions_do_not_commit_or_reopen(self):
        _, g = stocked()
        for field, value in (("held_item", 99), ("held_item", 12), ("book_owner", 11), ("inventory", True),
                             ("SW", 880), ("pause", True)):
            w = hold(g)
            point(g, 80, 0)
            if field == "pause":
                g.notebook_on_pause()
            else:
                old = g[field]
                g[field] = value
                g.notebook_update()
                g[field] = old
            self.assertIsNone(g.BookWheel.current)
            self.assertTrue(g.controls_enabled)
            g.notebook_update()
            self.assertIsNone(g.BookWheel.current)
            release(g)
            self.assertEqual(0, w.st.active)
        for field, value in (("held_item", 99), ("held_item", 0), ("book_owner", 11), ("inventory", True)):
            old = g[field]
            g[field] = value
            self.assertIsNone(hold(g))
            release(g)
            g[field] = old

    def player_controls(self):
        lua, g = stocked()
        lua.execute("""
            witch, enabled = 1, { [1] = false, [2] = false }
            local tag, component = EntityGetWithTag, EntityGetFirstComponentIncludingDisabled
            local get, set = ComponentGetValue2, ComponentSetValue2
            function EntityGetWithTag(t)
                if t == "player_unit" then return {witch} end
                return tag(t)
            end
            function EntityGetIsAlive(e) return e ~= dead end
            function EntityGetFirstComponentIncludingDisabled(e, kind)
                if kind == "ControlsComponent" then return e end
                return component(e, kind)
            end
            function ComponentGetValue2(c, f)
                if f == "enabled" then return enabled[c] end
                return get(c, f)
            end
            function ComponentSetValue2(c, f, v)
                if f == "enabled" then enabled[c] = v end
                set(c, f, v)
            end
        """)
        return g

    def test_an_open_book_cannot_transfer_its_input_lock_to_another_player(self):
        g = self.player_controls()
        g.enabled[1] = True
        R.toggle_book(g)
        self.assertFalse(g.enabled[1])
        g.witch = g.book_owner = 2
        g.notebook_update()
        self.assertIsNone(g.notebook_view())
        self.assertTrue(g.enabled[1])
        self.assertFalse(g.enabled[2])
        R.toggle_book(g)
        self.assertIsNone(g.notebook_view())
        self.assertFalse(g.enabled[2])

    def test_the_original_witch_can_move_after_a_polymorph_with_the_book_open(self):
        g = self.player_controls()
        g.enabled[1] = True
        R.toggle_book(g)
        self.assertFalse(g.enabled[1])
        g.witch, g.dead = 2, 1
        g.notebook_update()
        self.assertIsNone(g.notebook_view())
        self.assertFalse(g.enabled[2])
        # The old form was serialized with its controls disabled and comes back with a new ID.
        g.component_tags[3], g.enabled[3] = g.component_tags[1], g.enabled[1]
        g.witch = g.book_owner = 3
        g.notebook_update()
        self.assertTrue(g.enabled[3])
        g.enabled[3] = False  # another mod disables input later
        g.witch = 2
        g.notebook_update()
        g.witch = 3
        g.notebook_update()
        self.assertFalse(g.enabled[3])

    def test_open_book_saves_from_before_control_tags_recover_only_once(self):
        g = self.player_controls()
        g.GameAddFlagRun("witch_notebook_spellbook")
        g.GlobalsSetValue(g.BOOK_OPEN_VAR, "book")
        g.notebook_on_player_spawned(1)
        self.assertTrue(g.enabled[1])
        g.enabled[1] = False
        g.notebook_on_player_spawned(1)
        self.assertFalse(g.enabled[1])

    def test_release_only_the_controls_we_froze(self):
        g = self.player_controls()
        self.assertIsNone(hold(g))
        release(g)
        self.assertFalse(g.enabled[1])
        for click in (False, True):
            g.witch, g.enabled[1] = 1, True
            hold(g)
            point(g, 55, 0)
            if click:
                g.right_down = True
                press(g, button=2)
            self.assertFalse(g.enabled[1])
            g.witch = 2
            g.notebook_update()
            g.right_down = False
            release(g)
            self.assertTrue(g.enabled[1])
            self.assertFalse(g.enabled[2])
            self.assertIsNone(g.BookWheel.current)
        g.witch = 1
        hold(g)
        g.witch, g.dead = None, 1
        release(g)
        self.assertIsNone(g.BookWheel.current)
        self.assertFalse(g.enabled[1])
        self.assertFalse(g.enabled[2])

    def test_losing_the_book_clears_the_confirmation_and_debug_pages_need_permission(self):
        _, g = stocked()
        w = hold(g)
        point(g, 0, -60)
        release(g)
        self.assertGreater(g.calls, 0)
        g.held_item = 12
        g.notebook_update()
        self.assertEqual(0, g.calls)
        self.assertEqual(1, w.st.active)
        g.settings[PREFIX + "full_grimoire"] = True
        g.BookStore.toggle_star(g.BookStore.load("quire"), "pyreball")
        w = hold(g)
        point(g, 0, -60)
        g.settings[PREFIX + "full_grimoire"] = False
        release(g)
        self.assertFalse(w.st.active_wiki)
        self.assertTrue(g.controls_enabled)
        self.assertEqual(0, g.calls)

    def test_click_protection_and_book_priority(self):
        _, g = stocked()
        for side in ("right", "left"):
            w = hold(g)
            point(g, 0, -60)
            g[side + "_down"] = g[side + "_just_down"] = True
            g.notebook_update()
            g[side + "_just_down"] = False
            release(g)
            self.assertFalse(g.controls_enabled)
            self.assertIsNone(g.notebook_view())
            self.assertIsNone(g.BookWheel.current)
            self.assertEqual(0 if side == "right" else 1, w.st.active)
            g[side + "_down"] = False
            g.notebook_update()
            self.assertTrue(g.controls_enabled)
        hold(g)
        point(g, 80, 0)
        R.toggle_book(g)
        self.assertIsNone(g.BookWheel.current)
        self.assertIsNotNone(g.notebook_view())
        release(g)
        self.assertIsNone(hold(g))
        self.assertEqual(1, w.st.active)
        self.assertFalse(g.controls_enabled)

    def test_fresh_key_press_while_the_previous_click_is_held(self):
        _, g = stocked()
        hold(g)
        point(g, 0, -70)
        g.left_down = True
        press(g, button=1)
        release(g)
        self.assertFalse(g.controls_enabled)
        w = hold(g)
        self.assertIsNotNone(w)
        self.assertEqual(1, w.st.active)
        g.left_down = False
        self.assertEqual(3, point(g, 70, 0))
        self.assertFalse(g.controls_enabled)
        release(g)
        self.assertEqual(3, w.st.active)
        self.assertTrue(g.controls_enabled)

    def test_remapping_and_calibrated_mouse(self):
        lua, g = stocked()
        g.settings[PREFIX + "wheel_key"] = 9999
        self.assertEqual(KEY, g.book_wheel_key())
        g.settings[PREFIX + "wheel_key"] = 25  # V
        self.assertIsNone(hold(g))
        self.assertIn("[V]", g.component_values.ui_description)
        release(g)
        g.settings[PREFIX + "mouse_calibration"] = "0.5,-10,0.5,-20,640,360"
        lua.execute("function InputGetMousePosOnScreen() return (mouse[1]+10)*2, (mouse[2]+20)*2 end")
        w = hold(g, 25)
        self.assertEqual((320, 160), (w.x, w.y))
        self.assertEqual(7, point(g, -80, 0))
        release(g, 25)
        self.assertEqual(7, w.st.active)
        g.settings[PREFIX + "wheel_key"] = 5
        self.assertIsNone(hold(g, 5))
        self.assertIsNotNone(g.notebook_view())
        self.assertNotIn("hold [B]", g.component_values.ui_description)

    def test_inventory_cannot_consume_the_first_book_opening(self):
        _, g = runtime()
        key = g.book_var("book", "opened")
        g.controls_enabled = True
        g.inventory = True
        R.toggle_book(g)
        self.assertIsNone(g.notebook_view())
        self.assertEqual("", g.GlobalsGetValue(key, ""))
        self.assertTrue(g.controls_enabled)
        g.inventory = False
        R.toggle_book(g)
        self.assertIsNotNone(g.notebook_view())
        self.assertEqual("1", g.GlobalsGetValue(key, ""))

    def test_held_item_cannot_fire_when_opening_the_book_or_wheel_or_with_controls_off(self):
        lua = load_cast()
        g = lua.globals()
        g.item = g.make_book("element=fire;form=column;precision=1;stability=1")
        g.controls, g.holder = g.make_controls(1, 0, 70, 0)
        lua.execute("""
            function GetUpdatedEntityID() return item end
            function EntityGetRootEntity() return holder end
            function GameGetFrameNum() return 100 end
            bindings = {}
            function ModSettingGet(k) return bindings[k] end
            function InputIsKeyJustDown(k) return k == pressed end
            function InputIsMouseButtonJustDown(b) return b == 2 and right_click end
            function GameIsInventoryOpen() return inventory end
            ComponentSetValue2(controls, "mButtonFrameFire", 100)
            function fire() dofile("mods/witch_notebook/files/spellbook.lua") end
        """)
        for key in (KEY, 5, 25):
            if key == 25:
                g.bindings[PREFIX + "open_key"] = g.bindings[PREFIX + "wheel_key"] = key
            g.pressed = key
            g.fire()
            self.assertEqual(0, len(g.shots), key)
        g.pressed = None
        g.right_click = True
        g.fire()
        self.assertEqual(0, len(g.shots))
        g.right_click, g.inventory = False, True
        g.fire()
        self.assertEqual(0, len(g.shots))
        g.inventory = False
        g.ComponentSetValue2(g.controls, "enabled", False)
        g.fire()
        self.assertEqual(0, len(g.shots))
        g.ComponentSetValue2(g.controls, "enabled", True)
        g.right_click, g.bindings[PREFIX + "open_rmb"] = True, False
        g.fire()
        self.assertGreater(len(g.shots), 0)

    def test_key_setting(self):
        lua = bare_runtime()
        lua.execute(STUBS)
        lua.execute("""
            function ModSettingGetNextValue(k) return settings[k] end
            function ModSettingSetNextValue(k, v) settings[k] = v end
            function GuiTooltip() end
            function GuiButton() return click, reset end
        """)
        lua.execute(read_mod_file("settings.lua"))
        g = lua.globals()
        setting = next(s for s in g.mod_settings.values() if s.id == "wheel_key")
        self.assertEqual(KEY, setting.value_default)
        for clicked, reset, key in ((True, False, None), (False, False, 25), (False, True, None)):
            g.click, g.reset = clicked, reset
            g.pressed[25] = key == 25
            setting.ui_fn("witch_notebook", lua.table(), False, 1, setting)
            if key or reset:
                self.assertEqual(key or KEY, g.settings[PREFIX + "wheel_key"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
