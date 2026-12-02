# Testing status

## v0.10.6 user-reported validation (2 December 2026)
- The maintainer reported successful QGIS tests of ATL03, ATL08, ATL13 and ATL24 downloads, multiple polygons, HDF5 conversion, interactive profiles and Model Tide, and subsequently confirmed that automatic report basemap generation worked.
- These are user-reported functional checks, not independent benchmarks or exhaustive platform/fallback tests. Historical test notes below are retained for traceability.

## v0.10.6 automatic AOI report basemap
- User reported successful live QGIS tests of the previous v0.10.6 multipolygon build: ATL03/08/13/24 downloads, multiple polygons, HDF5, interactive profile and Model Tide.
- Fourteen offline tests with mocked Qt/QGIS interfaces and Pillow image fixtures passed: existing basemap, empty project, vector-only project, failed project basemap, output layer exclusion, exact WMS longitude/latitude bounds and dimensions, coverage check, successful network response, error/invalid image response, timeout, overlay composition, local fallback, absent local dataset, and recovery from overlay render failure.
- Pending: live QGIS 3.44 validation of the new static WMS request, real map rendering and fallback. This environment lacks QGIS/Qt bindings and could not reach the NASA GIBS service (DNS unavailable).
- Verify a report with a visible basemap, a blank project, a projected CRS, and a blocked GIBS connection; confirm AOI alignment, map credits, unchanged project layers, embedded image and multi-AOI per-area report maps.

## v0.10.6 multiple-shapefile AOI import
- Offline checks executed with actual ESRI Shapefile fixtures and mocked QGIS adapters using Fiona, Shapely and pyproj: multiple features, multiple files, multipart components, UTM-to-WGS84 transformation, missing CRS, and hole rejection.
- Mocked scheduler checks: each of the four product choices uses independent polygons and unique paths; successful, empty and failed outcomes, summary manifest, cancellation between areas, authentication expiry, and return to manual bounding-box mode.
- Pending live validation: install in QGIS 3.44, import one multi-feature shapefile and multiple shapefiles, download each product with shared settings, inspect per-area reports/outputs, test cancellation and the original single-AOI path. No real QGIS or SlideRule download was executed in the offline tests.

## v0.10.6 model tide report
- Offline regression: unordered timestamps across multiple chunks, invalid coordinates and timestamps, single observation, and empty input; mocked tide computation and report HTML checks.
- User reported v0.10.5 functioning, including the download workflows, but an incorrect model tide report date range.
- Pending: live QGIS report validation with the original affected GeoPackage.

## v0.10.5 ATL03 CMR fix
- User reported successful real ATL24, ATL08 and ATL13 downloads with v0.10.4; ATL03 CMR discovery failed with an invalid token.
- Offline regression checks cover authenticated CMR routing, query parameters, empty and failed exact-polygon fallback, transient retry, and authentication rejection/expiry.
- Subsequently, the user reported the plugin functioning in QGIS; see v0.10.6 report issue above.

## v0.10.4 authentication update
- Offline checks: Python syntax and ZIP integrity; mocked SlideRule device authorization, expiry, rejection, cancellation and authenticated request routing.
- Pending live QGIS validation: install ZIP, sign in with GitHub, download each of ATL03/08/13/24, repeat a download without a second sign-in, sign out and sign in again, and confirm local tools remain available.
- The validation listed below refers to the prior release and is not a live validation of v0.10.4.

## Previously validated (v0.10.3)
- QGIS 3.44.12 LTR on Windows.
- ATL03 Version 7 data access and one-granule-at-a-time processing.
- Automated ATL03 retry regression check: each attempt receives an isolated parameter dictionary without a stale SlideRule Arrow-output path.
- ATL08, ATL13 and ATL24 data access.
- ATL24 Version 2 current/default and Version 1 legacy comparison.
- ATL24 Version 2 resource discovery and 250-granule batch boundaries with a 687-granule AOI/date query.
- ATL24 transient-response recovery: interrupted requests are retried and a failed resource batch is split into smaller requests without accepting partial data.
- Interactive profile point/rectangle/lasso selection, zoom and exclusion workflows.
- WGS 84 / EPSG:4326 coordinate-entry guidance in the main dialog.
- Optional pyTMD/GOT4.10c model-tide workflow.
- HDF5 Converter fixtures for ATL03, ATL08, ATL13 and ATL24 detection, CSV export, per-beam row preservation and ATL03 `signal_conf_ph` column expansion.

## Stable release status
- Version 0.10.3 is the corrective stable release based on the HDF5-updated package and the previously validated principal workflows on QGIS 3.44.12 LTR for Windows.
- Linux and macOS have not yet received equivalent functional validation; platform-specific reports should be submitted through the public issue tracker.
- Re-test after any QGIS, Python or Qt major-version change.

## Correction-specific checks
- Selected polygon: active polygon layer plus exactly one selected feature is accepted; zero or multiple selections produce an actionable message.
- ATL24: class 40 bathymetry-only and all-class requests (0, 1, 40 and 41) are passed through the primary, compatibility and broad diagnostic paths.
- Output naming: a product-coded path such as `KimATL03.gpkg` updates to `KimATL08.gpkg`; custom filenames remain editable and are preserved.
- Layer zoom: completed GeoPackage extents are transformed into the current project CRS before the map is zoomed.
- Large HDF5: outputs with at least 500,000 records remain complete while their initial QGIS rendering is disabled.

## Important
The ATL24 Version 2 request supplies explicit granule batches after SlideRule AMS discovery. Transient ATL24 response recovery retries the same request and subdivides only the affected batch; it does not accept partial responses or silently skip failed resources. ATL03 retry isolation changes only transient transfer recovery; scientific request parameters and the output schema remain unchanged. Confidence/quality filters, ATL24 Version 1 legacy comparison, all other product request builders, and the SlideRule Python client 5.5.0 pin remain unchanged.

The HDF5 Converter is additive and loaded lazily. Existing acquisition,
profile, lasso and model-tide code paths are not imported or altered by a
local HDF5 conversion.
