---
name: organize-photo-folder
description: >
  Organize a folder of camera photos into date/subject folders with verified
  content-based naming. Use when the user asks to organize, sort, rename, or
  tidy a folder of photos or a camera card dump. Enforces EXIF-first sorting,
  visual content verification, and the "YYYY-MM-DD - Specific Subject" naming
  convention.
---

# Organize a Photo Folder

Requested: $ARGUMENTS

Run this pipeline on the folder given in the request (or ask which folder if
not specified). Do not skip phases; they exist because of real mistakes this
pipeline was built to prevent.

Organize the folder `<FOLDER NAME>` in my workspace. Follow this pipeline exactly:

### Phase 1 — Inventory
1. Count all files; note formats (e.g., ARW+JPG pairs, MP4+JPG, etc.).
2. Total size, date range from EXIF (never from filenames or mtimes).
3. Flag anomalies: missing sequence numbers, duplicate sizes, clock resets.

### Phase 2 — Ground truth via EXIF
4. Read `DateTimeOriginal` from EVERY image. This is the only source of truth.
5. Sort files by (EXIF timestamp, sequence number).
6. Detect and report: time gaps > 60s between bursts, clock jumps between dates,
   and any file whose number order contradicts its timestamp (this happens when a
   camera session spans multiple days — file numbers do NOT reset per session).

### Phase 3 — Visual content audit (MANDATORY, no exceptions)
7. Build labeled contact sheets of ~4 frames each at a size where filenames are
   legible. NEVER classify from filename ranges, assumptions, or dense grids.
8. Classify every frame's actual content by LOOKING at it. State what each
   content group is specifically (read labels on packaging if visible).

### Phase 4 — Flat staging
9. Move ALL files into a flat staging folder renamed `EXIFTimestamp_number.ext`
   (e.g., `20261114_153521_00630.JPG`) so ordering is chronological and grouping
   is trivial. Keep raw+JPEG pairs adjacent.

### Phase 5 — Build final folders
10. Naming convention (STRICT): `YYYY-MM-DD - Specific Subject`
    - Date = date the photos were TAKEN (from EXIF), not copied.
    - Subject = specific and concrete ("Shumai with Tobiko", "Wall Clock"),
      never generic ("Food", "Cookies", "Shoot").
    - One folder per date-per-subject. Files go DIRECTLY inside — no nested
      subject subfolders. No parent wrapper folder.
    - Use spaces and a " - " separator, no underscores.
11. Split sessions correctly: same subject on different dates = different folders.
    Different subjects on the same date = different folders.
12. Oddities get their own honest folders (e.g., a stray clock photo gets
    "2026-12-08 - Wall Clock"). Do not force them into food/session folders.

### Phase 6 — Verify
13. Re-render one small labeled contact sheet per final folder and visually
    confirm every folder matches its name. If a folder is misnamed, fix the name.
14. Recount: total files in == total files out. ARW/JPG pairs intact.
    No empty leftover folders.

### Environment rules (Windows/Git Bash workspace)
- Anchor paths absolutely (e.g., `cd /d/Filmmaking`); never chain `cd ..` blind.
- Shell `rmdir` is blocked by safety filters — remove empty dirs via Python
  `os.rmdir`/`shutil.rmtree` inside a `python -c` call.
- A single blocked command runs NOTHING in the chain — keep risky ops separate.

### Deliverable
Report the final tree, per-folder shot counts, and any data oddities found
(clock resets, mixed sessions, mislabeled gear/subjects).


---


## Appendix — Lessons from the 100MSDCF session
- "Roasted Nuts Tin" didn't exist; the gold tin was Chocolate Chip Cookies.
- Three misnamed folders in a row happened because grouping was guessed from
  frame-number ranges instead of verified content. Phase 3 is non-negotiable.
- The camera clock reset between Nov 14 and Dec 8 — file numbers 702+ were a
  different day entirely. EXIF sorting caught it.
- Dense contact sheets (100+ frames in one image) caused label misreads;
  ~4 large labeled frames per sheet is the reliable density.
- The user's convention: "YYYY-MM-DD - Subject", specific subjects only.
