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
