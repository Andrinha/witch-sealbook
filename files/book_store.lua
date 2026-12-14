-- A book's pages as the run keeps them: in the run's globals (books.lua book_var), saved with the world. The state of
-- a book, which notebook.lua works on:
--   key, def (books.lua BOOKS), look (book_gfx.lua BOOK_LOOKS)
--   seals: the finished pages and the unfinished drafts (draft = "1", reading = "1" while the book reads it:
--          book_reading.lua), a page each - what SEAL_FIELDS names
--   blank, blank_next: the pair of empty pages after them; edit, edit_face: the page being drawn on
--   active, active_wiki: the seal the book casts; spread, own_spread, wiki_spread: where it lies open
-- Strokes are kept as text (strokes.lua), their inks and marks beside them; a sheet's page keeps only its seal's key, its
-- drawing is the grimoire's.

BookStore = {}
local S = BookStore

-- A star is the one-based position on this book's wheel, or "" for no star. It travels with the
-- page when an earlier one is torn out. Grimoire pages are shared, so their stars live on the book.
local SEAL_FIELDS = { "spell", "name", "quality", "color", "strokes", "inks", "marks", "sheet", "tier", "fresh", "draft",
	"reading", "keep_selection", "starred" }
local shelf = {}        -- the witch's books: key -> state
local wiki_strokes = {} -- lighter copies of the grimoire's pages, made when first shown

function S.seal_var( st, i, field ) return book_var( st.key, "seal_" .. i .. "_" .. field ) end

-- Inserting a sheet moves both blanks. Tearing out a page can also move an existing draft.
function S.relocate_edit( st )
	local start = st.def.intro
	if st.edit == st.blank then st.edit_face = start + #st.seals + 1
	elseif st.edit == st.blank_next then st.edit_face = start + #st.seals + 2
	else
		for i, page in ipairs( st.seals ) do
			if page == st.edit then st.edit_face = start + i break end
		end
	end
end

-- Fill the four compass points before the diagonals. Reuse holes without moving the other seals.
local STAR_ORDER = { 1, 3, 5, 7, 2, 4, 6, 8 }
S.WHEEL_SIZE = #STAR_ORDER

local function free_slot( used )
	local start = 0
	while true do
		for _, i in ipairs( STAR_ORDER ) do
			if not used[start + i] then return start + i end
		end
		start = start + S.WHEEL_SIZE
	end
end

local function save_star( st, i, slot )
	local value = slot and tostring( slot ) or ""
	st.seals[i].starred = value
	GlobalsSetValue( S.seal_var( st, i, "starred" ), value )
end

local function save_wiki_stars( st )
	local saved = {}
	for key, pos in pairs( st.wiki_stars ) do saved[#saved + 1] = key .. "=" .. pos end
	table.sort( saved )
	GlobalsSetValue( book_var( st.key, "wiki_stars" ), table.concat( saved, "," ) )
end

local function load_stars( st )
	local used, pending = {}, {}
	st.wiki_stars = {}
	for key, value in GlobalsGetValue( book_var( st.key, "wiki_stars" ), "" ):gmatch( "([^,=]+)=(%d+)" ) do
		local slot = tonumber( value )
		if slot > 0 and not st.wiki_stars[key] then
			if used[slot] then pending[#pending + 1] = key
			else st.wiki_stars[key], used[slot] = slot, true end
		end
	end
	-- The first wheel saved every star as "1". Honor existing positions first, then give any
	-- duplicate stars their own permanent places in page order, even while a page is being edited.
	for i, page in ipairs( st.seals ) do
		local slot = tonumber( page.starred )
		if slot and slot > 0 and slot % 1 == 0 then
			if used[slot] then pending[#pending + 1] = i else used[slot] = true end
		else
			page.starred = ""
		end
	end
	local moved = false
	for _, id in ipairs( pending ) do
		if type( id ) == "number" or not st.wiki_stars[id] then
			local slot = free_slot( used )
			used[slot] = true
			if type( id ) == "number" then save_star( st, id, slot )
			else st.wiki_stars[id], moved = slot, true end
		end
	end
	if moved then save_wiki_stars( st ) end
end

-- A number identifies a drawn or pasted page. A string identifies a Grimoire entry, including
-- discoveries. Keep reserving the latter's places when direct Grimoire selection is switched off.
function S.star_slot( st, id )
	if type( id ) == "string" then return st.wiki_stars[id] end
	return tonumber( st.seals[id].starred )
end

function S.toggle_star( st, id )
	local slot
	if not S.star_slot( st, id ) then
		local used = {}
		for _, page in ipairs( st.seals ) do
			local pos = tonumber( page.starred )
			if pos then used[pos] = true end
		end
		for _, pos in pairs( st.wiki_stars ) do used[pos] = true end
		slot = free_slot( used )
	end
	if type( id ) == "number" then
		save_star( st, id, slot )
	else
		st.wiki_stars[id] = slot
		save_wiki_stars( st )
	end
	return slot
end

-- a page of the grimoire, or of the Test Book (test_book.lua): its drawing in SEAL_PAGE_SIZE units
function S.entry_strokes( entry )
	return entry.test and TestBook.strokes( entry ) or grimoire_strokes( entry )
end

-- the grimoire's page (SEAL_PAGE_SIZE units), a lighter copy made when first shown
function S.wiki_page_strokes( entry )
	local cached = wiki_strokes[entry.key]
	if not cached then
		cached = strokes_even( S.entry_strokes( entry ), 1.45 )
		wiki_strokes[entry.key] = cached
	end
	return cached
end

-- An unfinished drawing stays on the page when the book is closed, and is saved with the run
function S.save_page( st )
	GlobalsSetValue( book_var( st.key, "page" ), strokes_encode( st.blank.strokes ) )
	GlobalsSetValue( book_var( st.key, "page_inks" ), strokes_encode_inks( st.blank.strokes ) )
	GlobalsSetValue( book_var( st.key, "page_marks" ), strokes_encode_marks( st.blank.strokes ) )
	GlobalsSetValue( book_var( st.key, "page_failed" ), st.blank.failed and "1" or "" )
	GlobalsSetValue( book_var( st.key, "page_2" ), strokes_encode( st.blank_next.strokes ) )
	GlobalsSetValue( book_var( st.key, "page_2_inks" ), strokes_encode_inks( st.blank_next.strokes ) )
	GlobalsSetValue( book_var( st.key, "page_2_marks" ), strokes_encode_marks( st.blank_next.strokes ) )
end

function S.save_seal( st, i )
	for _, field in ipairs( SEAL_FIELDS ) do
		local value = st.seals[i] and st.seals[i][field] or ""
		if field == "strokes" and st.seals[i] then value = st.seals[i].sheet ~= "" and "" or strokes_encode( value ) end
		if field == "inks" and st.seals[i] and st.seals[i].sheet == "" then value = strokes_encode_inks( st.seals[i].strokes ) end
		if field == "marks" and st.seals[i] then value = st.seals[i].sheet ~= "" and "" or strokes_encode_marks( st.seals[i].strokes ) end
		GlobalsSetValue( S.seal_var( st, i, field ), tostring( value ) )
	end
end

-- a pasted sheet's drawing is its grimoire page's
function S.load_seal_strokes( seal )
	local entry = seal.sheet ~= "" and GRIMOIRE_BY_KEY and GRIMOIRE_BY_KEY[seal.sheet]
	if entry then
		seal.strokes = S.wiki_page_strokes( entry )
	else
		seal.strokes = strokes_decode( seal.strokes, seal.inks, seal.marks )
		if seal.sheet == "" then seal.inks = strokes_encode_inks( seal.strokes ) end
	end
end

-- The book 'key' as the run has it; loaded once
function S.load( key )
	if shelf[key] then return shelf[key] end
	local st = { key = key, def = BOOKS[key], look = BOOK_LOOKS[key], seals = {} }
	local function page_strokes( name )
		return strokes_decode( GlobalsGetValue( book_var( key, name ), "" ), GlobalsGetValue( book_var( key, name .. "_inks" ), "" ),
			GlobalsGetValue( book_var( key, name .. "_marks" ), "" ) )
	end
	st.blank = { strokes = page_strokes( "page" ) }
	-- Older saves have no failure flag; a closed ring left on the blank page was a failed attempt.
	st.blank.failed = #st.blank.strokes > 0 and ( GlobalsGetValue( book_var( key, "page_failed" ), "" ) == "1" or seal_ring_closed( st.blank.strokes ) )
	st.blank.point_count = 0
	for _, stroke in ipairs( st.blank.strokes ) do st.blank.point_count = st.blank.point_count + #stroke end
	st.blank_next = { strokes = page_strokes( "page_2" ), point_count = 0, failed = false }
	for _, stroke in ipairs( st.blank_next.strokes ) do st.blank_next.point_count = st.blank_next.point_count + #stroke end
	st.blank_next.failed = st.blank_next.point_count > 0 and seal_ring_closed( st.blank_next.strokes )
	-- Until 2026-10-21 a seal awakening on an earlier page (one edited again) set the count of pages to its own: the pages
	-- after it were lost to the next session, but kept. A page past the count with anything on it - a seal, a sheet, a
	-- draft (even an empty one: the pages after it may hold seals) - is one of them, up to the last that holds something;
	-- a page torn out is emptied.
	local count = tonumber( GlobalsGetValue( book_var( key, "seals" ), "0" ) ) or 0
	local function has( i, fields )
		for _, field in ipairs( fields ) do
			if GlobalsGetValue( S.seal_var( st, i, field ), "" ) ~= "" then return true end
		end
		return false
	end
	local last, n = count, count + 1
	while has( n, { "spell", "strokes", "sheet", "draft" } ) do
		if has( n, { "spell", "strokes", "sheet" } ) then last = n end
		n = n + 1
	end
	if last > count then
		count = last
		GlobalsSetValue( book_var( key, "seals" ), tostring( count ) )
	end
	for i = 1, count do
		local seal = {}
		for _, field in ipairs( SEAL_FIELDS ) do seal[field] = GlobalsGetValue( S.seal_var( st, i, field ), "" ) end
		if seal.spell ~= "" then seal.color = spell_display_element( parse_spell_data( seal.spell ) ) end
		S.load_seal_strokes( seal )
		if seal.draft == "1" then
			seal.point_count = 0
			for _, stroke in ipairs( seal.strokes ) do seal.point_count = seal.point_count + #stroke end
			seal.failed = seal_ring_closed( seal.strokes )
		end
		st.seals[i] = seal
	end
	load_stars( st )
	-- Unfinished pages saved with the run become a pair of drafts, leaving the next pair ready to draw on.
	if #st.blank.strokes > 0 or #st.blank_next.strokes > 0 then
		local i = #st.seals + 1
		for j, page in ipairs( { st.blank, st.blank_next } ) do
			page.draft, page.sheet = "1", ""
			st.seals[i + j - 1] = page
			S.save_seal( st, i + j - 1 )
		end
		GlobalsSetValue( book_var( key, "seals" ), tostring( i + 1 ) )
		local edited = #st.blank.strokes > 0 and i or i + 1
		st.blank = { strokes = {}, point_count = 0, failed = false }
		st.blank_next = { strokes = {}, point_count = 0, failed = false }
		GlobalsSetValue( book_var( key, "page" ), "" )
		for _, name in ipairs( { "page_inks", "page_marks", "page_failed", "page_2", "page_2_inks", "page_2_marks" } ) do
			GlobalsSetValue( book_var( key, name ), "" )
		end
		st.edit, st.edit_face = st.seals[edited], st.def.intro + edited
	else
		st.edit, st.edit_face = st.blank, st.def.intro + #st.seals + 1
	end
	st.active = tonumber( GlobalsGetValue( book_var( key, "active" ), "0" ) ) or 0
	st.active_wiki = GlobalsGetValue( book_var( key, "active_wiki" ), "" )
	st.spread = tonumber( GlobalsGetValue( book_var( key, "spread" ), "1" ) ) or 1
	st.own_spread, st.wiki_spread = st.spread, 1
	shelf[key] = st
	return st
end
