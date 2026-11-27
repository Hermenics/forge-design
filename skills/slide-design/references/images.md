# Images and assets

Use this when a deck needs photographs, screenshots, illustrations, icons, logos, maps, or other visual assets. The right source and crop depend on the actual authoring and export tools available in the current runtime.

## Decide whether an image helps

- Give each asset a job: establish place or mood, show a real product or process, explain a visual fact, or provide evidence. Do not add images just to fill empty space.
- A small number of well-chosen photos can work on covers, section openers, statements, or human-context slides. Prefer charts for quantities, diagrams for relationships, and screenshots for interface evidence; do not use unrelated photography behind them.
- Do not generate image assets unless the user explicitly requests generated imagery; visual usefulness alone is not permission. For other sources, use a photo library or remote asset only when the current runtime actually provides it and the brief permits it. Prefer user-supplied brand and project assets. If no suitable asset is available, omit it or use a clearly identified placeholder when the brief requires one; never invent a path, source, or successful upload.

## Keep the image truthful

- Do not present generated or illustrative imagery as a specific customer, employee, product, event, location, or result. If the brief depends on a real subject, use an authorized source or request the needed asset.
- Keep logos and supplied product imagery faithful. Preserve any required source credit or attribution.
- Write concise alternative text for meaningful images when the format supports it. Purely decorative assets should not be announced as evidence.

## Compose and place

- Match image orientation and aspect ratio to the box. Crop photographs around the subject; fit screenshots, diagrams, maps, and documents without distortion or loss of essential content.
- Check the subject's position before placing text. Put overlaid copy on a consistent, high-contrast scrim or panel when the image alone does not provide a quiet, readable area.
- Keep image captions, labels, chart values, and other meaning-bearing text as real text. Do not bake slide titles or data labels into a generated image.
- Use images at sufficient resolution for the exported slide size and inspect their crop, contrast, and legibility after export.

## Preserve editability and export behavior

- A placed photo or raster illustration remains an image object; users can usually move, crop, replace, or resize it, but cannot edit its pictured contents as slide elements.
- A PowerPoint picture object records package representation, not asset provenance. Report an image as model-generated only when its origin is observable or otherwise established; do not infer generation from `p:pic` alone.
- Keep diagrams as native shapes and connectors, and charts and tables as native objects when the user needs to edit their structure or data. An SVG may remain one picture or be rasterized by a particular exporter; verify the exported object type instead of assuming.
- Keep image assets separate from their titles, labels, captions, and data. When an image must stand in for an editable object, state the exact loss and offer a supported alternative before delivery.
- Check for missing assets or unresolved placeholders in the final file. If a source, upload, or export fails, do not silently replace it with a different visual.
