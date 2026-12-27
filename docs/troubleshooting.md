[Gather](../README.md) / Troubleshooting · [Usage](usage.md) · [Safety](safety.md)

# When a job stops

Keep the original files, unfinished folder and hidden checkpoint intact. Let the worker exit before reconnecting drives or trying again.

| Symptom | Likely cause and next step |
| --- | --- |
| Swift build fails or the app won't launch | Check `swiftc --version` and the macOS SDK. [Rebuild from source](installation.md) in a writable checkout. Keep Gather.app beside Gather/ and merge.py. |
| Worker unavailable or ExifTool required | Run `/usr/bin/python3 --version` and `exiftool -ver`. Install the missing dependency. Finder doesn't inherit interactive shell aliases. |
| ZIP count differs or numbering fails | Compare the original download list, filenames and counts. Finish all downloads. Separate different exports. Don't rename parts to fill gaps. |
| Invalid selection | Avoid links, partial downloads, Photos packages, previous results and ZIPs inside ordinary folders. Select narrower folders and a separate destination. |
| Short on space | Working copies and edits need extra room. Go back and choose a larger destination before approval. After approval, free space elsewhere on the same drive or start over to change destination. |
| Drive disconnected or source changed | Reconnect the same drives with unchanged names, paths and contents. Reopen Gather and check the destination before resuming. |
| Merge interrupted | Choose **Check saved work** or reopen the same checkout. Resume may repeat scans and checks. A cancelled preview leaves no active checkpoint. |
| Another merge is running | Wait for the other worker in this checkout. Don't remove its lock file. |
| Checkpoint unreadable or marker missing | Check the original destination. Preserve all files. Never recreate markers manually. **Start over** keeps abandoned output and removes it from automatic resume. |
| Date or location unchanged | Look in Review.txt and Metadata.jsonl for existing tags, conflicts or uncertain matches. Inspect the original before correcting any separate copy. |
| Verification failed | Stop using the result for upload. Record the failing filename privately, check drive and cable, reconnect and verify again. If needed, rebuild separately from intact inputs. Don't edit the checksum list. |
| Permission denied | Confirm the app or Terminal can read each input and write the destination and checkout. Check macOS Files and Folders permissions for the app you launched. |
| Progress seems stuck | Large videos, decompression and metadata checks can keep file counts still. Watch phase and throughput. Use Stop before disconnecting anything. |

For a reproducible failure, [report a sanitized example](../CONTRIBUTING.md).
