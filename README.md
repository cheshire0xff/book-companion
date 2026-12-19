# cheshire-skills

[![CI](https://github.com/cheshire0xff/cheshire-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/cheshire0xff/cheshire-skills/actions/workflows/ci.yml)

Claude Code plugins, in one marketplace:

| Plugin | What it does |
| --- | --- |
| `image-making` | Makes images with Codex and your ChatGPT login, with another tool you choose, or through a page where you bring back an image you made in any generator; and lets you choose from several made at once |
| `book-companion` | A spoiler-safe companion for your own EPUB library (below). It makes its images with `image-making` |
| `gallery` | A [gallery](#gallery) of images made from your own ideas, grouped into collections and subjects, each image with its prompt, and a local viewer. It makes its images with `image-making` |
| `dev` | Everyday development helpers: `/dev:answer-only` answers a question without changing anything, and `filter-fixes` picks which proposed fixes are worth doing |

Every plugin's commands come from one Python package. Install it with [uv](https://docs.astral.sh/uv/), and run the same command again to update it:

```shell
uv tool install git+https://github.com/cheshire0xff/cheshire-skills
```

Then, in a Claude Code session, add the marketplace and install a plugin:

```text
/plugin marketplace add cheshire0xff/cheshire-skills
/plugin install book-companion@cheshire0xff
```

`book-companion` and `gallery` need `image-making`, and Claude Code installs it along with them. If yours doesn't, because it's an older version, install `image-making@cheshire0xff` as well. For images only, install just `image-making@cheshire0xff`.

## Book Companion

A spoiler-safe companion for your own EPUB library, run by an AI agent (Claude Code). The library is ordinary files and folders on your machine; this repository holds the tools and skills, never your books. To see what a library looks like, or to try the tools before importing your own books, use the small example library in [`examples/`](examples/README.md). These skills handle the work:

| Skill | Use it for |
| --- | --- |
| `/book-companion:book-import` | Importing an EPUB from `_incoming/epubs/` |
| `/book-companion:book-images` | Preparing image prompts, optionally generating the images, and importing them |
| `/image-making:generate-image` | Making images with Codex or another tool (optional), or through a page where you bring back an image you made; book-images uses it, and it can make other images too |
| `/book-companion:book-companion` | Spoiler-safe questions, entity profiles, reading progress |
| `/book-companion:book-memory-extraction` | The book memory of a finished book, and condensing it |
| `/book-companion:book-review` | Your own review of a book you've finished, written from an interview |

You can also just ask in plain language; the agent picks the skill from its description. Shared rules live in `plugins/book-companion/skills/book-companion/library.md` (layout, file safety) and `spoiler-rules.md` (reading boundary), which the skills read before working.

## Setup

The tools and the library are separate. You install the plugins and the commands once, then work from your library folder.

1. **Prerequisites:** [uv](https://docs.astral.sh/uv/) and [Calibre](https://calibre-ebook.com/) (its `ebook-convert` does the conversion). Both run on Windows, macOS and Linux; on Linux, make sure `ebook-convert` is on your PATH. Optional: [Codex](https://developers.openai.com/codex), signed in with ChatGPT, if you want the agent to generate images with it. Everything else works without it.
2. **Install the commands** with the `uv tool install` command at the top: `book-search` (the spoiler-bounded search the skills use for story questions), `book-convert` (EPUB conversion), `book-library` (the library check, and prompt sidecars for images), `book-view` (a local viewer for your notes and images) and `image-tools` (making images).
3. **Install the skills:** the `book-companion` plugin, with the `/plugin` commands at the top.
4. **Create your library:** an empty folder with `_incoming/epubs/` and `_incoming/images/` inside. Open that folder in VS Code (or start `claude` in it). The skills treat the current folder as the library. Keeping it in a private git repository is a good way to back it up; never publish it, since it holds your books.

## Import a book

1. Copy the EPUB into `_incoming/epubs/`.
2. Ask: **`/book-companion:book-import Import the EPUB in _incoming/epubs/.`**
3. The agent identifies the title and author from the EPUB metadata/front matter, checks reliable bibliographic web sources for missing or ambiguous series/volume information, chooses a destination, moves the EPUB there as `source.epub`, converts it with `book-convert`, checks `book.txt` and `book-html/`, and creates metadata and reading-progress files.
4. Check the reported destination and any uncertain bibliographic details.

You usually do not need to provide bibliographic details yourself. If the EPUB, front matter, and reliable web sources still do not establish the series or volume, the agent will ask you rather than guess.

Each imported book keeps `book-html/`, from which `book-search` reads both the text and the chapter structure (the EPUB's table of contents), plus `book.txt`, a plain-text copy. The import checks the structure with `book-search check`, which reports only counts, so no chapter titles or story text are seen.

## Keep your reading progress current

After a reading session, tell the agent (`/book-companion:book-companion`) what you have completed. For example:

- `I finished chapter 18.`
- `I'm partway through chapter 19; last completed chapter is 18. I'm on physical page 247.`
- `I've finished the book.`
- `I finished Book Two, chapter 5.` (for books whose chapter numbering restarts in each part; the import tells you when that applies)

Progress is kept per series, in `books/<author>/<series>/reading-progress.md` (a standalone novel has its own in its book folder). The agent records it in the small `---` block at the top: the volume you're on (`volume`), its `status`, the last completed `chapter`, and `part` when that volume's numbering restarts per part. Earlier volumes count as read, later ones as unread. The rest of the file is free-form notes. The last completed chapter is the normal spoiler boundary. Physical page numbers are useful context, but do not reliably map to EPUB/TXT positions. If you only provide a page number, the agent may ask which chapter you have completed before researching the story.

## Ask about the book

Examples:

- `What do we know about Valka's appearance so far?`
- `Describe the city where Hadrian first arrives, using only what I've read.`
- `Remind me what this faction is and where it has appeared.`
- `I'm starting book 2. Remind me how book 1 ended.`

The agent should check the reading checkpoint first, use the book text only through that boundary, and distinguish details stated in the book from inference. Do not rely on external wikis for story lore.

For a book you've finished that has a [book memory](#book-memory), the agent starts from the memory. That makes recaps and who-is-who questions quick and cheap. It still checks the details and chapters it cites in the text, and searches the text for the volume you're reading now. It never opens the memory of a book your progress doesn't mark as read.

The agent searches with `book-search`. Pointed at a series directory, it searches every volume of the series up to your recorded story point: earlier volumes fully, the current volume up to your boundary, later volumes not at all. It never returns text past that, including later chapter titles from a book's contents page. You can use it yourself too:

```powershell
book-search search   books/christopher-ruocchio/sun-eater "Valka" --word --count
book-search search   books/christopher-ruocchio/sun-eater "Valka" --to "volume 1 chapter 46"
book-search read     books/christopher-ruocchio/sun-eater "volume 1 chapter 46"
book-search read     books/christopher-ruocchio/sun-eater --from "v1 ch40" --to "ch46"
book-search chapters books/christopher-ruocchio/sun-eater
book-search check    books/christopher-ruocchio/sun-eater   # structure report, no titles
```

A place is written in words, `"volume 1 chapter 46"`, or short, `"v1 ch46"`. `--to` narrows the search to an earlier story point and `--from` makes it begin later. Anything past your progress is refused unless `--allow-spoilers` is added, which the agent does only when you've explicitly allowed it. `--help` explains places, chapters, parts and sections.

## Generate an image

The agent researches what you've read and saves an image prompt in a sidecar. You then make the image in any image generator, such as ChatGPT Images, and bring it back through a page the agent opens for you. If you have Codex, the agent can also make the image for you. If you prefer another tool the agent can run, tell it which one and how to use it. There is no required number of images per character or location. Create images when they are useful or requested.

Add the word `modern` to a request for fan art of a character in present-day clothes. It works for any character, is still spoiler-safe, and is marked as not canon. Like `skimpy` below, it applies only to that request, and you can use both together if the `skimpy` rules allow it.

Add the word `skimpy` to a request to give a woman a more revealing fantasy outfit, without nudity. It applies only to that request, only to women the book clearly shows are adults, and never to men. Without the word, nothing changes.

Each image's sidecar lists the keywords it was made with under **Keywords**, or says `none`, so tools can tell these images apart, for example to leave them out of something you share.

### Make it yourself

Ask for the image, for example: **`/book-companion:book-images Make a full-body portrait of Valka, based only on what I've read. I'll make it myself.`**

The agent researches the relevant passages and writes a prompt sidecar in the character's or location's `pics/` directory. `book-library sidecar new` creates it with the version, reading progress and dates filled in, and `book-library sidecar check` checks its form once the agent has written the rest. If you want to attach existing pictures, the sidecar lists them under **Reference pictures**, in order. From the same research it writes `description.md` if there isn't one yet, or adds details the existing one lacks. It also checks earlier prompts, to keep the character or place consistent while varying the pose, framing, lighting and colors.

Then it opens a page in your browser. It shows the prompt and any reference pictures, each with a button that copies it, ready to paste into ChatGPT Images or any other image generator. Make the image there, then bring it back to the page: drop the downloaded file on it, paste the image, choose the file, or save it into `_incoming/images/`, where the page notices it. A downloaded file is best, because a pasted image is the browser's copy, without the file's own details. You can also fill in the image model, the cost, and the prompt you used if you changed it. Click **Use this image**, and the page saves it unchanged in `_incoming/images/`, named after the sidecar. The page runs only on your computer, and sends nothing anywhere. It waits up to two hours, and **Cancel without an image** ends it.

The agent looks at the image and imports it: `book-library sidecar import` copies it to the sidecar's versioned name in the entity's `pics/` folder (or converts it, if the library's settings say so; see [Library settings](#library-settings)), checks the copy, and only then removes it from `_incoming/images/`. The agent records what you filled in, and the original filename if the image came from a file. If an image in `_incoming/images/` isn't named after a sidecar, such as one you saved there earlier, ask the agent to import it: **`/book-companion:book-images Import the new image.`** It matches the filename to a waiting sidecar, and asks if the match isn't clear.

### With Codex (optional)

Ask for the image itself, for example: **`/book-companion:book-images Generate a full-body portrait of Valka, based only on what I've read.`**

The agent writes the sidecar, then follows the `image-making:generate-image` skill and runs `book-library sidecar make`, which has Codex's built-in image tool make one image. Codex can come from your PATH or the ChatGPT extension for VS Code. The image is saved unchanged in `_incoming/images/`; have a look, and ask the agent to import it if you like it. To keep a character's face or redraw a picture in another style, tell the agent which existing picture to start from; it is sent to OpenAI with the prompt. It sends exactly the pictures the sidecar lists under **Reference pictures**, and makes nothing if `book-library sidecar check` finds a problem with the sidecar. The sidecar says from the start that Codex makes the image, so nothing needs recording afterwards, and `book-library sidecar import` finds the image by its name.

Each image uses your ChatGPT plan's Codex limits, and may use its credits once those run out. It runs Codex only if Codex is signed in with ChatGPT, removes API keys from Codex's environment, and never retries. The agent makes one image per request unless you ask for more. Codex doesn't report the image model, so the sidecar doesn't name one. Codex also keeps the originals, in `~/.codex/generated_images`.

To choose from several different images, add a number: **`/book-companion:book-images 5 Valka`**. This works only if the agent can make the images itself, with Codex or another tool, so it checks that first. It never asks you to make several yourself. The agent plans them all first so that they vary, and makes them one by one, each with its own sidecar. If you haven't chosen a character's face yet, the faces vary too, within what the book says. Once you have, every prompt describes that face. No image in the set is used as a reference for another. Keywords apply to all of them. You get one numbered overview picture, and say which ones stay, for example "keep 2 and 4". The agent imports those and saves the others as rejected images.

For a single image, if you don't have Codex or it isn't signed in with ChatGPT, the agent opens the page for you instead.

### Rejected images

Tell the agent which image you don't want, and why if you like, for example: **`/book-companion:book-images Reject the new Valka image, the hand looks wrong.`** It moves the image and its sidecar to `_rejected/` and records the date, your reason, anything it noticed itself and the skill version. The sidecar also stays in `pics/` if another image uses it or you want to use the prompt again. This works for any image in `_incoming/images/` that has a sidecar, but not for imported ones.

You can then ask the agent to look through them for problems that keep coming up, and suggest better prompts or skill rules. Otherwise, it doesn't use them. Each image gets its own folder, so nothing is overwritten. `_rejected/` isn't in Git, so back it up another way if you want to keep it safe.

## Book memory

When you finish a book, say so and ask for its memory, for example: **`/book-companion:book-memory-extraction I've finished Empire of Silence.`** The agent records the book as finished in `reading-progress.md` if it isn't yet, reads the whole book with `book-search`, and writes two files in the book's folder:

- `chapters.md`: chapter-by-chapter notes;
- `reference.md`: structure and chronology, characters, world, open threads, and the end state.

They are spoiler-complete notes for recalling the book later, for example before you start the next volume. They are long; for a shorter version, ask to condense it: **`/book-companion:book-memory-extraction Condense the Empire of Silence memory.`** That writes `chapters-condensed.md` from `chapters.md` and keeps the full files.

The book's `metadata.md` ends with a short log of its memory: each run adds a dated entry with the files and the model. The agent can't see what a run cost, so tell it afterwards, for example **`/book-companion:book-memory-extraction The Empire of Silence memory cost $4.20.`**, and it fills it in. You can also note your own work there, such as having read the files through or fixed something by hand, by telling the agent or by editing the log yourself.

There is no memory for a book you haven't finished. While you are reading, questions and recaps are answered from the text up to your progress.

## Review a book

When you've finished a book, ask the agent to interview you about it: **`/book-companion:book-review Let's review Empire of Silence.`** It asks one question at a time, starting with your gut reaction and following up on what you say: characters, scenes, the ending, how the book compares with earlier volumes and what you expect from the next one, and finally a rating out of 5 stars, which you can skip. Say "that's enough" whenever you like. It then writes `review.md` in the book's folder, in the first person and in your own words, tidied up, and makes any changes you ask for.

The agent doesn't read the book for this, which keeps it cheap. If the book has a memory, it reads `chapters-condensed.md` (when there is one) and `reference.md` to ask about specific characters and moments; without one, it works from what you tell it. Come back after a reread and it adds a dated section, keeping what you wrote before.

## Browse the library

Run `book-view` in your library folder (or `book-view path/to/library`). It starts a small web server on this computer only (`http://127.0.0.1:8765/`), opens your browser, and runs until you press Ctrl+C:

- **Library:** every series and standalone book, with your reading progress and pictures.
- **Series:** the books with their notes (metadata, your review, reference, chapter notes), and each character, location, faction or object, by category.
- **Entity:** its images, each with its prompt, next to the rendered `description.md`, plus any prompts still waiting for an image. Each image also has a page of its own, at `<entity>/pics/<name>/`.

The layout switch, in each page's header or at the foot of its sidebar, shows the same page in one of four layouts:

- **Wall**, the default: every picture whole, in justified rows, and each picture's page with its details beside it.
- **Exhibition:** a featured work, then a room for each series, with serif display type.
- **Cinema:** large pictures and shelves of cards, dark until you choose otherwise.
- **Contact sheet:** a working view, with a tree of the whole library beside every page. It shows frames or a table with each file's shape, size and pixels, filters for entities without a favorite or with rejected images, each entity's images side by side, and a Check list of what needs a look: entities without a favorite, without images, with prompts waiting, and with rejected images.

To choose an entity's main image, click **Make favorite** by the image on the entity's page (in Contact sheet, on its card). Click **Favorite** to remove it as the favorite. The favorite is used as the thumbnail and comes first on the entity's page. Its filename is saved in `favorite.txt`, next to `description.md`, the only file `book-view` ever changes. You can also edit it yourself or ask the agent to change it. Without one, the newest image is used, going by the files' modified dates (Git can change these, for example when you switch branches). The other images follow, newest first.

To see rejected images too, run `book-view --rejected`. The footer of every page then links to **Rejected images**, a page organized like the library: each series or standalone book with the entities that have rejected images, each shown by its newest one, whole. A series has its own page, by category, and each entity too. That page shows every image whole, with its date, your reason, the agent's notes, the skill version and the prompt. An entity's normal page also links to its rejected images. Rejected images never mix with the kept ones, and without `--rejected` they aren't shown at all.

Pages are rendered from the files on every request, so reload after adding an image or editing a note. Memory notes and reviews of books past your recorded progress stay behind a "Spoilers: … Show anyway" box until you open it. The viewer never shows a book's text (`book.txt`, `book-html/`, `source.epub`) or anything outside the library. Use `--port N` if 8765 is taken, and `--no-browser` to only print the address.

The "Palette" menu, beside the layout switch, chooses light, dark or auto (your system's setting), and the color palette: Forest & Moss (the default), Midnight & Gold, Parchment & Oxblood, Graphite & Indigo, Velvet Plum or Leather. Your browser remembers the layout, the palette and the mode in cookies. Until you choose a mode, Cinema is dark and the other layouts follow your system. Palettes are defined in `src/image_catalog/view/themes.py`; adding one there adds it to the picker, and the tests check that its text stays readable.

The pages use the fonts Inter, Instrument Serif, Space Grotesk, IBM Plex Sans and IBM Plex Mono, which the viewer serves itself, so a page makes no request to another site. They are bundled under the SIL Open Font License 1.1, each with its `OFL.txt`, in `src/image_catalog/view/static/fonts/`. The pages have no scripts: the switch and the menus are forms and disclosures, and Contact sheet's choices are radio buttons that the stylesheet reads.

## Check the library

Run `book-library check` in your library folder (or `book-library check path/to/library`). It walks the whole library and prints, for each series and standalone book, one line per problem: its path and what to do about it.

```text
## books/christopher-ruocchio/sun-eater
  error    books/christopher-ruocchio/sun-eater/volumes/02-howling-dark/book.txt: missing. Convert the EPUB: book-convert …
  warning  books/christopher-ruocchio/sun-eater/characters/Valka: not a lowercase, hyphen-separated slug. Rename it valka, if the user agrees.
  waiting  books/christopher-ruocchio/sun-eater/characters/valka-onderra/pics/valka-armor-v01.prompt.md: a prompt prepared; its image is not imported yet. …
```

- **Errors** are things the tools or skills can't use as they are: missing files, a `book-html/` that `book-search` can't read, or reading progress that is invalid or names a chapter the book doesn't have. With an error, the command exits with status 1.
- **Warnings** work but go against the library's layout: a book memory of a book not marked finished (a spoiler risk), an image without its prompt sidecar, a sidecar missing part of the template or listing a reference picture that isn't in the library, or a folder name that isn't a slug.
- **Waiting** lines are next steps, not problems: EPUBs and images in `_incoming/`, and prompts whose images aren't imported yet.

`book-library check --help` lists every rule, by severity, and what isn't checked. The check only reads; it never moves, fixes or deletes anything. Like `book-search check`, it shows no titles or text. The skills run it after importing a book or an image.

## Library settings

By default, the tools store every image exactly as it was made. A library can change that with a `library.toml` file in its root:

```toml
[images]
format = "avif"   # store PNGs as AVIF; "original", the default, stores them as made
quality = 80      # the AVIF quality, 1 to 100 (default: 80)
```

With `format = "avif"`, `book-library sidecar import` and `sidecar reject` store a PNG as an AVIF with full color resolution (4:4:4). JPEG, WebP, AVIF and GIF images are stored as they are, so nothing is compressed twice. So are animated PNGs, which would keep only their first frame, and 16-bit greyscale ones, which converting would clip to white. Images already in the library aren't touched. Before anything moves, the AVIF is checked: it must decode, have the PNG's size, and look like it (a PSNR of at least 30 dB, which catches a broken encode). On 45 generated images, quality 80 made files about 10 times smaller than the PNGs, at 35 dB or more.

The PNG is kept in `_originals/`, under the stored image's path, such as `_originals/books/<author>/<series>/characters/valka-onderra/pics/valka-portrait-v03.png`, and the command prints where. The first time, `_originals/` gets a `.gitignore`, so the originals stay out of Git; back them up another way if you want to keep them. An unknown setting or a bad value is refused, with the file and the setting named. Writing AVIF needs a Pillow whose wheels include it: 11.3 or later, on any system but Windows on ARM.

AVIF images also work as reference pictures: Codex gets a PNG copy, with the same pixels, and the manual page shows one.

A library can also have an `AGENTS.md` in its root, with its owner's own rules for it, such as how it is backed up. The skills read it before any other library work.

## Gallery

The `gallery` plugin keeps a gallery of images made from your own ideas, unrelated to any book: sci-fi scenes, dragons, original characters, whole worlds. Like a library, it's ordinary folders on your machine, with each image's prompt kept beside it. Install the plugin with `/plugin install gallery@cheshire0xff`; its command, `gallery`, comes with the package above. To see one, look at the small example gallery in [`examples/`](examples/README.md).

Create your gallery: an empty folder with `gallery/` and `_incoming/images/` inside. Work in it, or tell the agent where it is, such as in your `~/.claude/CLAUDE.md`, so you can ask for images from any folder.

```text
<gallery>/
├── AGENTS.md                   # optional: your own rules for it, such as how to publish it
├── gallery.toml                # optional: its settings, as for a library (see "Library settings")
├── gallery/
│   ├── dragons/                # a collection: a theme,
│   │   └── ember-wyrm/         # with a subject: one idea or thing
│   │       ├── favorite.txt    # optional: its favorite image
│   │       └── pics/           # its images and their prompt sidecars
│   └── ashen-reach/            # or a world, whose description.md says how it looks
├── _incoming/images/           # images waiting to be imported
├── _originals/                 # originals of images stored in another format
├── _rejected/                  # rejected images and their prompts
└── _cache/                     # web copies and thumbnails made by gallery export
```

Ask for an image *for the gallery*: **`/gallery:gallery Make a dragon asleep on a hoard of glass for my gallery.`** Only requests that mention the gallery go into it. "Make me a dragon" makes an image with `image-making` and saves it in your Pictures folder; if you like it, ask **`/gallery:gallery Put that dragon in the gallery.`** The agent copies it in, and leaves your file where it is. You can also save an idea to make later.

The agent puts the image in the collection you name, or the one that fits best, and says which. Its prompt sidecar keeps your idea apart from the agent's own creative choices, so you can see what came from you. The image is made as for the library: through the page, with Codex, or several at once to choose from, and the `skimpy` keyword works with the same limits (adult women only, never explicit). When you make an image of a recurring character or place your favorite, the agent offers to write its look into the subject's `description.md`, so later images match. A world's `description.md` says how the world looks.

`gallery view` shows the gallery in your browser, at `http://127.0.0.1:8766/`, in the same layouts, palettes and modes as `book-view`: the newest images, going by the day each prompt was prepared, the collections, each subject's images with their prompts, and a page for each image. `--rejected` adds the rejected images, as in `book-view`. `gallery check` reports what the tools can't use, as `book-library check` does for a library, and a `gallery.toml` works as `library.toml` does.

`gallery export <folder>` writes the gallery as a static website, with the same pages as `gallery view`, for any web host, such as GitHub Pages. It has the kept images with their prompts and the descriptions, but no rejected images, nothing waiting, and no buttons or palette menu. Every page is there in each layout, in a folder of its own (`wall/`, `exhibition/`, `cinema/`, `sheet/`), and the layout switch links to the same page in the others; `--layout` picks the layout of the site's address (Wall unless given). `--palette` picks its colors, light or dark as the visitor's system says (Cinema always dark). A PNG is shown through a WebP web copy, other images as they are, and every image gets a WebP thumbnail; both are cached in `_cache/`, so the next export encodes only new images. Links are relative, so the site works under any path. Exporting again into the same folder updates it: it rewrites only what changed and removes only files it wrote before, and it never touches other files, such as `.git`. If your gallery's `AGENTS.md` says how to publish it, the agent follows that.

## Where things live

This repository (the marketplace, its plugins, and the package with their commands):

```text
cheshire-skills/
├── .claude-plugin/
│   └── marketplace.json        # lets `/plugin marketplace add` install the plugins from this repo
├── plugins/
│   ├── image-making/           # .claude-plugin/plugin.json + skills/generate-image/
│   ├── book-companion/         # .claude-plugin/plugin.json (it needs image-making) + skills/:
│   │   ├── book-companion/     #   SKILL.md + shared library.md and spoiler-rules.md
│   │   ├── book-import/
│   │   ├── book-images/
│   │   ├── book-memory-extraction/   # SKILL.md + condensing.md and memory-log.md
│   │   ├── book-memory-factcheck-experimental/
│   │   └── book-review/
│   ├── gallery/                # .claude-plugin/plugin.json (it needs image-making) + skills/gallery/
│   └── dev/                    # .claude-plugin/plugin.json + skills/answer-only/, skills/filter-fixes/
├── examples/
│   ├── library/                # a small example library of invented books
│   └── gallery/                # a small example gallery
├── pyproject.toml, uv.lock     # uv project: the cheshire-skills package, with every command
├── src/
│   ├── image_making/           # the image-tools command: codex (makes an image with Codex), manual and
│   │                           # manual.html (the page for an image you make) and sheet (the numbered overview)
│   ├── image_catalog/          # what image catalogues share: prompt sidecars; sidecar check, make, import and
│   │                           # reject; the settings file and storing images as it says; the check's rules
│   │                           # about images; and view/, the viewer's shell (server, page frame, the four
│   │                           # layouts, palettes, fonts, image parts) and the static export
│   ├── book_companion/
│   │   ├── core/               # library layout, book structure, reading progress, spoiler boundary, the book sidecar template
│   │   ├── search/             # the book-search command
│   │   ├── convert/            # the book-convert command
│   │   ├── library/            # the book-library command (the library check, sidecar new, and the other sidecar commands)
│   │   └── view/               # the book-view command (local notes and image viewer: the library's scan, pages and routes)
│   └── gallery/                # the gallery command: its sidecar template, sidecar new, check, view's scan, pages and routes, and export
└── tests/
```

Your library (your own folder, not part of this repository):

```text
<library>/
├── AGENTS.md                   # optional: your own rules for the agents working in it
├── library.toml                # optional: the library's settings (see "Library settings")
├── _incoming/
│   ├── epubs/                  # EPUBs waiting to be imported
│   └── images/                 # generated images waiting to be imported
├── _originals/                 # originals of images stored in another format; not in Git
├── _rejected/                  # rejected images and their prompts; not in Git
└── books/                      # organized library; created as needed
```

The detailed agent workflows are in the `SKILL.md` files under each plugin's `skills/`. The book workflow is kept in on-demand skills rather than always-loaded project instructions. After a successful import, `_incoming/epubs/` is empty because the EPUB has been moved into its book directory.

## Development

Run `uv sync` in this repository. Before committing, run `uv run ruff check`, `uv run mypy` (strict, with the pydantic plugin) and `uv run pytest`.

The package has a module per plugin, and `image_catalog`, which the image catalogues share. `image_making` never imports the others, so it could become a package of its own; `image_catalog` imports only `image_making`; and a catalogue never imports another (a test checks all three). A catalogue describes itself to `image_catalog` with a `Catalog` (its words, its content folder and its sidecar template), so the shared code never asks which catalogue it serves. A plugin gets a package of its own only if it brings heavy dependencies.

To use your working copy, install the package in editable mode, and add the working copy as a local marketplace. In a terminal:

```shell
uv tool install --editable <path-to-this-repo>
```

Then in a Claude Code session:

```text
/plugin marketplace add <path-to-this-repo>
/plugin install book-companion@cheshire0xff
/plugin install gallery@cheshire0xff
```

Plugins from a local marketplace load from the working copy itself, so edits to the skills apply after `/reload-plugins` or at the next session. Don't also link the skill folders into `~/.claude/skills/`, or each skill loads twice.
