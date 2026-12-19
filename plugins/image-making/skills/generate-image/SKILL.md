---
name: generate-image
description: "Use when the user wants you to make an actual image (generate, draw, paint or create a picture, illustration, wallpaper, portrait or fan art) or to redraw a picture they give you, even if they don't name a tool. Also use it to make several images at once and let them choose which ones stay. Uses Codex's built-in image tool with the user's ChatGPT login, another tool the user chooses, or a page where the user brings back an image they made in any generator. Other skills use it to make their images too. If a more specific skill covers the image, start there: for anything from a book in the user's library, that's book-images; for an image the user wants in their gallery, that's gallery. Not for writing only a prompt, nor for charts, diagrams or other graphics better made with code."
argument-hint: "<what the image should show, and optionally how many images, reference pictures and where to save them>"
---

# Generate Image

This skill makes images from finished prompts, one at a time. It covers which tool to use, what that may cost, and what to do if it fails.

Other skills use it too. They decide what the image shows, how to write its prompt and where it goes. If another skill sent you here, follow both. That skill decides how many images a request covers, and may allow another try. If they differ on anything else, follow the stricter rule.

## Rules

- **Tool:** use the tool the user chooses. If they don't choose one, use Codex if they have it. Otherwise, for a single image, open the manual page (below), so they can make it in any image generator. Whenever the user makes the image, use the page: don't give them the prompt to paste instead. Never say you made an image when the user made it, or when you only wrote a prompt.
- **One image per request**, unless the user asks for more (see "Several images at once"). Don't make another or switch tools without asking, even when the image has mistakes or the run fails. Each run can use the user's limits, credits or money.
- **No unexpected costs:** don't use an API key, a paid image API or another image service unless the user explicitly asks for it and confirms the cost, not even when another tool fails.
- **No website automation:** don't use an image generator's website or a browser to submit prompts or download images.
- **What you send:** the prompt and any reference pictures go to the company that runs the tool. Keep personal details out of the prompt. Send only pictures the user chose or agreed to.
- **Refusals:** if the tool refuses the prompt, tell the user. Don't reword it to get around the tool's rules.

## The image-tools command

Codex, the manual page and the numbered overview run through the `image-tools` command, from the cheshire-skills package. If it isn't found, tell the user. Offer to install the package with `uv tool install git+https://github.com/cheshire0xff/cheshire-skills`, which also installs the commands of the other cheshire-skills plugins, and run that only once they agree. If they'd rather not install anything, you can run a command once without installing it, by putting `uvx --from git+https://github.com/cheshire0xff/cheshire-skills` before it. Otherwise always run the installed `image-tools`, never through `uvx`, which runs the version on GitHub instead.

## Steps

If another skill has its own command for this, use that command for steps 1 and 2.

1. Write the prompt in plain language, so it makes sense on its own. If there are reference pictures, say what each one is for, in the order you attach them. The image tool gets only the prompt and the pictures, so anything said elsewhere doesn't reach it. Save only the prompt as a UTF-8 text file in a temporary folder.
2. Make the image with the chosen tool, using the prompt word for word. Save it where the user asks, or in their Pictures folder if they don't say. Never overwrite a file.
3. Look at the image. Compare it with the prompt and any reference pictures, and check left and right, hands, and any unwanted text. Give the user its full path, and say honestly what matches and what doesn't.

If it fails, report the error and stop. Say so if it may still have made an image or used the user's limits, credits or money.

## Several images at once

When the user asks for a number of images, as in `5 wallpapers of a snowy forest`, that number is their OK for that many. If it's more than 10, confirm it first, because it uses much more of their limits or money. An image with mistakes still counts.

Only do this with a tool you can run yourself; the manual page makes one image at a time. Never ask the user to make several images: keeping track of which image belongs to which prompt is too easy to get wrong.

1. Before any other work, check that you can use the tool. With Codex, run `image-tools codex --check`, which doesn't make an image. With another tool, check the way that tool allows, and get the user's OK first, as "Another tool" says. If you can't use the tool, tell the user that making several images at once needs one you can run, and offer one image through the manual page instead. Passing the check doesn't mean there are enough limits or credits left.
2. Plan all the images before making any, so that each one is clearly different. Keep everything the user asked for in all of them, and vary what they left open. If they want the same prompt repeated, repeat it unchanged. Give each image its own new filename, in order.
3. Make them one after another, following the steps above. If one fails or is refused, stop. Report what was made and what wasn't, and continue only if the user agrees. Don't ask them to make the remaining images themselves. If they don't want to continue, let them choose from the images that were made.
4. Make a numbered overview. It numbers the images in the order you list them, and doesn't change them:

   ```shell
   image-tools sheet --output <temporary folder>/<new name>.jpg <image 1> <image 2> ...
   ```

5. Give the user the overview's full path and a list with the same numbers. For each image, give its path, what makes it different and anything that's wrong with it. Ask which ones stay, and say that you'll delete the others. If the skill that uses this one keeps rejected images, as `book-images` does, say that instead. They can just answer with numbers, such as "keep 2 and 4", or with "all", "none" or "decide later".
6. Delete the others only once the user has clearly chosen which ones stay. If they only say which ones they like, ask whether the rest should go. If the skill that uses this one keeps rejected images, follow its steps once they've chosen, and don't delete any. Otherwise, delete only images made for this request. First, check that an identical original still exists, such as the one Codex keeps. If there isn't one, tell the user and ask again before deleting that image. Never delete Codex's originals.

## Codex

Codex's built-in image tool works with the user's ChatGPT login, without an API key. Each image uses their plan's Codex limits, and may use their credits once those run out. The prompt and pictures are sent to OpenAI.

Allow up to 10 minutes:

```shell
image-tools codex <prompt file> --output <new file>.png
```

- Add `--reference <picture>` for each reference picture, up to 5, in the order the prompt mentions them. Give each one as it is, AVIF included: Codex gets a PNG copy of an AVIF one, with the same pixels, so don't convert it yourself.
- It runs Codex once, and tells it to use the prompt word for word and give every reference picture to the image tool. It gives Codex only the prompt, its own instructions and copies of the pictures without their original names. Codex adds its usual context, such as the path of the temporary folder it runs in. It removes API keys from Codex's environment.
- It saves an exact copy of Codex's image, and prints the paths of the copy and of the original, which Codex keeps.
- If it says that Codex isn't installed or isn't signed in with ChatGPT, nothing was made or used. Don't install it or sign in. Tell the user. For a single image, offer the manual page instead.
- Codex may already have made an image if the command times out, says `Codex failed`, or can't find Codex's session ID or exactly one image. If the error names a folder, look only there. Otherwise, look for new files in `~/.codex/generated_images/` (or `$CODEX_HOME/generated_images/`). Other Codex sessions save there too, so don't assume a new image is this one.
- It doesn't report the image model or how much of the limits or credits an image used, so don't guess.

## Manual page

The user makes the image in any image generator, and brings it back to a page in their browser. Nothing is sent anywhere by the page or the command, and nothing costs anything beyond what the user's own generator does.

Run it in the background, because it waits until the user finishes on the page, for up to two hours:

```shell
image-tools manual <prompt file> --output <new file>.png
```

- Add `--reference <picture>` for each reference picture, in the order the prompt mentions them. The page shows each one, with a button that copies it, ready to paste into the generator. It shows an AVIF one as a PNG copy, so give it as it is here too.
- It opens the page in the user's browser, and prints its address. Tell the user the page is open, and give them the address in case no tab appeared. Then wait for the command to finish; don't check on it in the meantime.
- The user copies the prompt, makes the image, and brings it back by dropping the downloaded file on the page, pasting it, choosing it, or saving it into the output's folder. They can add the image model, the cost and the prompt they used, if they changed it.
- It saves the image unchanged, with its own extension in place of `.png` if it's another type, and never overwrites a file. It prints `Saved:` with the path, `From:` with where the image came from, and `Image model:`, `Cost:` and `Changed prompt:` for what the user filled in.
- If the user cancels on the page or the time runs out, it says `No image saved`.

## Another tool

Use another tool only if the user chooses it, and use it the way they tell you.

- Before its first image, tell the user what will be sent and where, and what it may cost, as far as you know. Go ahead only once they agree. Ask before installing anything, and never save credentials in a project or library.
- Send only the prompt and the pictures they agreed to. Save the image unchanged, with its own file extension.
