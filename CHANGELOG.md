# Changelog

## [1.1.0](https://github.com/saishankar404/gather/releases/tag/v1.1.0)

- Lowered the minimum macOS version from 26 to 13.0 (Ventura) for local and universal builds. Older systems retain window close protection during jobs, keyboard activity tracking and animated pixel transitions.
- Updated the plan preview to group storage, skipped copies, metadata settings and the destination. The completion view highlights duplicate bytes skipped.
- Added checks for both architectures in the packaged app, including the bundled Python extensions and ExifTool. The merge engine and 1.0.1 repair rules are unchanged.

## 1.0.1

- Gather now restores missing dates and optional locations independently. A conflict in one field no longer prevents a reliable repair of the other. Existing tags stay intact and conflicts still appear in Review.txt.

## 1.0.0

- Native macOS source selection, scan preview and explicit approval.
- Local consolidation of numbered Takeout exports, folders and individual files with exact duplicate checks.
- Conservative date restoration and optional location restoration on copies.
- Checkpoint recovery, partial transfer reuse and progress estimates.
- Output reports, original-input rechecks and independent library verification.
