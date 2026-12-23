# Browser flows

## forge-design

Exercise the parent with a targeted edit and routing test. Copy supplied seed.html from this briefs directory as index.html. Change only the button caption from "Log a repair" to "Record repair" and restore normal text contrast on that button using the existing palette. Preserve layout, semantic anchors, hover and click behavior. Also produce routes.json mapping keys "url", "deck", "terminal", "film", "preview", "options" to arrays of exact bundled recipe names selected for (1) a bare website URL, (2) a new browser slide deck plus editable PowerPoint, (3) a keyboard-operated fullscreen terminal queue, (4) finished MP4 from footage, (5) a scrubbable animation preview, (6) two alternative interface directions. Include all necessary recipes. Explain permissions for the URL in review.md.

## interactive-prototype

Build a workshop reservation prototype. Two tools, "Lathe" and "Press", capacity one each. Select via buttons named after tools, enter a name in a labelled textbox, then "Review", "Back", "Confirm". Blank or whitespace is invalid. Back preserves entries. Confirm once, show the named reservation on the main view and keep it after reload. "Cancel reservation" frees the correct tool. Handle both tools in use. No real booking. Label the demo.

## ai-api-in-prototypes

Create a demo synopsis tool with one labelled textarea and "Summarize", "Cancel", "Retry" buttons when relevant. Backend contract for this exercise is same-origin POST /api/summary with JSON {input: string}, response {summary: string}. Supply a local test double and exercise success, slow cancel then new request, non-2xx and malformed data. Show an honest demo label, readable feedback and literal safe output for markup-like text. No external AI calls or keys.
