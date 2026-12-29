<h1><img src="assets/gather-icon-cream.svg" width="52" align="absmiddle" alt="Gather logo" />&nbsp;&nbsp;Gather</h1>

**All your photos. One library.**

<p>
  <a href="https://github.com/saishankar404/gather/releases/latest"><img src="assets/get-gather-download.png" height="48" alt="Get Gather — Download for macOS DMG" /></a>
</p>

**[Gather 1.1.0](https://github.com/saishankar404/gather/releases/tag/v1.1.0)** · macOS 13 Ventura or later · Apple silicon and Intel

Bring Google Takeout exports, folders and loose files together on your Mac. Gather skips exact duplicates, fills in missing dates where possible and verifies the result. Your originals stay put.

[Install Gather](docs/installation.md) · [Make your first library](docs/usage.md) · [Watch in HD](docs/assets/demo/gather.mp4)

![Gather scanning a Takeout export, a trip folder and individual files, then building and checking a local library](docs/assets/demo/gather.gif)

---

## One copy of each

The same photo can turn up in several albums, an old backup and a second account. Gather compares the files themselves. It keeps a record of every source, even when several copies become one. Different edits and encodings stay separate.

## From ZIPs to photos

1. **Add sources.** Choose one folder per Takeout export. Add ordinary folders or individual photos and videos too.
2. **Choose a destination.** Enter the ZIP counts from Google. Decide whether to add missing locations to copies.
3. **Review the plan.** Check the unique files, duplicates and space required. Nothing goes into the library until you choose **Build library**.
4. **Open in Finder.** Gather checks the copies and rechecks your originals before publishing the folder. If interrupted, reopen Gather to resume.

[![Preview showing the split between unique files and skipped duplicates, storage needs and location settings](docs/assets/screenshots/preview.png)](docs/assets/screenshots/preview.png)

[Launch](docs/assets/screenshots/launch.png) · [Sources](docs/assets/screenshots/sources.png) · [Scan](docs/assets/screenshots/scan.png) · [Build](docs/assets/screenshots/merge.png) · [Finished library](docs/assets/screenshots/complete.png)

---

## What changed in 1.1.0

Gather 1.0.1 required macOS 26. With 1.1.0, you can build a library on a Mac running Ventura or later. The revised plan brings the destination, space estimate and metadata settings together before you approve the merge. The date and location repair rules from 1.0.1 stay the same.

[Download the universal DMG](https://github.com/saishankar404/gather/releases/latest) and drag Gather into Applications. Python and ExifTool are included. The app is ad-hoc signed and not notarized. See [installation and compatibility checks](docs/installation.md) for checksum instructions and tested configurations.

## Build from source

To build from source, use Swift 6 with the macOS 26 SDK, Python 3.9+ at `/usr/bin/python3` and ExifTool. From the repository folder:

```sh
brew install exiftool
zsh Gather/build-gather.sh
open Gather.app
```

Already have ExifTool? Skip the first line. **Keep Gather.app in the repository.** It needs the Python files alongside it. [Full setup and removal](docs/installation.md)

## What stays private

Everything runs locally. Gather doesn't sign in, upload or delete cloud photos. It can use matching Takeout details to restore missing dates. Adding locations is optional and existing locations remain. Reports can contain sensitive metadata.

Checksums can't prove that Google exported every item or that a video plays. Keep your originals and another backup. [Read about safety](docs/safety.md) or [troubleshoot a job](docs/troubleshooting.md).

---

## Under the hood

[Architecture](docs/architecture.md) · [Development and tests](docs/development.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Changes](CHANGELOG.md)

Gather uses [ExifTool](https://exiftool.org/) for metadata. Satoshi is used if installed, with a system font fallback. The standalone app includes ExifTool. Satoshi is optional.

Gather is available under the [MIT License](LICENSE).
