-- Weather resonances interact through real water and the game's WET effect.
-- A spell may be saved mid-cast: progress and struck creatures stay on its entity.
local modes = {}

-- A six-pixel ice block per stride. Test the leading face, ahead of the
-- previous block, so the road never runs into its own ice.
function modes.road( e, p, age, x, y )
	if age >= p.steps * 2 then EntityKill( e ); return end
	if age % 2 ~= 0 then return end
	local nx, ny = x + p.dx, y + p.dy
	local edge = nx + p.dx / 2
	if RaytraceSurfaces( nx - p.dx / 3, ny, edge, ny )
		or RaytraceSurfaces( edge, ny - 3, edge, ny + 3 )
		or RaytraceSurfaces( nx, ny - 3, nx, ny + 3 ) then
		EntityKill( e )
		return
	end
	EntitySetTransform( e, nx, ny )
	if age == 0 then
		effect_sound( "grow", nx, ny )
		convert_around( e, FREEZES.from, FREEZES.to, 3, 3 )
	end
	solid_piece( "ice_block", nx, ny, p.life )
	fx_ring( nx, ny, 3, effect_color( "crystal", 0.8 ), 7, 12, 0.18 )
end

-- The cloud keeps raining at the last position if the thread is cut.
function modes.rain( e, p, age, x, y )
	if effect_done( e, p, age ) then return end
	if age % 3 ~= 0 then return end
	local target = p.target
	if target > 0 and EntityGetIsAlive( target ) then
		local tx, ty = EntityGetTransform( target )
		ty = ty + creature_body( target )
		x, y = tx, ty - 28
		EntitySetTransform( e, x, y )
		if age % 30 == 0 and not RaytraceSurfaces( x, y, tx, ty ) then
			clear_effects( target, { "ON_FIRE" } )
			local wet = GameGetGameEffect( target, "WET" )
			if wet and wet ~= 0 then
				local left = ComponentGetValue2( wet, "frames" )
				if left >= 0 and left < p.wet then ComponentSetValue2( wet, "frames", p.wet ) end
			else
				give_effect( target, MISC .. "effect_wet.xml", p.wet )
			end
		end
	end
	local c = effect_color( p.element, 0.7, 0.8 )
	for i = -3, 3 do
		fx_dot( x + i * 3, y + math.sin( age * 0.1 + i ) * 2, c, 0, 0, 0.13 )
	end
	GameCreateParticle( "water", x + Random( -8, 8 ), y + 2, p.drops, 0, 90, false, false, true )
	if p.extra and age % 6 == 0 then
		GameCreateParticle( p.extra, x + Random( -8, 8 ), y + 2, 1, 0, 60, false, false, true )
	end
end

-- Project each body onto the visible part of the thread. Wet bodies can
-- draw a longer side arc, but it too needs a clear path.
function modes.wire( e, p, age, x, y )
	local owner = effect_owner( p )
	if not owner or age >= p.frames then EntityKill( e ); return end
	if age % 3 ~= 0 then return end
	local ox, oy = EntityGetTransform( owner )
	oy = oy - 4
	local dx, dy = x - ox, y - oy
	if dx * dx + dy * dy > p.reach * p.reach then
		fx_ring( x, y, 4, effect_color( "thunder", 0.8 ), 10, 32, 0.2 )
		EntityKill( e )
		return
	end
	local blocked, hx, hy = RaytraceSurfaces( ox, oy, x, y )
	if blocked then dx, dy = hx - ox, hy - oy end
	local len2 = dx * dx + dy * dy
	local c = effect_color( "thunder", 0.75 )
	fx_ring( x, y, 4 + math.sin( age * 0.2 ), c, 6, 0, 0.08 )
	fx_line( ox, oy, ox + dx, oy + dy, c, 3, 0.065, 0 )
	if age % 15 ~= 0 or len2 < 1 then return end
	local n = 0
	local radius = math.sqrt( len2 ) * 0.5 + p.wet_width + 10
	for _, id in ipairs( creatures_in( ox + dx * 0.5, oy + dy * 0.5, radius, owner ) ) do
		local ex, ey = EntityGetTransform( id )
		ey = ey + creature_body( id )
		local t = math.min( 1, math.max( 0, ( ( ex - ox ) * dx + ( ey - oy ) * dy ) / len2 ) )
		local ax, ay = ox + t * dx, oy + t * dy
		local reach = GameGetGameEffectCount( id, "WET" ) > 0 and p.wet_width or p.width
		if ( ex - ax ) ^ 2 + ( ey - ay ) ^ 2 <= reach * reach and not RaytraceSurfaces( ax, ay, ex, ey ) then
			fx_line( ax, ay, ex, ey, c, 1, 0.15, 0 )
			seal_damage( id, 0.08 * p.power, "DAMAGE_ELECTRICITY", owner, ex, ey )
			n = n + 1
			if n == 4 then break end
		end
	end
	if n > 0 then effect_sound( "spark", x, y ) end
end

function modes.kettle( e, p, age, x, y )
	if effect_done( e, p, age ) then return end
	if age == 0 then
		convert_around( e, BOILS.from, BOILS.to, p.r, 3 )
		effect_sound( "fire_jet", x, y )
	end
	if age % 6 ~= 0 then return end
	local c = effect_color( "fire", 0.6, 0.75 )
	for i = 1, 12 do
		local angle = i * math.pi / 6 + age * 0.02
		fx_dot( x + math.cos( angle ) * p.r, y + math.sin( angle ) * p.r, c, 0, -12, 0.22 )
	end
	if age % 12 ~= 0 then return end
	local hit, changed = effect_targets( p.hit ), false
	for _, id in ipairs( creatures_in( x, y, p.r, p.owner ) ) do
		if GameGetGameEffectCount( id, "WET" ) > 0 and not effect_has_target( hit, id ) then
			local ex, ey = EntityGetTransform( id )
			ey = ey + creature_body( id )
			if not RaytraceSurfaces( x, y, ex, ey ) then
				hit[effect_link( id )], changed = true, true
				clear_effects( id, { "WET" } )
				GameCreateParticle( "steam", ex, ey, 10, 0, -80, false, false, true )
				push_creature( id, 0, -175 )
				seal_damage( id, 0.55 * p.power, "DAMAGE_PHYSICS_HIT", p.owner, ex, ey )
			end
		end
	end
	if changed then effect_save_targets( e, "hit", hit ) end
end

EFFECT_MODES.weather = modes
