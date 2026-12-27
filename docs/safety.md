[Gather](../README.md) / Safety · [Usage](usage.md) · [Troubleshooting](troubleshooting.md)

# What Gather checks

Gather reads selected inputs locally. It creates a new library and never needs your Google password. Keep the ZIPs, local originals and a second copy on a different physical device. Two folders on one SSD share the same risk of drive failure.

## What counts as a duplicate?

Gather groups recognized, nonempty media by SHA-256 and checks matching bytes. One output retains all source references. Identical names don't imply identical content. Changes to resolution, tags or encoding can keep otherwise similar pictures separate. The preview shows skipped input bytes, not free space recovered. Empty or unknown files go to Unclassified.

## Dates and locations

Gather looks for JSON sidecars within the same source and album path, including across ZIP parts. Local sidecars require a matching title. Uncertain matches go to review. Parsed JSON is preserved as data, not necessarily as the original byte stream.

On eligible JPEG, PNG, HEIC, MOV and MP4 copies, Gather can fill missing capture dates from reliable `photoTakenTime` values in UTC. Location restoration is opt-in and may include Google-added coordinates. Turning it off doesn't strip existing GPS or remove locations from reports. Conflicts, partial tags, unusual trailers and possible motion pairs can prevent changes. ExifTool checks the edited copy's media hash and existing tags before replacement.

Treat reports as private. They can contain full paths, people, timestamps and coordinates. Keep them out of public issues and uploads.

## Space and recovery

Working space includes unique files, unclassified bytes, estimates for reports and temporary edits for concurrent workers. Allow extra space for filesystem overhead. A fresh build checks availability again after approval.

A private SQLite journal in `.merge-state` stores paths, settings, hashes and progress. Keep it and the matching `Incomplete-…` directory unchanged. Gather checks markers, saved files and reusable partial bytes. A compressed stream may need to be read again. Resume reduces repeated writes but doesn't guarantee a particular time saving.

## Before publication

Gather validates source mappings, metadata and inventory, hashes outputs and reports, checks the file index and looks for unexpected files inside Library and Unclassified. It rechecks the source inventory and hashes original ZIPs and local files again. Only then does it rename the unfinished folder to `Merged-…`. An interruption after renaming may require an output recheck on reopening.

Independent verification compares disk files with the saved checksum list. It doesn't establish Google export completeness, media playability, the accuracy of a supplied date, or protection against someone changing both files and checksums. Keep a separate copy of the list, reconnect the drive and verify again. Check a sample from every source before relying on the result.
