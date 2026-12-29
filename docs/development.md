[Gather](../README.md) / Development · [Architecture](architecture.md) · [Contributing](../CONTRIBUTING.md)

# Work on Gather

Use a fresh clone with no active jobs. Follow [installation](installation.md), then install ffmpeg for generated video fixtures. The tests also use macOS sips.

```sh
brew install ffmpeg
zsh Gather/build-gather.sh
TMPDIR="$PWD" PYTHONPATH=engine /usr/bin/python3 -m unittest discover -s tests -v
PYTHONPATH=engine /usr/bin/python3 tests/smoke.py
```

The suite exercises the real launchers. Never run it in a checkout with a personal checkpoint. The smoke test copies the worker into a temporary directory and generates its own inputs. Optional stress scripts are separate. Read them before running as some simulate tens of gigabytes of data.

## Native checks

Run `./Gather.app/Contents/MacOS/Gather` from Terminal to see diagnostics. Use only disposable sources. To make two tiny inputs in a fresh temporary directory:

```sh
sample=$(mktemp -d)
mkdir "$sample/Photos" "$sample/Output"
ffmpeg -loglevel error -f lavfi -i color=c=blue:s=128x128 -frames:v 1 "$sample/Photos/Sky.jpg"
cp "$sample/Photos/Sky.jpg" "$sample/Photos/Copy.jpg"
open "$sample"
```

Add Photos as a folder and choose Output. Expect one unique file and one duplicate. Cancel, scan again, approve and independently verify the published folder.

## Editing

- Swift sources and the build script live in [Gather](../Gather/). Keep view state in GatherModel and drawing in PixelGrid. Inspect 720 × 480 content with long names, keyboard navigation and Reduce Motion. Exercise empty, scanning, review, recovery and error states.
- The Python modules live beside the launchers to preserve imports and checkpoint discovery. Keep JSON Lines on stdout and diagnostics on stderr. Test both terminal and GUI paths after protocol changes.
- Use generated fixtures to test failures. Check original hashes before and after. Interrupt during transfer, reopen the same job and compare the result with a clean run. Never bypass verification or use personal reports for debugging.

## Before release

Build from a clean checkout. Run the suite and smoke test, check links, review staged paths, image metadata, Git authors and dependency notices. Confirm licensing, update the changelog and verify the published branch settings before tagging. CI tests only. It doesn't publish releases.

## Check the universal installer

Ventura provides the single-window SwiftUI scene, window sizing, continuous hover and spatial tap handling Gather uses. Targeting earlier systems would require replacing these interactions. On macOS 13, a window-scoped key monitor and the earlier SwiftUI change handler track activity and transitions. Before 13.3, scrolling uses system elasticity and the sheet draws its background. Before 15, AppKit controls window closing during jobs and blends pixel colors in sRGB.

On an Apple silicon Mac with Rosetta and ffmpeg, run these checks against the mounted release image. The worker uses a temporary home and generated files.

```sh
zsh Gather/package.sh
(cd dist && shasum -a 256 -c Gather-1.1.0-universal.dmg.sha256)
hdiutil attach -readonly -nobrowse dist/Gather-1.1.0-universal.dmg
app="/Volumes/Gather 1.1.0/Gather.app"
/usr/bin/python3 tests/check_bundle.py "$app"
/usr/bin/python3 tests/smoke.py --app "$app" --arch arm64
/usr/bin/python3 tests/smoke.py --app "$app" --arch x86_64
hdiutil detach "/Volumes/Gather 1.1.0"
```

The audit verifies the signature, checks deployment versions and direct library paths, imports Python extensions and runs ExifTool with system Perl. Repeat the worker checks on Ventura with the matching architecture to confirm runtime behavior there. Rosetta tests the Intel slice against the host operating system.
