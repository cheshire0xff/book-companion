"""image-tools: make images from finished prompts, and show several in one numbered picture.

It is the image-making plugin's package. Other plugins' packages may import it, but it
never imports them.
"""

# The image files the tools save and look for.
IMAGE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".webp", ".gif"})
