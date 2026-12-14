-- The seal wheel: a brass compass on the starry blue endpaper of the Spellbook. A round leaf in the middle
-- shows the drawing under the pointer. The little ribbon marks what the book actually casts.
BookWheelDraw = {}
local W, D = BookWheelDraw, BookDraw
local PI, TAU = math.pi, 2 * math.pi
local abs, sqrt, floor = math.abs, math.sqrt, math.floor
local function path( name ) return BOOK_GFX .. "wheel_" .. name .. ".png" end
local FACE, LEAF, SOCKET, ENAMEL = path( "face" ), path( "leaf" ), path( "socket" ), path( "enamel" )
local STAR, BOOK, QUILL, LABEL = path( "star" ), path( "book" ), path( "quill" ), path( "label" )
local PIN, UNPINNED = path( "pin" ), path( "unpinned" )
local GUIDE, TIMER = path( "guide" ), path( "timer" )
local MARK, TOME_MARK = path( "mark" ), path( "tome_mark" )
local SMALL, LARGE = 42, 78 -- both fit a whole number of 3 x 2 stamps
local tiles, drops, prints = {}, {}, {}
local TRACE_STEPS, TRACE_RADIUS = 64, 106.5
local trace_pieces = {}

-- Cut the brass with a light edge facing up and a dark edge facing down.
local function brass( light )
	return 179 + 71 * light, 121 + 90 * light, 58 + 76 * light
end

-- One fine line for each of the eight petals. Leave enough plain blue around the ink and an
-- uninterrupted dark channel inside the brass rim for the trail of a turning gesture.
local function compass( x, y, hash )
	local u, v = x - 118, y - 118
	local r = sqrt( u * u + v * v )
	if r > 118 or r < 39 then return end
	local a = math.atan2( v, u )
	local t = abs( ( a + PI / 8 ) % ( PI / 4 ) - PI / 8 )
	local along, across = r * math.cos( t ), r * math.sin( t )
	local light = 0.38 - ( u + v * 1.5 ) / 360
	local point = abs( along - 111 ) * 0.68 + across
	if point < 4.7 then
		if point < 1.3 then return 255, 237, 174 end
		if point < 3 then return 68, 42, 44 end
		return brass( light + 0.24 )
	end
	if r > 112.6 then return 10, 6, 18, ( 118 - r ) * 32 end
	if r > 111.2 then return 37, 19, 28 end
	if r > 109.6 then return brass( light ) end
	if r > 104 then
		if abs( r - TRACE_RADIUS ) < 0.6 then return 78, 60, 63 end
		return 32, 24, 42
	end
	if r > 103 then return 112, 80, 57 end
	local petal = sqrt( ( along - 74 ) ^ 2 + across * across )
	local bead = abs( r - 94 ) + abs( across - 0.4142 * along )
	if bead < 2.5 then return brass( light - 0.12 ) end
	if abs( petal - 29.5 ) < 0.55 then return 92, 75, 74 end
	if abs( along - 79 ) + across < 2.5 then return 114, 94, 82 end
	local dust = hash( x, y, 701 )
	if dust > 0.998 then return 117, 101, 100 end
	local shade = ( 1 - abs( r - 77 ) / 32 ) * 6 + ( dust - 0.5 ) * 3
	if petal < 29 then shade = shade + 4 end
	return 21 + shade, 21 + shade, 42 + 1.2 * shade, 246
end

-- The plate for the name and the page.
local function label( x, y, hash )
	local u, v = abs( x - 118 ), abs( y - 16 )
	local edge = math.max( v, u + v - 96, u - 102 )
	if edge > 16 then return end
	if edge > 15 then return 27, 16, 25 end
	if edge > 14 then return brass( 0.88 - y / 30 ) end
	local gem = abs( u - 104 ) + v
	if gem < 2.5 then return brass( 0.6 ) end
	local d = hash( x, y, 31 ) * 4 + 0.035 * u
	return 27 + d, 20 + d, 34 + d
end

-- Cut a hairline circle into short arcs on one shared pixel grid. At run time even a nearly
-- complete turn costs at most 64 small stamps. No texture needs to be changed during play.
local function create_trace( make )
	for i = 0, TRACE_STEPS - 1 do
		local a = ( i + 0.5 ) * TAU / TRACE_STEPS
		local cx = floor( math.cos( a ) * TRACE_RADIUS + 0.5 )
		local cy = floor( math.sin( a ) * TRACE_RADIUS + 0.5 )
		local file = path( "arc_" .. i )
		trace_pieces[i] = { x = cx, y = cy, file = file }
		make( file, 15, 15, function( x, y )
			local u, v = cx + x - 7, cy + y - 7
			local distance = abs( sqrt( u * u + v * v ) - TRACE_RADIUS )
			if distance > 1.4 or floor( ( math.atan2( v, u ) % TAU ) * TRACE_STEPS / TAU ) ~= i then return end
			return 255, 215, 119, 255 * math.min( 1, 1.4 - distance )
		end, true )
	end
end

-- Little pen drawings in the scale of Noita's inventory icons.
local function sprite( make, file, rows, ink )
	make( file, #rows[1], #rows, function( x, y )
		local c = ink[rows[y + 1]:sub( x + 1, x + 1 )]
		if c then return c[1], c[2], c[3] end
	end, true )
end

local function create_dial( make, hash, paper )
	create_trace( make )
	make( FACE, 237, 237, function( x, y ) return compass( x, y, hash ) end )
	make( LABEL, 237, 33, function( x, y ) return label( x, y, hash ) end, true )
	make( GUIDE, 247, 15, function( x, y )
		-- Protect the hints from bright backgrounds without another hard frame.
		return 17, 10, 26, 219 * math.min( 1, ( 124 - abs( x - 123 ) ) / 18, ( 8 - abs( y - 7 ) ) / 4 )
	end )
	make( LEAF, 95, 95, function( x, y )
		local u, v = x - 47, y - 47
		local r = sqrt( u * u + v * v )
		local light = 0.45 - ( v + u * 0.6 ) / 93
		if r > 47.5 then return end
		if r > 46 then return 50, 26, 29 end
		if r > 44 then return brass( light ) end
		if r > 42 then return 82, 48, 40 end
		local red, green, blue = paper( x, y, 73, 95, true )
		local d = abs( r - 38 ) < 0.52 and 37 or 0
		return red - d, green - d * 1.3, blue - d * 1.25
	end, true )
	make( SOCKET, 47, 47, function( x, y )
		local u, v = x - 23, y - 23
		local r = sqrt( u * u + v * v )
		local light = 0.35 - ( u + v * 1.4 ) / 60
		if r > 23.5 then return end
		if r > 22.1 then return 18, 10, 25 end
		if r > 20.5 then return brass( light - 0.06 ) end
		if r > 19.5 then return 91, 56, 46 end
		return 21, 14, 33
	end, true )
	make( ENAMEL, 37, 37, function( x, y )
		local r = sqrt( ( x - 18 ) ^ 2 + ( y - 18 ) ^ 2 )
		if r < 18.1 then
			local v = 40 + ( 1 - r / 18 ) * 54 - y / 2 + 5 * hash( x, y, 33 )
			return v, v, v, 207
		end
	end, true )
	make( STAR, 13, 13, function( x, y )
		local u, v = abs( x - 6 ), abs( y - 6 )
		return 255, 255, 255, ( u * v == 0 or u + v < 4 ) and 255 or 0
	end )
	for _, file in ipairs( { MARK, TOME_MARK } ) do
		make( file, 11, 16, function( x, y )
			local dx = abs( x - 5 )
			if y > 10 + dx then return end
			if dx == 5 or y == 0 or y == 10 + dx then return 39, 19, 27 end
			if dx == 4 or y == 1 or dx + abs( y - 6 ) <= 2 then return 255, 214, 124 end
			if file == TOME_MARK then return 42, 139 - y * 3, 92 end
			return 224 - y * 4, 39, 49
		end, true )
	end
	local gilt = { ["#"] = { 66, 32, 29 }, G = { 255, 194, 59 }, P = { 255, 250, 172 } }
	sprite( make, PIN, {
		".....#.....", "....#P#....", "....#P#....", "####PPP####", "#PPPPPPPGG#", ".#GPPPPGG#.",
		"..#GPPGG#..", "..#GGGGG#..", ".#GGG#GGG#.", ".#G##.##G#.", ".##.....##.",
	}, gilt )
	sprite( make, UNPINNED, {
		".....G.....", "....G#G....", "....G#G....", "GGGG###GGGG", "G#########G", ".G#######G.",
		"..G#####G..", "..G#####G..", ".G###G###G.", ".G#GG.GG#G.", ".GG.....GG.",
	}, { ["#"] = { 43, 29, 28 }, G = { 207, 176, 116 } } )
	sprite( make, TIMER, { "GGGGG", "G...G", ".GPG.", "..P..", ".G.G.", "G.P.G", "GGGGG" }, gilt )
	-- Two copies of a drawing may cast quite differently. Set a drop of the dye into the lower right rim.
	for _, ink in ipairs( INKS ) do
		if ink.key ~= "ink" then
			local c = ink.liquid
			drops[ink.key] = path( "drop_" .. ink.key )
			sprite( make, drops[ink.key], {
				"....#....", "...#G#...", "...#G#...", "..#GIG#..", ".#GIPIG#.", ".#GPIII#.",
				"#GPIIIIG#", "#GIIIISG#", "#GISSSSG#", ".#GGGGG#.", "..#####..",
			}, { ["#"] = { 34, 15, 25 }, G = { 251, 199, 98 }, P = { 255, 250, 232 }, I = c,
				S = { c[1] * 0.6, c[2] * 0.6, c[3] * 0.6 } } )
		end
	end
	sprite( make, BOOK, {
		"....######.....######....", "..##PPPPPP##.##PPPPPP##..", ".#APPPPPPPPA#APPPPPPPPA#.",
		".#APIIIIIPPASAPPIIIIIPA#.", "#CAPPPPPPPPASAPPPPPPPPAC#", "#CAPIIPPIIPASAPPIIPPIIAC#",
		"#CAPPPPPPPPASAPPPPPPPPAC#", "#CAPIIIIPPPASAPPIIIIIPAC#", "#CAPPPPPPPPASAPPPPPPPPAC#",
		"#CAAAPPPPPPASAAPPPAAAACC#", "#CSSSAAAAAAASAAAAASSSSCC#", "#GGGGSSSSSSSSSSSSGGGGGGC#",
		"#CCCCGGGGGCCGCCGGCCCCCCC#", ".#########CCGCC#########.", "..........#####..........",
	}, { ["#"] = { 57, 34, 35 }, C = { 131, 47, 41 }, G = { 228, 163, 57 }, S = { 150, 88, 52 },
		A = { 215, 171, 106 }, P = { 255, 245, 204 }, I = { 145, 90, 60 } } )
	sprite( make, QUILL, {
		"............##", ".........###W#", "........#WWWW#", ".......#WWWBA#", ".......#WWBA#.",
		".....##WWBAA#.", "....#WWWBAA#..", "....#WWBAA#...", "....#WBA##....", "...#WBBA#.....",
		"...#BB##......", "..#GB#........", "..#G#.........", ".#G#..........", ".##...........", "#.............",
	}, { ["#"] = { 53, 38, 52 }, W = { 255, 255, 239 }, B = { 74, 79, 110 }, A = { 133, 186, 190 }, G = { 238, 170, 64 } } )

	-- A seal may only be drawn long after image creation has ended. Stamp six pixels at once: all the possible
	-- 3 by 2 arrangements of ink. The drawings themselves are never uploaded or written to the save.
	for mask = 1, 63 do
		tiles[mask] = path( "ink_" .. mask )
		make( tiles[mask], 3, 2, function( x, y )
			return 255, 255, 255, floor( mask / 2 ^ ( 3 * y + x ) ) % 2 * 255
		end )
	end
end

---- the pen at the scale of a thumbnail ----

-- Fit to the ink itself: a small seal in the corner of a Great Tome gets just as much space as a full leaf.
local function plot( list, size, dot )
	local x0, y0, x1, y1 = math.huge, math.huge, -math.huge, -math.huge
	for _, line in ipairs( list ) do
		for _, p in ipairs( line ) do
			x0, y0, x1, y1 = math.min( x0, p.x ), math.min( y0, p.y ), math.max( x1, p.x ), math.max( y1, p.y )
		end
	end
	if x1 < x0 then return end
	local cx, cy = ( x0 + x1 ) / 2, ( y0 + y1 ) / 2
	local r2 = 1
	for _, line in ipairs( list ) do
		for _, p in ipairs( line ) do r2 = math.max( r2, ( p.x - cx ) ^ 2 + ( p.y - cy ) ^ 2 ) end
	end
	local c, k = size / 2, ( size - 2 ) / ( 2 * sqrt( r2 ) )
	for _, line in ipairs( list ) do
		local px, py
		for _, p in ipairs( line ) do
			local x, y = c + ( p.x - cx ) * k, c + ( p.y - cy ) * k
			if px then
				local n = math.ceil( math.max( abs( x - px ), abs( y - py ) ) )
				for i = 1, n - 1 do dot( px + ( x - px ) * i / n, py + ( y - py ) * i / n ) end
			end
			dot( x, y )
			px, py = x, y
		end
	end
end

-- A sheet has a known, unchanging drawing. Stamp its thumbnail in one piece every frame, tinted as needed.
-- The enlarged copy under the pointer and the witch's own drawings use the same pen below.
function W.create_images( make, hash, paper )
	create_dial( make, hash, paper )
	for _, entry in ipairs( GRIMOIRE or {} ) do
		local file, ink = path( "sheet_" .. entry.key ), {}
		plot( grimoire_strokes( entry ), SMALL, function( x, y ) ink[floor( y ) * SMALL + floor( x )] = true end )
		make( file, SMALL, SMALL, function( x, y ) return 255, 255, 255, ink[y * SMALL + x] and 255 or 0 end )
		prints[entry.key] = { -SMALL / 2, -SMALL / 2, file }
	end
end

-- Plot into a sparse grid of 3 x 2 stamps, then keep only the draw calls. The cost of showing a page again
-- depends on the thumbnail's size, even if a player went over the same line hundreds of times.
local function imprint( list, size )
	local blocks, c = {}, size / 2
	plot( list, size, function( x, y )
		local ix, iy = floor( x ), floor( y )
		local pos = ( iy - iy % 2 ) * size + ix - ix % 3
		local bit = 2 ^ ( 3 * ( iy % 2 ) + ix % 3 )
		local mask = blocks[pos] or 0
		if floor( mask / bit ) % 2 == 0 then blocks[pos] = mask + bit end
	end )
	local out = {}
	for pos, mask in pairs( blocks ) do
		local n = #out
		out[n + 1], out[n + 2], out[n + 3] = pos % size - c, floor( pos / size ) - c, tiles[mask]
	end
	return out
end

local function draw_ink( ink, x, y, scale, color, alpha, z )
	for i = 1, #ink, 3 do
		D.image( x + ink[i] * scale, y + ink[i + 1] * scale, ink[i + 2], z or 11, color, alpha, scale )
	end
end

local function prepare( slot )
	local page = slot.page
	slot.lines = slot.index and page.strokes or BookStore.entry_strokes( page )
	slot.small = prints[page.sheet or page.key] or imprint( slot.lines, SMALL )
	slot.spell = parse_spell_data( page.spell )
	-- Long summaries used to clip off the discovery name and the warning.
	-- Keep the page itself unchanged, including old and hand-drawn pages.
	local resonance = not slot.spell.named and RESONANCE_BY_KEY[slot.spell.resonance]
	slot.title = resonance and resonance_title( resonance, slot.spell.element ) or page.name
	local entry = GRIMOIRE_BY_KEY and GRIMOIRE_BY_KEY[slot.spell.named]
	slot.forbidden = page.spell:find( "forbidden=true", 1, true ) or ( entry and sheet_entry_forbidden( entry ) )
		or ( resonance and resonance.forbidden )
	if slot.forbidden then slot.title = "Forbidden - " .. slot.title end
	local element = spell_display_element( slot.spell )
	slot.element = ( DICTIONARY_ELEMENTS[element] or {} ).name
	if slot.spell.ink then
		local shares = ink_mix( slot.spell.ink )
		slot.dye = ink_mix_text( shares )
		local best = ink_main_dye( shares )
		if best then slot.drop = drops[best.key] end
	end
	local c = sigil_icon_color( element )
	slot.paper = paper_of( c )
	slot.color, slot.ink = {}, {}
	for i = 1, 3 do
		slot.color[i] = c[i] / 255
		slot.ink[i] = 0.26 + 0.74 * slot.color[i]
	end
end

-- Everything including the pointer is in book units. A near-edge wheel moves only far enough to keep its
-- outer points, nameplate and key hints on screen. An empty book has just the round leaf and a hint.
function W.layout( w, gui )
	local sw, sh = GuiGetScreenDimensions( gui )
	w.sw, w.sh, w.requested = sw, sh, D.requested_scale()
	local top, bottom = 124, 169
	if w.count == 0 then top, bottom = 54, 95 end
	local scale = math.min( w.requested, sw / 254, sh / ( top + bottom ) )
	local mx, my = BookMouse.position( sw, sh )
	w.mx, w.my, w.scale = mx / scale, my / scale, scale
	w.x = math.max( 127, math.min( sw / scale - 127, w.mx ) )
	w.y = math.max( top, math.min( sh / scale - bottom, w.my ) )
end

local GOLD, CREAM, MUTED = { 1, 0.79, 0.36 }, { 1, 0.93, 0.74 }, { 0.89, 0.82, 0.71 }
local SHADOW = D.BACKDROP_COLOR
local LIT = { 1.35, 1.45, 1.32 }
local function centered( x, y, text, color, alpha, width, scale )
	scale = scale or 1
	text = D.fitted( text, width / scale )
	D.text( x - D.text_width( text, scale ) / 2, y, text, color, 6, alpha, scale )
end

-- A square picture scaled about its middle.
local function stamp( x, y, file, size, z, color, alpha, scale )
	local half = size * scale / 2
	D.image( x - half, y - half, file, z, color, alpha, scale )
end

-- A small button beside the open page's other actions. The paper itself stays free for the pen.
function W.page_star( x, y, starred, hot )
	if hot then stamp( x + 6, y + 5, BOOK_GLOW_IMAGE, 25, 16, GOLD, 0.6, 1 ) end
	stamp( x + 6, y + 5, starred and PIN or UNPINNED, 11, 15, hot and LIT or nil, 1, hot and 1.15 or 1 )
	if hot then D.text( x + 17, y, starred and "Unstar" or "Add to wheel", GOLD ) end
end

local function sparkle( x, y, size, color, alpha )
	stamp( x, y, BOOK_GLOW_IMAGE, 25, 10, color, alpha, size )
	stamp( x, y, STAR, 13, 9, CREAM, alpha, size * 0.7 )
end

local function trail( w, alpha, k )
	if not w.angle or abs( w.sweep ) < PI / 12 then return end
	local start = floor( ( w.angle - w.sweep ) * TRACE_STEPS / TAU + 0.5 )
	local stop = floor( w.angle * TRACE_STEPS / TAU + 0.5 )
	local by = w.sweep > 0 and 1 or -1
	for i = start, stop - by, by do
		local piece = trace_pieces[( by > 0 and i or i - 1 ) % TRACE_STEPS]
		stamp( w.x + piece.x * k, w.y + piece.y * k, piece.file, 15, 25, nil, alpha, k )
	end
	local angle, r = stop * TAU / TRACE_STEPS, TRACE_RADIUS * k
	sparkle( w.x + math.cos( angle ) * r, w.y + math.sin( angle ) * r, 0.78 * k, GOLD, alpha )
end

local function ease( t )
	t = math.max( 0, math.min( t, 1 ) )
	return 1 - ( 1 - t ) ^ 3
end

-- In the center the quill writes on a tiny book until the ink of the chosen seal takes its place.
local function leaf( w, slot, alpha, k, time )
	local x, y = w.x, w.y
	stamp( x, y + 3, LEAF, 95, 22, SHADOW, alpha, k )
	stamp( x, y, LEAF, 95, 21, nil, alpha, k )
	if slot then
		if not slot.large then slot.large = imprint( slot.lines, LARGE ) end
		local rise = ease( ( w.age - w.focused_at + 1 ) / 6 )
		draw_ink( slot.large, x, y, ( 0.70 + rise * 0.118 ) * k, slot.paper, alpha )
	else
		if w.st.def.round or w.st.key == "tome" then
			D.image( x - 15 * k, y - 25 * k, w.st.def.icon, 15, nil, alpha, 1.875 * k )
		else
			D.image( x - 18 * k, y - 18 * k, BOOK, 15, nil, alpha, 1.4 * k )
		end
		local bob = math.sin( time * 0.12 )
		D.image( x + ( 6 + bob * 2 ) * k, y - ( 28 + bob ) * k, QUILL, 14, nil, alpha, 1.25 * k )
		-- The center is parchment. The HUD shadow fills the counters of
		-- these small dark letters, especially at reduced UI scales.
		local name = w.st.def.name
		local width = D.text_dimensions( name, k, BOOK_PAPER_FONT )
		D.text( x - width / 2, y + 7 * k, name, BookPages.TITLE_COLOR, 6, alpha, k, BOOK_PAPER_FONT )
		D.image( x - 24 * k, y + 19 * k, BOOK_FLOURISH_IMAGE, 15, BookPages.GOLD_INK, alpha, 48 / 61 * k )
	end
end

-- A turn rolls the old seals under the paper and brings the new ones out from beneath it.
-- Only the drawing spirals. A quick release always uses the new ring's final directions.
local function medallion( w, slot, alpha, k, fade, twist )
	if not slot.small then prepare( slot ) end
	if alpha <= 0 then return end
	local hot = w.slots[w.focus] == slot
	local active = slot.index and w.st.active == slot.index or w.st.active_wiki == slot.page.key
	if w.chosen then active = w.chosen == slot end
	local light = slot.light + ( ( hot and 1 or 0 ) - slot.light ) * 0.42
	slot.light = light
	local dx, dy = slot.dx, slot.dy
	if twist ~= 0 then
		local a = twist * PI / 2
		local c, s = math.cos( a ), math.sin( a )
		dx, dy = dx * c - dy * s, dx * s + dy * c
	end
	local radius = ( 79 - 52 * abs( twist ) + 2 * light ) * k
	local x, y = w.x + dx * radius, w.y + dy * radius
	local scale = ( 1 - 0.6 * abs( twist ) ) * ( 1 + light * 0.13 ) * k
	if hot and abs( twist ) < 0.08 then
		stamp( x, y, BOOK_GLOW_IMAGE, 25, 20, slot.color, alpha * 0.84, 4.3 * scale )
		stamp( x, y, SOCKET, 47, 19, GOLD, alpha, 1.08 * scale )
		sparkle( w.x + dx * 48 * k, w.y + dy * 48 * k, 0.82 * k, GOLD, alpha )
		if w.chosen then
			for j = 1, 4 do
				local a = j * PI / 2 + PI / 4
				local r = ( 16 + 28 * ease( fade ) ) * k
				sparkle( x + r * math.cos( a ), y + r * math.sin( a ), ( 1 - fade ) * k, slot.ink, alpha )
			end
		end
	end
	local under = abs( twist ) >= 0.08
	stamp( x, y + 2 * k, SOCKET, 47, under and 24.5 or 18, SHADOW, alpha, scale )
	stamp( x, y, SOCKET, 47, under and 24 or 17, hot and LIT or nil, alpha, scale )
	stamp( x, y, ENAMEL, 37, under and 23.5 or 16, slot.color, alpha, scale )
	draw_ink( slot.small, x, y, 0.77 * scale, hot and CREAM or slot.ink, alpha, under and 23 or 11 )
	if under then return end
	if active then D.image( x + 8 * scale, y - 24 * scale, w.st.key == "tome" and TOME_MARK or MARK, 8, nil, alpha, scale ) end
	if slot.drop then D.image( x + 11 * scale, y + 9 * scale, slot.drop, 8, nil, alpha, scale ) end
end

local function rings( w, alpha, k, time, fade )
	local age = time - w.turned
	if w.previous and ( age >= 12 or w.chosen ) then w.previous = nil end
	local rise = 1
	if w.previous then
		local fall = math.min( 1, age / 5 )
		rise = ease( ( age - 3 ) / 9 )
		if fall < 1 then
			for i = 1, BookStore.WHEEL_SIZE do
				local slot = w.previous[i]
				if slot then medallion( w, slot, alpha * ( 1 - fall ), k, fade, w.turn_by * fall ) end
			end
		end
	end
	local twist = ( w.turn_by or 0 ) * ( rise - 1 )
	for i = 1, BookStore.WHEEL_SIZE do
		local slot = w.slots[i]
		if slot then medallion( w, slot, alpha * rise, k, fade, twist ) end
	end
end

local function detail( w, slot, x, y, alpha )
	if not slot.detail then
		local source = slot.index and ( w.st.def.round and "Leaf " or "Page " )
			or ( w.st.def.test and "Test " or "Grimoire " )
		local text = { source .. slot.number }
		if slot.element then text[#text + 1] = slot.element end
		local timer = #text + 1
		text[timer] = string.format( "%.2f", seal_cast_delay( w.st.def, slot.spell ) / 60 ):gsub( "0$", "" ) .. " s"
		if slot.dye then text[#text + 1] = slot.dye .. " ink" end
		local length = 0
		slot.detail = {}
		for i, word in ipairs( text ) do
			if i > 1 then length = length + 12 end
			if i == timer then length = length + 8 end
			if i > timer and D.text_width( word ) > 194 - length and slot.dye:find( " and " ) then word = "Mixed ink" end
			local str = D.fitted( word, 194 - length )
			slot.detail[i] = { x = length, str = str, timer = i == timer }
			length = length + D.text_width( str )
		end
		slot.width = length
	end
	local left = x - slot.width / 2
	for i, word in ipairs( slot.detail ) do
		local dx = left + word.x
		if i > 1 then stamp( dx - ( word.timer and 14 or 6 ), y + 5, STAR, 13, 6, GOLD, alpha, 0.35 ) end
		if word.timer then D.image( dx - 8, y + 1, TIMER, 6, nil, alpha ) end
		D.text( dx, y, word.str, CREAM, 6, alpha )
	end
end

local function caption( w, slot, alpha, k )
	local x, y = w.x, w.y + ( w.count == 0 and 71 or 134 ) * k
	D.image( x - 118.5, y - 16.5, LABEL, 8, nil, alpha )
	if w.count == 0 then
		local ready = w.has_seals or #w.entries > 0
		local title = ready and "No favorites yet" or w.active_page and ( "Active: " .. w.active_page.name ) or "No seals yet"
		local hint = ready and "Star a page in the book " .. book_open_key_hint() .. "."
			or "Draw a seal " .. book_open_key_hint() .. " or find a seal sheet."
		centered( x, y - 10, title, GOLD, alpha, 190 )
		centered( x, y + 1, hint, CREAM, alpha, 194 )
		return
	end
	local title, color
	if slot then
		title, color = slot.title, slot.forbidden and { 1, 0.52, 0.38 } or slot.ink
		detail( w, slot, x, y + 1, alpha )
	else
		local active = w.st.seals[w.st.active] or w.active_page
		title = active and ( "Active: " .. active.name ) or "Choose a seal"
		color = GOLD
		centered( x, y + 1, "Point or use arrows. RMB cancels.", CREAM, alpha, 190 )
	end
	local width = D.text_width( title )
	local scale = width <= 143 and 4 / 3 or math.max( 0.79, math.min( 1, 191 / width ) )
	centered( x, y - ( width <= 143 and 12 or 10 ), title, color, alpha, 192, scale )
	if w.chosen then
		sparkle( x - 104, y, 1.1, GOLD, alpha )
		sparkle( x + 104, y, 1.1, GOLD, alpha )
		return
	end
	D.image( x - 123.5, y + 16, GUIDE, 7, nil, alpha )
	local hint = "Release [" .. book_key_name( w.key ) .. ( slot and "] to select" or "] to cancel" )
	if w.groups == 1 then
		centered( x, y + 19, slot and hint .. "    RMB cancel" or hint, MUTED, alpha, 238 )
		return
	end
	local count = w.group .. "/" .. w.groups
	local room = 228 - D.text_width( count )
	local turn = "    Circle or scroll"
	if D.text_width( hint .. turn ) > room then turn = "    Scroll" end
	local width = D.text_width( hint .. turn )
	local left = x - ( width + 10 + D.text_width( count ) ) / 2
	D.text( left, y + 19, hint .. turn, MUTED, 6, alpha )
	D.text( left + width + 10, y + 19, count, GOLD, 6, alpha )
end

function W.frame( w, gui, closing )
	D.begin( gui )
	D.set_scale( w.scale )
	local fade = ( closing or 0 ) / 7
	local time = w.age + ( closing or 0 )
	-- A fast flick may be over before the wheel opens. Leave just the chosen name long enough to read.
	if w.chosen then
		if not w.chosen.small then prepare( w.chosen ) end
		caption( w, w.chosen, math.min( 1, ( 26 - closing ) / 12 ), 1 )
	end
	if fade >= 1 then return end
	local alpha, open = D.open_fade( w.age )
	alpha = alpha * ( 1 - fade )
	local k = ( 0.78 + 0.22 * open ) * ( 1 - fade * 0.18 )
	local x, y = w.x, w.y
	if w.count > 0 then
		D.backdrop( w.sw / w.scale, w.sh / w.scale, alpha )
		stamp( x, y + 3, FACE, 237, 27, SHADOW, alpha, k * 1.03 )
		stamp( x, y, FACE, 237, 26, nil, alpha, k )
		trail( w, alpha, k )
		rings( w, alpha, k, time, fade )
	end
	leaf( w, w.slots[w.focus], alpha, k, time )
	if not w.chosen then caption( w, w.slots[w.focus], alpha, k ) end
end
