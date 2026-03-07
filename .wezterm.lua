local wezterm = require 'wezterm'
local config = wezterm.config_builder()

config.front_end = "OpenGL"

config.enable_wayland = false

config.audible_bell = "Disabled"

return config
