---
name: book-images
description: "Use when preparing a spoiler-safe image-generation prompt for a character, location, faction, object or scene in the user's book library, when generating (drawing, making) that image with Codex (optional) or another tool the user chooses, when importing a generated image from _incoming/images/ into the library, or when recording which model made an image and what it cost. Do not use for developing or modifying the Book Companion application or its scripts."
argument-hint: "<entity and image type, 'generate' to have the agent make it, or 'import'; add 'modern' for fan art in present-day clothes, or 'skimpy' for a revealing outfit (adult women only)>"
---

# Book Images

Paths that start with `../` are relative to this skill's own folder (the one holding this `SKILL.md`). All other paths are relative to the library root, the folder you run commands from.

Before starting, read both shared rule files:

- `../book-companion/library.md`: library layout, file safety, core principles.
- `../book-companion/spoiler-rules.md`: reading checkpoint and retrieval discipline. Every prompt must follow them.

## How images are made

Every image starts with a prompt saved in a sidecar (sections 1 and 2) and is imported from `_incoming/images/` (section 4). The workflow doesn't depend on any one image generator. In between, the image is made in one of two ways:

- **By the user, in any image generator.** This is the default, and always works. They paste the prompt into the generator they use (ChatGPT Images, unless they say otherwise), download the image into `_incoming/images/`, and ask you to import it. You cannot access their account, gallery or browser downloads.
- **By you, with a tool you can run**, only when the user asks you to generate, draw or make the image (section 3). This is optional. Use the tool the user chooses. If they don't choose one, use Codex if they have it; otherwise give them the prompt.

If it isn't clear whether they want the image or only the prompt, prepare the prompt and ask whether they'd like you to generate it.

Do not use an API key, a paid image API or another image service unless the user explicitly asks for it and confirms the cost arrangement, not even when another tool fails.

Do not automate an image generator's website or browser to submit prompts, extract generated images, or download results. Do not claim to have generated or saved an image when you have only written a prompt.

## 1. Preparing a prompt

1. Check the reading checkpoint: the front matter of the series' `reading-progress.md` (or the standalone book's). It bounds the research, and you record it in the sidecar.
2. Retrieve relevant passages only from safe chapters, with `book-search` as described in `spoiler-rules.md`. When the image shows an earlier moment, narrow the search to that story point (`--to "volume 1 chapter 46"`).
3. Check the entity's existing `description.md` and existing pictures/prompts for continuity. Compare each existing sidecar's recorded reading progress with this image's story point:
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
11. If the image should start from existing pictures, such as to keep a character's face or redraw a picture in another style, use only pictures the user chose or agreed to. The image generator receives them with the prompt, so none may show anything from after the checkpoint or the moment this image depicts. Say in the prompt what each one is for, in the order they are attached, and list their paths in that order under **Notes**.

### Entity profile

The research for a prompt is most of an entity profile, so keep it. When the subject is a character, location, faction or object:

- If it has no `description.md`, create one from the source-backed details and inferences you collected, in the format of section 2 ("Entity profiles") of `../book-companion/SKILL.md`. Use only what this research found. No extra research pass is needed; the profile can grow later.
- If it has one, add the source-backed details it lacks, with their chapter references. Do not remove or rewrite what is there.
- Never put creative choices in the profile, facial-variety choices included: they are interpretation for this image, not canon. Keep inferences under **Reasonable inferences**, and never describe the entity from an image.

### Facial variety

When the book leaves facial features unspecified, vary the creative facial choices between characters (for example face shape, jaw, nose, brow, eye shape, lips, skin texture, signs of age) so portraits do not converge on one generic face. Before choosing, read the **Creative choices** sections of the other character prompt sidecars in the same series (the rest of each sidecar is not needed here) and avoid repeating their facial choices. Never change canon details to create variety, and list each such choice under **Creative choices** in the sidecar.

### No global visual style

There is no mandatory art style for a book or series. A fictional universe may contain places with very different architecture, climates, cultures, materials, lighting, and moods.

- Do not create or enforce a series-wide visual-style guide by default, and do not make unrelated locations visually similar merely for consistency. The book's setting and the user's image-specific direction should guide each image.
- Maintain continuity for the same character, location, object, or recurring visual design when supported by the book and existing images. Treat consistency as **entity continuity**, not as one uniform artistic treatment.
- If the user explicitly requests a common visual style for a collection, follow that request for the specified images only.

### The `modern` keyword

This is off by default. Use it only when the user's request for that image uses `modern` to ask for fan art, or asks in other words for a character in present-day clothes. It never carries over to another image. "Modern" describing an art style, as in "modern anime", doesn't turn it on. It shows book characters of any gender as fan art, in present-day clothes and, unless the user wants another setting, a present-day place.

- **Still the same character.** Keep their canon looks at the story point the image is based on, such as their face, hair, build, apparent age, tattoos, scars and any non-human features. Choose clothes that suit their personality, age and interests, with nods to the book where they fit. Modern clothes don't turn on `skimpy`: without that keyword, choose everyday clothes that aren't revealing.
- **Still spoiler-safe.** The reading checkpoint and story point still apply, including to clothes, props, places, companions and nods to the book.
- **Not canon.** Include `modern` in the filename. Under **Depicts**, write `modern fan art, not canon; appearance from <story point>`. List the clothes, place and other modern details under **Creative choices**, never in a profile. Don't use these images as references for the book's clothes, places or technology.
- **No real people or brands.** Don't base the character on a real person, such as an actor who played them, and don't add real brands or logos.

### The `skimpy` keyword

This is off by default. Use it only when the user puts the word `skimpy` in their request for that image. It never carries over to another image, and earlier images or style preferences don't turn it on. It gives a woman a more revealing outfit, like a confident fantasy heroine's: for example a fitted bodice or corset, a low neckline, bare shoulders, a bare midriff or a high slit.

- **Women only.** Everyone else in the image is dressed as usual. If the image has no woman it can apply to, say so and prepare it without the keyword.
- **Adults only.** Use it only if the book, up to the checkpoint, clearly shows that she is at least 18 at the moment depicted. Being married, having a job or title, or counting as an adult in her culture is not enough. Don't use it if her age is unclear, or if the book describes her as a girl, a teenager or young-looking, whatever her stated age. Don't make her older to get around this, and don't judge her age from a picture. If it can't be used, say so without spoilers and offer the usual version. Otherwise, record the evidence under **Source-backed details**, say in the prompt that she is an adult woman, and give her a mature face and adult proportions.
- **Revealing, not explicit.** No nudity, see-through clothing, sexual acts or sexual poses, and no close-ups of her body. Give her a natural, confident pose, and make her face and character the focus. Don't use it for scenes of captivity, abuse, injury or grief.
- **No real people.** Don't base her on a real person, and don't use a photo of one as a reference picture.
- **Her world, her features.** Before designing the outfit, search the book, up to the checkpoint, for her other clothes and what people around her wear. Start from those, and make them more revealing instead of inventing an unrelated costume. Say which parts come from the book and which are invented. With `modern`, start from present-day clothes that suit her instead; every other rule here still applies. Use materials and designs that suit the book's setting; leather, fur and armor don't suit every world. Keep her canon physical features. The outfit may differ from the book's. List it, the keyword, and any difference from the book under **Creative choices**, never in her profile.
- **Refusals.** If an image generator refuses the prompt, tell the user. Don't reword it to get around the generator's rules.

## 2. Prompt sidecar

Save the prompt in a Markdown sidecar next to the expected final image, whichever way the image will be made. Choose a stable, descriptive, versioned filename for the final library image and sidecar:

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

## Notes
- Any uncertainty, omitted detail, or continuity consideration.
```

List under **Source-backed details** only the details the prompt uses. Other findings belong in the entity's profile (see "Entity profile" in section 1), and a notable omission in **Notes**.

Copy the reading progress exactly as the front matter gives it: `volume` (in a series), then `chapter` (with `part` when set) or `section`, plus `status` and `updated`. This is the boundary every detail in the sidecar and prompt was researched within. It stays as recorded even if the user reads further before generating or importing the image, because the image shows only what was known when the prompt was prepared.

Write **Prompt model** only when you know for certain which model you are, with your reasoning effort if you know it; otherwise `unknown`. **Image model** and **Cost** describe the generated image, and you cannot see either: record them as the user gives them, at import or in a later conversation (a cost may be dollars, credits, or none for an image included in a subscription). Never guess the image model from the image or from what its generator usually uses. For an image you generated, section 3 says what to record.

When the user makes the image, assume they paste the prepared prompt unchanged. If they report the image without mentioning any change ("done"), record the prompt as used as prepared. If they say they changed it, record the final prompt they give you or describe what they changed. If they changed it but cannot give the final wording, keep the prepared prompt and mark the final prompt as unknown. Ask only when it is genuinely unclear, not as a routine confirmation.

When handing over a prompt for the user to paste, present it paste-ready, say where the sidecar was saved (and the profile, if you created or added to one), and state:

- which pictures to attach, if any, and in what order;
- that the user should download the image into `_incoming/images/` and leave its filename unchanged (give the full path if the filename is already known);
- that they should then ask you to import it;
- that if they change the prompt before generating, they should tell you what they changed.

Do not imply that the image generator sends the image directly into the workspace, and be explicit that the image has not been generated yet.

## 3. Generating the image yourself (optional)

A request to generate an image covers one image, unless the user asks for more. Never make another or switch to another tool without asking, even when the first image has mistakes or the run fails.

1. Save the sidecar first. Once an image has been made from a sidecar, leave its prompt as it is, and put a changed prompt in a new version of the sidecar. To try the same prompt again, use the same sidecar.
2. Generate the image as described below for the tool, using the sidecar's prompt word for word. If it fails, report the error and stop. Say so if it may still have made an image or used the user's limits, credits or money.
3. Update the sidecar:
   - **Status**: `image generated with <tool>; not yet imported`
   - **Original image filename**: the name of the file in `_incoming/images/`. If there are several takes, list them all.
   - **Image model** and **Cost**: what the tool reports for this image, or what the user tells you. Otherwise, `not reported (<tool>)`. For Codex, see below.
4. Look at the image and compare it with the prompt, especially the canon details, left and right, hands, and any unwanted text. Give the user its path, say honestly what matches and what doesn't, and say where the sidecar is (and the profile, if you created or added to one).
5. Import it (section 4) once the user says they want it, or straight away if they already asked you to. Leave images they don't want where they are, unless they ask you to move or delete them.

### Codex

Codex has a built-in image tool that works with the user's ChatGPT login, without an API key. Each image uses their plan's Codex limits, and may use their credits once those run out. It is optional: if the script says that Codex isn't installed or isn't signed in with ChatGPT, nothing was generated or used. Don't install it or sign in. Tell the user, and give them the prompt to paste instead (section 2).

Run the script from the library root, and allow up to 10 minutes:

```shell
uv run --script <this skill's folder>/generate_image.py <path to the .prompt.md sidecar>
```

- Add `--reference <picture>` for each picture listed for this in **Notes**, in the same order.
- The script runs Codex once and tells it to use the sidecar's prompt word for word. It gives Codex only the prompt, its own instructions and copies of those pictures without their library names; Codex adds its usual context, such as the path of the temporary folder it runs in. The script removes API keys from Codex's environment.
- It saves an exact copy of Codex's image in `_incoming/images/`, named after the sidecar, and prints the paths of the copy and of the original, which Codex keeps. More images from the same prompt get `-take2`, `-take3` and so on.
- After a timeout, or an error about the number of images, Codex may still have made an image. Look only in the folder the error names, or for a timeout, for new files in `~/.codex/generated_images/` (or `$CODEX_HOME/generated_images/`). Other Codex sessions save there too, so don't assume a new image is this one.
- Record **Image model** as `not reported (Codex's built-in image tool)`, and **Cost** as `Codex limits or credits of the user's ChatGPT plan; amount not reported`.

### Another tool

Use another tool only if the user chooses it, and use it the way they tell you.

- Before its first image, tell the user what will be sent and where, and what it may cost, as far as you know. Go ahead only once they agree. Installing anything needs their permission, and credentials never go in the library.
- Send only the prompt and any pictures they agreed to. Save the image unchanged in `_incoming/images/`, named after the sidecar with its own file extension. If that name is taken, add `-take2`, `-take3` and so on. Never overwrite a file.

## 4. Importing a generated image

1. Look for new images in `_incoming/images/` only. Do not search the user's general Downloads folder or other unrelated directories.
2. If a sidecar already lists the file as its **Original image filename**, it belongs to that sidecar. If that sidecar lists several takes, import only the one the user chose. Otherwise, match exact base filenames to prompt sidecars first. If there is no exact match, and there is exactly one image in `_incoming/images/` whose descriptive filename reasonably matches exactly one pending prompt/entity (for example, by naming the character, subject, or visible traits), treat it as the intended image without asking for confirmation. If the filename is generic, no prompt is a reasonable match, or multiple prompts could match, ask the user. Do not use appearance alone to resolve an ambiguous association.
3. Move it into the appropriate entity's `pics/` directory, copying and verifying the destination before removing the staged file so the staging directory does not accumulate already-imported images. Never delete the only copy before verifying the destination.
4. Use the prepared descriptive, versioned base filename for the library copy, retaining the source image's file extension. Never overwrite an existing image. If the intended destination already exists, choose a new version suffix and update the prompt sidecar accordingly.
5. Keep the corresponding prompt sidecar beside the image. Update its status to `image imported; prompt used as prepared` (or `image imported; prompt changed by user`, following the rules in section 2), and record the original staged filename in its `Original image filename` field (only the imported one; mention any other takes in **Notes**) and today's date in `Imported`. Leave `Reading progress at preparation` as it is. If the user mentions the image model or cost, record them too (see section 2).
6. If there is no prompt sidecar, create one only from information actually available. Mark unknowns as unknown (including `Reading progress at preparation`, unless the user tells you); do not fabricate the exact prompt.
7. If the entity still has no `description.md` and the sidecar lists source-backed details, create the profile from the sidecar's source-backed details and inferences, following "Entity profile" in section 1. Without such details, leave it missing; never write a profile from the image.
8. If the user asks for a new version, preserve earlier versions.
9. Do not silently edit, crop, re-encode, or otherwise modify the image. Perform image transformations only when requested.

Run `book-library check` and confirm it reports no problem for the image or its entity (see "Library check" in `../book-companion/library.md`). Report where the image and sidecar now live, any profile you created, and anything left unresolved (for example, a changed prompt whose final wording is unknown).
