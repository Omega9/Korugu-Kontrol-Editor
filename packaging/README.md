# Packaging and distribution

Korugu Kontrol Editor is packaged with **PyInstaller** for Windows, Linux and
macOS. The GitHub Actions workflow in `.github/workflows/build.yml` runs the
tests and builds the artifacts without a device attached.

## Artifacts

| Platform | File | Contents |
|---|---|---|
| Linux | `Korugu-Kontrol-Editor-<version>-linux-x86_64.tar.gz` | `KoruguKontrolEditor/` with `korugu-editor`, `_internal/`, `korugu` CLI, `.desktop`, icon, READMEs, `screenshot.png` |
| Linux | `Korugu-Kontrol-Editor-<version>-x86_64.AppImage` (+ `.zsync`) | self-contained, updatable AppImage |
| Windows | `Korugu-Kontrol-Editor-<version>-windows-x86_64.zip` | `KoruguKontrolEditor\` with `korugu-editor.exe`, `korugu.exe`, `_internal\`, icon, READMEs, `screenshot.png` |
| macOS | `Korugu-Kontrol-Editor-<version>-macos-<arch>.dmg` | `Korugu Kontrol Editor.app` (ad-hoc signed), `korugu` CLI, READMEs, `screenshot.png` |

The version is read from `pyproject.toml`.

## Local build

Prerequisites: Python 3.10+, `PySide6-Essentials` and `pyinstaller`. Install
`mido` and `python-rtmidi` for the macOS (CoreMIDI) backend and the optional
fallback on Linux/Windows.

```bash
python -m pip install PySide6-Essentials mido python-rtmidi pyinstaller
python -m PyInstaller --noconfirm --clean packaging/korugu-editor.spec   # GUI
python -m PyInstaller --noconfirm --clean packaging/korugu-cli.spec      # CLI
```

`packaging/korugu-editor.spec` builds an onedir bundle (`dist/KoruguKontrolEditor/`):
`korugu-editor` plus `_internal/`. On macOS it also creates the
`dist/Korugu Kontrol Editor.app` bundle (`BUNDLE`). `packaging/korugu-cli.spec`
builds a single-file CLI executable `dist/korugu` (`korugu.exe` on Windows).
Both specs use the launchers `packaging/entry_gui.py` and
`packaging/entry_cli.py`.

### Linux AppImage

```bash
./packaging/appimage/build-appimage.sh
```

The script uses the PyInstaller output (`dist/KoruguKontrolEditor` and
`dist/korugu`; override with `GUI_DIR` and `CLI_BIN`), creates an AppDir with
`AppRun`, `.desktop` and icon, and calls `appimagetool`. It requires
`zsyncmake` (the `zsync` package). `appimagetool` is downloaded into
`${XDG_CACHE_HOME:-$HOME/.cache}/korugu-kontrol-editor/appimage-tools` on the
first run; set `APPIMAGETOOL` to use an existing tool or `TOOLS_DIR` to change
the cache directory.

The output is written to `dist/`:

- `Korugu-Kontrol-Editor-<version>-x86_64.AppImage`
- `Korugu-Kontrol-Editor-<version>-x86_64.AppImage.zsync`

The AppImage embeds AppImageUpdate update information:

```
gh-releases-zsync|<owner>|<repo>|latest|Korugu-Kontrol-Editor-*.AppImage.zsync
```

The defaults are `Omega9` / `Korugu-Kontrol-Editor`; override with
`GITHUB_REPO_OWNER`, `GITHUB_REPO_NAME` or `APPIMAGE_UPDATE_INFO`. The CI
workflow sets the owner/repo from `GITHUB_REPOSITORY`. Check the embedded value:

```bash
./dist/Korugu-Kontrol-Editor-0.1.0-x86_64.AppImage --appimage-updateinformation
```

For updates to work, publish both the `.AppImage` and the matching `.zsync`
file in a GitHub Release (the workflow does this for `v*` tags).

Notes:

- PyInstaller bundles Qt/PySide6; the system needs ALSA (`libasound2`) and
  standard X11/Wayland desktop libraries. No Korg driver is required.
- The AppImage is built on Ubuntu 22.04 in CI, so it requires glibc 2.35+
  (Ubuntu 22.04+, Debian 12+, Arch, Fedora 36+).
- The CLI is also inside the AppDir at `usr/bin/korugu`.

## GitHub Actions

`.github/workflows/build.yml` runs:

| Job | Runner | Output |
|---|---|---|
| `linux` | `ubuntu-22.04` | tests, `linux-x86_64.tar.gz`, updatable `.AppImage` + `.zsync` (update information verified), artifact `linux` |
| `windows` | `windows-latest` | tests, PyInstaller bundles, CLI smoke test, portable `.zip`, artifact `windows` |
| `macos` | `macos-15` | tests, PyInstaller `.app` + CLI, ad-hoc codesign, `.dmg`, artifact `macos` |
| `release` | `ubuntu-22.04`, on `v*` tags | downloads all artifacts and publishes a GitHub Release |

The Linux job smoke-tests the PyInstaller GUI headlessly
(`QT_QPA_PLATFORM=offscreen ... --screenshot`). Windows and macOS jobs smoke-test
the CLI (`korugu --version`).

### macOS signing

The macOS `.dmg` contains an ad-hoc signed, not notarized app. On first launch
Gatekeeper warns about an unidentified developer; users can open it with
right-click → **Open** or remove the quarantine attribute. Publishing without
warnings requires an Apple Developer ID certificate, `codesign --options runtime`
plus hardened runtime and `xcrun notarytool` notarization/stapling, with the
certificate and Apple credentials stored as GitHub secrets.

### Verification status

Windows and macOS packages are produced by CI but have not yet been tested on
real nanoPAD hardware (the project was verified on Windows 10 and Linux).
The Linux tarball, AppImage, CLI, GUI and AppImage update information were
checked locally.
