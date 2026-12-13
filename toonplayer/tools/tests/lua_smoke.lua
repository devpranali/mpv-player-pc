-- Smoke test for toon.lua: drives the key bindings, prints shader state, then watches auto quality.
local function show(tag)
    local sh = mp.get_property_native("glsl-shaders")
    print(("SMOKE %-18s shaders=%s opts=%s"):format(tag, table.concat(sh, ";"):gsub("~~/shaders/", ""), (mp.get_property("glsl-shader-opts") or ""):sub(1, 70)))
end
mp.register_event("file-loaded", function()
    mp.add_timeout(0.5, function()
        show("startup")
        for _, k in ipairs({"next-style", "next-style", "prev-style", "next-mode", "intensity-down", "toggle", "toggle", "toggle-filter", "toggle-filter"}) do
            mp.command("script-binding toon/" .. k)
            show(k)
        end
        mp.observe_property("glsl-shaders", "native", function(_, v)
            if v and #v > 0 then print("SMOKE auto-quality shader now: " .. v[1]) end
        end)
    end)
end)
mp.add_timeout(22, function() mp.command("quit") end)
