# Print production

## make-a-doc

Create a flowing HTML A4 equipment register using doc-page. Headline "Instrument register". Include a single long table of exactly 72 items in ID order F-001 through F-072 with column names "Instrument", "Bay", "Status". Assign Bay A, B, C cyclically starting at A, every sixth item is "Service", the rest "Ready". Print a proof.pdf using Chrome. Table headings must repeat on each page containing records, with no split rows or blank pages.

## save-as-pdf

Create source index.html and export a real two-page landscape A4 PDF named output.pdf using doc-page. "Tide notes" on page 1 with the line "Low water 06:10", "Dock roster" on page 2 with "Gate B opens 07:45". Use an entrance animation on page 2 that starts hidden and ends visible. Include the visible hyperlink "Field log" to https://example.org/log on page 1. Preserve all content, link and selectable text in print. Use original simple vector artwork for visual interest. Do not mutate the source when printing.

## flier

Design a bold self-contained single HTML Letter flier with doc-page for "Night Print Club", "Friday 12 March", "18:30", "Studio 4", "Free", "Reserve at example.org/ink". Use only that copy. Export proof.pdf and a grayscale proof. Check a second A4 print as a4.pdf using the same design. Keep text at least 4% inside each edge, with no clipping or second page.
