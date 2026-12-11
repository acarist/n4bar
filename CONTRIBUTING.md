# Contributing to n4bar

Thanks for helping. The repository language is **English**: code, comments, commit messages,
issues and the main `README.md` are written in English. User-facing texts are translated through
the catalog mechanism described below; `README.tr.md` is the Turkish translation of the README.

## Getting started

```bash
git clone https://github.com/acarist/n4bar.git
cd n4bar
python3 -m unittest            # tests (GUI tests are skipped if GTK4/libadwaita is missing)
python3 run.py gui             # settings window without installing
python3 run.py preview --config config.example.toml --out /tmp/strip.png
```

Requirements are listed in [README.md](README.md#requirements-cachyos--arch). Python 3.11+ is
needed (`tomllib`); the project targets Python 3.14 on CachyOS/Arch but has no Arch-specific code.

## Adding or improving a language

Every string shown in the window, and the few texts drawn on the device ("Muted", "Mic off", ...),
go through `_()` from `n4bar/i18n.py`. The source language is English; catalogs are plain JSON
files in `n4bar/locale/`:

```json
{
  "_meta": {"name": "Türkçe", "language": "tr", "translators": ["your name"]},
  "Save and apply": "Kaydet ve Uygula",
  "Key {n}": "Tuş {n}"
}
```

To add a language, e.g. German:

1. Run `python3 tools/i18n_update.py de`. This creates `n4bar/locale/de.json` with every source
   string and an empty translation.
2. Fill in the values. Keep placeholders such as `{n}`, `{name}`, `{err}` exactly as they are; keep
   `\n` line breaks; an empty value falls back to English.
3. Check with `python3 tools/i18n_update.py --check` (lists untranslated strings) and run
   `python3 -m unittest`.
4. Try it: `N4BAR_LANG=de python3 run.py gui`.
5. Add yourself to `_meta.translators` and open a pull request.

The language is chosen from `N4BAR_LANG`, then `LANGUAGE`, `LC_ALL`, `LC_MESSAGES`, `LANG`
(first two letters). Anything without a catalog falls back to English.

When you add or change a translatable string in the code:

- Write the English text inside `_("...")`. Use `.format()` with named placeholders for variables:
  `_("Key {n}").format(n=index)` — never f-strings inside `_()`.
- Do not name a throwaway variable `_` in a function that calls `_()` (it shadows the function).
- Run `python3 tools/i18n_update.py` so every catalog gets the new key, translate it where you can
  (Turkish is maintained in-tree), and commit the regenerated JSON files. The test
  `tests/test_i18n.py` fails if a catalog is out of sync.

## Code

- Keep the existing style: standard library + Pillow in the core, PyGObject only under `n4bar/gui/`.
  No build step; `run.py` must keep working from a checkout.
- The GUI must never open the device; only the service (`n4bar run`) talks to it. Previews go
  through `n4bar.app.App(headless=True)` so they match what the device shows.
- Configuration is a plain dict (the `tomllib` output). Anything written by the GUI must survive a
  round trip through `n4bar/tomlwrite.py` → `n4bar/config.py` (see `tests/test_config_roundtrip.py`).
- Add a test for new behavior where practical, and run `python3 -m unittest` before pushing.

## README images

`docs/images/` holds the screenshots used by the READMEs. Regenerate them after visible GUI changes:

```bash
cp config.example.toml /tmp/cap.toml
N4BAR_LANG=en python3 tools/capture_screenshots.py /tmp/cap.toml /tmp/shots-en
N4BAR_LANG=tr python3 tools/capture_screenshots.py /tmp/cap.toml /tmp/shots-tr
python3 tools/device_mockup.py docs/images/device.png        # schematic device rendering
python3 run.py preview --config config.example.toml --out docs/images/strip-preview.png
```

Resize the shots to about 1200 px wide before committing (the demo GIF is built from the English
series at 900 px, ~1.6 s per frame).

## Pull requests and releases

- One topic per pull request, with a short description of what changed and how it was tested
  (device model and firmware if relevant).
- Releases are tagged `vX.Y.Z` on `main`; `n4bar/__init__.py` carries `__version__` (read by
  `pyproject.toml`). A release archive can be produced with
  `git archive --format=tar.gz --prefix=n4bar-X.Y.Z/ vX.Y.Z`.

### AUR packages

`packaging/aur/n4bar` (release tarball) and `packaging/aur/n4bar-git` (latest commit) are the
sources of the AUR packages. After tagging a release:

```bash
cd packaging/aur/n4bar
sed -i "s/^pkgver=.*/pkgver=X.Y.Z/; s/^pkgrel=.*/pkgrel=1/" PKGBUILD
updpkgsums && makepkg --printsrcinfo > .SRCINFO
makepkg -f        # builds and runs the tests; add -i to install locally
```

Then copy `PKGBUILD`, `.SRCINFO` and `n4bar.install` into the AUR clone
(`git clone ssh://aur@aur.archlinux.org/n4bar.git`) and push. `n4bar-git` only needs a new
`.SRCINFO` when the PKGBUILD itself changes.
