from __future__ import annotations

import base64
from pathlib import Path
from urllib.parse import urlencode
from typing import Iterable

from qgis.PyQt.QtCore import (
    QByteArray,
    QBuffer,
    QIODevice,
    QEventLoop,
    QTimer,
    QUrl,
    QSize,
)
from qgis.PyQt.QtGui import (
    QColor,
    QFont,
    QImage,
    QPainter,
)
from qgis.PyQt.QtNetwork import QNetworkReply, QNetworkRequest
from qgis.core import (
    QgsApplication,
    QgsNetworkAccessManager,
    QgsRasterLayer,
    QgsVectorTileLayer,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFeature,
    QgsFillSymbol,
    QgsGeometry,
    QgsMapRendererParallelJob,
    QgsMapSettings,
    QgsProject,
    QgsRectangle,
    QgsVectorLayer,
)


def _expanded_extent(
    extent: QgsRectangle,
) -> QgsRectangle:
    result = QgsRectangle(
        extent
    )
    width = max(
        result.width(),
        0.0001,
    )
    height = max(
        result.height(),
        0.0001,
    )
    result.grow(
        max(
            width,
            height,
        )
        * 0.30
    )
    return result


def _background_attribution(
    layers: Iterable,
) -> str:
    layer_list = list(
        layers
    )

    if not layer_list:
        return (
            "No visible background layer was available; "
            "the AOI is shown on a neutral background."
        )

    source_text = " ".join(
        (
            str(layer.name())
            + " "
            + str(layer.source())
        ).lower()
        for layer in layer_list
    )

    if (
        "openstreetmap" in source_text
        or "tile.openstreetmap.org" in source_text
        or "osm standard" in source_text
    ):
        return (
            "Background: © OpenStreetMap contributors. "
            "Rendered from the visible QGIS project layers."
        )

    return (
        "Background rendered from the visible QGIS project "
        "layers at report-generation time."
    )


def _draw_attribution(
    image,
    text: str,
) -> None:
    if image.isNull():
        return

    painter = QPainter(
        image
    )

    try:
        painter.setRenderHint(
            QPainter.RenderHint.TextAntialiasing,
            True,
        )
        font = QFont()
        font.setPointSize(
            8
        )
        painter.setFont(
            font
        )
        metrics = painter.fontMetrics()
        margin = 10
        padding = 6
        text_width = min(
            image.width() - 2 * margin,
            max(
                280,
                metrics.horizontalAdvance(
                    text
                )
                + 2 * padding,
            ),
        )
        text_height = (
            metrics.height()
            + 2 * padding
        )
        x_value = (
            image.width()
            - margin
            - text_width
        )
        y_value = (
            image.height()
            - margin
            - text_height
        )
        painter.fillRect(
            x_value,
            y_value,
            text_width,
            text_height,
            QColor(
                255,
                255,
                255,
                220,
            ),
        )
        painter.setPen(
            QColor(
                45,
                61,
                70,
            )
        )
        painter.drawText(
            x_value + padding,
            y_value + padding,
            text_width - 2 * padding,
            metrics.height(),
            0,
            text,
        )
    finally:
        painter.end()


def _image_data_uri(
    image,
) -> str:
    byte_array = QByteArray()
    buffer = QBuffer(
        byte_array
    )
    buffer.open(
        QIODevice.OpenModeFlag.WriteOnly
    )

    try:
        if not image.save(
            buffer,
            "PNG",
        ):
            return ""
    finally:
        buffer.close()

    encoded = base64.b64encode(
        bytes(byte_array)
    ).decode(
        "ascii"
    )
    return (
        "data:image/png;base64,"
        + encoded
    )


# NASA documents WMS GetMap for static report images. No API key,
# tile prefetch, extra Python dependency or permanent project layer is needed.
_GIBS_URL = "https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi"
_GIBS_LAYERS = "BlueMarble_ShadedRelief,Reference_Features_15m,Reference_Labels_15m"
_GIBS_ATTRIBUTION = "NASA GIBS / ESDIS | © OpenStreetMap contributors (openstreetmap.org/copyright)"
_OFFLINE_ATTRIBUTION = "Background: QGIS world map (Natural Earth, generalized)."


def _map_settings(layers, crs, extent, background):
    settings = QgsMapSettings()
    settings.setLayers(layers)
    settings.setDestinationCrs(crs)
    settings.setTransformContext(QgsProject.instance().transformContext())
    settings.setBackgroundColor(background)
    settings.setOutputSize(QSize(1200, 620))
    settings.setOutputDpi(110)
    settings.setExtent(extent)
    return settings


def _render(settings):
    renderer = QgsMapRendererParallelJob(settings)
    renderer.start()
    renderer.waitForFinished()
    return renderer.renderedImage(), renderer.errors()


def _is_basemap_candidate(layer):
    # A polygon/point overlay is not in itself a map of the surroundings.
    return isinstance(layer, (QgsRasterLayer, QgsVectorTileLayer))


def _has_background_coverage(image):
    """Test for a substantially opaque map; uniform ocean is a valid map."""
    if image.isNull() or image.width() < 1 or image.height() < 1:
        return False
    covered = 0
    for row in range(12):
        for col in range(20):
            x = int((col + 0.5) * image.width() / 20)
            y = int((row + 0.5) * image.height() / 12)
            if image.pixelColor(x, y).alpha() >= 245:
                covered += 1
    return covered >= 216  # 90% of the viewport


def _gibs_request_url(extent, size):
    west, south = extent.xMinimum(), extent.yMinimum()
    east, north = extent.xMaximum(), extent.yMaximum()
    if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
        return None
    return _GIBS_URL + "?" + urlencode({
        "SERVICE": "WMS", "VERSION": "1.1.1", "REQUEST": "GetMap",
        "LAYERS": _GIBS_LAYERS, "STYLES": ",,", "SRS": "EPSG:4326",
        "BBOX": ",".join(format(value, ".12g") for value in (west, south, east, north)),
        "WIDTH": size.width(), "HEIGHT": size.height(),
        "FORMAT": "image/png", "TRANSPARENT": "FALSE",
    })


def _fetch_static_basemap(settings):
    """Use the exact adjusted map extent and QGIS network/proxy settings.

    One image per report, with a bounded wait; no tile scraping. Only AOI
    bounds and image dimensions are sent, never ICESat-2 data or tokens.
    """
    size = settings.outputSize()
    url = _gibs_request_url(settings.visibleExtent(), size)
    if url is None:
        return None
    request = QNetworkRequest(QUrl(url))
    request.setHeader(QNetworkRequest.KnownHeaders.UserAgentHeader,
                      "ICESat-2-Data-Explorer/0.10.6 (+https://github.com/LauraUFV/icesat2-data-explorer)")
    request.setAttribute(QNetworkRequest.Attribute.CacheLoadControlAttribute,
                         QNetworkRequest.CacheLoadControl.PreferCache)
    reply = QgsNetworkAccessManager.instance().get(request)
    loop = QEventLoop()
    timer = QTimer()
    timer.setSingleShot(True)
    timed_out = False

    def timeout():
        nonlocal timed_out
        timed_out = True
        reply.abort()
        loop.quit()

    try:
        reply.finished.connect(loop.quit)
        timer.timeout.connect(timeout)
        if not reply.isFinished():
            timer.start(8000)
            loop.exec(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)
        if timed_out or reply.error() != QNetworkReply.NetworkError.NoError:
            return None
        status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
        if status != 200:
            return None
        # Reject WMS XML exceptions and unusable/partial images.
        image = QImage.fromData(reply.readAll())
        if image.isNull() or image.size() != size or not _has_background_coverage(image):
            return None
        return image
    finally:
        timer.stop()
        reply.deleteLater()


def _local_world_layer():
    # QGIS ships this generalized Natural Earth dataset; never add it to the project.
    path = Path(QgsApplication.pkgDataPath()) / "resources" / "data" / "world_map.gpkg"
    if not path.is_file():
        return None
    layer = QgsVectorLayer(str(path) + "|layername=countries", "Report world map", "ogr")
    if not layer.isValid():
        return None
    layer.renderer().setSymbol(QgsFillSymbol.createSimple({
        "color": "232,235,217,255", "outline_color": "133,150,146,255",
        "outline_width": "0.20",
    }))
    return layer


def _composite(background, overlay):
    image = background.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    painter = QPainter(image)
    try:
        painter.drawImage(0, 0, overlay)
    finally:
        painter.end()
    return image


def render_aoi_overview(
    iface,
    polygon_wkt: str | None,
    excluded_layer_ids: set[str] | None = None,
) -> dict[str, str | None]:
    """Render a self-contained AOI map without changing the QGIS project.

    Prefer the visible project basemap. Otherwise request a static NASA GIBS
    map, and fall back to the local QGIS world map if the service is unavailable.
    """
    if not polygon_wkt:
        return {"data_uri": None, "caption": None, "warning":
                "The AOI map could not be generated because no AOI geometry was available."}

    try:
        geometry = QgsGeometry.fromWkt(polygon_wkt)
        if geometry.isNull() or geometry.isEmpty():
            raise ValueError("The AOI geometry is empty.")
        aoi_layer = QgsVectorLayer("Polygon?crs=EPSG:4326", "Report area of interest", "memory")
        if not aoi_layer.isValid():
            raise RuntimeError("The temporary AOI layer could not be created.")
        feature = QgsFeature()
        feature.setGeometry(geometry)
        aoi_layer.dataProvider().addFeatures([feature])
        aoi_layer.updateExtents()
        aoi_layer.renderer().setSymbol(QgsFillSymbol.createSimple({
            "color": "30,136,168,55", "outline_color": "8,83,112,255", "outline_width": "1.4",
        }))

        canvas = iface.mapCanvas()
        source_crs = QgsCoordinateReferenceSystem("EPSG:4326")
        destination_crs = canvas.mapSettings().destinationCrs()
        if not destination_crs.isValid():
            destination_crs = source_crs
        source_extent = geometry.boundingBox()
        extent = source_extent
        if source_crs != destination_crs:
            transform = QgsCoordinateTransform(source_crs, destination_crs, QgsProject.instance())
            extent = transform.transformBoundingBox(extent)
        excluded = excluded_layer_ids or set()
        background_layers = [layer for layer in canvas.layers()
                             if layer is not None and layer.isValid() and layer.id() not in excluded]
        neutral = QColor(244, 247, 248)
        transparent = QColor(0, 0, 0, 0)
        warning = None
        image = None
        candidates = [layer for layer in background_layers if _is_basemap_candidate(layer)]

        if candidates:
            settings = _map_settings([aoi_layer, *background_layers], destination_crs,
                                     _expanded_extent(extent), transparent)
            try:
                project_image, errors = _render(settings)
            except Exception:
                project_image, errors = None, []
                background_layers = [layer for layer in background_layers if layer not in candidates]
            if project_image is not None and not errors and _has_background_coverage(project_image):
                image = QImage(settings.outputSize(), QImage.Format.Format_ARGB32_Premultiplied)
                image.fill(neutral)
                image = _composite(image, project_image)
                attribution = _background_attribution(background_layers)
            else:
                # Avoid retrying known failed background services in the fallback.
                failed_ids = {error.layerID for error in errors}
                background_layers = [layer for layer in background_layers if layer.id() not in failed_ids]

        if image is None:
            # WMS 1.1.1 EPSG:4326 uses longitude, latitude order. Draw the
            # AOI and project overlays in exactly the same adjusted extent.
            settings = _map_settings([aoi_layer, *background_layers], source_crs,
                                     _expanded_extent(source_extent), transparent)
            try:
                base = _fetch_static_basemap(settings)
            except Exception:
                base = None
            if base is not None:
                try:
                    overlay, errors = _render(settings)
                    if overlay.isNull():
                        raise RuntimeError("QGIS returned an empty AOI overlay.")
                except Exception:
                    # Retain the exact AOI even if a project layer is broken.
                    settings.setLayers([aoi_layer])
                    overlay, errors = _render(settings)
                    warning = "Some visible project layers could not be rendered on the AOI map."
                image = _composite(base, overlay)
                attribution = _GIBS_ATTRIBUTION
                if errors:
                    warning = "Some visible project layers could not be rendered on the AOI map."
            else:
                # Offline data are generalized, but the AOI remains exact.
                try:
                    world = _local_world_layer()
                except Exception:
                    world = None
                layers = [aoi_layer, *background_layers]
                if world is not None:
                    layers.append(world)
                    attribution = _OFFLINE_ATTRIBUTION
                    if "OpenStreetMap" in _background_attribution(background_layers):
                        attribution += " © OpenStreetMap contributors."
                    warning = ("Online background unavailable; the generalized local world map "
                               "is shown for orientation, not for detailed coastal interpretation.")
                    background = QColor(209, 228, 237)
                else:
                    attribution = "AOI only: no online or local basemap available."
                    warning = "Online background and the QGIS local world dataset were unavailable."
                    background = neutral
                settings = _map_settings(layers, source_crs, _expanded_extent(source_extent), background)
                try:
                    image, errors = _render(settings)
                    if image.isNull():
                        raise RuntimeError("QGIS returned an empty offline map.")
                except Exception:
                    settings.setLayers([aoi_layer, world] if world is not None else [aoi_layer])
                    image, errors = _render(settings)
                    warning += " Some visible project layers could not be rendered."
                if errors:
                    warning += " Some map layers could not be rendered."

        if image.isNull():
            raise RuntimeError("QGIS returned an empty map image.")
        _draw_attribution(image, attribution)
        data_uri = _image_data_uri(image)
        if not data_uri:
            raise RuntimeError("The rendered map could not be encoded as PNG.")
        return {"data_uri": data_uri, "caption": attribution, "warning": warning}

    except Exception as error:
        return {"data_uri": None, "caption": None, "warning":
                f"The AOI map could not be rendered: {type(error).__name__}: {error}"}
