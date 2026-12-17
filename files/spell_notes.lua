-- What a spell does, told so that it can be checked in the game: what appears and where, its numbers, what each of its
-- signs does, how much, and what it needs to show - most signs only act on a creature they strike or on the ground and
-- liquids around - and, beside the same seal without them, what the signs changed. The numbers are what cast.lua does
-- (spell_tuning, SIGN_AMOUNTS, SIGN_CONVERTS; manifest.lua MANIFEST_SCALE) to the carriers' own (DICTIONARY_CARRIER_BASE),
-- for the seal as drawn, in its inks (on average: blood's power jumps). The Test Book writes them beside its pages
-- (test_book.lua), a book under a drawn seal the mouse is over (notebook.lua).
--   spell_notes( data, plain, book ) -> { { text = , kind = "head" | "body" | "sign" | "test" | "diff" }, ... }
--   ('data', 'plain': what pages keep, serialize_spell; 'plain': the seal without the signs tried, or nil)

local HP = 25 -- the game's damage 1 is 25 hit points

local function name_of( element )
	local e = DICTIONARY_ELEMENTS[element]
	return e and e.name:lower() or element
end

local function seconds( frames ) return string.format( "%.1f s", frames / 60 ) end
local function times( k ) return ( string.format( "x%.2f", k ):gsub( "0$", "" ) ) end

-- what a status effect file does to whom it hits
local STATUS = { on_fire = "sets on fire", wet = "wets", frozen = "freezes", blindness = "blinds", electricity = "shocks" }
local function status_word( file )
	for key, word in pairs( STATUS ) do
		if ( file or "" ):find( key, 1, true ) then return word end
	end
end

-- Which signs give a behavior, by name
local GIVEN_BY
local function given_by( key )
	if not GIVEN_BY then
		GIVEN_BY = { spin = "Signs turned sideways", launch = "One Regions facing out", bound = "Regions, Partition",
			purify = "Purification" }
		for _, sign in ipairs( DICTIONARY_SIGN_ORDER ) do
			local def = DICTIONARY_SIGNS[sign]
			-- drawn facing the middle, and facing outwards when that is another behavior
			for i, way in ipairs( { { def.behavior, def.name }, { def.inverted and def.inverted.behavior, def.name .. " facing out" } } ) do
				local b = way[1]
				if b and b ~= "regions" and b ~= "thrust" and b ~= "float" and not ( i == 2 and b == def.behavior ) then
					if not GIVEN_BY[b] then GIVEN_BY[b] = way[2]
					elseif not GIVEN_BY[b]:find( way[2], 1, true ) then GIVEN_BY[b] = GIVEN_BY[b] .. ", " .. way[2] end
				end
			end
		end
	end
	return GIVEN_BY[key] or key
end

---- what appears, and its numbers ----

-- How a spell manifests: { carrier, effect (dictionary_effect), at ("hand", "self", "target", "enemy", "sky", "front") }
local function manifestation( spell )
	local effect = dictionary_effect( spell.element, spell.form, spell.floats )
	if not effect then return nil end
	local b, carrier = spell.behaviors, effect.carrier
	local at = effect.at or "hand"
	if ( carrier == "field" or carrier == "nova" ) and ( b.homing or b.aim or b.project ) then at = "target" end
	if b.sense and ( carrier == "field" or carrier == "nova" or carrier == "cloud" ) then at = "enemy" end
	if carrier == "hover" then at = "front" end
	return { carrier = carrier, effect = effect, at = at, own = ( effect.file or "" ):find( "/carriers/", 1, true ) ~= nil }
end

-- The numbers of what appears: { key = value } and the order to tell them in
local function numbers( spell, how, power )
	local b, look = spell.behaviors, DICTIONARY_LOOKS[spell.element] or {}
	local tuned = spell_tuning( spell, power )
	-- a resonance (resonances.lua) takes some signs for itself, and has numbers of its own
	local resonance = spell.resonance and not spell.named and RESONANCE_BY_KEY[spell.resonance]
	if resonance and resonance.replaces then return {} end -- its own magic, not the carrier: told in its words
	local function amount( key ) return b[key] and not ( resonance and resonance.consumed[key] ) and SIGN_AMOUNTS[key]( b[key] ) or nil end
	local grow, shrink, strong, point = amount( "grow" ), amount( "shrink" ), amount( "strong" ), amount( "point" )
	local size = ( grow and grow.size or 1 ) * ( shrink and shrink.size or 1 )
	local base, n, carrier = DICTIONARY_CARRIER_BASE, {}, how.carrier
	local ctx = { spell = spell, power = power }
	if carrier == "field" and how.own then
		local _, main = dictionary_main_damage( look )
		local life = math.max( 30, base.field_lifetime + tuned.field_lifetime )
		if strong then life = math.floor( life * strong.lifetime ) end
		n.radius, n.lasts = base.field_radius * size, life
		n.dps = main * base.field_damage * tuned.field_damage * ( strong and strong.damage or 1 ) * 60 / base.field_every * HP
	elseif how.own and ( carrier == "bolt" or carrier == "orb" or carrier == "hover" or how.effect.at == "sky" ) then
		local splash = how.effect.splash
		if splash then
			-- a splash's drops (cast.lua spawn)
			tuned.lifetime = math.floor( tuned.lifetime * base.splash_reach )
			tuned.damage, tuned.blast = tuned.damage * base.splash_damage, tuned.blast * base.splash_damage
		end
		local own_life = how.effect.file:find( "/orb_", 1, true ) and base.orb_lifetime or splash and base.splash_lifetime
			or base.bolt_lifetime
		local life = math.max( 1, own_life + tuned.lifetime )
		if strong then life = math.floor( life * strong.lifetime ) end
		if b.still and amount( "still" ) then life = life + amount( "still" ).frames end
		n.lasts = resonance and resonance.lasts and resonance.lasts( life ) or life
		local speed = ( look.speed or 200 ) * tuned.speed / ( grow and grow.slow or 1 ) * ( shrink and shrink.speed or 1 )
			* ( point and point.speed or 1 ) * ( b.launch and amount( "launch" ).speed or 1 ) * ( resonance and resonance.speed or 1 )
		if speed > 0 then n.speed = speed end
		local generic = tuned.damage * ( grow and grow.damage or 1 ) * ( shrink and shrink.damage or 1 ) * ( strong and strong.damage or 1 )
			* ( point and point.damage or 1 ) * ( resonance and resonance.damage or 1 )
		local hit = generic
		for _, v in pairs( look.damage or {} ) do hit = hit + v * ( splash and base.splash_damage or 1 ) end
		n.hit = hit * HP
		local blast = splash and math.floor( ( look.explode or 0 ) / 2 ) or look.explode or 0
		if blast > 0 then n.blast = ( blast + tuned.blast ) * size end
		-- piercing makes as many shots, unless a resonance takes it (Cluster's one big shot)
		n.shots = spell_shot_count( how.effect, b, resonance )
		local spread = 2 + 20 * ( spell.spread - spell.focus ) + 15 * ( spell.directed and 0 or spell.tilt )
		if spread >= 1 and carrier ~= "hover" then n.spread = spread end
	elseif carrier == "nova" and spell.element ~= "shockwave" then
		n.radius = MANIFEST_SCALE.size( ctx, 55 )
	elseif carrier == "ring" then
		n.lights = 10 + dictionary_extra_lights( b.pierce )
		n.radius, n.lasts = 24 * MANIFEST_SCALE.grown( ctx ), MANIFEST_SCALE.secs( ctx, 10 )
	end
	return n
end

-- the numbers, in this order: how each is told ("%s": its value)
local NUMBER_ORDER = { "shots", "lights", "radius", "lasts", "speed", "hit", "dps", "blast", "spread" }
local NUMBER_TEXT = { shots = "%s shots", lights = "%s lights", radius = "radius %s", lasts = "lasts %s", speed = "speed %s",
	hit = "hits for %s", dps = "%s damage a second", blast = "blast radius %s", spread = "scatter %s" }
local function value_text( key, v )
	if key == "lasts" then return seconds( v ) end
	if key == "spread" then return math.floor( v + 0.5 ) .. " deg" end
	return tostring( math.floor( v + 0.5 ) )
end
local function number_text( key, v ) return ( NUMBER_TEXT[key]:gsub( "%%s", value_text( key, v ) ) ) end
-- a change worth telling: a count, or a twentieth and more
local function same_number( key, a, b )
	if key == "shots" or key == "lights" then return a == b end
	return math.abs( a - b ) < 0.05 * math.max( math.abs( a ), math.abs( b ), 1 )
end

local WHERE = { hand = "flies from the hand", self = "around you", target = "at the cursor", enemy = "at the nearest enemy",
	sky = "falls from above the cursor", front = "hangs before you, towards the cursor" }
local function where( at ) return ( at == "hand" or at == "sky" or at == "front" ) and ( " " .. WHERE[at] ) or ( ", " .. WHERE[at] ) end

-- what appears and where, in a few words
local function heading( spell, how )
	local element = name_of( spell_display_element( spell ) )
	if spell.shape and not spell.manifest then
		local animal = DICTIONARY_SIGILS[spell.shape]
		return animal.name .. " of " .. element .. " (" .. animal.hint .. ")"
	end
	if spell.manifest then
		local text = ( MANIFEST_NAMES[spell.manifest] or spell.manifest ):gsub( "^%l", string.upper )
		if spell.manifest == "blade" then
			text = text .. " " .. dictionary_blade_stroke( spell.behaviors )
		end
		-- the Repetition's seal comes as many times as its sigil is drawn
		if spell.manifest == "repeat" then text = text .. " x" .. math.max( 1, math.floor( spell.repeats or 1 ) ) end
		return text .. " (element: " .. element .. ")"
	end
	if spell.element == "shockwave" then return "A shockwave pushes creatures and loose objects away and deals minor damage" end
	local carrier, at = how.carrier, how.at
	if not how.own then
		-- the game's own projectile: its words say where, or they are told; three or more signs of Expansion on the
		-- game's black hole make it a giga black hole (dictionary.lua)
		local text = how.effect.text:gsub( "^%l", string.upper )
		if giga_black_hole( spell.behaviors, how.effect ) then text = "Giga " .. text:lower() end
		if at == "enemy" and how.effect.at == "sky" then
			text = text:gsub( " from the sky$", "" ) .. " from above the nearest enemy"
		elseif at == "enemy" and text:find( "the target", 1, true ) then
			text = text:gsub( "the target", "the nearest enemy" )
		elseif not ( text:find( " at the ", 1, true ) or text:find( " over the ", 1, true ) or text:find( " from ", 1, true ) ) then
			text = text .. where( at )
		end
		return text .. " (the game's own spell)"
	end
	if how.effect.splash then return "A splash of " .. element .. " from the seal: a few short drops" end
	if carrier == "bolt" and at ~= "sky" then return "A shot of " .. element .. where( at ) end
	if carrier == "orb" then return "A slow orb of " .. element .. where( at ) end
	if carrier == "hover" then return "An orb of " .. element .. where( at ) .. ", and stays" end
	if carrier == "nova" then
		local center = at == "enemy" and "the nearest enemy" or at == "target" and "the cursor" or "you"
		local direction = ( spell.behaviors.pull or 0 ) > 0 and " rushes in towards " or " spreads out from "
		return "A wave of " .. element .. direction .. center
	end
	if carrier == "ring" then
		if spell.resonance == "blades" then return "Blades of " .. element .. " circle around you" end
		return ( element == "light" and "Lights" or "Lights of " .. element ) .. " circle around you"
	end
	if carrier == "cloud" and how.effect.at == "sky" then
		return "Shots of " .. element .. " rain from above " .. ( at == "enemy" and "the nearest enemy" or "the cursor" )
	end
	if carrier == "cloud" then
		return "A cloud " .. ( at == "enemy" and "over the nearest enemy" or "over the cursor" ) .. " rains " .. name_of( spell.element )
	end
	return "A field of " .. element .. ( at == "self" and " around you" or where( at ) )
end

-- what it does to whom it hits and leaves behind (the ring of lights only strikes, its matter is for show)
local function touch( spell, how )
	if spell.manifest == "blade" then
		local element = dictionary_blade_element( spell )
		local look = DICTIONARY_LOOKS[element] or {}
		local status = status_word( look.status )
		local text = "Cuts each creature once as the edge passes" .. ( status and ( ", " .. status ) or "" )
		if element == "water" or element == "storm" then return text .. ". The tip parts liquid." end
		if ( RESONANCE_NATURES[element] or {} ).cold then return text .. ". The tip freezes water." end
		return text
	end
	local look = DICTIONARY_LOOKS[spell.element]
	if not look or not how.own or spell.manifest or spell.shape then return nil end
	if how.carrier == "ring" then
		if spell.resonance == "blades" then return "Deals slice damage on contact" end
		return table.concat( { "strikes whom it touches", status_word( look.status ) }, ", " )
	end
	if how.carrier == "cloud" and how.effect.at ~= "sky" then
		-- The particles of a rain cloud are its material, without the bolt's damage or on-hit status.
		return look.material and "Drops " .. look.material:gsub( "_", " " ) or nil
	end
	local parts = {}
	local types = {}
	if how.carrier == "field" or how.carrier == "nova" then
		local kind, amount = dictionary_main_damage( look )
		if amount > 0 or how.carrier == "nova" then types[1] = kind end
	else
		for kind in pairs( look.damage or {} ) do types[#types + 1] = kind end
		table.sort( types )
	end
	if #types > 0 then parts[#parts + 1] = table.concat( types, "+" ) .. " damage" end
	parts[#parts + 1] = status_word( look.status )
	-- (a field puts no matter that sets solid on its circle: behaviors/field.lua; an element with a glow of its own shines
	-- with it in its wave and its field in place of its matter)
	local shines = look.glow and ( how.carrier == "field" or how.carrier == "nova" )
	if look.material and not shines and not ( how.carrier == "field" and DICTIONARY_FIELD_SOLID[look.material] ) then
		parts[#parts + 1] = "leaves " .. look.material:gsub( "_", " " )
	end
	if how.carrier ~= "field" and ( look.knockback or 0 ) >= 60 then parts[#parts + 1] = "knocks back" end
	-- the element's nature (element_traits.lua): how its shots and orbs fly and what they leave where they end
	if TRAIT_CARRIERS and TRAIT_CARRIERS[how.carrier] then
		local traits = element_traits( spell.element, how.effect.splash )
		for _, t in ipairs( ELEMENT_TRAITS ) do if traits[t.key] then parts[#parts + 1] = t.text end end
	end
	return #parts > 0 and table.concat( parts, ", " ) or nil
end

---- the signs ----

local BLADE_SIGNS = {
	thrust = "extends the blade in a straight thrust",
	point = "lengthens the blade's reach",
	whirl = "sweeps the blade around the caster",
	spin = "sweeps the blade around the caster",
	push = "throws struck creatures away from the blade",
	pull = "draws struck creatures toward the hilt",
	reflect = "parries incoming shots at the blade",
}

-- what a sign does on this carrier, with its amount, and what it needs to show: text, test
local function sign_text( key, w, spell, how )
	local a = SIGN_AMOUNTS[key] and SIGN_AMOUNTS[key]( w )
	local carrier, element = how.carrier, name_of( spell.element )
	local placed = carrier == "field" or carrier == "nova"
	local own = spell.manifest or spell.shape
	if own == "blade" and key == "thrust" and dictionary_blade_stroke( spell.behaviors ) == "spin" then
		return "the turning signs carry the thrust into a full spin"
	end
	if own == "blade" and key == "pierce" then
		local count = dictionary_blade_bolts( w )
		return "releases " .. count .. ( count == 1 and " piercing bolt" or " piercing bolts" ) .. " from the tip"
	end
	if own == "blade" and BLADE_SIGNS[key] then return BLADE_SIGNS[key] end
	if own or carrier == "nova" or carrier == "ring" then
		local ctx = { spell = spell, power = 1.5 }
		if key == "grow" or key == "shrink" then return ( key == "grow" and "bigger, " or "smaller, " ) .. times( MANIFEST_SCALE.grown( ctx ) ) end
		if key == "still" then return "lasts longer, " .. times( MANIFEST_SCALE.hold_time( ctx ) ) end
		if key == "strong" and not own then return "hits " .. times( MANIFEST_SCALE.strengthened( ctx ) ) end
	end
	if own then
		if key == "pierce" and own == "carousel" then return "adds " .. dictionary_extra_lights( w ) .. " lights" end
		if key == "pierce" then return "more of it: +" .. math.min( 4, math.floor( w ) ) end
		if key == "strong" then return "stronger" end
		if key == "mimic" then return "follows the cursor", "move the mouse after casting" end
		if key == "reflect" then return "a halo around the sculpture turns incoming shots back", "cast it into a line of fire" end
	end
	if placed and ( key == "homing" or key == "aim" or key == "project" ) then
		if spell.behaviors.sense then return "appears at the cursor if no enemy is in reach", "aim far from enemies" end
		return "appears at the cursor instead", "aim away from yourself"
	end
	if key == "pierce" then
		if carrier == "ring" then return "more lights" end
		local count = spell_shot_count( how.effect, spell.behaviors )
		return count == 1 and "the shot passes through enemies" or count .. " shots at once, each passes through enemies",
			"shoot into a group of enemies"
	elseif key == "homing" then
		if carrier == "cloud" and how.effect.at ~= "sky" then return "drifts to hang over the enemy nearest to it", "cast it beside an enemy" end
		return "turns towards enemies within " .. math.floor( a.reach ) .. " px", "shoot past an enemy, not at it"
	elseif key == "aim" then
		return "flies straight to the point aimed at and bursts there", "aim at empty air: it stops at the cursor"
	elseif key == "sense" then
		if placed or carrier == "cloud" then return "appears at the enemy nearest to you, within 180 px", "stand near an enemy, aim elsewhere" end
		return "seeks enemies up to " .. math.floor( a.reach ) .. " px away", "shoot towards a distant enemy"
	elseif key == "mimic" then
		return "follows the cursor while it lasts", "move the mouse after casting"
	elseif key == "pull" or key == "push" then
		if carrier == "nova" then return key == "pull" and "the wave rushes in from its edge" or "the wave throws harder" end
		return ( key == "pull" and "draws creatures and loose things in" or "pushes creatures and loose things away" )
			.. ", within " .. math.floor( SIGN_AMOUNTS.pull( w ).reach ) .. " px", "pass close to an enemy or loose items"
	elseif key == "gust" then
		if carrier == "nova" then return "the wave throws harder", "an enemy in its path" end
		return "throws whom it hits harder (+" .. math.floor( a.knock ) .. " knockback) and blows things away", "hit an enemy"
	elseif key == "crush" or key == "build" or key == "soften" or key == "purify" or key == "refuse" or key == "cool" then
		local r = carrier == "nova" and "as it passes" or ( "within " .. math.floor( a.r ) .. " px" )
		local what = {
			crush = { "grinds rock and earth into sand " .. r .. ( ( carrier == "bolt" or carrier == "orb" ) and ", bores through" or "" ),
				"hit a rock wall" },
			build = { "loose sand and snow set solid " .. r, "cast at sand or snow" },
			soften = { "hard rock and ice soften into soil and sand " .. r, "hit a rock wall" },
			purify = { "foul liquids turn clean, blood into water, " .. r, "cast at a pool of sludge or blood" },
			refuse = { "clears blood, pus, slime and vomit " .. r, "where blood was spilled" },
			cool = { "freezes water, blood and slime " .. r .. ", chills whom it hits", "cast at water or an enemy" },
		}
		return what[key][1], what[key][2]
	elseif key == "grow" then
		-- three or more of them on the game's black hole make it a giga black hole (dictionary.lua)
		if giga_black_hole( spell.behaviors, how.effect ) then
			return "a giga black hole, devouring far wider", "aim it at what must be gone for good"
		end
		return "bigger, " .. times( a.size ) .. ( placed and "" or ( ", hits " .. times( a.damage ) .. ", slower" ) )
	elseif key == "shrink" then
		return "smaller, " .. times( a.size ) .. ( placed and "" or ( ", faster " .. times( a.speed ) ) )
	elseif key == "strong" then
		return "hits " .. times( a.damage ) .. ", lasts " .. times( a.lifetime )
	elseif key == "point" then
		return "faster " .. times( a.speed ) .. ", hits " .. times( a.damage ) .. ", passes through enemies"
	elseif key == "spin" or key == "whirl" then
		return "curls in loops as it flies"
	elseif key == "still" then
		return "slows to a stop and hangs in the air, " .. seconds( a.frames ) .. " longer"
	elseif key == "hold" then
		return "holds whom it strikes in " .. element .. " for " .. seconds( a.frames ), "hit an enemy"
	elseif key == "bind" then
		return "a ribbon binds whom it strikes for " .. seconds( a.frames ), "hit an enemy"
	elseif key == "envelop" then
		return "where it hits, " .. element .. " wraps round the target in a ring and keeps striking", "hit an enemy"
	elseif key == "link" then
		return "from the enemy it hits it jumps on to " .. a.jumps .. " more", "hit one of several enemies"
	elseif key == "gather" then
		return "draws in the liquid it passes, up to " .. a.cells .. " cells, and pours it out where it ends", "send it through a pool"
	elseif key == "scatter" then
		local look = DICTIONARY_LOOKS[spell.element] or {}
		return "spills three times as much " .. ( look.material or "matter" ):gsub( "_", " " ) .. " where it ends", "watch where it lands"
	elseif key == "contain" then
		return "fills with the liquid around it, up to " .. a.cells .. " cells, and spills it when it ends", "cast it over water"
	elseif key == "solid" then
		return "where it ends, its " .. element .. " sets into a solid block for a while", "hit the floor or a wall"
	elseif key == "reflect" then
		if carrier == "nova" then return "turns enemies' projectiles back as it passes", "cast it under fire" end
		return "turns enemies' projectiles back" .. ( carrier == "hover" and ( " within " .. math.floor( a.r ) .. " px" ) or "" ),
			"stand in it under fire"
	elseif key == "bound" then
		return "its edge keeps creatures out of the circle round you (in, at the target)", "let an enemy walk into it"
	elseif key == "launch" then
		return "a short, hard dash: speed " .. times( a.speed ) .. ", then it slows"
	end
	local b = DICTIONARY_BEHAVIOR[key]
	return b and b.text or key
end

---- the notes ----

-- The dyed inks the seal is drawn with do to it what cast.lua's ink_apply does, on average (blood's power jumps around
-- it): returns the power, and the inks in words
local function with_inks( spell, power )
	local shares, words = ink_mix( spell.ink ), {}
	for _, ink in ipairs( INKS ) do
		local share = shares[ink.key] or 0
		if ink.key ~= "ink" and share >= 0.05 then
			if ink.force then
				spell.force = spell.force + ink.force * share
				power = power * ( 1 + ( ink.power or 0 ) * share )
				spell.layers = ( spell.layers or 0 ) + share
			end
			if ink.lifetime then spell.lifetime = spell.lifetime + ink.lifetime * share end
			if ink.range then spell.range = spell.range + ink.range * share end
			local hint = ink.hint
			if ink.hidden then
				hint = ink_hides_seal( shares ) and "hides the seal from the Knights"
					or "still visible to the Knights (needs " .. math.floor( INK_HIDE_SHARE * 100 ) .. "%)"
			elseif ink.waterproof and share < INK_WATERPROOF_SHARE then
				hint = "reduces the loss of power while wet"
			end
			words[#words + 1] = ink.name .. ( share < 1 and ( " (" .. math.floor( share * 100 + 0.5 ) .. "%)" ) or "" ) .. ": " .. hint
				.. ( ink.wild and ", the numbers are its average" or "" )
		end
	end
	return power, words
end

local function prepared( data )
	local spell = spell_resolve_page( parse_spell_data( data ) )
	local power, inks = with_inks( spell, 0.5 + ( spell.precision or 1 ) )
	return spell, power, inks
end

-- the numbers alone, as numbers() has them (the tests hold them against what is cast)
function spell_numbers( data )
	local spell, power = prepared( data )
	local how = manifestation( spell )
	if not how or spell.manifest or spell.shape then return {} end
	return numbers( spell, how, power )
end

function spell_notes( data, plain, book )
	local spell, power, inks = prepared( data )
	local out = {}
	local function add( text, kind ) if text and text ~= "" then out[#out + 1] = { text = text, kind = kind } end end
	local how = manifestation( spell )
	if not how and not spell.manifest and not spell.shape then
		add( "A spark: the seal holds no element", "head" )
		return out
	end
	how = how or { carrier = "field", effect = {}, at = "self", own = false }
	-- one of the wiki's seals: its own words
	local entry = spell.named and GRIMOIRE_BY_KEY and GRIMOIRE_BY_KEY[spell.named]
	local resonance = spell.resonance and not spell.named and RESONANCE_BY_KEY[spell.resonance]
	if entry then
		-- An old sheet may carry a superseded element. Only pages accepting another
		-- sigil can have been drawn in a different one.
		local title = entry.takes and seal_page_title( entry, spell.element ) or entry.name
		add( title, "head" )
		add( entry.effect, "body" )
		-- drawn round another element's sigil than its own: the page in that element (seal_page_takes)
		if title ~= entry.name then
			add( "Drawn round another sigil than its own, it casts in " .. name_of( spell.element ) .. ".", "body" )
		end
	elseif resonance and resonance.replaces then
		add( ( resonance_title( resonance, spell.element ) .. ": " .. resonance.text ):gsub( "^%l", string.upper ), "head" )
	else
		add( heading( spell, how ), "head" )
	end
	local forbidden, visible = spell_forbidden_status( spell )
	if forbidden then
		add( visible and "Forbidden magic. The Knights Moralis can see this cast."
			or "Forbidden magic, hidden from the Knights Moralis.", "warning" )
	end
	-- a resonance (resonances.lua): what it does and what it is drawn of; one that makes magic of its own has none of the
	-- carrier's numbers, nor its touch
	if resonance then
		add( "Resonance - " .. resonance_title( resonance, spell.element ) .. ": " .. resonance.about( spell ), "resonance" )
	end
	local n = ( spell.manifest or spell.shape ) and {} or numbers( spell, how, power )
	local said = {}
	for _, key in ipairs( NUMBER_ORDER ) do
		if n[key] and not ( key == "shots" and n[key] == 1 ) then said[#said + 1] = number_text( key, n[key] ) end
	end
	add( table.concat( said, ", " ), "body" )
	if not ( resonance and resonance.replaces ) then add( touch( spell, how ), "body" ) end
	-- A named drawing can contain signs from its underlying recipe that have no
	-- effect on the page's own magic. The individual glyphs can still be studied.
	local own = spell.manifest or spell.shape
	for _, b in ipairs( DICTIONARY_BEHAVIORS ) do
		local w = spell.behaviors[b.key]
		if w and spell.named and own and not dictionary_behavior_works( b.key, how.carrier, own ) then w = nil end
		-- the signs a resonance takes for itself, or that only it reads, are told by the resonance
		if resonance and w and ( resonance.consumed[b.key] or not dictionary_behavior_works( b.key, how.carrier ) ) then w = nil end
		if w and ( b.key ~= "thrust" or spell.manifest == "blade" ) and b.key ~= "float" then
			local text, test = sign_text( b.key, w, spell, how )
			local source = b.key == "thrust" and "Column, aligned Regions" or given_by( b.key )
			add( source .. ": " .. text, "sign" )
			if test then add( "try: " .. test, "test" ) end
		end
	end
	-- A named manifestation casts as a whole, including the small circles in its design (cast_spell).
	local parts = spell_casts_parts( spell )
		and { { spell.subs, "Inside it, cast with it: " }, { spell.links, "Linked, cast with it: " } } or {}
	for _, part in ipairs( parts ) do
		for _, other in ipairs( part[1] or {} ) do
			local how_other = manifestation( other )
			if how_other or other.manifest or other.shape then
				add( part[2] .. heading( other, how_other or { carrier = "field", effect = {}, at = "self", own = false } ):gsub( "^%u", string.lower ), "sign" )
			end
		end
	end
	for _, words in ipairs( inks ) do add( words, "ink" ) end
	-- beside the seal without the signs: the numbers they changed
	if plain then
		local before, before_power = prepared( plain )
		local was = ( before.manifest or before.shape ) and {} or numbers( before, manifestation( before ) or how, before_power )
		local changed = {}
		for _, key in ipairs( NUMBER_ORDER ) do
			if n[key] and was[key] and not same_number( key, n[key], was[key] ) then
				changed[#changed + 1] = number_text( key, n[key] ) .. " (was " .. value_text( key, was[key] ) .. ")"
			end
		end
		if #changed > 0 then add( "Changed: " .. table.concat( changed, ", " ), "diff" ) end
	end
	-- the stronger the seal, the longer the book waits after it (cast.lua seal_recharge)
	local recharge = seal_recharge( spell )
	if book and ( recharge > 0 or ink_haste( spell ) > 0 ) then
		add( string.format( "Recharges in %.2f s", seal_cast_delay( book, spell ) / 60 ), "diff" )
	elseif recharge > 0 and ink_haste( spell ) == 0 then
		add( "Recharges " .. seconds( recharge ) .. " beyond the book's delay", "diff" )
	end
	local misfire = math.floor( misfire_chance( spell ) + 0.5 )
	if misfire >= 5 then add( "Misfires " .. misfire .. "% of the casts", "diff" ) end
	return out
end
