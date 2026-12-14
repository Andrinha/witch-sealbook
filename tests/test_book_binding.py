"""Inspect the actual binding textures made at mod start, including their first and last repeats."""

import itertools
import unittest

import run_tests as R
from harness import load_mod


class BookBinding(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lua = load_mod()
        cls.g = cls.lua.globals()

    def test_printed_seals_clear_the_title_number_and_ribbon_on_every_book(self):
        self.lua.execute("""
            dofile_once("mods/witch_notebook/files/grimoire.lua")
            for _, key in ipairs(BOOK_ORDER) do
                local def, look = BOOKS[key], BOOK_LOOKS[key]
                local size, r = def.page, look.ribbon
                for _, e in ipairs(GRIMOIRE) do
                    if book_holds(key, seal_book(e)) then
                        local strokes = BookStore.wiki_page_strokes(e)
                        for _, kind in ipairs({"page", sheet_entry_forbidden(e) and "dark" or "sheet"}) do
                            local scale = BookPages.print_scale(def, strokes, kind)
                            local label = key .. "/" .. kind .. "/" .. e.key
                            local normal = kind == "page" and 1 or def.sheet_scale
                            assert(scale > 0 and scale <= normal, label)
                            if e.key == "pyreball" then assert(scale == normal, label) end
                            local k = size / SEAL_PAGE_SIZE * scale
                            for _, line in ipairs(strokes) do
                                for _, p in ipairs(line) do
                                    local x = size/2 + (p.x - SEAL_PAGE_SIZE/2) * k
                                    local y = size/2 + (p.y - SEAL_PAGE_SIZE/2) * k
                                    assert(x < size-r.x-1 or y > r.h-r.y+1, label .. " ribbon")
                                    if not def.round then
                                        local title = kind == "page" and look.name_y or look.sheet_name_y
                                        assert(y > title+9 and y < size-look.number_y-4, label .. " text")
                                        if kind == "dark" then
                                            assert(math.min(x, size-x, y, size-y) > look.sheet_margin+5, label)
                                        end
                                    end
                                end
                            end
                        end
                    end
                end
            end
        """)

    def test_palm_quire_pin_closes_the_gap_between_both_hinges(self):
        book = self.g.BOOKS.quire
        case = self.g.quire_case_geometry(book)
        cover = self.g.images[self.g.names[self.g.book_cover_image(book)]]
        self.assertEqual((case.lid + case.pad) / 2, case.hinge)
        left, top = int(case.cx) - 27, int(case.hinge)
        for y in range(top, top + 2):
            for x in range(left, left + 56):
                self.assertEqual(255, (cover.px[y * cover.w + x] >> 24) & 255, (x, y))
        for offset in range(3):
            self.assertEqual(0, (cover.px[top * cover.w + left - 1 - offset] >> 24) & 255)

    def test_round_leaf_edges_filter_only_the_opacity_of_the_paper(self):
        disc = self.g.images[self.g.names[self.g.QUIRE_EDGE_IMAGE]]
        colors = {pixel & 0xFFFFFFFF for pixel in disc.px.values()}
        self.assertEqual({0x00FFFFFF, 0xFFFFFFFF}, colors)

    def test_tome_has_a_stitched_strap_and_a_keyhole_clear_of_the_paper(self):
        book = self.g.BOOKS.tome
        cover = self.g.images[self.g.names[self.g.book_cover_image(book)]]
        mid = cover.h // 2
        red = lambda x, y: cover.px[y * cover.w + x] % 256
        self.assertGreater(red(4, mid - 1), red(5, mid - 1))
        self.assertLess(red(5, mid - 4), red(5, mid))
        edge = cover.w - book.margin + 4
        self.assertGreater(red(edge, mid - 2), 140)
        self.assertLess(red(edge + 2, mid - 2), 60)
        self.assertGreater(red(edge + 4, mid - 2), 140)

    def test_full_stacks_keep_the_gilt_rule_clear_and_the_lightest_leaf_on_top(self):
        lua = load_mod()
        g = lua.globals()
        lua.execute(R.CARRY_ALL + """
            dofile_once("mods/witch_notebook/files/grimoire.lua")
            settings["witch_notebook.full_grimoire"] = true
            for _, key in ipairs(BOOK_ORDER) do GlobalsSetValue(book_var(key, "opened"), "1") end
            local draw = BookDraw.image
            function GuiStartFrame() edges = {} end
            function BookDraw.image(x, y, file, z, c, a, sx, sy)
                if file == QUIRE_EDGE_IMAGE or (file == NOTEBOOK_INK_IMAGE and sx >= 90 and sy >= 90 and y > 0) then
                    edges[#edges+1] = {x=x, y=y, w=(sx or 0)*2, z=z, brightness=c[1]}
                end
                draw(x, y, file, z, c, a, sx, sy)
            end
        """)
        for key, held in (("book", 11), ("tome", 13), ("quire", 12)):
            with self.subTest(key=key):
                g.held_item = held
                R.toggle_book(g)
                R.press_button(g, 900007)
                g.BookStore.load(key).spread = 12
                g.notebook_update()
                v, _ = g.notebook_view()
                layers = sorted(g.edges.values(), key=lambda e: e.z)
                self.assertEqual(8, len(layers))
                self.assertGreater(layers[0].brightness, layers[-1].brightness)
                if not v.vertical:
                    for layer in layers:
                        self.assertGreaterEqual(layer.x, v.cover.x + 4)
                        self.assertLessEqual(layer.x + layer.w, v.right - 4)
                        if layer.x < v.hinge:
                            self.assertEqual(v.hinge - v.gap, layer.x + layer.w)
                        else:
                            self.assertEqual(v.hinge + v.gap, layer.x)
                R.toggle_book(g)

    def test_ink_stays_inside_the_projected_sheet_even_at_the_fold(self):
        measure = self.lua.eval("""
            function(def, forward)
                local view = {size=def.page, gap=def.gap, strips=def.strips, strip=def.page/def.strips,
                              vertical=def.round, hinge=251, across0=16}
                local T, D = PageTurn, BookDraw
                local image, shape, spill, dots = D.image, nil, 0, 0
                function D.image(x, y, file, z, color, alpha, sx, sy)
                    local start = (view.vertical and y or x) - view.hinge
                    local width = 2 * NOTEBOOK_BRUSH_RES * (view.vertical and (sy or sx) or sx)
                    assert(width > 0)
                    spill = math.max(spill, shape.a0 - start, start + width - shape.a1)
                    dots = dots + 1
                end
                for frame=0,def.flip_frames do
                    local f = {from=1, to=forward and 2 or 0, frame=frame, lift=24}
                    shape = T.geometry(view, f, 0, def.flip_frames)
                    for _, front in ipairs({true, false}) do
                        local s = T.surface(view, shape, front)
                        -- Ink across the diameter passes the tangent as the sheet rolls over.
                        for u=6,view.size-6 do
                            if view.vertical then s:dot(view.size/2, u) else s:dot(u, view.size/2) end
                        end
                    end
                end
                D.image = image
                return spill, dots
            end
        """)
        for key in ("book", "tome", "quire"):
            for forward in (True, False):
                with self.subTest(key=key, forward=forward):
                    book = self.g.BOOKS[key]
                    spill, dots = measure(book, forward)
                    self.assertGreater(dots, book.page * book.flip_frames // 2)
                    self.assertLess(spill, 1e-6)

    def test_spine_has_whole_evenly_spaced_details_centered_between_the_pages(self):
        for key, count in (("book", 15), ("test", 15), ("tome", 5)):
            with self.subTest(key=key):
                book = self.g.BOOKS[key]
                cover = self.g.images[self.g.names[self.g.book_cover_image(book)]]
                center = book.margin + book.page + book.gap
                self.assertEqual(center * 2, cover.w)
                rows = []
                for y in range(book.margin, book.margin + book.page):
                    # Only the pale thread and gilt on the raised bands are this bright.
                    bright = [x for x in range(center - book.gap, center + book.gap)
                              if cover.px[y * cover.w + x] % 256 > 140]
                    if bright:
                        self.assertEqual(2 * center - 1, bright[0] + bright[-1])
                        rows.append(y)
                runs = [[row for _, row in group] for _, group in
                        itertools.groupby(enumerate(rows), lambda pair: pair[1] - pair[0])]
                self.assertEqual(count, len(runs))
                self.assertEqual(1, len(set(map(len, runs))), runs)
                self.assertEqual(1, len({b[0] - a[0] for a, b in zip(runs, runs[1:])}))
                self.assertLessEqual(abs(rows[0] - (cover.h - 1 - rows[-1])), 1)
