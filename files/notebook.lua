-- The witch's books of seals (books.lua): the Palm Quire, the Spellbook every run starts with and the Great Tome. The configured key
-- opens the book in hand, else the one opened last, while it is in the inventory; right click opens the book in hand.
-- Holding the seal wheel key with a closed book in hand chooses a seal without turning pages (book_wheel.lua).
-- The names over the book switch to the others the witch carries. The Spellbook's first spreads explain how to draw
-- and what the inks do, the tome opens with
-- its title; then come the seals, one a page, and a blank page for the next.
-- Draw with the left mouse button - a ring, a sigil in the center and signs around it (see seal.lua). As in Witch Hat
-- Atelier the seal awakens when its ring closes: draw the ring with a gap, the symbols inside, then close the gap - the
-- seal stays on its page and becomes the book's active one. A click on a seal's page makes it active: the book in hand
-- casts it, with no limit (spellbook.lua). A/D (configurable), the arrows or the mouse wheel turn the pages; the eraser or right click
-- removes part of a drawing, the clear button empties the page, Undo or Ctrl+Z takes back the last change (book_undo.lua).
-- Shift (configurable) held, the pen draws with a compass: a true ring (book_compass.lua). Ctrl (configurable) held
-- with the pen, it draws a straight line: pressed where the line begins, dragged to where it ends, shown where it will
-- lie while the mouse moves (book_line.lua). The configured key, Esc or a click outside closes it.
-- Drawing spends witch ink (ink.lua): the bottles beside the book are the inks in the flasks, a click picks the one to
-- draw with, and a seal takes on the inks it is drawn with. Sheets with seals found in the world (sheets.lua) are
-- pasted in as pages of their own, into a book that holds them. The button over the book opens its other part, the
-- wiki's grimoire (grimoire.lua): the learned seals that fit the book, a page each, sorted in sections, to study and
-- redraw; with the mod setting "full_grimoire" all of them, and a click makes one the active seal, as if it were drawn.
-- The Test Book (test_book.lua) has no pages to draw on: it shows only its own, every sigil with every sign, in sections
-- to jump to over and under it, and a click makes one the active seal. What a seal does (spell_notes.lua) is written
-- beside the Test Book's pages, and under the book for a drawn seal under the mouse.
-- A book's pages are kept in the run's globals by book_store.lua, as text (strokes.lua); the pages that are the same in
-- every run and the pen's kit are in book_pages.lua, the mouse and its calibration in book_mouse.lua. A drawing is read
-- by book_reading.lua a little each frame, the book open to drawing meanwhile.
-- The books' look is in book_gfx.lua, a page turning over in page_turn.lua: a book's page turns sideways, the quire's
-- round leaves flip up over the hinge at their top, onto its lid.

dofile_once( "mods/witch_notebook/files/book_key.lua" )
local D = BookDraw
local T = PageTurn
local S = BookStore -- a book's pages as the run keeps them (book_store.lua)
local M = BookMouse -- the mouse on the gui (book_mouse.lua)
local P = BookPages -- the pen's kit, the hints and the front pages (book_pages.lua)
local K = BookMarks -- marking what lines are: the lasso and the menu of readings (book_marks.lua)
local save_seal, load_book, wiki_page_strokes = S.save_seal, S.load, S.wiki_page_strokes
local is_learned, learn = book_seal_known, book_learn_seal -- books.lua
local draw_strokes, centered_on, draw_bottle, paper_color = P.strokes, P.centered, P.bottle, P.paper_color

local KEY_LEFT, KEY_RIGHT = 80, 79 -- turn the pages besides the configured keys (book_turn_keys)
local MOUSE_LEFT = 1            -- data/scripts/debug/keycodes.lua: Mouse_left
local MOUSE_RIGHT = 2           -- Mouse_right
local WHEEL_UP, WHEEL_DOWN = 4, 5 -- Mouse_wheel_up, Mouse_wheel_down
local MIN_SIZE = 20   -- smallest accepted sigil, in gui units
local RESULT_FRAMES = 50
local NOTE_FRAMES = 150
local TEAR_FRAMES = 150 -- "tear out" asks again, a second click within this time tears the page out
local MAX_POINTS = 5000
local ERASER_RADIUS = 6
local FRONT_PAGES = 2 -- a book's inside of the cover and its title page: no page numbers
local FLIP_GAP = 5     -- turned quickly, the next sheet lifts at least this many frames after the last one
local FLIP_SHEETS = 6  -- at most this many sheets in the air: a longer way turns several pages at once
local FIRST_OPEN_WAIT = 20 -- opened for the first time, the book lies open this long, then turns to the blank page
local FULL_GRIMOIRE_SETTING = "witch_notebook.full_grimoire"
local MARK_SELECTS_INK_SETTING = "witch_notebook.mark_selects_ink"
-- buttons need ids that stay the same every frame, ink dots use ids from 1 upwards
local BUTTON = {
	RECALIBRATE = 900002, BACK = 900003, ON = 900004, -- 900001 and 900008: the calibration's (book_mouse.lua)
	TEAR = 900005, -- and the next one for the right page
	EDIT = 900300, -- and the next one for the right page
	WIKI = 900007, ERASER = 900009, UNDO = 900096, MARK = 900097, RETRY = 900098, CLEAR = 900099,
	TAB = 900010, -- and the next ones, a section each
	BOOK = 900100, -- and the next ones, a book each
	TEST = 900200, -- and the next ones: the Test Book's groups, then (+20) items, then (+40) parts
}

local BOOK_GIVEN_FLAG = "witch_notebook_spellbook" -- every run starts with the Spellbook
local LEARNED_VAR = BOOK_LEARNED_VAR -- the wiki's seals learned (books.lua)

-- on paper (book_pages.lua), and around the book
local INK_COLOR, NOTE_COLOR, ERROR_COLOR, NUMBER_COLOR = P.INK_COLOR, P.NOTE_COLOR, P.ERROR_COLOR, P.NUMBER_COLOR
local GOLD_COLOR = { 0.95, 0.8, 0.45 }
local LIGHT_TEXT = { 0.93, 0.9, 0.82 }
local GREY = { 0.7, 0.7, 0.7 }

local FROZEN_BUTTONS = { "Fire", "Fire2", "Action", "Throw", "Interact", "Left", "Right", "Up", "Down", "Jump", "Run", "Fly", "Dig" }

local gui
local is_open = false
local opening_age = 0 -- one fade for the whole session, including changes of book or section
local shown_binds = {} -- keys reflected in each book's tooltip
local cur          -- the book open, or opened last: seals holds completed pages and unfinished drafts (draft = "1");
                   -- blank is the next empty page, edit is the draft or blank page being drawn on.
local view         -- where the open book lies this frame (layout)
local is_drawing = false
local ink_debt = {}    -- fractions of a cell already drawn, kept separately for each ink
local result -- { text, frames }: temporary feedback for a drawing that stays editable
local awakening -- { page, state }: a seal just recognized lights up on its page (awaken.lua)
local note   -- { text, frames }: a word under the book
local tear -- { seal, frames }: "tear out" was clicked once
local flips = {}  -- the sheets in the air: { from, to, frame, back }, turning over from spread 'from' to 'to' (with
                  -- 'back' turning back to 'from'); cur.spread is where they all lead
local queued = 0  -- spreads still to turn (+ on, - back), a sheet at a time
local drag -- { f = the sheet held, x0, y0, frames, moved, speed }: a page's corner held with the mouse
local flip_wait = 0 -- frames before the next sheet may lift
local notebook_box -- { x0, y0, x1, y1 }: gui area of the book, a click outside closes it
local frozen_player -- the witch whose controls the book turned off, even if the player changes while pointing
local last_player -- a previous form may return with a different ID after polymorph
local wait_release = false -- a click that opened/closed the book or ended the calibration: controls stay frozen and nothing is
                           -- drawn until the button is released, so the wand doesn't fire
local press_at              -- { x, y }: where the current left press began, through the frame of its release
notebook_button_rects = {}  -- id -> { x, y, w, h } of the panel buttons (the tests press them where they are)
local wiki = false          -- the book shows the wiki's grimoire (grimoire.lua) instead of the drawn seals
local hover_entry           -- the grimoire page under the mouse: its effect is written under the book
local hover_text            -- ... or what the page or the bottle under the mouse is
local hover_seal            -- ... or the seal whose notes can be paged through under or beside the book
local selected_ink = "ink"  -- the ink the book draws with (ink.lua INKS)
local amounts = {}          -- how much of every ink the flasks hold

local function get_player()
	return ( EntityGetWithTag( "player_unit" ) or {} )[1]
end

-- the witch's speed (world pixels a second), for the quire's strap to swing with; nil, nil when there's none
local function witch_speed()
	local player = get_player()
	local c = player and EntityGetFirstComponent( player, "CharacterDataComponent" )
	if not c then return nil, nil end
	local vx, vy = ComponentGetValue2( c, "mVelocity" )
	if type( vx ) ~= "number" or type( vy ) ~= "number" then return nil, nil end
	return vx, vy
end
local strap_flipping = false -- a leaf was flipping last frame (one starting jolts the quire's strap)

local function set_controls_enabled( player, enabled )
	local controls = player and EntityGetFirstComponentIncludingDisabled( player, "ControlsComponent" )
	if not controls then return end
	-- The component and its tags survive the witch being serialized during a
	-- polymorph. Only release a lock that the book or its wheel took.
	local tag = "witch_notebook_controls"
	if enabled then
		if not ComponentHasTag( controls, tag ) then return end
		ComponentRemoveTag( controls, tag )
		if player == frozen_player then frozen_player = nil end
	else
		if not ComponentHasTag( controls, tag ) then
			if ComponentGetValue2( controls, "enabled" ) == false then return end
			ComponentAddTag( controls, tag )
		end
		frozen_player = player
	end
	ComponentSetValue2( controls, "enabled", enabled )
	if not enabled then
		-- the disabled component keeps its last state, so release every button explicitly
		for _, name in ipairs( FROZEN_BUTTONS ) do
			ComponentSetValue2( controls, "mButtonDown" .. name, false )
		end
	end
	return true
end

---- the witch's books: which ones they carry, which is in hand ----

-- the books in the witch's inventory (held, in the quick or the full inventory): key -> true
local function carried_books( player )
	local out = {}
	for _, item in ipairs( player and EntityGetWithTag( BOOK_TAG ) or {} ) do
		if EntityGetRootEntity( item ) == player then out[book_key_of( item )] = true end
	end
	return out
end

local function held_book( player )
	local inventory = EntityGetFirstComponentIncludingDisabled( player, "Inventory2Component" )
	local item = inventory and ComponentGetValue2( inventory, "mActiveItem" )
	if item and item ~= 0 and EntityHasTag( item, BOOK_TAG ) then return book_key_of( item ), item end
end

-- A book in hand still recharging after a seal stronger than a shot: a short bar over the witch's head empties as it
-- recharges, in the colors of the game's reload bar (book_gfx.lua draws its frame and its fill). It stands in the world,
-- by the witch, so the screen's size and the game's resolution settings can't move it off. Made once: its fill only
-- shrinks from the right (no picture changes, nothing to reload). A wait no longer than the book's own delay (a shot)
-- isn't shown: the bar would blink at every click. cast.lua spellbook_use keeps on the book the frame it can cast
-- again and how long it waits.
local RECHARGE_TAG = "witch_recharge_bar"
local RECHARGE_ABOVE = 24 -- world pixels over the witch's feet
local function show_recharge( player )
	local bar = ( EntityGetWithTag( RECHARGE_TAG ) or {} )[1]
	if bar and not EntityHasTag( bar, RECHARGE_TAG ) then bar = nil end
	local left, total, delay = 0, 0, 0
	local inventory = player and EntityGetFirstComponentIncludingDisabled( player, "Inventory2Component" )
	local item = inventory and ComponentGetValue2( inventory, "mActiveItem" )
	if item and item ~= 0 and EntityHasTag( item, BOOK_TAG ) then
		delay = BOOKS[book_key_of( item )].cast_delay
		for _, comp in ipairs( EntityGetComponentIncludingDisabled( item, "VariableStorageComponent" ) or {} ) do
			if ComponentGetValue2( comp, "name" ) == SPELLBOOK_NEXT_CAST_VAR then
				left = ComponentGetValue2( comp, "value_int" ) - run_frame() -- the run's clock (run_clock.lua)
				total = ComponentGetValue2( comp, "value_float" ) or 0
			end
		end
	end
	if left <= 0 or total <= delay or left > total then
		if bar then EntityKill( bar ) end
		return
	end
	if not bar then
		bar = EntityCreateNew( RECHARGE_TAG )
		EntityAddTag( bar, RECHARGE_TAG )
		-- the bar's place is the inside's left end: the frame a pixel round it, the fill from there
		EntityAddComponent2( bar, "SpriteComponent", { image_file = BOOK_RECHARGE_FRAME, offset_x = 1, offset_y = 1, z_index = -60,
			update_transform_rotation = false } )
		EntityAddComponent2( bar, "SpriteComponent", { _tags = "witch_fill", image_file = BOOK_RECHARGE_FILL, z_index = -61,
			has_special_scale = true, special_scale_x = 1, special_scale_y = 1, update_transform_rotation = false } )
	end
	local fill = EntityGetFirstComponentIncludingDisabled( bar, "SpriteComponent", "witch_fill" )
	if fill then ComponentSetValue2( fill, "special_scale_x", left / total ) end
	local x, y = EntityGetTransform( player )
	EntitySetTransform( bar, x - BOOK_RECHARGE_W / 2, y - RECHARGE_ABOVE )
end

-- which book the configured key opens: the one in hand, else the one opened last, else the first the witch carries
-- Right click passes held_only: only the book in hand can open this way.
local function book_to_open( player, carried, held_only )
	local key = held_book( player )
	if key and carried[key] then return key end
	if held_only then return nil end
	key = GlobalsGetValue( BOOK_OPEN_VAR, "book" )
	if carried[key] then return key end
	for _, k in ipairs( { "book", "tome", "quire", "test" } ) do
		if carried[k] then return k end
	end
end

---- the open book's pages (book_store.lua keeps them in the run's globals) ----

-- A drawing of the book 'def' in the grimoire's units (SEAL_PAGE_SIZE, the ring around its middle - fx_seal draws it in
-- the air): a sheet's already is, a drawn seal is on its book's page
local function seal_page_units( def, seal )
	local k = SEAL_PAGE_SIZE / def.page
	if seal.sheet ~= "" or k == 1 then return seal.strokes end
	local c, out = SEAL_PAGE_SIZE / 2, {}
	for i, stroke in ipairs( seal.strokes ) do
		local line = { ink = stroke.ink }
		for j, p in ipairs( stroke ) do line[j] = { x = c + ( p.x - def.page / 2 ) * k, y = c + ( p.y - def.page / 2 ) * k } end
		out[i] = line
	end
	return out
end

local function save_page() S.save_page( cur ) end

local function clear_page()
	if #cur.edit.strokes > 0 then BookUndo.remember( cur.edit ) end
	cur.edit.strokes = {}
	cur.edit.point_count = 0
	cur.edit.failed = false
	cur.edit.erase_index, cur.edit.erase_dirty = nil, nil
	is_drawing = false
	cur.erase_last_x, cur.erase_last_y = nil, nil
	result = nil
	if cur.edit.draft == "1" then save_seal( cur, cur.edit_face - cur.def.intro ) end
end

---- the wiki's seals learned, and the grimoire's pages ----

local function full_grimoire()
	return ModSettingGet( FULL_GRIMOIRE_SETTING ) == true
end

-- the grimoire's pages in the open book: all of them, or the learned ones - those its pages hold; then the Discoveries,
-- the resonances the witch has found (resonances.lua), a page each as the Test Book draws them
local wiki_list_cache, wiki_list_key, wiki_too_great
local function wiki_list( st )
	st = st or cur
	if st.def.test then return TestBook.pages() end
	local learned = full_grimoire() and "*" or GlobalsGetValue( LEARNED_VAR, "" ) .. "|" .. book_learned_before()
	local found = full_grimoire() and "*" or ( ModSettingGet( RESONANCE_FOUND_SETTING ) or "" )
	local key = st.key .. "|" .. learned .. "|" .. found
	if wiki_list_key ~= key then
		wiki_list_key = key
		wiki_list_cache, wiki_too_great = {}, 0
		for _, entry in ipairs( GRIMOIRE or {} ) do
			if learned == "*" or is_learned( entry.key ) then
				if book_holds( st.key, seal_book( entry ) ) then wiki_list_cache[#wiki_list_cache + 1] = entry
				else wiki_too_great = wiki_too_great + 1 end
			end
		end
		local have = resonance_found()
		for _, r in ipairs( RESONANCES ) do
			local entry = ( found == "*" or have[r.key] ) and TestBook.resonance_entry( r.key )
			if entry then wiki_list_cache[#wiki_list_cache + 1] = entry end
		end
	end
	return wiki_list_cache
end

local function wiki_color( entry )
	entry.color = entry.color or spell_display_element( parse_spell_data( entry.spell ) )
	return entry.color
end

-- the page 'key' of the book 'st's other part: the grimoire's, or the Test Book's own
local function wiki_lookup( st, key )
	if st.def.test then return TestBook.page( key ) end
	if key:sub( 1, 4 ) == "res:" then return TestBook.resonance_entry( key:sub( 5 ) ) end
	return GRIMOIRE_BY_KEY and GRIMOIRE_BY_KEY[key]
end

---- pages and spreads ----

-- A book shows two pages, a spread; the Palm Quire its leaf on the pad and, on the lid, the back of the leaf flipped
-- before it - or the lid itself (face 0). Faces: a page (> 0), the back of a leaf (< 0), the lid (0).
local function blank_page() return cur.def.intro + #cur.seals + 1 end
local function last_blank_page() return blank_page() + 1 end
local function editable_page( face )
	if face == blank_page() then return cur.blank end
	if face == last_blank_page() then return cur.blank_next end
	local seal = cur.seals[face - cur.def.intro]
	return seal and seal.draft == "1" and seal or nil
end
local function select_edit_page( face )
	local page = editable_page( face )
	if not page then return end
	if cur.edit ~= page then
		witch_notebook_finish_erase()
		cur.erase_last_x, cur.erase_last_y = nil, nil
	end
	if cur.edit ~= page then result = nil end
	cur.edit, cur.edit_face = page, face
end
local function spread_of( p ) return cur.def.round and p or math.ceil( p / 2 ) end
local function spread_faces( s )
	if cur.def.round then return s > 1 and -( s - 1 ) or 0, s end
	return 2 * s - 1, 2 * s
end
local function last_spread()
	if wiki then return math.max( 1, spread_of( #wiki_list() ) ) end
	return spread_of( last_blank_page() )
end
-- the two faces of the sheet turning between spreads f.from and f.to (several pages at once turn as one sheet)
local function sheet_faces( f )
	local lo, hi = math.min( f.from, f.to ), math.max( f.from, f.to )
	if cur.def.round then return { { face = lo, front = true }, { face = -( hi - 1 ), front = false } } end
	return { { face = 2 * lo, front = true }, { face = 2 * hi - 1, front = false } }
end

local function wiki_entry( p ) return wiki and p > 0 and wiki_list()[p] end

-- what paper a face is: a seal's, a page of text, a sheet pasted in, the back of a leaf
local function page_kind( face )
	if face < 0 then return "back" end
	local text = cur.def.round and "page" or "plain"
	-- A drawing guide behind a printed seal can look like another ring, especially on a reduced page.
	if wiki then return text end
	if cur.def.intro >= FRONT_PAGES then
		if face == 1 then return "endpaper" end
		if face == 2 then return "title" end
	end
	local seal = cur.seals[face - cur.def.intro]
	if seal and seal.sheet ~= "" then
		local entry = GRIMOIRE_BY_KEY and GRIMOIRE_BY_KEY[seal.sheet]
		return ( entry and sheet_entry_forbidden and sheet_entry_forbidden( entry ) ) and "dark" or "sheet"
	end
	return ( seal or face == blank_page() or face == last_blank_page() ) and "page" or text
end

---- the book's names, the active seal ----

-- A book item is named after its active seal
local function name_book_items( st )
	local seal = st.seals[st.active]
	local entry = st.active == 0 and wiki_lookup( st, st.active_wiki )
	local base = st.def.name
	local name = seal and ( base .. ": " .. seal.name ) or entry and ( base .. ": " .. entry.name ) or base
	local hint = book_open_hint()
	local description = seal and ( seal.quality .. ". LMB - cast, " .. hint .. " - open the book." )
		or entry and ( ( entry.test and "A test seal" or "A learned seal" ) .. ". LMB - cast, " .. hint .. " - open the book." )
		or ( st.def.about .. " " .. hint .. " - open it and draw a seal." )
	local wheel = book_wheel_key_hint()
	if wheel then
		local hint = st.def.test and "Hold " .. wheel .. " to choose a seal." or "Star a page, then hold " .. wheel .. " for favorites."
		description = description .. "\n" .. hint
	end
	for _, book in ipairs( EntityGetWithTag( BOOK_TAG ) or {} ) do
		if book_key_of( book ) == st.key then
			local item = EntityGetFirstComponentIncludingDisabled( book, "ItemComponent" )
			if item then
				ComponentSetValue2( item, "item_name", name )
				ComponentSetValue2( item, "ui_description", description )
			end
			for _, kind in ipairs( { "UIInfoComponent", "AbilityComponent" } ) do
				local comp = EntityGetFirstComponentIncludingDisabled( book, kind )
				if comp then ComponentSetValue2( comp, kind == "UIInfoComponent" and "name" or "ui_name", name ) end
			end
		end
	end
end

-- The book casts its active seal: its spell goes to the run's globals, where spellbook.lua reads it
local function set_active( st, i )
	st.active = st.seals[i] and st.seals[i].draft ~= "1" and i or 0
	GlobalsSetValue( book_var( st.key, "active" ), tostring( st.active ) )
	local seal = st.seals[st.active]
	GlobalsSetValue( book_var( st.key, "active_spell" ), seal and seal.spell or "" )
	-- the drawing too: the seal flares up in the air as it was drawn
	GlobalsSetValue( book_var( st.key, "active_strokes" ), seal and strokes_encode( strokes_thin( seal_page_units( st.def, seal ), 3 ) ) or "" )
	if seal then
		st.active_wiki = ""
		GlobalsSetValue( book_var( st.key, "active_wiki" ), "" )
	end
	name_book_items( st )
end

-- A page of the wiki's grimoire becomes the active seal, cast as a flawless drawing of it (a Test Book's page: as its
-- seal compiles)
local function set_active_wiki( st, key )
	local entry = wiki_lookup( st, key )
	if not entry then return end
	set_active( st, 0 )
	st.active_wiki = key
	GlobalsSetValue( book_var( st.key, "active_wiki" ), key )
	GlobalsSetValue( book_var( st.key, "active_spell" ), entry.test and entry.spell or seal_page_data( { named = key, precision = 1, stability = 1 } ) )
	GlobalsSetValue( book_var( st.key, "active_strokes" ), strokes_encode( strokes_thin( S.entry_strokes( entry ), 3 ) ) )
	name_book_items( st )
end

-- the inks of a drawing by their shares of its line: "blood:0.6" for the spell (ink.lua ink_mix_data)
local function ink_shares( list )
	local lengths, total = {}, 0
	for _, stroke in ipairs( list ) do
		local len = 0
		for k = 2, #stroke do len = len + math.sqrt( ( stroke[k].x - stroke[k - 1].x ) ^ 2 + ( stroke[k].y - stroke[k - 1].y ) ^ 2 ) end
		local key = stroke.ink or "ink"
		lengths[key] = ( lengths[key] or 0 ) + len
		total = total + len
	end
	local shares = {}
	for key, len in pairs( lengths ) do shares[key] = total > 0 and len / total or 0 end
	return shares
end

-- the spell data with the inks it is drawn with (cast.lua applies them)
local function with_inks( data, mix )
	if not mix or mix == "" then return data end
	return ( data:gsub( "^([^&]*)", "%1;ink=" .. mix, 1 ) )
end

-- The draft 'page', the book 'st''s page 'i', read as 'spell': the seal on the page
local function add_seal( st, i, page, spell )
	local kept = strokes_thin( page.strokes )
	st.seals[i] = { spell = with_inks( spell.data or seal_page_data( spell ), ink_mix_data( ink_shares( page.strokes ) ) ),
		name = spell.summary, quality = spell.quality, color = spell_display_element( spell ), strokes = kept, inks = strokes_encode_inks( kept ), sheet = "",
		tier = "", fresh = "", draft = "", starred = page.starred }
	save_seal( st, i )
	-- all the pages: a seal awakening on an earlier page (one edited again) keeps the pages after it
	GlobalsSetValue( book_var( st.key, "seals" ), tostring( #st.seals ) )
	if spell.named then learn( spell.named ) end
end

-- The first mark on either blank page turns the pair into drafts; another pair is already ready after it.
local function promote_blank()
	if ( cur.edit ~= cur.blank and cur.edit ~= cur.blank_next ) or cur.edit.point_count == 0 then return end
	local i = #cur.seals + 1
	for j, page in ipairs( { cur.blank, cur.blank_next } ) do
		page.draft, page.sheet = "1", ""
		cur.seals[i + j - 1] = page
		save_seal( cur, i + j - 1 )
	end
	GlobalsSetValue( book_var( cur.key, "seals" ), tostring( i + 1 ) )
	cur.blank = { strokes = {}, point_count = 0, failed = false }
	cur.blank_next = { strokes = {}, point_count = 0, failed = false }
	save_page()
end

---- sheets found in the world ----

-- the tier of a wiki's seal, from the sheets' ranking (sheets.lua)
local function entry_tier( key )
	for _, row in ipairs( SHEET_LIST or {} ) do
		if row.key == key then return row.tier end
	end
end

-- A sheet picked up in the world (sheets.lua) is pasted into the book 'st' after its last seal; it opens on it next time
local function paste_sheet( st, entry, ink )
	local i = #st.seals + 1
	local forbidden = sheet_entry_forbidden and sheet_entry_forbidden( entry )
	local tier = entry_tier( entry.key )
	ink = INK_BY_KEY[ink] and ink or "ink"
	local data = with_inks( seal_page_data( { named = entry.key, precision = 1, stability = 1 } ), ink ~= "ink" and ( ink .. ":1" ) or "" )
	local quality = ( forbidden and "Forbidden sheet" or "Ready sheet" ) .. ( tier and ( ", tier " .. sheet_tier_name( tier ) ) or "" )
	st.seals[i] = { spell = data, name = entry.name, quality = quality, color = wiki_color( entry ), inks = ink == "ink" and "" or ink,
		sheet = entry.key, tier = tostring( tier or "" ), fresh = "1" }
	S.load_seal_strokes( st.seals[i] )
	S.relocate_edit( st )
	save_seal( st, i )
	GlobalsSetValue( book_var( st.key, "seals" ), tostring( i ) )
	-- the book opens on the new page
	local p = st.def.intro + i
	st.own_spread = st.def.round and p or math.ceil( p / 2 )
	if not ( is_open and cur == st and wiki ) then st.spread = st.own_spread end
	GlobalsSetValue( book_var( st.key, "spread" ), tostring( st.own_spread ) )
end

-- The book a sheet goes into: the book opened last if it holds the seal, else the first of the witch's books that does
local function sheet_book( entry )
	local need = seal_book( entry )
	local last = GlobalsGetValue( BOOK_OPEN_VAR, "book" )
	if BOOKS[last] and not BOOKS[last].test and book_owned( last ) and book_holds( last, need ) then return last end
	for _, key in ipairs( { "book", "tome", "quire" } ) do
		if book_owned( key ) and book_holds( key, need ) then return key end
	end
end

-- Sheets picked up are pasted in the next frame; a seal too great for the witch's books waits for a book that holds it
local function paste_pending_sheets()
	local pending = GlobalsGetValue( SHEET_PENDING_VAR, "" )
	if pending == "" then return end
	GlobalsSetValue( SHEET_PENDING_VAR, "" )
	for key, ink in pending:gmatch( "([%w_]+):([%w_]*);" ) do
		local entry = GRIMOIRE_BY_KEY and GRIMOIRE_BY_KEY[key]
		if entry then
			learn( key )
			local target = sheet_book( entry )
			if target then
				paste_sheet( load_book( target ), entry, ink )
				GamePrintImportant( "Seal Sheet: " .. entry.name, "Pasted into the " .. BOOKS[target].name .. " - " .. book_open_key_hint() .. " to open it" )
			else
				GlobalsSetValue( SHEETS_WAITING_VAR, GlobalsGetValue( SHEETS_WAITING_VAR, "" ) .. key .. ":" .. ink .. ";" )
				GamePrintImportant( "Seal Sheet: " .. entry.name, "Too great for your books - it waits for " .. book_named( seal_book( entry ) ) )
			end
		end
	end
	wiki_list_key = nil
end

local function tear_out( i )
	table.remove( cur.seals, i )
	for j = i, #cur.seals + 1 do save_seal( cur, j ) end -- the pages after it move up, the last one is cleared
	GlobalsSetValue( book_var( cur.key, "seals" ), tostring( #cur.seals ) )
	if cur.active == i then set_active( cur, 0 ) elseif cur.active > i then set_active( cur, cur.active - 1 ) end
	S.relocate_edit( cur )
	cur.spread = math.min( cur.spread, last_spread() )
end

-- A drawn seal goes back to a draft: its lines stay on the page to be erased or added to, and it awakens again when the
-- ring is closed (or with "Try seal" if it still is). Until then the book doesn't cast it.
local function edit_seal( i )
	local seal = cur.seals[i]
	if not seal or seal.sheet ~= "" then return end
	seal.draft, seal.fresh, seal.parts, seal.parts_of = "1", "", nil, nil -- put back as it was, it is read again (BookReading.parts)
	select_edit_page( cur.def.intro + i ) -- a draft now: the page drawn on
	seal.point_count = 0
	for _, stroke in ipairs( seal.strokes ) do seal.point_count = seal.point_count + #stroke end
	seal.failed = seal_ring_closed( seal.strokes )
	if cur.active == i then set_active( cur, 0 ) end
	save_seal( cur, i )
end

-- A drawn seal opened by a tool (open_seal) and left as it was - nothing marked, drawn or erased - awakens again as it
-- was when the witch leaves it (another seal opened, the book put away): the book casts it as before
local function put_back_opened()
	local opened = cur.opened
	cur.opened = nil
	if not opened or opened.seal.draft ~= "1" or BookReading.look( opened.seal ) ~= opened.look then return end
	local i -- pages torn out before it moved it up
	for j, seal in ipairs( cur.seals ) do
		if seal == opened.seal then i = j end
	end
	if not i then return end
	opened.seal.draft = ""
	save_seal( cur, i )
	if opened.active and cur.active == 0 and cur.active_wiki == "" then set_active( cur, i ) end
	if cur.edit == opened.seal then select_edit_page( blank_page() ) end
end

-- A drawn seal pressed on with "Mark" or the eraser, or a line drawn on it with the pen: it goes back to a draft as with
-- [edit], to mark its lines ('marking': book_marks.lua) or draw and erase on it, and awakens again when its ring is
-- closed; a pasted sheet is the grimoire's drawing, nothing to change
local function open_seal( i, marking )
	local seal = cur.seals[i]
	if seal.sheet ~= "" then
		note = { text = "A pasted sheet is read as its page - nothing to change on it.", frames = NOTE_FRAMES }
		return
	end
	put_back_opened()
	local active = cur.active == i
	edit_seal( i )
	cur.opened = { seal = seal, active = active, look = BookReading.look( seal ) }
	note = { text = marking and ( "Marking " .. seal.name .. ": circle the lines the book misread." )
		or ( "Editing " .. seal.name .. ": it awakens again when its ring is closed." ), frames = NOTE_FRAMES }
end

-- A choice in the open book has the same priority over pending readings as one made on the wheel.
local function choose_page( st, id )
	if type( id ) == "number" then set_active( st, id ) else set_active_wiki( st, id ) end
	BookReading.keep_selection( st )
end

-- A click on a drawn seal's page makes it the active one, and a line drawn on from there opens it (cur.line_on:
-- witch_notebook_line_on_seal); with "Mark" or the eraser chosen it is opened, the lasso or erasing begun with the same
-- click
local function choose_seal( i )
	-- A press on a pasted sheet belongs to it until release, even if dragged onto a draft.
	local sheet = cur.seals[i].sheet ~= ""
	if sheet then wait_release = true end
	if cur.marker_selected then open_seal( i, true )
	elseif cur.eraser_selected then open_seal( i )
	else
		choose_page( cur, i )
		if not sheet then cur.line_on = { i = i, x = press_at[1], y = press_at[2] } end
	end
end

---- turning the pages ----

local function turning() return #flips > 0 or queued ~= 0 end

-- while pages turn, the pages on view are those from the lowest spread in the air to the highest
local function spreads_in_air()
	local lo, hi = cur.spread, cur.spread
	for _, f in ipairs( flips ) do lo, hi = math.min( lo, f.from, f.to ), math.max( hi, f.from, f.to ) end
	return lo, hi
end

-- Pages turned faster than a sheet turns over: the sheets turn together, each one lifting a little after the last. A
-- turn back while the last sheet is still in the air sends that sheet back.
local function turn_pages( by )
	if drag then return end -- a page held by its corner
	local to = math.max( 1, math.min( last_spread(), cur.spread + queued + by ) )
	if to == cur.spread + queued then return end
	if is_drawing and cur.edit.draft == "1" then save_seal( cur, cur.edit_face - cur.def.intro ) end
	if InputIsMouseButtonDown( MOUSE_LEFT ) or InputIsMouseButtonDown( MOUSE_RIGHT ) then wait_release = true end
	queued = to - cur.spread
	is_drawing, BookCompass.gesture, BookLine.gesture = false, nil, nil -- a line being drawn just ends
	tear = nil
end

-- the sheet in the air that lands on the spread on view coming from the side of 'd' (it turns back if the pages turn
-- that way)
local function sheet_landing( d )
	for _, f in ipairs( flips ) do
		local origin, dest = f.back and f.to or f.from, f.back and f.from or f.to
		if dest == cur.spread and ( origin - dest ) * d > 0 then return f end
	end
end

local function update_flips()
	local frames = cur.def.flip_frames
	for k = #flips, 1, -1 do
		local f = flips[k]
		if not f.held then
			if f.lift then f.lift = f.lift * 0.82 end -- let go, the paper straightens
			f.frame = f.frame + ( f.back and -1 or 1 )
			if f.frame >= frames or f.frame <= 0 then table.remove( flips, k ) end
		end
	end
	flip_wait = flip_wait - 1
	while queued ~= 0 do
		local d = queued > 0 and 1 or -1
		local f = sheet_landing( d )
		local origin = f and ( f.back and f.to or f.from )
		local target = cur.spread + queued
		if f and ( target - origin ) * d < 0 then
			-- a sheet carrying several pages, and the pages wanted lie among them: it lands there instead (sending it
			-- back would overshoot, and the rest would send it on again, forever)
			if f.back then f.from = target else f.to = target end
			cur.spread, queued = target, 0
		elseif f then
			f.back = not f.back
			cur.spread = f.back and f.from or f.to
			queued = queued - ( cur.spread - ( f.back and f.to or f.from ) )
		else
			if flip_wait > 0 or #flips >= FLIP_SHEETS then break end
			-- a long way: the sheets left to lift share it, several pages each
			local n = math.max( 1, math.floor( math.abs( queued ) / ( FLIP_SHEETS - #flips ) ) )
			local to = math.max( 1, math.min( last_spread(), cur.spread + d * n ) )
			if to == cur.spread then queued = 0 break end
			flips[#flips + 1] = { from = cur.spread, to = to, frame = 0 }
			queued = queued - ( to - cur.spread )
			cur.spread = to
			flip_wait = FLIP_GAP
		end
	end
	-- a seal just recognized awakens while its page lies still
	if awakening and ( turning() or not awaken_step( awakening.state ) ) then awakening = nil end
end

-- A page's corner held with the mouse: the sheet's free edge follows the mouse. Let go, a click turns the page, a
-- flick sends it the way it was flung, else it falls the way it leans.
local function grab_corner( d, mx, my )
	local f = { from = cur.spread, to = cur.spread + d, frame = 0, held = true }
	flips[#flips + 1] = f
	cur.spread = f.to
	drag = { f = f, x0 = mx, y0 = my, frames = 0, moved = 0, speed = 0 }
	is_drawing = false
	tear = nil
end

local function update_drag( mx, my )
	local f = drag.f
	local frames = cur.def.flip_frames
	local t = f.frame / frames
	local along, across = mx - drag.x0, my - drag.y0
	if view.vertical then along, across = across, along end
	if InputIsMouseButtonDown( MOUSE_LEFT ) then
		local now = T.turn_at( view, ( view.vertical and my or mx ) - view.hinge, f.to > f.from )
		drag.frames = drag.frames + 1
		drag.moved = math.max( drag.moved, math.abs( along ) )
		drag.speed = drag.speed * 0.5 + ( now - t ) * 0.5
		f.frame = now * frames
		f.lift = math.max( -40, math.min( 30, across ) ) -- the corner up or down (the quire's: aside) with the mouse
		return
	end
	local click = drag.moved < 3 and drag.frames < 15
	local on = click or drag.speed > 0.015 or ( drag.speed > -0.015 and t >= 0.5 )
	f.held = nil
	if not on then
		f.back = true
		cur.spread = f.from
	end
	drag = nil
end

---- opening and closing ----

-- The drawn seals or the wiki's grimoire: each part keeps its own open spread
local function toggle_wiki()
	if cur.def.test then return end -- the Test Book has its own pages only
	if wiki then cur.wiki_spread = cur.spread else cur.own_spread = cur.spread end
	wiki = not wiki and GRIMOIRE ~= nil
	cur.spread = wiki and cur.wiki_spread or cur.own_spread
	cur.spread = math.max( 1, math.min( cur.spread, last_spread() ) )
	flips, queued, drag, tear, hover_entry = {}, 0, nil, nil, nil
	is_drawing, BookCompass.gesture, BookLine.gesture = false, nil, nil
	K.lasso, K.menu = nil, nil
end

-- The open book is put away (closed, or another one opened): the pages still turning lie where they were turned to,
-- the drawing stays on its page
local function put_away()
	witch_notebook_finish_erase()
	press_at, cur.line_on = nil, nil
	if wiki and not cur.def.test then toggle_wiki() end
	cur.spread = cur.spread + queued
	flips, queued, drag = {}, 0, nil
	is_drawing, BookCompass.gesture, BookLine.gesture = false, nil, nil -- a line being drawn just ends; it doesn't awaken the seal
	cur.erase_last_x, cur.erase_last_y = nil, nil
	K.lasso, K.menu = nil, nil
	put_back_opened()
	save_page()
	for i, seal in ipairs( cur.seals ) do if seal.draft == "1" then save_seal( cur, i ) end end
	GlobalsSetValue( book_var( cur.key, "spread" ), tostring( cur.spread ) )
	result, awakening, note, tear = nil, nil, nil, nil
end

-- On first open, turn through the introduction to the newest sheet or the blank page.
local function open_book( key )
	cur = load_book( key )
	BookReading.resume( cur ) -- a page left being read when the game was saved
	GlobalsSetValue( BOOK_OPEN_VAR, key )
	wiki = cur.def.test == true
	cur.spread = math.max( 1, math.min( cur.spread, last_spread() ) )
	if GlobalsGetValue( book_var( key, "opened" ), "" ) == "" then
		GlobalsSetValue( book_var( key, "opened" ), "1" )
		local latest = cur.seals[#cur.seals]
		local target = latest and latest.fresh == "1" and spread_of( blank_page() - 1 ) or spread_of( blank_page() )
		cur.spread = 1
		turn_pages( target - 1 )
		flip_wait = FIRST_OPEN_WAIT
	end
end

local function open_notebook( key, player )
	if GameIsInventoryOpen() or not set_controls_enabled( player, false ) then return end
	is_open = true
	opening_age = 0
	selected_ink = GlobalsGetValue( INK_VAR, "ink" )
	if not INK_BY_KEY[selected_ink] then selected_ink = "ink" end
	open_book( key )
	cur.eraser_selected = false
	cur.erase_last_x, cur.erase_last_y = nil, nil
	wait_release = InputIsMouseButtonDown( MOUSE_LEFT ) or InputIsMouseButtonDown( MOUSE_RIGHT )
end

-- A click that closes either interface must not fire the held item when control returns to the game.
local function release_controls( player )
	wait_release = player == frozen_player and ( InputIsMouseButtonDown( MOUSE_LEFT ) or InputIsMouseButtonDown( MOUSE_RIGHT ) )
	if frozen_player and not wait_release then
		if player == frozen_player or EntityGetIsAlive( frozen_player ) then set_controls_enabled( frozen_player, true ) end
		frozen_player = nil
	end
end

local function close_notebook( player )
	is_open = false
	M.stop() -- closed, the calibration is given up
	if cur then put_away() end
	notebook_box = nil
	release_controls( player )
end

---- drawing seals ----

-- The drawing on the page drawn on is read, in the background (book_reading.lua) - the page open to drawing, erasing and
-- turning meanwhile: its seal awakens, or the book tells what is wrong (BookReading.on_read, below)
local function finish_sigil()
	local minx, miny, maxx, maxy = math.huge, math.huge, -math.huge, -math.huge
	for _, stroke in ipairs( cur.edit.strokes ) do
		for _, p in ipairs( stroke ) do
			minx = math.min( minx, p.x ); maxx = math.max( maxx, p.x )
			miny = math.min( miny, p.y ); maxy = math.max( maxy, p.y )
		end
	end
	if cur.edit.point_count < 10 or math.max( maxx - minx, maxy - miny ) < MIN_SIZE then
		cur.edit.failed = true
		result = { text = "The seal is too small - edit the drawing", frames = RESULT_FRAMES }
		return
	end
	result = nil
	BookReading.read( cur, cur.edit )
end

-- A reading done, of the book 'st''s draft 'page' (it may lie in a book put away or another one open): the seal stays on
-- its page and awakens, the pen goes on to the blank page after it; or the book tells what it fails on. The pages turned
-- away from it meanwhile, or another drawn on, the book tells it under it.
BookReading.on_read = function( job, out )
	local st, page, spell = job.st, job.page, out.spell
	local face = st.def.intro + job.index
	local back, front = spread_faces( cur.spread )
	local away = st == cur and is_open and ( wiki or turning() or ( face ~= back and face ~= front ) )
	if not spell then
		page.failed = true
		if st == cur and cur.edit == page and not away then result = { text = out.err, frames = RESULT_FRAMES }
		elseif st == cur and is_open then
			note = { text = "A seal drawn before does not awaken: " .. out.err:gsub( "^%u", string.lower ) .. ".", frames = NOTE_FRAMES }
		end
		return
	end
	local cast_before, wiki_before = st.seals[st.active], st.active_wiki
	add_seal( st, job.index, page, spell )
	if page.keep_selection ~= "1" then set_active( st, job.index ) end
	-- what its parts were read as, to show them under the mouse (draw_parts); a wiki's seal as its pages are told
	local seal = st.seals[job.index]
	-- Undo takes back the change it awoke from: the page's changes go on with the seal (and the compass set on it), and
	-- what the book cast before is kept to cast again (witch_notebook_undo)
	seal.undo, seal.compass = page.undo, page.compass
	st.awoke = { seal = seal, at = BookUndo.now(), active = cast_before, wiki = wiki_before }
	if out.tree then seal.parts, seal.parts_of, seal.parts_data = out.parts, seal.strokes, seal.spell:match( "^[^&]*" ) or "" end
	if st == cur and is_open then awakening = { page = face, state = out.state } end
	if away then note = { text = seal.name .. " awakens on its page.", frames = NOTE_FRAMES } end
	-- a resonance drawn for the first time (resonances.lua): the witch has found something new
	local resonance = spell.resonance and not spell.named and RESONANCE_BY_KEY[spell.resonance]
	if resonance and resonance_discover( resonance.key ) then
		GamePrintImportant( "A resonance: " .. resonance_title( resonance, spell.element ), ( resonance.text:gsub( "^%l", string.upper ) ) )
	end
	if st == cur and cur.edit == page then select_edit_page( blank_page() )
	elseif st.edit == page then st.edit, st.edit_face = st.blank, st.def.intro + #st.seals + 1 end
	S.save_page( st )
end

-- Limit the segment itself before filling in its points. A fast drag or a ruler stroke can
-- cross the entire page in a single frame, even with just one drop left.
local function add_point( stroke, x, y, final, available )
	local last = stroke[#stroke]
	local d = 0
	if last then
		-- fill gaps so fast mouse movement still draws a continuous line; the line's very end counts even when it is
		-- less than a unit away (a small tick would come out shorter than drawn)
		d = math.sqrt( ( x - last.x ) ^ 2 + ( y - last.y ) ^ 2 )
		if d < ( final and 0.3 or 1 ) then return 0 end
		local limit = math.min( available, MAX_POINTS - cur.edit.point_count )
		if d > limit then
			local t = limit / d
			x, y, d = last.x + ( x - last.x ) * t, last.y + ( y - last.y ) * t, limit
		end
		local steps = math.max( 1, math.floor( d ) )
		for i = 1, steps - 1 do
			local t = i / steps
			stroke[#stroke + 1] = { x = last.x + ( x - last.x ) * t, y = last.y + ( y - last.y ) * t }
		end
		cur.edit.point_count = cur.edit.point_count + steps - 1
	end
	cur.edit.erase_index = nil
	stroke[#stroke + 1] = { x = x, y = y }
	cur.edit.point_count = cur.edit.point_count + 1
	promote_blank()
	return d
end

-- The line drawn goes on to x, y - one begun if none is (the page as it was is kept for Undo); the ink it takes is spent
local function pen_to( x, y, player, final )
	if cur.edit.point_count >= MAX_POINTS then
		result = { text = "Page full - erase some lines to draw more", frames = RESULT_FRAMES }
		return
	end
	if not is_drawing then
		result = nil
		BookUndo.remember( cur.edit )
		cur.edit.strokes[#cur.edit.strokes + 1] = { ink = selected_ink }
		is_drawing = true
	end
	local stroke = cur.edit.strokes[#cur.edit.strokes]
	local key = stroke.ink
	local have, debt = amounts[key] or 0, ink_debt[key] or 0
	if have <= debt then return end
	debt = debt + add_point( stroke, x, y, final, ( have - debt ) / INK_PER_UNIT ) * INK_PER_UNIT
	local due = math.floor( debt + 1e-9 )
	if due > 0 then
		local spent = ink_spend( player, due, key )
		amounts[key] = spent < due and 0 or have - spent
		if amounts[key] <= 0 and InputIsMouseButtonDown( MOUSE_LEFT ) then wait_release = true end
	end
	ink_debt[key] = math.max( 0, debt - due )
end

local function end_stroke()
	is_drawing = false
	-- A closed ring is checked after every completed stroke, including corrections to a failed seal.
	if seal_ring_closed( cur.edit.strokes ) then finish_sigil() end
	if cur.edit.draft == "1" then save_seal( cur, cur.edit_face - cur.def.intro ) end
end

-- Finish an eraser gesture once: split lines at removed points, then check and save the edited page.
function witch_notebook_finish_erase()
	local page = cur and cur.edit
	if not page or not page.erase_dirty then return end
	local kept, touched = {}, {}
	for _, stroke in ipairs( page.strokes ) do
		local piece = { ink = stroke.ink, mark = stroke.mark }
		for _, p in ipairs( stroke ) do
			if p.erased then
				if stroke.mark then touched[stroke.mark] = true end
				if #piece > 0 then kept[#kept + 1] = piece; piece = { ink = stroke.ink, mark = stroke.mark } end
			else
				piece[#piece + 1] = p
			end
		end
		if #piece > 0 then kept[#kept + 1] = piece end
	end
	page.strokes, page.erase_dirty = kept, nil
	page.erase_index = nil
	-- marked lines erased till they no longer look like what they were marked as: the book reads them itself
	for mark in pairs( touched ) do
		local lines = {}
		for _, stroke in ipairs( kept ) do
			if stroke.mark == mark then lines[#lines + 1] = stroke end
		end
		if #lines > 0 and not K.holds( kept, lines, mark ) then
			for _, stroke in ipairs( lines ) do stroke.mark = nil end
			note = { text = "Unmarked: what is left no longer looks like " .. K.name( mark ) .. " - the book reads it itself.",
				frames = NOTE_FRAMES }
		end
	end
	-- the drawing changed: with its ring closed it is read again, as after a line drawn
	if seal_ring_closed( kept ) then finish_sigil() else page.failed = false end
	if page.draft == "1" then save_seal( cur, cur.edit_face - cur.def.intro ) end
end

-- Index editable points in page-sized cells. An eraser move only tests cells crossed by its circular tip.
local function erase_index( page )
	if page.erase_index then return page.erase_index end
	local cells = {}
	for _, stroke in ipairs( page.strokes ) do
		for _, p in ipairs( stroke ) do
			local ix, iy = math.floor( p.x / ( 2 * ERASER_RADIUS ) ), math.floor( p.y / ( 2 * ERASER_RADIUS ) )
			cells[ix] = cells[ix] or {}
			cells[ix][iy] = cells[ix][iy] or {}
			local bucket = cells[ix][iy]
			bucket[#bucket + 1] = p
		end
	end
	page.erase_index = cells
	return cells
end

-- Mark points under the swept circular tip; the split and save happen when the gesture ends.
function witch_notebook_erase_at( x, y, from_x, from_y )
	from_x, from_y = from_x or x, from_y or y
	if from_x == x and from_y == y and cur.erase_last_x then return end
	local dx, dy = x - from_x, y - from_y
	local length2 = dx * dx + dy * dy
	local cells = erase_index( cur.edit )
	local cell_size = 2 * ERASER_RADIUS
	local min_x = math.floor( ( math.min( x, from_x ) - ERASER_RADIUS ) / cell_size )
	local max_x = math.floor( ( math.max( x, from_x ) + ERASER_RADIUS ) / cell_size )
	local min_y = math.floor( ( math.min( y, from_y ) - ERASER_RADIUS ) / cell_size )
	local max_y = math.floor( ( math.max( y, from_y ) + ERASER_RADIUS ) / cell_size )
	for ix = min_x, max_x do
		local column = cells[ix]
		if column then
			for iy = min_y, max_y do
				local bucket = column[iy]
				if bucket then
					for _, p in ipairs( bucket ) do
						if not p.erased then
							local t = length2 > 0 and math.max( 0, math.min( 1, ( ( p.x - from_x ) * dx + ( p.y - from_y ) * dy ) / length2 ) ) or 0
							local ex, ey = from_x + t * dx, from_y + t * dy
							if ( p.x - ex ) ^ 2 + ( p.y - ey ) ^ 2 <= ERASER_RADIUS ^ 2 then
								if not cur.edit.erase_dirty then BookUndo.remember( cur.edit ) end -- as it was before this erasing
								p.erased = true
								cur.edit.point_count = cur.edit.point_count - 1
								cur.edit.erase_dirty = true
								result = nil
							end
						end
					end
				end
			end
		end
	end
end

---- marking what lines are (book_marks.lua) ----

-- The lines circled in 'menu' are 'item' (a reading picked; nil: what the book reads them as); a seal whose ring is
-- closed is read again at once. The pen is taken up again after it only if the setting says so
-- (witch_notebook.mark_selects_ink); otherwise Mark stays chosen for more naming.
local function mark_lines( item, menu )
	cur.eraser_selected = false
	if ModSettingGet( MARK_SELECTS_INK_SETTING ) == true then cur.marker_selected = false end
	if menu.page ~= cur.edit then return end
	BookUndo.remember( cur.edit )
	local mark = item and { kind = item.kind, key = item.key } or nil
	for _, stroke in ipairs( menu.strokes ) do stroke.mark = mark end
	if cur.edit.draft == "1" then save_seal( cur, cur.edit_face - cur.def.intro ) else save_page() end
	if seal_ring_closed( cur.edit.strokes ) then
		finish_sigil()
	else
		note = { text = item and ( "Marked: " .. K.name( item ) .. ". The book will read these lines so." )
			or "Unmarked: the book reads these lines itself.", frames = NOTE_FRAMES }
	end
end
K.on_pick = mark_lines
K.tell = function( text ) result = text and { text = text, frames = RESULT_FRAMES } or nil end

---- taking back (book_undo.lua) ----

-- The page Undo takes back on: of the pages on view, the one changed last - a draft, or the seal that awoke last, the
-- change it awoke from taken back with it. Nil: nothing to take back.
local function undo_page()
	local back, front = spread_faces( cur.spread )
	local page, face, at = nil, nil, 0
	for _, f in ipairs( { back, front } ) do
		local p = f > 0 and editable_page( f )
		if p and BookUndo.last( p ) > at then page, face, at = p, f, BookUndo.last( p ) end
	end
	local awoke = cur.awoke
	if awoke and awoke.at > at and BookUndo.last( awoke.seal ) > 0 then
		for i, seal in ipairs( cur.seals ) do
			local f = cur.def.intro + i
			if seal == awoke.seal and seal.draft ~= "1" and ( f == back or f == front ) then page, face = seal, f end
		end
	end
	return page, face
end

-- Undo (the button under Mark, Ctrl+Z): the page changed last goes back to how it was before that change - a seal that
-- awoke from it is a draft again, and the book casts what it cast before. A drawing whose ring is still closed is read
-- again, as after any change. notebook_update reaches this by its global name.
function witch_notebook_undo()
	if wiki or turning() or K.menu or K.lasso then return end
	-- A preview hasn't changed the page yet. Cancel it without spending ink or popping the previous stroke.
	if BookLine.gesture or ( BookCompass.gesture and BookCompass.gesture.kind ~= "line" ) then
		BookLine.gesture, BookCompass.gesture, wait_release = nil, nil, true
		return
	end
	if cur.edit.erase_dirty or is_drawing then
		is_drawing, wait_release = false, true
		cur.erase_last_x, cur.erase_last_y, BookCompass.gesture = nil, nil, nil
	end
	witch_notebook_finish_erase()
	local page, face = undo_page()
	if not page then return end
	local i = face - cur.def.intro
	if page.draft ~= "1" then
		local awoke = cur.awoke
		cur.awoke = nil
		page.draft, page.fresh, page.parts, page.parts_of = "1", "", nil, nil
		if awakening and awakening.page == face then awakening = nil end
		if cur.active == i then
			local before = 0
			for j, seal in ipairs( cur.seals ) do
				if seal == awoke.active and seal.draft ~= "1" then before = j end
			end
			set_active( cur, before )
			if before == 0 and awoke.wiki ~= "" and wiki_lookup( cur, awoke.wiki ) then set_active_wiki( cur, awoke.wiki ) end
		end
	end
	select_edit_page( face )
	page.strokes = BookUndo.take( page )
	page.point_count = 0
	for _, stroke in ipairs( page.strokes ) do page.point_count = page.point_count + #stroke end
	page.erase_index, page.erase_dirty, page.marked = nil, nil, nil
	result = nil
	if seal_ring_closed( page.strokes ) then finish_sigil() else page.failed = false end
	if page.draft == "1" then save_seal( cur, i ) else save_page() end
end

---- where the open book lies ----

-- The Spellbook's narrower grimoire needs a second row of tabs and an extra line of description.
local function room_below( def )
	return wiki and def.key == "book" and 94 or 72
end

local function book_ui_scale( def, sw, sh )
	local requested = D.requested_scale()
	-- Leave room for the ink controls beside the cover and the navigation above and below it.
	local width, height
	if def.round then
		width = 432 -- the quire's side column and its ink tools
		height = 2 * ( def.page + def.gap + BOOK_LOOKS.quire.top ) + 4
	else
		local side = def.test and 120 or 42 -- the Test Book has a column of notes on each side
		width = 2 * ( def.page + def.gap + def.margin + side )
		height = def.page + 2 * def.margin + ( def.test and 130 or 14 + room_below( def ) )
	end
	return math.min( requested, sw / width, sh / height )
end

-- A book lies open as a spread: two pages side by side, the spine between; the words over it and under it. It sits a
-- little higher when the screen is short for the words under a big book.
local function layout_spread( def, sw, sh )
	local size, m, spine = def.page, def.margin, 2 * def.gap
	local left_x = math.floor( ( sw - 2 * size - spine ) / 2 )
	local page_y = math.floor( math.max( m + 14, math.min( ( sh - size ) / 2, sh - size - m - room_below( def ) ) ) )
	local width = 2 * size + spine
	return {
		def = def, size = size, vertical = false, gap = def.gap, strips = def.strips, strip = size / def.strips,
		hinge = left_x + size + def.gap, across0 = page_y,
		back = { x = left_x, y = page_y }, front = { x = left_x + size + spine, y = page_y },
		cover = { x = left_x - m, y = page_y - m },
		head = { x = left_x, y = page_y - m - 12, w = width },
		foot = { x = left_x, y = page_y + size + m + 13, w = width, row = true },
		panel = { x = left_x - m - 6 - BOOK_BOTTLE_W, y = page_y + 8 },
		right = left_x + width + m,
	}
end

-- The Palm Quire lies open as the manga draws it: the lid above, the pad of leaves below, the hinge between; the words
-- in a column on its right
local function layout_quire( def, sw, sh )
	local size = def.page
	local case = quire_case_geometry( def )
	local column = math.min( 230, math.floor( sw / 2 ) - 40 )
	local x = math.floor( ( sw - size - column - 24 ) / 2 )
	local lid_y = math.floor( ( sh - 2 * size - 2 * def.gap ) / 2 )
	local pad_y = lid_y + size + 2 * def.gap
	local cx = x + size + BOOK_LOOKS.quire.side + 12
	return {
		def = def, size = size, vertical = true, gap = def.gap, strips = def.strips, strip = size / def.strips,
		hinge = pad_y - def.gap, across0 = x,
		back = { x = x, y = lid_y }, front = { x = x, y = pad_y },
		cover = { x = x - BOOK_LOOKS.quire.side, y = lid_y - BOOK_LOOKS.quire.top, h = case.h },
		head = { x = cx, y = lid_y - 6, w = column },
		labels = { x = cx, y = pad_y + 4, w = column },
		foot = { x = cx, y = pad_y + 53, w = column, grouped = true },
		panel = { x = x - BOOK_LOOKS.quire.side - 6 - BOOK_BOTTLE_W, y = lid_y + 8 },
		right = cx + column,
	}
end

local function over_page( pos, mx, my )
	local size = view.size
	if view.def.round then
		return ( mx - pos.x - size / 2 ) ^ 2 + ( my - pos.y - size / 2 ) ^ 2 <= ( size / 2 ) ^ 2
	end
	return mx >= pos.x and my >= pos.y and mx <= pos.x + size and my <= pos.y + size
end

-- a point of the page where the pen draws: not over its edge
local function drawable( x, y )
	local size = view.size
	if view.def.round then return ( x - size / 2 ) ^ 2 + ( y - size / 2 ) ^ 2 <= ( size / 2 - 5 ) ^ 2 end
	return x >= 6 and y >= 6 and x <= size - 6 and y <= size - 6
end

-- A drawn seal's page pressed on with the pen (choose_seal) or RMB, and the mouse moved on with the button held: a line
-- drawn or erased on it - the seal opens as with [edit], the line begun where it was pressed (cur.line_on: { i, x, y,
-- erase }; notebook_update reaches this by its global name)
function witch_notebook_line_on_seal( mx, my )
	local back, front = spread_faces( cur.spread )
	if InputIsMouseButtonJustDown( MOUSE_RIGHT ) and not wait_release and not wiki and not turning() and not K.menu then
		for _, face in ipairs( { back, front } ) do
			local seal = face > cur.def.intro and cur.seals[face - cur.def.intro]
			if seal and seal.draft ~= "1" and over_page( face == back and view.back or view.front, mx, my ) then
				if seal.sheet ~= "" then wait_release = true return end
				cur.line_on = { i = face - cur.def.intro, x = mx, y = my, erase = true }
			end
		end
	end
	local on = cur.line_on
	if not on then return end
	local held = on.erase and InputIsMouseButtonDown( MOUSE_RIGHT )
		or not on.erase and InputIsMouseButtonDown( MOUSE_LEFT ) and not cur.eraser_selected and not cur.marker_selected
	if not held or wiki or turning() then
		cur.line_on = nil
		return
	end
	if ( mx - on.x ) ^ 2 + ( my - on.y ) ^ 2 < 3 ^ 2 then return end -- a click: the pen's only chose the seal
	cur.line_on = nil
	local seal, face = cur.seals[on.i], cur.def.intro + on.i
	local pos = face == back and view.back or face == front and view.front
	if not seal or seal.draft == "1" or seal.sheet ~= "" or not pos then return end
	open_seal( on.i )
	select_edit_page( face )
	local x, y = on.x - pos.x, on.y - pos.y
	if on.erase then
		cur.erase_last_x, cur.erase_last_y = x, y -- the eraser sweeps on from there
	elseif book_compass_held() then
		BookCompass.press( cur.edit, x, y ) -- the compass from there (witch_notebook_pen)
	elseif book_line_held() then
		BookLine.press( cur.edit, x, y ) -- the straight line from there (witch_notebook_pen)
	elseif drawable( x, y ) and ( amounts[selected_ink] or 0 ) >= 1 then
		pen_to( x, y, get_player() )
	end
end

-- The pen on the page drawn on at x, y (page units; 'inside': where it draws, 'ink': how much is left of the ink chosen):
-- a line while the left button is held - with the compass key held, the compass's (book_compass.lua): set from the
-- ring's middle, or a line along its circle wherever the mouse goes; with the line key held, a straight one from where
-- it was pressed to where the mouse is (book_line.lua), drawn when the button is let go. notebook_update reaches this
-- by its global name.
function witch_notebook_pen( x, y, inside, ink, player )
	local C = BookCompass
	local L = BookLine
	local down = not cur.eraser_selected and not cur.marker_selected and InputIsMouseButtonDown( MOUSE_LEFT ) and not wait_release
	if C.gesture and C.gesture.page ~= cur.edit then C.gesture = nil end
	if L.gesture and L.gesture.page ~= cur.edit then L.gesture = nil end
	if not C.gesture and not L.gesture and down and inside and not is_drawing and book_compass_held() then C.press( cur.edit, x, y ) end
	if not C.gesture and not L.gesture and down and inside and not is_drawing and book_line_held() then L.press( cur.edit, x, y ) end
	if C.gesture then
		if not down then
			C.release()
			if is_drawing then end_stroke() end
			return
		end
		for _, p in ipairs( C.drag( x, y ) or {} ) do
			-- off the paper or out of ink the line stops; it goes on where it can again
			if drawable( p.x, p.y ) and ( amounts[selected_ink] or 0 ) >= 1 then pen_to( p.x, p.y, player )
			elseif is_drawing then end_stroke() end
		end
		return
	end
	if L.gesture then
		if not down then
			-- let go: the straight line from where it was pressed to where the mouse is, as far as the paper goes
			local a, b = L.stretch( x, y, drawable )
			L.gesture = nil
			if a and ink >= 1 then
				pen_to( a.x, a.y, player )
				pen_to( b.x, b.y, player )
			end
			if is_drawing then end_stroke() end
			return
		end
		return -- the button held: the line to the mouse shows on the page (draw_book: BookLine.draw)
	end
	if down and inside and ink >= 1 then
		pen_to( x, y, player )
	elseif is_drawing then
		if inside and ink >= 1 and #cur.edit.strokes > 0 then pen_to( x, y, player, true ) end
		end_stroke() -- released the button, left the page or ran out of ink
	end
end

---- drawing the book: the pages (the pen's kit, the hints and the front pages are in book_pages.lua) ----

local function paragraph( x, y, width, str, color ) return D.wrapped( D.SCREEN, x, y, width, str, color ) end

-- A page of the Test Book or of the grimoire's Discoveries: the seal a little smaller, what it is over it, the sign tried
-- (what it is drawn of) under it; the quire's small leaves: the seal only
local TEST_SEAL_SCALE = 0.86
local function draw_test_content( s, entry )
	local color = paper_color( wiki_color( entry ) )
	draw_strokes( s, wiki_page_strokes( entry ), color, nil, nil, true, TEST_SEAL_SCALE )
	if cur.def.round then return end
	local look = cur.look
	centered_on( s, look.name_y, entry.title, color, entry.key == cur.active_wiki and 2 * look.ribbon.x - 2 or 12 )
	centered_on( s, view.size - 24, entry.sign, NOTE_COLOR )
end

-- A page of the wiki's grimoire: the seal, its name and its tier (the quire's small leaves: the seal only)
local function draw_wiki_content( s, p )
	local entry = wiki_entry( p )
	if not entry then return end
	if entry.test then return draw_test_content( s, entry ) end
	local color = paper_color( wiki_color( entry ) )
	local strokes = wiki_page_strokes( entry )
	draw_strokes( s, strokes, color, nil, nil, true, P.print_scale( cur.def, strokes, "page" ) )
	if cur.def.round then return end
	local look = cur.look
	centered_on( s, look.name_y, entry.name, color, entry.key == cur.active_wiki and 2 * look.ribbon.x - 2 or 30 )
	local tier = entry_tier( entry.key )
	if tier then s:text( look.label.x, look.name_y, sheet_tier_name( tier ), NOTE_COLOR ) end
end

-- A seal's page: the seal as it was drawn (or as the sheet has it), its name above the ring and a little bottle for its
-- dyed ink (its quality is written under the book while the mouse is over it; the quire's leaves are too small for more
-- than the seal)
local function draw_seal_content( s, i )
	local size, look = view.size, cur.look
	local seal = cur.seals[i]
	local sheet = seal.sheet ~= ""
	local kind = sheet and page_kind( cur.def.intro + i )
	draw_strokes( s, seal.strokes, nil, nil, sheet and seal.inks ~= "" and seal.inks or nil, sheet,
		sheet and P.print_scale( cur.def, seal.strokes, kind ) )
	if cur.def.round then return end
	local dark = kind == "dark"
	centered_on( s, sheet and look.sheet_name_y or look.name_y, seal.name, dark and { 0.22, 0.04, 0.04 } or paper_color( seal.color ),
		i == cur.active and 2 * look.ribbon.x - 2 or ( sheet and 36 or 12 ) )
	local mix = ink_mix( ( seal.spell:match( "^[^&]*" ) or "" ):match( "ink=([^;]*)" ) )
	local best, share = ink_main_dye( mix )
	if best then draw_bottle( s, size - look.bottle.x, size - look.bottle.y, best, share, 21, 0.8 ) end
end

-- The back of the quire's leaf 'p', lying on the lid: its drawing shows through, mirrored and faint
local function draw_leaf_back( s, p )
	local seal = not wiki and cur.seals[p]
	local entry = wiki_entry( p )
	local list, grimoire, scale
	if entry then list, grimoire, scale = wiki_page_strokes( entry ), true, entry.test and TEST_SEAL_SCALE or nil
	elseif seal then list, grimoire, scale = seal.strokes, seal.sheet ~= "", seal.sheet ~= "" and cur.def.sheet_scale or nil
	elseif not wiki and editable_page( p ) then list = editable_page( p ).strokes end
	if not list then return end
	local size = view.size
	local k = grimoire and size / SEAL_PAGE_SIZE * ( scale or 1 ) or 1
	local c = grimoire and SEAL_PAGE_SIZE / 2 or size / 2
	D.strokes( s, list, function() return INK_COLOR, 0.1 end, nil, 26, nil, { c = c, k = k, ky = -k, to = size / 2 } )
end

-- The page's number in the parted bottom line of its frame (book_gfx.lua): the pages up to the blank one, the
-- grimoire's pages; the quire's leaves have none
local function draw_page_number( s, p )
	if cur.def.round or p > ( wiki and #wiki_list() or last_blank_page() ) then return end
	if not wiki then
		if p <= FRONT_PAGES and cur.def.intro >= FRONT_PAGES then return end -- the cover and the title page have none
		p = p - math.min( FRONT_PAGES, cur.def.intro )
	end
	local digits = tostring( p )
	local w = #digits * ( BOOK_DIGIT_W + 1 ) - 1
	local x = math.floor( ( view.size - w ) / 2 )
	local y = view.size - cur.look.number_y - math.ceil( BOOK_DIGIT_H / 2 )
	for k = 1, #digits do
		s:image( x + ( k - 1 ) * ( BOOK_DIGIT_W + 1 ), y, book_digit_image( digits:sub( k, k ) ), 24, NUMBER_COLOR )
	end
end

-- the ribbon marks the active page: on the page, or over its top edge
local function ribbon_on( s, behind )
	local r = cur.look.ribbon
	local file = book_ribbon_image( cur.def )
	if cur.def.round and s.map then
		-- The quire shifts each row differently when held; draw rows separately so the ribbon follows without changing width.
		local cx, py = view.size - r.x + r.w / 2, -r.y
		for row = 0, r.h - 1 do
			local y0, y1 = py + row, py + row + 1
			local i0, i1 = s:locate( cx, y0 ), s:locate( cx, y1 )
			local seen = s:seen( i0 ) and s:seen( i1 )
			if seen or behind then
				local x = select( 1, s:map( cx, py + row + 0.5 ) )
				local _, screen_y0 = s:map( cx, y0 )
				local _, screen_y1 = s:map( cx, y1 )
				local z = seen and ( s:zc( i0, i1 ) - 0.001 ) or math.max( s:z( i0 ), s:z( i1 ) ) + 0.0005
				local shade = s:shade( { 1, 1, 1 }, i0 )
				local height = math.max( 0.25, math.abs( screen_y1 - screen_y0 ) + 0.1 )
				local left, top = x - r.w / 2, math.min( screen_y0, screen_y1 ) - 0.05
				D.image( left, top, book_ribbon_row_image( cur.def, row ), z, shade, 1, 1, height )
			end
		end
		return
	end
	s:image( view.size - r.x, -r.y, file, 18, nil, nil, nil, nil, behind )
end

local function is_active_face( face )
	if face <= 0 then return false end
	local entry = wiki_entry( face )
	if wiki then return entry ~= nil and entry.key == cur.active_wiki end
	return cur.active > 0 and face == cur.def.intro + cur.active
end

-- a seal that failed just now is drawn in red - only the strokes it fails on, when it knows them (they stay red)
local function failed_color( face )
	return result and face == cur.edit_face and not cur.edit.marked and ERROR_COLOR or nil
end

-- what is drawn on a face, onto any surface (a turning page draws its faces with it)
local function draw_face_content( s, face )
	if face < 0 then return draw_leaf_back( s, -face ) end
	draw_page_number( s, face )
	if wiki then return draw_wiki_content( s, face ) end
	local i = face - cur.def.intro
	if face <= cur.def.intro then
		if face <= FRONT_PAGES then P.front_page( s, face, cur.key, cur.look ) else P.hint_page( s, face - FRONT_PAGES ) end
	elseif cur.seals[i] and cur.seals[i].draft == "1" then
		draw_strokes( s, cur.seals[i].strokes, failed_color( face ) )
		K.draw_marks( s, cur.seals[i].strokes )
	elseif cur.seals[i] then
		draw_seal_content( s, i )
	elseif editable_page( face ) then
		draw_strokes( s, editable_page( face ).strokes, failed_color( face ) )
		K.draw_marks( s, editable_page( face ).strokes )
	end
end

-- A seal under the mouse - drawn, pasted in from a sheet or a page of the grimoire: the part of it nearest the mouse is
-- lit and what it was read as is written under it, with what it does in this seal. A drawn seal's sign that does
-- nothing there is told faded (seal_spell.lua leaves it out); a wiki's seal is cast as a whole, its parts are told by
-- what they mean. Not on the quire's small leaves.
local PART_REACH = 7                    -- page units: a part's line this close to the mouse is the one under it
local PART_GLOW = { 0.78, 0.5, 0.08 }   -- the part under the mouse, drawn over in this
local PART_FADED = { 0.45, 0.42, 0.38 } -- what a sign that does nothing here is told in
-- what a part does in a seal of 'data' (its behaviors 'acts'), or nil: nothing; 'named': a wiki's seal - a part that
-- adds nothing of its own to the spell is told by what it means
local function part_does( sym, data, acts, named )
	if sym.kind == "sigil" then
		local def = DICTIONARY_SIGILS[sym.key] or {}
		if def.self then return def.hint or "on the witch herself" end
		if def.manifest or def.shape or def.behavior then return def.hint or "its own way" end
		return "the element"
	end
	local def = DICTIONARY_SIGNS[sym.key]
	if not def then return nil end
	local way = sym.inverted and def.invertible ~= false and def.inverted or def
	local carrier, own = seal_page_carrier( data )
	if way.behavior == "still" and not own and data:find( "form=field", 1, true ) then return "holds a wave as a field" end
	if way.form then return way.hint or DICTIONARY_FORMS[way.form] end
	if way.condense then return way.condense > 0 and "compresses the element" or "loosens the element" end
	if way.behavior == "regions" then return def.hint end
	local b = way.behavior and acts[way.behavior] and DICTIONARY_BEHAVIOR[way.behavior]
	if b then return dictionary_behavior_text( b, carrier, own ) or def.hint end
	if named then
		local meant = way.behavior and DICTIONARY_BEHAVIOR[way.behavior]
		return meant and meant.text or def.hint
	end
end

-- The parts of a wiki's seal on its grimoire page or sheet: read once by tools/make_grimoire_parts.py (reading a page
-- here would take seconds), over its page's strokes; kept with the entry
local function wiki_parts( entry )
	if entry.parts then return entry.parts end
	if not GRIMOIRE_PARTS then dofile_once( "mods/witch_notebook/files/grimoire_parts.lua" ) end
	local strokes, parts = wiki_page_strokes( entry ), {}
	for item in ( GRIMOIRE_PARTS[entry.key] or "" ):gmatch( "[^;]+" ) do
		local kind, key, inverted, ids = item:match( "^(%a+):([%w_%-]+):(%d):([%d,]+)$" )
		if kind then
			local part = { kind = kind, key = key, inverted = inverted == "1", strokes = {} }
			for i in ids:gmatch( "%d+" ) do part.strokes[#part.strokes + 1] = strokes[tonumber( i )] end
			parts[#parts + 1] = part
		end
	end
	entry.parts = parts
	return parts
end

-- 'parts' of a seal of spell 'data' on the surface 's', the mouse at 'px', 'py' on the page; 'frame': where the parts'
-- strokes lie on the page ({ c, k, to }: page = to + ( point - c ) * k; nil: page units); 'named': a wiki's seal, its
-- name - a part of kind 'mark' (grimoire_parts.lua) is one of its own glyphs, not in the book's lists
local function draw_parts( s, parts, data, px, py, frame, named )
	if cur.def.round or #parts == 0 then return end
	local c, k, to = 0, 1, 0
	if frame then c, k, to = frame.c, frame.k, frame.to end
	local gx, gy = c + ( px - to ) / k, c + ( py - to ) / k
	-- the part whose line passes nearest the mouse
	local part, nearest = nil, ( PART_REACH / k ) ^ 2
	for _, sym in ipairs( parts ) do
		for _, stroke in ipairs( sym.strokes or {} ) do
			for _, p in ipairs( stroke ) do
				local d = ( p.x - gx ) ^ 2 + ( p.y - gy ) ^ 2
				if d < nearest then part, nearest = sym, d end
			end
		end
	end
	if not part then return end
	local acts = {}
	for key in ( data:match( "b=([^;]*)" ) or "" ):gmatch( "(%w+):" ) do acts[key] = true end
	local name, does
	if part.kind == "mark" then
		name = "A sign of " .. ( type( named ) == "string" and ( named .. "'s own" ) or "this seal's own" )
	elseif part.kind == "frame" then
		local def = DICTIONARY_FRAMES[part.key]
		if def then name, does = def.name, def.hint end
	elseif part.kind == "glaive" then
		name, does = "Glaive", "forbidden magic"
	elseif part.kind == "sigil" then
		local def = DICTIONARY_SIGILS[part.key] or {}
		local element = def.element and DICTIONARY_ELEMENTS[def.element]
		name = def.name or element and element.name
	else
		local def = DICTIONARY_SIGNS[part.key]
		name = def and ( def.name .. ( part.inverted and def.inverted and " (facing out)" or "" ) )
	end
	if not name then return end
	does = does or part.kind == "mark" or part_does( part, data, acts, named )
	local text = part.kind == "mark" and name or ( name .. ": " .. ( does or "does nothing in this seal" ) )
	if part.kind == "mark" and type( named ) == "string" and D.text_width( text ) > view.size - 12 then
		text = "Sign of " .. named
	end
	D.strokes( s, part.strokes, function() return PART_GLOW, 1 end, nil, 24, nil, frame )
	local minx, miny, maxx, maxy = math.huge, math.huge, -math.huge, -math.huge
	for _, stroke in ipairs( part.strokes ) do
		for _, p in ipairs( stroke ) do
			minx, maxx = math.min( minx, p.x ), math.max( maxx, p.x )
			miny, maxy = math.min( miny, p.y ), math.max( maxy, p.y )
		end
	end
	minx, maxx, miny, maxy = to + ( minx - c ) * k, to + ( maxx - c ) * k, to + ( miny - c ) * k, to + ( maxy - c ) * k
	P.hover_note( s, text, does and P.TEXT_COLOR or PART_FADED, ( minx + maxx ) / 2, miny, maxy, py )
end
-- where a grimoire's page lies on the book's page (book_pages.lua P.strokes)
local function grimoire_frame( entry, face )
	local scale = P.print_scale( cur.def, wiki_page_strokes( entry ), wiki and "page" or page_kind( face ) )
	return { c = SEAL_PAGE_SIZE / 2, k = view.size / SEAL_PAGE_SIZE * scale, to = view.size / 2 }
end

-- A face lying still: its paper and what is on it; with the mouse over it, what it is. 'still': the page lies under a
-- turning sheet - no buttons or hints under it.
local function draw_page( face, pos, mx, my, still )
	if face == 0 then return end -- the quire's lid: the case shows it
	local size = view.size
	local s = D.flat( pos.x, pos.y, cur.def, pos == view.front )
	s:page( page_kind( face ) )
	draw_face_content( s, face )
	if face < 0 then return end
	local label = view.labels or { x = pos.x, y = pos.y + size + cur.look.label_gap, w = size }
	local label_x = label.x
	if is_active_face( face ) then ribbon_on( s ) end
	local i = face - cur.def.intro
	local seal = not wiki and cur.seals[i]
	local entry = wiki_entry( face )
	if view.labels and not still then
		-- The quire has no room for a title inside its round leaves.
		local name = entry and entry.name or seal and seal.draft ~= "1" and seal.name
		if name then D.text( label.x, label.y - 13, D.fitted( name, label.w ), GOLD_COLOR ) end
	end
	local over = over_page( pos, mx, my )
	local id = seal and seal.draft ~= "1" and i or entry and not cur.def.test and full_grimoire() and entry.key
	local star_hot
	if id and not still then
		local enabled = not wait_release and not turning() and not K.menu and not K.lasso and not is_drawing
		local clicked
		clicked, star_hot = BookWheel.page_star( cur, id, label, mx, my, over, enabled )
		if clicked then
			local message = BookWheel.star_message( cur, id, full_grimoire() and wiki_list() )
			tear, note = nil, { text = message, frames = 100 }
			wait_release = InputIsMouseButtonDown( MOUSE_LEFT )
		end
		label_x = label.x + 17
	end
	if wiki then
		if not entry then
			if face == 1 and cur.def.round then
				D.wrapped( s, 24, 42, size - 48, "The small seals you learn will be here.", NOTE_COLOR )
			elseif face == 1 then
				D.wrapped( s, 12, 60, size - 24, "The seals you learn will be here: seal sheets lie around the world and are sold in the Holy Mountains, forbidden ones only in Hell and Heaven.", NOTE_COLOR )
			end
			return
		end
		if still then return end
		if over then
			hover_entry = entry
			if not entry.test then
				draw_parts( s, wiki_parts( entry ), ( entry.spell or "" ):match( "^[^&]*" ) or "", mx - pos.x, my - pos.y, grimoire_frame( entry, face ),
					entry.name )
			end
		end
		if over and entry.key ~= cur.active_wiki then
			D.text( label_x, label.y, ( full_grimoire() or cur.def.test ) and "LMB - choose" or entry.resonance and "found" or "learned", GREY )
		end
		return
	end
	if seal and awakening and awakening.page == face and not still then awaken_draw( awakening.state, s, 20 ) end
	if editable_page( face ) and not still then
		if result and face == cur.edit_face then
			if view.labels then paragraph( label.x, label.y, label.w, result.text, { 0.95, 0.4, 0.3 } )
			else centered_on( s, size - 19, result.text, ERROR_COLOR ) end
		elseif BookReading.reading( editable_page( face ) ) then
			-- it awakens, or tells what is wrong, in a moment (book_reading.lua)
			if view.labels then paragraph( label.x, label.y, label.w, "Reading the seal...", LIGHT_TEXT )
			else centered_on( s, size - 19, "Reading the seal...", NOTE_COLOR ) end
		elseif #editable_page( face ).strokes == 0 then
			local str = "New seal"
			if cur.def.round then s:text( ( size - D.text_width( str ) ) / 2, 14, str, NOTE_COLOR )
			else s:text( cur.look.label.x, cur.look.label.y, str, NOTE_COLOR ) end
		end
		-- a seal that failed on one symbol: what it looks most like, and [Mark] - while its lines stay as they were
		local page = editable_page( face )
		if face == cur.edit_face and page.doubt and page.doubt.look == BookReading.look( page ) and not BookReading.reading( page )
			and not K.menu and not K.lasso and not is_drawing and not BookCompass.gesture and not BookLine.gesture then
			K.draw_doubt( s, page, face, pos, mx - pos.x, my - pos.y, size )
		end
		-- the compass in hand (its key held with the pen) or at work: where it stands and its circle (book_compass.lua)
		local compass = BookCompass.gesture
		if compass and compass.page == editable_page( face ) or not compass and book_compass_held() and not cur.eraser_selected
			and not cur.marker_selected and not K.menu and over_page( pos, mx, my ) then
			BookCompass.draw( s, editable_page( face ), mx - pos.x, my - pos.y, drawable )
		end
		-- a straight line at hand (its key held with the pen) or drawn out: where it would begin, or the line to the mouse
		local line = BookLine.gesture
		if line and line.page == editable_page( face ) then
			BookLine.draw( s, mx - pos.x, my - pos.y, drawable )
		elseif not line and not compass and not K.menu and book_line_held() and not cur.eraser_selected
			and not cur.marker_selected and over_page( pos, mx, my ) then
			BookLine.mark( s, mx - pos.x, my - pos.y, drawable )
		end
		-- with "Mark" chosen: what the marked lines under the mouse are marked as
		if cur.marker_selected and not K.menu and not K.lasso and over_page( pos, mx, my ) then
			K.draw_hover( s, editable_page( face ), mx - pos.x, my - pos.y )
		end
	end
	if still or not seal or seal.draft == "1" then return end
	-- by the page: a seal's quality or choosing it, a new sheet's word and a button to tear it out
	local asking = tear and tear.seal == i
	if over then
		if not asking or view.labels then
			local hint = cur.marker_selected and seal.sheet == "" and "LMB - mark its lines"
				or cur.eraser_selected and seal.sheet == "" and "LMB - erase on it"
				or i ~= cur.active and "LMB - choose" or seal.sheet == "" and "Draw on it to edit"
			if hint then D.text( label_x, label.y, hint, GREY ) end
		end
		local entry = seal.sheet ~= "" and GRIMOIRE_BY_KEY and GRIMOIRE_BY_KEY[seal.sheet]
		local inks = ink_mix_text( ink_mix( ( seal.spell:match( "^[^&]*" ) or "" ):match( "ink=([^;]*)" ) ) )
		local function sentence( str ) return str:find( "[%.!?]$" ) and str or ( str .. "." ) end
		hover_text = sentence( entry and entry.effect or seal.name ) .. ( seal.quality ~= "" and ( " " .. sentence( seal.quality ) ) or "" )
			.. ( inks and ( " Ink: " .. inks .. "." ) or "" )
		local data = seal.spell:match( "^[^&]*" ) or ""
		if entry then
			-- The quire has a separate column for a sheet's description.
			if not view.labels then hover_seal = seal end
			draw_parts( s, wiki_parts( entry ), data, mx - pos.x, my - pos.y, grimoire_frame( entry, face ), entry.name )
		else
			hover_seal = seal
			local named = data:match( "named=([%w_]+)" )
			named = named and GRIMOIRE_BY_KEY and GRIMOIRE_BY_KEY[named]
			-- as read when it awoke; a page from a saved run is read again in the background (book_reading.lua)
			draw_parts( s, BookReading.parts( seal, data ) or {}, data, mx - pos.x, my - pos.y, nil, named and named.name )
		end
	end
	local row_y = label.y + ( view.labels and 11 or 0 )
	if seal.fresh == "1" and ( view.labels or not ( over or star_hot or asking ) ) then
		if view.labels then D.text( label.x, row_y, "new sheet", GOLD_COLOR ) else D.centered( pos.x, size, label.y, "new sheet", GOLD_COLOR ) end
	end
	local text = asking and "[really tear out?]" or "[tear out]"
	local tear_x = view.labels and label.x or pos.x + size - D.text_width( text )
	local tear_y = view.labels and row_y + 11 or row_y
	if seal.sheet == "" then
		local edit_w = D.text_width( "[edit]" )
		local edit_x = view.labels and tear_x + D.text_width( text ) + 6 or tear_x - edit_w - 6
		GuiColorSetForNextWidget( gui, 0.55, 0.55, 0.55, 1 )
		if D.button( BUTTON.EDIT + ( face + 1 ) % 2, edit_x, tear_y, "[edit]" ) then
			tear = nil
			edit_seal( i )
			cur.eraser_selected = false
			return
		end
	end
	local c = asking and { 0.95, 0.4, 0.3 } or { 0.55, 0.55, 0.55 }
	GuiColorSetForNextWidget( gui, c[1], c[2], c[3], 1 )
	if D.button( BUTTON.TEAR + ( face + 1 ) % 2, tear_x, tear_y, text ) then
		if asking then
			tear = nil
			tear_out( i )
		else
			tear = { seal = i, frames = TEAR_FRAMES }
		end
	end
end

---- turning pages, drawn ----

-- The pages turning: the pages the sheets uncover and cover lie under them, the sheets over them. Only what shows is
-- drawn: nothing under a sheet that covers it.
local function draw_flips()
	local frames = cur.def.flip_frames
	-- the sheets in the book's order
	local order = {}
	for k, f in ipairs( flips ) do order[k] = f end
	table.sort( order, function( a, b ) return math.max( a.from, a.to ) < math.max( b.from, b.to ) end )
	local shapes = {}
	for rank, f in ipairs( order ) do shapes[rank] = T.geometry( view, f, rank - 1, frames ) end
	T.hide_covered( view, shapes )
	D.covered = T.covered( view, shapes )
	local lo, hi = spreads_in_air()
	draw_page( ( spread_faces( lo ) ), view.back, 0, 0, true )
	draw_page( select( 2, spread_faces( hi ) ), view.front, 0, 0, true )
	D.covered = nil
	for _, shape in ipairs( shapes ) do
		local faces = sheet_faces( shape.f )
		for _, face in ipairs( faces ) do face.kind = page_kind( face.face ) end
		T.draw_sheet( view, shape, faces, function( s, face, seen )
			if seen then draw_face_content( s, face ) end
			-- the ribbon of the active page: turned away, the paper hides it but for its end past the edge
			if is_active_face( face ) then ribbon_on( s, true ) end
		end )
	end
end

---- around the pages ----

-- Only inks in the witch's flasks are shown. The eraser below them removes parts of the unfinished drawing.
local function draw_ink_panel( mx, my, clicked )
	local x = view.panel.x
	local step = 24
	local row = 0
	for _, ink in ipairs( INKS ) do
		local have = amounts[ink.key] or 0
		if have >= 1 then
			local y = view.panel.y + row * step
			row = row + 1
			local selected = not cur.eraser_selected and not cur.marker_selected and ink.key == selected_ink
			local over = mx >= x - 3 and mx <= x + BOOK_BOTTLE_W + 3 and my >= y - 2 and my <= y + BOOK_BOTTLE_H + 2
			if selected then
				local c = ink.liquid
				D.image( x + BOOK_BOTTLE_W / 2 - 12.5, y + BOOK_BOTTLE_H / 2 - 12.5, BOOK_GLOW_IMAGE, 24, { c[1] / 255, c[2] / 255, c[3] / 255 }, 0.9 )
			end
			local bob = selected and -1 or 0
			draw_bottle( D.SCREEN, x, y + bob, ink, math.min( 1, have / INK_FLASK ), 22, 1, false )
			if selected then D.rect( x + 1, y + BOOK_BOTTLE_H + 1, BOOK_BOTTLE_W - 2, 1, GOLD_COLOR, 22 ) end
			if over then
				local units = have > INK_FLASK and " total" or " of " .. INK_FLASK
				hover_text = ink.name .. " - " .. have .. units .. ". " .. ink.text
				if clicked then
					selected_ink = ink.key
					cur.eraser_selected, cur.marker_selected = false, false
					GlobalsSetValue( INK_VAR, selected_ink )
				end
			end
		end
	end
	local y = view.panel.y + row * step
	local left = x - 4
	-- GuiButton fires on release: a line drawn from the page and let go over Clear must not wipe it
	local function pressed( id, by, label )
		local w, h = D.text_dimensions( label )
		-- Align the labels' right edges beside the bottle, clear of the book.
		local bx = x + BOOK_BOTTLE_W + 3 - w
		left = math.min( left, bx - 2 )
		notebook_button_rects[id] = { bx, by, w, h }
		return D.button( id, bx, by, label ) and press_at ~= nil
	end
	local color = cur.eraser_selected and GOLD_COLOR or GREY
	GuiColorSetForNextWidget( gui, color[1], color[2], color[3], 1 )
	if pressed( BUTTON.ERASER, y, "Erase" ) then
		cur.eraser_selected, cur.marker_selected = true, false
	end
	-- marking what lines are (a sign the book misreads)
	color = cur.marker_selected and GOLD_COLOR or GREY
	GuiColorSetForNextWidget( gui, color[1], color[2], color[3], 1 )
	if pressed( BUTTON.MARK, y + 12, "Mark" ) then
		cur.marker_selected, cur.eraser_selected = true, false
	end
	local function over( id )
		local r = notebook_button_rects[id]
		return mx >= r[1] - 2 and mx <= r[1] + r[3] + 2 and my >= r[2] - 2 and my <= r[2] + r[4] + 2
	end
	if over( BUTTON.MARK ) then
		hover_text = "Mark: circle the lines of a sign or sigil the book misreads and pick what it is. How well it is drawn still counts."
	end
	-- the last change on the pages on view taken back (witch_notebook_undo): dimmed when there is none
	local can_undo = not turning() and undo_page() ~= nil
	GuiColorSetForNextWidget( gui, GREY[1], GREY[2], GREY[3], can_undo and 1 or 0.35 )
	if pressed( BUTTON.UNDO, y + 24, "Undo" ) and can_undo then witch_notebook_undo() end
	if over( BUTTON.UNDO ) then
		hover_text = "Undo (Ctrl+" .. book_key_name( book_undo_key() ) .. "): take back the last line, erasing, marking or Clear on these pages."
	end
	local back, front = spread_faces( cur.spread )
	if not turning() and ( back == cur.edit_face or front == cur.edit_face ) then
		if pressed( BUTTON.CLEAR, y + 36, "Clear" ) then clear_page() end
		-- any drawing can be tried: the book tells what it fails on (a ring it doesn't see closed too)
		if #cur.edit.strokes > 0 and pressed( BUTTON.RETRY, y + 48, "Try seal" ) then finish_sigil() end
	end
	return left
end

-- the lasso being drawn and the menu of what circled lines are, on the page they lie on (book_marks.lua)
local function draw_marking( mx, my )
	local back, front = spread_faces( cur.spread )
	local function pos_of( face ) return face == back and view.back or face == front and view.front or nil end
	local lasso_pos = K.lasso and pos_of( K.lasso.face )
	if lasso_pos then K.draw_lasso( D.flat( lasso_pos.x, lasso_pos.y, cur.def, lasso_pos == view.front ) ) end
	if not K.menu then return end
	local pos = pos_of( K.menu.face )
	if not pos or K.menu.page ~= cur.edit or turning() then
		K.menu = nil
		return
	end
	local bounds = { x0 = math.min( view.back.x, view.front.x ), y0 = math.min( view.back.y, view.front.y ),
		x1 = math.max( view.back.x, view.front.x ) + view.size, y1 = math.max( view.back.y, view.front.y ) + view.size }
	K.draw_menu( D.flat( pos.x, pos.y, cur.def, pos == view.front ), pos, bounds, mx, my )
end

-- When the selected ink has run dry, the book takes another the flasks hold
local function pick_available_ink()
	if ( amounts[selected_ink] or 0 ) >= 1 then return end
	for _, ink in ipairs( INKS ) do
		if ( amounts[ink.key] or 0 ) >= 1 then
			selected_ink = ink.key
			GlobalsSetValue( INK_VAR, selected_ink )
			return
		end
	end
end

-- a warning when the selected ink has run out (the bottles left of the book show how much is left); returns the y below it
local function draw_ink_warning( x, y, width )
	local ink = INK_BY_KEY[selected_ink] or INKS[1]
	if ( amounts[ink.key] or 0 ) >= 1 then return y end
	local any = false
	for _, n in pairs( amounts ) do if n >= 1 then any = true end end
	return paragraph( x, y, width, any and "This ink has run out - choose another on the left of the book" or "The ink has run out - find a flask of Conjuring Ink",
		{ 0.9, 0.3, 0.2 } )
end

-- the grimoire's sections: { name, page } of the first page of each
local wiki_tabs, wiki_tabs_key
local function wiki_sections()
	local list = wiki_list()
	if wiki_tabs and wiki_tabs_key == wiki_list_key then return wiki_tabs end
	wiki_tabs, wiki_tabs_key = {}, wiki_list_key
	local seen = {}
	for i, entry in ipairs( list ) do
		if not seen[entry.category] then
			seen[entry.category] = true
			wiki_tabs[#wiki_tabs + 1] = { name = entry.category, page = i }
		end
	end
	return wiki_tabs
end

-- Buttons side by side from x, a new row when the next doesn't fit before x + width: { label, color, id } - returns the
-- index of the one clicked, and the y below the rows
local function button_rows( x, y, width, buttons )
	local cx, clicked = x, nil
	for k, b in ipairs( buttons ) do
		local w = D.text_width( b.label )
		if cx > x and cx + w > x + width then
			cx = x
			y = y + 11
		end
		if b.id then
			GuiColorSetForNextWidget( gui, b.color[1], b.color[2], b.color[3], b.alpha or 1 )
			if D.button( b.id, cx, y, b.label, 20 ) then clicked = k end
		else
			D.text( cx, y, b.label, b.color )
		end
		cx = cx + w + 8
	end
	return clicked, y + 11
end

-- Use the same space for progress at rest and the effect under the pointer. Neither can push
-- a section button off screen. The quire has room for this text beside its lid.
local function draw_wiki_info( x, y, width )
	if note then return paragraph( x, y, width, note.text, GOLD_COLOR ) end
	if hover_entry then return paragraph( x, y, width, hover_entry.effect, LIGHT_TEXT ) end
	local list = wiki_list()
	local great = wiki_too_great
	if not full_grimoire() then
		local learned = great
		for _, entry in ipairs( list ) do if not entry.resonance then learned = learned + 1 end end
		y = paragraph( x, y, width, "Seals learned: " .. learned .. " of " .. #( GRIMOIRE or {} )
			.. " - find sheets in the world and in Holy Mountain shops", GREY )
	end
	if great > 0 then y = paragraph( x, y, width, "Too large for the " .. cur.def.name .. ": " .. great, GREY ) end
	-- the resonances found, and a clue to one not found yet (another as more are found)
	if not full_grimoire() then
		local have, unfound = resonance_found(), {}
		for _, r in ipairs( RESONANCES ) do if not have[r.key] then unfound[#unfound + 1] = r end end
		local text = "Resonances found: " .. ( #RESONANCES - #unfound ) .. " of " .. #RESONANCES
		if #unfound > 0 then text = text .. " - a clue: " .. unfound[( #RESONANCES - #unfound ) % #unfound + 1].hint end
		y = paragraph( x, y, width, text, GREY )
	end
	return y
end

-- Under the book in the grimoire: its sections to jump to, and what the seal under the mouse does. Returns the y below.
local function draw_wiki_footer( x, y, width )
	local tabs = wiki_sections()
	local page = spread_faces( cur.spread )
	if cur.def.round then page = cur.spread end
	local buttons = {}
	for k, tab in ipairs( tabs ) do
		local next_page = tabs[k + 1] and tabs[k + 1].page or math.huge
		local last_on_view = cur.def.round and page or page + 1
		local here = last_on_view >= tab.page and page < next_page
		buttons[k] = { label = here and ( "[" .. tab.name .. "]" ) or tab.name, color = here and GOLD_COLOR or GREY, id = BUTTON.TAB + k, page = tab.page, here = here }
	end
	local clicked
	clicked, y = button_rows( x, y, width, buttons )
	if clicked and ( not buttons[clicked].here or queued ~= 0 ) then
		turn_pages( spread_of( buttons[clicked].page ) - cur.spread - queued )
	end
	local below = draw_wiki_info( x, view.labels and view.head.y + 44 or y + 3, width )
	return math.max( y, below )
end

---- the Test Book's sections (test_book.lua TestBook.sections): its groups and the group's items over the book, the
---- item's parts (its forms) under it; a click turns to the first page of one ----

-- how many rows button_rows lays these buttons out in
local function rows_count( width, buttons )
	local cx, rows = 0, 1
	for _, b in ipairs( buttons ) do
		local w = D.text_width( b.label )
		if cx > 0 and cx + w > width then cx, rows = 0, rows + 1 end
		cx = cx + w + 8
	end
	return rows
end

-- the pages on view: the first and the last
local function pages_on_view()
	local back, front = spread_faces( cur.spread )
	if cur.def.round then back = front end
	return math.max( 1, back ), math.min( front, #wiki_list() )
end

-- which of the sections (each { name, page }) holds page 'p'
local function section_at( list, p )
	local at = 1
	for k, sec in ipairs( list ) do if sec.page <= p then at = k end end
	return at
end

-- buttons for sections that run until the next one begins ('stop': the page after the last one's end): those on view
-- in gold; 'label': a word before them
local function section_buttons( list, stop, id, label )
	local first, last = pages_on_view()
	local buttons = {}
	if label then buttons[1] = { label = label, color = NOTE_COLOR } end
	for k, sec in ipairs( list ) do
		local here = sec.page <= last and ( list[k + 1] and list[k + 1].page or stop ) > first
		buttons[#buttons + 1] = { label = here and ( "[" .. sec.name .. "]" ) or sec.name, color = here and GOLD_COLOR or GREY,
			id = id + k, page = sec.page }
	end
	return buttons
end

-- the group, the item and where the item ends, by the last page on view
local function test_here()
	local sections, stop = TestBook.sections(), #wiki_list() + 1
	local _, last = pages_on_view()
	local g = section_at( sections, last )
	local group = sections[g]
	local group_stop = sections[g + 1] and sections[g + 1].page or stop
	local i = section_at( group.items, last )
	return sections, group, group_stop, group.items[i], group.items[i + 1] and group.items[i + 1].page or group_stop
end

local function turn_to_section( buttons, clicked )
	if clicked and buttons[clicked].page then turn_pages( spread_of( buttons[clicked].page ) - cur.spread - queued ) end
end

-- the groups and the group's items in rows ending over y; returns the top of the rows
local function draw_test_head( x, y, width )
	local sections, group, group_stop = test_here()
	local groups = section_buttons( sections, #wiki_list() + 1, BUTTON.TEST )
	local items = section_buttons( group.items, group_stop, BUTTON.TEST + 20 )
	local top = y - 11 * ( rows_count( width, groups ) + rows_count( width, items ) ) - 2
	local clicked, below = button_rows( x, top, width, groups )
	turn_to_section( groups, clicked )
	turn_to_section( items, ( button_rows( x, below, width, items ) ) )
	return top
end

-- under the book: the item's parts. Returns the y below.
local function draw_test_footer( x, y, width )
	local _, _, _, item, item_stop = test_here()
	local parts = section_buttons( item.parts, item_stop, BUTTON.TEST + 40, item.name .. ":" )
	local clicked
	clicked, y = button_rows( x, y, width, parts )
	turn_to_section( parts, clicked )
	return y
end

-- Beside each page: what its seal does (test_book.lua TestBook.notes): what appears and its numbers, each sign and what
-- shows it, what the sign changed, what the seal is drawn of
local NOTE_LOOK = { head = { GOLD_COLOR, 0 }, body = { LIGHT_TEXT, 0 }, sign = { { 0.75, 0.88, 1 }, 4 }, test = { GREY, 0 },
	warning = { { 1, 0.56, 0.4 }, 2 },
	diff = { { 0.98, 0.78, 0.5 }, 4 }, drawn = { GREY, 4 }, ink = { { 0.85, 0.75, 1 }, 4 }, resonance = { { 1, 0.62, 0.92 }, 2 } }
local NOTES_WIDTH = 210 -- at most

-- how many lines D.wrapped makes of 'str' in 'width'
local function line_count( str, width )
	local line, n = "", 0
	for word in str:gmatch( "%S+" ) do
		local try = line == "" and word or ( line .. " " .. word )
		if line ~= "" and D.text_width( try ) > width then n, line = n + 1, word else line = try end
	end
	return n + ( line ~= "" and 1 or 0 )
end

-- the drawn seal's notes, told close: what appears with its numbers and the seal's quality if it isn't flawless, then
-- each sign ('hints': with what shows it), the inks, the seals cast with it
local function seal_rows( seal, hints )
	if seal.notes_of ~= seal.spell then
		seal.notes, seal.notes_of, seal.note_page = spell_notes( seal.spell, nil, cur.def ), seal.spell, nil
	end
	local what, rows = {}, {}
	for _, line in ipairs( seal.notes ) do
		if line.kind == "head" or line.kind == "body" then
			what[#what + 1] = line.text
		elseif line.kind == "test" then
			if hints and #rows > 0 then rows[#rows].text = rows[#rows].text .. " - " .. line.text end
		else
			rows[#rows + 1] = { text = line.text, look = NOTE_LOOK[line.kind] or NOTE_LOOK.body }
		end
	end
	if seal.quality ~= "" and seal.quality ~= "Flawless seal!" then what[#what + 1] = seal.quality end
	for i, text in ipairs( what ) do
		if i > 1 then text = text:gsub( "^%l", string.upper ) end
		if i < #what and not text:find( "[%.!?]$" ) then text = text .. "." end
		what[i] = text
	end
	table.insert( rows, 1, { text = table.concat( what, " " ), look = NOTE_LOOK.body } )
	return rows
end

-- Prefer full explanations below the book, then beside it. On a small screen even the shorter descriptions may
-- overflow. Wrap them with the same font used on the page and show as many lines as fit, with keys for the rest.
local function draw_seal_notes( x, y, width, seal, beside )
	local best
	-- A pasted sheet has a single description including tier and ink, with no shorter variant.
	local sheet = seal.sheet ~= "" and { { text = hover_text, look = NOTE_LOOK.body } }
	for _, hints in ipairs( sheet and { false } or { true, false } ) do
		local rows = sheet or seal_rows( seal, hints )
		for _, place in ipairs( { { x = x, y = y, w = width }, beside } ) do
			local lines = {}
			function lines:text( _, _, text, color ) self[#self + 1] = { text, color } end
			for _, row in ipairs( rows ) do D.wrapped( lines, 0, 0, place.w, row.text, row.look[1] ) end
			local top = place.y
			if place == beside then top = math.max( 2, math.min( top, view.screen_h - 2 - #lines * 10 ) ) end
			local capacity = math.floor( ( view.screen_h - 2 - top ) / 10 )
			if #lines > capacity then capacity = capacity - 1 end -- page counter and key hint
			local pages = math.ceil( #lines / math.max( 1, capacity ) )
			if pages == 1 or not hints and ( not best or pages < best.pages ) then
				best = { x = place.x, top = top, w = place.w, lines = lines, capacity = capacity, pages = pages }
			end
			if pages == 1 then break end
		end
		if best and best.pages == 1 then break end
	end
	x, y = best.x, best.top
	local first = 1
	if best.pages > 1 then
		local up, down, keys = book_note_keys()
		local page = math.min( seal.note_page or 1, best.pages )
		if not book_undo_pressed() then
			if InputIsKeyJustDown( up ) then page = ( page - 2 ) % best.pages + 1 end
			if InputIsKeyJustDown( down ) then page = page % best.pages + 1 end
		end
		seal.note_page = page
		first = ( page - 1 ) * best.capacity + 1
		local hint = page .. "/" .. best.pages .. "  " .. keys
		if D.text_width( "Notes " .. hint ) <= best.w then hint = "Notes " .. hint end
		D.text( x, y, hint, GOLD_COLOR )
		y = y + 10
	end
	for i = first, math.min( #best.lines, first + best.capacity - 1 ) do
		local line = best.lines[i]
		D.text( x, y, line[1], line[2] )
		y = y + 10
	end
	return y
end
local function draw_test_notes( face, x, width )
	local entry = face > 0 and wiki_entry( face )
	if not entry then return end
	local notes, h = TestBook.notes( entry ), 0
	for _, line in ipairs( notes ) do
		h = h + ( NOTE_LOOK[line.kind] or NOTE_LOOK.body )[2] + line_count( line.text, width ) * 10
	end
	local y = math.max( 2, math.min( view.back.y, view.screen_h - h - 2 ) )
	for _, line in ipairs( notes ) do
		local look = NOTE_LOOK[line.kind] or NOTE_LOOK.body
		y = paragraph( x, y + look[2], width, line.text, look[1] )
	end
end

-- The pages' edges under the open book, more on the side with more pages; the quire's leaves stacked under the pad's
-- top leaf and over the lid (while pages turn, under the sheets in the air)
local function draw_page_stacks()
	local size = view.size
	local lo, hi = spreads_in_air()
	local before = cur.def.round and ( lo - 1 ) or 2 * ( lo - 1 )
	local after = cur.def.round and ( last_spread() - hi ) or 2 * ( last_spread() - hi )
	local edge = cur.look.edge
	local function stack( count, pos, side )
		local layers = math.min( 4, math.ceil( count / 3 ) )
		for k = layers, 1, -1 do
			local shade = 1 - 0.07 * k
			local color = { edge[1] * shade, edge[2] * shade, edge[3] * shade }
			local z = 36 + k * 0.1 -- the deepest, darkest leaf goes behind the ones above it
			if cur.def.round then
				D.image( pos.x, pos.y + side * k, QUIRE_EDGE_IMAGE, z, color )
			else
				-- The bound edges stay in the gutter. Only the free edges fan out, inside the gilt rule.
				local extra = k * math.min( 1, ( cur.def.margin - 4 ) / 4 )
				D.rect( pos.x - ( side < 0 and extra or 0 ), pos.y + 0.5 * k, size + extra, size, color, z )
			end
		end
	end
	stack( before, view.back, -1 )
	stack( after, view.front, 1 )
end

-- The ribbon bookmark of an active page out of view: it lies on its page inside the closed pages as it lay on view, its
-- end showing over their edge.
local function active_page()
	if wiki then
		for p, entry in ipairs( wiki_list() ) do
			if entry.key == cur.active_wiki then return p end
		end
		return nil
	end
	return cur.active > 0 and cur.def.intro + cur.active or nil
end

local function draw_ribbon_end( mx, my, clicked )
	local p = active_page()
	if not p then return end
	-- the pages on view: while pages turn, all from the lowest spread in the air to the highest
	local lo, hi = spreads_in_air()
	if cur.def.round then
		if p >= lo and p <= hi then return end
		local r = cur.look.ribbon
		local pos = p < lo and view.back or view.front
		local x = pos.x + view.size - r.x
		local y = pos.y - r.y
		local file = book_ribbon_image( cur.def )
		if p < lo then
			-- Match the ribbon's bounding box when the quire leaf has finished turning onto the lid.
			y = pos.y + view.size - r.h + r.y
			file = book_ribbon_flipped_image( cur.def )
		end
		local over = mx >= x - 2 and mx <= x + r.w + 2 and my >= y - 3 and my <= y + r.h + 2
		D.image( x, y, file, 31, over and { 1.15, 1.1, 1.1 } or nil )
		if over then
			hover_text = "Bookmark: the active seal's page - click to open it"
			if clicked and not turning() then turn_pages( p - cur.spread - queued ) end
		end
		return
	end
	if p >= 2 * lo - 1 and p <= 2 * hi then return end
	local on = math.ceil( p / 2 )
	local size, r = view.size, cur.look.ribbon
	local left = on < lo
	local face_up = ( p % 2 == 1 ) == left
	local x = ( left and view.back.x or view.front.x ) + ( face_up and size - r.x or r.x - r.w )
	local y = view.back.y - r.y
	local over = mx >= x - 2 and mx <= x + r.w + 2 and my >= y - 3 and my <= view.back.y + 2
	-- under the pages on top of it: only its end past their edge shows
	D.image( x, y, book_ribbon_image( cur.def ), 31, over and { 1.15, 1.1, 1.1 } or nil )
	if over then
		hover_text = "Bookmark: the active seal's page - click to open it"
		if clicked then turn_pages( on - cur.spread - queued ) end
	end
end

-- The bottom outer corner of a page under the mouse turns up (a dog-ear) and a click there turns the page: -1 - the
-- left page's corner (back), 1 - the right page's (on), nil. The quire: the bottom of its leaf curls up (on), the top of
-- the leaves on its lid curls down (back). On drafts and blank pages the
-- pen owns the drawable area. The thin outer margin still turns the page.
local function corner_at( mx, my )
	if turning() then return nil end
	local size = view.size
	local back, front = spread_faces( cur.spread )
	local can_back = cur.spread > 1 and ( wiki or not editable_page( back )
		or not drawable( mx - view.back.x, my - view.back.y ) )
	local can_on = cur.spread < last_spread() and ( wiki or not editable_page( front )
		or not drawable( mx - view.front.x, my - view.front.y ) )
	if cur.def.round then
		local cx, half = view.front.x + size / 2, cur.look.curl / 2
		if math.abs( mx - cx ) > half then return nil end
		if can_on and my >= view.front.y + size - 14 and my <= view.front.y + size + 2 then return 1 end
		if can_back and my >= view.back.y - 2 and my <= view.back.y + 14 then return -1 end
		return nil
	end
	local n = cur.look.dogear
	local bottom = view.back.y + size
	if my < bottom - n or my > bottom then return nil end
	if can_back and mx >= view.back.x and mx <= view.back.x + n then return -1 end
	if can_on and mx >= view.front.x + size - n and mx <= view.front.x + size then return 1 end
end

local function draw_corner( corner )
	local size = view.size
	if cur.def.round then
		local w = cur.look.curl
		if corner > 0 then
			D.image( view.front.x + ( size - w ) / 2, view.front.y + size - 14, QUIRE_CURL_IMAGE, 17 )
		else
			D.image( view.back.x + ( size - w ) / 2, view.back.y, QUIRE_CURL_UP_IMAGE, 17 )
		end
		hover_text = ( corner < 0 and "Flip the leaf back down" or "Flip the leaf up" ) .. ": click, or drag its edge"
		return
	end
	local n = cur.look.dogear
	D.image( corner < 0 and view.back.x or view.front.x + size - n, view.back.y + size - n, book_dogear_image( cur.def, corner > 0 ), 17 )
	hover_text = ( corner < 0 and "Turn back" or "Turn forward" ) .. ": click, or drag the corner"
end

-- the books the witch carries, by size: the one open in gold, the others to switch to
local function draw_book_tabs( x, y, width, carried )
	local buttons = {}
	local keys = {}
	for i, key in ipairs( BOOK_SHELF ) do
		if carried[key] then
			local open = key == cur.key
			buttons[#buttons + 1] = { label = open and BOOKS[key].name or ( "[" .. BOOKS[key].name .. "]" ), color = open and GOLD_COLOR or GREY,
				id = not open and BUTTON.BOOK + i or nil }
			keys[#buttons] = key
		end
	end
	if GRIMOIRE and not cur.def.test then
		buttons[#buttons + 1] = { label = wiki and "[My Seals]" or "[Grimoire]", color = GOLD_COLOR, id = BUTTON.WIKI }
		keys[#buttons] = "wiki"
	end
	local clicked, below = button_rows( x, y, width, buttons )
	if turning() then clicked = nil end
	return clicked and keys[clicked], below
end

-- Ask Noita which button is under the real pointer before trusting the pen coordinates.
-- Otherwise the very click needed to calibrate the pen could close the book or draw on it.
function M.draw_header( carried, clicked )
	D.begin( gui, press_at )
	-- the names over the book: the books the witch carries, the grimoire; recalibration on the right
	local recalibrate = "[Calibrate mouse]"
	local recal_w = D.text_width( recalibrate )
	local switch, head_below = draw_book_tabs( view.head.x, view.head.y, view.head.w - ( view.def.round and 0 or recal_w + 10 ), carried )
	local recal_x, recal_y = view.head.x + view.head.w - recal_w, view.head.y
	if view.def.round then recal_x, recal_y = view.head.x, head_below + 2 end
	GuiColorSetForNextWidget( gui, 0.6, 0.6, 0.6, 1 )
	if D.button( BUTTON.RECALIBRATE, recal_x, recal_y, recalibrate, 20, clicked ) and not turning() then
		M.start()
	end
	return switch
end

-- Keep related controls together when the turn buttons leave room for only half the hint.
local function control_hints()
	local close = book_open_key_hint() .. " - close"
	if wiki then
		return { ( full_grimoire() or cur.def.test ) and "LMB on a page - make it active" or "Study and redraw the seals", close }
	elseif cur.eraser_selected then
		return { "LMB - erase", "click an ink to draw", close }
	elseif cur.marker_selected then
		return { "LMB - circle a sign to name it", "click an ink to draw", close }
	elseif book_compass_held() then
		return { "Drag out to set the compass", "then draw along its circle" }
	elseif book_line_held() then
		return { "Press where the line begins", "drag to where it ends" }
	end
	return { "LMB - draw, RMB - erase", book_compass_key_name() .. " - compass", book_line_key_name() .. " - line", close }
end

-- 'menu_click': the click closed the Mark menu (book_marks.lua) - an ink under it is picked still
local function draw_book( mx, my, clicked, switch, menu_click )
	local size = view.size
	hover_entry, hover_text, hover_seal, K.doubt_at = nil, nil, nil, nil
	local top = math.min( view.head.y, view.cover.y )
	if cur.def.test then top = math.min( top, draw_test_head( view.head.x, view.head.y, view.head.w ) ) end

	-- the cover (the quire's case, its strap swinging under it) and the pages' edges
	opening_age = opening_age + 1
	D.backdrop( view.screen_w, view.screen_h, D.open_fade( opening_age ) )
	D.image( view.cover.x, view.cover.y, book_cover_image( cur.def ), 45 )
	if cur.def.round then
		if #flips > 0 and not strap_flipping then QuireStrap.jolt( 0.8, -1.2 ) end
		strap_flipping = #flips > 0
		local vx, vy = witch_speed()
		QuireStrap.update( cur.def, view.cover.x, view.cover.y, vx, vy, mx, my )
		QuireStrap.draw()
	end
	draw_page_stacks()
	if #flips > 0 then
		draw_flips()
	else
		local back, front = spread_faces( cur.spread )
		draw_page( back, view.back, mx, my )
		draw_page( front, view.front, mx, my )
	end
	local corner = corner_at( mx, my )
	if corner then draw_corner( corner ) end
	draw_ribbon_end( mx, my, clicked )
	local left, right = view.panel.x - 4, view.right + 4
	if not wiki then left = draw_ink_panel( mx, my, clicked or menu_click ) end
	-- the Test Book: what the seals on view do, beside their pages
	if cur.def.test then
		local lw = math.min( NOTES_WIDTH, view.cover.x - 14 )
		local rw = math.min( NOTES_WIDTH, view.screen_w - view.right - 14 )
		left, right = math.min( left, view.cover.x - 10 - lw ), view.right + 8 + rw + 2
		if not turning() then
			local back, front = spread_faces( cur.spread )
			draw_test_notes( back, view.cover.x - 8 - lw, lw )
			draw_test_notes( front, view.right + 8, rw )
		end
	end
	if not wiki and not turning() and ( cur.eraser_selected or InputIsMouseButtonDown( MOUSE_RIGHT ) ) then
		local back, front = spread_faces( cur.spread )
		local pos = back == cur.edit_face and view.back or front == cur.edit_face and view.front
		if pos and over_page( pos, mx, my ) then
			D.image( mx - ERASER_RADIUS - 1, my - ERASER_RADIUS - 1, NOTEBOOK_ERASER_IMAGE, 18,
				NOTE_COLOR, 0.8, 1 / NOTEBOOK_BRUSH_RES )
		end
	end
	if not wiki then draw_marking( mx, my ) end

	-- turning the pages, what to do, the ink, what is under the mouse
	local foot = view.foot
	local can_back, can_on = cur.spread > 1, cur.spread < last_spread()
	local turn_back, turn_on = book_turn_keys()
	local back_name, on_name = book_key_name( turn_back ), book_key_name( turn_on )
	local back_label, on_label = "< [" .. back_name .. "]", "[" .. on_name .. "] >"
	if cur.def.round then
		back_label, on_label = "[" .. back_name .. "] Flip down", "[" .. on_name .. "] Flip up"
		if D.text_width( back_label ) + 12 + D.text_width( on_label ) > foot.w then
			back_label, on_label = "[" .. back_name .. "] Down", "[" .. on_name .. "] Up"
		end
	end
	if foot.grouped then D.text( foot.x, foot.y - 12, "Pages", GREY ) end
	GuiColorSetForNextWidget( gui, GREY[1], GREY[2], GREY[3], can_back and 1 or 0.35 )
	if D.button( BUTTON.BACK, foot.x, foot.y, back_label ) and can_back then turn_pages( -1 ) end
	GuiColorSetForNextWidget( gui, GREY[1], GREY[2], GREY[3], can_on and 1 or 0.35 )
	local on_x = foot.grouped and foot.x + D.text_width( back_label ) + 12
		or foot.x + foot.w - D.text_width( on_label )
	if D.button( BUTTON.ON, on_x, foot.y, on_label ) and can_on then turn_pages( 1 ) end
	local hints = control_hints()
	local y = foot.y + 12
	if foot.row then
		-- A remapped key can be much wider than A or D.
		local hint = table.concat( hints, ", " )
		local margin = math.max( D.text_width( back_label ), D.text_width( on_label ) ) + 8
		if wiki and D.text_width( hint ) > foot.w - 2 * margin then
			-- The rows below belong to section buttons and the hovered seal's description.
			hint = ( ( full_grimoire() or cur.def.test ) and "LMB - activate page" or "Study and copy seals" ) .. ", " .. hints[2]
		end
		if D.text_width( hint ) <= foot.w - 2 * margin then
			D.centered( foot.x, foot.w, foot.y, hint, nil, 2 * margin )
		else
			D.centered( foot.x, foot.w, foot.y, hints[1], nil, 2 * margin )
			D.centered( foot.x, foot.w, y, table.concat( hints, ", ", 2 ) )
			y = y + 11
		end
	else
		-- A key and its action should always share a line in the quire's narrow column.
		local line = hints[1]
		for i = 2, #hints do
			local next_line = line .. ", " .. hints[i]
			if D.text_width( next_line ) > foot.w then
				D.text( foot.x, y, line, GREY )
				y, line = y + 10, hints[i]
			else
				line = next_line
			end
		end
		D.text( foot.x, y, line, GREY )
		y = y + 12
	end
	local bottom
	if wiki then
		bottom = ( cur.def.test and draw_test_footer or draw_wiki_footer )( foot.x, y + 2, foot.w ) + 4
		if cur.def.test and note then bottom = paragraph( foot.x, bottom, foot.w, note.text, GOLD_COLOR ) end
	else
		y = draw_ink_warning( foot.x, y, foot.w )
		if note then
			y = paragraph( foot.x, y, foot.w, note.text, GOLD_COLOR )
		elseif hover_seal then
			local w = math.min( NOTES_WIDTH, view.screen_w - view.right - 14 )
			y = draw_seal_notes( foot.x, y, foot.w, hover_seal, w >= 80 and { x = view.right + 8, y = view.back.y, w = w } or nil )
		elseif hover_text then
			y = math.max( y, paragraph( foot.x, view.labels and view.head.y + 44 or y, foot.w, hover_text, LIGHT_TEXT ) )
		end
		bottom = math.max( foot.y + 36, y + 2 )
	end

	notebook_box = { x0 = left, y0 = top - 2, x1 = right,
		y1 = math.max( bottom, view.cover.y + ( view.cover.h or size + 2 * cur.def.margin ) ) }

	if switch == "wiki" then
		toggle_wiki()
	elseif switch then
		put_away()
		open_book( switch )
	end
end

---- the game's calls ----

-- For the offline tests: where the open book lies (the layout) and which of its faces on view, "back" or "front", is
-- the blank page
function notebook_view()
	if not is_open or not view then return nil end
	local back, front = spread_faces( cur.spread )
	return view, ( not wiki and ( back == blank_page() or back == last_blank_page() ) and "back" )
		or ( not wiki and ( front == blank_page() or front == last_blank_page() ) and "front" ) or nil
end

-- For the offline tests: what the book says under it now (a seal that failed: why), or nil
function notebook_result()
	return result and result.text
end

function notebook_on_player_spawned( player )
	shown_binds = {}
	if is_open then close_notebook( nil ) elseif frozen_player then release_controls( nil ) end
	BookWheel.reset()
	-- A save made while an older version's book was open has no component
	-- marker. Keep its old spawn recovery once, only on existing book saves.
	local migrated = "witch_notebook_tagged_controls"
	if not GameHasFlagRun( migrated ) then
		GameAddFlagRun( migrated )
		if GameHasFlagRun( BOOK_GIVEN_FLAG ) and GlobalsGetValue( BOOK_OPEN_VAR, "" ) ~= "" then
			local controls = EntityGetFirstComponentIncludingDisabled( player, "ControlsComponent" )
			if controls then ComponentSetValue2( controls, "enabled", true ) end
		end
	end
	set_controls_enabled( player, true )
	-- every run starts with the Spellbook
	if not GameHasFlagRun( BOOK_GIVEN_FLAG ) then
		GameAddFlagRun( BOOK_GIVEN_FLAG )
		book_set_owned( "book" )
		local x, y = EntityGetTransform( player )
		GamePickUpInventoryItem( player, EntityLoad( BOOKS.book.entity, x, y ), false )
	end
	-- while the mod is made: the other two books lie beside the witch
	books_spawn_for_testing( player )
	BookReading.prepare() -- what reading seals takes, made in the background before the first one
end

-- Esc opens the pause menu (mods can't prevent that), it also closes the book
function notebook_on_pause()
	if BookWheel.current then release_controls( get_player() ) end
	BookWheel.reset()
	if is_open then close_notebook( get_player() ) end
end

local function any_key( keys, except )
	for _, key in ipairs( keys ) do
		if key ~= except and InputIsKeyJustDown( key ) then return true end
	end
	return false
end

-- the pages seen with the book open are no longer new
local function mark_seen()
	if wiki or turning() then return end
	local back, front = spread_faces( cur.spread )
	for _, face in ipairs( { back, front } ) do
		local i = face - cur.def.intro
		local seal = face > 0 and cur.seals[i]
		if seal and seal.fresh == "1" then
			seal.seen_frames = ( seal.seen_frames or 0 ) + 1
			if seal.seen_frames > 90 then
				seal.fresh = ""
				GlobalsSetValue( S.seal_var( cur, i, "fresh" ), "" )
			end
		end
	end
end

function notebook_update()
	witch_notebook_frame()
	-- what the book reads goes on, open or shut (book_reading.lua)
	BookReading.step( is_open )
end

-- A changed layout moves the page out from under any pointer gesture still in progress.
local function reset_book_pointer()
	notebook_box, press_at, K.doubt_at = nil, nil, nil
	if K.menu then K.menu.rows = nil end
	if drag then
		drag.f.held, drag.f.back, cur.spread = nil, true, drag.f.from
		drag = nil
	end
	if is_drawing then end_stroke() end
	witch_notebook_finish_erase()
	cur.line_on, cur.erase_last_x, cur.erase_last_y = nil, nil, nil
	K.lasso, BookCompass.gesture, BookLine.gesture = nil, nil, nil
	wait_release = InputIsMouseButtonDown( MOUSE_LEFT ) or InputIsMouseButtonDown( MOUSE_RIGHT )
end

-- A closed book can be selected from without disturbing cur, the last spread, the pen or the order of the seals.
local function book_shortcuts( player, carried, open_key )
	if last_player ~= player then
		last_player = player
		if is_open and player ~= frozen_player then close_notebook( player ) end
		if player and player ~= frozen_player then set_controls_enabled( player, true ) end
	end
	local open_rmb = book_open_rmb()
	local wheel_key = book_wheel_key( open_key )
	local binds = open_key .. ( open_rmb and "+rmb" or "" ) .. "/" .. ( wheel_key or "-" )
	for key in pairs( carried ) do
		if shown_binds[key] ~= binds then
			name_book_items( load_book( key ) )
			shown_binds[key] = binds
		end
	end
	local requested = GlobalsGetValue( BOOK_OPEN_REQUEST_VAR, "" )
	if requested ~= "" then GlobalsSetValue( BOOK_OPEN_REQUEST_VAR, "" ) end
	local toggle = InputIsKeyJustDown( open_key ) and player and not book_undo_pressed()
	local wheel = BookWheel.current
	if wheel or ( wheel_key and InputIsKeyJustDown( wheel_key ) and not toggle and not is_open
		and ( not wait_release or player == frozen_player ) and not book_undo_pressed() ) then
		local key, item
		if player and not GameIsInventoryOpen() then key, item = held_book( player ) end
		if wheel and ( not key or not carried[key] or player ~= wheel.player or item ~= wheel.item or key ~= wheel.st.key
			or wheel_key ~= wheel.key or toggle or ( #wheel.entries > 0 and not wheel.st.def.test and not full_grimoire() ) ) then
			BookWheel.reset()
			release_controls( player )
			if not toggle then return end
		elseif not wheel and key and carried[key] then
			local controls = EntityGetFirstComponentIncludingDisabled( player, "ControlsComponent" )
			-- A button still down from closing the book is already ours. A fresh key press may open the wheel.
			if not controls or ( player ~= frozen_player and ComponentGetValue2( controls, "enabled" ) == false ) then return end
			local st = load_book( key )
			local entries = ( st.def.test or full_grimoire() ) and wiki_list( st ) or nil
			wheel = BookWheel.open( gui, player, item, st, wheel_key, entries, math.max( 0, st.def.intro - FRONT_PAGES ) )
			-- A grimoire seal chosen while testing can remain active after direct selection has been turned off.
			if not entries and st.active_wiki ~= "" then wheel.active_page = wiki_lookup( st, st.active_wiki ) end
		end
		if BookWheel.current then
			set_controls_enabled( player, false )
			local choice = BookWheel.step( gui )
			if choice then choose_page( wheel.st, choice.index or choice.page.key ) end
			if not BookWheel.current then release_controls( player ) end
			return
		end
	end
	if toggle then
		if is_open then
			close_notebook( player )
		else
			local key = book_to_open( player, carried )
			if key then open_notebook( key, player ) end
		end
	elseif player and open_rmb and not is_open and not wait_release and not GameIsInventoryOpen()
		and InputIsMouseButtonJustDown( MOUSE_RIGHT ) then
		local key = book_to_open( player, carried, true )
		if key then open_notebook( key, player ) end
	elseif requested ~= "" and player and carried[requested] and not is_open then
		open_notebook( requested, player )
	end
	if wait_release then
		if not is_open then release_controls( player )
		elseif not InputIsMouseButtonDown( MOUSE_LEFT ) and not InputIsMouseButtonDown( MOUSE_RIGHT ) then wait_release = false end
	end
	if is_open then BookWheel.reset() else BookWheel.afterglow( gui, player, held_book ) end
end

-- the book this frame (notebook_update)
function witch_notebook_frame()
	gui = gui or GuiCreate()
	GuiStartFrame( gui )

	-- sheets picked up are pasted in, open or not
	paste_pending_sheets()

	local player = get_player()
	show_recharge( player )
	local carried, open_key = carried_books( player ), book_open_key()
	book_shortcuts( player, carried, open_key )
	if not is_open then return end
	if not player or GameIsInventoryOpen() or not carried[cur.key] then
		close_notebook( player )
		return
	end

	if not set_controls_enabled( player, false ) then close_notebook( player ); return end

	local sw, sh = GuiGetScreenDimensions( gui )
	if M.calibrating then
		BookDraw.begin( gui )
		BookDraw.set_scale( 1 )
		BookDraw.backdrop( sw, sh, 1 )
		local ended = M.calibrate( gui, sw, sh )
		if ended == "done" then
			wait_release = true -- the click on the cross doesn't start a line on the page
			is_drawing = false
		elseif ended == "cancelled" then
			wait_release = InputIsMouseButtonDown( MOUSE_LEFT )
		end
		return
	end
	-- the book is laid out in its own units and scaled to the gui: the screen it has is the gui's, divided
	local ui_scale = book_ui_scale( cur.def, sw, sh )
	BookDraw.set_scale( ui_scale )
	local vsw, vsh = sw / ui_scale, sh / ui_scale
	if view and ( view.screen_w ~= vsw or view.screen_h ~= vsh ) then reset_book_pointer() end
	view = cur.def.round and layout_quire( cur.def, vsw, vsh ) or layout_spread( cur.def, vsw, vsh )
	view.screen_w, view.screen_h = vsw, vsh
	P.begin( view.size )
	local size = view.size
	amounts = ink_amounts( player )
	if not is_drawing then pick_available_ink() end
	local ink = amounts[selected_ink] or 0
	local mx, my = M.position( sw, sh ) -- calibration uses the real GUI dimensions
	mx, my = mx / ui_scale, my / ui_scale -- the mouse in the book's units, where the pages are
	if InputIsMouseButtonJustDown( MOUSE_LEFT ) or ( not press_at and InputIsMouseButtonDown( MOUSE_LEFT ) ) then
		press_at = { mx, my }
	end
	local clicked = not wait_release and InputIsMouseButtonJustDown( MOUSE_LEFT )
	local switch = M.draw_header( carried, clicked )
	if clicked and press_at.button then clicked, wait_release = false, true end

	-- the menu of what circled lines are takes the click; the button held on doesn't draw or circle (book_marks.lua, by
	-- its global name: this function has no upvalues to spare); an ink clicked is picked still (draw_book)
	local menu_click = false
	if BookMarks.menu and clicked then
		BookMarks.click( mx, my )
		clicked, wait_release, menu_click = false, true, true
	elseif BookMarks.menu and InputIsMouseButtonJustDown( MOUSE_RIGHT ) then
		BookMarks.menu, wait_release = nil, true -- RMB closes it, erasing nothing
	elseif clicked and BookMarks.doubt_click( mx, my ) then
		clicked, wait_release = false, true -- [Mark] by the lines a seal failed on: the menu of their readings
	end

	if notebook_box and clicked then
		local b = notebook_box
		if mx < b.x0 or my < b.y0 or mx > b.x1 or my > b.y1 then
			close_notebook( player )
			return
		end
	end

	-- Undo wins a shared binding. A key assigned to open the book closes it instead of turning a page.
	if book_undo_pressed() then
		witch_notebook_undo()
	else
		local turn_back, turn_on = book_turn_keys()
		if any_key( { turn_back, KEY_LEFT }, open_key ) or InputIsMouseButtonJustDown( WHEEL_UP ) then turn_pages( -1 ) end
		if any_key( { turn_on, KEY_RIGHT }, open_key ) or InputIsMouseButtonJustDown( WHEEL_DOWN ) then turn_pages( 1 ) end
	end
	if tear then
		tear.frames = tear.frames - 1
		if tear.frames <= 0 then tear = nil end
	end
	if note then
		note.frames = note.frames - 1
		if note.frames <= 0 then note = nil end
	end
	update_flips()
	mark_seen()

	-- a page's turned-up corner: held, the page follows the mouse; a click turns it
	if drag then update_drag( mx, my ) end
	local corner = corner_at( mx, my )
	if clicked and corner then
		grab_corner( corner, mx, my )
		clicked = false
	end

	-- a click on a seal's page makes it active
	local back, front = spread_faces( cur.spread )
	if clicked and not turning() then
		for _, face in ipairs( { back, front } ) do
			local pos = face == back and view.back or view.front
			if face > 0 and over_page( pos, mx, my ) then
				local entry = wiki_entry( face )
				if entry then
					if full_grimoire() or cur.def.test then
						choose_page( cur, entry.key )
					else
						note = { text = entry.resonance and "A resonance you found: draw it again on a blank page to cast it."
							or "A learned seal: redraw it on a blank page - the book will recognize it and cast it.", frames = NOTE_FRAMES }
					end
				elseif not wiki and cur.seals[face - cur.def.intro] and cur.seals[face - cur.def.intro].draft ~= "1" then
					choose_seal( face - cur.def.intro )
				end
			end
		end
	end

	-- a line drawn or erased on from a drawn seal's page opens it
	witch_notebook_line_on_seal( mx, my )

	-- Any unfinished page can take more ink. Select it when drawing or erasing on that face (the compass or a straight
	-- line at work keeps its page, the mouse may go anywhere round it).
	if not wiki and not wait_release and not turning() and not is_drawing and not BookMarks.lasso and not BookMarks.menu and not BookCompass.gesture
		and not BookLine.gesture then
		if InputIsMouseButtonDown( MOUSE_LEFT ) or InputIsMouseButtonDown( MOUSE_RIGHT ) then
			if editable_page( back ) and drawable( mx - view.back.x, my - view.back.y ) then select_edit_page( back )
			elseif editable_page( front ) and drawable( mx - view.front.x, my - view.front.y ) then select_edit_page( front ) end
		elseif back ~= cur.edit_face and front ~= cur.edit_face then
			select_edit_page( editable_page( front ) and front or back )
		end
	end
	local edit_pos = not wiki and editable_page( cur.edit_face ) == cur.edit
		and ( ( back == cur.edit_face and view.back ) or ( front == cur.edit_face and view.front ) )
	if not edit_pos then witch_notebook_finish_erase() end
	if result then
		-- the message fades; the drawing remains for correction
		result.frames = result.frames - 1
		if result.frames <= 0 then result = nil end
	end
	if BookMarks.lasso and ( turning() or not edit_pos or BookMarks.lasso.page ~= cur.edit ) then BookMarks.lasso = nil end
	if edit_pos and not turning() then
		local x, y = mx - edit_pos.x, my - edit_pos.y
		local inside = drawable( x, y )
		local erase_down = InputIsMouseButtonDown( MOUSE_RIGHT ) or ( cur.eraser_selected and InputIsMouseButtonDown( MOUSE_LEFT ) )
		if BookMarks.menu then
			-- what circled lines are is being picked: the page waits
			if is_drawing then end_stroke() end
		elseif BookMarks.lasso or ( cur.marker_selected and InputIsMouseButtonDown( MOUSE_LEFT ) and inside and not wait_release ) then
			-- "Mark": a lasso round lines the book misreads
			if is_drawing then end_stroke() end
			if not BookMarks.lasso then witch_notebook_finish_erase() end
			BookMarks.lasso_at( cur.edit, cur.edit_face, x, y, InputIsMouseButtonDown( MOUSE_LEFT ) )
		elseif erase_down and inside and not wait_release then
			if is_drawing then end_stroke() end
			witch_notebook_erase_at( x, y, cur.erase_last_x, cur.erase_last_y )
			cur.erase_last_x, cur.erase_last_y = x, y
		else
			cur.erase_last_x, cur.erase_last_y = nil, nil
			witch_notebook_finish_erase()
			witch_notebook_pen( x, y, inside, ink, player )
		end
	end

	draw_book( mx, my, clicked, switch, menu_click )
	if not InputIsMouseButtonDown( MOUSE_LEFT ) then press_at = nil end
end
