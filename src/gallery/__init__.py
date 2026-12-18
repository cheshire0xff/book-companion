"""The gallery: a catalogue of images made from ideas, unrelated to any book.

A gallery's root holds gallery/, with a folder for each collection (a world, or a theme
such as dragons) and in that a folder for each subject (one idea or thing: a character,
a place, a ship, a scene). The rest works as in every catalogue (image_catalog): each
subject keeps its images and their prompt sidecars in pics/, and the root holds
_incoming/images/ and _rejected/, and may hold gallery.toml and _originals/.

Modules: catalog (the layout and the sidecar template), sidecars (sidecar new), check
(gallery check), scan, pages and app (gallery view), and cli (the gallery command).
"""
