"""The Anriss view's result map (app/anriss_map, MapLibre): value legend,
layer box with the outline overlays, hover value, and data updates on a
rerun that keep the viewport."""

import pytest
from playwright.sync_api import expect

from .conftest import SHARED_VIEW, map_view, seed_shared_view, shared_view, wait_for_shared_zoom

pytestmark = pytest.mark.components

_BOUNDS = [[46.600, 7.600], [46.610, 7.615]]


def _square(lon, lat, size_deg=0.0005, **props):
    return {
        "type": "Feature",
        "properties": props,
        "geometry": {
            "type": "Polygon",
            "coordinates": [
                [
                    [lon, lat],
                    [lon + size_deg, lat],
                    [lon + size_deg, lat + size_deg],
                    [lon, lat + size_deg],
                    [lon, lat],
                ]
            ],
        },
    }


def _feature_collection(*features):
    return {"type": "FeatureCollection", "features": list(features)}


_CELLS = _feature_collection(_square(7.6070, 46.6045, fillColor="#21918c", value_label="0.42 m"))
_LEGEND = {
    "title": "Fliesstiefe [m]",
    "gradient": "#440154, #fde725",
    "vmin_label": "0.02",
    "vmid_label": "0.50",
    "vmax_label": "0.97",
}


_VARIABLES = [
    {"key": "depth", "label": "Fliesstiefe [m]"},
    {"key": "velocity", "label": "Fliessgeschwindigkeit [m/s]"},
    {"key": "pressure", "label": "Druck [kN/m²]"},
]


def _overlays(reach_visible=False, adhoc=None):
    return [
        {
            "id": "hull",
            "label": "Umhüllende",
            "geojson": _feature_collection(_square(7.601, 46.601, 0.012)),
            "color": "#0d47a1",
            "width": 2,
            "dash": None,
            "visible": True,
        },
        {
            "id": "hull_adhoc",
            "label": "Umhüllende (Ad-hoc)",
            "geojson": adhoc,
            "color": "#ff8f00",
            "width": 2,
            "dash": [3, 3],
            "visible": True,
        },
        {
            "id": "release",
            "label": "Anriss (Kreis)",
            "geojson": _feature_collection(_square(7.606, 46.606)),
            "color": "#000000",
            "width": 2,
            "dash": None,
            "visible": True,
        },
        {
            "id": "reach",
            "label": "800m-Grenze (max. Distanz)",
            "geojson": _feature_collection(_square(7.600, 46.600, 0.015)),
            "color": "#e53935",
            "width": 3,
            "dash": [3.3, 2],
            "opacity": 0.9,
            "visible": reach_visible,
        },
    ]


_ID_ANRISS = 4242


def _args(**overrides):
    args = dict(
        id_anriss=_ID_ANRISS,
        frame=True,
        bounds=_BOUNDS,
        cells_geojson=_CELLS,
        cells_version="v1",
        cells_label="Fliesstiefe",
        legend=_LEGEND,
        overlays=_overlays(),
        variables=_VARIABLES,
        active_variable="depth",
    )
    args.update(overrides)
    return args


@pytest.fixture()
def anriss(open_component):
    comp = open_component("anriss_map", **_args())
    comp.page.wait_for_function("!!window.__testMap.getLayer('ov-reach')")
    yield comp
    assert comp.cdn_requests == []
    assert comp.errors == []


def test_a_small_anriss_pulses_once_on_open(anriss):
    """The fixture's one cell is small in the framed Umhüllende: red rings
    point at it right after the map opens, then go (PULSE_MS 2.4 s)."""
    page = anriss.page
    expect(page.locator(".anriss-pulse span")).to_have_count(3)
    expect(page.locator(".anriss-pulse")).to_have_count(0, timeout=5_000)
    # A later render (a new scenario) doesn't pulse again.
    anriss.render(**_args(cells_version="v2"))
    page.wait_for_timeout(300)
    expect(page.locator(".anriss-pulse")).to_have_count(0)


def test_a_large_anriss_in_the_middle_does_not_pulse(open_component):
    big = _feature_collection(
        _square(7.604, 46.6015, 0.007, fillColor="#21918c", value_label="0.42 m")
    )
    comp = open_component("anriss_map", **_args(cells_geojson=big))
    comp.page.wait_for_function("!!window.__testMap.getLayer('ov-reach')")
    comp.page.wait_for_timeout(500)
    expect(comp.page.locator(".anriss-pulse")).to_have_count(0)
    assert comp.errors == []


def test_overlay_colour_is_not_parsed_as_html(anriss):
    # The swatch colour goes through the CSSOM, not into innerHTML.
    bad = {**_overlays()[0], "id": "bad", "label": "<b>x</b>", "color": 'red"><img src=x>'}
    anriss.render(**_args(overlays=[*_overlays(), bad]))
    expect(anriss.page.locator("#row-bad")).to_have_text("<b>x</b>")
    expect(anriss.page.locator("#layer-rows img, #layer-rows b")).to_have_count(0)


def _cells_data(comp):
    return comp.page.evaluate("window.__testMap.getSource('cells').serialize().data")


# The bounds' corners on screen, and the panels' boxes, in the map's CSS pixels.
_FRAMING_JS = """([[latMin, lonMin], [latMax, lonMax]]) => {
  const map = window.__testMap;
  const sw = map.project([lonMin, latMin]), ne = map.project([lonMax, latMax]);
  const box = id => document.getElementById(id).getBoundingClientRect().toJSON();
  const stackRight = Math.max(...[...document.getElementById('tl-stack').children]
    .map(child => child.getBoundingClientRect().right));
  return {bounds: {left: sw.x, right: ne.x, top: ne.y, bottom: sw.y},
          stack: {right: stackRight}, legend: box('value-legend'), tools: box('map-tools')};
}"""


def test_opens_on_bounds_clear_of_the_panels(anriss):
    """A client found the Anriss under the layer box: the framing leaves room for the panels."""
    page = anriss.page
    page.wait_for_function("!window.__testMap.isMoving()")
    framing = page.evaluate(_FRAMING_JS, _BOUNDS)
    bounds = framing["bounds"]
    assert bounds["left"] >= framing["stack"]["right"]
    assert bounds["bottom"] <= framing["legend"]["top"]
    assert bounds["right"] <= framing["tools"]["left"]


def test_opens_with_legend_and_chrome(anriss):
    page = anriss.page
    expect(page.locator("#vl-title")).to_have_text("Fliesstiefe [m]")
    expect(page.locator("#vl-max")).to_have_text("0.97")
    expect(page.locator("#map-tools")).to_be_visible()
    expect(page.get_by_role("button", name="Koordinateneingabe (LV95)")).to_be_visible()
    expect(page.get_by_role("button", name="Hintergrundkarte")).to_be_visible()
    expect(page.locator("#zoom-debug")).to_contain_text("Zoomstufe")


@pytest.mark.parametrize(
    "box, chip_text",
    [
        ("#value-legend", "Legende"),
        ("#legend", "Layer"),
        ("#var-box", "Visualisierungsvariable"),
    ],
)
def test_close_collapses_box_and_chip_reopens_it(anriss, box, chip_text):
    box = anriss.page.locator(box)
    chip = box.locator(".legend-open")
    box.locator(".legend-close").click()
    expect(chip).to_be_visible()
    expect(chip).to_contain_text(chip_text)
    chip.click()
    expect(chip).to_be_hidden()


def test_layer_box_lists_only_overlays_with_data(anriss):
    rows = anriss.page.locator("#layer-rows .legend-row:visible")
    expect(rows).to_have_text(
        ["Fliesstiefe", "Umhüllende", "Anriss (Kreis)", "800m-Grenze (max. Distanz)"]
    )
    assert anriss.page.evaluate("!!window.__testMap.getLayer('ov-hull_adhoc')") is False


def test_checkboxes_toggle_layers(anriss):
    cells = anriss.page.locator("#row-cells input")
    expect(cells).to_be_checked()
    cells.uncheck()
    assert anriss.layer_visibility("cells-fill") == "none"
    cells.check()
    assert anriss.layer_visibility("cells-fill") == "visible"

    anriss.page.locator("#row-hull input").uncheck()
    assert anriss.layer_visibility("ov-hull") == "none"


def test_reach_circle_follows_server_default_until_user_ticks_it(anriss):
    reach = anriss.page.locator("#row-reach input")
    expect(reach).not_to_be_checked()
    assert anriss.layer_visibility("ov-reach") == "none"

    anriss.render(**_args(overlays=_overlays(reach_visible=True)))
    expect(reach).to_be_checked()
    assert anriss.layer_visibility("ov-reach") == "visible"

    reach.uncheck()
    anriss.render(**_args(overlays=_overlays(reach_visible=True)))
    expect(reach).not_to_be_checked()
    assert anriss.layer_visibility("ov-reach") == "none"


def test_late_overlay_is_drawn_below_the_ones_listed_after_it(anriss):
    anriss.render(
        **_args(overlays=_overlays(adhoc=_feature_collection(_square(7.602, 46.602, 0.01))))
    )
    anriss.page.wait_for_function("!!window.__testMap.getLayer('ov-hull_adhoc')")
    order = anriss.page.evaluate(
        "window.__testMap.getStyle().layers.map(l => l.id).filter(id => id.startsWith('ov-'))"
    )
    assert order == ["ov-hull", "ov-hull_adhoc", "ov-release", "ov-reach"]
    expect(anriss.page.locator("#row-hull_adhoc")).to_be_visible()


def test_cells_take_their_own_opacity(anriss):
    """A cell with fillOpacity (the pale pixels under 0.10 m) is drawn at it,
    the others at the layer's 0.7."""
    page = anriss.page
    cells = _feature_collection(
        _square(7.6070, 46.6045, fillColor="#440154", value_label="0.04 m", fillOpacity=0.25),
        _square(7.6075, 46.6045, fillColor="#21918c", value_label="0.42 m"),
    )
    anriss.render(**_args(cells_geojson=cells, cells_version="faint"))
    page.wait_for_function(
        "window.__testMap.getSource('cells').serialize().data.features.length === 2"
    )
    opacities = page.evaluate(
        """() => {
            const opacity = window.__testMap.style._layers['cells-fill'].paint.get('fill-opacity');
            return window.__testMap.getSource('cells').serialize().data.features
                .map((feature) => opacity.evaluate({ properties: feature.properties }, {}));
        }"""
    )
    assert opacities == [0.25, 0.7]


def test_cells_reload_only_on_new_version_and_viewport_is_kept(anriss):
    page = anriss.page
    page.evaluate("window.__testMap.jumpTo({center: [7.62, 46.62], zoom: 15})")
    other = _feature_collection(
        _square(7.608, 46.605, fillColor="#fde725", value_label="1.20 m/s"),
        _square(7.609, 46.605, fillColor="#fde725", value_label="1.10 m/s"),
    )

    anriss.render(**_args(cells_geojson=other, cells_version="v1"))
    page.wait_for_timeout(200)
    assert len(_cells_data(anriss)["features"]) == 1

    anriss.render(
        **_args(
            cells_geojson=other,
            cells_version="v2",
            cells_label="Fliessgeschwindigkeit",
            legend={**_LEGEND, "title": "Fliessgeschwindigkeit [m/s]"},
        )
    )
    page.wait_for_function(
        "window.__testMap.getSource('cells').serialize().data.features.length === 2"
    )
    expect(page.locator("#row-cells")).to_have_text("Fliessgeschwindigkeit")
    expect(page.locator("#vl-title")).to_have_text("Fliessgeschwindigkeit [m/s]")
    assert page.evaluate("window.__testMap.getCenter().toArray()") == pytest.approx(
        [7.62, 46.62], abs=1e-6
    )


def test_hover_shows_value_under_pointer(anriss):
    page = anriss.page
    # `load` fires before the cells source is rendered; hovering earlier finds no feature.
    page.wait_for_function(
        "window.__testMap.queryRenderedFeatures({layers: ['cells-fill']}).length > 0"
    )
    point = page.evaluate(
        "(() => { const p = window.__testMap.project([7.60725, 46.60475]); return [p.x, p.y]; })()"
    )
    box = page.locator("#map").bounding_box()
    page.mouse.move(box["x"] + point[0], box["y"] + point[1])
    expect(page.locator(".cell-tooltip")).to_have_text("Fliesstiefe: 0.42 m")
    page.mouse.move(box["x"] + 5, box["y"] + box["height"] - 5)
    expect(page.locator(".cell-tooltip")).to_have_count(0)


def test_coordinate_search_jumps_to_lv95_point(anriss):
    page = anriss.page
    anriss.open_popover("search")
    page.locator("#search-x").fill("2600000")
    page.locator("#search-y").fill("1200000")
    page.locator("#search-go").click()
    page.wait_for_function("Math.abs(window.__testMap.getZoom() - 17) < 0.01", timeout=10_000)
    lon, lat = page.evaluate("window.__testMap.getCenter().toArray()")
    assert (lon, lat) == pytest.approx(
        (7.4386324, 46.9510828), abs=1e-6
    )  # pyproj EPSG:2056 -> 4326


def test_basemap_switch(anriss):
    ctrl = anriss.open_popover("basemap")
    ctrl.locator(".bm-btn[data-bm='relief']").click()
    expect(ctrl.locator(".bm-btn.active")).to_have_text("swisstopo Relief")
    assert anriss.layer_visibility("bg-relief") == "visible"
    assert anriss.layer_visibility("bg-lk") == "none"


def test_layer_box_has_a_title(anriss):
    expect(anriss.page.locator("#legend .mc-ctrl-title")).to_have_text("Layer")


def test_variable_switch_sends_pick_and_follows_server(anriss):
    page = anriss.page
    buttons = page.locator("#var-btns .var-btn")
    expect(buttons).to_have_text(
        ["Fliesstiefe [m]", "Fliessgeschwindigkeit [m/s]", "Druck [kN/m²]"]
    )
    expect(page.locator(".var-btn.active")).to_have_text("Fliesstiefe [m]")

    buttons.nth(2).click()
    expect(page.locator(".var-btn.active")).to_have_text("Druck [kN/m²]")
    page.wait_for_function("window.__componentValues.length === 1")
    assert anriss.values()[-1] == {"variable": "pressure"}

    buttons.nth(2).click()  # already active: nothing sent
    page.wait_for_timeout(200)
    assert len(anriss.values()) == 1

    anriss.render(**_args(active_variable="velocity"))
    expect(page.locator(".var-btn.active")).to_have_text("Fliessgeschwindigkeit [m/s]")


def test_opens_framed_on_its_anriss_over_the_shared_view(page, open_component):
    seed_shared_view(page)
    comp = open_component("anriss_map", **_args())
    page = comp.page
    page.wait_for_function("!window.__testMap.isMoving()")
    # Inset by ~10 m: without panels in the way, the bounds sit on the map's edge.
    inset = 1e-4
    (south, west), (north, east) = _BOUNDS
    shows_bounds = page.evaluate(
        "([w, s, e, n]) => { const view = window.__testMap.getBounds();"
        " return view.contains([w, s]) && view.contains([e, n]); }",
        [west + inset, south + inset, east - inset, north - inset],
    )
    assert shows_bounds
    assert map_view(page) != pytest.approx(SHARED_VIEW, abs=1e-3)


def test_shares_only_the_moves_the_user_makes(anriss):
    """Its own framing, or a rerun's, moves no other map; a search or "Zoom
    Kanton Bern" does, like a drag or a scroll."""
    page = anriss.page
    page.evaluate("window.__testMap.jumpTo({zoom: 14})")
    page.wait_for_function("!window.__testMap.isMoving()")
    assert shared_view(page) is None
    page.get_by_role("button", name="Zoom Kanton Bern").click()
    wait_for_shared_zoom(page, 8)
    assert shared_view(page) == pytest.approx(map_view(page), abs=1e-6)


def test_reopened_opens_at_the_shared_view_without_the_pulse(page, open_component):
    """Only the first opening of an Anriss in the page load frames it and
    pulses; a later one keeps the view, so switching back doesn't move the map."""
    seed_shared_view(page)
    page.add_init_script(f"window.__probeOpenedAnrisse = [{_ID_ANRISS}];")
    comp = open_component("anriss_map", **_args())
    page = comp.page
    page.wait_for_function("!!window.__testMap.getLayer('ov-reach')")
    page.wait_for_function("!window.__testMap.isMoving()")
    assert map_view(page) == pytest.approx(SHARED_VIEW, abs=1e-6)
    page.wait_for_timeout(300)
    expect(page.locator(".anriss-pulse")).to_have_count(0)


def test_opened_from_ifk_keeps_the_shared_view_without_the_pulse(page, open_component):
    """From IFK (frame False), even the first opening keeps IFK's view."""
    seed_shared_view(page)
    comp = open_component("anriss_map", **_args(frame=False))
    page = comp.page
    page.wait_for_function("!!window.__testMap.getLayer('ov-reach')")
    page.wait_for_function("!window.__testMap.isMoving()")
    assert map_view(page) == pytest.approx(SHARED_VIEW, abs=1e-6)
    page.wait_for_timeout(300)
    expect(page.locator(".anriss-pulse")).to_have_count(0)


def test_zoom_request_frames_the_anriss_again_and_pulses(anriss):
    """ "Zum Anriss zoomen": after a pan away, a new request frames the Anriss
    as on its first opening, pulses, and shares the move."""
    page = anriss.page
    # The opening's own pulse first.
    expect(page.locator(".anriss-pulse")).to_have_count(0, timeout=5_000)
    page.wait_for_function("!window.__testMap.isMoving()")
    framed = map_view(page)
    page.evaluate("window.__testMap.jumpTo({center: [7.7, 46.7], zoom: 12})")
    anriss.render(**_args(zoom_request=1))
    expect(page.locator(".anriss-pulse span")).to_have_count(3, timeout=5_000)
    page.wait_for_function("!window.__testMap.isMoving()")
    assert map_view(page) == pytest.approx(framed, abs=1e-4)
    assert shared_view(page) == pytest.approx(map_view(page), abs=1e-6)
    # The same request on a later rerun doesn't zoom again.
    page.evaluate("window.__testMap.jumpTo({center: [7.7, 46.7], zoom: 12})")
    anriss.render(**_args(zoom_request=1))
    page.wait_for_timeout(300)
    assert page.evaluate("window.__testMap.getZoom()") == pytest.approx(12)
