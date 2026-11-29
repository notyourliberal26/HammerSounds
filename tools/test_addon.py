"""Runs the addon in a real Lua engine against a mocked WoW API.

usage: python tools/test_addon.py
Uses a lua54.dll via ctypes (Wireshark ships one; set LUA_DLL to use another).
Lua 5.4 is not WoW's 5.1, so this also rejects 5.2+ only syntax by simple scan.
"""
import ctypes, os, re, sys

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
addon = os.path.join(root, "HammerSounds")
dll = os.environ.get("LUA_DLL", r"C:\Program Files\Wireshark\lua54.dll")
L = ctypes.CDLL(dll)
P, C, I = ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int
L.luaL_newstate.restype = P
L.luaL_openlibs.argtypes = [P]
L.luaL_loadbufferx.argtypes = [P, C, ctypes.c_size_t, C, C]
L.lua_pcallk.argtypes = [P, I, I, I, ctypes.c_ssize_t, P]
L.lua_tolstring.argtypes = [P, I, P]
L.lua_tolstring.restype = C
L.lua_settop.argtypes = [P, I]


def run(S, code, name):
    b = code.encode("utf-8")
    if L.luaL_loadbufferx(S, b, len(b), ("=" + name).encode(), None) or L.lua_pcallk(S, 0, 0, 0, 0, None):
        msg = L.lua_tolstring(S, -1, None)
        L.lua_settop(S, 0)
        raise SystemExit("FAIL %s: %s" % (name, msg.decode("utf-8", "replace")))


MOCK = r'''
unpack = table.unpack
now, played, printed, timers, muted = 100, {}, {}, {}, {}
realprint = print
function print(m) printed[#printed+1] = m end
function GetTime() return now end
function strsplit(d, s, n)
  local a, b = s:find(d, 1, true)
  if not a then return s end
  return s:sub(1, a-1), s:sub(b+1)
end
strlower = string.lower
function strtrim(s) return (s:gsub("^%s+", ""):gsub("%s+$", "")) end
UIParent = {}
SlashCmdList = {}
frames = {}
local function Region()
  local r = { shown = true }
  return setmetatable(r, { __index = function(_, k)
    if k == "CreateTexture" then return function(self, _, layer) local t = Region(); t.layer = layer; t.owner = self
      self.kids = self.kids or {}; self.kids[#self.kids+1] = t; return t end end
    if k == "SetParent" then return function(self, p) if p == nil then error("nil parent") end self.parent = p end end
    if k == "SetTexture" then return function(self, p) self.texture = p end end
    if k == "SetAlpha" then return function(self, a) assert(a >= 0 and a <= 1, "alpha "..a) self.alpha = a end end
    if k == "SetSize" then return function(self, w) assert(w > 0) self.w = w end end
    if k == "SetRotation" then return function(self, r) assert(type(r) == "number") end end
    if k == "Show" then return function(self) self.shown = true end end
    if k == "Hide" then return function(self) self.shown = false end end
    if k == "IsShown" then return function(self) return self.shown end end
    if k == "SetScript" then return function(self, n, fn) self[n] = fn end end
    if k == "RegisterEvent" then return function(self, e) assert(e ~= "COMBAT_LOG_EVENT_UNFILTERED", "forbidden") self.ev = self.ev or {}; self.ev[e] = true end end
    if k == "RegisterUnitEvent" then return function(self, e) self.ev = self.ev or {}; self.ev[e] = true end end
    if k == "UnregisterEvent" or k == "SetPoint" or k == "ClearAllPoints" or k == "SetDrawLayer" then return function() end end
    if k == "IsForbidden" then return function() return false end end
  end })
end
function CreateFrame(_, _, p) local f = Region(); f.parent = p; frames[#frames+1] = f; return f end
SECRET = {}
function issecretvalue(v) return v == SECRET end
equipped = { [16] = 1001 }
items = { [1001] = 5, [1002] = 15, [1003] = 2 }
function GetInventoryItemID(_, s) return equipped[s] end
C_Item = { GetItemInfoInstant = function(id) return id, 0, 0, 0, 0, 2, items[id] end }
stopped, handles = {}, 0
function PlaySoundFile(p) played[#played+1] = p; handles = handles + 1; return true, handles end
function StopSound(h) assert(type(h) == 'number'); stopped[#stopped+1] = h end
function MuteSoundFile(i) muted[i] = true end
function UnmuteSoundFile(i) muted[i] = nil end
plate = nil
C_NamePlate = { GetNamePlateForUnit = function(u) assert(u == "target"); return plate end }
platesOn, inCombat, hasTarget, deadTarget = false, false, true, false
C_CVar = { GetCVarBool = function() return platesOn end }
function UnitAffectingCombat() return inCombat end
function UnitExists() return hasTarget end
function UnitIsDead() return deadTarget end
function UnitIsDeadOrGhost() return false end
function UnitIsFriend() return SECRET end
spellRange, duel, canAttack = true, nil, true
C_Spell = { IsSpellInRange = function(s, u) assert(u == 'target'); if s == 'Sinister Strike' then return spellRange end end,
  GetSpellName = function(id) return id == 1752 and 'Sinister Strike' or ('spell' .. id) end }
function CheckInteractDistance(u, i) assert(i == 3 and canAttack, 'blocked call'); return duel end
function UnitCanAttack() return canAttack end
C_Timer = {
  After = function(d, fn) timers[#timers+1] = { at = now + d, fn = fn } end,
  NewTicker = function(d, fn, n)
    local t = { left = n, d = d, at = now + d, fn = fn }
    function t:Cancel() self.dead = true end
    timers[#timers+1] = t; return t
  end }
function Advance(sec)
  local stop = now + sec
  while now < stop do
    now = now + 0.02
    local list = timers; timers = {}
    for _, t in ipairs(list) do
      if not t.dead then
        if now >= t.at then
          t.fn()
          if t.d then t.at = now + t.d; if t.left then t.left = t.left - 1 end; if (not t.left or t.left > 0) and not t.dead then timers[#timers+1] = t end end
        else timers[#timers+1] = t end
      end
    end
    for _, f in ipairs(frames) do if f.OnUpdate and f.shown then f.OnUpdate(f, 0.02) end end
  end
end
NewPlate = Region
'''

TESTS = r'''
local ev = frames[1]
local function Fire(e, ...) ev.OnEvent(ev, e, ...) end
local function Hit(a) Fire("UNIT_COMBAT", "target", a or "WOUND", "", SECRET, 1) end
local function Cmd(s) printed = {}; SlashCmdList.HAMMERSOUNDS(s) end
local function Count(t) local n = 0 for _ in pairs(t) do n = n + 1 end return n end
Fire("ADDON_LOADED", "HammerSounds"); Fire("PLAYER_ENTERING_WORLD"); Fire("PLAYER_ENTER_COMBAT")
assert(HammerSoundsDB.brawl == false and HammerSoundsDB.dust == false, "brawl must start off")

-- normal mode: exactly one sound, no dust
Hit(); assert(#played == 1, "one bonk"); Advance(1); assert(#played == 1 and #frames == 1, "nothing extra when off")
Hit("MISS"); assert(#played == 1, "miss is silent")
assert(Count(muted) > 100, "mace muted")

-- brawl on: layers and dust mid-screen
Cmd("brawl on"); assert(HammerSoundsDB.brawl and HammerSoundsDB.dust)
played = {}
for i = 1, 12 do Hit(); Advance(0.5) end
assert(#played > 16, "layers: " .. #played)
local dust = frames[2]; assert(dust.shown and dust.parent == UIParent, "dust mid-screen without nameplate")
Advance(4); assert(not dust.shown, "dust fades")

-- rapid hits stay bounded
played = {}
for i = 1, 100 do Hit(); Advance(0.02) end
assert(#played < 40, "spam bound: " .. #played)
Advance(4)

-- nameplate pin, target swap, plate loss
plate = NewPlate(); Hit(); assert(dust.parent == plate, "pinned"); Advance(0.3); assert(dust.shown)
local old = plate; plate = NewPlate(); Advance(0.1); assert(not dust.shown and dust.parent == UIParent, "swap drops cloud")
Hit(); assert(dust.parent == plate); plate = nil; Advance(0.1); assert(not dust.shown, "lost plate hides")
plate = NewPlate(); Advance(1); Cmd("dust screen"); Hit(); assert(dust.parent == UIParent, "screen mode"); Cmd("dust target")

-- sounds only, dust only
Advance(3); Cmd("dust off"); played = {}; Hit(); Advance(1); assert(#played > 0 and not dust.shown, "sounds only")
Cmd("brawl off"); Cmd("dust on"); Advance(3); played = {}; Hit(); Advance(1); assert(#played == 1 and dust.shown, "dust + normal bonk")

-- off stops everything that was queued
Cmd("brawl on"); Advance(3); Hit(); Cmd("off"); played = {}; Advance(2); assert(#played == 0 and not dust.shown, "off is silent")
assert(Count(muted) == 0, "off unmutes"); Cmd("on")

-- size, tests, bad input, every documented command
Cmd("dust size 9"); assert(HammerSoundsDB.dustSize == 4); Cmd("dust size 0"); assert(HammerSoundsDB.dustSize == 0.3)
Cmd("dust size x"); Cmd("dust size"); assert(HammerSoundsDB.dustSize == 0.3)
Cmd("brawl off"); played = {}; Cmd("brawl test"); Advance(6); assert(#played > 10 and not dust.shown, "test ends"); assert(not HammerSoundsDB.brawl)
for _, c in ipairs({ "", "test", "status", "help", "weapons", "all on", "all off", "all", "dagger on", "dagger", "weapon bow off",
  "weapon zzz", "bonk", "sounds all", "sounds bonk", "sounds", "mute", "mute", "channel master", "channel sfx", "debug", "debug",
  "brawl", "brawl", "brawl zzz", "dust", "dust", "dust zzz", "dust test", "all on" }) do Cmd(c); assert(c == "test" or #printed > 0 or c == "dust test", "no reply: " .. c) end
Advance(8)

-- the fight carries on without hits, and stops with combat
Cmd("dust size 1"); Cmd("brawl on"); plate = nil; Advance(6); assert(not dust.shown)
platesOn = true; plate = NewPlate(); inCombat = true; Fire("PLAYER_REGEN_DISABLED"); played = {}
Advance(20); assert(#played > 20, "keeps going: " .. #played); assert(#played < 140, "not spam: " .. #played); assert(dust.shown and dust.parent == plate)
plate = NewPlate(); Advance(0.5); assert(dust.shown and dust.parent == plate, "moves to the new target")
hasTarget = false; plate = nil; Advance(2); assert(not dust.shown, "no target, no cloud"); played = {}; Advance(5); assert(#played > 4, "noise continues")
hasTarget = true; Advance(1); assert(not dust.shown, "plate out of sight: no mid-screen jump")
deadTarget = true; plate = NewPlate(); Advance(2); assert(not dust.shown, "no cloud on a corpse"); deadTarget = false
Cmd("dust screen"); plate = nil; Advance(4); assert(dust.shown and dust.parent == UIParent, "screen mode all fight"); Cmd("dust target")
hasTarget = true; plate = NewPlate(); Advance(1); assert(dust.shown)
inCombat = false; Fire("PLAYER_REGEN_ENABLED"); Advance(1); assert(not dust.shown, "fades after combat"); played = {}; Advance(10); assert(#played == 0, "quiet after combat")
inCombat = true; Fire("PLAYER_REGEN_DISABLED"); Advance(2); Cmd("off"); played = {}; Advance(4); assert(#played == 0, "off mid-fight")
Cmd("on"); Advance(4); assert(#played > 2, "on mid-fight resumes"); Cmd("brawl off"); played = {}; Advance(4); assert(#played == 0 and not dust.shown)
Cmd("brawl on"); Advance(1); Fire("PLAYER_DEAD"); Advance(1); played = {}; Advance(4); assert(#played == 0, "stops on death")
inCombat = false; Cmd("brawl off"); Advance(2)

-- the cloud needs melee range; the noise doesn't
Cmd("brawl on"); plate = NewPlate(); inCombat = true; Fire("PLAYER_REGEN_DISABLED"); Advance(1); assert(dust.shown, "in range")
spellRange = false; played = {}; Advance(2); assert(not dust.shown, "out of range fades"); Advance(6); assert(#played > 5, "noise goes on"); assert(not dust.shown)
Hit(); Advance(0.1); assert(not dust.shown, "ranged hit shows no cloud"); Crit0 = Fire("UNIT_COMBAT", "target", "WOUND", "CRITICAL", SECRET, 1); assert(not dust.shown, "ranged crit")
Cmd("dust screen"); Advance(1); assert(not dust.shown, "screen mode too"); Cmd("dust target")
spellRange = true; Advance(0.5); assert(dust.shown, "back in range")
spellRange = false; Advance(0.3); assert(dust.shown); spellRange = true; Advance(0.3); assert(dust.shown and dust.alpha == 1, "blips don't flicker")
-- no readable spell: duel distance, then recent swings
for _, unknown in ipairs({ "nil", "secret" }) do
  if unknown == "nil" then spellRange = nil else spellRange = SECRET end
  duel = false; Advance(2); assert(not dust.shown, "duel far " .. unknown); duel = true; Advance(0.5); assert(dust.shown, "duel near")
  duel = SECRET; Fire("PLAYER_TARGET_CHANGED"); Advance(2); assert(not dust.shown, "no swings yet"); Fire("PLAYER_SWING", 2, 0); Advance(0.5); assert(dust.shown, "swing counts"); Advance(7); assert(not dust.shown, "swing wears off")
  Fire("PLAYER_SWING", 2, 2); Advance(0.5); assert(not dust.shown, "a shot is not a swing"); Fire("PLAYER_SWING", SECRET, SECRET); Advance(0.5); Fire("PLAYER_TARGET_CHANGED"); Advance(2)
end
canAttack = false; Advance(2); canAttack = true; spellRange, duel = true, nil
Cmd("debug"); Hit(); Cmd("debug"); inCombat = false; Fire("PLAYER_REGEN_ENABLED"); Cmd("brawl off"); Advance(2)
spellRange = false; Cmd("dust test"); Advance(0.3); assert(dust.shown, "preview ignores range"); Advance(8); spellRange = true

-- crits: special sound in normal mode, bypass the gap, secret flag is harmless
local function Crit(flag) Fire("UNIT_COMBAT", "target", "WOUND", flag, SECRET, 1) end
local function Last() return played[#played]:match("([%w_]+)%.ogg$") end
local critset = { cr_kaboom=1, cr_haymaker=1, cr_anvildrop=1, cr_superboing=1, cr_gong=1, fs_piano_slam=1, fs_bowling=1, fs_boxing_bell=1 }
Advance(1); played = {}; Crit("CRITICAL"); assert(#played == 1 and critset[Last()], "crit sound")
Advance(1); played = {}; Crit(""); Crit("CRITICAL"); assert(#played == 2 and critset[Last()], "crit right after a hit")
Advance(1); played = {}; Crit(SECRET); assert(#played == 1 and not critset[Last()], "secret flag plays normal")
Advance(1); Crit(nil); Cmd("debug"); Crit(SECRET); Crit(nil); Crit("CRITICAL"); Cmd("debug")
Advance(1); Cmd("crit off"); played = {}; Crit("CRITICAL"); assert(#played == 1 and not critset[Last()], "crit off"); Cmd("crit on")
Advance(1); Cmd("brawl on"); played = {}; Crit("CRITICAL"); local n = 0; for _, p in ipairs(played) do if critset[p:match("([%w_]+)%.ogg$")] then n = n + 1 end end
assert(n == 1, "brawl crit"); Advance(3); played = {}; Cmd("crit test"); assert(#played == 1); Cmd("crit"); Cmd("crit"); Cmd("crit zzz"); Cmd("brawl off"); Advance(3)
plate = nil; Cmd("dust test"); Advance(0.3); assert(dust.shown and dust.parent == UIParent, "preview works with no target"); Advance(8); assert(not dust.shown)

-- personal sounds: none installed, then mixed, only, off
Cmd("personal"); Cmd("personal zzz"); Cmd("personal only"); Advance(1); played = {}; Hit(); assert(#played == 1, "only with none falls back"); Cmd("personal mix")
local function Mine(p) return p:find("_Personal", 1, true) ~= nil end
local function Tally() local m, b = 0, 0 for _, p in ipairs(played) do assert(p:find("^Interface"), p) if Mine(p) then m = m + 1 else b = b + 1 end end return m, b end
for _, k in ipairs({ "hit", "fight", "crit" }) do for i = 1, 4 do HammerSoundsAPI.AddPersonal(k, "Interface\\AddOns\\HammerSounds_Personal\\Sounds\\" .. k .. i .. ".ogg", i == 1 and 7 or 0.5) end end
HammerSoundsAPI.AddPersonal("bogus", "x", 1)
Cmd("bonk"); Advance(1); played = {}; for i = 1, 40 do Hit(); Advance(0.3) end; local m, b = Tally(); assert(m == 0 and b == 40, "bonk mode stays bonks")
Cmd("sounds all"); played = {}; for i = 1, 200 do Hit(); Advance(0.3) end; m, b = Tally(); assert(m > 5 and b > 100, "mix " .. m)
Cmd("personal only"); played = {}; for i = 1, 20 do Hit(); Advance(0.3) end; m, b = Tally(); assert(b == 0 and m == 20, "only " .. b)
Cmd("brawl on"); inCombat = true; Fire("PLAYER_REGEN_DISABLED"); played = {}; Advance(20); for i = 1, 10 do Crit("CRITICAL"); Advance(0.5) end
m, b = Tally(); assert(b == 0 and m > 10, "brawl only " .. b)
local longs = 0 for _, p in ipairs(played) do if p:find("fight1.ogg", 1, true) then longs = longs + 1 end end
assert(longs >= 1 and longs <= 4, "long clips take turns: " .. longs)
stopped = {}; HammerSoundsDB.x = nil; for i = 1, 30 do Hit(); Advance(0.25) end; inCombat = false; Fire("PLAYER_REGEN_ENABLED"); assert(#stopped >= 1, "long clips cut off")
played = {}; Advance(6); assert(#played <= 4, "quiet after: " .. #played)
Cmd("personal off"); Cmd("brawl test"); played = {}; Advance(6); m, b = Tally(); assert(m == 0 and b > 5, "off"); Cmd("personal on"); assert(HammerSoundsDB.personal == "mix")
Cmd("help"); Cmd("brawl off"); Cmd("bonk"); Advance(3)

-- rogue: dual daggers; melee off with a bow stays silent
equipped = { [16] = 1002, [17] = 1002 }; Fire("PLAYER_EQUIPMENT_CHANGED"); Cmd("brawl on"); played = {}; Hit(); assert(#played >= 1, "dagger brawl")
Advance(3); Cmd("dagger off"); played = {}; Hit(); Advance(1); assert(#played == 0, "dagger off silent")
realprint("ALL TESTS PASSED")
'''

S = L.luaL_newstate()
L.luaL_openlibs(S)
run(S, MOCK, "mock")
toc = [l.strip() for l in open(os.path.join(addon, "HammerSounds.toc"), encoding="utf-8")]
files = [l for l in toc if l and not l.startswith("#")]
for f in files:
    src = open(os.path.join(addon, f), encoding="utf-8").read()
    bare = re.sub(r'"(?:\\.|[^"\\\n])*"', '""', re.sub(r"--[^\n]*", "", src))
    bad = re.search(r"\bgoto\b|//|<<|>>|[&~](?!=)", bare)
    if bad:
        raise SystemExit("FAIL %s: not Lua 5.1: %r" % (f, bad.group(0)))
    for snd in re.findall(r'"([\w]+\.(?:ogg|mp3))"', src):
        if not os.path.exists(os.path.join(addon, "Sounds", snd)):
            raise SystemExit("FAIL %s: missing sound %s" % (f, snd))
    # each file is a chunk called with (addonName, ns)
    run(S, "NS = NS or {}; (function(...) " + src + "\nend)('HammerSounds', NS)", f)
run(S, TESTS, "tests")
