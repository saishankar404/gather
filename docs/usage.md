[Gather](../README.md) / Usage · [Installation](installation.md) · [Safety](safety.md)

# Make your first library

Start with a few copies to get familiar with the result. Keep a second backup on another physical drive.

## Collect your sources

1. Download every ZIP from each Google Takeout export. Keep each export in its own folder, compressed, with the original names ending in `-001.zip`, `-002.zip` and so on. Check the expected count against Google's download list. Local numbering alone can't detect a missing last part.
2. Click **Add sources**. Choose **Google Takeout folder** for each export, **Photo folder** for recursive backups, or **Individual files** for loose items. Select matching JSON files too. Export originals from Apple Photos before using them here.
3. Use **Add more** to mix sources. The × removes a selection from this job. Right-click a group of loose files to remove just one. Avoid selecting a whole drive, nested ZIPs, or an earlier library.

## Choose a home

Click **Continue** and choose a destination outside the input folders. Enter each Takeout count. Leave **Fill in missing locations** off unless you want eligible coordinates embedded in copies. They may include locations added in Google Photos. Existing coordinates stay either way.

Click **Scan files**. Gather reads inputs and saves a local checkpoint. Review unique media, skipped copies, unmatched metadata, unclassified files and available working space. Leave room for temporary edits. The space estimate isn't a final library size.

**Cancel** at preview retires this job without building a library. **Build library** explicitly approves the merge. Only copies are edited. Keep the lid open and drives connected.

## Follow progress or recover

The large percentage estimates overall work. Counts and throughput refer to the current phase. Rates and time estimates need a warm-up and can change as archives expand. Recovery checks saved data before crediting it. Output checks and a fresh pass over originals follow copying. Wait for **All together.**

To interrupt, use **Stop** and let the worker exit. Keep `Incomplete-…`, its hidden files and the checkout's `.merge-state` together with unchanged sources. Reconnect drives at their original paths and reopen the same app. Check the job and choose **Resume**. An unapproved preview needs approval again. Approved jobs continue automatically. **Start over** sets the checkpoint aside and keeps partial files. Only one job resumes automatically. There is no background drive watcher.

## Inspect and verify

Click **Show in Finder**. Keep the published `Merged-…` folder intact.

- `Library/` holds distinct media. Numeric prefixes avoid collisions.
- **View report** opens `Summary.txt`. **Review** opens `Review.txt` with issues and unclassified names. Inspect copies of unknown `Unclassified/` files separately.
- Search `Files.jsonl` for an original filename to find its output, hashes, edits and notes. Use the source hash to find matched records in `Metadata.jsonl`. `Inputs.json` inventories originals. `Checksums.json` lists expected output hashes. Save an independent copy of that list.

Safely eject and reconnect the destination. Choose **File → Verify library** and select the whole published folder. This checks recorded outputs, without needing the sources. Spot-check dates, locations and video playback across sources before using the library elsewhere.

## Terminal alternative

Double-click `Merge Takeouts.command`. For two exports and a backup choose T, T, F, D, then the destination. P selects individual files. Enter counts in selection order. Type `GPS` to opt in or Return to skip. Type `MERGE` to approve or Return to cancel. On reopening use Return to resume, Q to quit or NEW to set aside.

```sh
./"Merge Takeouts.command" --takeout "$HOME/Pictures/Export A" --takeout "$HOME/Pictures/Export B" --add "$HOME/Pictures/Old photos" --out "$HOME/Pictures/Output" --workers 3
./"Verify Merge.command" "$HOME/Pictures/Output/Merged-example"
```

Use absolute paths. Repeat `--takeout` or `--add` as needed. Workers range from 1 to 6. Counts, GPS and approval remain interactive. Launch without arguments to resume. `Check Takeout.command` separately tests ZIP integrity and can compare backups. It cannot check your cloud account.

[Troubleshooting](troubleshooting.md) · [How verification works](safety.md)
