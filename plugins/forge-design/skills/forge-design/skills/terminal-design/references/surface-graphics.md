# Surface graphics: drawing light and form in terminal cells

Use this reference for fine Unicode artwork, volumetric marks, lighting or
continuous shape morphs. It is not a requirement for ordinary CLI output.
Pair it with [studio](studio.md) for art direction and [motion](motion.md) for
interaction. Search sections: representation, Braille, geometry, SDF, normals,
projection, lighting, sampling, timing, verification.

## Select the representation deliberately

| Intended look | Representation | Principal limitation |
| --- | --- | --- |
| Hand-drawn character or wordmark | Authored ASCII/Unicode poses | Coarse geometry; needs distinct compact drawings |
| Fine contours or stippled surface | Braille subcell bitmap | One foreground color per cell; font-dependent dots |
| Dense graphic or low-resolution pixels | Half-block or block cells | Different density and aspect ratio than Braille |
| Raised emblem or carved mark | Mesh or sampled implicit surface plus depth | More computation; thin features can disappear |
| Fluid contour transformation | Interpolated scalar fields or paired paths | Topology changes can collapse holes |

Keep a richer representation when the brief requires it. An ASCII fallback does
not replace the primary work in a capable terminal. Conversely, detail is not
automatically better: choose the representation by silhouette, texture and scale.
Do not install a graphics stack just to avoid using the renderer already present.

## Braille is a grid of subcell marks

Unicode Braille Patterns occupy U+2800–U+28FF. For graphics, a cell offers a
2-column × 4-row pattern. Dot positions and bit masks are:

```text
position       bit value
 1 4              1   8
 2 5              2  16
 3 6              4  32
 7 8             64 128
```

For local coordinates (x,y), use `bits[y][x]` from
`[[1,8],[2,16],[4,32],[64,128]]`; OR occupied bits, then encode
`chr(0x2800 + mask)`. All eight dots yield U+28FF, not an opaque rectangle.
Use an ordinary space for an empty graphics cell when appropriate. These are
graphics, not meaningful Braille language; provide a plain-text alternative.

For C columns and R rows, the sampling grid is 2C × 4R. If physical cell width
is cw and height ch, dot pitches are cw/2 and ch/4. Choose world-coordinate
mapping from those pitches; with ch ≈ 2cw, pitches are approximately equal.
Do not correct cell aspect twice. If the font is unknown, declare the assumed
ratio, keep it configurable where the project permits, and inspect circles and
the narrowest contour in the actual renderer. Terminal glyph coverage and
spacing must be checked; code-point support alone does not verify appearance.

## Build the silhouette and its holes

Use original analytic primitives, provided vector paths, or a real asset loader.
Normalize geometry into a shared center and scale without stretching each axis
independently. Track occupied bounds including rotation and thickness.
Preserve path winding/fill rules and holes: a logo's internal cutouts often carry
more identity than its outline. Do not add an ad hoc partial SVG parser for
arbitrary user input; use existing tested loaders or explicitly restricted data.

A signed distance function (SDF) stores distance to a contour, signed by inside
versus outside. This reference uses **negative inside** throughout:

- Circle: `d(p) = length(p-center) - radius`.
- Union: `min(dA,dB)`; intersection: `max(dA,dB)`.
- Subtract B from A: `max(dA,-dB)`.
- Ring: `abs(length(p-center)-radius) - halfWidth`.

These primitive/composition formulas can be derived from the distance and set
definitions. Composed fields need not be exact Euclidean distance everywhere.
For image/vector fields, use a tested distance transform where available; keep
all fields in the same units and coordinate frame. Cache static geometry.

For a planar field d and slab half-depth h, a simple extruded implicit surface
is `max(d, abs(z)-h)`. That intersection is adequate for occupancy, but not an
exact distance outside both constraints; do not use its value as an exact
sphere-tracing step without an appropriate bound. Add bevels only with a known
construction, e.g. a rounded-box primitive or mesh chamfer. Thin holes can close
when rounding: inspect the resulting silhouette before animating it.

## Morph fields without pretending they preserve topology

For aligned fields and eased weight u, use `d = (1-u)*dA + u*dB` and render the
inside region d <= 0. This is continuous scalar blending; it does not guarantee
volume preservation, a valid distance metric, or identifiable intermediate
shapes. Choose this when fluid contour change serves the concept.

Watch the halfway pose: unrelated shapes can shrink into a blob or lose holes.
Align centers, scale and meaningful anchors before blending. If the midpoint
fails, use a deliberate bridge, separate components, or paired contours instead.
Do not “repair” the transition by making it too fast to see. Hold the final
shapes long enough for recognition and preserve authored endpoints.

An original construction exercise: a carved crescent medal unfolds into a
four-point star. Use circle subtraction for the crescent; build the star from
an original polygon or analytic shape. Decide what carries across the change
(center, rim light or one protected void). This is a method exercise, not a
mandatory subject or a substitute for the user's artwork.

## Give a surface volume

Choose a coherent pipeline:

1. Obtain object-space surface samples or triangles with positions and normals.
2. Rotate both positions and normals. Transform normals correctly if nonuniform
   scale is introduced; renormalize them before shading.
3. Project into the subcell grid. Orthographic projection can be clearer for
   small icons; perspective needs a camera distance and near-plane policy.
4. Resolve front/back visibility with a depth buffer or the existing renderer.
5. Shade visible samples; pack occupancy and color into terminal cells.

For an implicit field F, estimate the outward normal with central differences:
`g.x = F(p+[e,0,0])-F(p-[e,0,0])`, similarly for y and z, then normalize g.
Select e relative to object/grid units. A near-zero gradient needs a fallback
normal or exclusion, not division by zero. Keep the sign convention consistent.

For perspective, with camera at positive z looking toward the origin, a simple
mapping uses `scale=f/(cameraZ-z)`, `screenX=cx+x*scale`, `screenY=cy-y*scale`.
Clip points with `cameraZ-z <= near`. Pick one depth convention and document it;
with this camera, larger z is closer. Reset depth for every frame. Samples on
the far face must not overwrite the near face or fill a carved hole.
That point rejection applies to independent samples. Connected triangles must
be clipped against the near plane in camera space: retain the visible polygon,
generate edge/plane intersections, interpolate attributes and triangulate before
perspective division. Dropping one vertex does not correctly clip a triangle.

## Art-direct the light and material

Choose material by the brief: matte clay, satin enamel, polished metal or a
flat graphic have different highlight widths. Begin with one key light, a quiet
fill and an optional rim. Do not scatter independent colored highlights.
Diffuse intensity is `max(dot(normal, lightDirection),0)` with normalized vectors.
Use a single shading space, e.g. world space after object rotation. For positional
lights, `L=normalize(lightPosition-p)` points from the surface toward the light;
`V=normalize(cameraPosition-p)` points toward the viewer. A directional-light
vector must have the same surface-to-light sense. Keep world-fixed lighting
fixed as the object turns; object-attached lighting is a different artistic choice.
An optional specular term can use `H=normalize(L+V)` only if its length exceeds
an epsilon; otherwise use zero specular. For this opaque-surface model, also
disable specular when N·L <= 0 or N·V <= 0. Raising
`max(dot(normal,halfVector),0)` to a larger exponent narrows the highlight.
This is an illustrative shading model, not physically calibrated material.

| Purpose | Example on dark #0F1425 | Artistic function |
| --- | --- | --- |
| Shadow | #344769 | Cool mass; does not compete with the lit edge |
| Midtone | #4C769F | Separates shadow from the main light |
| Key | #D2DDEB | Describes the surface facing the light |
| Rim | #5BC4D8 | Isolates selected edges, not every contour |
| Highlight | #FFF4DA | Small warm accents suggesting polish |

This is an example material palette, not UI status colors or accessible body
text. Use readable controls from the color reference. For light backgrounds,
design a separate darker shading range; simply adding white highlights can
erase the object. Unknown backgrounds require a theme-aware neutral fallback.
Do not claim a contrast certificate for a rendered material from a few hex pairs.
Operate interpolation/blending in linear-light RGB where practical, then encode
to sRGB; naive encoded-RGB blending can darken the midpoint. Treat intentional
stylized blends as artistic choices and inspect them.

## Sample, pack and stabilize

One terminal cell has one foreground color, even when its eight dots describe
multiple surfaces. Choose a representative color deliberately (e.g. coverage-
weighted average of visible sample colors); expect highlights to merge. Avoid
using the brightest sample for every cell, which makes single dots dominate.
Reduce color changes or quantize to a tested palette if terminal throughput is
the bottleneck. Quantization is not contrast-preserving by definition.

Dense geometric samples can produce holes or collisions after projection.
Supersample coverage or rasterize triangles when available. Keep spatial noise
deterministic and object-anchored if the artistic brief warrants texture; random
noise regenerated per frame shimmers. Avoid temporal dithering for decoration.
Prevent edge sparkle by inspecting slow-motion and quarter-turn frames.

## Choreograph and measure

Decide when the surface turns, when the silhouette changes and where it settles.
Changing shape while edge-on can conceal a seam, but do not make recognition
depend on that trick. Quintic easing `6u^5-15u^4+10u^3` has zero first and second
derivatives at both endpoints; choose it when soft acceleration is desired,
not automatically for every action. Keep input latency independent of graphics.

Precompute static fields, topology and palette tables. Bound the rendered region
and sample count. Measure frame time, output bytes and idle updates at intended
and compact sizes. At 20 fps the nominal frame budget is 50 ms; target headroom
rather than spending it all. Lower geometric complexity before blocking input.
Use elapsed visible time, pause when hidden if appropriate, and stop redraws at
rest. Never increase detail until the pose and interaction already work.

## Inspect actual outputs

Check endpoints, midpoint, quarter turns and the largest swept bounds. Inspect
holes, normals, depth ordering, contour stability and light consistency in the
running terminal. Capture normal and compact sizes, supported color modes and
static/no-color fallbacks. Keep an ASCII fallback distinct from the primary
Braille version. If space cannot preserve identity, use an authored compact mark
or static rendition rather than cropping essential geometry.

Test packing: upper-left dot → U+2801, upper-right → U+2808, lower-left →
U+2840, lower-right → U+2880, full mask → U+28FF. Test rotation bounds, finite
normals and near-plane handling. These tests catch math errors, not beauty.

## Primary references and scope

[Unicode Braille chart](https://www.unicode.org/charts/PDF/U2800.pdf) defines
the pattern encoding; glyph appearance varies by font.

[Codex animation source](https://github.com/openai/codex/tree/main/codex-rs/tui/src/empty_state_animation)
is a concrete reference inspected for this recipe: its geometry caches two
signed fields; its renderer blends them, projects surface/depth samples and
packs Braille cells; lighting separates key, fill, rim and gloss. It uses a
positive-inside field convention, unlike the negative-inside examples above.
The artistic lesson is a coordinated geometry/material/time pipeline, not an
instruction to copy the marks, timings, source or palette. File structure and
product behavior can change; verify when using it as a current implementation.
