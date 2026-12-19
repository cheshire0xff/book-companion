---
name: book-images
description: "Use when preparing a spoiler-safe image-generation prompt for a character, location, faction, object or scene in the user's book library, when generating (drawing, making) that image with Codex (optional) or another tool the user chooses, or opening a page where the user brings back an image they made elsewhere, when importing a generated image from _incoming/images/ into the library, when choosing which of several generated images stay or which image is the favorite, when rejecting an image or learning from rejected ones to improve prompts, or when recording which model made an image and what it cost. Do not use for developing or modifying the Book Companion application or its scripts."
argument-hint: "<entity and image type, 'generate' to have the agent make it, a number to generate that many different images (as in '5 Valka'), or 'import'; add 'modern' for fan art in present-day clothes, or 'skimpy' for a revealing outfit (adult women only)>"
---

# Book Images

Paths that start with `../` are relative to this skill's own folder (the one holding this `SKILL.md`). All other paths are relative to the library root, the folder you run commands from.

Before starting, read both shared rule files:

- `../book-companion/library.md`: library layout, file safety, core principles.
- `../book-companion/spoiler-rules.md`: reading checkpoint and retrieval discipline. Every prompt must follow them.

## How images are made

Every image starts with a prompt saved in a sidecar (sections 1 and 2) and is imported from `_incoming/images/` (section 4). The workflow doesn't depend on any one image generator. In between, the image is made in one of these ways:

- **By the user, through the manual page** (section 3). This is how the user makes every image. The page shows them the prompt and reference pictures to copy into the generator they use (ChatGPT Images, unless they say otherwise). They bring the image back to the page, which saves it in `_incoming/images/`, named after the sidecar. Don't give them the prompt to paste instead, and don't ask them to download images into `_incoming/images/` themselves. You cannot access their account, gallery or browser downloads.
- **By you, with a tool you can run**, only when the user asks you to generate, draw or make the image, or asks for a number of images (section 3). This is optional. Use the tool the user chooses. If they don't choose one, use Codex if they have it; otherwise open the manual page.

If they ask only for the prompt, save the sidecar and offer to open the page. If it isn't clear who should make the image, prepare the prompt and ask whether they'd like to make it through the page, or you to generate it if you can. If the page can't run, such as when you can't run commands, say so; the sidecar stays ready for when it can.

Do not use an API key, a paid image API or another image service unless the user explicitly asks for it and confirms the cost arrangement, not even when another tool fails.

Do not automate an image generator's website or browser to submit prompts, extract generated images, or download results. Do not claim to have generated or saved an image when you have only written a prompt.

## 1. Preparing a prompt

1. Check the reading checkpoint: the front matter of the series' `reading-progress.md` (or the standalone book's). It bounds the research, and you record it in the sidecar.
2. Retrieve relevant passages only from safe chapters, with `book-search` as described in `spoiler-rules.md`. When the image shows an earlier moment, narrow the search to that story point (`--to "volume 1 chapter 46"`).
3. Check the entity's existing `description.md` and existing pictures/prompts. Keep the entity's look consistent with them, but not the composition (see "Composition variety" below). Compare each existing sidecar's recorded reading progress with this image's story point:
   - An image prepared at an earlier point may lack details established since.
   - An image prepared at a later point may show details from after the moment this image depicts; do not carry those over.
   - A sidecar without recorded progress is unknown; treat it with the same caution.
4. Collect the visual facts explicitly stated in the book.
5. Identify reasonable inferences separately.
6. Identify details the book does not specify. Choose only the creative additions needed to make a coherent image, and label them as interpretation.
7. Follow any image-specific direction from the user, such as photorealistic, cinematic, illustration, portrait, full-body, wide establishing shot, or a particular camera/composition.
8. Avoid adding plot spoilers through costumes, injuries, relationships, locations, props, transformations, or character states that occur after the checkpoint.
9. Write a self-contained prompt in plain language, without syntax that only some image generators understand, unless the user asks for it. Do not require the image model to know the book or recognize character names; describe the visible subject and context explicitly.
10. Do not include contradictory requirements. Prioritize the details that matter most to the requested composition.
11. If the image should start from existing pictures, such as to keep a character's face or redraw a picture in another style, use only pictures the user chose or agreed to. The image generator receives them with the prompt, so none may show anything from after the checkpoint or the moment this image depicts. Say in the prompt what each one is for, in the order they are attached, and list them in that order under **Reference pictures** in the sidecar (section 2). Codex can use up to 5. Any format the library stores works, AVIF included: the commands give Codex and the manual page a PNG copy of an AVIF one, so list the stored image itself, never a converted copy or its original in `_originals/`.

### Entity profile

The research for a prompt is most of an entity profile, so keep it. When the subject is a character, location, faction or object:

- If it has no `description.md`, create one from the source-backed details and inferences you collected, in the format of section 2 ("Entity profiles") of `../book-companion/SKILL.md`. Use only what this research found. No extra research pass is needed; the profile can grow later.
- If it has one, add the source-backed details it lacks, with their chapter references. Do not remove or rewrite what is there.
- Never put creative choices in the profile, facial-variety choices included: they are interpretation for this image, not canon. Keep inferences under **Reasonable inferences**, and never describe the entity from an image.

### Facial variety

When the book leaves facial features unspecified, vary the creative facial choices between characters (for example face shape, jaw, nose, brow, eye shape, lips, skin texture, signs of age) so portraits do not converge on one generic face. Before choosing, read the **Creative choices** sections of the other character prompt sidecars in the same series ("Composition variety" below also needs their prompts; the rest of each sidecar is not needed) and avoid repeating their facial choices. Never change canon details to create variety, and list each such choice under **Creative choices** in the sidecar.

### Composition variety

Continuity covers how an entity looks, not how each picture of it is composed. Vary the pose, framing, lighting and overall colors, so new images don't repeat earlier ones:

- Before choosing, read the **Prompt** sections of the entity's own sidecars. For a character, also read those of the other character sidecars in the same series. Use them here only to see what to avoid repeating, and never carry over story details from them.
- Follow anything the user asks for, and fit the story moment shown. Don't vary anything the user wants kept, such as when they ask for a new version of an image with only the background changed. Style is not part of this: keep the style the user wants.
- Never change canon details, such as hair, eye or clothing colors, to create variety. Vary colors through the light and surroundings, and in details the book leaves open.
- Keep hands simple and natural. A different pose doesn't need a complicated gesture.
- List these choices under **Creative choices** in the sidecar, unless the book or the user decided them.

### No global visual style

There is no mandatory art style for a book or series. A fictional universe may contain places with very different architecture, climates, cultures, materials, lighting, and moods.

- Do not create or enforce a series-wide visual-style guide by default, and do not make unrelated locations visually similar merely for consistency. The book's setting and the user's image-specific direction should guide each image.
- Maintain continuity for the same character, location, object, or recurring visual design when supported by the book and existing images. Treat consistency as **entity continuity**, not as one uniform artistic treatment.
- If the user explicitly requests a common visual style for a collection, follow that request for the specified images only.

### The `modern` keyword

This is off by default. Use it only when the user's request uses `modern` to ask for fan art, or asks in other words for a character in present-day clothes. It applies to every image in that request, and never carries over to another request. "Modern" describing an art style, as in "modern anime", doesn't turn it on. It shows book characters of any gender as fan art, in present-day clothes and, unless the user wants another setting, a present-day place.

- **Still the same character.** Keep their canon looks at the story point the image is based on, such as their face, hair, build, apparent age, tattoos, scars and any non-human features. Choose clothes that suit their personality, age and interests, with nods to the book where they fit. Modern clothes don't turn on `skimpy`: without that keyword, choose everyday clothes that aren't revealing.
- **Still spoiler-safe.** The reading checkpoint and story point still apply, including to clothes, props, places, companions and nods to the book.
- **Not canon.** Include `modern` in the filename and in **Keywords**. Under **Depicts**, write `modern fan art, not canon; appearance from <story point>`. List the clothes, place and other modern details under **Creative choices**, never in a profile. Don't use these images as references for the book's clothes, places or technology.
- **No real people or brands.** Don't base the character on a real person, such as an actor who played them, and don't add real brands or logos.

### The `skimpy` keyword

This is off by default. Use it only when the user puts the word `skimpy` in their request. It applies to every image in that request, but never carries over to another request, and earlier images or style preferences don't turn it on. It gives a woman a more revealing outfit, like a confident fantasy heroine's: for example a low neckline, bare shoulders, a bare midriff or a high slit.

- **Women only.** Everyone else in the image is dressed as usual. If the image has no woman it can apply to, say so and prepare it without the keyword.
- **Adults only.** Use it only if the book, up to the checkpoint, makes it clear that she is an adult, well past 18, at the moment depicted. The book doesn't have to state her age; clear evidence is enough, for example:
  - a stated age or decade, such as "in her thirties";
  - a timeline that puts her past 18, such as events she lived through as an adult years earlier;
  - children who are grown or nearly grown;
  - years of adult life behind her, such as a long career, a veteran's rank, a long reign, or a past marriage or widowhood;
  - adult-world roles that together leave no real doubt, such as a seasoned officer, a master of her trade, or a mother running a household.

  A single marker that a teenager could also have isn't enough on its own: being married, having a job or title, being called a woman, or counting as an adult in her culture. Don't use it if the book describes her as a girl, a teenager, a student or apprentice, young-looking or childlike, whatever her stated age, or if the evidence still leaves a real chance that she's under 18. Don't make her older to get around this, and don't judge her age from a picture. If it can't be used, say so without spoilers and offer the usual version. Otherwise, record the evidence under **Source-backed details**, say in the prompt that she is an adult woman, and give her a mature face and adult proportions.
- **Revealing, not explicit.** No nudity, see-through clothing, sexual acts or sexual poses, and no close-ups of her body. Give her a natural, confident pose, and make her face and character the focus. Don't use it for scenes of captivity, abuse, injury or grief.
- **No real people.** Don't base her on a real person, and don't use a photo of one as a reference picture.
- **Her world, her features.** Before designing the outfit, search the book, up to the checkpoint, for her other clothes and what people around her wear. Start from those, and make them more revealing instead of inventing an unrelated costume. Say which parts come from the book and which are invented. With `modern`, start from present-day clothes that suit her instead; every other rule here still applies. Use materials and designs that suit the book's setting; leather, fur and armor don't suit every world. Keep her canon physical features. The outfit may differ from the book's. List it, the keyword, and any difference from the book under **Creative choices**, never in her profile, and put `skimpy` in **Keywords**.
- **Refusals.** If an image generator refuses the prompt, tell the user. Don't reword it to get around the generator's rules.

## 2. Prompt sidecar

Save the prompt in a Markdown sidecar next to the expected final image, whoever will make it. Create it from the library root:

```shell
book-library sidecar new <entity folder> <name> --title "<short description>" --depicts "<story point>"
```

`<name>` is a descriptive name without a version, such as `valka-full-body`; the command adds the next version, fills in the header and prints the path. Add `--prompt-model "<model>"` only if you know it for certain (see below), `--keyword <keyword>` once for each keyword the image is made with (`modern`, `skimpy`), and `--codex` if you'll make the image with Codex (section 3), not for the manual page. Fill in the sections, then run `book-library sidecar check <sidecar>` and correct what it reports. `--help` explains both. If `book-library` doesn't know `sidecar`, or `sidecar make` (section 3), ask the user to update it, as `../book-companion/library.md` says.

The image and sidecar share the same versioned base name:

```text
_incoming/images/valka-full-body-v01.<ext>               # saved by the manual page or by you: named after the sidecar
characters/valka-onderra/pics/valka-full-body-v01.<ext>  # prepared library base name; stored by sidecar import (section 4)
characters/valka-onderra/pics/valka-full-body-v01.prompt.md
```

A sidecar looks like this:

```markdown
# Image prompt: <short description>

- Entity:
- Depicts: <the story point shown, e.g. volume 1 chapter 46; "current reading progress" if not earlier>
- Keywords: <none, or the keywords the image is made with, separated by commas, e.g. modern, skimpy>
- Reading progress at preparation: <copied from reading-progress.md, e.g. volume 1, chapter 72 (status: reading, updated 2026-11-07)>
- Prepared: <YYYY-MM-DD>
- Prompt model: <the model that prepared the prompt, or unknown>
- Image model: not supplied yet
- Cost: not supplied

## Source-backed details
- Detail the prompt uses — [Book title, chapter N]

## Inferences
- Inference and its supporting passage.

## Creative choices
- Details introduced to complete the image, not explicitly established by the book.

## Prompt
> Paste-ready image prompt goes here.

## Reference pictures
- None.

## Notes
- Any uncertainty, omitted detail, or continuity consideration.
```

List under **Source-backed details** only the details the prompt uses. Other findings belong in the entity's profile (see "Entity profile" in section 1), and a notable omission in **Notes**.

**Reference pictures** lists the pictures sent with the prompt (step 11 of section 1), in the order they are attached, as ``1. `<path from the library root>`: what it's for; the story point it shows``, or `- None.`, with the reason if it helps. Exactly these pictures are sent. They must be in the library, so if the user wants to attach a picture from elsewhere, ask where to save it first (such as the entity's `pics/refs/`).

**Keywords** lists the keywords the image is made with (`modern`, `skimpy`; see section 1), or says `none`. Write it even when the title, filename or **Creative choices** already say so: tools read this field, not the notes, to tell these images apart, for example to leave them out of something shared. If the user later says an image was made with a keyword it doesn't list, or without one it lists, correct it.

**Reading progress at preparation** is the boundary the sidecar and prompt were researched within. It stays as recorded even if the user reads further before the image is made or imported.

Write **Prompt model** only when you know for certain which model you are, with your reasoning effort if you know it; otherwise `unknown`. **Image model** and **Cost** describe the generated image, and you cannot see either. `--codex` fills them in for Codex. Otherwise, write them in as the user or the tool gives them, at import or in a later conversation (a cost may be dollars, credits, or none for an image included in a subscription). Never guess the image model from the image or from what its generator usually uses.

The tools never change a sidecar after creating it: whether its image is made or imported shows in where the image is. Keep it up to date yourself with what only you learn, as described here and in section 4.

When the user makes the image, assume they used the prepared prompt unchanged, unless the page reports a changed prompt or they tell you about one. Then replace the prompt with the final one, or describe what they changed in **Notes**. If they changed it but cannot give the final wording, keep the prepared prompt and say in **Notes** that the final prompt is unknown. Ask only when it is genuinely unclear, not as a routine confirmation.

## 3. Making the image with the manual page or a tool

First load the `image-making:generate-image` skill and follow it. It covers which tool to use, how many images to make, what they may cost, and what to do if a tool fails. If that skill isn't available, the image-making plugin isn't installed, and book-companion needs it: tell the user to install it with `/plugin install image-making@cheshire0xff`, and leave the sidecar ready.

1. Save the sidecar first. Once an image has been made from a sidecar, leave its prompt as it is, and put a changed prompt in a new version of the sidecar. To try the same prompt again, use the same sidecar, until one of its images is imported; after that, make a new version of the sidecar with the same prompt.
2. Make the image from the sidecar's prompt, word for word, with its reference pictures in order. For the manual page and Codex, use `book-library sidecar make`, below. With another tool, check the sidecar first, and save the image unchanged in `_incoming/images/`, named after the sidecar with its own file extension (`-take2`, `-take3` and so on if that name is taken; never overwrite a file). Then write in **Image model** and **Cost** what the tool or the user reports, or `not reported (<tool>)`. If Codex isn't installed or isn't signed in with ChatGPT, tell the user, and offer the manual page instead.
3. Look at the image and compare it with the prompt and any reference pictures, especially the canon details, left and right, hands, and any unwanted text. Give the user its path, say honestly what matches and what doesn't, and say where the sidecar is (and the profile, if you created or added to one).
4. Import it (section 4) once the user says they want it, or straight away if they already asked you to. Choosing it on the manual page counts as wanting it. If they reject it, save it as a rejected image (section 5). Pointing out a flaw or asking for another version doesn't mean they reject it, so leave it where it is, and ask if it's unclear. For several images at once, see below.

### With the manual page

Run this from the library root, in the background, because it waits until the user finishes on the page, for up to two hours:

```shell
book-library sidecar make --tool manual <path to the .prompt.md sidecar>
```

It makes nothing if `book-library sidecar check` reports a problem, if the sidecar says that Codex makes the image (create it without `--codex`; if it already says so, such as when Codex couldn't run, change **Image model** and **Cost** to what the check's message says first), or if the sidecar already has an imported image (then make a new version of the sidecar). Otherwise it opens the page in the user's browser and prints its address. Tell the user the page is open, and give them the address in case no tab appeared. Then wait for the command to finish; don't check on it in the meantime.

When it saves the image, it prints `Saved:` with the image's path, and `From:` with where the image came from. It adds `Image model:`, `Cost:` and `Changed prompt:` only for what the user filled in on the page. Write the image model and cost into the sidecar, or `not supplied` for one the user left empty. If they changed the prompt, record it as section 2 says. If the image came from a file, add `- Original image filename: <name>` to **Notes**. If the user cancelled, or the time ran out, nothing was saved: ask what they'd like to do.

### With Codex

Run this from the library root, and allow up to 10 minutes:

```shell
book-library sidecar make <path to the .prompt.md sidecar>
```

It makes nothing if `book-library sidecar check` reports a problem, if the sidecar doesn't say that Codex makes the image (create it with `--codex`), or if the sidecar already has an imported image (then make a new version of the sidecar). It sends the prompt and reference pictures (up to 5) to Codex, as `image-tools codex` does, which runs Codex once. It saves the image in `_incoming/images/`, named after the sidecar.

### Several images at once

A number of images in the request, as in `5 Valka skimpy`, means generating that many different images of that subject. A number that's part of something else, such as `chapter 46` or `v02`, doesn't count.

This works only if you can generate the images yourself; the manual page makes one image at a time, so it doesn't count. Check that first, as `image-making:generate-image` says, before you research anything or write any files. If you can't, say so and offer a single image through the manual page. Don't prepare several for the user to make.

Follow "Several images at once" in the `image-making:generate-image` skill, and:

1. **Plan.** Research the subject once, and read all its existing sidecars. Keep its canon details, the style and everything else the user asked for in every image. Vary what the book and the user leave open. Every image must differ from each of the others in at least three of these: story moment or setting, outfit, pose, expression, framing, lighting and colors. Don't repeat the subject's existing images either. Keep hands simple, even when you vary the pose. Check the spoiler rules for each image's own story point. For a character's face, follow what the user asks for. Otherwise, it depends on whether they have chosen one. A face is chosen if they said which one to use, if it's the one in the character's favorite image, or if `pics/` has at least one image showing the face and all such images were made with the same facial choices. Images that haven't been imported don't count unless the user chose one, and no face is chosen if they say they're still looking for the right one.
   - **No face chosen:** give each image clearly different facial choices, following "Facial variety" in section 1, so the user can pick a face. This is on top of the three differences above. Keep canon features the same in every image. If `pics/` already shows different faces, ask first whether to use one of them or try new ones.
   - **Face chosen:** use the same facial choices in every prompt, taken from the chosen image's sidecar. Attach that image as a reference only if the user agrees, following step 11 of section 1.
   - **Either way:** never use an image from this set as a reference for another image in it.
2. **Keywords.** Any keywords in the request apply to all of its images. Check every rule for each image, and record the evidence in each sidecar. For example, every moment used for `skimpy` must be allowed. If a keyword can't be used for the whole set, ask before generating anything.
3. **Sidecars.** Give each image its own complete sidecar and prompt. Create each one just before generating its image, so stopping early doesn't leave unused ones behind, with `sidecar new --codex` and `--set <N>/<M>`, such as `--set 2/5`, which records the image's number in **Notes**.
4. **Choosing.** List the images in the same order in the overview. When you ask which ones stay, say that you'll import those and move the others to `_rejected/` with their sidecars, and that they can add why, such as "keep 2 and 4, 1 has a weird hand". Reasons are optional, so don't ask for missing ones. Once the user has clearly chosen:
   - Import the ones that stay (section 4), and check them. Don't renumber them.
   - Then save each of the others as a rejected image (section 5). This replaces deleting them in `generate-image`. Include only images made for this request, and leave the profile as it is.
   - If the set stopped early and the user doesn't want to continue, delete the sidecar of any image in this set that wasn't made. Keep it if an image may have been made but couldn't be found, and tell the user.
   - If the user wants to decide later, leave everything where it is.

## 4. Importing a generated image

1. Look for new images in `_incoming/images/` only. Do not search the user's general Downloads folder or other unrelated directories.
2. An image named after a sidecar (its base name, or that with `-take2` and so on) belongs to that sidecar. If the sidecar has several takes waiting, or the image is one of several made at once, import only what the user chose. For an image with its own name, such as one saved there without the page: if it's the only image in `_incoming/images/` whose descriptive filename reasonably matches a pending prompt/entity, and it matches exactly one (for example, by naming the character, subject, or visible traits), treat it as the intended image without asking for confirmation. If the filename is generic, no prompt is a reasonable match, or multiple prompts could match, ask the user. Do not use appearance alone to resolve an ambiguous association.
3. If there is no prompt sidecar, create one with `sidecar new`, and fill it only from information actually available. Write `unknown` for what isn't known, including the reading progress and **Prepared** unless the user tells you, and `- Unknown.` under **Reference pictures**. Don't fabricate the exact prompt; without one, write `> Unknown.`
4. If the user changed the prompt, record the final prompt they give you, or what they changed, as section 2 says.
5. Import it from the library root with `book-library sidecar import <sidecar>`. Add the image's path after the sidecar if it has its own name, or to choose one of several takes. It stores the image in `pics/` under the sidecar's name, as the library's settings say (`library.toml`, if it has one): an exact copy, or a copy in the format the settings choose, with the original kept in `_originals/`, which it reports as `Original:`. It checks what it stored, and only then removes the staged image; it doesn't change the sidecar. For an image with its own name, add `- Original image filename: <name>` to the sidecar's **Notes**, and write in **Image model** and **Cost** if the user mentions them. If it says the sidecar already has an imported image, ask the user whether to give this one a new version of the sidecar. If it fails otherwise, don't move or rename the files by hand; tell the user what it said.
6. If the entity still has no `description.md` and the sidecar lists source-backed details, create the profile from the sidecar's source-backed details and inferences, following "Entity profile" in section 1. Without such details, leave it missing; never write a profile from the image.
7. If the user asks for a new version, preserve earlier versions.
8. Do not silently edit, crop, re-encode, or otherwise modify the image yourself. Perform image transformations only when requested. Storing it in the format the library's settings choose is `sidecar import`'s job, not yours.

Run `book-library check` and confirm it reports no problem for the image or its entity (see "Library check" in `../book-companion/library.md`). Report where the image and sidecar now live, any profile you created, and anything left unresolved (for example, a changed prompt whose final wording is unknown).

## 5. Rejected images

Rejected images and their prompts are kept in `_rejected/`, because they help improve the prompts and skills. Save one only once the user has clearly rejected it. If they ask you to delete it instead, follow the rules in step 6 of "Several images at once" in the `image-making:generate-image` skill, and delete its sidecar only if no other image needs it.

Run this from the library root, once for each image:

```shell
book-library sidecar reject <sidecar>
```

- It finds the image as `sidecar import` does (section 4, step 5): give the image's path after the sidecar if it has its own name, or to choose one of several takes.
- Add `--reason "<reason>"` only if the user gave one, and keep to what they said. Never guess it. Put flaws you noticed yourself in `--note "<note>"`.
- An image named after a sidecar can only be rejected with that sidecar. For an image with its own name, first find which sidecar it belongs to, as in section 4. If the image has no sidecar, leave it where it is and tell the user.
- It saves the image and sidecar together, storing the image as `sidecar import` does (with any original in `_originals/_rejected/`), and adds the date, reason, note and skill version to the saved sidecar. It gives each image its own folder, such as `_rejected/<path of the entity in books/>/valka-portrait-v05-3fa9c1d2/`. The code at the end comes from the image, so names don't clash. Then it removes the image from `_incoming/images/` and the sidecar from `pics/`.
- The sidecar also stays in `pics/` if it has an imported image or other takes waiting in `_incoming/images/`. Add `--keep-sidecar` if the user wants to use the same prompt again, or if another image with its own name still belongs to it.
- Imported images stay in the library, and it refuses them. Never touch Codex's originals.
- If it fails, don't move or delete the files by hand. If it says the image was already saved, or that the old files couldn't be removed, compare them with the saved copies. The saved sidecar has a **Rejection** section added at the end. Tell the user what you found, and ask before removing anything.

`_rejected/` and `_originals/` have their own `.gitignore`, so their images don't make a Git repository bigger. That also means Git doesn't back them up.

### Learning from them

Look in `_rejected/` only when the user asks, such as to improve the prompts or this skill. Don't use it for continuity, variety or facts about the book.

- Follow the spoiler rules. Before reading a saved prompt's other sections or opening its image, compare its **Depicts** and **Reading progress at preparation** with the current reading progress. If either is later or unknown, for example during a reread, ask the user first.
- Compare each image with its prompt, and keep the user's reasons apart from the agent's notes. Look for the same problem in several images. One rejected image doesn't prove that its prompt is bad, and a missing reason says nothing about why it was rejected.
- The skill version is from when the image was rejected, so the prompt may have been written with an older one. Check its **Prepared** date too.
- Suggest changes, and make them only if the user agrees. Skills may be shared, so don't put anything from the user's books or library in them.
