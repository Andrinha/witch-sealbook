"""Book rendering and pointer input share the same runtime UI scale."""

import unittest

import run_tests as R
from harness import load_mod


def load_ui(width, height):
    lua = load_mod()
    g = lua.globals()
    g.SW, g.SH = width, height
    lua.execute("""
        function InputGetMousePosOnScreen() return mouse[1] * 720 / SH, mouse[2] * 720 / SH end
        function GuiStartFrame() images, widgets, labels = {}, {}, {} end
        function GuiImage(g, id, x, y, file, alpha, sx, sy)
            images[file] = { x = x, y = y, sx = sx or 1, sy = sy or sx or 1 }
        end
        function GuiGetTextDimensions(g, text, scale)
            scale = scale or 1
            return #text * 4 * scale, 8 * scale
        end
        function GuiButton(g, id, x, y, text, scale)
            widgets[text] = { id = id, x = x, y = y, scale = scale or 1 }
            return buttons[id] == true
        end
        function GuiText(g, x, y, text, scale)
            labels[#labels+1] = { text = text, x = x, y = y, scale = scale or 1 }
        end
    """)
    return lua, g


class UIScale(unittest.TestCase):
    def test_paper_uses_the_turning_page_font_but_hud_labels_keep_their_shadow(self):
        lua, g = load_ui(600, 360)
        lua.execute("""
            samples = {}
            function GuiText(_, x, y, text, scale, font, pixel)
                samples[text] = {font=font, pixel=pixel, scale=scale}
            end
            BookDraw.set_scale(0.75)
            BookDraw.flat(0, 0, BOOKS.book, true):text(0, 0, "title", nil, nil, 2)
            BookDraw.SCREEN:text(0, 0, "hint")
        """)
        self.assertEqual("data/fonts/font_pixel_noshadow.xml", g.BOOK_PAPER_FONT)
        self.assertEqual(g.BOOK_PAPER_FONT, g.samples.title.font)
        self.assertTrue(g.samples.title.pixel)
        self.assertEqual(1.5, g.samples.title.scale)
        self.assertEqual("", g.samples.hint.font)
        self.assertEqual(.75, g.samples.hint.scale)

    def test_quire_shows_the_same_size_drawing_through_a_turned_discovery(self):
        lua, g = load_ui(600, 360)
        lua.execute(R.CARRY_ALL + """
            dofile_once("mods/witch_notebook/files/grimoire.lua")
            settings["witch_notebook.full_grimoire"] = true
            held_item = 12
            local strokes = BookDraw.strokes
            function BookDraw.strokes(s, list, color, element, z, ink, frame)
                if frame then
                    if frame.ky then verso = frame else recto = frame end
                end
                strokes(s, list, color, element, z, ink, frame)
            end
        """)
        R.open_book(g, to_blank=False)
        R.press_button(g, 900007)
        st = g.BookStore.load("quire")
        first_discovery = 1 + sum(g.book_holds("quire", g.seal_book(e)) for e in g.GRIMOIRE.values())
        for page in (1, first_discovery):
            st.spread = page
            g.notebook_update()
            front = g.recto
            st.spread += 1
            g.verso = None
            g.notebook_update()
            self.assertEqual(front.k, g.verso.k)
            self.assertEqual(-front.k, g.verso.ky)

    def test_ink_panel_counts_all_flasks_without_overfilling_one(self):
        lua, g = load_ui(640, 360)
        R.open_book(g)
        v, _ = g.notebook_view()
        g.mouse[1], g.mouse[2] = v.panel.x + 3, v.panel.y + 3
        g.flask.witch_ink = 750
        g.notebook_update()
        self.assertIn("750 of 1000", " ".join(r.text for r in g.labels.values()))
        lua.execute("""
            local children = EntityGetAllChildren
            function EntityGetAllChildren(e)
                if e == 2 then return {3, 4} end
                return children(e)
            end
            local component = EntityGetFirstComponentIncludingDisabled
            function EntityGetFirstComponentIncludingDisabled(e, name)
                if e == 4 and name == "MaterialInventoryComponent" then return 30 end
                return component(e, name)
            end
        """)
        g.notebook_update()
        self.assertIn("1500 total", " ".join(r.text for r in g.labels.values()))

    def test_long_part_names_and_marked_lines_stay_on_their_own_paper(self):
        lua, g = load_ui(640, 360)
        lua.execute(R.CARRY_ALL + """
            dofile_once("mods/witch_notebook/files/grimoire.lua")
            settings["witch_notebook.full_grimoire"] = true
        """)
        R.open_book(g)
        R.press_button(g, 900007)
        st = g.BookStore.load("book")
        pages = [entry for entry in g.GRIMOIRE.values() if g.book_holds("book", g.seal_book(entry))]
        for key, index, fragment in (("raincleaver", 2, "Spiraling Wind to spin"),
                                     ("leech_counterclock", 3, "Valance Leech Counterclock"),
                                     ("giant_water_puppet", 4, "Dancing Puppets: decoy puppet"),
                                     ("earth_lift", 10, "Stability:"),
                                     ("water_bolt_27", 10, "Sights Set:"),
                                     ("raincleaver", 5, "Water: the element"),
                                     ("healingcraft", 6, "Glaive: forbidden magic")):
            page = next(i for i, e in enumerate(pages, 1) if e.key == key)
            st.spread = (page + 1) // 2
            g.notebook_update()
            v, _ = g.notebook_view()
            pos = v.back if page % 2 else v.front
            strokes = g.BookStore.wiki_page_strokes(pages[page - 1])
            p = strokes[index][1]
            scale = g.BookPages.print_scale(v["def"], strokes, "page")
            g.mouse[1], g.mouse[2] = pos.x + 90 + (p.x - 90) * scale, pos.y + 90 + (p.y - 90) * scale
            g.notebook_update()
            self.assertIsNotNone(g.images[g.book_page_image(v["def"], "plain", page % 2 == 0)])
            rows = [r for r in g.labels.values() if pos.y + 20 < r.y < pos.y + v.size - 5]
            self.assertIn(fragment, " ".join(r.text for r in rows))
            for r in rows:
                self.assertGreaterEqual(r.x, pos.x + 2)
                self.assertLessEqual(r.x + g.BookDraw.text_width(r.text), pos.x + v.size - 2)

        # A long name near the edge of a round leaf used to cover the page controls.
        lua.execute("""
            BookPages.begin(120)
            labels = {}
            local line = { {x=60,y=3}, {x=60,y=117}, mark={kind="sigil",key="flicker"} }
            BookMarks.draw_hover(BookDraw.flat(0, 0, BOOKS.quire, true), {strokes={line}}, 60, 117)
        """)
        self.assertIn("Flickering Light", " ".join(r.text for r in g.labels.values()))
        for r in g.labels.values():
            for x in (r.x - 2, r.x + g.BookDraw.text_width(r.text) + 2):
                for y in (r.y - 1, r.y + 10):
                    self.assertLessEqual((x - 60) ** 2 + (y - 60) ** 2, 60 ** 2)

    def test_edit_button_does_not_consume_the_tear_warning(self):
        lua, g = load_ui(640, 360)
        lua.execute("""
            local color, button = nil, GuiButton
            function GuiColorSetForNextWidget(_, r, g, b) color = {r, g, b} end
            function GuiButton(gui, id, ...)
                if id == 900005 then tear_color = color end
                if id == 900300 then edit_color = color end
                color = nil
                return button(gui, id, ...)
            end
            globals["witch_notebook.seals"] = "1"
            globals["witch_notebook.seal_1_spell"] = "element=fire;form=column"
            globals["witch_notebook.seal_1_name"] = "Fire"
        """)
        R.open_book(g)
        st = g.BookStore.load("book")
        st.spread = st["def"].intro // 2 + 1
        g.notebook_update()
        grey = (0.55, 0.55, 0.55)
        self.assertEqual(grey, tuple(g.tear_color.values()))
        R.press_button(g, 900005)
        g.notebook_update()
        self.assertEqual(grey, tuple(g.edit_color.values()))
        self.assertEqual((0.95, 0.4, 0.3), tuple(g.tear_color.values()))
        self.assertEqual(1, len(st.seals))

    def test_calibration_accepts_the_real_gui_click_before_the_pen_is_aligned(self):
        for raw in ((1150, 100), (310, 170)):
            with self.subTest(raw=raw):
                lua, G = load_ui(640, 360)
                lua.execute("""
                    local button = GuiButton
                    function GuiButton(g, id, ...)
                        last_button = id
                        return button(g, id, ...)
                    end
                    function GuiGetPreviousWidgetInfo()
                        return false, false, last_button == 900002
                    end
                """)
                R.open_book(G)
                G.mouse[1], G.mouse[2] = raw  # the uncalibrated pen points outside or onto paper
                G.left_down = G.left_just_down = True
                G.notebook_update()
                self.assertIsNotNone(G.notebook_view())
                G.left_down = G.left_just_down = False
                G.buttons[900002] = True
                G.notebook_update()
                self.assertTrue(G.BookMouse.calibrating)
                self.assertEqual(0, len(G.BookStore.load("book").seals))

    def assert_visible(self, G, label, widget):
        width, height = G.GuiGetTextDimensions(None, label, widget.scale)
        self.assertGreaterEqual(widget.x, 0, label)
        self.assertGreaterEqual(widget.y, 0, label)
        self.assertLessEqual(widget.x + width, G.SW, label)
        self.assertLessEqual(widget.y + height, G.SH, label)

    def test_long_pasted_sheet_notes_fit_below_dry_ink_warning_and_rebound_controls(self):
        lua, g = load_ui(427, 240)
        lua.execute("""
            dofile_once("mods/witch_notebook/files/grimoire.lua")
            for _, ink in ipairs(INKS) do flask[ink.material] = 0 end
            settings["witch_notebook.turn_back_key"] = 70
            settings["witch_notebook.turn_on_key"] = 88
        """)
        g.book_set_owned("book")
        g.globals["witch_notebook.pending_sheets"] = "spiraling_flame:blood;"
        R.open_book(g, to_blank=False)
        st = g.BookStore.load("book")
        v, _ = g.notebook_view()
        scale = g.SW / v.screen_w
        g.mouse[1], g.mouse[2] = (v.back.x + 90) * scale, (v.back.y + 90) * scale
        spread = st.spread
        _, down, hint = g.book_note_keys()
        seen = []
        for n in range(10):
            g.pressed[down] = n > 0
            g.notebook_update()
            g.pressed[down] = False
            self.assertEqual(st.spread, spread)
            if n and st.seals[1].note_page == 1:
                break
            for line in g.labels.values():
                self.assert_visible(g, line.text, line)
                seen.append(line.text)
        text = " ".join(seen)
        for phrase in ("ink has run out", hint, "Hold the cast", "Ink: blood."):
            self.assertIn(phrase, text)

    def test_long_hover_notes_can_be_read_to_the_end_without_turning_the_leaf(self):
        lua, g = load_ui(427, 240)
        lua.execute(R.CARRY_ALL)
        data = ("element=fire;form=column;force=0.6;focus=0.7;spread=-0.4;range=0.4;lifetime=0;stability=1;"
                "precision=0.8;b=thrust:2,homing:1,reflect:1,pierce:2,spin:1.2;"
                "ink=gold:0.3,blood:0.2,azure:0.2,swift:0.1,oil:0.1,clear:0.1&sub:element=water;form=column")
        for held, key in ((11, "book"), (12, "quire"), (13, "tome")):
            with self.subTest(key=key):
                g.held_item = held
                st = g.BookStore.load(key)
                g.GlobalsSetValue(g.book_var(key, "opened"), "1")
                seal = lua.table_from(dict(strokes=lua.table(), sheet="", draft="", fresh="", name="Mixed ink",
                                           quality="Precision 71%", star="", spell=data))
                st.seals[1] = seal
                g.BookStore.relocate_edit(st)
                R.toggle_book(g)
                face = st["def"].intro + 1
                spread = face if st["def"].round else (face + 1) // 2
                st.spread = spread
                g.notebook_update()
                v, _ = g.notebook_view()
                side = v.front if st["def"].round or face % 2 == 0 else v.back
                scale = g.SW / v.screen_w
                g.mouse[1], g.mouse[2] = (side.x + v.size / 2) * scale, (side.y + v.size / 2) * scale
                g.settings["witch_notebook.turn_on_key"] = 81 if key == "tome" else 7
                up, down, hint = g.book_note_keys()
                self.assertEqual((75, 78) if key == "tome" else (82, 81), (up, down))
                g.notebook_update()
                seen = []
                for page in range(1, 21):
                    self.assertEqual(page, seal.note_page)
                    self.assertEqual(spread, st.spread)
                    labels = list(g.labels.values())
                    self.assertTrue(any(hint in row.text for row in labels))
                    for row in labels:
                        self.assert_visible(g, row.text, row)
                        seen.append(row.text)
                    g.pressed[down] = True
                    g.notebook_update()
                    g.pressed[down] = False
                    if seal.note_page == 1:
                        break
                self.assertGreater(page, 1)
                self.assertIn("Recharges", " ".join(seen))
                self.assertIn("Clear Ink", " ".join(seen))
                g.pressed[up] = True
                g.notebook_update()
                g.pressed[up] = False
                self.assertEqual(page, seal.note_page)
                R.toggle_book(g)

    def test_narrow_screens_fit_all_four_books_and_their_controls(self):
        lua, G = load_ui(427, 240)
        lua.execute(R.CARRY_ALL + """
            dofile_once("mods/witch_notebook/files/grimoire.lua")
            books_carried[4], book_keys[14] = 14, "test"
            for _, ink in ipairs(INKS) do flask[ink.material] = 100 end
        """)
        for held, key in ((11, "book"), (12, "quire"), (13, "tome"), (14, "test")):
            with self.subTest(key=key):
                G.held_item = held
                R.open_book(G, to_blank=False)
                view, _ = G.notebook_view()
                self.assertEqual(key, view["def"].key)
                cover = G.images[G.book_cover_image(view["def"])]
                self.assertGreaterEqual(cover.x, 0)
                self.assertGreaterEqual(cover.y, 0)
                for label, button in G.widgets.items():
                    self.assert_visible(G, label, button)
                if key != "test":
                    self.assert_visible(G, "Erase", G.widgets["Erase"])
                    if key != "quire":
                        grimoire = G.widgets["[Grimoire]"]
                        self.assertLess(grimoire.y + 8 * grimoire.scale, cover.y)
                R.toggle_book(G)

    def test_grimoire_tabs_progress_and_long_effects_fit(self):
        lua, G = load_ui(640, 360)
        lua.execute(R.CARRY_ALL + """
            dofile_once("mods/witch_notebook/files/grimoire.lua")
            for _, entry in ipairs(GRIMOIRE) do book_learn_seal(entry.key) end
            for _, r in ipairs(RESONANCES) do resonance_discover(r.key) end
        """)
        for held, key in ((11, "book"), (12, "quire"), (13, "tome")):
            G.held_item = held
            R.open_book(G, to_blank=False)
            R.press_button(G, 900007)
            for width, height, percent in ((640, 360, 125), (427, 240, 100)):
                with self.subTest(key=key, width=width):
                    G.SW, G.SH = width, height
                    G.settings["witch_notebook.ui_scale"] = percent
                    G.mouse[1], G.mouse[2] = 0, 0
                    G.notebook_update()
                    message = " ".join(line.text for line in G.labels.values())
                    self.assertIn("Seals learned: 127 of 127", message)
                    for line in G.labels.values():
                        self.assert_visible(G, line.text, line)
                    view, _ = G.notebook_view()
                    scale = width / view.screen_w
                    G.mouse[1] = (view.front.x + view.size / 2) * scale
                    G.mouse[2] = (view.front.y + view.size / 2) * scale
                    tabs = {b.id: (b.x, b.y) for b in G.widgets.values()}
                    G.notebook_update()
                    self.assertEqual(tabs, {b.id: (b.x, b.y) for b in G.widgets.values()})
                    for line in G.labels.values():
                        self.assert_visible(G, line.text, line)
                    for label, button in G.widgets.items():
                        self.assert_visible(G, label, button)
                    message = " ".join(line.text for line in G.labels.values())
                    self.assertIn("Pyreball" if key == "quire" else "puts the book away.", message)
            R.toggle_book(G)

    def test_a_second_section_click_replaces_unfinished_page_turns(self):
        lua, G = load_ui(640, 360)
        lua.execute('dofile_once("mods/witch_notebook/files/grimoire.lua")')
        G.settings["witch_notebook.full_grimoire"] = True
        R.open_book(G)
        R.press_button(G, 900007)
        G.notebook_update()
        R.press_button(G, G.widgets["Forbidden"].id)
        R.press_button(G, G.widgets["Water"].id)
        for _ in range(100):
            G.notebook_update()
        self.assertIn("[Water]", G.widgets)

    def test_long_key_names_leave_room_for_the_hint_between_page_buttons(self):
        _, G = load_ui(640, 360)
        G.settings["witch_notebook.turn_back_key"] = 70  # Print Screen
        G.settings["witch_notebook.turn_on_key"] = 71    # Scroll Lock
        R.open_book(G)
        back, forward = G.widgets["< [Print Screen]"], G.widgets["[Scroll Lock] >"]
        hint, = [l for l in G.labels.values() if l.text.startswith("LMB - draw")]
        self.assertGreater(hint.x, back.x + G.GuiGetTextDimensions(None, "< [Print Screen]", back.scale)[0])
        self.assertLess(hint.x + G.GuiGetTextDimensions(None, hint.text, hint.scale)[0], forward.x)

    def test_long_bindings_keep_all_tools_and_the_close_key_in_view(self):
        lua, g = load_ui(320, 320)
        lua.execute(R.CARRY_ALL)
        for action, code in (("turn_back", 70), ("turn_on", 88), ("compass", 71), ("line", 49), ("open", 98)):
            g.settings["witch_notebook." + action + "_key"] = code
        for held, key in ((11, "book"), (12, "quire"), (13, "tome")):
            g.held_item = held
            g.pressed[98] = True
            g.notebook_update()
            g.pressed[98] = False
            for _ in range(150):
                g.notebook_update()
            v, _ = g.notebook_view()
            self.assertEqual(key, v["def"].key)
            scale = g.SW / v.screen_w
            footer = [line for line in g.labels.values() if line.y >= v.foot.y * scale - .01]
            for phrase in ("LMB - draw", "RMB - erase", "Scroll Lock - compass", "Backslash - line", "[Numpad 0] - close"):
                self.assertTrue(any(phrase in line.text for line in footer), (key, phrase))
            controls = [(label, widget) for label, widget in g.widgets.items() if widget.id in (900003, 900004)]
            self.assertEqual(len(controls), 2)
            for label, widget in controls:
                w = g.GuiGetTextDimensions(None, label, widget.scale)[0]
                self.assertLessEqual(widget.x + w, (v.foot.x + v.foot.w) * scale + .01, label)
            for line in footer:
                self.assert_visible(g, line.text, line)
            g.pressed[98] = True
            g.notebook_update()
            g.pressed[98] = False

    def test_scaled_page_and_clear_button_match_pointer(self):
        for percent in (50, 100, 125):
            with self.subTest(percent=percent):
                lua, G = load_ui(1280, 720)
                G.settings["witch_notebook.ui_scale"] = percent
                if percent == 125:
                    G.settings["witch_notebook.mouse_calibration"] = "2,-10,2,-14,1280,720"
                    lua.execute("""
                        function InputGetMousePosOnScreen() return (mouse[1] + 10) / 2, (mouse[2] + 14) / 2 end
                    """)
                R.open_book(G)

                view, side = G.notebook_view()
                image = G.images[G.book_page_image(view["def"], "page", side == "front")]
                scale = percent / 100
                self.assertAlmostEqual(scale, image.sx)
                self.assertAlmostEqual(scale, image.sy)

                G.left_down = True
                for x in (45, 55, 65):
                    G.mouse[1], G.mouse[2] = image.x + x * scale, image.y + 60 * scale
                    G.notebook_update()
                G.left_down = False
                G.notebook_update()
                stroke = G.BookStore.load("book").seals[1].strokes[1]
                self.assertAlmostEqual(45, stroke[1].x)
                self.assertAlmostEqual(60, stroke[1].y)

                clear = G.widgets["Clear"]
                self.assertAlmostEqual(scale, clear.scale)
                G.mouse[1], G.mouse[2] = clear.x + 4 * scale, clear.y + 4 * scale
                G.left_down = G.left_just_down = True
                G.notebook_update()
                G.left_down = G.left_just_down = False
                G.buttons[clear.id] = True
                G.notebook_update()
                self.assertEqual(0, len(G.BookStore.load("book").seals[1].strokes))

    def test_tome_and_navigation_fit_on_a_small_screen(self):
        lua, G = load_ui(640, 360)
        lua.execute(R.CARRY_ALL)
        G.held_item = 13
        G.settings["witch_notebook.ui_scale"] = 125
        R.open_book(G)

        view, _ = G.notebook_view()
        book = view["def"]
        self.assertEqual("tome", book.key)
        cover = G.images[G.book_cover_image(book)]
        self.assertGreater(cover.sx, 1)
        self.assertGreaterEqual(cover.x, 0)
        self.assertGreaterEqual(cover.y, 0)
        self.assertLessEqual(cover.x + 2 * (book.page + book.gap + book.margin) * cover.sx, G.SW)
        self.assertLessEqual(cover.y + (book.page + 2 * book.margin) * cover.sy, G.SH)
        for label, button in G.widgets.items():
            self.assert_visible(G, label, button)


if __name__ == "__main__":
    unittest.main()
