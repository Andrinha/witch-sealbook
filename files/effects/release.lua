-- A dispelled effect never reaches the final frame in run.lua.
dofile_once( "mods/witch_notebook/files/effects/lib.lua" )

local e = GetUpdatedEntityID()
local p = effect_params( e )
if p.kind == "held" then
	dofile_once( EFFECTS .. "held.lua" )
	effect_release_held( e, p )
elseif p.mode == "stopped" then
	local id = EntityGetParent( e )
	if id ~= 0 and EntityGetIsAlive( id ) then
		local vel = EntityGetFirstComponentIncludingDisabled( id, "VelocityComponent" )
		if vel then
			local vx, vy = ComponentGetValue2( vel, "mVelocity" )
			if vx == 0 and vy == 0 then ComponentSetValue2( vel, "mVelocity", p.vx, p.vy ) end
		end
	end
elseif p.mode == "disguise" and EntityHasTag( e, "witch_disguise" ) then
	local owner = effect_owner( p )
	if owner then
		dofile_once( EFFECTS .. "aura.lua" )
		effect_shed_guise( owner )
	end
elseif p.mode == "gaze" then
	GameSetCameraFree( false )
elseif p.mode == "pegasus" then
	local owner = EntityGetParent( e )
	if owner == 0 then owner = effect_owner( p ) end
	if owner and EntityGetIsAlive( owner ) then
		effect_restore_gravity( EntityGetFirstComponentIncludingDisabled( owner, "CharacterPlatformingComponent" ), p.gravity )
	end
end
