# Create a parametric 3D cookie toolset

Use the brief and design rules below to build and verify the complete toolset for this cookie. Start from the attached artwork or concept and carry the design through CAD, export and digital validation using the tools available in this chat. Use the defaults where the brief leaves a routine choice open and record the assumptions in your handoff.

## My cookie brief

Fill in the artwork and one target dimension. Add any other details you already know.

- **Artwork or concept** — [Attach an image, sketch or SVG, or describe the cookie.]
- **Target finished size** — [Enter the width or height in mm.]
- **Optional overrides** — [Name, dough colours and thicknesses, inlays or overlays, desired relief, and printer or tooling preferences.]


## Design brief for each cookie

Gather or record these inputs before making the tools.

- Name, revision, finished width or height in millimetres, and the source artwork or a description. If only one dimension is given, preserve the artwork's proportions.
- The finished view, including which way text and asymmetric features should read. Mark the outline, each colour boundary, and which details should read as raised or recessed in the cookie.
- The thickness of each dough layer, whether each colour sits on top, in a pocket or edge-to-edge, and the intended impression depths. Typical test values are 5 mm base dough and 1.5 mm contrast dough.
- The requested cutters, embossers, handles, pushers or stop mechanism. Record the printer, nozzle, material and print sequence if known.
- If the brief leaves a routine detail open, use the applicable defaults in this guide and disclose the assumption. For a raster image or sketch, create a clean editable vector master and preview. Interpret the intended shapes without tracing shadows or crumb texture. Record any dimension or feature inferred from the image.

## Artwork and CAD workflow

1. Use millimetres at 1:1. Keep the supplied artwork intact and put adjustments in a derived master. Use closed, filled vector regions for cutter openings, colour pieces and relief. Check for self-crossings, broken contours, holes, disconnected pieces and overlaps. Keep mating shapes in one local coordinate frame.
2. Draw the **finished-cookie face first**. A projection on the stamp produces a recess in the dough. A hollow on the stamp can produce a raised detail if dough fills it. Apply the transfer mirror once when converting to tool-face artwork. Verify text and asymmetric features in a finished-cookie preview and check how the tool must be held for transfer.
3. For a combined manufacturing SVG, set the width and height in mm with a matching 1:1 viewBox. Give each cutter and embosser a unique named group. Arrange groups using top-level layout translations and remove those translations to recover assembly coordinates. A cutter can use an even-odd compound path for the annulus. Polygonal profiles can use absolute M/L/Z commands. When converting curves to polygons, pick and report a chord tolerance and check the resulting contour. Organize embosser backing and relief as explicit planar regions with start and end Z values in mm. Use vector geometry and exact Z values for CAD. An optional grayscale preview can encode height on a fixed 0–6.5 mm range.
4. Build solids with an available CAD kernel such as OpenCascade through build123d or CadQuery. For cutters, offset the profiles geometrically, extrude the rims and straight sections, and loft the blade taper. For stamps, build the backing and raised regions as one connected solid. Blend relief roots with sloped surfaces between the expanded footprint and the working stroke. Model carving recesses, raised artwork and transfer previews from the same geometry.
5. Make the shapes, clearances, heights, chamfers and print assumptions configurable. Save the derived SVG or other editable profiles, configuration and build script alongside the project. The build instructions must name the dependencies, versions, input and output paths, and commands to reproduce the result from a clean environment.

## Tool geometry defaults

| Feature | Starting point for small cookie tools |
|---|---|
| Main cutter | 15 mm high, 1.6 mm structural wall, 0.6 mm blade edge, 3 mm external taper, 3 mm grip height. Start with 3.2 mm total grip offset measured outward from the opening. |
| Small colour cutter | 10 mm high, 1.6 mm structural wall, 0.6 mm edge, 2 mm external taper, 3 mm grip height. Start with 3.2 mm total grip offset from the opening. Keep the back open for release. |
| Lipless stamp | Flat back for a separate glue-on handle. Reindeer uses a 3 mm backing, 3 mm relief projection and about 0.70 mm sliding clearance per side for the small tool. Check the backing and handle footprint through the cutter at the intended pressing depth and throughout removal. |
| Fixed-stop stamp | Use when repeatable depth matters. A 4 mm backing and approximately 0.45 mm guide clearance per side worked as a digital starting point on the original small tools. Add a rear flange that seats positively on the cutter rim. Calculate the stop separately for each thickness and relief depth. |
| Coloured inlay | Start with 0.15 mm pocket clearance per side, measured from the insert cutter opening. Enlarge the boss by that offset with the same centre and shape. Check the pocket, boss root and tip against adjacent details. |
| Pusher | Add a flat-faced pusher when a small piece is hard to release. Reindeer used about 0.55 mm per-side clearance and a 13 mm shaft through a 10 mm cutter. Verify the whole stroke and grip transition. |

Keep the cutter's inner profile vertical. On revisions, apply reinforcement outward so the original stamp, insert and pusher still fit. Check the bore through the grip, straight wall and blade. When enlarging artwork, scale the shared XY contours and rebuild walls, grip, clearances, backing and relief at their specified dimensions. Build the edge taper and grip outward from it. Orient the cutter rim-down for printing. Place the flat back of the stamp on the bed with the relief facing up. Check the handle's glue footprint against the flat backing and the available clearance during use.

For a fixed stop, define the cutter height above the work surface as H, dough thickness as T, relief projection beyond the backing face as P and target impression depth as D. The backing-to-dough gap is P − D. The seated backing face is T + (P − D) above the work surface. The stop underside to backing face distance is H − T − (P − D). Remaining dough under the deepest point is T − D. Measure the actual assembly section to verify these dimensions. A lipless stamp leaves depth under hand control.

## Raised embossing walls and chamfers

- Default to **solid 1.6 mm raised embosser walls** for the 0.4 mm nozzle and 0.20 mm layer profile. Measure the full structural stroke above the root chamfer and below any blade taper. Record tip width separately. Keep the shape of a dimensioned insert boss tied to the insert cutter. Verify continuous, touching extrusion paths across the narrowest working sections in the slicer. Document any artwork that needs a narrower stroke and check its toolpaths.
- Chamfer the exposed inside junction between raised detail and backing to give dough less of a square corner to collect in. Start with a **0.35 mm horizontal run and 0.70 mm vertical rise**. When a larger transition is wanted, the later small Reindeer used up to **0.60 mm run and 1.30 mm rise**. Taper the run locally where roots crowd the backing edge or another feature. Keep the face geometry and impression height explicit.
- Measure spacing at both the stamping face and the widest part of the chamfer. Keep **at least 2.0 mm between the Reindeer smile and lower muzzle at the chamfer root**. Use 2.0 mm as a starting target for comparable adjacent grooves. Keep the Reindeer smile centred edge-to-edge between the nose pocket wall and lower muzzle unless the brief changes that composition. Move local features or taper the chamfer if the wider strokes crowd each other. Check that roots stay inside the backing and that the relief remains accessible for cleaning.

- Use a blade profile on decorative walls when a crisp score is requested. Santa uses a centred taper of 0.50 mm per side over the final 1.50 mm of relief, giving a nominal 0.60 mm land on a 1.60 mm stroke. Verify narrow tips, continuity and surviving groove joins in the slice. Keep inlay bosses smooth and flat, with their footprint set by the matching insert. Preserve approved junctions between grooves and bosses. Inspect them for release in dough.

## Colour construction examples

### Recessed inlay — Gingerbread and Reindeer

Cut a continuous base. A positive boss on the main stamp makes the pocket at the same time as the other impressions. A separate cutter makes the coloured piece from a thinner dough sheet. Seat it after pressing the base. For a nominally flush piece, target a recess as deep as the insert thickness. An insert with decorative detail can be stamped on a supported surface before seating.

- **Gingerbread:** The bow sits in a recessed pocket. On 5 mm dough, the original 15 mm cutter and fixed stop put the backing face 5.3 mm above the work surface. Projections of 1.0, 1.8 and 2.5 mm yielded modelled impressions of 0.7, 1.5 and 2.2 mm respectively. The bow piece was 1.5 mm thick. The later lipless set has a main cutter, embosser, separate handle, bow cutter and pusher.
- **45 mm Reindeer:** The complete set has a caramel cutter, lipless embosser with an oval nose boss, glue-on handle, red nose cutter and pusher. The nose cutter opening is approximately 7.30 × 4.90 mm. The boss provides 0.15 mm clearance per side. Press approximately 1.5 mm into a 5 mm base and seat the 1.5 mm nose. The backing is 3 mm thick and the raised detail projects 3 mm. Revision 07 digitally measured a centred smile with 2.59 mm to each neighbour at the stamping face and 2.02 mm at each root. Its 1.14 mm smile predates the 1.6 mm default.

- **60 mm Santa:** Three cutters use 1.6 mm walls, 3.2 mm grip offsets and 0.6 mm edges. The lipless body stamp has a 3 mm backing, 3 mm decorative relief with blade-profile tips, and smooth 3.5 mm cap and nose bosses. On 5 mm dough, target 1.5 mm pockets and 1.0 mm facial impressions. Use a visual reference 5 mm above the glue plane against the 15 mm cutter rim. The cap and nose have matched cutters and pushers.
- **65 mm Snowman:** R05 uses 1.5 mm hat and scarf pockets in a continuous 5 mm body. The 3.8 mm bosses and 3 mm facial relief yield 1.5 mm pockets and 0.7 mm facial impressions. About 1.4 mm of vanilla remains at the narrowest outside rim. The inserts have their own cutters, lipless stamps and handles. Stamp the pieces before seating. Wide bosses can displace enough dough to raise edges, so verify floor thickness, fill and release on a test piece.
- **45 mm Royal Hussar Nutcracker:** Use the base stamp for the face, boots and smooth hat and jacket pockets. Cut and emboss each 1.5 mm coloured insert inside its matching cutter before seating it. Each insert has its own lipless embosser and handle. Preserve the approved artwork when the nominal 1.6 mm stroke would crowd small motifs, and verify the narrower strokes in the slicer.

### Overlays — Snowman R04

Cut the continuous 5 mm vanilla base. Cut the cocoa hat and red scarf separately from 1.5 mm dough. Stamp each piece with its own matched embosser, then place the overlays on the base before baking. The whole base supports both overlays. Align shared exposed edges and check that the two overlays have no unintended overlap. The fixed-stop fixture used 1 mm positive relief, a 0.7 mm impression on the base and 0.4 mm on the thin overlays. The lipless set uses three cutters, three embossers and three separate handles.

### Edge-to-edge colour — Christmas Tree

Cut a 3.5 mm green backing sheet and prepare a 1.5 mm top sheet. Replace the star and pot regions in the green top sheet with matching yellow and terracotta pieces. Extend the coloured pieces slightly beyond the final silhouette, place the top sheet on the backing, and cut the complete outline through both layers. Stamp the assembled sheet. The coloured regions reach the top perimeter and the lower sidewall shows the green backing. The later set uses a main cutter, sculpted stamp, handle, two colour cutters and two pushers. Verify the finished pattern and colour seams in a preview.

## OrcaSlicer setup and verification

Use the saved Anycubic Vyper ABS+ setup as the default for new cookie-tooling projects. Select the machine preset `Anycubic Vyper 0.4 nozzle - Absolute Extrusion`, the process preset `0.20mm Standard @Anycubic Vyper - ABS+ Adhesion`, and the filament preset `Cold White ABS+ - Vyper 240C`. Use these named presets when starting from an older 3MF and verify the effective values before slicing.

| Setting | ABS+ default |
|---|---|
| Print sequence and clearance | **By object**, **65 mm** extruder clearance on this Vyper preset |
| Nozzle and layer heights | **0.4 mm** nozzle, **0.20 mm** nominal layers, **0.24 mm** first layer |
| Brim | **Outer brim only**, **8 mm** width and **0.10 mm** brim-object gap from the saved ABS+ Adhesion preset. |
| Raft | **0 layers**. |
| Support | Regular support off. Support Top Z Distance is **0.20 mm**. |
| First-layer movement | **20 mm/s** first-layer speed and **20 mm/s** first-layer infill speed |
| Elephant-foot compensation | **0 mm** |
| Temperature on High Temp Plate | **240 °C nozzle and 105 °C bed** on the first and later layers |
| Walls and infill | Arachne, 3 walls, **15%** process infill |

Resolve inherited settings and preserve the effective process values when packaging the project. When a reference project is open, use OrcaSlicer MCP get_status and get_config to read the active preset and project edits. If the bridge is unavailable, report that limitation and distinguish saved values from live settings. Check the sliced G-code or exported project to confirm settings survived packaging. Use 0.20 mm nominal layers with this preset unless the project specifies a verified override.

- Set **100% infill on the embosser** as an object override. In Preview, check solid internal fill, continuous paths across the smallest raised details and blade edges, and a continuous exterior brim with clear cutter openings. If there are unfilled slivers, compare Apply gap fill Everywhere while holding other settings fixed.
- Print a first-layer test on a clean plate. If a part lifts, check first-layer contact and drafts, then widen its brim to 10 mm. If the brim separates from the part during printing, try a 0.05 mm gap on that part. If the brim sticks to the bed, let the plate cool fully before removal.
- Arrange and slice again after geometry, brim, or spacing changes. Check clearance in By object mode and split across plates if needed. Use the actual machine clearance and appropriate plate temperature if the hardware changes. Save the print project and generate G-code from the settings verified for that project.

## Deliver and verify

1. Check source dimensions and placement, cutter opening through the taper, blade width, stamp and pusher travel, stop contact where applicable, minimum clearances at tips and roots, overlay support and the intended dough transfer.
2. Export separate STL and STEP for each physical tool. Reopen STEP to check each part is one valid connected solid. Check STL closure, positive volume, winding, connected components and self-intersections. Inspect actual toolpaths in the current slicer when available and report checks that could not be run.
3. Deliver a combined STEP, a finished-cookie preview, a cross-section, measured validation results and a rebuild command. When supported, package every cutter, stamp, handle and pusher in one bed-oriented Orca 3MF. Group matching parts on plates as clearance allows. Mark digital validation separately from physical print fit, dough release, food-contact suitability, and baking behaviour.
4. Keep releases chronological. Put original artwork and briefs in inputs and docs. Use zero-padded folders such as releases/01-original and releases/02-thicker-relief. Put sizes under the matching revision. Use revision numbers in 3MF and G-code filenames, keep slices in print-jobs, and maintain a chronological README with the latest verified release, exact slicer project and any replacement-only parts.
