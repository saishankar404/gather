[Gather](../README.md#roadmap) / Phase 1 · [Architecture](architecture.md) · [Safety](safety.md) · [Development](development.md)

# Phase 1 — Mixed Google Takeout exports

**Implementation plan · Proposed behavior · No release date**

Give Gather a folder containing the original numbered Google Takeout ZIPs. Gather identifies Google Photos, Drive and Gmail across all the parts, explains what it found and builds a verified **Photos library**. Drive and Gmail stay in the export. A Photos-only job takes the same steps as today.

[Experience](#experience) · [Finder and reports](#finder-and-reports) · [Implementation sequence](#implementation-sequence) · [Edge cases](#edge-cases) · [Test plan](#test-plan) · [Release decision](#release-decision)

## Scope and success criteria

The most important test uses two exports with identical Photos content. Add a passport scan in Drive, a private PDF in a mailbox and a second copy of a holiday photo in Keep to one export. **Both imports must produce the same photo collection, repairs, duplicate totals and review items for Photos.** Archive hashes, source references and inventory totals can differ. Searching the output, checkpoint and diagnostics must reveal none of the excluded documents or message content.

| In Phase 1 | Later |
| --- | --- |
| Detect services, estimate their unpacked sizes and confirm each export's ZIP count | Import Drive files and preserve folder trees in Phase 2 |
| Import Google Photos and existing local media selections | Parse Gmail, preserve mailboxes and extract attachments in Phase 3 |
| Deduplicate eligible media across exports and local sources | Consolidate files across services and verify relative links in Phase 4 |
| Keep the current Finder layout and support verification of earlier libraries | Introduce the unified Finder layout in the [roadmap](../README.md#proposed-finder-layout), search and incremental imports |

No sign-in, telemetry, cloud lookup, account inference, new mandatory screen or change to originals. Service exclusions apply to Takeout inputs. Explicitly selected ordinary local media retain today's rules. Guard against selecting an unpacked Takeout through the local folder option.

## Experience

Use the [current screens](../README.md#from-zips-to-photos) as the visual baseline. Keep the 720 × 480 content area, existing type and pixel grid, dark source screen, warm setup and preview surfaces and one orange primary action. Preserve the current source colors across accounts. Use text for service names and status. Avoid a service dashboard, disabled feature controls and upsells.

### Walkthrough

A user adds **Personal**, a fictional five-part export. Its directory listings indicate about 118 GB unpacked. Photos accounts for 84.6 GB, Drive 24.2 GB, Gmail 8.4 GB and other services 0.8 GB. These figures describe the export before deduplication. They do not predict destination space.

#### 1. Launch and add sources

Keep **Let’s gather.** and **Add sources**. Retain **Google Takeout folder…**, **Photo folder…** and **Individual files…**. The picker should explain that one Takeout folder holds all numbered ZIPs from one export. Cancelling leaves the current selection untouched.

Drag and drop and custom display names are optional follow-ups. If added, route drops through the same validation as the picker. A display name never establishes account identity.

#### 2. Sources and automatic inspection

Keep **All in one place.** Show one row per export. Immediately show its folder name and **Checking Takeout…** while the worker inspects directory listings. Keep **Add more** and removal available. Ignore late results for removed or replaced rows. Do not show a fabricated percentage.

On success, replace the secondary line with **5 ZIPs · ~118 GB** and expose a disclosure next to the separate remove control. Announce completion once. Use **5 ZIPs · Size unknown** when necessary. Keep the existing four-row viewport and scroll for additional sources. Long names can truncate in the list if details reveal the full name and path.

Allow **Continue** once inspection settles, at least one source is eligible and any ambiguous selections are resolved. An unsupported-only export alongside usable sources gets a clear **Leave out this export** action. Excluding it removes it from required counts, scanning and verification. If nothing is usable, keep **Add sources** or **Add more** prominent.

#### 3. Optional Takeout details

Open a keyboard-accessible popover from the row. Show the export label, location, estimated unpacked size, ZIP count status and service breakdown. Group additional products under **Other services** and keep **Unrecognized folders** distinct. Offer **Show in Finder** and **Done**. Escape closes and returns focus to the invoking row.

| Personal · 5 ZIPs found · About 118 GB unpacked | Estimated size | This import |
| --- | ---: | --- |
| Google Photos | 84.6 GB | Included |
| Google Drive | 24.2 GB | Excluded |
| Gmail | 8.4 GB | Excluded |
| Other services | 0.8 GB | Excluded |

Before confirmation, say **Check the ZIP count against Google’s download list.** Afterwards use **5 of 5 expected ZIPs found**. Show no excluded member names, previews or speculative email counts. A directory listing cannot tell us how many messages are inside a mailbox.

#### 4. Set up your library

Reuse the current sheet. In order, show destination, conditional **What’s inside**, expected ZIP counts, **Fill in missing locations** (off by default), **Cancel** and **Scan files**. Keep actions visible and scroll the body on smaller displays. Cancel returns to sources with selections intact.

- **Photos only or local only** — Omit the service section. Local-only jobs omit ZIP controls.
- **Mixed** — Use the service rows above and the sentence **Gather will import Google Photos. Drive and Gmail will stay in your Takeout.** No switches for unavailable services.
- **Multiple exports** — Sum services across included exports once. **Details** reveals per-export totals. Never merge identities based on folder names. Keep a separate count field per export.
- **Counts** — Show **5 found** beside an empty **Google listed** field. Require a positive whole number from the download list. Never prefill from the highest filename. Match count, original group and sequence. Focus the first invalid field and explain the correction next to it.
- **Destination** — Keep existing overlap and write checks. For a recognized sync folder, advise **This folder may sync to the cloud. Choose a local folder to keep the library on this Mac.** Do not claim detection of every sync provider.

Enable **Scan files** only with a valid destination, matching counts and usable sources. A known gap blocks that export even if another ZIP looks entirely devoted to Drive. The missing part may contain Photos metadata.

#### 5. Scan

Keep **Taking a look.** and **Cancel**. Use **Checking ZIPs…**, **Finding Google Photos…**, **Scanning photos and videos…**, **Finding duplicates…**, **Matching dates and locations…** and **Getting your plan ready…** as work advances. Count included files separately from archive bytes. Keep progress responsive when checking a large mailbox-containing ZIP with very few photos.

If no eligible media remains, explain the reason and return to sources with **Add another source** or **Review items**. Never offer an empty successful build. Cancelling must release archive handles and leave no approved work.

#### 6. Review the plan

Keep **Here’s the plan.**, destination, unique files, duplicates, space, dates and location settings. For mixed exports add a single scope line, for example **Google Photos included · Drive and Gmail excluded**. Mention local sources when selected. Keep excluded services out of both segments of the duplicate bar.

**Details** separates estimated export sizes, included media, duplicate bytes, review material and peak working space. For example, if 84.6 GB of Photos consists entirely of 66.2 GB of unique media and 18.4 GB of exact copies, report 18.4 GB skipped. The remaining 33.4 GB of other services never counts as savings. Actual estimates must allow for metadata, reports, unclassified files and temporary edits.

Expose **Review items** only when relevant. Show counts for unmatched metadata, uncertain classifications, trashed items and failed videos. Keep reliably identified trash out by default. Offer **Include photos marked as trash** only when applicable. A change to inclusion invalidates the preview and requires recalculation before approval. Explain where review copies will go.

**Go back** retires the unapproved preview and restores setup values. On shortfall show the extra space needed and **Change destination**. Only **Build library** approves a plan. Reject a stale preview if inputs, destination or settings changed.

#### 7. Build, stop and recover

Use one progress view with file counts, a measured time estimate when available and **Stop**. Show **Copying photos and videos…**, **Filling in missing dates…**, **Checking your library…**, **Rechecking original ZIPs…** and **Finishing up…**. Broad archive checks may still read every ZIP byte. Avoid saying excluded data was never read.

On stop, show **Stopping…** until the worker exits. Reopen to **Let’s pick up where we left off.** Show included sources, scope, destination and confirmed progress. **Resume** validates saved work. An unapproved job returns to review. **Start over** explains that partial output stays on disk. Preserve the current rules in [troubleshooting](troubleshooting.md) for disconnected drives, unreadable checkpoints and failed verification.

#### 8. Finish and verify

Keep **All together.**, actual library size, photo and video count, skipped duplicate bytes and **Copies and originals checked.** Show review counts separately. Keep **Show in Finder** primary with **View report** and **Review** secondary. Explain exclusions in the report. Only display success after publication.

**File → Verify library** works on the published folder without the ZIPs. Independent verification checks the saved output against its recorded checksums. Distinguish this result from rechecking source archives during a build.

### Recovery language and accessibility

Use an inline source error when only one export is affected. Reserve the existing problem screen for interrupted jobs or failures affecting the whole operation. Always describe the fix and preserve unaffected selections.

| Situation | Suggested message | Actions |
| --- | --- | --- |
| Missing middle | ZIP 003 is missing. Add it to the same folder. | Show folder · Check again |
| Missing last part | We found 5 of the 6 ZIPs you expected. Check Google’s download list. | Show folder · Check again |
| Still downloading | Two downloads haven’t finished. Wait for them to finish, then check again. | Show folder · Check again |
| Cloud placeholder | Download these ZIPs to your Mac in Finder before continuing. | Show in Finder · Check again |
| Damaged part | We couldn’t open ZIP 004. Download it again. If the link expired, request a new export and keep it separate. | Show folder · Check again |
| Drive or Gmail only | This Takeout contains Gmail. Gather currently imports Google Photos. | Add another source |
| Uncertain layout | Some folders weren’t recognized. Gather will leave them out. | See details · Choose another folder |
| Unavailable destination | Reconnect the original drive and check your saved work. | Check saved work |

All controls need accessible names, visible focus, keyboard activation and logical tab order. Give each count field its export label. Expose errors and changes to VoiceOver without announcing every file. Preserve focus on retry, popover return and sheet dismissal. Use text alongside color. Respect Reduce Motion. Test wrapping, scrolling, contrast, long names and focus in every state. No essential action should depend on hover, a timer or animation.

## Finder and reports

Keep the current published shape. Do not create empty Drive or Mail folders or migrate existing libraries.

```text
Merged-…/
├── Library/
│   ├── 0000001_IMG_4218.HEIC
│   └── 0000002_VID_4220.MOV
├── Unclassified/
├── Summary.txt
├── Review.txt
├── Files.jsonl
├── Metadata.jsonl
├── Inputs.json
└── Checksums.json
```

| Output | Phase 1 contract |
| --- | --- |
| Library | Distinct eligible Google Photos and local media, with existing numeric naming and verified repair rules. |
| Unclassified | Only review material from included Photos or explicit local selections. Retain failed or unknown eligible data separately from ordinary media. Excluded services and excluded trash never land here. |
| Summary.txt | Per-export labels, expected and observed ZIP counts, approximate unpacked service sizes, inclusion decisions, actual output, duplicate bytes, review counts and verification outcome. |
| Review.txt | Explain unresolved included items, failed media, conflicts, opt-in decisions and uncertain groups. Report excluded services in aggregate only. |
| Files.jsonl and Metadata.jsonl | Preserve all included origins, original names, hashes, edits, match evidence and eligible metadata. Never associate a Drive record with a Photos file. |
| Inputs.json and Checksums.json | Retain archive-level identity and local input inventory. Cover all expected outputs under the existing verification rules. Keep older reports readable. |

End the summary with **All 5 expected ZIPs were found. Imported files were verified. Gather can’t check whether Google included everything in your account. Keep the original Takeout and another backup.** Substitute actual counts and results. Reports can still contain sensitive information about included items. See [safety](safety.md).

## Implementation sequence

The current [merge engine](../engine/merge.py) sends ZIP members to extension-based handling. Introduce service ownership before that point. Keep one decision path across the GUI, terminal, resume and verification. These are work packages in dependency order.

### 1. Build a read-only export inventory

- Reuse archive discovery and local selection validation in [merge.py](../engine/merge.py) and [local_inputs.py](../engine/local_inputs.py). Establish a stable export identity independent of the folder's display name. Bind each part to its group, sequence number, location, size and change information. Use existing whole-archive digests for definitive validation before reuse.
- Inspect every central directory, including the last ZIP. Distinguish independent numbered Takeout ZIPs from an unsupported spanned archive. Detect active downloads, ambiguous names, missing parts and unsafe paths. Never silently regroup or rename files. Offer **Add both** for clearly independent sets only after showing the proposed grouping and separate counts.
- Track estimated unpacked bytes by export and service, including duplicate members and metadata, once per physical entry. Use unknown or partial totals when a listing is incomplete or implausible. Directory sizes are estimates. Never use them as proof of integrity, item counts or free space.
- Bound open files and memory. Process listings sequentially or with a limited pool. Keep the inspector cancellable. Avoid full extraction for inventory. Revalidate its snapshot at scan time. If the selected export changed, discard the inventory and recheck.
- **Exit check** — Every member has one disposition. Reordering ZIPs or delaying a source result cannot change which row receives it.

### 2. Isolate services before reading content

| Evidence | Decision |
| --- | --- |
| Validated export root and recognized Photos service folder | Eligible for Photos classification, including media and sidecars across all parts. |
| Recognized Drive, Mail, another product or export-level helper file | Inventory only. Treat archive browser HTML as inert information. Never execute it. |
| Unknown or conflicting root or locale | Exclude and flag uncertainty. Allow recognized Photos to proceed after making exclusions visible. |
| Unsafe entry or unreliable archive structure | Block the affected export before processing its contents. |
| Explicit local media selection | Use existing local validation and matching rules. |

Use a tested set of localized aliases at the service boundary, with a separate normalized lookup key and original path. Check structural evidence from the listing. Never classify by file suffix, a substring anywhere in a path or an album name. A Drive folder called **Google Photos** remains Drive. A Photos album called **Drive** remains Photos. Do not parse arbitrary JSON to guess ownership.

Only eligible members can enter per-file reads, hashing, metadata parsing, duplicate groups, temporary storage and output. A full ZIP fingerprint may cover excluded bytes. It does not validate each excluded payload or prove that Google supplied every item. Reject unsafe archive structures even when an unsafe name occurs in an excluded service. Sanitize errors before they reach UI, terminal logs or checkpoints.

Use an archive identity and entry position to distinguish duplicate member names. Keep the service policy version and stable included-entry identity in cache keys. Do not reuse old scan ordinals after filtering. Excluded filenames, subjects, message bodies and document metadata must never be persisted. Verify this with synthetic sentinel strings.

**Exit check** — Adding excluded content changes only inventory-related results and archive-check work. No excluded ZIP member is opened as a payload.

### 3. Preserve Photos semantics and compute the plan

- Match sidecars within the same export and album across ZIPs. Retain existing conservative title, truncation, byte comparison, date and optional GPS rules. Keep provenance separate even when identical media share an output. Preserve different encodings and edits.
- Recognize trash using reliable metadata or corroborated system evidence. A name alone is insufficient. Hold uncertain deletion status for review without silently discarding the original. Do not suppress an active copy just because an identical occurrence was trashed elsewhere. Keep excluded occurrences out of metadata repair.
- Route known failed videos and unsupported eligible files to review. Preserve originals and report uncertainty about playback. Keep metadata-only records separate from media counts.
- In [progress.py](../engine/progress.py) distinguish whole-archive verification from selected-content work. Compute destination requirements from unique output, included review files, reports and temporary edits. Check actual available space again before approval takes effect. Use [transfer.py](../engine/transfer.py) for validated partial transfers.
- **Exit check** — Preview and output reconcile for included bytes, duplicates, reviews and exclusions. Estimates are marked as estimates.

### 4. Connect the worker to the existing screens

Extend [gui_bridge.py](../Gather/gui_bridge.py) and [EngineBridge.swift](../Gather/EngineBridge.swift) with versioned inventory results, source identity, scan generation, count status, service estimates, scope, recoverable errors and review totals. Keep JSON Lines on stdout and sanitized diagnostics on stderr. Reuse the same engine decisions in terminal output and confirmation.

[GatherModel.swift](../Gather/GatherModel.swift) owns pending, ready, blocked and excluded source states, stale-result rejection, setup values and approval invalidation. [ContentView.swift](../Gather/ContentView.swift) renders the flow above. Keep [PixelGrid.swift](../Gather/PixelGrid.swift) focused on existing source and progress visuals. Reuse the setup sheet, preview and problem states.

**Exit check** — A Photos-only user takes no additional mandatory action. Mixed exports visibly identify scope before scanning and again before building. An unavailable service has no actionable checkbox.

### 5. Recover, verify and publish

Persist the policy version, export identities, confirmed counts, inclusion settings, destination and approval state in [resume.py](../engine/resume.py). Recheck archive identity, saved files and partial bytes before crediting progress. Changing selection, trash policy, location preference or source contents requires a new plan and approval. Never resume old unfiltered work under the new policy. If safe migration is unavailable, preserve partial output and explain how to start over.

Maintain the existing single-job lock, staging directory and final publication checks. Verification must validate source mapping, expected outputs, metadata and checksums, then recheck originals before rename. On any discrepancy keep the unfinished folder private to the job and explain recovery. Independent verification must also work on a pre-Phase 1 library without source ZIPs.

**Exit check** — A resumed build agrees with a clean build. The same selection through GUI and terminal gives equivalent results. No cancellation or verification failure publishes a new library.

## Edge cases

Each numbered row is a test obligation. Use the row ID in the test name or manual evidence. **P0** protects data, privacy or correctness. **P1** covers significant recovery and compatibility issues. **P2** covers less common conveniences. These cases include defensive tests and existing safeguards, not a list of confirmed Google defects.

### A. Source selection and identification

| ID | Priority | Fixture or action | Expected result |
| --- | --- | --- | --- |
| 01 | P0 | Photos only | Same steps, media, repair and verification as today. |
| 02 | P0 | Photos, Drive and Gmail | Inventory all three. Only Photos reaches the media engine. |
| 03 | P1 | Drive only | Explain support before scan. Offer another source. |
| 04 | P1 | Gmail only | Explain support without opening the mailbox. |
| 05 | P0 | Two exports in one folder | Confirm reliable groups separately or require separate folders. Never blend parts. |
| 06 | P0 | Accounts share a folder name | Distinct identities, counts and metadata boundaries. |
| 07 | P0 | Localized product names | Recognize tested aliases and preserve original spelling. |
| 08 | P0 | Unknown product root | Exclude, show uncertainty and retain recognized Photos. |
| 09 | P1 | Empty folder | Ask for the folder containing downloaded ZIPs. |
| 10 | P1 | Ordinary ZIP | Explain unrecognized structure. Avoid guessing from media extensions. |
| 11 | P1 | Already extracted Takeout | Ask for original ZIPs. Guard the ordinary photo folder path. |
| 12 | P1 | ZIPs beside unpacked copies | Use only original ZIPs. Never recurse into the unpacked tree. |
| 13 | P1 | TGZ export | Recognize format and explain how to request ZIP. |
| 14 | P2 | Nested export folder | Direct user to the actual folder. Never silently traverse a whole drive. |
| 15 | P0 | Same source twice, including path aliases | Keep one selection and focus the existing row. |
| 16 | P0 | Prior Gather library in selection | Reject recursive or previous-output inputs with corrective guidance. |

### B. Downloads and archive integrity

| ID | Priority | Fixture or action | Expected result |
| --- | --- | --- | --- |
| 17 | P0 | First part absent | Identify missing 001. Block that export. |
| 18 | P0 | Middle gap | Identify exact gap even if total happens to match. |
| 19 | P0 | Last part absent | Compare with independent count. Never infer completeness from contiguous numbers. |
| 20 | P0 | Same sequence number twice | Require resolution. Never pick the newer copy automatically. |
| 21 | P0 | Blank, zero, fractional or mismatched count | Inline correction. Preserve other fields. |
| 22 | P1 | Browser adds a duplicate suffix | Flag possible redownload. Ask for the correct original. |
| 23 | P1 | Manually renamed parts | Explain original numbered filenames. Do not guess order. |
| 24 | P1 | Active partial download | Wait for completion and offer retry. |
| 25 | P0 | Zero-byte ZIP | Identify invalid part and block. |
| 26 | P0 | Truncated ZIP | Name the unreadable part and offer replacement. |
| 27 | P0 | Valid listing, corrupt included payload | Fail on read or integrity error. Never claim excluded payloads were checked. |
| 28 | P0 | ZIP64 and a member over 4 GiB | Count and stream accurately without overflow or full buffering. |
| 29 | P1 | Hundreds of parts | Bound handles, respond to cancellation and release resources. |
| 30 | P1 | Password-protected archive | Explain unsupported input. Never request a Google password. |
| 31 | P1 | Unsupported compression or spanned ZIP | Identify unsupported format and request supported ZIPs. |
| 32 | P1 | Expired or exhausted download link | Request a fresh complete export in a separate folder. |
| 33 | P0 | Part replaced mid-job | Invalidate dependent results. Recheck before any publication. |
| 34 | P0 | Similar sequence numbers from different exports | Validate group identity. Reject ambiguity despite matching counts. |

### C. Service boundaries and privacy

| ID | Priority | Fixture or action | Expected result |
| --- | --- | --- | --- |
| 35 | P0 | Drive JPEG | No photo, duplicate credit or review copy. |
| 36 | P0 | Drive video identical to Photos video | Count only the Photos occurrence. |
| 37 | P0 | Gmail MBOX with attachment | No payload open, message interpretation, indexing or extraction. |
| 38 | P0 | Drive JSON with matching Photos title | No metadata record or repair influence. |
| 39 | P0 | Drive contains a Google Photos folder | Keep the entire subtree excluded. |
| 40 | P0 | Photos album called Drive | Include its eligible media. |
| 41 | P0 | Photos album called Gmail | Include its eligible media. |
| 42 | P0 | Keep image or recording | Exclude both. |
| 43 | P0 | YouTube MP4 | Exclude even if the filename matches a Photos video. |
| 44 | P1 | archive_browser.html present or absent | Treat as optional inert export information. |
| 45 | P0 | Unknown product with recognizable media | Do not promote to Photos. Report uncertain scope. |
| 46 | P0 | Unique private names in excluded folders | No names in UI, reports, standard output, diagnostics or errors. |
| 47 | P0 | Unique private metadata in excluded services | No values in journal, caches, temporary files or resumed output. |
| 48 | P0 | Excluded PDFs, mailbox and arbitrary binaries | No copies under Unclassified or elsewhere. |
| 49 | P0 | Products interleaved in one ZIP | Classify each member before per-file reads. |
| 50 | P0 | Photos or Gmail appears only in final ZIP | Inventory every part before a final scope decision. |

### D. Photos and metadata

| ID | Priority | Fixture or action | Expected result |
| --- | --- | --- | --- |
| 51 | P0 | Same bytes in multiple albums | One copy with every included origin. |
| 52 | P0 | Year folder and album duplicate | Preserve both associations and count one skip. |
| 53 | P0 | Same bytes across exports | One output, distinct source records. Never cross-match unrelated sidecars. |
| 54 | P0 | Same name, different bytes | Keep both with collision-safe names. |
| 55 | P0 | Edited and original versions | Preserve distinct content. |
| 56 | P0 | JSON and media in separate parts | Match within the same export and album in either order. |
| 57 | P0 | Media without JSON | Preserve media and existing tags. Avoid speculative repair. |
| 58 | P1 | JSON without media | Record unmatched metadata separately. |
| 59 | P0 | Truncated supplemental metadata suffix | Require sufficient title and path evidence. Review ambiguity. |
| 60 | P0 | Duplicate numbering in different filename positions | Test unique and conflicting matches. Never guess between candidates. |
| 61 | P0 | Conflicting capture dates | Keep valid existing dates and explain skipped repairs. |
| 62 | P0 | Conflicting GPS or location toggle off | Preserve existing tags. Never insert conflicting or unapproved coordinates. |
| 63 | P0 | Trashed media, album named Trash and active duplicate | Separate reliable trash, keep active copy, review ambiguity and retest opt-in. |
| 64 | P1 | Archived photo | Include and preserve available status. |
| 65 | P0 | Failed Videos entry or unreadable media | Preserve recoverable bytes for review. Never promise playback. |
| 66 | P0 | Motion photo or Live Photo pair | Retain components and original associations. Avoid destructive edits. |
| 67 | P0 | RAW and JPEG pair | Preserve both files. |
| 68 | P1 | Unsupported included media | Retain in review output with source reference. |
| 69 | P1 | Zero-byte photograph | Flag empty item. Exclude from valid photo count. |
| 70 | P1 | Duplicate album titles | Retain separate paths and origins when distinguishable. |
| 71 | P2 | Untitled and translated album names | Preserve evidence and report ambiguity if identity was lost in export. |
| 72 | P1 | Expected shared album content missing | Explain that Gather sees only supplied items. Never infer cloud completeness. |

### E. macOS and storage

| ID | Priority | Fixture or action | Expected result |
| --- | --- | --- | --- |
| 73 | P1 | iCloud placeholder | Explain Download Now in Finder when identifiable. Retry after availability. |
| 74 | P0 | Recognized cloud-synced destination | Advise about provider sync before build. Offer a local alternative. |
| 75 | P0 | External drive disconnect | Preserve verified progress. Wait for original source or destination. |
| 76 | P0 | Different volume or mount path on reconnect | Reject automatic substitution. Restore original location and validate identity. |
| 77 | P0 | Destination becomes read-only | Stop safely, explain permissions and retain saved work. |
| 78 | P0 | Too little free space before build | Show shortfall and alternative destination. Recheck at build. |
| 79 | P0 | Space exhausted during copy | Keep incomplete state. Free space on same drive and resume safely. |
| 80 | P0 | Destination inside input | Reject before scanning or writing. |
| 81 | P0 | Input inside destination | Enforce non-overlap and suggest a separate location. |
| 82 | P0 | Unicode names and normalization variants | Preserve original names and distinct records. |
| 83 | P0 | Case-only differences on case-insensitive disk | Preserve distinct content without overwrite. |
| 84 | P1 | Extremely long paths | Use safe output names and retain original included paths in records. |
| 85 | P0 | FAT32 destination and oversized output | Explain per-file size limit before approval where detectable. Never truncate. |
| 86 | P1 | Missing read or write permission | Identify affected source, destination or checkpoint access and retry path. |
| 87 | P0 | Sleep, quit or worker interruption | Reopen, validate and resume only approved work. |
| 88 | P1 | Network volume disappears | Preserve partial state. Retry only after confirming access and identity. |

### F. Scale, cancellation and verification

| ID | Priority | Fixture or action | Expected result |
| --- | --- | --- | --- |
| 89 | P1 | Million-entry export | Measure peak memory and UI responsiveness. No per-entry UI flood. |
| 90 | P0 | 500 GB export with 5 GB of Photos | Limit extraction and working space to eligible data plus overhead. Account for full ZIP reads. |
| 91 | P0 | Large Gmail mailbox | No mailbox-sized allocation or per-member decompression. |
| 92 | P1 | Unavailable or unreliable size | Display unknown or partial estimate. Avoid false zero and unsafe space estimates. |
| 93 | P0 | Duplicate internal ZIP member paths | Address each entry independently and keep distinct contents. |
| 94 | P0 | Implausible sizes or resource pressure | Stop before resource exhaustion. Explain which part needs attention. |
| 95 | P0 | Unsafe path, link or invalid entry | Reject structurally unsafe archive. Redact unrelated names. Write nothing outside staging. |
| 96 | P1 | Cancel inspection or scan and remove a pending row | Ignore stale events, release handles and leave no approved job. |
| 97 | P1 | Go back from preview | Retire old approval state, preserve form values and recompute changed plan. |
| 98 | P0 | Service rules change before resume | Refuse stale cached dispositions. Require a fresh approved plan. |
| 99 | P0 | Upgrade with older job or library | Preserve partial files and offer safe restart if incompatible. Verify old published outputs. |
| 100 | P0 | Published file changed, removed or unexpectedly added | Independent verification identifies mismatch and never reports success. |

## Test plan

Use generated fixtures in an isolated checkout with a disposable home and destination. Follow [development checks](development.md) and [contribution guidance](../CONTRIBUTING.md). Never use a personal checkpoint, a real mailbox, customer archives or identifiable screenshots. These are planned tests. No new test suite ships with this document.

### Reference fixture and acceptance oracle

Build a clean Photos-only control and a five-part mixed variant. Give every excluded product a distinct fictional filename and a searchable marker in its content. Record expected paths, included hashes, associated metadata and counts independently of the implementation.

| Part | Included Photos members | Excluded members |
| --- | --- | --- |
| 001 | Year-folder Sky.jpg | Drive/Private/Passport.jpg and a misleading Photos-style JSON record |
| 002 | Album copy of Sky.jpg | Mail/All Mail.mbox with a fictional PDF attachment |
| 003 | Sidecar for the year-folder Sky.jpg | Keep image and export browser HTML |
| 004 | None | Drive/Google Photos/Sky.jpg identical to the included image |
| 005 | Different image named Sky.jpg in an album called Drive | YouTube video and a previously unseen service |

With repairs off or valid embedded dates, expect **three eligible media occurrences, two distinct media files, one duplicate and zero excluded review copies**. The sidecar belongs to the year-folder copy. Compare source hashes before and after. Repeat with a repairable date and optional GPS, then compare metadata and decoded media integrity with the control. Allow different archive paths, identifiers, timestamps and inventory totals. Compare logical records instead of entire timestamped reports.

Instrument per-member open operations separately from raw ZIP hashing. Assert zero payload opens for excluded members. Inspect output, reports, diagnostic streams, journal and temporary artifacts for the excluded markers during normal, failed, cancelled and resumed runs. Include a failure with an excluded name in an underlying exception. This catches leakage that a successful Finder inspection cannot reveal.

### Test layers and evidence

| Layer | Coverage | Evidence required |
| --- | --- | --- |
| Inventory and classification | 01–50, 92–95. Exercise localized names, shuffled part order, repeated names, incomplete listings, misleading extensions and service-like album names. | Expected service and disposition per member, count validation, sanitized reason codes and stable grouping. |
| Media and local-source regression | 01–02, 11–16, 35–72. Extend existing merge and source tests. Mix ordinary folders and loose media with multiple exports. | Included hashes, provenance, edit decisions, review counts and no excluded markers. |
| Recovery and publication | 27, 33, 73–88, 96–100. Extend resume, partial transfer and progress tests. Interrupt at inspection, approval, copy, repair, verification and publication boundaries. | Clean versus resumed comparison, original hashes unchanged, no premature publication, old library verified offline. |
| GUI and terminal integration | Run the same generated exports through the bridge, real launchers and terminal workflow. Test count errors, stop, retry, stale events, approval and reports. | Identical inclusion and duplicate results, protocol ordering, screenshots with fictional content and sanitized diagnostics. |
| Stress and compatibility | 28–29, 73–95. Use existing stress tooling as a starting point. Model large listings and sizes first, then exercise real ZIP64 and storage behavior on disposable volumes. | Wall time, peak memory, open files, temporary disk high-water mark, cancellation latency and UI responsiveness with hardware and OS recorded. |

For the largest scenarios, label simulated sizes and actual bytes exercised separately. Do not infer throughput from sparse fixtures. Compare the same hardware and inputs against the Photos-only baseline. Treat unbounded growth with excluded payload size, an unresponsive cancel action or an exhausted file-handle pool as a failure. Set numerical performance budgets from measured baselines before release.

### Manual Mac walkthrough

1. Run the [native checks](development.md#native-checks) for ordinary folders, loose files and Photos-only Takeout. Compare the step count and results with the current release.
2. Inspect the reference export, add a second export with the same display name, remove a pending source and reopen details. Confirm per-export counts, combined totals and no stale updates.
3. Enter a wrong count, correct it, inspect an incomplete download and retry. Confirm keyboard focus, readable messages and retained selections.
4. Review a mixed export, toggle location repair, change trash inclusion, change destination, simulate insufficient space and go back. Confirm scope and space are recalculated before approval.
5. Stop mid-build, reconnect the original drive and resume. Repeat with changed input and an unapproved preview. Verify that only the approved unchanged job proceeds.
6. Open Finder, inspect reports, disconnect sources and run independent verification. In a disposable copy, change an output and verify failure. Repeat verification on a frozen earlier-version library.
7. Repeat core states with keyboard only, VoiceOver, Reduce Motion, long localized labels and the smallest supported display. Capture the source list, popover, setup, preview, recovery and completion. Check visible focus, contrast, no clipped actions and spoken status.
8. Cover macOS 13 and a current supported macOS release, Apple silicon and Intel where available. Record Rosetta runs separately. Test packaged and development builds, cloud placeholders and disposable external volumes. Mark unavailable environments as unverified.

## Release decision

- [ ] Record pass, fail or unverified for every case 01–100 with fixture, platform and evidence. Resolve all P0 failures and unverified P0 cases before release. Document any deferred P1 or P2 item, user impact and safe fallback.
- [ ] Pass the mixed-versus-control test, privacy checks, old-library verification and interruption matrix on both worker entry paths.
- [ ] Confirm the Photos-only workflow has no additional mandatory screen. Check the three exclusion messages in setup, preview and report.
- [ ] Complete existing unit, smoke, stress and packaged-app checks as applicable. Review performance measurements and sanitized screenshots.
- [ ] Update [usage](usage.md), [safety](safety.md), [troubleshooting](troubleshooting.md), [architecture](architecture.md) and [release notes](../CHANGELOG.md) when behavior ships. State supported ZIP formats, tested locales, limitations and upgrade recovery.

## Research and limits

Google documents archive choices, download expiry, delivery limits and possible omissions in [How to download your Google data](https://support.google.com/accounts/answer/3024190?hl=en). [Drive export guidance](https://support.google.com/drive/answer/9759608?hl=en) and [Gmail export guidance](https://support.google.com/mail/answer/10016932?hl=en) explain the kinds of sensitive content the inventory must exclude.

[Immich-Go’s format notes](https://github.com/simulot/immich-go/blob/main/docs/misc/google-takeout.md), its [Takeout FAQ](https://github.com/simulot/immich-go/discussions/722) and an [Immich sidecar issue](https://github.com/immich-app/immich/issues/30319) describe observed variations. Treat those examples as fixture ideas. They cannot establish a universal Google export schema. Validate new aliases and ambiguous trash handling against representative fixtures before enabling them.

[Apple’s iCloud status guide](https://support.apple.com/en-lamr/guide/mac-help/mchlc994344b/mac) informs placeholder recovery. [Python’s ZIP documentation](https://docs.python.org/3/library/zipfile.html) covers ZIP64, duplicate member names and compression support. Check behavior against the actual Python runtime used by the packaged app.
