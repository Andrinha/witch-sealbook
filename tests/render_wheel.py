"""Render the seal wheel from actual notebook_update frames and the game's font, as in render_book.py.

    python tests/render_wheel.py [out_dir]
"""
import math
import os
import sys

import numpy as np
from PIL import Image

import render_book as RB
import run_tests as R
from test_book_wheel import KEY, SHEETS, click_star, hold, release, star_sheets


def main(out):
    os.makedirs(out, exist_ok=True)
    book = RB.Book()
    book.lua.execute(RB.CARRY_ALL + """
        held_item, SW, SH = 11, 640, 360
        function InputGetMousePosOnScreen() return mouse[1] * 720 / SH, mouse[2] * 720 / SH end
    """)
    g = book.g
    g.globals[g.SHEET_PENDING_VAR] = SHEETS
    book.frame()
    # Put the last two sheets on the second ring with the open book's own star buttons.
    star_sheets(g, count=8)
    g.globals["witch_notebook.opened"] = "1"
    RB.open_book(g)
    view, _ = g.notebook_view()
    x, y = view.back.x, view.back.y
    click_star(g)
    book.render(book.frame(), os.path.join(out, "favorite_page.png"), crop=(x-52, y-34, view.right+30, y+view.size+54))
    click_star(g, "front")
    R.toggle_book(g)
    g.SW, g.SH = 320, 320
    hold(g, x=160, y=138)
    g.mouse[2] = 55
    book.frame()
    release(g)

    def aim(angle=0, radius=0):
        a = math.radians(angle)
        g.mouse[1] = 160 + radius * math.sin(a)
        g.mouse[2] = 138 - radius * math.cos(a)

    # From the ribbon to Watershot, a complete clockwise turn to Water Dragon, then Ring of Fire.
    stills = {24: "idle", 84: "wheel", 154: "trail", 212: "second_ring"}
    frames = []
    for t in range(324):
        g.pressed[KEY] = t == 0
        g.keys_down[KEY] = t < 282
        if t < 48:
            aim(0, max(0, t - 36) * 6.5)
        elif t < 96:
            aim(min(45, max(0, t - 54) * 2.5), 78)
        elif t < 224:
            aim(min(360, 45 + (t - 96) * 3.75), 78)
        else:
            aim(min(90, (t - 224) * 3.75), 78)
        draws = book.frame()
        if t % 2:
            continue
        frame = book.render(draws, None)
        if t in stills:
            frame.save(os.path.join(out, "seal_" + stills[t] + ".png"))
        frames.append(frame)
    assert g.BookStore.load("book").active == 10
    for i in range(1, 11):
        g.BookStore.toggle_star(g.BookStore.load("book"), i)
    hold(g, x=160, y=138)
    for _ in range(10):
        book.frame()
    book.render(book.frame(), os.path.join(out, "empty_wheel.png"))
    release(g)
    # One palette for the whole clip keeps the stationary filigree steady as the lights move.
    samples = np.vstack([np.asarray(f)[::4, ::4] for f in frames[2::9]])
    palette = Image.fromarray(samples).quantize(colors=256)
    frames = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    duration = [30, 30, 40] * (len(frames) // 3)
    path = os.path.join(out, "seal_wheel.gif")
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=duration, loop=0)
    print(path)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(RB.HERE, "output", "wheel"))
