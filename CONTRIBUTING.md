# Contributing to JARVIS

Accept your GitHub collaborator invitation and clone the repository once. Follow the [setup guide](README.md) before changing code.

## Make a change

Start from an up-to-date main branch. Pick a descriptive branch name for each change.

```sh
git switch main
git pull --ff-only
git switch -c feature/search-filters
```

Edit the files locally. To run the tests from the project folder in Windows PowerShell, use the environment created by setup.bat.

```powershell
& "$env:LOCALAPPDATA\cctv-search\venv\Scripts\python.exe" -m pytest -q
```

On macOS or Linux, activate the virtual environment and run `python -m pytest -q`. For UI changes, also launch the app and check both themes, search, and clip playback.

## Share your work

Review the diff and stage only the files you edited. This example uses a JavaScript change.

```sh
git status --short
git diff
git add web/app.js
git diff --cached
git commit -m "Add a search filter"
git push -u origin feature/search-filters
```

Open **Compare & pull request** on GitHub with `main` as the base. Explain what changed and how you tested it. Ask a teammate to review before merging. Use synthetic footage for test examples. Never commit recordings, private screenshots, keys, local data, or model weights.
