# m-studio

The microdrama studio. Read [README.md](README.md) for the layout and [docs/roadmap.md](docs/roadmap.md) for what is and is not being built.

## Rules

- **This repo is public. Real series are not.** Nothing from a private series goes in a commit, story, test or pull request here: no title, character, plot, line or prompt. Use `series/sample/`. Never force-add a path under `series/`.
- **Never spend without approval.** Every render costs money. Generate only inside a budget Troy approved for that episode. `mstudio approve` is Troy's command, and the Approve buttons on the studio page are his too, as are saving any of the script there, which approves the limit again, and settling a story. An agent never runs, presses or calls either, or edits an approval file.
- **All generation goes through media-services** (`http://127.0.0.1:8410`). No provider keys here, no calls to xAI or OpenRouter. If media-services lacks something, that is a story in that repo.
- **Scripts and the bible are Troy's writing.** Propose changes, with `mstudio suggest` for a shot's words; do not rewrite dialogue, notes or Scripture on your own. Scripture is King James and is checked against the text.
- **Readable text is never generated.** Handwriting, screens, receipts and tickets are rendered blank and added as overlays.
- **Nothing generated goes in git.** Scripts, timelines and plans go in their series' own repo.
- **Never run `git clean -x` here.** It deletes ignored files, and the private series are ignored.
- **Only finished, approved episodes leave.**

## Working

- PRDs use prd-creator: `tasks/backlog/`, then `tasks/`, then `tasks/completed/`. The F-series here is this repo's own.
- Python 3.12 with uv, exact pins, `uv.lock` committed. FFmpeg must be Homebrew's `ffmpeg-full`, since the plain build cannot draw text.
- Tests run offline against a fake media-services. A test never renders, and must pass on a clone that has only the sample.
- No em dashes in anything written here. (Scripts keep their own punctuation.)
- Keep it small. A step gets automated after an episode shows it is worth automating.
