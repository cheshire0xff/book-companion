---
name: gallery
description: "Use when the user wants an image for their gallery: preparing its prompt, making (generating, drawing) it with Codex (optional) or another tool they choose, or opening a page where they bring back an image they made elsewhere; putting an image they already have into the gallery; saving an idea for the gallery to make later; choosing which of several images stay or which is a subject's favorite; describing a world or a recurring character for later images; rejecting an image or learning from rejected ones; or publishing the gallery. Only when the user mentions their gallery: a plain request for an image, such as 'make me a dragon', belongs to image-making:generate-image. Not for images from books in the user's library (book-images), nor for developing the gallery's tools."
argument-hint: "<what to make, and its collection if you like; a number for that many different images (as in '5 dragons'); 'add' for an image you already have; 'skimpy' for a revealing outfit (adult women only)>"
---

# Gallery

A gallery holds images the user makes from their own ideas, grouped into collections and subjects, each image with the prompt it was made from. Paths that start with `../` are relative to this skill's own folder. All other paths are relative to the gallery root.

## The gallery

**The root** is the folder that holds `gallery/` and `_incoming/`. Run every command there. If the session isn't in a gallery, use the path the user has given, in this conversation or in their own instructions; otherwise ask where their gallery is. If they have none, offer to create one: a folder with `gallery/` and `_incoming/images/` in it. Never create one without asking.

**If the root has an `AGENTS.md`, read it before any other gallery work and follow it.** It holds the gallery owner's own rules, such as whether the gallery is public, what may go in it, how it is published and how it is backed up. If it conflicts with this skill, ask the user.

```text
<gallery root>/
├── AGENTS.md                       # optional: the owner's own rules for this gallery
├── gallery.toml                    # optional: settings the tools read, such as how images are stored
├── gallery/
│   └── <collection>/               # a world (a setting of its own) or a theme (dragons, spaceships)
│       ├── description.md          # optional: what it is; for a world, how it looks
│       └── <subject>/              # one idea or thing: a character, a place, a ship, a scene
│           ├── description.md      # optional: for a recurring character or place, how it looks
│           ├── favorite.txt        # optional: the filename of the favorite image
│           └── pics/
│               ├── <name>-v01.png
│               └── <name>-v01.prompt.md
├── _incoming/images/               # images waiting to be imported
├── _originals/                     # originals of images the tools stored in another format
├── _cache/                         # web copies and thumbnails made by gallery export
└── _rejected/                      # rejected images and their prompts
```

- **Collections.** Use the collection the user names. Otherwise pick the one that fits best, and start a new theme only when none does. Say which you chose, so they can change it.
- **Subjects.** A new image of something already in the gallery goes to that subject, as a new version. A new idea gets a new subject. Name folders with lowercase, hyphen-separated slugs, such as `ember-wyrm`. `gallery sidecar new` creates a missing collection or subject.
- **Descriptions** are optional. They hold only what the user decided, so that later images match (section 6). A one-off subject doesn't need one.
- **The commands** are `gallery` (the check, prompt sidecars, `gallery view`, the user's local viewer, and `gallery export`, the static website) and `image-tools`, from the cheshire-skills package. If one isn't found, tell the user. Offer to install the package with `uv tool install git+https://github.com/cheshire0xff/cheshire-skills`, and run that only once they agree. If `gallery` is installed but doesn't know something this skill uses, ask the user to update it the same way. Don't modify the tools.
- **File safety.** Never overwrite a file. Don't delete images, prompts or descriptions unless the user asks. Never move or delete the user's own files outside the gallery, or Codex's originals. Only the commands write to `_originals/`; don't use it as a source, and don't move, edit or delete its files unless the user asks. Open `_rejected/` only to save a rejected image, or when the user asks about rejected images (section 5).

**`gallery check`** walks the whole gallery and reports, one line each, what the tools and skills can't use, with its path and what to do about it. Run it after importing or adding an image, or moving files. Resolve or report errors. Mention warnings, and don't rename or move anything because of one without asking. Waiting lines are not problems: images in `_incoming/` and prompts whose images aren't made yet. `gallery check --help` lists every rule.

## How images are made

Every image starts with a prompt saved in a sidecar (sections 1 and 2) and is imported from `_incoming/images/` (section 4). In between, it's made in one of these ways:

- **By the user, through the manual page** (section 3). The page shows them the prompt and reference pictures to copy into the image generator they use, and saves the image they bring back. Don't give them the prompt to paste instead, and don't ask them to download images into `_incoming/images/` themselves.
- **By you, with a tool you can run**, only when the user asks you to make, generate or draw the image, or asks for a number of images (section 3). Use the tool they choose. If they don't choose one, use Codex if they have it; otherwise open the manual page.

If they ask only for the prompt, or to save an idea for later, save the sidecar and stop there; it waits in `pics/` until its image is made. If it isn't clear who should make the image, prepare the prompt and ask.

Don't use an API key, a paid image API or another image service unless the user explicitly asks for it and confirms the cost, not even when another tool fails. Don't automate an image generator's website or a browser. Never say you made or saved an image when you only wrote a prompt.

## 1. Preparing a prompt

1. Decide where it goes (see "The gallery").
2. Read the collection's and the subject's `description.md`, if they have one. Keep the subject's look as its description says, and in a world, the world's look, unless the user asks otherwise.
3. Read the subject's existing sidecars, and for a character, the **Creative choices** and **Prompt** of the other characters in the collection: see "Variety" below.
4. Write down the **Idea**: what the user asked for, close to their own words, plus any details you take from a description, saying which.
5. Choose what the idea leaves open, such as composition, light, colors, clothes and faces. These are your **Creative choices**. Keep them apart from the Idea, so the user can see what came from them.
6. Use the style the user asks for. Otherwise use the world's, if its description gives one; otherwise choose one that suits the idea, and list it under **Creative choices**.
7. Write a self-contained prompt in plain language, without syntax that only some image generators understand. The image tool knows nothing about the gallery, so describe everything that should be visible, and don't rely on names.
8. Don't include contradictory requirements. Put first what matters most to the image.
9. Use reference pictures only if the user chose them or agrees, such as the favorite image of a character to keep its face. They are sent with the prompt. Say in the prompt what each one is for, in the order they are attached, and list them in the sidecar (section 2). They must be in the gallery; if the user wants to attach a picture from elsewhere, ask where to save it first, such as the subject's `pics/refs/`. Codex takes up to 5. Any format the gallery stores works, AVIF included: the commands give Codex and the manual page a PNG copy of an AVIF one, so list the stored image itself, never a converted copy or its original in `_originals/`.
10. **No real people.** Don't base anyone on a real person, and don't use a photo of one as a reference picture.

### Variety

- **Composition.** Vary the pose, framing, light and colors, so a new image doesn't repeat the subject's earlier ones. Keep what the user wants kept, such as when they ask for the same image with another background, and keep the style they want.
- **Faces.** When nothing decides a character's face, vary the facial choices between characters (face shape, jaw, nose, brow, eyes, lips, skin, signs of age), so they don't all get one generic face. Avoid repeating the facial choices in the other characters' sidecars in the collection.
- **Hands.** Keep them simple and natural. A different pose doesn't need a complicated gesture.
- List these choices under **Creative choices**, unless the user or a description decided them.

### The `skimpy` keyword

This is off by default. Use it only when the user puts the word `skimpy` in their request. It applies to every image in that request, but never carries over to another one. It gives a woman a more revealing outfit, like a confident fantasy heroine's: for example a low neckline, bare shoulders, a bare midriff or a high slit.

- **Women only.** Everyone else in the image is dressed as usual. If the image has no woman it can apply to, say so and prepare it without the keyword.
- **Adult women only.** Use it only for a woman the user, her description or her world's description presents as an adult. Never for one described or shown as a girl, a teenager, a student or childlike, whatever her stated age. If her age isn't clear, ask. Say in the prompt that she is an adult woman, and give her a mature face and adult proportions. In anime and other styles that often make adults look young, say this plainly.
- **Revealing, not explicit.** No nudity, see-through clothing, sexual acts or sexual poses, and no close-ups of her body. Give her a natural, confident pose, and make her face and character the focus. Don't use it for scenes of captivity, abuse, injury or grief.
- **Her world.** Use materials and designs that suit her world or the idea; leather, fur and armor don't suit every setting. Keep any look her description sets, apart from the outfit.
- List the outfit and the keyword under **Creative choices**, and put `skimpy` in **Keywords**.

If an image generator refuses a prompt, tell the user. Don't reword it to get around the generator's rules.

## 2. Prompt sidecar

Save the prompt in a sidecar in the subject's `pics/`, whoever will make the image. Create it from the gallery root:

```shell
gallery sidecar new gallery/<collection>/<subject> <name> --title "<short description>"
```

`<name>` is a descriptive name without a version, such as `ember-wyrm-portrait`; the command adds the next version, creates a missing collection or subject folder, fills in the header and prints the path. Add `--prompt-model "<model>"` only if you know it for certain, `--keyword skimpy` if the image is made with that keyword, and `--codex` if you'll make the image with Codex (section 3), not for the manual page. Fill in the sections, then run `gallery sidecar check <sidecar>` and correct what it reports. `--help` explains both.

A sidecar looks like this:

```markdown
# Image prompt: <short description>

- Keywords: <none, or skimpy>
- Prepared: <YYYY-MM-DD>
- Prompt model: <the model that prepared the prompt, or unknown>
- Image model: not supplied yet
- Cost: not supplied

## Idea
- What the user asked for, close to their words.
- From the subject's description: any detail taken from a description, saying which.

## Creative choices
- Everything you added: composition, light, colors, style, clothes, faces.

## Prompt
> The image prompt, every line quoted.

## Reference pictures
- None.

## Notes
- Anything uncertain or left out, and the original image filename of an added image.
```

**Reference pictures** lists the pictures sent with the prompt, in the order they are attached, as ``1. `gallery/<path>`: what it's for``, or `- None.` Exactly these pictures are sent, and they must be in the gallery.

**Keywords** says `skimpy` if the image is made with it, or `none`. Write it even when the title or **Creative choices** already say so: tools read this field, not the notes.

Write **Prompt model** only when you know for certain which model you are; otherwise `unknown`. **Image model** and **Cost** describe the made image, and you can't see either: `--codex` fills them in for Codex; otherwise write what the user or the tool reports, at import or later. Never guess them.

The tools never change a sidecar after creating it. Keep it up to date yourself. When the user makes the image, assume they used the prompt unchanged, unless the page reports a changed prompt or they tell you. Then replace the prompt with the final one, or say in **Notes** what they changed; if they can't give the final wording, keep the prompt and say in **Notes** that the final one is unknown.

## 3. Making the image

First load the `image-making:generate-image` skill and follow it. It covers which tool to use, how many images to make, what they may cost, and what to do if a tool fails. If that skill isn't available, the image-making plugin isn't installed: tell the user to install it with `/plugin install image-making@cheshire0xff`, and leave the sidecar ready.

1. Save the sidecar first. Once an image has been made from it, leave its prompt as it is, and put a changed prompt in a new version. To try the same prompt again, use the same sidecar until one of its images is imported; after that, make a new version with the same prompt.
2. Make the image from the sidecar, with `gallery sidecar make`. Run it from the gallery root:
   - **The manual page:** `gallery sidecar make --tool manual <sidecar>`, in the background, because it waits until the user finishes on the page, for up to two hours. Tell the user the page is open, and give them the address it prints. Then wait for it to finish; don't check on it. Write the image model and cost it reports into the sidecar, or `not supplied`, and record a changed prompt as section 2 says. If the image came from a file, add `- Original image filename: <name>` to **Notes**.
   - **Codex:** `gallery sidecar make <sidecar>`, allowing up to 10 minutes. The sidecar must say that Codex makes the image (`sidecar new --codex`).
   - **Another tool:** check the sidecar first, then save the image unchanged in `_incoming/images/`, named after the sidecar with its own extension (`-take2` and so on if the name is taken; never overwrite). Write what the tool reports in **Image model** and **Cost**.

   It makes nothing if the sidecar has a problem, if it's for the other tool, or if it already has an imported image; `gallery sidecar make --help` says what to do about each.
3. Look at the image and compare it with the prompt and any reference pictures: the subject's look, left and right, hands, and any unwanted text. Give the user its path, and say honestly what matches and what doesn't.
4. Import it (section 4) once the user says they want it, or straight away if they already asked you to. Choosing it on the manual page counts as wanting it. If they reject it, save it as a rejected image (section 5). Pointing out a flaw or asking for another version doesn't mean they reject it: ask if it's unclear.

### Several images at once

A number in the request, as in `5 dragons`, means that many different images. This works only with a tool you can run yourself, not the manual page: check that first, as `image-making:generate-image` says, before you write anything. If you can't, offer one image through the manual page instead.

Follow "Several images at once" in `image-making:generate-image`, and:

1. **Plan.** Read the subject's descriptions and sidecars once. Keep the subject's look, the style and everything else the user asked for in every image, and vary what they left open. Every image must differ from each of the others in at least three of: setting or moment, outfit, pose, expression, framing, light and colors. For a character's face: if the user has chosen one (in its description, its favorite image, or by saying so), use it in every image; otherwise give each image clearly different facial choices, so they can choose. Never use an image from the set as a reference for another one in it.
2. **Keywords** apply to every image in the set. If one can't be used for all of them, ask before making any.
3. **Sidecars.** Give each image its own sidecar, created just before making it, with `sidecar new --codex` and `--set <N>/<M>`, such as `--set 2/5`.
4. **Choosing.** When you ask which images stay, say that you'll import those and move the others to `_rejected/` with their sidecars, and that the user can add why, such as "keep 2 and 4, 1 has a weird hand". Once they've chosen, import the ones that stay, then reject the others (section 5), instead of deleting them. If the set stopped early and the user doesn't want to continue, delete the sidecars of images that weren't made. If they want to decide later, leave everything where it is.

## 4. Importing an image

1. Look for new images in `_incoming/images/` only, never in the user's Downloads or other folders.
2. An image named after a sidecar (its name, or that with `-take2` and so on) belongs to that sidecar. If several takes are waiting, import only the one the user chose. For an image with its own name, if its filename clearly matches exactly one waiting sidecar, use that one; otherwise ask. Don't decide by looking at the image alone.
3. Import it from the gallery root with `gallery sidecar import <sidecar>`, adding the image's path if it has its own name or to choose one of several takes. It stores the image in `pics/` under the sidecar's name, as the gallery's settings say (`gallery.toml`, if it has one): an exact copy, or a copy in the format the settings choose, with the original kept in `_originals/`, which it reports as `Original:`. It checks what it stored before removing the staged image. If it fails, don't move or rename the files by hand; tell the user what it said.
4. For an image with its own name, add `- Original image filename: <name>` to **Notes**: the filename only, never its folder.
5. Never edit, crop or re-encode the image yourself unless the user asks. Storing it in the format the settings choose is `sidecar import`'s job.

Then run `gallery check`, and tell the user where the image and sidecar are, and that `gallery view` shows them.

### Adding an image made elsewhere

When the user asks to put an image they already have into the gallery, such as one made earlier with `image-making:generate-image`:

1. Decide its collection and subject (see "The gallery").
2. Copy the file into `_incoming/images/` under its own name; never move it, and never overwrite a file there.
3. Create its sidecar with `gallery sidecar new`, and fill it from what you actually know. Take the prompt from where the image was made, such as this conversation; if you don't know it, write `> Unknown.` Write the **Idea** from what the user says about it. **Prepared** gets today's date: change it to the day the image was made if you know it, and otherwise to `unknown`, which `gallery view` shows last. Write **Image model** and **Cost** if you know them, and otherwise `unknown`.
4. Import it with its path (step 3 above), and add its original filename to **Notes**.

## 5. Rejected images

Rejected images and their prompts are kept in `_rejected/`, because they help improve the prompts. Save one only once the user has clearly rejected it. If they ask you to delete it instead, follow step 6 of "Several images at once" in `image-making:generate-image`.

```shell
gallery sidecar reject <sidecar>
```

- It finds the image as `sidecar import` does: give the image's path if it has its own name, or to choose one of several takes.
- Add `--reason "<reason>"` only if the user gave one, in their words. Put what you noticed yourself in `--note "<note>"`.
- It saves the image, stored as `sidecar import` would, with a copy of the sidecar that records the date, reason, note and skill version, in its own folder such as `_rejected/<collection>/<subject>/<name>-v03-3fa9c1d2/`. Then it removes the image from `_incoming/images/` and the sidecar from `pics/`, unless the sidecar has an imported image or other takes waiting. Add `--keep-sidecar` if the user wants to use the prompt again.
- Imported images can't be rejected. If it fails, don't move or delete files by hand; tell the user what it said.
- Unless `_rejected/` already has a `.gitignore`, the command adds one that keeps its images out of Git.

**Learning from them:** look in `_rejected/` only when the user asks, such as to improve prompts. Compare each image with its prompt, keep the user's reasons apart from your notes, and look for problems that repeat. One rejected image doesn't prove its prompt is bad. Suggest changes, and make them only if the user agrees.

## 6. Favorites and descriptions

- A subject's `favorite.txt` holds the filename of one image in its `pics/`. `gallery view` shows it first and uses it as the thumbnail, and the user can choose it there. Write or replace the file only when they ask you to set a favorite, and delete it only when they ask you to remove one.
- **A recurring character's or place's look.** When the user makes an image its favorite, or says they like how it looks, offer to write that look into the subject's `description.md`, so later images match. Write it from that image's sidecar (its **Idea** and **Creative choices**, and its prompt), never from looking at the image, and only what the user agrees to. Say which image it comes from.
- **A world's look.** When the user describes how a world looks, offer to record it in the collection's `description.md`.
- Never put anything in a description that the user hasn't decided. Change or remove what's there only when they ask.

## 7. Publishing

Publish only as the gallery's `AGENTS.md` says, and put nothing online without the user's OK.

Without one, tell the user that `gallery view` shows the gallery on this computer, and offer `gallery export <folder>`. It writes the gallery as a static website that any web host can serve: the kept images with their prompts, and the descriptions, without rejected images, anything waiting, or the viewer's buttons. Ask which folder, and don't put it inside `gallery/`. Where it goes online, and how, is the user's choice. `gallery export --help` says what it publishes and how exporting again into the same folder works.

After an export, give the user its summary: how many pages and images it has, and how many files were written and removed.
