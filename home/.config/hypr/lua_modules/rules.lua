-- In dark the bar, its popups and the notification centre are 88% glass over
-- blur. xray blurs the wallpaper, not the windows below, as the bar does.
-- ignore_alpha must be exactly 0: a Surface's outer ring pixel is translucent,
-- and any higher threshold leaves it as an unblurred 1 px outline.
hl.layer_rule({
  name = "quickshell-bar-blur",
  match = { namespace = "quickshell-bar" },
  blur = true,
  blur_popups = true,
  ignore_alpha = 0,
  xray = true,
})

-- A full-screen transparent layer: ignore_alpha keeps blur to the panel.
hl.layer_rule({
  name = "quickshell-notifcenter-blur",
  match = { namespace = "quickshell-notifcenter" },
  blur = true,
  ignore_alpha = 0,
  xray = true,
})

-- Shot shows a frozen frame of the screen; fading that in reads as a flicker.
hl.layer_rule({
  name = "quickshell-shot-noanim",
  match = { namespace = "quickshell-shot" },
  no_anim = true,
})

hl.window_rule({
  name = "telegram-no-screen-share",
  match = { title = "(Telegram)(.*)" },
  no_screen_share = true,
})

hl.window_rule({
  name = "whatsapp-no-screen-share",
  match = { title = "(WhatsApp)(.*)" },
  no_screen_share = true,
})

hl.window_rule({
  name = "gmail-no-screen-share",
  match = { title = "(.*)(All mail)(.*)" },
  no_screen_share = true,
})

hl.window_rule({
  name = "protonmail-no-screen-share",
  match = { title = "(.*)(Inbox \\| .* \\| Proton Mail)(.*)" },
  no_screen_share = true,
})

hl.window_rule({
  name = "gradia-float",
  match = { class = "^(gradia)$" },
  float = true,
})

hl.window_rule({
  name = "xdg-portal-float",
  match = { class = "^(xdg-desktop-portal-gtk)$" },
  float = true,
  center = true,
})

hl.window_rule({
  name = "pavucontrol-float",
  match = { class = "^(pavucontrol)$" },
  float = true,
})

hl.window_rule({
  name = "settings-float",
  match = { class = "^(nwg-look|wdisplays|qt6ct|qt5ct|kvantummanager)$" },
  float = true,
})

hl.window_rule({
  name = "easyeffects-float",
  match = { class = "^(easyeffects)$" },
  float = true,
})

hl.window_rule({
  name = "archive-float",
  match = { class = "^(org.kde.ark|file-roller)$" },
  float = true,
})

hl.window_rule({
  name = "cs2-immediate",
  match = { class = "^(cs2)$" },
  immediate = true,
})
