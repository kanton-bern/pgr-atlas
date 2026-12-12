"""The few elements the app styles through its own classes (app/styles/app.css)
look as intended in the browser: Streamlit's own styles don't override them."""

import re

import pytest
from playwright.sync_api import expect

from tests.e2e.conftest import VIEWS, active_nav, nav_link, wait_for_rerun
from tests.lake_data import ANRISS_ID, GEBAEUDESCHATTEN_BUILDING, IFK_PIXEL

pytestmark = pytest.mark.e2e


def _style(locator, *props):
    return locator.evaluate(
        "(el, props) => props.map(p => getComputedStyle(el).getPropertyValue(p))", list(props)
    )


def _luminance(rgb: str) -> float:
    channels = [int(c) / 255 for c in re.findall(r"\d+", rgb)[:3]]
    r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(fg: str, bg: str) -> float:
    light, dark = sorted((_luminance(fg), _luminance(bg)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def test_sidebar_logos_and_page_header_are_styled(app_page):
    sidebar = app_page.locator("[data-testid='stSidebar']")
    head = sidebar.locator(".pgr-sidebar-head")
    assert _style(head, "display", "flex-direction", "text-align") == ["flex", "column", "center"]
    # The title block and the two logos are spaced evenly and compactly.
    assert _style(head, "row-gap") == ["20px"]
    # The logos are served from app/static/ (enableStaticServing).
    for logo in ("img.pgr-logo-be", "img.pgr-logo-wide"):
        assert sidebar.locator(logo).evaluate("img => img.naturalWidth") > 0, logo
    # Both logos' artwork spans the same width: the škerlak image has margins
    # around its artwork, so it is wider than the Kanton Bern image.
    assert _style(sidebar.locator("img.pgr-logo-be"), "width") == ["160px"]
    assert _style(sidebar.locator("img.pgr-logo-wide"), "width") == ["183px"]
    # The app's name, bold and black, and what PGR stands for below it, muted.
    title = sidebar.locator(".pgr-app-title")
    assert _style(title, "font-size", "font-weight", "color") == ["31px", "700", "rgb(0, 0, 0)"]
    # Two lines: the app name, then the topic.
    assert title.inner_text().splitlines() == ["PGR-Atlas", "Hangmuren"]
    # "Hangmuren" spans the Kanton Bern logo's width (its ink, within a pixel).
    topic = sidebar.locator(".pgr-app-topic")
    logo_box = sidebar.locator("img.pgr-logo-be").bounding_box()
    topic_width = topic.evaluate(
        "e => { const r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect().width; }"
    )
    assert abs(topic_width - logo_box["width"]) <= 6  # the text box, side bearings included
    subtitle = sidebar.locator(".pgr-app-subtitle")
    assert _style(subtitle, "font-size", "font-weight", "color") == [
        "14px",
        "400",
        "rgb(74, 74, 74)",
    ]
    assert subtitle.inner_text() == "Probabilistische Gefahren- und Risikogrundlagen"
    # The teal identity band across the top of the whole page.
    band = app_page.locator(".stApp").evaluate(
        """el => {
            const style = getComputedStyle(el, "::before");
            return [style.position, style.height, style.backgroundColor, style.width];
        }"""
    )
    assert band == ["fixed", "4px", "rgb(91, 125, 126)", f"{app_page.viewport_size['width']}px"]

    # The page title: the guide's H4 (24/28 px, 300), black.
    title = app_page.locator("h1.pgr-page-title")
    assert _style(title, "font-size", "line-height", "font-weight", "color") == [
        "24px",
        "28px",
        "300",
        "rgb(0, 0, 0)",
    ]
    hint = app_page.locator(".pgr-page-hint")
    assert _style(hint, "font-size", "color") == ["16px", "rgb(0, 0, 0)"]


# The URL path of each view (st.Page url_path in app.py), and the Anriss view.
_ROUTES = {
    "Overview (All Events)": "",
    "IFK": "intensitaet-frequenz",
    "Raster-Karten": "benutzerdefinierte-raster",
    "Raster-Derivate": "vordefinierte-raster",
    "Gebäudeschatten": "gebaeudeschatten",
    "Specific Simulation": f"anriss?id={ANRISS_ID}",
}
_TITLES = {
    **{view: label for view, (label, _) in VIEWS.items()},
    "Gebäudeschatten": "Gebäudeschatten",
    "Specific Simulation": f"Anriss {ANRISS_ID}",
}
# The link each view marks. The Anriss view has none of its own: opened from a
# link, it marks Einzelne Simulationen.
_MARKED = {**_TITLES, "Specific Simulation": "Einzelne Simulationen"}


@pytest.mark.parametrize("view", list(_ROUTES))
def test_each_view_has_one_h1_and_marks_its_nav_link(page, app_url, view):
    """The page title is the page's only h1; the
    navigation is a ruled list and marks the open view with the red bar and
    weight 500."""
    page.goto(f"{app_url}/{_ROUTES[view]}")
    title = _TITLES[view]
    current = active_nav(page, _MARKED[view])
    current.wait_for(timeout=300_000)
    expect(page.locator("h1")).to_have_count(1)
    expect(page.locator("h1")).to_have_text(title)
    assert _style(current, "border-left") == ["4px solid rgb(234, 22, 31)"]
    assert _style(current.locator("p"), "font-weight", "color") == ["500", "rgb(0, 0, 0)"]
    # The other links are plain: no bar, normal weight.
    other = nav_link(
        page,
        "Intensität-Frequenz"
        if _MARKED[view] == "Einzelne Simulationen"
        else "Einzelne Simulationen",
    )
    assert _style(other, "border-left-color")[0] == "rgba(0, 0, 0, 0)"
    # Every row, active or not, sits on a Line Grey rule.
    for link in (current, other):
        assert _style(link, "border-bottom") == ["1px solid rgba(112, 112, 112, 0.5)"]
    assert _style(other.locator("p"), "font-weight") == ["400"]
    # The rows tile: each starts where the one above ends, so the red bar spans
    # exactly its row and the text sits centred between two rules.
    boxes = page.locator(".st-key-pgr_nav [data-testid='stPageLink-NavLink']").evaluate_all(
        "els => els.map(el => el.getBoundingClientRect().toJSON())"
    )
    for upper, lower in zip(boxes, boxes[1:], strict=False):
        assert lower["top"] == pytest.approx(upper["bottom"], abs=0.5)


def test_page_uses_roboto_from_the_app(app_page):
    """Roboto comes from app/static/fonts/ (the theme's fontFaces), not a CDN."""
    loaded = app_page.evaluate(
        "() => document.fonts.ready.then(() => [...document.fonts]"
        ".filter(f => f.family === 'Roboto' && f.status === 'loaded').length)"
    )
    assert loaded > 0
    family = _style(app_page.locator(".stApp"), "font-family")[0]
    assert family.startswith("Roboto")


def test_keyboard_focus_is_visible(page, app_url):
    """A link focused by keyboard gets the black 2 px outline."""
    page.goto(app_url)
    nav = nav_link(page, "Intensität-Frequenz")
    nav.wait_for(timeout=300_000)
    nav.focus()
    page.keyboard.press("Tab")
    focused = page.locator("a:focus-visible")
    expect(focused).to_have_text("Vordefinierte Raster")
    assert _style(focused, "outline-style", "outline-width", "outline-color") == [
        "solid",
        "2px",
        "rgb(0, 0, 0)",
    ]


def test_expert_modus_keeps_the_sidebar_width(page, app_url):
    """The sidebar stays 300 px with Erweiterter Modus on and its editors open; the
    links and buttons fill it and the p_Ablauf buttons show their whole label."""
    page.goto(f"{app_url}/benutzerdefinierte-raster")
    sidebar = page.locator("[data-testid='stSidebar']")
    toggle = sidebar.locator(".st-key-_expert_active label")
    toggle.wait_for(timeout=300_000)
    expect(sidebar).to_have_css("width", "300px")
    toggle.click()
    sidebar.locator("[data-testid='stExpander'] summary", has_text="p_Ablauf").click()
    sidebar.get_by_test_id("stDataFrame").wait_for(timeout=60_000)
    expect(sidebar).to_have_css("width", "300px")

    content = sidebar.get_by_test_id("stSidebarUserContent")
    assert content.evaluate("el => el.scrollWidth <= el.clientWidth")
    for key in ("zero", "normalize", "reset"):
        label = sidebar.locator(f".st-key-_expert_ablauf_{key}_btn").get_by_test_id(
            "stMarkdownContainer"
        )
        assert label.evaluate("el => el.scrollWidth <= el.clientWidth"), key
    content_width = content.evaluate(
        "el => { const s = getComputedStyle(el); "
        "return el.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight); }"
    )
    for element in (
        nav_link(page, "Intensität-Frequenz"),
        sidebar.locator(".st-key-_raster_submit_btn button"),
    ):
        assert element.evaluate("el => el.getBoundingClientRect().width") == pytest.approx(
            content_width, abs=1
        ), element


_FOOT = ".st-key-pgr_sidebar_foot"

# The bottom of the sidebar's scroll area and of its foot, and of the last
# sidebar element above the foot.
_FOOT_BOXES = """() => {
  const scroller = document.querySelector('[data-testid="stSidebarContent"]');
  const wrapper = document.querySelector('.st-key-pgr_sidebar_foot').parentElement;
  return {
    overflows: scroller.scrollHeight > scroller.clientHeight,
    sidebar: scroller.getBoundingClientRect().bottom,
    foot: wrapper.getBoundingClientRect().toJSON(),
    above: wrapper.previousElementSibling.getBoundingClientRect().bottom,
  };
}"""


def test_sidebar_foot_stays_in_view_on_a_long_sidebar(page, app_url):
    """The version and DE | FR stay at the bottom of the sidebar, in view
    without scrolling it, and cover nothing at the end of the scroll."""
    page.set_viewport_size({"width": 1024, "height": 600})
    page.goto(f"{app_url}/vordefinierte-raster")
    sidebar = page.locator("[data-testid='stSidebar']")
    version = sidebar.locator(f"{_FOOT} .pgr-version")
    version.wait_for(timeout=300_000)
    toggle = sidebar.locator(".st-key-pgr_lang").get_by_role("button", name="FR", exact=True)

    boxes = page.evaluate(_FOOT_BOXES)
    assert boxes["overflows"], "the sidebar must be longer than the viewport for this check"
    expect(version).to_be_in_viewport(ratio=1)
    expect(toggle).to_be_in_viewport(ratio=1)
    version_box = version.bounding_box()
    assert toggle.bounding_box()["y"] >= version_box["y"] + version_box["height"] - 0.5
    assert boxes["foot"]["bottom"] == pytest.approx(boxes["sidebar"], abs=1)

    sidebar.get_by_test_id("stSidebarContent").evaluate("el => el.scrollTo(0, el.scrollHeight)")
    boxes = page.evaluate(_FOOT_BOXES)
    assert boxes["foot"]["bottom"] == pytest.approx(boxes["sidebar"], abs=1)
    assert boxes["above"] <= boxes["foot"]["top"] + 0.5


def test_sidebar_foot_sits_at_the_bottom_of_a_short_sidebar(page, app_url):
    page.set_viewport_size({"width": 1024, "height": 1400})
    page.goto(app_url)
    page.locator(f"{_FOOT} .pgr-version").wait_for(timeout=300_000)
    boxes = page.evaluate(_FOOT_BOXES)
    assert not boxes["overflows"]
    assert boxes["foot"]["bottom"] == pytest.approx(boxes["sidebar"], abs=1)


# Each map, on its page in the state with the most above the map (IFK with a
# selected pixel), and the CSS class of its box (app.css, "Map heights").
_MAPS = {
    "Overview (All Events)": ("", ".st-key-overview_map"),
    "IFK": (f"intensitaet-frequenz?x={IFK_PIXEL[0]}&y={IFK_PIXEL[1]}", ".st-key-ifk_pixel_map"),
    "Raster-Karten": ("benutzerdefinierte-raster", ".st-key-raster_karten_map"),
    "Raster-Derivate": ("vordefinierte-raster", ".st-key-raster_derivate_map"),
    "Gebäudeschatten": ("gebaeudeschatten", ".st-key-gebaeudeschatten_map"),
    "Specific Simulation": (f"anriss?id={ANRISS_ID}", '[class*="st-key-anriss_map_"]'),
}
# The window of a 1912 x 914 screen at 175 % and at 50 % browser zoom; the
# first is also about a 1366 x 768 laptop's at 125 %.
_ZOOMED_IN = {"width": 1093, "height": 522}
_ZOOMED_OUT = {"width": 3824, "height": 1828}
# What sits at the map's bottom edge (issue #33): the value legends, the zoom
# level and the scale bar. The map frames are same-origin, so their documents
# can be read; a box's bottom in the page is the frame's top plus its own.
_MAP_BOX = """(box) => {
  window.scrollTo(0, 0);
  const frame = document.querySelector(box + ' iframe');
  const map = frame.getBoundingClientRect();
  const footer = document.querySelector('.st-key-pgr_footer').getBoundingClientRect();
  const edge = [...frame.contentDocument.querySelectorAll(
      '#value-legend, #anriss-legend, #zoom-debug, .maplibregl-ctrl-scale')]
    .filter(el => el.offsetParent !== null)
    .map(el => map.top + el.getBoundingClientRect().bottom);
  return {top: map.top, height: map.height, bottom: map.bottom, footer: footer.top,
          edge_bottom: Math.max(...edge), edge_items: edge.length};
}"""


@pytest.mark.parametrize("view", list(_MAPS))
def test_each_map_follows_the_window_height(page, app_url, view):
    """A fixed frame height made the map a strip with the browser zoomed out
    and cut its bottom edge off zoomed in; the zoom changes the window's size
    in CSS pixels, which is what the test sets."""
    path, box = _MAPS[view]
    page.set_viewport_size(_ZOOMED_IN)
    page.goto(f"{app_url}/{path}")
    page.locator(f"{box} iframe").wait_for(timeout=300_000)
    wait_for_rerun(page)
    zoomed_in = page.evaluate(_MAP_BOX, box)
    # Its bottom edge (legend, zoom level, scale bar) is in view, above the footer.
    assert zoomed_in["bottom"] <= zoomed_in["footer"] + 0.5, zoomed_in
    assert zoomed_in["edge_items"] >= 2, zoomed_in  # at least the zoom level and scale bar
    assert zoomed_in["edge_bottom"] <= zoomed_in["footer"] + 0.5, zoomed_in
    assert zoomed_in["height"] >= 250 - 0.5, zoomed_in

    page.set_viewport_size(_ZOOMED_OUT)
    page.wait_for_timeout(1_000)
    zoomed_out = page.evaluate(_MAP_BOX, box)
    # No strip: three quarters of the window or more, still above the footer.
    assert zoomed_out["height"] >= 0.75 * _ZOOMED_OUT["height"] - 0.5, zoomed_out
    assert zoomed_out["bottom"] <= zoomed_out["footer"] + 0.5, zoomed_out


# What the phone layout changes (app.css "Phones", map-controls.css/.ts).
_PHONE_LAYOUT = """() => {
  const box = (selector) => document.querySelector(selector).getBoundingClientRect();
  const title = box('h1.pgr-page-title');
  const expand = box('[data-testid="stExpandSidebarButton"]');
  const frame = document.querySelector('[class*="st-key-anriss_map_"] iframe');
  const boxes = [...frame.contentDocument.querySelectorAll('#tl-stack > *')]
    .filter(el => el.offsetParent !== null);
  const footer = document.querySelector('[data-testid="stLayoutWrapper"]:has(> .st-key-pgr_footer)');
  return {
    title_below_expand: title.top >= expand.bottom - 0.5,
    boxes: boxes.length,
    collapsed: boxes.filter(el => el.classList.contains('mc-collapsed')).length,
    footer_position: getComputedStyle(footer).position,
  };
}"""


def test_phone_layout(page, app_url):
    """A 390 px wide phone: nothing covers the title or the map."""
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(f"{app_url}/anriss?id={ANRISS_ID}")
    page.locator('[class*="st-key-anriss_map_"] iframe').wait_for(timeout=300_000)
    wait_for_rerun(page)
    page.wait_for_timeout(1_000)
    layout = page.evaluate(_PHONE_LAYOUT)
    assert layout["title_below_expand"], layout
    assert layout["boxes"] >= 2 and layout["collapsed"] == layout["boxes"], layout
    assert layout["footer_position"] == "static", layout
    expect(page.locator(".st-key-pgr_downloads_cue")).to_be_hidden()


def test_download_buttons_with_help_are_readable(page, app_url):
    """A button with help= sits in a tooltip wrapper; app.css must still reach it."""
    page.goto(f"{app_url}/gebaeudeschatten")
    sidebar = page.locator("[data-testid='stSidebar']")
    field = sidebar.get_by_label("Gebäude-ID (id_start)")
    field.wait_for(timeout=300_000)
    field.fill(str(GEBAEUDESCHATTEN_BUILDING))
    # Streamlit's English "Press Enter to submit form" stays hidden.
    expect(sidebar.get_by_test_id("InputInstructions")).to_be_hidden()
    sidebar.get_by_role("button", name="Gebäude anzeigen").click()

    # Streamlit also renders a hidden copy of the button outside the tooltip.
    button = page.locator(".st-key-gs_building_tif button >> visible=true")
    button.wait_for(timeout=120_000)
    color, background = _style(button, "color", "background-color")
    assert _contrast(color, background) >= 4.5
