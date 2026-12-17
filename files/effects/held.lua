-- Effects on a creature (lib.lua hold_creature): it stays where it was caught for p.frames, its mind still, and the
-- magic that holds it is seen around it. Modes are the looks: a white ribbon (Capture Pennant), a clock (Time Stop),
-- sealing wax (Lockwax), a ball of water (a water seal's Binding; the Water Cage's own sphere), sand. 'shrunk' makes
-- it small and weak instead (Reduction).
-- The effect is the creature's child: it ends with it.

local AI = { "AnimalAIComponent", "AdvancedFishAIComponent", "WormAIComponent", "ControlsComponent" }

local HOLDING, DISABLED = "witch_holding", "witch_disabled_by_hold"

-- Tags survive saving and loading, unlike component IDs. Only wake components we put to sleep.
local function suspend( id, legacy )
	for _, name in ipairs( AI ) do
		if name ~= "ControlsComponent" or not EntityHasTag( id, "player_unit" ) then
			for _, comp in ipairs( EntityGetComponentIncludingDisabled( id, name ) or {} ) do
				if ComponentGetIsEnabled( comp ) or legacy then
					ComponentAddTag( comp, DISABLED )
					EntitySetComponentIsEnabled( id, comp, false )
				end
			end
		end
	end
end

local function resume( id, e )
	EntityRemoveTag( e, HOLDING )
	for _, child in ipairs( EntityGetAllChildren( id ) or {} ) do
		if child ~= e and EntityHasTag( child, HOLDING ) then return end
	end
	for _, name in ipairs( AI ) do
		for _, comp in ipairs( EntityGetComponentIncludingDisabled( id, name, DISABLED ) or {} ) do
			ComponentRemoveTag( comp, DISABLED )
			EntitySetComponentIsEnabled( id, comp, true )
		end
	end
end

-- keeps the creature in place; draws the look; lets it go at the end. Returns the creature, or nil when done
local function hold( e, p, age, release )
	local id = EntityGetParent( e )
	if id == 0 or not EntityGetIsAlive( id ) then
		EntityKill( e )
		return
	end
	if not EntityHasTag( e, HOLDING ) then
		suspend( id, age > 0 ) -- an old save already disabled these components without tagging them
		EntityAddTag( e, HOLDING )
	end
	effect_release_on_removal( e )
	if age >= p.frames then
		resume( id, e )
		if release then release( id, p ) end
		EntityKill( e )
		return
	end
	effect_reposition( id, p.hx, p.hy )
	push_creature( id, 0, 0, true )
	return id
end

-- Draw around the held body without moving its saved anchor. Re-read the box so
-- that a simultaneous Reduction and its expiry change the wrap along with it.
local function binding_frame( id, p )
	local ox, oy, w, h = creature_box( id )
	return p.hx + ( ox or 0 ), p.hy + ( oy or -5 ), math.max( 2, math.min( 16, w or 5 ) ), math.max( 3, math.min( 18, h or 8 ) )
end

local function ribbon( e, p, age )
	local id = hold( e, p, age, function( id, p )
		-- the ribbon unwinds and flies off
		local c = fx_color( "light", 0.9 )
		local cx, cy, w, h = binding_frame( id, p )
		for i = 1, 24 do
			local a = i / 24 * 2 * math.pi
			fx_dot( cx + math.cos( a ) * ( w + 1 ), cy + math.sin( a ) * h, c, math.cos( a ) * 40, math.sin( a ) * 40 - 20, 0.6, 40 )
		end
	end )
	if not id then return end
	-- a white ribbon wound round and round, slowly turning; it tightens in the first frames
	local cx, cy, w, h = binding_frame( id, p )
	local c, back = fx_color( "light", 0.92 ), color_abgr_merge( 160, 174, 202, 145 )
	local tight = math.min( 1, age / 20 )
	local r = w + 2 + 5 * ( 1 - tight )
	local steps = math.min( 144, math.ceil( 4 * math.pi * r + 2 * h ) )
	local tx, ty
	for i = 0, steps do
		local t = i / steps
		local a = age * 0.08 + t * 4 * math.pi
		local depth = math.sin( a )
		tx, ty = cx + math.cos( a ) * r, cy + ( 1 - 2 * t ) * h + depth * math.min( 1.5, h / 4 )
		-- Behind the creature only the two edges of the coil can be seen.
		if depth >= 0 or i % 2 == 0 then
			fx_dot( tx, ty, depth >= 0 and c or back, 0, 0, 0.03, 0, depth >= 0 )
		end
	end
	-- The loose end flutters from the last coil.
	for i = 1, 7 do
		local wave = math.sin( age * 0.22 - i * 0.6 ) * i * 0.2
		fx_dot( tx + i, ty - i * 0.45 + wave, c, 0, 0, 0.03 )
	end
end

local function clock( e, p, age )
	local id = hold( e, p, age )
	if not id then return end
	local cx, cy = binding_frame( id, p )
	local c = fx_color( "air", 0.6, 0.9 )
	if age % 2 == 0 then
		for i = 0, 11 do
			local a = i / 12 * 2 * math.pi
			fx_dot( cx + math.cos( a ) * 11, cy + math.sin( a ) * 11, c, 0, 0, 0.06 )
		end
	end
	-- the hands stand still, and tremble
	local shake = ( age % 30 < 2 ) and 0.2 or 0
	for k = 1, 5 do
		fx_dot( cx + math.cos( -1.2 + shake ) * k * 1.4, cy + math.sin( -1.2 + shake ) * k * 1.4, c, 0, 0, 0.05 )
		fx_dot( cx + math.cos( 0.4 ) * k * 1.9, cy + math.sin( 0.4 ) * k * 1.9, c, 0, 0, 0.05 )
	end
end

local function wax( e, p, age )
	local id = hold( e, p, age, function( id, p )
		local cx, cy = binding_frame( id, p )
		for i = 1, 18 do fx_dot( cx + Random( -5, 5 ), cy - Random( -6, 6 ), fx_color( "plasma", 0, 1 ), Random( -30, 30 ), Random( -40, 0 ), 0.7, 80 ) end
	end )
	if not id then return end
	-- blobs of red sealing wax over it, the same every frame, and the seal pressed in the middle
	local cx, cy, w, h = binding_frame( id, p )
	SetRandomSeed( id, 77 )
	local red = color_abgr_merge( 170, 25, 35, 255 )
	local dark = color_abgr_merge( 110, 10, 20, 255 )
	for i = 1, 14 do
		local bx = cx + Random( -5, 5 ) * math.min( 1, w / 5 )
		local by = cy - Random( -7, 7 ) * math.min( 1, h / 7 )
		fx_dot( bx, by, i % 3 == 0 and dark or red, 0, 0, 0.04 )
	end
	SetRandomSeed( age, id )
	local gold = color_abgr_merge( 255, 210, 110, 255 )
	for i = 0, 7 do
		local a = i / 8 * 2 * math.pi + age * 0.02
		fx_dot( cx + math.cos( a ) * 3, cy + math.sin( a ) * 3, gold, 0, 0, 0.04 )
	end
end

-- Sealed in a Water Cage (effects/water_cage.lua): the cage's water is real, so nothing is drawn round the creature
-- here. It is drawn through the air into the middle of the sphere (p.cx, p.cy; p.oy: its body's middle from its
-- feet) and floats there, breathing out bubbles, until the cage is gone.
local CAGE_DRAG = 2.5 -- pixels a frame

local function caged( e, p, age )
	local cage = effect_resolve( p.cage, p.cage_key, "witch_water_cage_sphere" )
	if not cage then p.frames = age
	elseif cage ~= p.cage then effect_set( e, "cage", cage ) end
	local dx, dy = p.cx - p.hx, p.cy - p.oy - p.hy
	local d = math.sqrt( dx * dx + dy * dy )
	if d > 0.01 then
		local step = math.min( d, CAGE_DRAG )
		p.hx, p.hy = p.hx + dx / d * step, p.hy + dy / d * step
		effect_set( e, "hx", p.hx )
		effect_set( e, "hy", p.hy )
	end
	local id = hold( e, p, age )
	if not id then return end
	if d <= 0.01 then effect_reposition( id, p.hx, p.hy + math.sin( age * 0.07 ) * 1.5 ) end
	if age % 5 == 0 then fx_dot( p.hx + Random( -3, 3 ), p.hy + p.oy - 2, fx_color( "water", 0.85, 0.9 ), Random( -4, 4 ), -28, 0.45 ) end
	return id
end

local function water( e, p, age )
	local id
	local cx, cy = p.hx, p.hy - 5
	if ( p.cage or 0 ) > 0 then
		id = caged( e, p, age )
		if not id then return end
		cx, cy = p.cx, p.cy
	else
		id = hold( e, p, age, function( id, p )
			fx_material( "water", p.hx, p.hy - 5, 70, 9, 0, 20 )
		end )
		if not id then return end
		local bx, by, w, h = binding_frame( id, p )
		local radius = math.max( 11, math.sqrt( w * w + h * h ) + 1 )
		local count = math.ceil( radius * 16 / 11 )
		local c = fx_color( "water", 0.2, 0.8 )
		for i = 0, count - 1 do
			local a = i / count * 2 * math.pi + age * 0.03
			fx_dot( bx + math.cos( a ) * radius, by + math.sin( a ) * radius, c, 0, 0, 0.05 )
		end
		if age % 4 == 0 then fx_dot( bx + Random( -7, 7 ), by + radius - 3, fx_color( "water", 0.8 ), 0, -35, 0.4 ) end -- bubbles
	end
	if age % 20 == 0 then
		give_effect( id, MISC .. "effect_apply_wet.xml" )
		seal_damage( id, 0.12, "DAMAGE_DROWNING", p.caster, cx, cy )
	end
end

local function sand( e, p, age )
	local id = hold( e, p, age, function( id, p ) fx_material( "sand", p.hx, p.hy - 4, 40, 7 ) end )
	if not id then return end
	local cx, cy, w, h = binding_frame( id, p )
	local c = fx_color( "sand", 0.1 )
	for i = 1, 5 do
		local t = Random( 0, 1000 ) / 1000
		local a = age * 0.25 + t * 9
		fx_dot( cx + math.cos( a ) * ( w + 5 - 4 * t ), cy + ( 1 - 2 * t ) * ( h + 1 ), c, 0, -10, 0.2 )
	end
end

-- Each concurrent Reduction marks just the components it changed. Reuse
-- slots on the same creature so the set of component tag names stays small.
local REDUCED, BASE = "witch_reduction_", "witch_reduction_base"
local function reduction_slot( id )
	local i = 1
	while EntityGetFirstComponentIncludingDisabled( id, "SpriteComponent", REDUCED .. i )
		or EntityGetFirstComponentIncludingDisabled( id, "HitboxComponent", REDUCED .. i ) do i = i + 1 end
	return REDUCED .. i
end

-- A sprite without an override inherits the entity's scale. Keep its dormant
-- values until the last spell affecting this sprite ends, in either order.
local function override_scale( id, sprite, i )
	local tag = BASE .. i
	while EntityGetFirstComponentIncludingDisabled( id, "VariableStorageComponent", tag ) do
		i = i + 1
		tag = BASE .. i
	end
	ComponentAddTag( sprite, tag )
	EntityAddComponent2( id, "VariableStorageComponent", { name = tag, _tags = BASE .. "," .. tag,
		value_float = ComponentGetValue2( sprite, "special_scale_x" ),
		value_string = tostring( ComponentGetValue2( sprite, "special_scale_y" ) ) } )
	local _, _, _, sx, sy = EntityGetTransform( id )
	ComponentSetValue2( sprite, "has_special_scale", true )
	ComponentSetValue2( sprite, "special_scale_x", sx )
	ComponentSetValue2( sprite, "special_scale_y", sy )
end

local function release_scales( id )
	for _, v in ipairs( EntityGetComponentIncludingDisabled( id, "VariableStorageComponent", BASE ) or {} ) do
		local tag = ComponentGetValue2( v, "name" )
		local sprite = EntityGetFirstComponentIncludingDisabled( id, "SpriteComponent", tag )
		if not sprite or not ( ComponentGetTags( sprite ) or "" ):match( REDUCED .. "%d+" ) then
			if sprite then
				ComponentRemoveTag( sprite, tag )
				ComponentSetValue2( sprite, "special_scale_x", ComponentGetValue2( v, "value_float" ) )
				ComponentSetValue2( sprite, "special_scale_y", tonumber( ComponentGetValue2( v, "value_string" ) ) )
				ComponentSetValue2( sprite, "has_special_scale", false )
				EntityRefreshSprite( id, sprite )
			end
			EntityRemoveComponent( id, v )
		end
	end
end

local function scale_body( id, p, restore )
	local by = p.scale or 0.5
	if restore then by = 1 / by end
	-- An old save has no parts tag and used to scale every component.
	local filter = restore and p.parts or nil
	for i, sprite in ipairs( EntityGetComponentIncludingDisabled( id, "SpriteComponent", filter or "" ) or {} ) do
		if not restore and not ComponentGetValue2( sprite, "has_special_scale" ) then override_scale( id, sprite, i ) end
		if not restore then ComponentAddTag( sprite, p.parts ) elseif filter then ComponentRemoveTag( sprite, filter ) end
		ComponentSetValue2( sprite, "special_scale_x", ComponentGetValue2( sprite, "special_scale_x" ) * by )
		ComponentSetValue2( sprite, "special_scale_y", ComponentGetValue2( sprite, "special_scale_y" ) * by )
		EntityRefreshSprite( id, sprite )
	end
	for _, box in ipairs( EntityGetComponentIncludingDisabled( id, "HitboxComponent", filter or "" ) or {} ) do
		if not restore then ComponentAddTag( box, p.parts ) elseif filter then ComponentRemoveTag( box, filter ) end
		for _, f in ipairs( { "aabb_min_x", "aabb_max_x", "aabb_min_y", "aabb_max_y" } ) do
			ComponentSetValue2( box, f, ComponentGetValue2( box, f ) * by )
		end
	end
	if restore then release_scales( id ) end
end

-- A dispelled spell never reaches its final update. Only undo changes still
-- marked on this creature, and leave the other holds and reductions in place.
local REDUCING = "witch_reducing"
function effect_release_held( e, p )
	local id = EntityGetParent( e )
	if id == 0 and p.owner_key then id = effect_owner( p ) end
	if not id or id == 0 or not EntityGetIsAlive( id ) then return end
	if EntityHasTag( e, HOLDING ) then resume( id, e ) end
	if EntityHasTag( e, REDUCING ) then
		EntityRemoveTag( e, REDUCING )
		scale_body( id, p, true )
	end
end

-- Reduction: the creature is small and weak for a while; its sprites and hitboxes shrink and come back
local function shrunk( e, p, age )
	local id = EntityGetParent( e )
	if id == 0 or not EntityGetIsAlive( id ) then
		EntityKill( e )
		return
	end
	if not EntityHasTag( e, REDUCING ) then
		EntityAddTag( e, REDUCING )
		effect_release_on_removal( e )
	end
	if age == 0 and not p.parts then
		p.parts = reduction_slot( id )
		effect_set( e, "parts", p.parts )
		scale_body( id, p, false )
		give_effect( id, MISC .. "effect_weaken.xml", p.frames )
		give_effect( id, MISC .. "effect_movement_slower_2x.xml", p.frames )
		fx_burst( p.hx, p.hy - 5, fx_color( "flicker", 0.5 ), 20, 40, 0.5 )
	end
	if age >= p.frames then
		effect_release_held( e, p )
		local x, y = EntityGetTransform( id )
		fx_burst( x, y - 5, fx_color( "flicker", 0.5 ), 16, 50, 0.4 )
		EntityKill( e )
		return
	end
	if age % 10 == 0 then
		local x, y = EntityGetTransform( id )
		fx_dot( x + Random( -4, 4 ), y - Random( 0, 8 ), fx_color( "flicker", 0.6 ), 0, -15, 0.5 )
	end
end

-- Asleep on the Serpent's Bed of Sand: it lies still, and small z's rise from it
local function sleep( e, p, age )
	local id = hold( e, p, age )
	if not id then return end
	if age % 24 == 0 then
		local c = fx_color( "air", 0.9, 0.9 )
		local zx, zy = p.hx + 4 + ( age / 24 % 3 ) * 3, p.hy - 12 - ( age / 24 % 3 ) * 3
		for _, q in ipairs( { { 0, 0 }, { 1, 0 }, { 2, 0 }, { 1, 1 }, { 0, 2 }, { 1, 2 }, { 2, 2 } } ) do
			fx_dot( zx + q[1], zy + q[2], c, 3, -9, 0.9 )
		end
	end
end

EFFECT_MODES.held = { ribbon = ribbon, time = clock, wax = wax, water = water, sand = sand, shrunk = shrunk, sleep = sleep }
