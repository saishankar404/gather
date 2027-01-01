<h1><img src="assets/gather-icon-cream.svg" width="52" align="absmiddle" alt="Gather logo" />&nbsp;&nbsp;Gather</h1>

**All your photos. One library.**

<p>
  <a href="https://github.com/saishankar404/gather/releases/latest"><img src="assets/get-gather-download.png" height="48" alt="Get Gather — Download for macOS DMG" /></a>
</p>

**[Gather 1.1.0](https://github.com/saishankar404/gather/releases/tag/v1.1.0)** · macOS 13 Ventura or later · Apple silicon and Intel

Bring Google Takeout exports, folders and loose files together on your Mac. Gather skips exact duplicates, fills in missing dates where possible and verifies the result. Your originals stay put.

[Install Gather](docs/installation.md) · [Make your first library](docs/usage.md) · [Watch in HD](docs/assets/demo/gather.mp4) · [Roadmap](#roadmap)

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

## Roadmap

The goal is one verified library for Google Photos, Drive and Gmail. Imagine opening a trip’s photos, itinerary and boarding passes in Finder, even if they came from different accounts.

### Shipped in 1.1.0 and earlier

- [x] Combine Google Photos Takeouts, local folders and individual photos and videos.
- [x] Skip exact duplicates, keep each source on record and fill in missing dates when possible.
- [x] Preview the space needed, resume interrupted builds and verify the finished library.

### Up next · Phase 1 · Mixed Takeout exports

- [ ] Detect Photos, Drive and Gmail across all ZIPs and show estimated sizes by service.
- [ ] Flag missing parts against Google’s download list and let you retry without losing your selections.
- [ ] Import Google Photos while keeping Drive files and Gmail messages out of the library and reports.
- [ ] Show what’s included before you build. Keep the same steps for Photos-only exports.

[Read the Phase 1 plan](docs/phase-1.md) · [100 edge cases](docs/phase-1.md#edge-cases) · [Test plan](docs/phase-1.md#test-plan)

### Phase 2 · Google Drive

- [ ] Choose which Drive exports to include and give each account a familiar name.
- [ ] Preserve folder paths and document versions, even when two accounts use the same filenames.

### Phase 3 · Gmail

- [ ] Import mailboxes on request, preserve labels and resume large imports.
- [ ] Save attachments as ordinary files, trace each one back to its message and flag unreadable mail.

### Phase 4 · One verified library

- [ ] Preview where files will land in Finder and how much space each service needs.
- [ ] Combine identical files across services while preserving every source and the original mailbox.
- [ ] Verify files and relative links after moving the library to another drive.

**Further ahead** · Search all three services locally and add newer exports to an existing library.

<details>
<summary>Preview the planned Finder layout</summary>

### Proposed Finder layout

Here's how a trip might look after importing two accounts. The folders below use ordinary files you can open without Gather.

```text
Merged-…/
├── Library/
│   ├── Photos/
│   │   └── 2024/04/IMG_4218.HEIC
│   ├── Drive/
│   │   ├── Personal/Travel/Japan/Itinerary.pdf
│   │   └── University/Coursework/Field notes.docx
│   └── Mail/
│       └── Personal/
│           ├── Mailboxes/All Mail.mbox
│           └── Attachments/2024/04/Boarding pass.pdf
├── Unclassified/
├── Summary.txt
├── Review.txt
├── Files.jsonl
├── Metadata.jsonl
├── Inputs.json
└── Checksums.json
```

- **Photos** will group photos and videos by capture year and month, with an **Undated** folder when no reliable date exists. Keep album memberships in the source records. Offer to include media from Drive and mail attachments in this view.
- **Drive** will preserve each export's folder hierarchy and the formats Google delivered. Keep different versions separate, even when their names match.
- **Mail** will preserve each exported mailbox intact, including labels and embedded attachments. Offer separate attachment files for Finder, with a reference back to the message. Leave inline signatures and logos inside the mailbox by default.

**What happens when the same itinerary is in Drive and Gmail?** Keep the PDF in its Drive folder and put a relative link in Mail's attachment folder if the extracted bytes match exactly. Keep both sources in the report. The original email still contains its attachment, so the preview must count the full mailbox size. If Gather repairs a photo's date or location, preserve any unchanged Drive copy separately.

</details>

---

## Under the hood

[Architecture](docs/architecture.md) · [Development and tests](docs/development.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Changes](CHANGELOG.md)

Gather uses [ExifTool](https://exiftool.org/) for metadata. Satoshi is used if installed, with a system font fallback. The standalone app includes ExifTool. Satoshi is optional.

Gather is available under the [MIT License](LICENSE).
