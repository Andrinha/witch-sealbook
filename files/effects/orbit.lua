-- Lights and drops circling the caster (manifest.lua): the Carousel of Lights, a ring of the element (regions
-- pointing at each other: the magic on the ring's line), Floating Drops.

local MODES = {}

local function circle( e, p, age, n, radius, draw, touch )
	local owner, x, y = effect_follow( e, p, -6 )
	if not owner then return end
	if age >= p.frames then
		EntityKill( e )
		return
	end
	local grow = math.min( 1, age / 20 )
	for i = 0, n - 1 do
		local a = age * ( p.speed or 0.06 ) + i / n * 2 * math.pi
		local r = radius( i, age ) * grow
		local px, py = x + math.cos( a ) * r, y + math.sin( a ) * r * ( p.flat or 0.8 )
		draw( px, py, a, i )
		if age % 4 == i % 4 then
			for _, id in ipairs( creatures_in( px, py, 7, owner ) ) do touch( id, px, py ) end
		end
	end
	return owner
end

-- Carousel of Lights: orbiting illumination, an interpretation of the redraw; round the sigil of another element that
-- gives light (fire, flickering light, unburning flames), lights of that element
MODES.carousel = function( e, p, age )
	local element = DICTIONARY_ELEMENTS[effect_text( p.element )] and p.element or "light"
	local big = p.big or 1 -- Expansion
	local owner = circle( e, p, age, p.count or 6, function( i, age ) return ( 22 + 6 * math.sin( age * 0.05 + i ) ) * big end,
		function( px, py, a, i )
			local fade = math.min( 1, ( p.frames - age ) / 40 )
			fx_ring( px, py, 2, effect_color( element, 0.6, fade * 0.7 ), 12, 0, 0.06 )
			fx_dot( px, py, effect_color( element, 1, fade ), 0, 0, 0.08 )
			for k = 1, 5 do
				fx_dot( px + math.sin( a ) * k, py - math.cos( a ) * k * 0.8,
					effect_color( element, 0.3, fade * ( 1 - k / 6 ) * 0.4 ), 0, 0, 0.08 )
			end
		end,
		function() end )
	if owner and age == 0 then
		effect_sound( "magic", EntityGetTransform( e ) )
		effect_lamp_light( e, p )
	end
end

-- Fire from a light on the drawn ellipse. Projecting the enemy onto a circle gives no direction at
-- the centre, and can put the shot right on its target or in the rock behind it.
local function guardian_origin( lights, x, y, tx, ty )
	local nearest, sx, sy
	for _, light in ipairs( lights ) do
		local d = ( light.x - tx ) ^ 2 + ( light.y - ty ) ^ 2
		if d >= 1 and ( not nearest or d < nearest ) and not RaytraceSurfaces( x, y, light.x, light.y )
			and not RaytraceSurfaces( light.x, light.y, tx, ty ) then
			nearest, sx, sy = d, light.x, light.y
		end
	end
	return sx, sy
end

-- a ring of the element round the caster: it strikes what it touches; water puts out fire on the caster. Its resonances
-- (resonances.lua): 'reflect' (Halo) - enemy shots that reach the ring turn back; 'blades' (Blade Dance) - the lights are
-- blades that cut; 'guard' (Guardian Lights) - when an enemy comes near, a light leaves the ring and flies at it as a shot
MODES.ring = function( e, p, age )
	local look = DICTIONARY_LOOKS[p.element] or {}
	local blades = p.blades == 1
	local lights = p.guard == 1 and age >= 20 and age % RESONANCE_AMOUNTS.guardian().every == 0 and {} or nil
	local owner = circle( e, p, age, p.count or 10, function( i, age ) return p.radius or 24 end,
		function( px, py, a, i )
			if lights then lights[#lights + 1] = { x = px, y = py } end
			if blades then
				-- a blade along the ring, its middle bright
				for k = -1, 1 do
					fx_dot( px - math.sin( a ) * k * 2, py + math.cos( a ) * k * 2 * ( p.flat or 0.8 ),
						effect_color( p.element, k == 0 and 0.95 or 0.5 ), 0, 0, 0.05 )
				end
			else
				fx_dot( px, py, effect_color( p.element, 0.3 ), 0, 0, 0.06 )
			end
			if i % 2 == 0 then fx_dot( px, py, effect_color( p.element, 0.8, 0.8 ), -math.sin( a ) * 15, math.cos( a ) * 15, 0.2 ) end
			if look.material and Random( 1, 40 ) == 1 then GameCreateCosmeticParticle( look.material, px, py, 1, 0, 0, 0, 0.3, 0.5, true, false, false, false, 0, 0 ) end
		end,
		function( id, px, py )
			if blades then
				seal_damage( id, 0.15 * ( p.power or 1 ), "DAMAGE_SLICE", p.owner, px, py )
				push_from( id, px, py, 60 )
				return
			end
			seal_damage( id, 0.1 * ( p.power or 1 ), "DAMAGE_PROJECTILE", p.owner, px, py )
			if look.status and look.status ~= "" then give_effect( id, look.status ) end
			push_from( id, px, py, 60 )
		end )
	if owner and age == 0 then effect_sound( "magic", EntityGetTransform( e ) ) end -- the lights ring in
	if owner and lights and ( p.count or 0 ) > 0 then
		local x, y = EntityGetTransform( e )
		local reach = RESONANCE_AMOUNTS.guardian().reach
		local best_d, bx, by
		for _, id in ipairs( creatures_in( x, y, reach, owner ) ) do
			local ex, ey = EntityGetTransform( id )
			ey = ey + creature_body( id )
			local d = ( ex - x ) ^ 2 + ( ey - y ) ^ 2
			if ( not best_d or d < best_d ) and not RaytraceSurfaces( x, y, ex, ey ) then best_d, bx, by = d, ex, ey end
		end
		local sx, sy
		if best_d then sx, sy = guardian_origin( lights, x, y, bx, by ) end
		if sx then
			local look = DICTIONARY_LOOKS[p.element] and p.element or "light"
			local shot = EntityLoad( carrier_file( look, "bolt" ), sx, sy )
			GameShootProjectile( owner, sx, sy, bx, by, shot, true )
			p.count = p.count - 1
			effect_set( e, "count", p.count )
			if p.count <= 0 then
				EntityKill( e )
				return
			end
		end
	end
	if owner and p.reflect == 1 then
		local x, y = EntityGetTransform( e )
		local r = ( p.radius or 24 ) * math.min( 1, age / 20 )
		reflect_projectiles( x, y, math.max( 0, r - 8 ), r + 8, owner )
	end
	if owner and age % 30 == 0 and ( p.element == "water" or p.element == "storm" or p.element == "ice" ) then
		clear_effects( owner, { "ON_FIRE" } )
	end
end

-- Envelopment: the element wraps round the creature a projectile hit and keeps striking it
MODES.envelop = function( e, p, age )
	local target, x, y = effect_follow( e, p, -5 )
	if not target then return end
	if age >= p.frames then
		fx_burst( x, y, effect_color( p.element, 0.6 ), 16, 40, 0.4 )
		EntityKill( e )
		return
	end
	local look = DICTIONARY_LOOKS[p.element] or {}
	local r = 10 - 3 * math.min( 1, age / 20 )
	for i = 0, 7 do
		local a = age * 0.15 + i / 8 * 2 * math.pi
		fx_dot( x + math.cos( a ) * r, y + math.sin( a ) * r * 0.8, effect_color( p.element, 0.4 ), 0, 0, 0.06 )
	end
	if age % 20 == 0 then
		local kind = look.damage and look.damage.fire and "DAMAGE_FIRE" or "DAMAGE_PROJECTILE"
		seal_damage( target, 0.1 * ( p.power or 1 ), kind, p.caster, x, y )
		if look.status and look.status ~= "" then give_effect( target, look.status ) end
	end
end

EFFECT_MODES.orbit = MODES
