[Gather](../README.md) / Installation · [First library →](usage.md)

# Install Gather on a Mac

## Standalone app

Download the universal DMG and its matching checksum from the [latest release](https://github.com/saishankar404/gather/releases/latest). Gather 1.1.0 targets macOS 13 Ventura or later on Apple silicon and Intel. Python and ExifTool are included. For version 1.1.0, run this command in the download folder to check the file.

```sh
shasum -a 256 -c Gather-1.1.0-universal.dmg.sha256
```

Open the verified image and drag Gather to Applications. The app is ad-hoc signed and is not notarized. macOS may require first-launch approval. Finish any active merge before upgrading. The standalone app stores recovery data in `~/Library/Application Support/Gather/.merge-state`.

## Compatibility checks for 1.1.0

| Component | Apple silicon minimum | Intel minimum |
| --- | --- | --- |
| Gather | 13.0 | 13.0 |
| Python 3.14.11, launcher and 34 extensions | 11.0 | 10.15 |
| ExifTool 13.68 | Uses system Perl | Uses system Perl |

These are the minimum versions recorded in the binaries. All 37 files contain both architectures. The bundled worker ran on macOS 26.7.3 on Apple silicon, both natively and through Rosetta. The checks covered importing every extension, reading and writing JPEG metadata, cancelling a preview, building a library and verifying it. Ventura and physical Intel Macs have not been tested directly.

The [previous 1.0.1 installer](https://github.com/saishankar404/gather/releases/tag/v1.0.1) requires macOS 26. Use 1.1.0 for Ventura, Sonoma or Sequoia.

## Build from source

Use a writable local checkout. Keep the app in it. The Swift launcher finds its Python scripts beside the app and keeps recovery data in that same checkout.

## What you need

Tested on Apple silicon with macOS 26.7.3, Swift 6.3.3, Python 3.9.6 and ExifTool 13.68. Use a Swift 6 toolchain with the macOS 26 SDK. The native deployment target is macOS 13.0. The SDK version describes the build environment, not the minimum version needed to run Gather.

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

The build uses the local Swift compiler and ad-hoc code signing. No Xcode project or font installation is needed.

Double-click **Gather.app** for subsequent launches. Rebuild after changing Swift files. Keep the checkout and source paths stable until all jobs finish.

## Remove

Quit Gather. You can remove the generated app and rebuild it later. Before removing the checkout, finish any pending jobs and check for libraries or backups stored inside it. Removing `.merge-state` loses automatic recovery. Libraries saved elsewhere remain usable.

[Help with setup](troubleshooting.md) · [Build and test](development.md)
