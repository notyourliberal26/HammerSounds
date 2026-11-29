-- Brawl mode: makes a fight sound and look like a cartoon bar fight.
--   sounds: an impact on every hit, plus layered chaos that piles up as you
--           keep swinging, and a steady racket for as long as you're in combat
--   dust:   a rolling dust cloud with fists, boots and stars flying out, pinned
--           to your target's nameplate (or mid-screen with nameplates off), for as
--           long as you're in combat and in melee range of it
-- Both are off until switched on with /hammer brawl on.

local addonName, ns = ...

local Brawl = {}
ns.Brawl = Brawl

local TEX_DIR = "Interface\\AddOns\\" .. addonName .. "\\Textures\\"

-- One of these plays on every hit.
local IMPACTS = {
    "br_smack.ogg", "br_pow.ogg", "fs_frying_pan.ogg",
    "fs_frying_pan2.ogg", "fs_thud.ogg", "fs_trashcan.ogg", "fs_bonk_head.ogg",
    "fs_bonk_facklere.ogg", "fs_wood_tok.ogg",
    "fs_punch.ogg", "fs_face_punch.ogg", "fs_whip.ogg", "fs_splat.ogg",
    "fs_floor_thud.ogg", "fs_anvil.ogg",
}

-- These get layered on top, more of them the longer the fight goes on.
local CHAOS = {
    "br_scuffle.ogg", "br_tincrash.ogg", "br_dizzy.ogg", "br_whizz.ogg",
    "fs_bike_honk.ogg", "fs_clown_horn.ogg", "fs_cartoon_boing.ogg",
    "fs_harp_boing.ogg", "fs_springy_bounce.ogg", "fs_squeaky_toy.ogg",
    "fs_dizzy_whistle.ogg", "fs_whistle_down.ogg", "fs_cartoon_fall.ogg",
    "fs_vocal_boink.ogg", "squeak.ogg",
    -- animals
    "fs_elephant.ogg", "fs_elephant2.ogg", "fs_monkey.ogg", "fs_gorilla.ogg",
    "fs_cat_scream.ogg", "fs_cat_yowl.ogg", "fs_rooster.ogg", "fs_donkey.ogg",
    "fs_goat.ogg", "fs_pig.ogg", "fs_cow.ogg",
    -- breaking and crashing
    "fs_window_break.ogg", "fs_glass_break.ogg", "fs_bottle_break.ogg", "fs_pots_pans.ogg",
    "fs_bowling.ogg", "fs_piano_slam.ogg",
    -- gags
    "fs_ricochet.ogg", "fs_boxing_bell.ogg", "fs_cuckoo.ogg", "fs_record_scratch.ogg",
    "fs_train_whistle.ogg", "fs_foghorn.ogg",
}

-- Crits get one of these instead of the normal sound, in every mode.
local CRITS = {
    "cr_kaboom.ogg", "cr_haymaker.ogg", "cr_anvildrop.ogg", "cr_superboing.ogg",
    "cr_gong.ogg", "fs_piano_slam.ogg", "fs_bowling.ogg", "fs_boxing_bell.ogg",
}

local FIGHT_TICK = 0.2      -- how often the running fight is checked
local COMBO_WINDOW = 4      -- seconds without a hit before the fight calms down
local COMBO_FULL = 8        -- hits until it's complete mayhem
local BED_GAP = 1.4         -- seconds between background scuffles
local MAX_PENDING = 4       -- layered sounds allowed to be queued at once
local DUST_HOLD = 1.3       -- seconds the cloud lingers after your last hit
local DUST_FADE = 0.45
local DROP = 215            -- how far the cloud's middle sits below the nameplate
-- The pile of puffs, tall enough to hide a whole character: x, y, size.
local PUFFS = {
    { 0, 0, 290 }, { -78, 92, 190 }, { 74, 98, 195 }, { 0, 142, 175 },
    { -92, -88, 205 }, { 92, -92, 205 }, { 0, -128, 200 }, { -112, 2, 175 }, { 112, 4, 175 },
}
local STEP = 0.07           -- cloud redraw step; low frame rate looks hand drawn

---------------------------------------------------------------------------
-- sounds
---------------------------------------------------------------------------

-- Draws through the whole list in random order before repeating anything.
local function NewBag(kind, builtin)
    local bag, last, list = {}, nil, nil
    return function()
        local now = ns.WithPersonal(kind, builtin)
        if now ~= list then bag, list = {}, now end -- the mix changed
        if #bag == 0 then
            for i = 1, #list do bag[i] = list[i] end
        end
        local i = math.random(#bag)
        if bag[i] == last and #bag > 1 then i = (i % #bag) + 1 end
        last = table.remove(bag, i)
        return last
    end
end

local NextImpact = NewBag("hit", IMPACTS)
local NextChaos = NewBag("fight", CHAOS)
local NextCrit = NewBag("crit", CRITS)
local combo, lastHit, lastBed, pending = 0, 0, 0, 0
local generation = 0        -- bumped by Stop() so queued sounds are dropped

local function Play(file, kind)
    ns.PlayFile(file, kind)
end

local function Queue(file, delay, kind)
    if pending >= MAX_PENDING then return end
    pending = pending + 1
    local mine = generation
    C_Timer.After(delay, function()
        if mine ~= generation then return end
        pending = pending - 1
        Play(file, kind)
    end)
end

-- The background of the fight: carries on whether or not you're landing hits.
local nextAmbient = 0
local function AmbientSounds()
    local now = GetTime()
    if now < nextAmbient then return end
    local heat = (now - lastHit > COMBO_WINDOW) and 0 or combo / COMBO_FULL
    nextAmbient = now + 0.75 - 0.25 * heat + math.random() * 0.45
    if now - lastBed > BED_GAP and not (ns.db.personal == "only" and ns.PersonalCount() > 0) then
        lastBed = now
        Queue("br_scuffle.ogg", 0.02, "fight")
    end
    if math.random() < 0.5 then Queue(NextImpact(), math.random() * 0.2, "hit") end
    Queue(NextChaos(), 0.05 + math.random() * 0.3, "fight")
end

local function HitSounds()
    local now = GetTime()
    if now - lastHit > COMBO_WINDOW then combo = 0 end
    lastHit = now
    combo = math.min(combo + 1, COMBO_FULL)
    local heat = combo / COMBO_FULL

    Play(NextImpact(), "hit")
    if now - lastBed > BED_GAP and not (ns.db.personal == "only" and ns.PersonalCount() > 0) then
        lastBed = now
        Queue("br_scuffle.ogg", 0.05, "fight")
    end
    if math.random() < 0.35 + 0.5 * heat then
        Queue(NextChaos(), 0.06 + math.random() * 0.2, "fight")
    end
    if math.random() < 0.55 * heat then
        Queue(NextChaos(), 0.25 + math.random() * 0.3, "fight")
    end
end

-- Anything that comes back secret or missing counts as "no".
local function Yes(fn, ...)
    if not fn then return false end
    local ok, v = pcall(fn, ...)
    if not ok or (issecretvalue and issecretvalue(v)) then return false end
    return v and true or false
end

---------------------------------------------------------------------------
-- melee range
---------------------------------------------------------------------------

-- Melee abilities to measure with. Any one you know will do; unknown spells
-- answer nil and are skipped. Holy Strike is looked up by name.
local MELEE_SPELLS = {
    1752, 53, 2098,             -- rogue: Sinister Strike, Backstab, Eviscerate
    772, 1715, 7384,            -- warrior: Rend, Hamstring, Overpower
    "Holy Strike", 35395,       -- paladin
    2974, 2973,                 -- hunter: Wing Clip, Raptor Strike
    17364,                      -- shaman: Stormstrike
    1082, 5221, 6807,           -- druid: Claw, Shred, Maul
}
local RANGE_GRACE = 0.5         -- ignore blips shorter than this
local CONTACT = 4               -- a swing this recent counts when nothing else can tell
local lastSwing, lastInRange = -100, -100
Brawl.rangeSource = "unknown"

local function SpellName(spell)
    if type(spell) == "string" then return spell end
    if C_Spell and C_Spell.GetSpellName then
        local ok, name = pcall(C_Spell.GetSpellName, spell)
        if ok and name and not (issecretvalue and issecretvalue(name)) then return name end
    end
    return spell
end

-- true, false, or nil when the game won't say
local function SpellRange()
    local check = C_Spell and C_Spell.IsSpellInRange or IsSpellInRange
    if not check then return nil end
    for _, spell in ipairs(MELEE_SPELLS) do
        local name = SpellName(spell)
        local ok, v = pcall(check, name, "target")
        if ok and v ~= nil and not (issecretvalue and issecretvalue(v)) then
            Brawl.rangeSource = tostring(name)
            return v == true or v == 1
        end
    end
    return nil
end

local function MeleeNow()
    if not Yes(UnitExists, "target") then return false end
    local v = SpellRange()
    if v ~= nil then return v end
    -- Duel distance, about 7 yards. Only asked about enemies: asking about
    -- friends in combat is blocked by the game.
    if CheckInteractDistance and Yes(UnitCanAttack, "player", "target") then
        local ok, near = pcall(CheckInteractDistance, "target", 3)
        if ok and not (issecretvalue and issecretvalue(near)) then
            Brawl.rangeSource = "duel distance"
            return near and true or false
        end
    end
    Brawl.rangeSource = "recent swings"
    return GetTime() - lastSwing < CONTACT
end

function Brawl.InMelee()
    local now = GetTime()
    if MeleeNow() then lastInRange = now return true end
    return now - lastInRange < RANGE_GRACE
end

-- Your own melee swing just started or landed.
function Brawl.Swung() lastSwing = GetTime() end

-- A new target shouldn't inherit the last one's range.
function Brawl.TargetChanged() lastSwing, lastInRange = -100, -100 end

---------------------------------------------------------------------------
-- dust cloud
---------------------------------------------------------------------------

local dust                  -- the frame, built on first use
local clouds, debris = {}, {}
local showUntil, nextStep, nextDebris = 0, 0, 0
local attachedPlate
local critUntil = 0
local previewUntil = 0      -- /hammer dust test shows mid-screen without a target

local BACK = { { "fist", 130 }, { "boot", 120 }, { "fist", 130 } }        -- poke out from behind
local FRONT = { { "star1", 88 }, { "star2", 80 }, { "swirl", 54 } }    -- burst on top

local function TargetPlate()
    if ns.db.dustPlace == "screen" or not C_NamePlate then return nil end
    local ok, plate = pcall(C_NamePlate.GetNamePlateForUnit, "target")
    if not ok or not plate then return nil end
    if plate.IsForbidden and plate:IsForbidden() then return nil end
    return plate
end

-- With enemy nameplates off there's nothing to pin to, so use the screen.
-- With them on, no plate means the target is out of sight: show nothing.
local function UseScreen()
    if ns.db.dustPlace == "screen" or not C_NamePlate then return true end
    if not (C_CVar and C_CVar.GetCVarBool) then return true end
    return not C_CVar.GetCVarBool("nameplateShowEnemies")
end

local function Attach(plate)
    attachedPlate = plate
    dust:ClearAllPoints()
    if plate then
        local ok = pcall(function()
            dust:SetParent(plate)
            dust:SetPoint("CENTER", plate, "BOTTOM", 0, -DROP * ns.db.dustSize)
        end)
        if ok then return end
        attachedPlate = nil
        dust:ClearAllPoints()
    end
    dust:SetParent(UIParent)
    dust:SetPoint("CENTER", UIParent, "CENTER", 0, 20)
end

local function HideDust()
    if not dust then return end
    dust:Hide()
    for _, d in ipairs(debris) do d.tex:Hide(); d.life = nil end
    Attach(nil)
end

local function SpawnDebris(now, forceFront)
    for _, d in ipairs(debris) do
        if not d.life then
            local front = forceFront or math.random() < 0.45
            local kinds = front and FRONT or BACK
            local kind = kinds[math.random(#kinds)]
            d.born, d.life = now, 0.28 + math.random() * 0.2
            d.angle = math.random() * 2 * math.pi
            d.size = kind[2]
            d.spin = (math.random() - 0.5) * (front and 5 or 0.8)
            d.reach = front and 165 or 205
            d.tex:SetTexture(TEX_DIR .. kind[1])
            d.tex:SetDrawLayer(front and "OVERLAY" or "BACKGROUND")
            d.tex:Show()
            return
        end
    end
end

local function OnUpdate(_, _)
    local now = GetTime()
    -- The plate went away or now belongs to someone else: the fight moved.
    if attachedPlate and TargetPlate() ~= attachedPlate then HideDust() return end

    local left = showUntil - now
    if left <= 0 then HideDust() return end
    local scale = ns.db.dustSize * (now < critUntil and 1.2 or 1)
    dust:SetAlpha(left < DUST_FADE and left / DUST_FADE or 1)

    if now >= nextStep then
        nextStep = now + STEP
        for i, c in ipairs(clouds) do
            local size = c.base * scale * (0.93 + math.random() * 0.14)
            c:SetSize(size, size)
            c:ClearAllPoints()
            c:SetPoint("CENTER", dust, "CENTER",
                (c.ox + math.random(-12, 12)) * scale, (c.oy + math.random(-9, 9)) * scale)
            c:SetRotation(math.random() * 2 * math.pi)
        end
    end

    if now >= nextDebris and left > DUST_FADE then
        nextDebris = now + 0.07 + math.random() * 0.12
        SpawnDebris(now)
    end
    for _, d in ipairs(debris) do
        if d.life then
            local t = (now - d.born) / d.life
            if t >= 1 then
                d.life = nil
                d.tex:Hide()
            else
                local r = d.reach * (0.45 + 0.55 * math.sin(t * math.pi * 0.75)) * scale
                d.tex:SetSize(d.size * scale, d.size * scale)
                d.tex:ClearAllPoints()
                d.tex:SetPoint("CENTER", dust, "CENTER", math.cos(d.angle) * r, math.sin(d.angle) * r * 1.15)
                d.tex:SetRotation(d.angle + d.spin * t)
                d.tex:SetAlpha(t > 0.7 and (1 - t) / 0.3 or 1)
            end
        end
    end
end

local function BuildDust()
    dust = CreateFrame("Frame", nil, UIParent)
    dust:SetSize(10, 10)
    dust:Hide()
    for i, p in ipairs(PUFFS) do
        local c = dust:CreateTexture(nil, "ARTWORK", nil, i == 1 and 2 or 1)
        c:SetTexture(TEX_DIR .. "cloud" .. ((i - 1) % 4 + 1))
        c.ox, c.oy, c.base = p[1], p[2], p[3]
        clouds[i] = c
    end
    for i = 1, 12 do
        local t = dust:CreateTexture(nil, "BACKGROUND")
        t:Hide()
        debris[i] = { tex = t }
    end
    Attach(nil)
    dust:SetScript("OnUpdate", OnUpdate)
end

local function FadeDust()
    showUntil = math.min(showUntil, GetTime() + DUST_FADE)
end

local function HitDust()
    if GetTime() > previewUntil and not Brawl.InMelee() then FadeDust() return end
    if not dust then BuildDust() end
    local plate = TargetPlate()
    if not plate and not UseScreen() and GetTime() > previewUntil then return end
    if not dust:IsShown() or plate ~= attachedPlate then Attach(plate) end
    showUntil = GetTime() + DUST_HOLD
    dust:Show()
end

-- A crit makes the cloud swell and throws a ring of stars.
local function CritDust()
    HitDust()
    if not dust or not dust:IsShown() then return end
    local now = GetTime()
    critUntil = now + 0.3
    for _ = 1, 5 do SpawnDebris(now, true) end
end

---------------------------------------------------------------------------
-- the running fight
---------------------------------------------------------------------------

local fight                 -- ticker while in combat

local function EndFight()
    if not fight then return end
    fight:Cancel()
    fight = nil
    combo = 0
    ns.StopLong(500)
    -- let the cloud fade instead of vanishing
    FadeDust()
end

local function FightTick()
    if not (ns.db.enabled and (ns.db.brawl or ns.db.dust)) then EndFight() return end
    if not ns.WeaponActive() then return end
    if ns.db.brawl then AmbientSounds() end
    if ns.db.dust then
        -- HitDust itself checks that the target is in melee range
        local pinned = UnitExists and Yes(UnitExists, "target")
            and not Yes(UnitIsDead, "target") and not Yes(UnitIsFriend, "player", "target")
        if pinned then HitDust() end
    end
end

-- Starts or stops the running fight to match whether you're in combat.
function Brawl.Check()
    local want = ns.db.enabled and (ns.db.brawl or ns.db.dust)
        and Yes(UnitAffectingCombat, "player") and not Yes(UnitIsDeadOrGhost, "player")
    if not want then EndFight() return end
    if not fight then
        fight = C_Timer.NewTicker(FIGHT_TICK, FightTick)
        FightTick()
    end
end

---------------------------------------------------------------------------
-- used by HammerSounds.lua
---------------------------------------------------------------------------

-- Called on every hit. Returns true when brawl mode or a crit handled the sound.
function Brawl.Hit(crit)
    Brawl.Check()
    crit = crit and ns.db.crit
    if ns.db.dust then
        if crit then CritDust() else HitDust() end
    end
    if crit then
        if ns.db.brawl then HitSounds() end
        Play(NextCrit(), "crit")
        return true
    end
    if ns.db.brawl then HitSounds() return true end
    return false
end

function Brawl.EndFight() EndFight() end

-- Plays one crit sound, with the burst if the cloud is on.
function Brawl.TestCrit()
    previewUntil = GetTime() + 1
    if ns.db.dust then CritDust() end
    Play(NextCrit(), "crit")
end

local ticker
function Brawl.Stop()
    generation = generation + 1
    pending, combo, previewUntil = 0, 0, 0
    if ticker then ticker:Cancel() ticker = nil end
    EndFight()
    ns.StopLong(150)
    HideDust()
end

-- A few seconds of pretend fighting. which = "sounds", "dust" or nil for both.
function Brawl.Test(which)
    Brawl.Stop()
    local swings = 0
    previewUntil = GetTime() + 5
    local function Swing()
        swings = swings + 1
        local crit = swings % 4 == 0 and ns.db.crit
        if which ~= "dust" then
            HitSounds()
            if crit then Play(NextCrit(), "crit") end
        end
        if which ~= "sounds" then
            if crit then CritDust() else HitDust() end
        end
    end
    Swing()
    ticker = C_Timer.NewTicker(0.45, Swing, 9)
end

function Brawl.Count()
    return #IMPACTS + #CHAOS
end
