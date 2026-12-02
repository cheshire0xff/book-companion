---
name: book-images
description: "Use when preparing a spoiler-safe image-generation prompt for a character, location, faction, object or scene in the user's book library, when generating (drawing, making) that image with Codex (optional) or another tool the user chooses, when importing a generated image from _incoming/images/ into the library, when choosing which of several generated images stay or which image is the favorite, when rejecting an image or learning from rejected ones to improve prompts, or when recording which model made an image and what it cost. Do not use for developing or modifying the Book Companion application or its scripts."
argument-hint: "<entity and image type, 'generate' to have the agent make it, a number to generate that many different images (as in '5 Valka'), or 'import'; add 'modern' for fan art in present-day clothes, or 'skimpy' for a revealing outfit (adult women only)>"
---

# Book Images

Paths that start with `../` are relative to this skill's own folder (the one holding this `SKILL.md`). All other paths are relative to the library root, the folder you run commands from.

Before starting, read both shared rule files:

- `../book-companion/library.md`: library layout, file safety, core principles.
- `../book-companion/spoiler-rules.md`: reading checkpoint and retrieval discipline. Every prompt must follow them.

## How images are made

Every image starts with a prompt saved in a sidecar (sections 1 and 2) and is imported from `_incoming/images/` (section 4). The workflow doesn't depend on any one image generator. In between, the image is made in one of two ways:

- **By the user, in any image generator.** This is the default, and always works. They paste the prompt into the generator they use (ChatGPT Images, unless they say otherwise), download the image into `_incoming/images/`, and ask you to import it. You cannot access their account, gallery or browser downloads.
- **By you, with a tool you can run**, only when the user asks you to generate, draw or make the image, or asks for a number of images (section 3). This is optional. Use the tool the user chooses. If they don't choose one, use Codex if they have it; otherwise give them the prompt.

If it isn't clear whether they want the image or only the prompt, prepare the prompt and ask whether they'd like you to generate it.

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
11. If the image should start from existing pictures, such as to keep a character's face or redraw a picture in another style, use only pictures the user chose or agreed to. The image generator receives them with the prompt, so none may show anything from after the checkpoint or the moment this image depicts. Say in the prompt what each one is for, in the order they are attached, and list them in that order under **Reference pictures** in the sidecar (section 2). Codex can use up to 5.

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
- **Not canon.** Include `modern` in the filename. Under **Depicts**, write `modern fan art, not canon; appearance from <story point>`. List the clothes, place and other modern details under **Creative choices**, never in a profile. Don't use these images as references for the book's clothes, places or technology.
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
- **Her world, her features.** Before designing the outfit, search the book, up to the checkpoint, for her other clothes and what people around her wear. Start from those, and make them more revealing instead of inventing an unrelated costume. Say which parts come from the book and which are invented. With `modern`, start from present-day clothes that suit her instead; every other rule here still applies. Use materials and designs that suit the book's setting; leather, fur and armor don't suit every world. Keep her canon physical features. The outfit may differ from the book's. List it, the keyword, and any difference from the book under **Creative choices**, never in her profile.
- **Refusals.** If an image generator refuses the prompt, tell the user. Don't reword it to get around the generator's rules.

## 2. Prompt sidecar

Save the prompt in a Markdown sidecar next to the expected final image, whichever way the image will be made. Create it from the library root with:

```shell
book-library sidecar new <entity folder> <name> --title "<short description>" --depicts "<story point>" --prompt-model "<model>"
```

- `<name>` is the image's descriptive name without a version, such as `valka-full-body`. The command adds the next version not used in `pics/` or `_incoming/images/`, and prints the new sidecar's path. It never overwrites a file.
- It fills in **Entity** (from the title of the entity's `description.md`, or else the folder's name), **Reading progress at preparation**, **Prepared**, and the fields about an image that isn't made yet. Leave out `--prompt-model` unless you know it for certain (see below).
- Fill in its empty sections, then run `book-library sidecar check <sidecar>` and correct whatever it reports. It checks the form, not whether what the sidecar says is right.
- If `book-library` doesn't know `sidecar`, tell the user to update it (step 2 of "Install" in the README), and write the sidecar by hand from the template below.

The image and sidecar keep the same descriptive, versioned base name:

```text
_incoming/images/<original-filename>                     # made by the user: keep the downloaded filename and extension
_incoming/images/valka-full-body-v01.<ext>               # made by you: named after the sidecar
characters/valka-onderra/pics/valka-full-body-v01.<ext>  # prepared library base name, same extension
characters/valka-onderra/pics/valka-full-body-v01.prompt.md
```

The sidecar should contain:

```markdown
# Image prompt: <short description>

- Entity:
- Depicts: <the story point shown, e.g. volume 1 chapter 46; "current reading progress" if not earlier>
- Reading progress at preparation: <copied from reading-progress.md, e.g. volume 1, chapter 72 (status: reading, updated 2026-11-07)>
- Prepared: <YYYY-MM-DD>
- Prompt model: <the model that prepared the prompt, or unknown>
- Status: prompt prepared; image not yet generated
- Original image filename: not supplied yet
- Imported: not yet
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

Every field and section must be there and not empty: write `unknown` in a field, or `- None.` in a section, when there is nothing for it. Quote every line of the prompt with `>`.

List under **Source-backed details** only the details the prompt uses. Other findings belong in the entity's profile (see "Entity profile" in section 1), and a notable omission in **Notes**.

**Reference pictures** lists the pictures sent with the prompt (step 11 of section 1), numbered in the order they are attached. Give each one's path from the library root in backticks, then what it's for and the story point it shows:

```markdown
## Reference pictures
1. `books/<author>/<series>/characters/<name>/pics/<name>-portrait-v02.png`: her face and hair; it shows volume 1, chapter 46
```

Without any, write `- None.`, with the reason if it helps, such as `- None: the user wanted a new face.` The image is made with exactly the pictures listed here, so a picture that isn't listed isn't sent. Each one must be in the library; if the user wants to attach a picture from elsewhere, ask them where in the library to save it first (such as the entity's `pics/refs/`). If you move or rename a picture, `book-library check` reports every sidecar that still lists its old path.

`sidecar new` records the reading progress for you. When writing a sidecar by hand, copy it exactly as the front matter gives it: `volume` (in a series), then `chapter` (with `part` when set) or `section`, plus `status` and `updated`. This is the boundary every detail in the sidecar and prompt was researched within. It stays as recorded even if the user reads further before generating or importing the image, because the image shows only what was known when the prompt was prepared.

Write **Prompt model** only when you know for certain which model you are, with your reasoning effort if you know it; otherwise `unknown`. **Image model** and **Cost** describe the generated image, and you cannot see either: record them as the user gives them, at import or in a later conversation (a cost may be dollars, credits, or none for an image included in a subscription). Never guess the image model from the image or from what its generator usually uses. For an image you generated, section 3 says what to record.

When the user makes the image, assume they paste the prepared prompt unchanged. If they report the image without mentioning any change ("done"), record the prompt as used as prepared. If they say they changed it, record the final prompt they give you or describe what they changed. If they changed it but cannot give the final wording, keep the prepared prompt and mark the final prompt as unknown. Ask only when it is genuinely unclear, not as a routine confirmation.

When handing over a prompt for the user to paste, present it paste-ready, say where the sidecar was saved (and the profile, if you created or added to one), and state:

- which pictures to attach, if any: those under **Reference pictures**, in that order;
- that the user should download the image into `_incoming/images/` and leave its filename unchanged (give the full path if the filename is already known);
- that they should then ask you to import it;
- that if they change the prompt before generating, they should tell you what they changed.

Do not imply that the image generator sends the image directly into the workspace, and be explicit that the image has not been generated yet.

## 3. Generating images yourself (optional)

First read `../generate-image/SKILL.md` and follow it. It covers which tool to use, how many images to make, what they may cost, and what to do if a tool fails. If that file is missing, you can't generate images: tell the user. For a single image, give them the prompt to paste instead (section 2).

1. Save the sidecar first. Once an image has been made from a sidecar, leave its prompt as it is, and put a changed prompt in a new version of the sidecar. To try the same prompt again, use the same sidecar.
2. Generate the image from the sidecar's prompt, word for word, with the pictures under **Reference pictures**, in that order. With Codex, use the script below. With another tool, run `book-library sidecar check` on the sidecar first, and save the image unchanged in `_incoming/images/`, named after the sidecar with its own file extension. If that name is taken, add `-take2`, `-take3` and so on. Never overwrite a file. If Codex isn't installed or isn't signed in with ChatGPT, tell the user. For a single image, give them the prompt to paste instead (section 2).
3. Update the sidecar:
   - **Status**: `image generated with <tool>; not yet imported`
   - **Original image filename**: the name of the file in `_incoming/images/`. If there are several takes, list them all.
   - **Image model** and **Cost**: what the tool reports for this image, or what the user tells you. Otherwise, `not reported (<tool>)`. For Codex, write `not reported (Codex's built-in image tool)` and `Codex limits or credits of the user's ChatGPT plan; amount not reported`.
   - **Notes**, for Codex: where it keeps the original, as `Codex original: generated_images/<session>/<file>`. That folder is in `~/.codex/` or `$CODEX_HOME/`.
4. Look at the image and compare it with the prompt and any reference pictures, especially the canon details, left and right, hands, and any unwanted text. Give the user its path, say honestly what matches and what doesn't, and say where the sidecar is (and the profile, if you created or added to one).
5. Import it (section 4) once the user says they want it, or straight away if they already asked you to. If they reject it, save it as a rejected image (section 5). Pointing out a flaw or asking for another version doesn't mean they reject it, so leave it where it is, and ask if it's unclear. For several images at once, see below.

### With Codex

Run this from the library root, and allow up to 10 minutes:

```shell
uv run --script <this skill's folder>/generate_book_image.py <path to the .prompt.md sidecar>
```

- It runs `book-library sidecar check` on the sidecar first, and makes nothing if that reports a problem. Correct the sidecar and run it again.
- It sends the pictures under **Reference pictures**, in that order (up to 5); there's no other way to add one.
- It passes the sidecar's exact prompt and these pictures to the `generate-image` script, which runs Codex once. It saves an exact copy of Codex's image in `_incoming/images/`, named after the sidecar, and prints the paths of the copy and of Codex's original. More images from the same prompt get `-take2`, `-take3` and so on.

### Several images at once

A number of images in the request, as in `5 Valka skimpy`, means generating that many different images of that subject. A number that's part of something else, such as `chapter 46` or `v02`, doesn't count.

This works only if you can generate the images yourself. Check that first, as `generate-image` says, before you research anything or write any files. If you can't, say so and offer one prompt for a single image. Don't prepare several for the user to make and import by hand.

Follow "Several images at once" in `../generate-image/SKILL.md`, and:

1. **Plan.** Research the subject once, and read all its existing sidecars. Keep its canon details, the style and everything else the user asked for in every image. Vary what the book and the user leave open. Every image must differ from each of the others in at least three of these: story moment or setting, outfit, pose, expression, framing, lighting and colors. Don't repeat the subject's existing images either. Keep hands simple, even when you vary the pose. Check the spoiler rules for each image's own story point. For a character's face, follow what the user asks for. Otherwise, it depends on whether they have chosen one. A face is chosen if they said which one to use, if it's the one in the character's favorite image, or if `pics/` has at least one image showing the face and all such images were made with the same facial choices. Images that haven't been imported don't count unless the user chose one, and no face is chosen if they say they're still looking for the right one.
   - **No face chosen:** give each image clearly different facial choices, following "Facial variety" in section 1, so the user can pick a face. This is on top of the three differences above. Keep canon features the same in every image. If `pics/` already shows different faces, ask first whether to use one of them or try new ones.
   - **Face chosen:** use the same facial choices in every prompt, taken from the chosen image's sidecar. Attach that image as a reference only if the user agrees, following step 11 of section 1.
   - **Either way:** never use an image from this set as a reference for another image in it.
2. **Keywords.** Any keywords in the request apply to all of its images. Check every rule for each image, and record the evidence in each sidecar. For example, every moment used for `skimpy` must be allowed. If a keyword can't be used for the whole set, ask before generating anything.
3. **Sidecars.** Give each image its own complete sidecar and prompt. Create each one just before generating its image, so stopping early doesn't leave unused ones behind, with `book-library sidecar new` and `--set <N>/<M>`, such as `--set 2/5` for the second of five. That gives the images the next versions in order, and adds `Image 2 of 5, made together on <YYYY-MM-DD>` to **Notes**, so the numbers still work in a later conversation.
4. **Choosing.** List the images in the same order in the overview. When you ask which ones stay, say that you'll import those and move the others to `_rejected/` with their sidecars, and that they can add why, such as "keep 2 and 4, 1 has a weird hand". Reasons are optional, so don't ask for missing ones. Once the user has clearly chosen:
   - Import the ones that stay (section 4), and check them. Don't renumber them.
   - Then save each of the others as a rejected image (section 5). This replaces deleting them in `generate-image`. Include only images made for this request, and leave the profile as it is.
   - If the set stopped early and the user doesn't want to continue, delete the sidecar of any image in this set that wasn't made. Keep it if an image may have been made but couldn't be found, and tell the user.
   - If the user wants to decide later, leave everything where it is.

## 4. Importing a generated image

1. Look for new images in `_incoming/images/` only. Do not search the user's general Downloads folder or other unrelated directories.
2. If a sidecar already lists the file as its **Original image filename**, it belongs to that sidecar. If that sidecar lists several takes, or the image is one of several made at once, import only what the user chose. Otherwise, match exact base filenames to prompt sidecars first. If there is no exact match, and there is exactly one image in `_incoming/images/` whose descriptive filename reasonably matches exactly one pending prompt/entity (for example, by naming the character, subject, or visible traits), treat it as the intended image without asking for confirmation. If the filename is generic, no prompt is a reasonable match, or multiple prompts could match, ask the user. Do not use appearance alone to resolve an ambiguous association.
3. Move it into the appropriate entity's `pics/` directory, copying and verifying the destination before removing the staged file so the staging directory does not accumulate already-imported images. Never delete the only copy before verifying the destination.
4. Use the prepared descriptive, versioned base filename for the library copy, retaining the source image's file extension. Never overwrite an existing image. If the intended destination already exists, choose a new version suffix and update the prompt sidecar accordingly.
5. Keep the corresponding prompt sidecar beside the image. Update its status to `image imported; prompt used as prepared` (or `image imported; prompt changed by user`, following the rules in section 2), and record the original staged filename in its `Original image filename` field (only the imported one; mention any other takes in **Notes**) and today's date in `Imported`. Leave `Reading progress at preparation` as it is. If the user mentions the image model or cost, record them too (see section 2).
6. If there is no prompt sidecar, create one from the template in section 2, only from information actually available. Mark unknowns as unknown (including `Reading progress at preparation`, unless the user tells you, and `- Unknown.` under **Reference pictures**); do not fabricate the exact prompt.
7. If the entity still has no `description.md` and the sidecar lists source-backed details, create the profile from the sidecar's source-backed details and inferences, following "Entity profile" in section 1. Without such details, leave it missing; never write a profile from the image.
8. If the user asks for a new version, preserve earlier versions.
9. Do not silently edit, crop, re-encode, or otherwise modify the image. Perform image transformations only when requested.

Run `book-library check` and confirm it reports no problem for the image or its entity (see "Library check" in `../book-companion/library.md`). Report where the image and sidecar now live, any profile you created, and anything left unresolved (for example, a changed prompt whose final wording is unknown).

## 5. Rejected images

Rejected images and their prompts are kept in `_rejected/`, because they help improve the prompts and skills. Save one only once the user has clearly rejected it. If they ask you to delete it instead, follow the rules in step 6 of "Several images at once" in `../generate-image/SKILL.md`, and delete its sidecar only if no other image needs it.

Run this from the library root, once for each image:

```shell
uv run --script <this skill's folder>/reject_image.py <path to the .prompt.md sidecar> <image in _incoming/images/>
```

- Add `--reason "<reason>"` only if the user gave one, and keep to what they said. Never guess it. Put flaws you noticed yourself in `--note "<note>"`.
- The image must be named after its sidecar or listed in the sidecar's **Original image filename**. Add the filename there first if it's missing, but only once you know which sidecar it belongs to, as in section 4. If the image has no sidecar, leave it where it is and tell the user.
- The script saves the image and sidecar together, and adds the date, reason, note and skill version to the saved sidecar. It gives each image its own folder, such as `_rejected/<path of the entity in books/>/valka-portrait-v05-3fa9c1d2/`. The code at the end comes from the image, so names don't clash. Then it removes the image from `_incoming/images/` and the sidecar from `pics/`.
- The sidecar also stays in `pics/` if it has an imported image or other images in `_incoming/images/`. Add `--keep-sidecar` if the user wants to use the same prompt again. If the sidecar stays, remove the rejected image from its **Original image filename** and say in its **Notes** that the image was rejected. If no images are left, change its **Status** and the fields about the image back to how they were before it was made.
- Imported images stay in the library, and the script refuses them. Never touch Codex's originals.
- If the script fails, don't move or delete the files by hand. If it says the image was already saved, or that the old files couldn't be removed, compare them with the saved copies. The saved sidecar has a **Rejection** section added at the end. Tell the user what you found, and ask before removing anything.

`_rejected/` has its own `.gitignore`, so its images don't make a Git repository bigger. That also means Git doesn't back them up.

### Learning from them

Look in `_rejected/` only when the user asks, such as to improve the prompts or this skill. Don't use it for continuity, variety or facts about the book.

- Follow the spoiler rules. Before reading a saved prompt's other sections or opening its image, compare its **Depicts** and **Reading progress at preparation** with the current reading progress. If either is later or unknown, for example during a reread, ask the user first.
- Compare each image with its prompt, and keep the user's reasons apart from the agent's notes. Look for the same problem in several images. One rejected image doesn't prove that its prompt is bad, and a missing reason says nothing about why it was rejected.
- The skill version is from when the image was rejected, so the prompt may have been written with an older one. Check its **Prepared** date too.
- Suggest changes, and make them only if the user agrees. Skills may be shared, so don't put anything from the user's books or library in them.
