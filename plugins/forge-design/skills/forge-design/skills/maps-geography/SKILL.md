---
name: maps-geography
description: "Accurate maps from real geo data — use for any map, or whenever geography would make a good graphic for a deliverable"
metadata:
  original-user-invocable: "true"
---

Before using this recipe, read the [parent skill](../../SKILL.md),
[runtime compatibility](../../references/runtime-compatibility.md), and
[stack selection and adaptation](../../references/stacks.md) unless already
loaded. Resolve bundled resources relative to the parent skill. Stack selection
has precedence in every target, including browser frameworks. Use the original
browser/host recipe only where its renderer, tooling and host assumptions match;
HTML, React, CSS, CDN and host-tool requirements are conditional. Keep the
medium-specific design and behavior guidance in the selected implementation.

# Maps & geography

## Stack selection

Render real geographic data through the target's map/chart renderer. Existing
web frameworks use their installed map libraries and lifecycle instead of a
compulsory standalone HTML entrypoint or CDN tags. Native/mobile/desktop targets
use the project's map SDK or geometry renderer with appropriate gestures and
permissions. Keep real boundaries, coordinate/projection correctness, labels,
data provenance and required attribution. For static exports, use an actually
exportable map/geometry representation; do not assume live tiles can be captured
or redistributed. The pinned scripts below belong to the standalone browser path.

## Check placement and export

Confirm coordinate order, units, orientation and projection parameters before
plotting. Compare at least two known positions and their relative spacing with
an independent calculation or trusted reference. Inspect labels near the bounds
at the smallest requested size and open any exported asset on its own. Keep
the source and required credit visible in the export. A point-only brief can
use a labelled coordinate grid without inventing geographic outlines.

## Original browser / host recipe

Geographic maps are data problems, not drawings: never freehand country outlines, coastlines, or street layouts — hand-drawn geography is reliably wrong, and users notice. Load real geometry and render it.

For a compatible host that restricts script placement, put interactive
browser maps in ordinary HTML so scripts can mount after the map container.
Static exports can render supplied geographic data directly to SVG without
client-side JavaScript. Verify the actual output in the requested viewer.

For static browser maps, D3-Geo with TopoJSON is one available route for rendering real geometry. When choosing it, the following pinned source and tags are the compatible host recipe; other stacks should use their existing renderer or data source:

<script src="https://unpkg.com/d3@7.9.0/dist/d3.min.js" integrity="sha384-CjloA8y00+1SDAUkjs099PVfnY2KmDC2BZnws9kh8D/lX1s46w6EPhpXdqMfjK6i" crossorigin="anonymous"></script>
<script src="https://unpkg.com/topojson-client@3.1.0/dist/topojson-client.min.js" integrity="sha384-Ukv1p/xTma6P4/2bY5KzWBw+ydSpXmhCMtyciIQVDJ1RmOxtCYNMF1uXT9T63H67" crossorigin="anonymous"></script>

Inline SVG from D3 exports cleanly to PNG and PDF. For any renderer, verify the requested export and its data-source terms rather than assuming live tiles can be captured or redistributed.

For an interactive street map in this host, Leaflet with OpenStreetMap tiles is one available route. If you select it, use the compatible tags below (the stylesheet is required for this Leaflet version):

<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" integrity="sha384-sHL9NAb7lN7rfvG5lfHpm643Xkcjzp4jFvuavGOndn6pjVqS6ny56CAt3nsEVT4H" crossorigin="anonymous">
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" integrity="sha384-cxOPjt7s7Iz04uaHJceBmS+qpjv2JkIHNVcuOrM+YHwZOmJGBXI00mdUXEq65HTH" crossorigin="anonymous"></script>

Create the map with L.map(...) and L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { attribution: '© OpenStreetMap contributors' }). The attribution string is OpenStreetMap's license requirement — never omit it.
