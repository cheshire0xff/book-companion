"""The viewer's shell, which every catalogue's viewer shares.

Modules: web (request and response types), server (http.server adapter), app (the base
application: forms, static files, routing and errors), layout (the frame of every page),
themes (color palettes), assets (static files), scan (what a folder with pics/ holds) and
parts (the HTML of images, prompts and favorites). Each catalogue adds its own scan, pages
and routes.
"""
