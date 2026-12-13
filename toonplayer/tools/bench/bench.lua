-- Benchmark collector. Runs un-timed (as fast as the machine can render), records the wall-clock
-- interval between frames, then writes a JSON result and quits.
local utils = require 'mp.utils'
local want = tonumber(mp.get_opt("bench-frames")) or 300
local warm = tonumber(mp.get_opt("bench-warmup")) or 30
local out = mp.get_opt("bench-out")
local stamps, done = {}, false

local function finish()
    if done then return end
    done = true
    local iv = {}
    for i = warm + 2, #stamps do iv[#iv + 1] = (stamps[i] - stamps[i - 1]) * 1000 end
    table.sort(iv)
    local sum = 0
    for _, v in ipairs(iv) do sum = sum + v end
    local n = #iv
    local function pct(p) return n > 0 and iv[math.max(1, math.min(n, math.ceil(p * n)))] or 0 end
    -- GPU pass timings reported by libplacebo (ms), summed over the shader's passes
    local gpu = 0
    local passes = mp.get_property_native("vo-passes")
    if passes and passes.fresh then
        for _, p in ipairs(passes.fresh) do
            local d = p.desc or ""
            if d:find("cartoon", 1, true) or d:find("toon", 1, true) then gpu = gpu + (p.avg or 0) / 1e6 end
        end
    end
    local res = {
        frames = n, avg_ms = n > 0 and sum / n or 0, p50_ms = pct(0.50), p99_ms = pct(0.99), max_ms = iv[n] or 0,
        gpu_filter_ms = gpu,
        vo_dropped = mp.get_property_number("frame-drop-count", 0),
        dec_dropped = mp.get_property_number("decoder-frame-drop-count", 0),
        delayed = mp.get_property_number("vo-delayed-frame-count", 0),
        width = mp.get_property_number("video-params/w", 0), height = mp.get_property_number("video-params/h", 0),
        hwdec = mp.get_property("hwdec-current", ""), vo = mp.get_property("current-vo", ""),
        gpu_api = mp.get_property("gpu-api", ""),
    }
    local f = io.open(out, "w"); f:write(utils.format_json(res)); f:close()
    mp.command("quit")
end

mp.observe_property("estimated-frame-number", "number", function(_, v)
    if v == nil or done then return end
    stamps[#stamps + 1] = mp.get_time()
    if #stamps >= want + warm + 2 then finish() end
end)
mp.register_event("end-file", finish)
mp.add_timeout(120, finish)
