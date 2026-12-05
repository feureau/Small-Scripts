# Create a parametric 3D cookie toolset

Use the design brief below to build a printable cookie toolset. Take it from artwork through CAD, export and digital validation. Reuse the generator in `F:\3D\cookie-tooling` when available. Read its README, engineering specification and example configuration before editing. Use Gingerbread Man V05 as a working example. Give the new design its own inputs, configuration and outputs.

## Design brief

Fill in as much as you know. A short concept and one target dimension are enough to start designing artwork.

- **Design name and revision** —
- **Artwork or concept** — attach a master SVG, reference image, sketch or description.
- **Finished cookie size** — specify width or height in mm and which contour it measures. Preserve the aspect ratio unless instructed otherwise.
- **Tools and decorations** — identify the outer cut, impressed details and any shapes cut from contrasting dough. Specify which way lettering or asymmetric details should read on the finished cookie.
- **Dough and impressions** — base dough thickness, inlay thickness, desired impression depths, and whether an insert should sit flush or proud.
- **Printer and overrides** — nozzle diameter, layer height, known fit compensation, or other manufacturing constraints.

## Prepare the artwork

1. Inspect the supplied files. Use the master SVG as the dimensional authority when provided. Measure its openings and clearances directly. If the brief conflicts with the measured scale, resolve the intended dimension before building.
2. For a concept or raster reference, create a dimensioned vector master and a face-on preview. Record which outlines and relief levels you inferred. Keep the original asset alongside any derived SVG. If converting curves to polygons, document the chord tolerance and measure the resulting outline error.
3. Follow the generator’s input contract. Use millimetres at 1:1 scale, named tool groups, closed absolute M/L/Z paths and even-odd fill. Give each cutter an outer loop and an inner opening. Put each embosser region in a supported layer with exact start and end Z metadata. Map each inlay cutter to the boss that forms its pocket. Remove display translations for assembly. For text or asymmetric art, verify the mirrored dough impression in a preview.

## Engineer the tools

- Preserve the inner cutting profile through the entire blade height. Build the wall, taper and grip rim outward. Keep the inlay cutters open at the back for release.
- Build the embosser as one solid comprising the backing, relief, guide and rear stop flange. Derive the stop from the intended dough thickness. With the cutter seated, the backing face height equals base dough thickness plus backing gap. The rim contact height minus that face height gives the stop-to-face distance. Subtract backing thickness to obtain guide length. Each impression depth equals its projection beyond the backing face minus the backing gap.
- Choose dimensions for the new design. For a similar small FDM prototype, V05 provides a starting point of a 1.2 mm cutter wall, 0.6 mm cutting edge, 0.45 mm guide clearance per side and 0.15 mm insert clearance per side. Treat those as prototype defaults. Record the actual settings, including whether offsets apply per side or across the full width.
- Use vector regions to construct CAD solids. Keep manufacturing dimensions configurable. Arrange cutters rim-down and the embosser rear-flange-down for printing. Explain the operating sequence if the contrasting piece needs pre-stamping.

## Verify and deliver

1. Measure the source geometry and the exported tool openings. Check relief containment, minimum boundary clearances, blade width along the taper, and the stop height. Check the assembled guide, flange and cutter at the seated position and at intermediate positions through the stroke.
2. Reopen each STEP and STL. Verify one connected solid per intended tool, positive volume, watertight manifold meshes, consistent winding and self-intersection checks. Slice the exported geometry using the supplied printer profile or a documented generic profile. Inspect actual extrusion paths at the cutting edge and smallest details.
3. Save individual STL and STEP files, a combined STEP, a bed-oriented 3MF when supported, a toolset preview and a seated cross-section. Include the source SVG, design config, rebuild command, and a validation report with measured results and any failed or unperformed checks. Keep prior designs reproducible.
4. In the final response, link the print plate, individual tools, preview and report. State the assumptions that affect fit or use. Distinguish CAD and slicer results from observations that require a physical print or dough trial.

## Example brief

Create a 55 mm tall mitten cookie with a ribbed cuff and a contrasting star insert. Use 5 mm base dough and a 1.5 mm star insert that sits flush. The thumb should point left on the finished cookie. Design the vector master from this description and use a 0.4 mm nozzle for the slicer check.
