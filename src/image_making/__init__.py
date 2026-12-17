"""image-tools: make images from finished prompts, and show several in one numbered picture.

It is the image-making plugin's package. Other plugins' packages may import it, but it
never imports them.
"""

# The image files the tools save and look for, each with the type it is served as. The
# types are explicit because on Windows, mimetypes reads the registry, which can be wrong.
IMAGE_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".avif": "image/avif",
    ".gif": "image/gif",
}
IMAGE_SUFFIXES = frozenset(IMAGE_TYPES)
