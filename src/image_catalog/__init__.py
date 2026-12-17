"""What every image catalogue shares: prompt sidecars, making, importing and rejecting
images, favorites, and the viewer's shell.

A catalogue, such as the Book Companion's library, describes itself with a `Catalog`
(catalog.py) and passes it in, so this code never asks which catalogue it serves. It
imports only image_making; the catalogues import it, never each other.
"""
