-- Test helper: wait for the first frame, save a screenshot of the *video* (shaders applied), quit.
local out = mp.get_opt("shot-out")
local done = false
mp.register_event("playback-restart", function()
    if done then return end
    done = true
    mp.add_timeout(0.4, function()
        local ok, err = mp.command_native({"screenshot-to-file", out, "video"})
        if not ok then mp.msg.error("screenshot failed: " .. tostring(err)) end
        mp.command("quit")
    end)
end)
