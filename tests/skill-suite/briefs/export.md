# Portable and static output

## save-as-standalone-html

Create a small source project with an external stylesheet importing a nested stylesheet containing a relative background SVG URL and an external JavaScript file. Make a "Dawn"/"Dusk" sky study with an original illustrated horizon and a button "Switch sky" that changes the displayed label and palette. Bundle it into one index.html in the case root. Verify by moving only that file to an empty directory, offline, through file:// with a fresh browser. Verify the illustration and interactivity.

## html-email

Build a single static newsletter index.html using the HTML email recipe. Fixture copy "Studio dispatch", "The spring collection is ready.", "View collection" linked to https://example.org/spring, "Unsubscribe" linked to https://example.org/unsubscribe and "Studio, 20 Paper Lane, Bristol". Add a relevant hidden preheader. No images. Check at 320 and 600px with head styles removed as well as normal rendering. No sending or live client claims.

## maps-geography

Create a static offline inline SVG point map, also saved as map.svg, using this supplied coordinate fixture (longitude, latitude in degrees) for Lisbon (-9.1393,38.7223), Madrid (-3.7038,40.4168), Barcelona (2.1734,41.3851). Show meridians and parallels within longitude [-11,4], latitude [37,43], geographic labels, north up and an equirectangular projection with standard parallel 40 degrees. No invented borders, basemap or remote tiles. Use a circle per city with data-city containing its name and cx,cy in the same coordinate system. Visibly credit the supplied fixture and identify projection. Keep labels legible at both sizes.
