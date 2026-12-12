-- Point to a seal in the book in hand. Only the release (or a deliberate click) hands a page back to
-- notebook.lua. While pointing, the active page and its ribbon stay put.
BookWheel = {}
local W = BookWheel
local Draw = BookWheelDraw
local COUNT = BookStore.WHEEL_SIZE
local TAU = 2 * math.pi
local ARC = TAU / COUNT
local TURN_RADIUS = 32
local closing

local function ready( page )
	return page and page.draft ~= "1" and page.reading ~= "1" and page.spell and page.spell ~= ""
end

local DIRECTIONS = { "top", "top right", "right", "bottom right", "bottom", "bottom left", "left", "top left" }

-- A click on the star or a middle-click on the open page changes only its place on the wheel.
function W.page_star( st, id, label, mx, my, over, enabled )
	if type( id ) == "number" and not ready( st.seals[id] ) then return end
	local x, y = label.x, label.y
	local hot = enabled and mx >= x - 2 and mx < x + 15 and my >= y - 2 and my < y + 12
	local clicked = ( hot and InputIsMouseButtonJustDown( 1 ) ) or ( enabled and over and InputIsMouseButtonJustDown( 3 ) )
	if clicked then BookStore.toggle_star( st, id ) end
	Draw.page_star( x, y, BookStore.star_slot( st, id ), hot )
	return clicked, hot
end

local function still_here( w, slot )
	return w.st.seals[slot.index] == slot.page and ready( slot.page )
end

local function sound( w, event )
	if GamePlaySound then
		local x, y = EntityGetTransform( w.player )
		GamePlaySound( "data/audio/Desktop/ui.bank", "ui/" .. event, x, y )
	end
end

-- Leave an empty direction empty. The Test Book has thousands of entries, so only make slots for
-- the eight on view. Its pages are already in order and don't need stars.
local function show_group( w, group )
	w.group, w.focus, w.active, w.turned = group, nil, nil, w.age
	w.slots = w.rings[group] and w.rings[group].slots or {}
	for i = 1, COUNT do
		if w.st.def.test then
			local pos = ( group - 1 ) * COUNT + i
			if w.entries[pos] then w.slots[i] = { page = w.entries[pos], number = pos } end
		end
		local slot = w.slots[i]
		if slot then
			local angle = ( i - 1 ) * ARC - math.pi / 2
			slot.dx, slot.dy, slot.light = math.cos( angle ), math.sin( angle ), 0
			if slot.page == w.active_page then w.active = i end
		end
	end
end

-- Take a snapshot before the first frame. Finishing a reading or picking up a sheet can't change
-- what is under the pointer. Skip entirely empty rings, keeping each remaining seal's direction.
local function favorites( st, entries, offset )
	local w = { st = st, entries = entries or {}, active_page = st.seals[st.active], count = 0, rings = {} }
	local by_number = {}
	local function add( pos, page, index, number )
		local ring = math.ceil( pos / COUNT )
		local row = by_number[ring]
		if not row then
			row = { number = ring, slots = {} }
			by_number[ring], w.rings[#w.rings + 1] = row, row
		end
		row.slots[( pos - 1 ) % COUNT + 1] = { page = page, index = index, number = number }
		w.count = w.count + 1
	end
	for i, page in ipairs( st.seals ) do
		if ready( page ) then
			w.has_seals = true
			local pos = BookStore.star_slot( st, i )
			if pos then add( pos, page, i, offset + i ) end
		end
	end
	for i, entry in ipairs( w.entries ) do
		if entry.key == st.active_wiki then w.active_page = entry end
		local pos = BookStore.star_slot( st, entry.key )
		if pos then add( pos, entry, nil, i ) end
	end
	table.sort( w.rings, function( a, b ) return a.number < b.number end )
	w.groups = math.max( 1, #w.rings )
	return w
end

function W.star_message( st, id, entries )
	local pos = BookStore.star_slot( st, id )
	if not pos then return "Removed from favorites." end
	local ring = math.ceil( pos / COUNT )
	-- A ring reserved entirely by drafts or hidden Grimoire pages is absent from the counter.
	if ring > 1 then
		for i, row in ipairs( favorites( st, entries, 0 ).rings ) do
			if row.number == ring then ring = i break end
		end
	end
	return "Added to favorites. Ring " .. ring .. ", " .. DIRECTIONS[( pos - 1 ) % COUNT + 1] .. "."
end

function W.reset()
	W.current, closing = nil, nil
end

function W.open( gui, player, item, st, key, entries, offset )
	local w, group = nil, 1
	if st.def.test then
		w = { st = st, entries = entries, rings = {}, count = #entries }
		w.groups = math.max( 1, math.ceil( w.count / COUNT ) )
		w.active_page = TestBook.page( st.active_wiki )
		if w.active_page then group = math.ceil( w.active_page.index / COUNT ) end
	else
		w = favorites( st, entries, offset )
	end
	w.player, w.item, w.key = player, item, key
	w.age, w.sweep = 0, 0
	w.tick, w.turn_tick = -4, -4
	show_group( w, group )
	Draw.layout( w, gui )
	W.current, closing = w, nil
	return w
end

local function turn( w, by )
	w.previous, w.turn_by = w.slots, by
	show_group( w, ( w.group - 1 + by ) % w.groups + 1 )
end

local function reset_sweep( w )
	w.angle, w.sweep = nil, 0
end

-- Angles increase clockwise on screen. Take the short signed step across the atan2 seam so a
-- correction unwinds the trace. A flick across the center is a new bearing, even between frames.
local function trace( w, angle )
	local last = w.angle
	w.angle = angle
	if not last then return end
	local delta = ( angle - last + math.pi ) % TAU - math.pi
	if math.abs( delta ) > TAU / 3 + 1e-6 then w.sweep = 0 return end
	w.sweep = w.sweep + delta
	if math.abs( w.sweep ) >= TAU - 1e-6 then
		local by = w.sweep > 0 and 1 or -1
		w.sweep = w.sweep - by * TAU -- keep any overshoot for a second turn
		turn( w, by )
	end
end

-- Pointing works even on a short flick. Only a wider circle advances the wheel, including the
-- empty directions on a sparse ring. Returning to the middle abandons the unfinished turn.
local function pointing( w, mx, my )
	local x, y = mx - w.x, my - w.y
	local r2 = x * x + y * y
	local outside = r2 >= TURN_RADIUS * TURN_RADIUS
	if not outside then reset_sweep( w ) end
	local radius = w.focus and 17 or 22
	if r2 < radius * radius then return nil end
	local angle = math.atan2( y, x )
	if w.groups > 1 and outside then trace( w, angle ) end
	angle = angle + math.pi / 2
	-- A few degrees of slack keep a wavering hand on the same seal.
	if w.focus then
		local delta = ( angle - ( w.focus - 1 ) * ARC + math.pi ) % TAU - math.pi
		if math.abs( delta ) < ARC / 2 + 0.055 then return w.focus end
	end
	local i = math.floor( angle / ARC + 0.5 ) % COUNT + 1
	if w.slots[i] then return i end
end

local function move_focus( w, mx, my )
	local back, on = book_turn_keys()
	local function pressed( key ) return key ~= w.key and InputIsKeyJustDown( key ) end
	local by = ( pressed( back ) or pressed( 80 ) ) and -1 or ( pressed( on ) or pressed( 79 ) ) and 1
	if by then
		-- The page keys and the arrows also work without a mouse. A nudge of the mouse takes over again.
		reset_sweep( w )
		local i = w.focus or w.active or ( by > 0 and 0 or COUNT + 1 )
		repeat
			i = i + by
			if i < 1 or i > COUNT then
				if w.groups > 1 then turn( w, by ) end
				i = by > 0 and 1 or COUNT
			end
		until w.slots[i]
		w.mouse, w.mx, w.my = false, mx, my
		return i
	end
	local scroll = InputIsMouseButtonJustDown( 4 ) and -1 or InputIsMouseButtonJustDown( 5 ) and 1
	local focus = w.focus
	if scroll and w.groups > 1 then
		reset_sweep( w )
		turn( w, scroll )
		if not w.slots[focus] then focus = nil end
	end
	-- At a screen edge the center was pulled in from the cursor. A tap without aiming still changes nothing.
	if not w.mouse and ( ( mx - w.mx ) ^ 2 + ( my - w.my ) ^ 2 >= 16 ) then w.mouse = true end
	if w.mouse then return pointing( w, mx, my ) end
	return focus
end

local function same_screen( w, gui )
	local sw, sh = GuiGetScreenDimensions( gui )
	return sw == w.sw and sh == w.sh and w.requested == BookDraw.requested_scale()
end

function W.step( gui )
	local w = W.current
	if not same_screen( w, gui ) then W.reset() return end
	w.age = w.age + 1
	local cancel = InputIsMouseButtonJustDown( 2 ) or InputIsKeyJustDown( 41 )
	local finish = cancel or not InputIsKeyDown( w.key ) or InputIsMouseButtonJustDown( 1 )
	if not cancel and w.count > 0 then
		local group = w.group
		local mx, my = BookMouse.position( w.sw, w.sh )
		local focus = move_focus( w, mx / w.scale, my / w.scale )
		local turned = group ~= w.group
		if turned or focus ~= w.focus then
			w.focus, w.focused_at = focus, w.age
			-- A turn should still be heard just after hovering a seal. Fast scrolling can turn every frame.
			local last = turned and w.turn_tick or w.tick
			if not finish and ( turned or focus ) and w.age - last >= 4 then
				sound( w, turned and "button_click" or "button_select" )
				w.tick = w.age
				if turned then w.turn_tick = w.age end
			end
		end
	end
	-- Hit testing starts immediately, independently of the opening animation. Sample the release frame too.
	if finish then
		local choice = not cancel and w.slots[w.focus] or nil
		if choice and choice.index and not still_here( w, choice ) then choice = nil end
		W.current, closing, w.chosen = nil, w, choice
		if choice then sound( w, "item_equipped" ) end
		Draw.frame( w, gui, 0 )
		return choice
	end
	Draw.frame( w, gui )
end

-- The ink fades for a few frames. Input is already back in the game and a new gesture can start at once.
function W.afterglow( gui, player, held_book )
	local w = closing
	if not w then return end
	w.fade = ( w.fade or 0 ) + 1
	if w.fade >= ( w.chosen and 26 or 7 ) or player ~= w.player or GameIsInventoryOpen() or not same_screen( w, gui ) then
		closing = nil
		return
	end
	local _, item = held_book( player )
	if item ~= w.item then closing = nil return end
	Draw.frame( w, gui, w.fade )
end
