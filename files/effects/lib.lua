-- The seals' magic that lasts (manifest.lua): an effect entity keeps its parameters in VariableStorageComponents and
-- effects/run.lua runs it every frame by its kind and mode - effects/<kind>.lua registers the modes of a kind in
-- EFFECT_MODES[kind]. A mode is function( e, p, age, x, y ): p its parameters, age frames since it was made; it ends
-- the effect itself (EntityKill) when its time is up. Shared helpers for the modes.

dofile_once( "data/scripts/lib/utilities.lua" )
dofile_once( "mods/witch_notebook/files/run_clock.lua" ) -- the run's frames, going on across Save & Quit: effects keep times by it
dofile_once( "mods/witch_notebook/files/dictionary.lua" )
dofile_once( "mods/witch_notebook/files/fx.lua" )
dofile_once( "mods/witch_notebook/files/resonances.lua" ) -- how much the resonances' lasting magic does

EFFECTS = "mods/witch_notebook/files/effects/"
SOLID = "mods/witch_notebook/files/entities/solid/"
EFFECT_MODES = EFFECT_MODES or {}
MISC = "data/entities/misc/"

-- These fields refer to actors and items. Keep their saved keys alongside
-- the current IDs. "owner" can be the victim (Envelopment), so guessing the player on reload is unsafe.
local REFERENCES = { owner = "owner_key", caster = "caster_key", target = "target_key", host = "host_key",
	item = "item_key", channel_book = "channel_book_key" }

-- A spell's own light and the extra one from golden ink can be added in either order on a recast.
-- Older saves have no tags. Identify those lights once by their colors.
function effect_find_light( e, tag, r, g, b )
	local light = EntityGetFirstComponentIncludingDisabled( e, "LightComponent", tag )
	if light then return light end
	for _, c in ipairs( EntityGetComponentIncludingDisabled( e, "LightComponent" ) or {} ) do
		if ComponentGetValue2( c, "r" ) == r and ComponentGetValue2( c, "g" ) == g and ComponentGetValue2( c, "b" ) == b then
			ComponentAddTag( c, tag )
			return c
		end
	end
end

-- Lamps and carousels keep a single light through recasts. Use the previous
-- color to find it in an older save, even when the new seal changes element.
local function lamp_color( mode, element )
	if mode == "lamp" then return { 255, 235, 170 } end
	if element ~= "light" and DICTIONARY_ELEMENTS[element] then return DICTIONARY_ELEMENTS[element].color end
	return { 255, 230, 170 }
end

function effect_lamp_light( e, p, params )
	params = params or p
	local old = lamp_color( p.mode, p.element )
	local light = effect_find_light( e, "witch_lamp_light", old[1], old[2], old[3] )
	local c = lamp_color( p.mode, params.element )
	local radius = math.floor( ( p.mode == "lamp" and 170 or 90 ) * ( params.big or 1 ) )
	if not light then
		EntityAddComponent2( e, "LightComponent", { _tags = "witch_lamp_light", update_properties = true,
			radius = radius, r = c[1], g = c[2], b = c[3], fade_out_time = p.mode == "lamp" and 1.5 or 1 } )
		return
	end
	ComponentSetValue2( light, "update_properties", true )
	ComponentSetValue2( light, "radius", radius )
	ComponentSetValue2( light, "r", c[1] )
	ComponentSetValue2( light, "g", c[2] )
	ComponentSetValue2( light, "b", c[3] )
end

local GOLD = "witch_ink_glow"
local function add_gold( e, glow )
	return EntityAddComponent2( e, "LightComponent", { _tags = GOLD, radius = math.floor( 80 + 120 * glow ),
		r = 255, g = 205, b = 110, update_properties = true, fade_out_time = 0.5 } )
end

-- Golden ink already burning in a persistent source lasts until that source goes out. A renewal can add to it.
function effect_renew_glow( e, p, glow )
	if ( glow or 0 ) <= ( p.glow or 0 ) then return end
	local light = effect_find_light( e, GOLD, 255, 205, 110 )
	if light then
		ComponentSetValue2( light, "update_properties", true )
		ComponentSetValue2( light, "radius", math.floor( 80 + 120 * glow ) )
	else
		add_gold( e, glow )
	end
	effect_set( e, "glow", glow )
end

-- Creates an effect of 'kind' (effects/<kind>.lua) and 'mode'; params: numbers, strings or booleans
function effect_spawn( kind, mode, x, y, params, every )
	local e = EntityCreateNew( "witch_" .. kind .. "_" .. mode )
	EntitySetTransform( e, x, y )
	params = params or {}
	params.kind, params.mode = kind, mode -- 'born' is set when it first runs (run.lua): its first frame is age 0
	for k, v in pairs( params ) do
		if type( v ) == "number" then
			EntityAddComponent2( e, "VariableStorageComponent", { name = k, value_float = v } )
			if REFERENCES[k] and v > 0 and EntityGetIsAlive( v ) then
				EntityAddComponent2( e, "VariableStorageComponent", { name = REFERENCES[k], value_string = effect_link( v ) } )
			end
		elseif type( v ) == "boolean" then
			EntityAddComponent2( e, "VariableStorageComponent", { name = k, value_bool = v } )
		else
			EntityAddComponent2( e, "VariableStorageComponent", { name = k, value_string = tostring( v ) } )
		end
	end
	EntityAddComponent2( e, "LuaComponent", { script_source_file = EFFECTS .. "run.lua", execute_every_n_frame = every or 1,
		vm_type = "SHARED_BY_MANY_COMPONENTS" } )
	-- a seal drawn with golden ink: its magic shines in the dark
	if ( params.glow or 0 ) > 0 then add_gold( e, params.glow ) end
	return e
end

-- The effect's parameters: name -> number, string or boolean (as 1 / 0)
function effect_params( e )
	local out = {}
	for _, comp in ipairs( EntityGetComponent( e, "VariableStorageComponent" ) or {} ) do
		local name = ComponentGetValue2( comp, "name" )
		local s = ComponentGetValue2( comp, "value_string" )
		if s ~= nil and s ~= "" then
			out[name] = s
		else
			local f = ComponentGetValue2( comp, "value_float" )
			if f ~= 0 then out[name] = f else out[name] = ComponentGetValue2( comp, "value_bool" ) and 1 or 0 end
		end
	end
	for field, tag in pairs( REFERENCES ) do
		local key = out[tag]
		if out[field] and type( key ) == "string" and key:match( "^link_%d+$" ) then
			local id = effect_resolve( out[field], key ) or 0
			if id ~= out[field] then
				effect_set( e, field, id )
				out[field] = id
			end
		end
	end
	return out
end

function effect_set( e, name, value )
	if type( value ) == "boolean" then value = value and 1 or 0 end
	for _, comp in ipairs( EntityGetComponent( e, "VariableStorageComponent" ) or {} ) do
		if ComponentGetValue2( comp, "name" ) == name then
			if type( value ) == "number" then
				-- At zero effect_params reads value_bool. Clear the old flag too (e.g. Clear Ink's hidden flame).
				if value == 0 then ComponentSetValue2( comp, "value_bool", false ) end
				ComponentSetValue2( comp, "value_float", value )
			else ComponentSetValue2( comp, "value_string", tostring( value ) ) end
			return
		end
	end
	if type( value ) == "number" then
		EntityAddComponent2( e, "VariableStorageComponent", { name = name, value_float = value } )
	else
		EntityAddComponent2( e, "VariableStorageComponent", { name = name, value_string = tostring( value ) } )
	end
end

-- a text parameter (a list kept as text): an empty one comes back as 0
function effect_text( v )
	return type( v ) == "string" and v or ""
end

-- A saved entity ID may belong to something else after loading. Give just the
-- effects that other entities refer to a stable key, keeping IDs as a fast path.
local LINK, SERIAL = "witch_effect_link", "witch_notebook.link_serial"

local function link_key( e )
	local comp = EntityGetFirstComponentIncludingDisabled( e, "VariableStorageComponent", LINK )
	if comp then return ComponentGetValue2( comp, "value_string" ) end
end

function effect_link( e )
	local key = link_key( e )
	if key then return key end
	local n = ( tonumber( GlobalsGetValue( SERIAL, "0" ) ) or 0 ) + 1
	GlobalsSetValue( SERIAL, tostring( n ) )
	key = "link_" .. n
	EntityAddTag( e, LINK )
	EntityAddComponent2( e, "VariableStorageComponent", { name = LINK, _tags = LINK, value_string = key } )
	return key
end

function effect_resolve( id, key, name )
	if not key and not name then return end
	if id and id > 0 and EntityGetIsAlive( id ) and ( not name or EntityGetName( id ) == name ) and ( not key or link_key( id ) == key ) then
		return id
	end
	if not key then return end
	for _, e in ipairs( EntityGetWithTag( LINK ) or {} ) do
		if ( not name or EntityGetName( e ) == name ) and link_key( e ) == key then return e end
	end
end

-- Assign a new actor after creation, e.g. when a crawling leech attaches to another creature.
function effect_bind( e, field, actor )
	effect_set( e, field, actor )
	effect_set( e, REFERENCES[field], effect_link( actor ) )
end

-- A wave, blade or moving spell must hit each creature at most once, even across a save. Compare the key of
-- the creature in reach directly, without searching for all its former targets. Older effects stored bare IDs.
function effect_targets( saved )
	local targets = {}
	for token in effect_text( saved ):gmatch( "[^,]+" ) do targets[tonumber( token ) or token] = true end
	return targets
end

function effect_has_target( targets, id )
	return targets[id] or targets[link_key( id )]
end

function effect_save_targets( e, field, targets )
	local keys = {}
	for key in pairs( targets ) do keys[#keys + 1] = key end
	effect_set( e, field, table.concat( keys, "," ) )
end

-- Local illumination uses the same fog-mask SpriteComponent as vanilla torches.
-- Keep it on the source entity so motion, expiry and destruction affect both.
function effect_light_visibility( e )
	-- Component IDs are reassigned on load. The masks are interchangeable
	-- because all their properties follow the corresponding light every frame.
	local masks = EntityGetComponentIncludingDisabled( e, "SpriteComponent", "witch_light_visibility" ) or {}
	local lights = EntityGetComponentIncludingDisabled( e, "LightComponent" ) or {}
	for i, light in ipairs( lights ) do
		-- LightComponent ignores later radius/offset changes unless this is enabled.
		ComponentSetValue2( light, "update_properties", true )
		local radius = ComponentGetIsEnabled( light ) and ComponentGetValue2( light, "radius" ) or 0
		local dx, dy = ComponentGetValue2( light, "offset_x" ), ComponentGetValue2( light, "offset_y" )
		local sprite = masks[i]
		if not sprite then
			sprite = EntityAddComponent2( e, "SpriteComponent", { _tags = "witch_light_visibility",
				image_file = "data/particles/fog_of_war_hole_128.xml", fog_of_war_hole = true,
				alpha = 0.85, smooth_filtering = true, has_special_scale = true,
				update_transform = true, update_transform_rotation = false, visible = false } )
		end
		local scale = math.max( 0.001, radius / 64 )
		local ox, oy = ComponentGetValue2( sprite, "transform_offset" )
		local changed = ComponentGetValue2( sprite, "special_scale_x" ) ~= scale
			or ox ~= dx or oy ~= dy or ComponentGetValue2( sprite, "visible" ) ~= ( radius > 0 )
		if changed or ComponentGetValue2( sprite, "special_scale_y" ) ~= scale then
			ComponentSetValue2( sprite, "transform_offset", dx, dy )
			ComponentSetValue2( sprite, "special_scale_x", scale )
			ComponentSetValue2( sprite, "special_scale_y", scale )
			ComponentSetValue2( sprite, "visible", radius > 0 )
			EntityRefreshSprite( e, sprite )
		end
	end
	for i = #lights + 1, #masks do EntityRemoveComponent( e, masks[i] ) end
end

-- frames since the effect was made (by the run's clock: run_clock.lua)
function effect_age( p )
	return run_frame() - ( p.born or 0 )
end

-- A recast starts at age zero on its next update, just like a fresh effect.
-- Leave the birth time unset until then. Frame zero itself is a valid birth time.
function effect_restart( e )
	for _, comp in ipairs( EntityGetComponent( e, "VariableStorageComponent" ) or {} ) do
		if ComponentGetValue2( comp, "name" ) == "born" then
			EntityRemoveComponent( e, comp )
			return
		end
	end
end

-- A recast can outlast the first spell, but must not cut it short or apply its changes twice.
function effect_extend( e, frames )
	local p = effect_params( e )
	local age = p.born and math.max( 0, effect_age( p ) ) or 0
	if age + frames > p.frames then effect_set( e, "frames", age + frames ) end
	return p
end

-- The quill uses its caster's fire button while it exists. An early removal must release it, too.
-- Older saves kept only a deadline for the whole run. Ignore deadlines longer than any quill lasts.
BUSY_VAR = "witch_notebook.busy_until"
local QUILL_LONGEST = 60 * 60
function book_busy( now, owner )
	local busy = tonumber( GlobalsGetValue( BUSY_VAR, "0" ) ) or 0
	if now < busy and busy - now <= QUILL_LONGEST then return true end
	for _, e in ipairs( EntityGetWithTag( "witch_water_quill" ) or {} ) do
		if EntityGetIsAlive( e ) then
			local p = effect_params( e )
			if p.owner == owner and ( not p.born or now - p.born < p.frames ) then return true end
		end
	end
	return false
end

-- Some PhysicsBody2 props discard their entity after initialization. A tracer
-- marker can follow the remaining Box2D body without modifying the prop itself.
function effect_tracer_position( id )
	local body = tonumber( effect_params( id ).witch_tracer_body )
	if body and body ~= 0 then
		local px, py = PhysicsBodyIDGetWorldCenter( math.floor( body ) )
		if not px then EntityKill( id ); return end
		local x, y = PhysicsPosToGamePos( px, py )
		EntitySetTransform( id, x, y )
		return x, y
	end
	return EntityGetTransform( EntityGetRootEntity( id ) )
end

-- the caster (or whoever the effect is on), if still there
function effect_owner( p )
	local id = math.floor( ( p.owner or 0 ) + 0.5 )
	if id > 0 and EntityGetIsAlive( id ) then return id end
end

-- Recasts and resumed legacy effects share one removal hook.
function effect_release_on_removal( e )
	if not EntityGetFirstComponentIncludingDisabled( e, "LuaComponent", "witch_release" ) then
		EntityAddComponent2( e, "LuaComponent", { _tags = "witch_release", script_source_file = EFFECTS .. "release.lua",
			execute_on_removed = true, execute_every_n_frame = -1 } )
	end
end

-- Pegasus may expire normally or disappear with its entity. A later
-- change by another spell or mod takes precedence in both cases.
function effect_restore_gravity( platforming, gravity )
	if not platforming or not gravity then return end
	local current = ComponentGetValue2( platforming, "pixel_gravity" )
	if math.abs( current - gravity * 0.3 ) < 0.001 then ComponentSetValue2( platforming, "pixel_gravity", gravity ) end
end

-- Its time is up: the effect ends. True when it did.
function effect_done( e, p, age )
	if age >= p.frames then
		EntityKill( e )
		return true
	end
end

-- a light of the effect's own, fading out over 'fade' seconds when it ends
function effect_glow( e, r, g, b, radius, fade )
	return EntityAddComponent2( e, "LightComponent", { radius = radius, r = r, g = g, b = b, fade_out_time = fade } )
end

-- the effect follows its owner; returns the owner's position, or nil when the owner is gone (the effect ends)
function effect_follow( e, p, dy )
	local owner = effect_owner( p )
	if not owner then
		EntityKill( e )
		return
	end
	local x, y = EntityGetTransform( owner )
	EntitySetTransform( e, x, y + ( dy or 0 ) )
	return owner, x, y + ( dy or 0 )
end

function player_entity()
	return ( EntityGetWithTag( "player_unit" ) or {} )[1]
end

-- A caster's newest live cloak directs both the initial cast and its held streams.
-- An older, longer-lasting cloak can still work when the newest one fades.
function effect_remote( owner )
	local latest, born
	for _, e in ipairs( EntityGetAllChildren( owner, "witch_remote_cloak" ) or {} ) do
		local p = effect_params( e )
		if p.born and effect_age( p ) < p.frames and ( not born or p.born >= born ) then
			latest, born = e, p.born
		end
	end
	return latest
end

-- the element's color for particles; 'element' may be empty (a misfire, a seal without a sigil)
function effect_color( element, white, alpha )
	if not element or element == "" or not DICTIONARY_ELEMENTS[element] then element = "light" end
	return fx_color( element, white, alpha )
end

-- living creatures around x, y except the caster and what the caster's magic made for enemies to attack (the golem,
-- the puppets: 'witch_decoy'): enemies, animals, and the player too when 'with_player'
function creatures_in( x, y, r, caster, with_player )
	local out, seen = {}, {}
	for _, tag in ipairs( { "enemy", "mortal" } ) do
		for _, id in ipairs( EntityGetInRadiusWithTag( x, y, r, tag ) or {} ) do
			if not seen[id] and id ~= caster and not EntityHasTag( id, "witch_decoy" ) and ( with_player or not EntityHasTag( id, "player_unit" ) )
				and EntityGetFirstComponent( id, "DamageModelComponent" ) then
				seen[id] = true
				out[#out + 1] = id
			end
		end
	end
	return out
end

-- the creature nearest to x, y within r (not the caster, not the player)
function nearest_creature( x, y, r, caster )
	local best, best_d
	for _, id in ipairs( creatures_in( x, y, r, caster ) ) do
		local ex, ey = EntityGetTransform( id )
		local d = ( ex - x ) ^ 2 + ( ey - y ) ^ 2
		if not best_d or d < best_d then best, best_d = id, d end
	end
	return best
end

-- The hitbox's center relative to the entity origin, and its half-width and half-height.
-- Some creatures have their origin at their feet, others near their middle.
function creature_box( id )
	local box = EntityGetFirstComponentIncludingDisabled( id, "HitboxComponent" )
	if box then
		local x0, x1 = ComponentGetValue2( box, "aabb_min_x" ), ComponentGetValue2( box, "aabb_max_x" )
		local y0, y1 = ComponentGetValue2( box, "aabb_min_y" ), ComponentGetValue2( box, "aabb_max_y" )
		if type( x0 ) == "number" and type( x1 ) == "number" and type( y0 ) == "number" and type( y1 ) == "number" and y0 < y1 then
			return ( x0 + x1 ) / 2, ( y0 + y1 ) / 2, math.abs( x1 - x0 ) / 2, ( y1 - y0 ) / 2
		end
	end
end

-- How far the middle is above the origin (negative: up), and half the diagonal.
function creature_body( id )
	local _, oy, w, h = creature_box( id )
	if oy then return oy, math.sqrt( w * w + h * h ) end
	return -5, 8
end

-- Position-only spells must not reset a creature's facing, rotation or size.
function effect_reposition( id, x, y )
	local _, _, rotation, sx, sy = EntityGetTransform( id )
	EntitySetTransform( id, x, y, rotation, sx, sy )
end

-- a creature's own velocity (characters) or nil
function creature_velocity( id )
	local cd = EntityGetFirstComponent( id, "CharacterDataComponent" )
	if cd then return cd, ComponentGetValue2( cd, "mVelocity" ) end
	local v = EntityGetFirstComponent( id, "VelocityComponent" )
	if v then return v, ComponentGetValue2( v, "mVelocity" ) end
end

function push_creature( id, vx, vy, set )
	local comp, ox, oy = creature_velocity( id )
	if not comp then return end
	if set then ComponentSetValue2( comp, "mVelocity", vx, vy ) else ComponentSetValue2( comp, "mVelocity", ox + vx, oy + vy ) end
end

-- pushes a creature away from (or, negative, towards) x, y
function push_from( id, x, y, strength )
	local ex, ey = EntityGetTransform( id )
	local dx, dy = ex - x, ey - y
	local d = math.max( 1, math.sqrt( dx * dx + dy * dy ) )
	push_creature( id, dx / d * strength, dy / d * strength )
end

-- Holds a creature where it is for 'frames' (bound by a ribbon, frozen in time, sealed with wax, in a ball of water):
-- effects/held.lua keeps it in place and lets it go by itself. look: ribbon, time, wax, water, sand. 'extra': more
-- parameters for the look (the Water Cage's: which cage, and where its middle is)
function hold_creature( id, frames, look, element, caster, extra )
	if not EntityGetIsAlive( id ) then return end
	local was = held_as( id, look or "ribbon" )
	if was and look == "time" then
		effect_extend( was, frames )
		return was
	end
	if was then EntityKill( was ) end
	local x, y = EntityGetTransform( id )
	local params = { frames = frames, element = element or "light", hx = x, hy = y, owner = id, caster = caster or 0 }
	for k, v in pairs( extra or {} ) do params[k] = v end
	local e = effect_spawn( "held", look or "ribbon", x, y, params )
	EntityAddChild( id, e )
	return e
end

-- how a creature held by an element looks (hold_creature): water and sand have their own, the rest stand still in time
HIT_LOOK = { water = "water", ice = "water", storm = "water", steam = "water", sand = "sand", earth = "sand", stone = "sand",
	mud = "sand", sandstorm = "sand" }

-- Reflection (a field, a sphere, a wave): enemies' projectiles between lo and hi from x, y that are coming in turn back
-- the way they came, as the caster's own
function reflect_projectiles( x, y, lo, hi, owner, in_stroke )
	local genome = owner ~= 0 and EntityGetFirstComponent( owner, "GenomeDataComponent" )
	for _, id in ipairs( EntityGetInRadiusWithTag( x, y, hi, "projectile" ) or {} ) do
		local proj = EntityGetFirstComponent( id, "ProjectileComponent" )
		local vel = EntityGetFirstComponent( id, "VelocityComponent" )
		if proj and vel and ComponentGetValue2( proj, "mWhoShot" ) ~= owner then
			local px, py = EntityGetTransform( id )
			local dx, dy = px - x, py - y
			local vx, vy = ComponentGetValue2( vel, "mVelocity" )
			if dx * dx + dy * dy >= lo * lo and dx * vx + dy * vy < 0 and ( not in_stroke or in_stroke( px, py ) ) then
				ComponentSetValue2( vel, "mVelocity", -vx, -vy )
				ComponentSetValue2( proj, "mWhoShot", owner )
				if genome then ComponentSetValue2( proj, "mShooterHerdId", ComponentGetValue2( genome, "herd_id" ) ) end
				fx_burst( px, py, fx_color( "air", 1 ), 8, 40, 0.3 )
			end
		end
	end
end

-- Reflection on a creature forms a small ward centred on its body.
function sculpture_reflection( p, age, x, y )
	if ( p.reflect or 0 ) <= 0 or age >= p.frames then return end
	local radius = ( 13 + 4 * math.min( 3, p.reflect ) ) * ( p.big or 1 )
	if age % 3 == 0 then reflect_projectiles( x, y, 0, radius, p.owner or 0 ) end
	if age % 6 == 0 then
		fx_ring( x, y, radius, effect_color( p.element or "light", 0.6, 0.55 ), 18, 0, 0.12 )
	end
end

-- the effect that holds the creature with this look, if any
function held_as( id, look )
	for _, child in ipairs( EntityGetAllChildren( id ) or {} ) do
		if EntityGetName( child ) == "witch_held_" .. look then return child end
	end
end

-- the kind of damage an element deals most, as EntityInflictDamage names it
function effect_damage_kind( element )
	local kind = dictionary_main_damage( DICTIONARY_LOOKS[element] )
	return DICTIONARY_DAMAGE_TYPES[kind] or "DAMAGE_PROJECTILE"
end

-- Damage done by the seal's caster
function seal_damage( target, amount, kind, caster, x, y )
	if not EntityGetIsAlive( target ) then return end
	local tx, ty = EntityGetTransform( target )
	EntityInflictDamage( target, amount, kind or "DAMAGE_PROJECTILE", "Seal", "NONE", 0, 0, caster or 0, x or tx, y or ty, 0 )
end

-- A status effect (data/entities/misc/effect_*.xml) for 'frames'
function give_effect( target, file, frames )
	local eff = LoadGameEffectEntityTo( target, file )
	if eff and eff ~= 0 and frames then
		local comp = EntityGetFirstComponentIncludingDisabled( eff, "GameEffectComponent" )
		if comp then ComponentSetValue2( comp, "frames", math.floor( frames ) ) end
	end
	return eff
end

-- Ends game effects (FROZEN, ON_FIRE, BLINDNESS...) and stains (WET, OILED...) on the target
function clear_effects( target, names )
	for _, name in ipairs( names ) do
		local comp = GameGetGameEffect( target, name )
		if comp and comp ~= 0 then ComponentSetValue2( comp, "frames", 1 ) end
		EntityRemoveStainStatusEffect( target, name, 0 )
	end
end
DIRT = { "WET", "OILED", "BLOODY", "SLIMY", "RADIOACTIVE", "POISONED", "ON_FIRE", "JARATE" }

-- where a ray from x, y going dx, dy first hits ground, within 'len' (or the end of the ray)
function ground_along( x, y, dx, dy, len )
	local hit, hx, hy = RaytraceSurfaces( x, y, x + dx * len, y + dy * len )
	if hit then return hx, hy, true end
	return x + dx * len, y + dy * len, false
end

-- the ground under x, y (within 'depth'), or nil
function ground_below( x, y, depth )
	local hit, hx, hy = RaytracePlatforms( x, y, x, y + ( depth or 200 ) )
	if hit then return hx, hy end
end

-- the solid piece an element sets into (Solidification, the Rampart): its kind, stone by default
SOLID_PIECES = { water = "ice_block", ice = "ice_block", storm = "ice_block", frost = "ice_block", crystal = "crystal_block",
	sand = "sand_block", sandstorm = "sand_block", mud = "sand_block", light = "light_plank", beam = "light_plank" }

-- A solid piece (entities/solid/<kind>.xml: a static body one can stand on) at x, y; it crumbles after 'frames'
function solid_piece( kind, x, y, frames )
	local e = EntityLoad( SOLID .. kind .. ".xml", x, y )
	if frames then EntityAddComponent2( e, "LifetimeComponent", { lifetime = math.floor( frames ) } ) end
	return e
end

-- Turns materials around the effect into others while it lasts (the game's own conversion, a circle)
function convert_around( e, from, to, radius, steps )
	return EntityAddComponent2( e, "MagicConvertMaterialComponent", {
		from_material_array = from, to_material_array = to, radius = math.floor( radius ), is_circle = true,
		loop = true, kill_when_finished = false, steps_per_frame = steps or 4,
	} )
end

-- Material sets for conversions: every name must exist (tests/effects_smoke.py checks them)
MELTS = { from = "snow,snow_sticky,ice_static,ice,ice_glass,ice_cold_static,ice_cold_glass,ice_blood_static,ice_slime_static",
	to = "water,water,water,water,water,water,water,blood,slime" }
FOULS = { from = "water_swamp,swamp,radioactive_liquid,poison,slime,water_salt,pus,cursed_liquid,mud,urine,acid",
	to = "water,water,water,water,water,water,water,water,water,water,water" }
-- Purify: what the seal on the waste purification pot makes clean - acid, poison and toxic sludge, slimes, foul
-- and salt water, blood and other filth. Every cell becomes a cell of water; none is added.
PURIFIES = { from = FOULS.from .. ",radioactive_liquid_yellow,radioactive_liquid_fading,slime_green,slime_yellow,vomit,blood,blood_fungi,blood_worm,blood_cold,material_darkness",
	to = FOULS.to .. ",water,water,water,water,water,water,water,water,water,water" }
-- Integration: loose sand and earth come back together into stone, loose snow into packed snow - cell for cell,
-- the Wall Breaker's work undone. Nothing is added.
INTEGRATES = { from = "sand,sand_blue,sand_surface,soil,soil_lush,soil_dead,soil_dark,soil_lush_dark,fungisoil,snow,snow_sticky",
	to = "rock_static,rock_static,rock_static,rock_static,rock_static,rock_static,rock_static,rock_static,rock_static,snow_static,snow_static" }
BOILS = { from = "water,water_salt,water_swamp,swamp,water_ice,blood_cold,mud,urine",
	to = "steam,steam,steam,steam,steam,steam,steam,steam" }
FREEZES = { from = "water,water_salt,water_swamp,swamp,blood,slime,mud",
	to = "ice_static,ice_static,ice_static,ice_static,ice_blood_static,ice_slime_static,ice_static" }

local SOUND = {
	magic = { "data/audio/Desktop/projectiles.bank", "projectiles/magic/create" },
	fire_jet = { "data/audio/Desktop/projectiles.bank", "player_projectiles/flamethrower/create" },
	fire_shot = { "data/audio/Desktop/projectiles.bank", "player_projectiles/bullet_fire_heavy/create" },
	fire_ring = { "data/audio/Desktop/projectiles.bank", "player_projectiles/circle_of/create" },
	fire_blast = { "data/audio/Desktop/explosion.bank", "explosions/magic_rocket_big" },
	laser = { "data/audio/Desktop/projectiles.bank", "player_projectiles/bullet_laser/create" },
	teleport = { "data/audio/Desktop/misc.bank", "misc/teleport_use" },
	grow = { "data/audio/Desktop/misc.bank", "misc/root_grow" },
	curse = { "data/audio/Desktop/misc.bank", "game_effect/polymorph/create" },
	angry = { "data/audio/Desktop/event_cues.bank", "event_cues/angered_the_gods/create" },
	statue = { "data/audio/Desktop/animals.bank", "animals/statue/appear" },
	earth = { "data/audio/Desktop/projectiles.bank", "player_projectiles/crumbling_earth/create" },
	beam = { "data/audio/Desktop/misc.bank", "misc/beam_from_sky_hit" },
	heart = { "data/audio/Desktop/event_cues.bank", "event_cues/heart_fullhp/create" },
	spark = { "data/audio/Desktop/projectiles.bank", "player_projectiles/bullet_lightning/create" },
	gust = { "data/audio/Desktop/projectiles.bank", "player_projectiles/bullet_burst_of_air/create" },
}

function effect_sound( event, x, y )
	local s = SOUND[event] or SOUND.magic
	GamePlaySound( s[1], s[2], x, y )
end

-- A looping sound owned by the source, so movement and destruction also
-- move/stop it. Reuse the saved component on renewal and after reload.
-- Disabled sources (e.g. a plume submerged in water) can resume without stacking.
function effect_loop( e, active, file, event )
	local comp
	for _, c in ipairs( EntityGetComponentIncludingDisabled( e, "AudioLoopComponent" ) or {} ) do
		if ComponentGetValue2( c, "event_name" ) == event then comp = c; break end
	end
	if not comp then
		comp = EntityAddComponent2( e, "AudioLoopComponent", { _enabled = active, file = file, event_name = event,
			auto_play_if_enabled = true, play_on_component_enable = true } )
	end
	if ComponentGetIsEnabled( comp ) ~= active then EntitySetComponentIsEnabled( e, comp, active ) end
end

-- Vanilla torch crackle.
function effect_fire_loop( e, active )
	effect_loop( e, active, "data/audio/Desktop/projectiles.bank", "player_projectiles/torch/loop" )
end

-- A spell held with a book (cast.lua spellbook_use sets channel_book and channel_spell): the caster and their
-- controls while fire is still held with that book in hand and that page active, nil once it is let go.
-- Live controls are read here, so releasing or switching items ends the spell even if the book's own
-- enabled_in_hand script is disabled, or its entity is dropped or deleted.
function effect_channel( p )
	dofile_once( "mods/witch_notebook/files/books.lua" )
	local owner = effect_owner( p )
	local book = p.channel_book
	local controls = owner and EntityGetFirstComponent( owner, "ControlsComponent" )
	local inv = owner and EntityGetFirstComponent( owner, "Inventory2Component" )
	if not controls or not inv or not book or book <= 0 or not EntityGetIsAlive( book )
		or EntityGetRootEntity( book ) ~= owner
		or ComponentGetValue2( inv, "mActiveItem" ) ~= book
		or ComponentGetValue2( controls, "enabled" ) == false
		or not ComponentGetValue2( controls, "mButtonDownFire" )
		or GlobalsGetValue( book_var( book_key_of( book ), "active_spell" ), "" ) ~= p.channel_spell
		or book_busy( run_frame(), owner ) then
		return
	end
	return owner, controls
end

-- A sigil's shape as points (templates.lua TEMPLATES_SIGILS): { { x, y } } around 0, 0 within -0.5..0.5, for the
-- sculptures drawn in the air with particles; cached
local shapes = {}
function sigil_points( key, step )
	local cached = shapes[key]
	if cached then return cached end
	dofile_once( "mods/witch_notebook/files/templates.lua" )
	local variants = TEMPLATES_SIGILS and TEMPLATES_SIGILS[key]
	local template = variants and variants[1] -- its first drawing: a list of strokes of { x, y }
	local pts = {}
	if template then
		local minx, miny, maxx, maxy = math.huge, math.huge, -math.huge, -math.huge
		for _, stroke in ipairs( template ) do
			for _, q in ipairs( stroke ) do
				minx, maxx = math.min( minx, q[1] ), math.max( maxx, q[1] )
				miny, maxy = math.min( miny, q[2] ), math.max( maxy, q[2] )
			end
		end
		local size = math.max( maxx - minx, maxy - miny, 1e-6 )
		local cx, cy = ( minx + maxx ) / 2, ( miny + maxy ) / 2
		step = ( step or 0.035 ) * size
		for _, stroke in ipairs( template ) do
			for i = 1, #stroke do
				local a, b = stroke[i], stroke[i + 1] or stroke[i]
				local d = math.sqrt( ( b[1] - a[1] ) ^ 2 + ( b[2] - a[2] ) ^ 2 )
				local n = math.max( 1, math.floor( d / step ) )
				for k = 0, n - 1 do
					local t = k / n
					pts[#pts + 1] = { ( a[1] + ( b[1] - a[1] ) * t - cx ) / size, ( a[2] + ( b[2] - a[2] ) * t - cy ) / size }
				end
			end
		end
	end
	if #pts == 0 then
		for i = 0, 23 do pts[#pts + 1] = { 0.4 * math.cos( i / 24 * 2 * math.pi ), 0.4 * math.sin( i / 24 * 2 * math.pi ) } end
	end
	shapes[key] = pts
	return pts
end

-- The shape drawn with particles at x, y: 'size' pixels big, turned by 'angle', mirrored when 'flip'
function draw_shape( pts, x, y, size, angle, flip, color, life, share, vx, vy )
	local c, s = math.cos( angle or 0 ), math.sin( angle or 0 )
	local fx = flip and -1 or 1
	for i = 1, #pts do
		if not share or Random( 0, 1000 ) < share * 1000 then
			local px, py = pts[i][1] * size * fx, pts[i][2] * size
			fx_dot( x + px * c - py * s, y + px * s + py * c, color, vx or 0, vy or 0, life or 0.1 )
		end
	end
end
