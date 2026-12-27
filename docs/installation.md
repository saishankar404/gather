[Gather](../README.md) / Installation · [First library →](usage.md)

# Build Gather on a Mac

Gather currently ships as source. Use a writable local checkout. Keep the app in it. The Swift launcher finds its Python scripts beside the app and keeps recovery data in that same checkout.

## What you need

Tested on Apple silicon with macOS 26.7.3, Swift 6.3.3, Python 3.9.6 and ExifTool 13.68. Use macOS 26 and a Swift 6 toolchain with the macOS 26 SDK for the native build. Earlier systems and Intel builds are unverified.

Install Apple's Command Line Tools if needed with `xcode-select --install`. The engine needs Python 3.9 or later at `/usr/bin/python3` and only uses its standard library. Install [ExifTool](https://exiftool.org/) separately. With Homebrew, run `brew install exiftool`.

```sh
swiftc --version
/usr/bin/python3 --version
exiftool -ver
```

Finder launches look for ExifTool in `/opt/homebrew/bin`, `/usr/local/bin` and standard system directories. A Python virtual environment or shell alias won't change these paths.

## Build and open

Download and extract the source or clone the repository. In Terminal, type `cd `, drag the extracted folder into the window and press Return. Then run:

```sh
zsh Gather/build-gather.sh
open Gather.app
```

The build uses the local Swift compiler and ad-hoc code signing. There is no standalone, Developer ID signed or notarized download. No Xcode project or font installation is needed.

Double-click **Gather.app** for subsequent launches. Rebuild after changing Swift files. Keep the checkout and source paths stable until all jobs finish.

## Remove

Quit Gather. You can remove the generated app and rebuild it later. Before removing the checkout, finish any pending jobs and check for libraries or backups stored inside it. Removing `.merge-state` loses automatic recovery. Libraries saved elsewhere remain usable.

[Help with setup](troubleshooting.md) · [Build and test](development.md)
