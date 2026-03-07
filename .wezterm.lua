local wezterm = require 'wezterm'
local config = wezterm.config_builder()

config.front_end = "OpenGL"

config.enable_wayland = false

return config
