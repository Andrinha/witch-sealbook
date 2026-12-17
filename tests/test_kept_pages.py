"""A book keeps all its pages for the next session (book_store.lua): a seal awakening again on an earlier page - edited,
or opened by "Mark" - set the count of pages to its own until 2026-10-21, and the seals after it were gone after a
reload (a Workshop player: "any spell after number 2 would clear when booting up the same run"). Their pages were still
in the save: a new session finds them again.

Run with python tests/test_kept_pages.py.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_tests as R  # noqa: E402
import test_marks as T  # noqa: E402
from harness import load_mod, read_mod_file  # noqa: E402

EDIT_LEFT, EDIT_RIGHT, RETRY = 900300, 900301, 900098  # notebook.lua BUTTON


def book_with_three_seals():
    lua = load_mod()
    lua.execute(read_mod_file("files/grimoire.lua"))
    lua.execute(R.CARRY_ALL)
    G = lua.globals()
    R.open_book(G)

    def draw_at(x0, seed):
        strokes, closing, *_ = T.fire_seal(lua, seed=seed)
        for st in strokes[1:] + strokes[:1] + [closing]:
            G.left_down = True
            for x, y in st:
                G.mouse[1], G.mouse[2] = x0 + x, R.PAGE_Y + y
                G.notebook_update()
            G.left_down = False; G.notebook_update()
            for _ in range(20): G.notebook_update()
        for _ in range(60): G.notebook_update()

    draw_at(R.LEFT_X, 10)
    draw_at(R.RIGHT_X, 11)
    G.pressed[7] = True; G.notebook_update(); G.pressed[7] = False
    for _ in range(60): G.notebook_update()
    draw_at(R.LEFT_X, 12)
    G.pressed[4] = True; G.notebook_update(); G.pressed[4] = False  # A: back to the first two
    for _ in range(60): G.notebook_update()
    return lua, G


def reload(G):
    """a new session of the save: the book's pages as BookStore.load reads them"""
    lua2 = load_mod()
    G2 = lua2.globals()
    for key, value in G.globals.items():
        G2.globals[key] = value
    return lua2.eval("BookStore.load")("book"), G2


class KeptPages(unittest.TestCase):
    def test_old_empty_lines_do_not_steal_the_next_lines_ink_or_mark(self):
        for field in ("page", "page_2", "seal_1_strokes"):
            with self.subTest(field=field):
                G = load_mod().globals()
                name = "witch_notebook." + field
                prefix = name.removesuffix("_strokes")
                if field.startswith("seal"):
                    G.globals["witch_notebook.seals"] = "1"
                    G.globals["witch_notebook.seal_1_spell"] = "element=water;form=bolt"
                G.globals[name] = "|10,12 15,21||25,30|"
                G.globals[prefix + "_inks"] = "ink,blood,oil,azure,gold"
                G.globals[prefix + "_marks"] = "sigil:water@2;sign:link@4"
                st = G.BookStore.load("book")
                i = 2 if field == "page_2" else 1
                G.BookStore.save_seal(st, i)
                saved, _ = reload(G)
                for page in (st.seals[i], saved.seals[i]):
                    self.assertEqual(2, len(page.strokes))
                    self.assertEqual("blood", page.strokes[1].ink)
                    self.assertEqual("water", page.strokes[1].mark.key)
                    self.assertEqual("azure", page.strokes[2].ink)
                    self.assertEqual("link", page.strokes[2].mark.key)

    def test_only_nonempty_strokes_count_in_all_three_records(self):
        lua = load_mod()
        G = lua.globals()
        lines = lua.eval("""{
            {ink="oil"}, {{x=0, y=2}, ink="gold"}, {ink="azure", mark={kind="sign", key="still"}},
            {{x=-1, y=3}, ink="blood", mark={kind="sign", key="link"}}
        }""")
        self.assertEqual("0.0,2.0|-1.0,3.0", G.strokes_encode(lines))
        self.assertEqual("gold,blood", G.strokes_encode_inks(lines))
        self.assertEqual("sign:link@2", G.strokes_encode_marks(lines))
        self.assertEqual(0, len(G.strokes_decode("||--,1|.1.1,2|")))

    def test_first_open_stops_on_the_latest_sheet_even_with_a_full_spread(self):
        lua = load_mod()
        lua.execute('dofile_once("mods/witch_notebook/files/grimoire.lua")')
        G = lua.globals()
        G.book_set_owned("book")
        G.globals["witch_notebook.pending_sheets"] = "watershot:ink;flame_shot:blood;"
        R.open_book(G, to_blank=False)
        st = G.BookStore.load("book")
        self.assertEqual(2, len(st.seals))
        self.assertEqual(st["def"].intro + 2, st.spread * 2)
        for _ in range(91):  # seen for long enough after the introductory animation
            G.notebook_update()
        self.assertEqual("", st.seals[2].fresh)

    def test_selecting_a_pasted_sheet_does_not_draw_on_a_blank_page(self):
        lua = load_mod()
        lua.execute('dofile_once("mods/witch_notebook/files/grimoire.lua")')
        G = lua.globals()
        G.book_set_owned("book")
        G.notebook_update()  # cache the book before the witch finds a sheet
        G.globals["witch_notebook.pending_sheets"] = "flame_shot:blood;"
        R.open_book(G, to_blank=False)
        view, side = G.notebook_view()
        self.assertEqual("front", side)
        R.click(G, view.back.x + 90, view.back.y + 90)
        st = G.BookStore.load("book")
        self.assertEqual(1, st.active)
        self.assertEqual(1, len(st.seals))
        self.assertEqual(st["def"].intro + 2, st.edit_face)
        self.assertEqual(0, len(st.edit.strokes))
        R.draw_on_blank(G, [[(30, 50), (50, 50)]])
        R.toggle_book(G)
        saved, _ = reload(G)
        self.assertEqual("flame_shot", saved.seals[1].sheet)
        self.assertEqual(1, saved.active)
        self.assertEqual(3, len(saved.seals))
        self.assertEqual(1, len(saved.seals[2].strokes))
        self.assertEqual(0, len(saved.seals[3].strokes))

    def test_sheets_shift_the_blanks_without_turning_the_open_grimoire(self):
        lua = load_mod()
        lua.execute('dofile_once("mods/witch_notebook/files/grimoire.lua")')
        G = lua.globals()
        G.book_set_owned("book")
        R.open_book(G)
        R.press_button(G, 900007)
        st = G.BookStore.load("book")
        self.assertEqual(1, st.spread)
        G.globals["witch_notebook.pending_sheets"] = "watershot:ink;light_beam:ink;pyreball:gold;"
        G.notebook_update()
        self.assertEqual(1, st.spread)
        self.assertEqual(st["def"].intro + 4, st.edit_face)
        R.press_button(G, 900007)
        view, side = G.notebook_view()
        self.assertEqual("front", side)
        R.click(G, view.back.x + 90, view.back.y + 90)
        self.assertEqual("pyreball", st.seals[st.active].sheet)
        self.assertEqual(3, len(st.seals))

    def test_dragging_from_a_pasted_sheet_cannot_draw_or_erase_next_door(self):
        lua = load_mod()
        lua.execute('dofile_once("mods/witch_notebook/files/grimoire.lua")')
        g = lua.globals()
        g.book_set_owned("book")
        g.globals["witch_notebook.pending_sheets"] = "flame_shot:blood;"
        R.open_book(g, to_blank=False)
        view, _ = g.notebook_view()
        st = g.BookStore.load("book")

        def drag(button):
            down, pressed = button + "_down", button + "_just_down"
            g.mouse[1], g.mouse[2] = view.back.x + 90, view.back.y + 90
            g[down] = g[pressed] = True
            g.notebook_update()
            g[pressed] = False
            for x in (45, 80):
                g.mouse[1] = view.front.x + x
                g.notebook_update()
            g[down] = False
            g.notebook_update()

        ink = g.flask.witch_ink
        drag("left")
        self.assertEqual((1, 1, ink), (st.active, len(st.seals), g.flask.witch_ink))
        R.draw_on_blank(g, [[(30, 90), (100, 90)]])
        before = g.globals["witch_notebook.seal_2_strokes"]
        self.assertTrue(before)
        drag("right")
        self.assertEqual(before, g.globals["witch_notebook.seal_2_strokes"])
        R.press_button(g, 900009)  # Erase with the left button
        drag("left")
        self.assertEqual(before, g.globals["witch_notebook.seal_2_strokes"])

    def test_a_seal_awakened_again_keeps_the_pages_after_it(self):
        _, G = book_with_three_seals()
        self.assertEqual(3, R.seal_count(G))
        # the second seal edited and tried again
        G.mouse[1], G.mouse[2] = R.RIGHT_X + 90, R.PAGE_Y + 90
        G.buttons[EDIT_RIGHT] = True; G.notebook_update(); G.buttons[EDIT_RIGHT] = False
        self.assertEqual("1", G.globals["witch_notebook.seal_2_draft"])
        R.press_button(G, RETRY)
        self.assertEqual("", G.globals["witch_notebook.seal_2_draft"])
        st, _ = reload(G)
        self.assertEqual(3, sum(1 for s in st.seals.values() if s.draft != "1" and s.spell != ""))

    def test_pages_lost_to_the_old_count_are_found(self):
        _, G = book_with_three_seals()
        G.globals["witch_notebook.seals"] = "1"  # as the old code left it after the first seal awoke again
        st, G2 = reload(G)
        self.assertEqual(3, len(st.seals))
        self.assertEqual("3", G2.globals["witch_notebook.seals"])

    def test_a_torn_out_page_stays_gone(self):
        _, G = book_with_three_seals()
        for _ in range(2):  # "tear out" asks again: a second click tears the last seal out
            G.buttons[900005] = True; G.notebook_update(); G.buttons[900005] = False
        G.pressed[7] = True; G.notebook_update(); G.pressed[7] = False
        for _ in range(60): G.notebook_update()
        st, _ = reload(G)
        self.assertEqual(R.seal_count(G), sum(1 for s in st.seals.values() if s.draft != "1"))


if __name__ == "__main__":
    unittest.main()
