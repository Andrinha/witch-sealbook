-- The configurable key used to open or close a book. Values are Noita keycodes (data/scripts/debug/keycodes.lua).
-- settings.lua keeps its own copy of KEY_NAMES (it can't load this file); change both together.
BOOK_OPEN_KEY_SETTING = "witch_notebook.open_key"
local DEFAULT_OPEN_KEY = 5 -- B
local KEY_NAMES = {}
for code = 4, 29 do KEY_NAMES[code] = string.char( string.byte( "A" ) + code - 4 ) end
for code = 30, 38 do KEY_NAMES[code] = tostring( code - 29 ) end
KEY_NAMES[39] = "0"
local OTHER_KEYS = {
	[40] = "Enter", [42] = "Backspace", [43] = "Tab", [44] = "Space",
	[45] = "-", [46] = "=", [47] = "[", [48] = "]", [49] = "Backslash",
	[51] = ";", [52] = "'", [53] = "`", [54] = ",", [55] = ".", [56] = "/",
	[57] = "Caps Lock", [70] = "Print Screen", [71] = "Scroll Lock", [72] = "Pause",
	[73] = "Insert", [74] = "Home", [75] = "Page Up", [76] = "Delete", [77] = "End",
	[78] = "Page Down", [79] = "Right", [80] = "Left", [81] = "Down", [82] = "Up",
	[83] = "Num Lock", [84] = "Numpad /", [85] = "Numpad *", [86] = "Numpad -",
	[87] = "Numpad +", [88] = "Numpad Enter", [98] = "Numpad 0", [99] = "Numpad .",
	[224] = "Left Ctrl", [225] = "Left Shift", [226] = "Left Alt", [228] = "Right Ctrl", [229] = "Right Shift", [230] = "Right Alt",
}
local TWIN_KEYS = { [224] = 228, [228] = 224, [225] = 229, [229] = 225, [226] = 230, [230] = 226 } -- Ctrl, Shift, Alt: either
for code = 58, 69 do KEY_NAMES[code] = "F" .. ( code - 57 ) end
for code = 89, 97 do KEY_NAMES[code] = "Numpad " .. ( code - 88 ) end
for code, name in pairs( OTHER_KEYS ) do KEY_NAMES[code] = name end

local function key_setting( id, default )
	local code = tonumber( ModSettingGet( "witch_notebook." .. id ) )
	return code and KEY_NAMES[code] and code or default
end

function book_open_key()
	return key_setting( "open_key", DEFAULT_OPEN_KEY )
end

-- A held book's seal wheel. The key that opens the book always wins a shared binding.
function book_wheel_key( open_key )
	local key = key_setting( "wheel_key", 21 ) -- R
	if key ~= ( open_key or book_open_key() ) then return key end
end

-- the keys that turn the pages back and on (the arrows always turn them too)
function book_turn_keys()
	return key_setting( "turn_back_key", 4 ), key_setting( "turn_on_key", 7 ) -- A, D
end

-- Only used when a hovered seal has more notes than fit at once. Three bindings can be busy while the book is open.
local NOTE_KEYS = { { 82, 81, "Up/Down" }, { 75, 78, "PgUp/PgDn" }, { 74, 77, "Home/End" }, { 45, 46, "-/=" } }
function book_note_keys()
	local back, on = book_turn_keys()
	local busy = { [back] = true, [on] = true, [book_open_key()] = true }
	for _, pair in ipairs( NOTE_KEYS ) do
		if not busy[pair[1]] and not busy[pair[2]] then return pair[1], pair[2], pair[3] end
	end
end

-- Ctrl + this key takes back the last change on the pages (notebook.lua witch_notebook_undo)
function book_undo_key()
	return key_setting( "undo_key", 29 ) -- Z
end

-- Ctrl (either) and the undo key pressed this frame
function book_undo_pressed()
	return ( InputIsKeyDown( 224 ) or InputIsKeyDown( 228 ) ) and InputIsKeyJustDown( book_undo_key() ) -- Key_LCTRL, Key_RCTRL
end

-- held, the pen draws with the compass (book_compass.lua); a Ctrl, Shift or Alt on either side of the keyboard
function book_compass_key()
	return key_setting( "compass_key", 225 ) -- Left Shift
end

function book_compass_held()
	local key = book_compass_key()
	return InputIsKeyDown( key ) or ( TWIN_KEYS[key] ~= nil and InputIsKeyDown( TWIN_KEYS[key] ) )
end

-- the compass key's name in the hints: "Shift" for either Shift
function book_compass_key_name()
	local key = book_compass_key()
	return TWIN_KEYS[key] and ( KEY_NAMES[key]:gsub( "^%a+ ", "" ) ) or book_key_name( key )
end

-- held, the pen draws straight lines (book_line.lua); a Ctrl, Shift or Alt on either side of the keyboard
function book_line_key()
	return key_setting( "line_key", 224 ) -- Left Ctrl
end

function book_line_held()
	local key = book_line_key()
	return InputIsKeyDown( key ) or ( TWIN_KEYS[key] ~= nil and InputIsKeyDown( TWIN_KEYS[key] ) )
end

-- the line key's name in the hints: "Ctrl" for either Ctrl
function book_line_key_name()
	local key = book_line_key()
	return TWIN_KEYS[key] and ( KEY_NAMES[key]:gsub( "^%a+ ", "" ) ) or book_key_name( key )
end

-- RMB with a book in hand opens it (on unless the setting is switched off)
function book_open_rmb()
	return ModSettingGet( "witch_notebook.open_rmb" ) ~= false
end

function book_open_key_name( code )
	return KEY_NAMES[code or book_open_key()] or KEY_NAMES[DEFAULT_OPEN_KEY]
end

function book_key_name( code )
	return KEY_NAMES[code] or "?"
end

function book_open_key_hint()
	return "[" .. book_open_key_name() .. "]"
end

function book_wheel_key_hint()
	local key = book_wheel_key()
	return key and ( "[" .. book_key_name( key ) .. "]" )
end

-- "RMB in hand or [B]", or just "[B]" with RMB switched off
function book_open_hint()
	return ( book_open_rmb() and "RMB in hand or " or "" ) .. book_open_key_hint()
end
