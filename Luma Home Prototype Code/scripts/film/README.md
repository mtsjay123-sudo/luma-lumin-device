# Filming the apps

Two short videos of Luma's apps in use, for the owner to see how they look: `demo/app-videos/luma-desktop.mp4` and
`luma-phone.mp4`. No brain runs while filming, so everything Luma says in them is done by its own code (a timer, a
list, a reminder, an alarm, a sum, a saved fact). Nothing in them is free conversation.

To make them again (needs node with Playwright, and ffmpeg), from `Luma Home Prototype Code/`:

    PYTHONPATH=src python3 scripts/film/serve.py 8791 &          # a Luma seeded with a few things said
    node scripts/film/film_desktop.cjs out/film/desk             # writes a .webm
    node scripts/film/film_phone.cjs out/film/phone
    ffmpeg -i out/film/desk/*.webm -c:v libx264 -crf 25 -pix_fmt yuv420p -movflags +faststart -an ../demo/app-videos/luma-desktop.mp4
    ffmpeg -i out/film/phone/*.webm -c:v libx264 -crf 24 -pix_fmt yuv420p -movflags +faststart -an ../demo/app-videos/luma-phone.mp4

Start a fresh server for each film: what the first one sets (an alarm, a reminder) is still there for the second.
