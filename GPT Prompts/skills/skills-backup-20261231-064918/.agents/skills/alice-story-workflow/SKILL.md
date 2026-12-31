---
name: alice-story-workflow
description: Use when writing or editing any scene/section of the Alice growth story.
  Ensures the story bible is consulted and updated, reference datasets are queried,
  and scale/logistics consistency is maintained.
---

# Alice Story Workflow

This project is a story about Alice, a 24-year-old woman stagnant at 100 cm (3'3") who slowly grows to 9 ft. Every scene must respect her current physical scale.

## Before writing any section
1. Read `story_bible.md` in full. Key sections: Protagonist Profile, Growth Log, Stylistic Guidelines, Character Names/Profiles, Writing Workflow, Reference Materials, Scale & Logistics Tracker, Aspirational Items.
2. Establish the scene's height milestone (metric + imperial in brackets).
3. Consult references before writing details:
   - Clothing: query `references/met_costume_institute.csv` (31,927 Costume Institute records: Title, Object Date, Artist Display Name, Medium, etc.) with pandas for authentic period-accurate garment details. Prefer real dataset facts over invented ones.
   - Wonderland quotes: grep `references/alice_in_wonderland.txt` before adapting any line.
4. Plan scale interactions: what must she reach, what furniture/doors/counters affect her, what will strangers assume? Any object she wears or interacts with must be sized for her current height.
5. Every garment mentioned needs an origin (when/where/how acquired at her size).

## While writing
- No em dashes. No AI-ish phrasing or list-like prose. Grounded, sensory-focused melancholy.
- Weave in an adapted Wonderland quote or logic where the moment fits.
- Measurements always metric with imperial in brackets.

## After writing (same turn)
1. Update `story_bible.md`: Growth Log row, Scale & Logistics Tracker row (wearing vs. aspirational items distinguished), Aspirational Items if relevant, Character Profiles for any new characters.
2. Consistency check: re-read the new section against the bible for contradictions in height, wardrobe, names, and timeline.
3. All character names must trace back to Alice in Wonderland.
