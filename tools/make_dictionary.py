"""Build the offline Sign Dictionary from the same shapes and effects as the open Spellbook.

Run python tools/make_dictionary.py from the mod folder with lupa installed.
"""
import html
import math
from pathlib import Path

from lupa import luajit21

MOD = Path(__file__).resolve().parents[1]
OUT = MOD / "docs" / "dictionary.html"


def load_dictionary():
    lua = luajit21.LuaRuntime()
    for source in ("templates.lua", "dictionary.lua"):
        lua.execute((MOD / "files" / source).read_text(encoding="utf-8"))
    return lua.globals()


BOOK = load_dictionary()


def template(shapes):
    """First variant of each shape, as shown on the legend pages of the book."""
    return [[(p[1], p[2]) for p in stroke.values()] for stroke in shapes[1].values()]


def svg_strokes(strokes, size=120, pad=10, cls="ink"):
    """strokes: lists of (x, y) in 0..1"""
    out = [f'<svg viewBox="0 0 {size} {size}" aria-hidden="true">']
    for s in strokes:
        pts = " ".join(f"{pad + x * (size - 2 * pad):.1f},{pad + y * (size - 2 * pad):.1f}" for x, y in s)
        out.append(f'<polyline class="{cls}" points="{pts}"/>')
    out.append("</svg>")
    return "".join(out)



def arc(cx, cy, r, a0, a1, n=24):
    return [(cx + r * math.cos(a0 + (a1 - a0) * i / n), cy + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


# Notes for the five introductory sigils and ten basic signs. The index below also shows
# the rest of the book's vocabulary directly from the game.
ELEMENTS = {
    "fire": "Keep the horns apart from the triangle. Draw a short stem below its base.",
    "water": "Connect the two drops with an S-shaped wave.",
    "wind": "Draw the double spiral upright, with three short rays on each side.",
    "earth": "Draw the vertical stem, the bent sides and both long horizontal bars. Add a dot on each side.",
    "light": "Center the diamond in a square and add the rays.",
}

# The wiki distinguishes documented effects from interpretations. Keep the mod's rules separate.
SIGN_ROWS = {
    "column": ("Point the stem toward the center and leave the bar on the outside.",
               "A column directs the flow of magic.",
               "Aim a shot with the mouse. Turn the sign outward for a wave."),
    "dispersion": ("Add an arc under the base of a Column.",
                   "Magic spreads out from the seal.",
                   "Send a wave outward. Add Stability or Stillness to hold it as a field. For rain, use the Rain frame."),
    "levitation": ("Point the arrow toward the center.",
                   "Levitation lifts the target. An inverted sign can counter the lift.",
                   "An orb hangs in front of you. Add a smaller Column to send it flying."),
    "convergence": ("Draw a triangle with its flat side toward the center, as shown here.",
                    "Magic converges on a point and can pack loose material together.",
                    "Focus the spell. Some elements change, including water into ice and wind into vacuum."),
    "pull": ("Point the arrowhead toward the center.",
             "Pulling draws a target toward the seal.",
             "Draw enemies and loose objects closer. Reverse the sign to push them away."),
    "crush": ("Draw a zigzag with two peaks toward the center.",
              "Crushing breaks materials down. Inverting it can restore a crushed object.",
              "Bore through rock and turn it to sand. An inverted sign hardens sand and snow."),
    "pierce": ("Draw a line through a small diamond.",
               "Piercing shapes magic into projectiles.",
               "Shots pierce enemies. More signs can add shots to a volley or lights to an orbiting ring."),
    "crosshair": ("Leave a gap at the center of the cross.",
                  "The sign directs magic toward a target.",
                  "Shots home in. Fields and waves appear at the cursor. A rain cloud follows a nearby enemy."),
    "expansion": ("Point both chevrons away from the center.",
                  "Expansion enlarges its target. Its inverse shrinks it.",
                  "Enlarge a wave, field or ring. A larger shot also moves more slowly. Reverse the sign to shrink it."),
    "stability": ("Draw two parallel waves.",
                  "Stability helps keep the target balanced.",
                  "Stop a shot in midair, hold a wave as a field or extend the life of a ring of lights."),
}

RULES = [
    ("Choose a sigil", "Start with a single element in the middle of the page. Draw it upright."),
    ("Place the signs", "Draw signs around the sigil with room between them. Start with two on opposite sides."),
    ("Close the ring last", "Hold Shift for the compass or draw a circle freehand. A gap keeps the seal from activating."),
    ("Check the reading", "Hover over the drawing. If the book misread a symbol, choose Mark and circle its strokes."),
    ("Try a splash", "A basic element alone makes a few short drops. Add Columns for a longer shot."),
    ("Keep it balanced", "A round ring and clear strokes help precision. Extra signs beyond four cost precision. Uneven spacing can cause a misfire."),
]


def fit(strokes):
    """template strokes -> centered at 0,0, largest side 1"""
    xs = [x for s in strokes for x, _ in s]; ys = [y for s in strokes for _, y in s]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    k = 1 / max(max(xs) - min(xs), max(ys) - min(ys))
    return [[((x - cx) * k, (y - cy) * k) for x, y in s] for s in strokes]


def put(strokes, cx, cy, size, angle=0.0):
    c, s_ = math.cos(angle), math.sin(angle)
    return [[(cx + (x * c - y * s_) * size, cy + (x * s_ + y * c) * size) for x, y in st] for st in fit(strokes)]


def ring(r, cx=0.5, cy=0.5):
    return [arc(cx, cy, r, 0, 2 * math.pi, 72)]


def sigil(key):
    return template(BOOK.TEMPLATES_SIGILS[key])


def sign(key):
    return template(BOOK.TEMPLATES_SIGNS[key])


def signs_around(key, r, angles, size=0.09, cx=0.5, cy=0.5):
    """signs on a circle of radius r, each turned so its bottom-of-ring pose faces the center"""
    out = []
    for deg in angles:
        a = math.radians(deg)
        out += put(sign(key), cx + r * math.cos(a), cy + r * math.sin(a), size, a - math.pi / 2)
    return out


CROSS, PAIR_SIDES, PAIR_VERT = [0, 90, 180, 270], [0, 180], [90, 270]


def seal(element, *groups):
    strokes = ring(0.46) + put(sigil(element), 0.5, 0.5, 0.2)
    for key, angles in groups:
        strokes += signs_around(key, 0.33, angles)
    return strokes


BASIC = [
    ("Fire Column", seal("fire", ("column", CROSS)), "Four Columns send a shot of fire toward the cursor."),
    ("Water Orb", seal("water", ("levitation", CROSS)), "Four Levitation signs hold a sphere of water in front of you."),
    ("Water Wave", seal("water", ("dispersion", CROSS)), "Dispersion sends a wave of water out from the caster."),
    ("Water Field", seal("water", ("dispersion", PAIR_SIDES), ("stability", PAIR_VERT)),
     "Keep two Dispersion signs and replace the other two with Stability. Water stays in a circle."),
]

COMPLEX = [
    ("Ice Spear", seal("water", ("convergence", PAIR_VERT), ("column", PAIR_SIDES)),
     "Convergence turns water to ice. The two Columns fire an ice shot. Add Piercing to pass through enemies."),
    ("Steam Blast", ring(0.46) + put(sigil("fire"), 0.39, 0.5, 0.17) + put(sigil("water"), 0.61, 0.5, 0.17)
     + signs_around("convergence", 0.35, CROSS),
     "Fire and water make steam. Convergence turns it into Steam Blast. Without Columns, it leaves the seal as a splash."),
    ("Funnel", seal("wind", ("levitation", PAIR_SIDES), ("pull", PAIR_VERT)),
     "Levitation holds an orb of wind in place. Pulling draws enemies and objects toward it."),
    ("Wall Breaker", seal("earth", ("column", PAIR_SIDES), ("crush", PAIR_VERT)),
     "Earth, Column and Crushing form Wall Breaker. A shot bores through rock and turns it into sand."),
    ("Directed Column", seal("earth", ("column", [150, 180, 210])),
     "The three Columns point together, so the shot follows your aim. Uneven spacing makes this seal less stable."),
]


def examples(items):
    return "".join(f'<figure class="seal">{svg_strokes(st, size=240, pad=6)}'
                   f'<figcaption><b>{html.escape(title)}</b><p>{html.escape(text)}</p></figcaption></figure>'
                   for title, st, text in items)


def card(strokes, name, *lines):
    text = "".join(f'<p>{html.escape(line)}</p>' for line in lines if line)
    return f'<figure class="card">{svg_strokes(strokes)}<figcaption><b>{html.escape(name)}</b>{text}</figcaption></figure>'


def index():
    groups = {"More elements": [], "More signs": [], "Special sigils": [], "Sculptures": [], "Frames": []}
    for key in BOOK.DICTIONARY_CENTER_ORDER.values():
        if key in ELEMENTS:
            continue
        d = BOOK.DICTIONARY_SIGILS[key]
        group = "Sculptures" if d.shape else "Special sigils" if d.manifest or d.behavior or d["self"] else "More elements"
        groups[group].append(card(sigil(key), d.name, d.hint))
    for key in BOOK.DICTIONARY_SIGN_ORDER.values():
        if key not in SIGN_ROWS:
            d = BOOK.DICTIONARY_SIGNS[key]
            groups["More signs"].append(card(sign(key), d.name, d.hint))
    for key in BOOK.DICTIONARY_FRAME_ORDER.values():
        d = BOOK.DICTIONARY_FRAMES[key]
        groups["Frames"].append(card(template(BOOK.TEMPLATES_FRAMES[key]), d.name, d.hint))
    return "".join(f'<details><summary>{name} ({len(cards)})</summary><div class="grid compact">{"".join(cards)}</div></details>'
                   for name, cards in groups.items())


def build():
    elements, effect = BOOK.DICTIONARY_ELEMENTS, BOOK.dictionary_effect
    sigil_cards = [card(sigil(key), elements[key].name, hint) for key, hint in ELEMENTS.items()]
    sign_cards = []
    for key in BOOK.DICTIONARY_BASIC_SIGNS.values():
        shape, lore, game = SIGN_ROWS[key]
        sign_cards.append(card(sign(key), BOOK.DICTIONARY_SIGNS[key].name, shape, lore, "In Noita, " + game[:1].lower() + game[1:]))
    forms = {"burst": "No form signs", "column": "Column", "dispersion": "Dispersion",
             "field": "Dispersion + Stability", "levitation": "Levitation alone"}
    head = "".join(f'<th scope="col">{n}</th>' for n in forms.values())
    rows = []
    for base in ELEMENTS:
        for key in (base, elements[base].condensed):
            name = elements[key].name + ("" if key == base else " (Convergence)")
            cells = [effect(key, f, f == "levitation").text for f in forms]
            rows.append(f'<tr><th scope="row">{html.escape(name)}</th>'
                        + "".join(f"<td>{html.escape(c)}</td>" for c in cells) + "</tr>")
    rules = "".join(f"<div class='rule'><b>{html.escape(t)}</b><p>{html.escape(d)}</p></div>" for t, d in RULES)
    mix_rows = []
    for pair, mix in BOOK.DICTIONARY_MIXES.items():
        a, b = pair.split("+")
        cells = [elements[mix].name, effect(mix, "burst").text, effect(mix, "column").text]
        mix_rows.append(f'<tr><th scope="row">{html.escape(elements[a].name)} + {html.escape(elements[b].name)}</th>'
                        + "".join(f"<td>{html.escape(c)}</td>" for c in cells) + "</tr>")
    mixes = "".join(sorted(mix_rows))

    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sign Dictionary</title>
<style>
:root {{ --ground:#e9ebef; --text:#1d1b26; --muted:#5d5a6c; --rule:#cfd2da; --paper:#ece0c0; --edge:#6e5037; --ink:#231c3a; --accent:#5b45c8; --warm:#9a5a1c; }}
@media (prefers-color-scheme: dark) {{ :root {{ color-scheme: dark; --ground:#15141b; --text:#e8e6ef; --muted:#a09cb2; --rule:#2d2b38; --accent:#9d8cf0; --warm:#e0a15a; }} }}
body {{ margin:0; background:var(--ground); color:var(--text); font:15px/1.55 "PT Sans","Segoe UI",sans-serif; }}
main {{ max-width:1120px; margin:0 auto; padding-inline:16px; padding-block:32px 64px; display:grid; gap:36px; }}
h1,h2 {{ font-family:"Philosopher",Georgia,serif; margin:0; text-wrap:balance; }}
h1 {{ font-size:34px; }} h2 {{ font-size:22px; }}
header, section {{ display:grid; gap:12px; }}
section {{ border-top:1px solid var(--rule); padding-top:20px; }}
header p, section > p {{ margin:0; color:var(--muted); max-width:72ch; }}
.grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(190px,1fr)); gap:18px; }}
.card, .seal {{ margin:0; display:grid; gap:8px; align-content:start; }}
svg {{ width:100%; max-width:100%; aspect-ratio:1; display:block; background:var(--paper); border:2px solid var(--edge); border-radius:3px; box-sizing:border-box; }}
polyline {{ fill:none; stroke:var(--ink); stroke-width:2.2; stroke-linecap:round; stroke-linejoin:round; }}
figcaption {{ display:grid; gap:4px; }} figcaption p {{ margin:0; color:var(--muted); font-size:14px; }}
.card figcaption p:nth-of-type(3) {{ color:var(--text); }}
main, header, section, details {{ min-width:0; grid-template-columns:minmax(0,1fr); }}
nav {{ display:flex; flex-wrap:wrap; gap:6px 16px; }}
summary {{ cursor:pointer; padding:6px 0; font-weight:bold; }}
details[open] summary {{ margin-bottom:8px; }}
.compact {{ grid-template-columns:repeat(auto-fill,minmax(140px,1fr)); }}
.compact svg {{ max-width:110px; }}

.seals {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(240px,1fr)); gap:18px; }}
.rules {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(280px,1fr)); gap:14px 24px; }}
.rule p {{ margin:2px 0 0; color:var(--muted); }}
.table {{ overflow-x:auto; }}
table {{ border-collapse:collapse; min-width:720px; width:100%; font-size:14px; }}
th, td {{ text-align:left; vertical-align:top; padding:8px 10px; border-bottom:1px solid var(--rule); }}
thead th {{ color:var(--muted); font-weight:700; }}
ul {{ margin:0; padding-left:20px; color:var(--muted); }} li {{ margin:4px 0; }}
th[scope="row"] {{ position:sticky; left:0; background:var(--ground); }}
@media (max-width: 500px) {{
    .grid:not(.compact), .seals, .rules {{ grid-template-columns:minmax(0, 1fr); }}
    .grid:not(.compact) .card {{ grid-template-columns:30% minmax(0, 1fr); gap:12px; }}
    .compact {{ grid-template-columns:repeat(auto-fill,minmax(118px,1fr)); }}
    .seal svg {{ max-width:280px; justify-self:center; }}
}}
a {{ color:var(--accent); }}
</style>
</head>
<body>
<main>
<header>
<h1>Sign Dictionary</h1>
<p>Draw a seal in <i>The Witch's Sealbook</i> for Noita. These examples use the same shapes as the Spellbook. The effects describe the mod's interpretation of <i>Witch Hat Atelier</i>.</p>
<nav aria-label="Dictionary sections">
<a href="#draw">First seals</a><a href="#sigils">Sigils</a><a href="#signs">Signs</a><a href="#index">More symbols</a>
<a href="#forms">Effects</a><a href="#examples">Combinations</a><a href="#mixes">Mixes</a>
</nav>
</header>

<section id="draw"><h2>Draw your first seal</h2>
<div class="rules">{rules}</div>
<div class="seals">{examples(BASIC)}</div>
</section>

<section id="sigils"><h2>Five starting sigils</h2>
<p>Choose one of these for the center of the ring. In the manga, Light belongs to the domain of Fire. In the mod, each has its own sigil and effects.</p>
<div class="grid">{"".join(sigil_cards)}</div></section>

<section id="signs"><h2>Basic signs</h2>
<p>Imagine each sign at the bottom of the ring, with the center above it. Rotate the sign as you move it around the ring. Two or more directional signs tilted sideways together can make a shot spin.</p>
<div class="grid">{"".join(sign_cards)}</div></section>

<section id="index"><h2>More symbols in the Spellbook</h2>
<p>Draw an element, special sigil or sculpture at the center. Place signs around the sigil. Draw a frame inside the ring, large enough to surround the sigil.</p>
{index()}</section>

<section id="forms"><h2>How signs change each element</h2>
<p>Each pair shows the ordinary element followed by the effect of adding Convergence. Levitation alone holds an orb in place. Add a smaller Column to give it forward motion.</p>
<div class="table" tabindex="0" role="region" aria-label="Effects by form"><table><thead><tr><th scope="col">Element</th>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div></section>

<section id="examples"><h2>Combining signs</h2>
<div class="seals">{examples(COMPLEX)}</div></section>

<section id="mixes"><h2>Mixing two elements</h2>
<p>Draw both sigils inside a single ring. Check the book's reading before you add more signs.</p>
<div class="table" tabindex="0" role="region" aria-label="Element combinations"><table><thead><tr>
<th scope="col">Sigils</th><th scope="col">Result</th><th scope="col">No form signs</th><th scope="col">Column</th>
</tr></thead><tbody>{mixes}</tbody></table></div></section>

<section><h2>Beyond the first page</h2>
<ul>
<li>An extra ring strengthens a spell. A small seal inside a larger one can cast alongside it.</li>
<li>Connect two seals with a line to cast them together. Repetition can repeat a spell you have cast.</li>
<li>Some combinations have special effects. The Grimoire keeps the resonances you discover.</li>
</ul></section>

<section><h2>Sources</h2>
<ul>
<li>Glyphs and effects come from the mod's templates and dictionary. Some templates are adapted from <a href="https://github.com/ytnrvdf/wha-spell-simulator">wha-spell-simulator</a> (MIT, © 2026 Nervadof).</li>
<li>Background and fan interpretations from the Independent Witch Hat Atelier Wiki are in <a href="https://witchhatatelier.telepedia.net/wiki/Signs">Signs Explained</a>, <a href="https://witchhatatelier.telepedia.net/wiki/Sigils">Sigils Explained</a> and <a href="https://witchhatatelier.telepedia.net/wiki/Magic">Magic</a>.</li>
</ul></section>
</main>
</body>
</html>
"""
    return page


if __name__ == "__main__":
    page = build()
    with OUT.open("w", encoding="utf-8", newline="\n") as target:
        target.write(page)
    print("written", OUT)
