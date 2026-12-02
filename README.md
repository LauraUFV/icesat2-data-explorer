# ICESat-2 Data Explorer

**QGIS plugin for direct access, inspection and analysis of ICESat-2 ATL03, ATL08, ATL13 and ATL24 products.**

Version: **0.10.6**  
License: **GPL-2.0-or-later**  
Status: **Download, multi-polygon, HDF5, profile, tide and automatic report basemap workflows user-tested**  
Minimum QGIS version: **3.44** (maximum 3.99)

## Main capabilities

- Download/subset **ATL03 Version 7**, ATL08, ATL13 and **ATL24 Version 2** through SlideRule.
- Retain **ATL24 Version 1** as an explicit legacy comparison option; the plugin never silently mixes ATL24 releases.
- Robust ATL03 processing: NASA CMR resource discovery, one-granule requests, isolated temporary output for every retry, optional per-beam fallback, and incremental GeoPackage writing.
- Robust ATL24 Version 2 processing: SlideRule AMS discovery and automatic batches of at most 250 granules avoid the server's 300-resource request limit; interrupted responses are retried and, when necessary, the affected batch is subdivided automatically.
- Enter geographic WGS 84 coordinates in decimal degrees (EPSG:4326), draw an AOI, use the current QGIS map extent, use exactly one selected polygon feature from the active layer, or import one or more polygon shapefiles.
- Multiple-shapefile AOI import processes every polygon/multipart component sequentially, with common product settings and a separate GeoPackage and processing report for each successful area. A batch summary records outcomes and original source feature IDs.
- Choose whether ATL24 requests bathymetry only (class 40) or all documented photon classes (0, 1, 40 and 41).
- Edit the output path directly; product-coded filenames update predictably when the product changes, and successful layers are zoomed to safely in the current project CRS.
- Convert local **ATL03, ATL08, ATL13 and ATL24 HDF5 granules** to CSV or a WGS 84 GeoPackage without modifying the source file.
- Keep QGIS responsive for very large HDF5 GeoPackage outputs by adding layers with rendering disabled when they contain at least 500,000 records.
- Create interactive profiles by valid **date + RGT + cycle + beam** combinations.
- Choose numeric fields for X and Y axes with point, rectangle and freehand lasso selection, map synchronization, zoom, temporary exclusion and restore.
- Export GeoPackage layers and structured HTML provenance reports with automatic AOI background maps (existing project basemap, NASA GIBS, or generalized local QGIS world map).
- Optionally evaluate **GOT4.10c** at ATL24 photon positions/times using **pyTMD** in an isolated environment. The source ATL24 `depth` is preserved; `depth_tide_corrected_m = depth - tide_ocean_model_m` is written separately and is not a chart-datum transformation.

The model tide report identifies the earliest and latest parseable source observation timestamps (UTC), independently of the report generation date and row order.

## Installation

### QGIS Plugin Repository
After the plugin is approved, install it from **Plugins > Manage and Install Plugins**.

### ZIP during testing
Use **Plugins > Manage and Install Plugins > Install from ZIP** and select the release ZIP.

In QGIS, make sure that **ICESat-2 Data Explorer** is enabled, and then go to **Plugins > ICESat-2 Data Explorer > Data Explorer**.

The SlideRule download support is installed only once for each QGIS installation/profile. After opening Data Explorer, click **Install download support** in the **Download support** section. The HDF5 Converter has a separate **Install HDF5 support** button for automatic `h5py` setup. The optional Model Tide module separately creates an isolated pyTMD environment and can download GOT4.10c at runtime.

### SlideRule authentication (v0.10.4 and later)

The public SlideRule cluster requires GitHub authorization. In Data Explorer, select **Sign in with GitHub**, enter the displayed code on the GitHub device page, and authorize SlideRule. When the status shows **Authenticated**, click the product download button. The credential is reused in the current QGIS session until it expires or is rejected. **Refresh sign-in** requests a new authorization; **Sign out** discards IDE's in-memory credential (it does not revoke GitHub authorization). No GitHub password, personal access token, or NASA Earthdata Login is entered in IDE. Local HDF5 conversion and existing analysis tools do not require this sign-in. Closing QGIS requires a new sign-in. The authentication service may impose access limits.

## External dependencies

The plugin does **not** bundle third-party Python binaries or tide-model files.

- SlideRule Python client **5.5.0** (BSD-3-Clause), installed on demand into plugin-managed storage.
- pyTMD **3.0.9** (MIT), optional and installed into an isolated environment for model-tide calculations.
- h5py is imported on demand by the local HDF5 Converter and can be installed automatically into plugin-managed storage for the active QGIS installation/profile.
- h5netcdf and Dask are installed only inside the optional tide environment as required by that workflow.
- NumPy, pandas and GeoPandas are expected from a compatible QGIS Python environment and are checked, not upgraded by the SlideRule installer.

See `THIRD_PARTY_NOTICES.md` for licensing/provenance notes.

## Tested environment

For v0.10.3, functional validation has been performed on **QGIS 3.44.12 LTR, Windows**, covering ATL03, ATL08, ATL13, ATL24, Interactive Profile and Model Tide workflows. QGIS 3.30 is intentionally unsupported for automatic dependency setup because some Windows distributions cannot expose a usable SSL module to the external Python process used by pip. Linux and macOS have not yet received the same functional validation and users are encouraged to report platform-specific issues through the public tracker.

## Outputs and reproducibility

Each processing workflow records request parameters, product/release context, source fields and quality/filter settings. Reports use the compact citation **Andrade et al. (2026)** and retain the full author list in the source code.

## Authors

- Laura Coelho de Andrade
- Kim Earle Lowell
- Nilcilene das Gracas Medeiros
- Arthur Amaral e Silva
- Italo Oliveira Ferreira

## Citation

A GEOINFO 2026 tools paper is being prepared. Until publication, cite the software as described in `CITATION.cff`.

## Source, issues and documentation

- [Source repository](https://github.com/LauraUFV/icesat2-data-explorer)
- [Issue tracker](https://github.com/LauraUFV/icesat2-data-explorer/issues)

## Documentation

- [User Guide](docs/USER_GUIDE.md)
- [PDF User Manual (v0.10.6)](docs/ICESat2_Data_Explorer_User_Manual_v0.10.6.pdf)

The User Guide covers installation, explicit selected-polygon use, ATL03/ATL08/ATL13/ATL24 acquisition, ATL24 class selection, local HDF5 conversion, saving/exporting data, interactive profiles, model tide processing, reports, and troubleshooting.
