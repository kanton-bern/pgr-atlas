"""Gebäudeschatten view: a building's pixels and a pixel's buildings, against
the full-canton copy in the test bucket."""

import pytest

from tests.apptest.conftest import map_args, nav_links, run_view
from tests.lake_data import GEBAEUDESCHATTEN_BUILDING, GEBAEUDESCHATTEN_PIXEL

pytestmark = pytest.mark.apptest

VIEW = "Gebäudeschatten"


def test_nav_link_appears_when_the_bucket_has_the_data():
    at = run_view("Overview (All Events)")
    assert nav_links(at)["Gebäudeschatten"] == VIEW


def test_building_shows_its_own_ring_and_shadow_pixels():
    at = run_view(VIEW, gs_building=GEBAEUDESCHATTEN_BUILDING)
    metrics = {m.label: m.value for m in at.metric}
    assert metrics == {"Simulationen": "2", "Gebäudepixel": "4", "Nachbarpixel": "13"}
    args = map_args(at)
    assert len(args["cells_geojson"]["features"]) == 89
    assert args["mask"]["partition"] == "shadowing_building_surrounding_50_10"


@pytest.mark.parametrize("reach", [25, 50])
def test_mask_partition_and_label_name_the_reach_and_the_fixed_variant(reach):
    at = run_view(VIEW, gs_reach=reach, gs_building=GEBAEUDESCHATTEN_BUILDING)
    mask = map_args(at)["mask"]
    assert mask["partition"] == f"shadowing_building_surrounding_{reach}_10"
    assert mask["label"].endswith("ab 0.10 m")


def test_pixel_lists_every_building_reaching_it():
    # At the default 50 m; at 800 m, 17681, 17689, 17776 and 17801 reach it too.
    at = run_view(VIEW, gs_pixel=GEBAEUDESCHATTEN_PIXEL)
    (table,) = at.dataframe
    assert sorted(table.value["Gebäude"]) == [17780]
    assert set(table.value["zählt"]) == {"ja"}


def test_only_25_and_50_m_are_offered_and_the_variant_and_depth_are_fixed():
    """A client request: no 100 or 800 m, no variant or Mindest-Fliesstiefe choice."""
    at = run_view(VIEW)
    reach = at.sidebar.radio(key="gs_reach")
    assert reach.value == 50
    assert list(reach.options) == ["25 m", "50 m"]
    assert [radio.key for radio in at.sidebar.radio] == ["gs_reach"]


def test_building_offers_its_csv_and_the_mask():
    at = run_view(VIEW, gs_building=GEBAEUDESCHATTEN_BUILDING)
    assert [b.proto.label for b in at.get("download_button")] == [
        "📥 Pixel des Gebäudes herunterladen (GeoTIFF)",
        "📥 Rohdaten des Gebäudes herunterladen (CSV)",
    ]
    (mask,) = at.sidebar.get("link_button")
    assert mask.proto.url.endswith(
        "/canton/gebaeudeschatten_affected_mask.tif?partition=shadowing_building_surrounding_50_10"
    )


def test_pixel_shows_only_the_pixel_and_offers_its_table():
    at = run_view(VIEW, gs_pixel=GEBAEUDESCHATTEN_PIXEL)
    assert not at.metric, "no building details next to the pixel"
    (csv,) = at.get("download_button")
    assert csv.proto.label == "📥 Tabelle herunterladen (CSV)"
