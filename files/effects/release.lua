-- A dispelled effect never reaches the final frame in run.lua.
dofile_once( "mods/witch_notebook/files/effects/lib.lua" )

local e = GetUpdatedEntityID()
local p = effect_params( e )
if p.mode == "gaze" then
	GameSetCameraFree( false )
elseif p.mode == "pegasus" then
	local owner = EntityGetParent( e )
	if owner == 0 then owner = effect_owner( p ) end
	if owner and EntityGetIsAlive( owner ) then
		effect_restore_gravity( EntityGetFirstComponentIncludingDisabled( owner, "CharacterPlatformingComponent" ), p.gravity )
	end
end
