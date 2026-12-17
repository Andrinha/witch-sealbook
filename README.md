# The Witch's Sealbook

A [Noita](https://noitagame.com/) mod: draw magic seals by hand and cast them, as in *Witch Hat Atelier*.

![The Spellbook](workshop_preview_image.png)

Open the spellbook (default key **B**), draw a seal with the mouse — a **ring**, an **element sigil** in the middle and
**signs** around it — and cast it by clicking with the book in hand. The drawing is read like a small program: the
sigil picks the element, the signs shape it into a shot, a wave, an orb, rain, a field or a ring of lights, and make it
push, pull, bind, reflect or follow enemies. Sigils, forms and signs combine into more than 5,000 different seals, and
some combinations resonate into magic of their own.

Open the [illustrated Sign Dictionary](docs/dictionary.html) in a browser to follow nine sample drawings,
look up the symbols in the book and compare the effects of different signs.

![The Spellbook in game](docs/spellbook.gif)

![Drawing and casting Flame Shot](docs/flame_shot.gif)

- 127 seals from the manga and the wiki in the Grimoire, learned from seal sheets found in the world or by drawing them
- 48 hidden resonances: an element, a form and signs that together make something none of them makes alone - a shot that
  ricochets, a spinning drill, a grappling ribbon, a sentry orb, a fountain of lava, a meteor shower; once found, each is
  kept in the Grimoire's Discoveries, with a clue to the next
- every element has a nature of its own: wind passes through enemies, earth bounces, cold freezes water, light flares,
  water puts out fire, smoke blinds
- seven inks that change how a seal behaves
- three books: the Spellbook, the small Palm Quire and the Great Tome for the biggest seals
- the book misreads a sign? **Mark** it: circle its lines and pick what it is - how well it is drawn still counts; a seal
  that fails on one sign tells under it what that looks like, with Mark at hand
- a slip of the mouse? **Undo** (Ctrl+Z) takes back the last line, erasing or marking; hold **Shift** for a compass that
  draws a true ring, **Ctrl** for a straight line from press to release
- hover over a finished drawing to read its effects. If the notes span several pages, use **Up** and **Down** or
  the keys shown next to the page count. The mouse wheel still turns the book's pages.

**Install:** subscribe on the [Steam Workshop](https://steamcommunity.com/sharedfiles/filedetails/?id=3813350195), or
put this folder into `Noita/mods/witch_notebook` and enable it in the Mods menu.

## Five new discoveries

Use a pair of each sign listed here. The book keeps each discovery and its drawing once you find it.

| Discovery | Draw | Try it |
| --- | --- | --- |
| Rime Road | Water splash + Solidification + Cooling | Aim up or down to grow a temporary staircase. Water freezes at the leading edge. |
| Rain Stitch | Water rain + Entwining | Aim near a creature to tie a shower to it. A roof blocks the soaking pulse. |
| Live Wire | Lightning field + Link | Pin the thread at the cursor and walk to sweep it across creatures. Wet targets draw arcs from four times farther away. |
| Kettle | Fire field + Collection | Soak a creature first. The field turns nearby water to steam and launches each wet creature once. |
| Cistern | Hanging or flying orb + Orb sign + Collection | Fill the orb in a pool or under a Fountain. A full orb bursts early and pushes nearby creatures away. |

The seal wheel shows discovery names and flags forbidden magic. Undo history lasts until you quit the run.

## Switch seals without opening the book

Click the **star** beside a finished drawing or pasted sheet to add it to that book's favorites. You can also
middle-click the page. Repeat to remove it. Only favorites appear on the wheel.

With the closed book in hand, **hold R**, point towards a favorite and **release R** to select it. Left-click also
confirms. Return to the center or right-click to cancel. The next left-click in the world casts the chosen seal.
The world keeps moving while you choose.

![Choosing a favorite on the seal wheel, scrolling to the next ring of favorites and casting Lightning column](docs/seal_wheel.gif)

- Each ring has eight fixed directions. The first four favorites go up, right, down and left, then the
  diagonals fill in clockwise. A new favorite takes a free spot. The other seals stay in place.
- **Circle clockwise** once around the center for the next ring, or counterclockwise for the previous one.
  Start in any direction. Returning to the center clears a partial turn. You can also **scroll** between rings.
- The left and right arrows or the page keys (**A** and **D** by default) step through the occupied directions.
  Releasing over an empty direction cancels.
- The ribbon marks the active seal. A drop shows the main dye. Point at a seal to see its drawing, page, element,
  recharge time and ink.
- With **Whole grimoire unlocked** enabled you can also star its castable pages. The Test Book keeps its full catalogue.

Change **Seal wheel (hold)** and **Book UI scale** in Mod settings. If the wheel and the book share a key,
the book opens.

## Layout

| Path | What |
| --- | --- |
| `init.lua`, `settings.lua` | entry point and mod settings |
| `files/notebook.lua`, `book_*.lua`, `page_turn.lua` | the book's GUI: drawing, pages, flipping |
| `files/seal.lua`, `recognizer.lua`, `templates.lua` | reading a drawing into a seal tree ($P+ point-cloud recognizer) |
| `files/seal_spell.lua`, `dictionary.lua`, `cast.lua`, `manifest.lua` | meaning of a seal and casting it |
| `files/resonances.lua`, `resonance_cast.lua`, `element_traits.lua` | resonances and the elements' natures |
| `files/effects/`, `files/behaviors/` | the spells' effects in the world, including a small fluid solver for fire |
| `files/grimoire.lua` | the wiki's seals (generated by `tools/make_grimoire.py`) |
| `docs/` | design notes; start with `docs/architecture.md` |
| `tools/` | generators for templates, the grimoire, sprites |
| `tests/` | offline tests that run the mod's Lua against stubs of the game API |

## Tests

```
pip install lupa pillow
cd tests
python -m unittest discover -p "test_*.py"
python run_tests.py          # recognition and the notebook scenario, ~10 min
```

Some tests and tools read Noita's unpacked `data/` folder or a local copy of the wiki in `../reference/`; they need
them to run.

## License

The mod's code and art are under the [MIT License](LICENSE). Seal shapes from wha-spell-simulator (MIT) and from the
Independent Witch Hat Atelier Wiki (CC BY-SA 3.0) keep their own licenses — see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

This is an unofficial fan project. *Witch Hat Atelier* is © Kamome Shirahama / Kodansha; Noita is © Nolla Games.
