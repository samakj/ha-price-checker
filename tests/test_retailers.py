"""Tests for the retailer classes and their shared helpers."""

from __future__ import annotations

import json
from typing import Any

import pytest

from custom_components.price_checker.retailers import (
    ItemCondition,
    LocaleCode,
    ProductInformation,
    ProductPageParseError,
    find_retailer_for_url,
    get_all_retailers,
    get_retailer,
)
from custom_components.price_checker.retailers.base import parse_price_text


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("£12.99", 12.99),
        ("£1,234.56", 1234.56),
        ("1.234,56 €", 1234.56),
        ("12,99 €", 12.99),
        ("EUR 7,5", 7.5),
        ("1 299,00 zł", 1299.0),
        ("$1,299", 1299.0),
        ("19", 19.0),
        ("no price", None),
        (None, None),
    ],
)
def test_parse_price_text(text, expected):
    """Prices in all common European and American formats are understood."""
    assert parse_price_text(text) == expected


def test_all_retailers_are_discovered():
    """Every module in the retailers folder is registered."""
    names = {retailer.name for retailer in get_all_retailers()}
    assert {
        "aldi",
        "alternate",
        "amazon",
        "b_and_q",
        "barnes_and_noble",
        "castorama",
        "coolblue",
        "costco",
        "euronics",
        "gamestop",
        "halfords",
        "ikea",
        "john_lewis",
        "ldlc",
        "marks_and_spencer",
        "obi",
        "staples",
        "superdrug",
        "thomann",
        "ulta",
        "wickes",
        "zappos",
        "asos",
        "dunelm",
        "ebuyer",
        "el_corte_ingles",
        "iceland",
        "komplett",
        "morele",
        "morrisons",
        "ocado",
        "power",
        "praxis",
        "sainsburys",
        "scan",
        "tchibo",
        "toolstation",
        "unieuro",
        "waitrose",
        "zalando",
        "ebay",
        "best_buy",
        "kroger",
        "etsy",
    } <= names
    assert "tesco" not in names


@pytest.mark.parametrize(
    ("url", "retailer_name", "locale_code", "item_identifier"),
    [
        ("https://www.amazon.de/Some-Thing/dp/B0ABCDEFGH/ref=sr_1_1?keywords=x", "amazon", "de", "B0ABCDEFGH"),
        ("https://amazon.co.uk/gp/product/b0abcdefgh", "amazon", "uk", "B0ABCDEFGH"),
        ("https://www.amazon.com/dp/B0ABCDEFGH", "amazon", "us", "B0ABCDEFGH"),
        # Addresses below are real product addresses from the retailer survey.
        (
            "https://www.johnlewis.com/sage-barista-touch-impress/brushed-stainless-steel/p113381222",
            "john_lewis",
            "uk",
            "113381222",
        ),
        (
            "https://www.costco.co.uk/Garden-Sheds-Patio/Outdoor-Storage/Lifetime-Shed-Model-60464E/p/486872",
            "costco",
            "uk",
            "486872",
        ),
        (
            "https://www.aldi.co.uk/product/the-fishmonger-tuna-chunks-in-spring-water-000000000000227567",
            "aldi",
            "uk",
            "000000000000227567",
        ),
        (
            "https://www.diy.com/departments/gallery-christmas-cushion-l-45cm-x-w-45cm/5055999261715_BQ.prd",
            "b_and_q",
            "uk",
            "5055999261715",
        ),
        ("https://www.wickes.co.uk/Drayton-Wiser-2nd-Generation-Thermostat-Kit-1/p/489502", "wickes", "uk", "489502"),
        (
            "https://www.ikea.com/gb/en/p/birgittaroenn-duvet-cover-and-2-pillowcases-white-50636664/",
            "ikea",
            "uk",
            "50636664",
        ),
        (
            "https://www.ikea.com/de/de/p/sundsoe-schrank-leuchtend-orange-fuer-draussen-innen-00642554/",
            "ikea",
            "de",
            "00642554",
        ),
        ("https://www.ikea.com/us/en/p/gullaberg-6-drawer-dresser-yellow-00593450/?x=1", "ikea", "us", "00593450"),
        ("https://www.ikea.com/se/sv/p/vimle-soffa-s49932385/", "ikea", "se", "s49932385"),
        ("https://www.halfords.com/car-repairs/car-checks/free-car-check-190230.html", "halfords", "uk", "190230"),
        (
            "https://www.halfords.com/tyres/goodyear/vector-all-season-4-vectorallseason4.html",
            "halfords",
            "uk",
            "vectorallseason4",
        ),
        (
            "https://www.marksandspencer.com/completely-choctastic-cupcake-selection-serves-12-/p/fdp60760721",
            "marks_and_spencer",
            "uk",
            "fdp60760721",
        ),
        (
            "https://www.superdrug.com/make-up/mascara/rimmel-thrill-seeker-mascara-black/p/869924?utm_source=x",
            "superdrug",
            "uk",
            "869924",
        ),
        ("https://www.thomann.de/de/alesis_nitro_max_kit.htm", "thomann", "de", "alesis_nitro_max_kit"),
        (
            "https://www.alternate.de/GIGABYTE/X870-GAMING-WIFI6-Mainboard/html/product/100081554",
            "alternate",
            "de",
            "100081554",
        ),
        ("https://www.obi.de/p/8200735/kuenstlicher-weihnachtsbaum-nagano-tannenbaum-180-cm", "obi", "de", "8200735"),
        (
            "https://www.castorama.fr/seche-serviettes-sauter-marapi-2/3410532200781_CAFR.prd",
            "castorama",
            "fr",
            "seche-serviettes-sauter-marapi-2/3410532200781",
        ),
        ("https://www.ldlc.com/fiche/PB00770905.html", "ldlc", "fr", "PB00770905"),
        ("https://www.coolblue.nl/product/952749/philips-27e1n1900ae-00.html", "coolblue", "nl", "952749"),
        (
            "https://www.euronics.it/gaming/playstation-5/giochi-sony-ps5/ea-sports-fc27-ps5/262009363.html",
            "euronics",
            "it",
            "262009363",
        ),
        (
            "https://www.staples.com/tru-red-brightwell-productivity-led-desk-lamp-white-tr62804/product_24610579",
            "staples",
            "us",
            "24610579",
        ),
        ("https://www.ulta.com/p/le-parfum-eau-de-parfum-pimprod2060498?sku=2660463", "ulta", "us", "pimprod2060498"),
        (
            "https://www.gamestop.com/toys-games/trading-cards/products/pokemon-binder-bundle/454308.html",
            "gamestop",
            "us",
            "454308",
        ),
        (
            "https://www.zappos.com/p/womens-ugg-ansley-light-grey-ii/product/7839419/color/888790",
            "zappos",
            "us",
            "7839419",
        ),
        (
            "https://www.barnesandnoble.com/w/the-bakery-dragon-and-the-giant-cookie/1149731561?ean=9798217118748",
            "barnes_and_noble",
            "us",
            "9798217118748",
        ),
        (
            "https://www.sainsburys.co.uk/groceries/product/sainsburys-standard-large-turkey-6-7-99kg",
            "sainsburys",
            "uk",
            "sainsburys-standard-large-turkey-6-7-99kg",
        ),
        (
            "https://www.sainsburys.co.uk/gol-ui/product/sainsburys-standard-large-turkey-6-7-99kg",
            "sainsburys",
            "uk",
            "sainsburys-standard-large-turkey-6-7-99kg",
        ),
        (
            "https://www.waitrose.com/ecom/products/no1-8-mini-british-beef-burgers/938203-836517-836518",
            "waitrose",
            "uk",
            "938203-836517-836518",
        ),
        ("https://groceries.morrisons.com/products/morrisons-carrots-1kg/108305527", "morrisons", "uk", "108305527"),
        ("https://www.ocado.com/products/m-s-8-mini-lamb-shish-kebabs/699483011", "ocado", "uk", "699483011"),
        (
            "https://www.iceland.co.uk/p/birds-eye-2-crispy-tempura-battered-chicken-breast-steaks-170g/6556.html",
            "iceland",
            "uk",
            "6556",
        ),
        (
            "https://www.ebuyer.com/pcspecialist-wraith-185-gaming-pc-ryzen-7-4k-gaming-705541#colcode=70554103",
            "ebuyer",
            "uk",
            "705541",
        ),
        (
            "https://www.toolstation.com/dewalt-dck344m2t-gb-18v-xr-brushless-cordless-3-piece-kit/pAC915",
            "toolstation",
            "uk",
            "AC915",
        ),
        (
            "https://www.dunelm.com/product/pack-of-6-bows-stripes-luxury-christmas-crackers-1000295925?defaultSkuId=31047147",
            "dunelm",
            "uk",
            "1000295925",
        ),
        (
            "https://www.asos.com/asos-design/asos-design-long-sleeve-denim-shirt/prd/211187620#colourWayId-211187621",
            "asos",
            "uk",
            "211187620",
        ),
        (
            "https://www.zalando.de/nike-performance-everyday-cush-crew-3-pack-sportsocken-whiteblack-n1244d06l-a11.html?_rfl=en",
            "zalando",
            "de",
            "nike-performance-everyday-cush-crew-3-pack-sportsocken-whiteblack-n1244d06l-a11",
        ),
        (
            "https://www.tchibo.de/products/129457247355/grobstrickpullover?article_id=166944378192",
            "tchibo",
            "de",
            "129457247355",
        ),
        (
            "https://www.praxis.nl/tegels-vloeren/laminaat/laminaat-planken/decomode-laminaat-aqua-kingsize-elba/10066476",
            "praxis",
            "nl",
            "10066476",
        ),
        (
            "https://www.elcorteingles.es/electronica/A48667360-4548736146624-pr-sony-alpha-a6700-negro/",
            "el_corte_ingles",
            "es",
            "electronica/A48667360",
        ),
        (
            "https://www.unieuro.it/online/MacBook/MacBook-Neo-13A18-Pro-chip-8GB-256GB-SSD---Argento-pidAPLMHFA4TA",
            "unieuro",
            "it",
            "APLMHFA4TA",
        ),
        (
            "https://www.power.no/mobil-og-foto/smartklokker-og-wearables/smartklokke/apple-watch-series-12-svart/p-4532349/",
            "power",
            "no",
            "4532349",
        ),
        (
            "https://www.komplett.no/product/1328175/gaming/gaming-utstyr/gamingheadset/steelseries-arctis-nova-7-sort?",
            "komplett",
            "no",
            "1328175",
        ),
        (
            "https://www.scan.co.uk/products/asus-rog-astral-nvidia-geforce-rtx-5090-gaming-oc-32gb-gddr7-ray-tracing-graphics-card-21760-core-26",
            "scan",
            "uk",
            "asus-rog-astral-nvidia-geforce-rtx-5090-gaming-oc-32gb-gddr7-ray-tracing-graphics-card-21760-core-26",
        ),
        (
            "https://www.morele.net/kawa-ziarnista-lavazza-qualita-oro-1-kg-italiano-classico-1-kg-kubki-600891627/",
            "morele",
            "pl",
            "600891627",
        ),
    ],
)
def test_find_retailer_for_url(url, retailer_name, locale_code, item_identifier):
    """Product addresses are matched to the right retailer, locale and item."""
    match = find_retailer_for_url(url)
    assert match is not None
    retailer, found_locale, found_identifier = match
    assert (retailer.name, found_locale, found_identifier) == (retailer_name, locale_code, item_identifier)


@pytest.mark.parametrize(
    "url",
    [
        "https://www.amazon.de/gp/cart/view.html",
        "https://www.amazon.xyz/dp/B0ABCDEFGH",
        "https://www.example.com/dp/B0ABCDEFGH",
        "https://www.johnlewis.com/search?search-term=kettle",
        "https://www.ikea.com/xx/yy/p/something-50636664/",
        "https://www.ikea.com/gb/en/cat/beds-bm003/",
        "https://www.barnesandnoble.com/w/the-bakery-dragon-and-the-giant-cookie/1149731561",
        "https://www.morele.net/marki/preyon-136944/",
        "https://www.scan.co.uk/3xs/configurator/scan-atom",
        "https://www.asos.com/men/shirts/cat/?cid=3602",
        "not an address",
        "https://www.halfords.com/accessibility.html",
        "https://www.halfords.com/car-servicing/advice/semi-synthetic-and-fully-synthetic-oil.html",
        "https://www.halfords.com/bikes/cyclecare/gears-service-2493.html",
    ],
)
def test_unsupported_urls(url):
    """Addresses that are not supported product pages are rejected."""
    assert find_retailer_for_url(url) is None


@pytest.mark.parametrize("retailer", get_all_retailers(), ids=lambda retailer: retailer.name)
def test_built_urls_parse_back(retailer):
    """``build_item_url`` and ``parse_url`` agree for every retailer."""
    for locale_code in retailer.locales:
        url = retailer.build_item_url(EXAMPLE_IDENTIFIERS[retailer.name], locale_code)
        assert retailer.parse_url(url) == (locale_code, EXAMPLE_IDENTIFIERS[retailer.name])


#: One valid item identifier for every retailer.
EXAMPLE_IDENTIFIERS = {
    "best_buy": "6447384",
    "ebay": "123456789012",
    "etsy": "1234567890",
    "kroger": "0001111041700",
    "aldi": "000000000000227567",
    "alternate": "100081554",
    "amazon": "B0ABCDEFGH",
    "b_and_q": "5055999261715",
    "barnes_and_noble": "9798217118748",
    "castorama": "seche-serviettes-sauter-marapi-2/3410532200781",
    "coolblue": "952749",
    "costco": "486872",
    "euronics": "262009363",
    "gamestop": "454308",
    "halfords": "vectorallseason4",
    "ikea": "50636664",
    "john_lewis": "113381222",
    "ldlc": "PB00770905",
    "marks_and_spencer": "fdp60760721",
    "obi": "8200735",
    "staples": "24610579",
    "superdrug": "869924",
    "thomann": "alesis_nitro_max_kit",
    "ulta": "pimprod2060498",
    "wickes": "489502",
    "zappos": "7839419",
    "asos": "211187620",
    "dunelm": "1000295925",
    "ebuyer": "705541",
    "el_corte_ingles": "electronica/A48667360",
    "iceland": "6556",
    "komplett": "1328175",
    "morele": "600891627",
    "morrisons": "108305527",
    "ocado": "699483011",
    "power": "4532349",
    "praxis": "10066476",
    "sainsburys": "sainsburys-standard-large-turkey-6-7-99kg",
    "scan": "asus-rog-astral-nvidia-geforce-rtx-5090-gaming-oc-32gb-gddr7-ray-tracing-graphics-card-21760-core-26",
    "tchibo": "129457247355",
    "toolstation": "AC915",
    "unieuro": "APLMHFA4TA",
    "waitrose": "938203-836517-836518",
    "zalando": "nike-performance-everyday-cush-crew-3-pack-sportsocken-whiteblack-n1244d06l-a11",
}


def test_ikea_uses_the_country_site():
    """IKEA countries share one host; the path picks the country."""
    ikea = get_retailer("ikea")
    assert ikea.build_item_url("50636664", LocaleCode.FRANCE) == "https://www.ikea.com/fr/fr/p/-50636664/"
    assert ikea.build_home_page_url(LocaleCode.SWEDEN) == "https://www.ikea.com/se/sv/"


AMAZON_PAGE = """
<html><body>
  <span id="productTitle"> Example Kettle </span>
  <div id="corePriceDisplay_desktop_feature_div">
    <span class="a-price a-text-price"><span class="a-offscreen">59,99 €</span></span>
    <span class="a-price"><span class="a-offscreen">49,99 €</span></span>
  </div>
  <input id="add-to-cart-button" type="submit">
</body></html>
"""


def test_amazon_parses_price_ignoring_crossed_out_price():
    """The buy box price is used, not the crossed out "was" price."""
    information = get_retailer("amazon").parse_product_page(AMAZON_PAGE, LocaleCode.GERMANY)
    assert information.price == 49.99
    assert information.currency == "EUR"
    assert information.available is True
    assert information.product_name == "Example Kettle"


def test_amazon_unavailable_item():
    """No purchase button and no price means the item is unavailable."""
    page = '<html><span id="productTitle">Gone</span><div id="availability">Currently unavailable.</div></html>'
    information = get_retailer("amazon").parse_product_page(page, LocaleCode.UNITED_KINGDOM)
    assert information.price is None
    assert information.available is False


def test_amazon_rejects_non_product_page():
    """A page that is not a product page raises instead of reporting no price."""
    with pytest.raises(ProductPageParseError):
        get_retailer("amazon").parse_product_page("<html><body>Hello</body></html>", LocaleCode.UNITED_KINGDOM)


def test_amazon_detects_captcha_page():
    """The robot check page is recognised as a block."""
    page = '<form action="/errors/validateCaptcha">Type the characters you see in this image</form>'
    assert get_retailer("amazon").is_blocked_page(page)


def _json_linked_data_page(document: object) -> str:
    return f'<html><h1>Name</h1><script type="application/ld+json">{json.dumps(document)}</script></html>'


def test_structured_data_retailer_reads_json_linked_data():
    """The shared reader finds the product inside an ``@graph``."""
    page = _json_linked_data_page(
        {
            "@context": "https://schema.org",
            "@graph": [
                {"@type": "BreadcrumbList"},
                {
                    "@type": "Product",
                    "name": "Gallery™ Cream &amp; Green Cushion",
                    "offers": {
                        "@type": "Offer",
                        "price": "10.00",
                        "priceCurrency": "GBP",
                        "availability": "https://schema.org/InStock",
                    },
                },
            ],
        }
    )
    information = get_retailer("b_and_q").parse_product_page(page, LocaleCode.UNITED_KINGDOM)
    assert information.price == 10.0
    assert information.currency == "GBP"
    assert information.available is True
    assert information.product_name == "Gallery™ Cream & Green Cushion"


def test_structured_data_retailer_uses_locale_currency_when_missing():
    """Marks & Spencer's data has no currency; the locale's is used."""
    page = _json_linked_data_page({"@type": "Product", "name": "Cupcakes", "offers": {"@type": "Offer", "price": 24}})
    information = get_retailer("marks_and_spencer").parse_product_page(page, LocaleCode.UNITED_KINGDOM)
    assert (information.price, information.currency, information.available) == (24.0, "GBP", True)


def test_structured_data_retailer_out_of_stock():
    """An offer marked out of stock is unavailable, but its price is kept."""
    page = _json_linked_data_page(
        {
            "@type": "Product",
            "name": "Mainboard",
            "offers": {"@type": "Offer", "price": "176.90", "priceCurrency": "EUR", "availability": "OutOfStock"},
        }
    )
    information = get_retailer("alternate").parse_product_page(page, LocaleCode.GERMANY)
    assert (information.price, information.available) == (176.9, False)


def test_structured_data_retailer_without_price_is_unavailable():
    """A product with no price at all cannot be bought."""
    page = _json_linked_data_page(
        {"@type": "Product", "name": "Gone", "offers": {"@type": "Offer", "availability": "InStock"}}
    )
    information = get_retailer("wickes").parse_product_page(page, LocaleCode.UNITED_KINGDOM)
    assert (information.price, information.available, information.product_name) == (None, False, "Gone")


def test_structured_data_retailer_rejects_page_without_product():
    """A page with no product data raises instead of reporting no price."""
    with pytest.raises(ProductPageParseError):
        get_retailer("john_lewis").parse_product_page("<html><h1>Search results</h1></html>", LocaleCode.UNITED_KINGDOM)


def test_price_specification_list_skips_crossed_out_price():
    """IKEA France and the US give the current and "was" prices in a list."""
    page = _json_linked_data_page(
        {
            "@type": "Product",
            "name": "HEMNES",
            "offers": {
                "@type": "Offer",
                "availability": "https://schema.org/InStock",
                "priceSpecification": [
                    {
                        "@type": "UnitPriceSpecification",
                        "price": "329",
                        "priceCurrency": "EUR",
                        "priceType": "https://schema.org/StrikethroughPrice",
                    },
                    {"@type": "UnitPriceSpecification", "price": "299", "priceCurrency": "EUR"},
                ],
            },
        }
    )
    information = get_retailer("ikea").parse_product_page(page, LocaleCode.FRANCE)
    assert (information.price, information.currency, information.available) == (299.0, "EUR", True)


def _product_group(variants: list[dict[str, Any]], canonical_address: str | None = None) -> str:
    canonical = f'<link rel="canonical" href="{canonical_address}">' if canonical_address else ""
    group = {"@type": "ProductGroup", "name": "ProductGroup 88cab8a3", "hasVariant": variants}
    return f'<html>{canonical}<script type="application/ld+json">{json.dumps(group)}</script></html>'


def _variant(name: str, address: str, price: str, **fields: str) -> dict[str, Any]:
    return {
        "@type": "Product",
        "name": name,
        "url": address,
        "offers": {"@type": "Offer", "price": price, "priceCurrency": "USD"},
        **fields,
    }


def test_variant_is_chosen_by_item_identifier():
    """Barnes & Noble lists every edition; the one with the item's EAN is used."""
    address = "https://www.barnesandnoble.com/w/the-bakery-dragon/1149731561"
    page = _product_group(
        [
            _variant("eBook", f"{address}?ean=9798217118762", "5.99"),
            _variant("Hardcover", f"{address}?ean=9798217118748", "19.99"),
            _variant("Audiobook", f"{address}?ean=2940201960643", "5.0"),
        ],
        canonical_address=address,
    )
    information = get_retailer("barnes_and_noble").parse_product_page(page, LocaleCode.UNITED_STATES, "9798217118748")
    assert (information.price, information.product_name) == (19.99, "Hardcover")


def test_variant_is_chosen_by_page_address():
    """Without an identifier, the variant whose address is the page's is used."""
    page = _product_group(
        [
            _variant("Tree 150 cm", "https://www.obi.de/p/8200734/tree-150", "79.99"),
            _variant("Tree 180 cm", "https://www.obi.de/p/8200735/tree-180", "99.99"),
        ],
        canonical_address="https://www.obi.de/p/8200735/tree-180",
    )
    information = get_retailer("obi").parse_product_page(page, LocaleCode.GERMANY)
    assert (information.price, information.product_name) == (99.99, "Tree 180 cm")


def test_variant_not_found_uses_lowest_price():
    """When no variant matches, the lowest price in the group is used."""
    page = _product_group([_variant("A", "https://x/a", "30"), _variant("B", "https://x/b", "20")])
    assert get_retailer("zappos").parse_product_page(page, LocaleCode.UNITED_STATES, "7839419").price == 20.0


def test_microdata_ignores_names_of_nested_scopes():
    """Thomann's product scope holds a breadcrumb whose first name is "Home"."""
    page = """<html><head><meta property="og:title" content="Alesis Nitro Max Kit"></head><body>
    <div itemscope itemtype="https://schema.org/Product">
      <ol itemscope itemtype="https://schema.org/BreadcrumbList">
        <li itemprop="itemListElement" itemscope itemtype="https://schema.org/ListItem">
          <span itemprop="name">Home</span>
        </li>
      </ol>
      <h1 itemprop="name">Alesis Nitro Max Kit</h1>
      <div itemprop="offers" itemscope itemtype="https://schema.org/Offer">
        <meta itemprop="price" content="398.00"><meta itemprop="priceCurrency" content="EUR">
        <link itemprop="availability" href="https://schema.org/InStock">
      </div>
    </div></body></html>"""
    information = get_retailer("thomann").parse_product_page(page, LocaleCode.GERMANY)
    assert information == ProductInformation(
        price=398.0, currency="EUR", available=True, product_name="Alesis Nitro Max Kit"
    )


def test_microdata_out_of_stock():
    """Microdata availability is understood."""
    page = (
        '<div itemscope itemtype="https://schema.org/Product"><meta itemprop="price" content="10">'
        '<link itemprop="availability" href="http://schema.org/OutOfStock"></div>'
    )
    assert get_retailer("thomann").parse_product_page(page, LocaleCode.GERMANY).available is False


# Cut down from a real ASOS product page: the page's own product, then a
# recommended product with a different price.
ASOS_PAGE = """<html><body><h1>ASOS DESIGN long sleeve denim shirt</h1>
<script>window.asos.pdp.config.product = {
    id: 211187620,
  };</script>
<script>window.asos.pdp.config.stockPrice = [
{"productId":211187620,"productPrice":{"current":{"value":40,"text":"£40.00"},"previous":{"value":40,"text":"£40.00"},"currency":"GBP"},"isInStock":%s,"variants":[]},
{"productId":210872426,"productPrice":{"current":{"value":42,"text":"£42.00"},"currency":"GBP"},"isInStock":true,"variants":[]}
];</script></body></html>"""


def test_asos_reads_the_page_product_price():
    """The price object of the product shown is used, not a recommended one."""
    information = get_retailer("asos").parse_product_page(ASOS_PAGE % "true", LocaleCode.UNITED_KINGDOM, "211187620")
    assert information == ProductInformation(
        price=40.0, currency="GBP", available=True, product_name="ASOS DESIGN long sleeve denim shirt"
    )


def test_asos_out_of_stock():
    """``isInStock: false`` means unavailable, with the price kept."""
    information = get_retailer("asos").parse_product_page(ASOS_PAGE % "false", LocaleCode.UNITED_KINGDOM)
    assert (information.price, information.available) == (40.0, False)


def test_asos_rejects_page_without_price_data():
    """A page without the price object raises instead of guessing."""
    with pytest.raises(ProductPageParseError):
        get_retailer("asos").parse_product_page("<html><h1>Search</h1></html>", LocaleCode.UNITED_KINGDOM)


# Cut down from a real Unieuro product page. "Non disponibile" here is a
# specification value ("dedicated graphics: none"), not the stock.
UNIEURO_PAGE = """<html><body><h1>Apple MacBook Neo 13" - Argento</h1>
<div class="current-price-wrapper"><span class="current-price"> € 749,00 </span></div>
<span>Scheda grafica dedicata : Non disponibile</span>
<script>{"productEan":"0195950850970","purchasable":true,"stock":{"stockLevel":73,"stockLevelStatus":"%s"}}</script>
</body></html>"""


def test_unieuro_reads_visible_price_and_stock_status():
    """Price from the visible price, stock from the embedded data."""
    information = get_retailer("unieuro").parse_product_page(UNIEURO_PAGE % "inStock", LocaleCode.ITALY)
    assert information == ProductInformation(
        price=749.0, currency="EUR", available=True, product_name='Apple MacBook Neo 13" - Argento'
    )


def test_unieuro_out_of_stock():
    """Any other stock status means unavailable."""
    assert get_retailer("unieuro").parse_product_page(UNIEURO_PAGE % "outOfStock", LocaleCode.ITALY).available is False


COSTCO_PAGE = """<html><head>
<meta property="og:title" content="Lifetime Storage Shed">
<meta property="og:type" content="og:product">
<meta property="product:price:amount" content="229.98">
<meta property="product:price:currency" content="GBP">
</head><body>{button}</body></html>"""


def test_costco_reads_open_graph_and_add_to_cart_button():
    """Costco has only Open Graph tags; stock comes from the "Add to cart" button."""
    page = COSTCO_PAGE.format(button='<button data-cy="addtocart-button-486872">Add to cart</button>')
    information = get_retailer("costco").parse_product_page(page, LocaleCode.UNITED_KINGDOM)
    assert information == ProductInformation(
        price=229.98, currency="GBP", available=True, product_name="Lifetime Storage Shed"
    )


def test_costco_without_add_to_cart_button_is_unavailable():
    """No "Add to cart" button means the item cannot be bought."""
    information = get_retailer("costco").parse_product_page(COSTCO_PAGE.format(button=""), LocaleCode.UNITED_KINGDOM)
    assert (information.price, information.available) == (229.98, False)


# Cut down from a real Akamai challenge page served by tesco.com.
AKAMAI_CHALLENGE_PAGE = """<!DOCTYPE html><html><body>
<script type="text/javascript" src="/yHvP/7ak0/U3/KRjl?v=a8cc4e53&amp;t=632410918"></script>
<div id="sec-if-cpt-container" role="main" style="display: none">
  <div class="behavioral-content"><p class="scf-akamai-protected-by">Powered and protected by</p></div>
</div></body></html>"""


@pytest.mark.parametrize("retailer", get_all_retailers(), ids=lambda retailer: retailer.name)
def test_akamai_challenge_page_is_a_block_for_every_retailer(retailer):
    """Akamai's bot check page is recognised whichever shop serves it."""
    assert retailer.is_blocked_page(AKAMAI_CHALLENGE_PAGE)


# Cut down from a real response from amazon.co.uk (status 202).
AWS_WAF_CHALLENGE_PAGE = """<!DOCTYPE html><html><head>
<script type="text/javascript">window.awsWafCookieDomainList = [];</script>
<script src="https://example.token.awswaf.com/challenge.js"></script>
</head><body><script>AwsWafIntegration.checkForceRefresh().then(() => {});</script>
</body></html>"""


@pytest.mark.parametrize("retailer", get_all_retailers(), ids=lambda retailer: retailer.name)
def test_aws_waf_challenge_page_is_a_block_for_every_retailer(retailer):
    """AWS WAF's challenge page is recognised whichever shop serves it."""
    assert retailer.is_blocked_page(AWS_WAF_CHALLENGE_PAGE)


def test_product_pages_are_not_blocks():
    """Ordinary product pages are not mistaken for bot check pages."""
    assert not get_retailer("amazon").is_blocked_page(AMAZON_PAGE)


# ----------------------------------------------------------------------
# Picture, seller, condition and delivery cost
# ----------------------------------------------------------------------


def _shipping(value: str, country: str | list[str] | None, currency: str = "GBP") -> dict[str, Any]:
    details: dict[str, Any] = {"shippingRate": {"@type": "MonetaryAmount", "value": value, "currency": currency}}
    if country:
        details["shippingDestination"] = {"@type": "DefinedRegion", "addressCountry": country}
    return details


def _wickes(product: dict[str, Any], extra_html: str = "") -> ProductInformation:
    script = json.dumps({"@type": "Product", "name": "Drill", **product})
    page = f'<html><script type="application/ld+json">{script}</script>{extra_html}</html>'
    return get_retailer("wickes").parse_product_page(page, LocaleCode.UNITED_KINGDOM)


def test_offer_details_come_from_the_cheapest_offer():
    """The seller, condition and delivery cost belong to the price shown."""
    information = _wickes(
        {
            "image": [{"@type": "ImageObject", "contentUrl": "//media.example/drill.jpg"}],
            "itemCondition": "https://schema.org/NewCondition",
            "offers": [
                {"price": "50", "priceCurrency": "GBP", "seller": {"name": "Expensive"}},
                {
                    "price": "40",
                    "priceCurrency": "GBP",
                    "seller": {"name": "Tools &amp; More"},
                    "itemCondition": "https://schema.org/UsedCondition",
                    "shippingDetails": _shipping("3.95", "GB"),
                },
            ],
        }
    )
    assert information == ProductInformation(
        price=40.0,
        currency="GBP",
        available=True,
        product_name="Drill",
        image_url="https://media.example/drill.jpg",
        seller="Tools & More",
        condition=ItemCondition.USED,
        delivery_cost=3.95,
    )


@pytest.mark.parametrize(
    ("shipping_details", "expected"),
    [
        (_shipping("0", "GB"), 0.0),
        ([_shipping("9.95", "GB"), _shipping("4.95", ["IE", "GB"]), _shipping("1", "DE")], 4.95),
        (_shipping("5", None), 5.0),
        (_shipping("5", "DE"), None),
        (_shipping("5", "GB", "EUR"), None),
        # IKEA names the country but no cost.
        ({"shippingDestination": {"addressCountry": "GB"}}, None),
        (None, None),
    ],
)
def test_delivery_cost(shipping_details, expected):
    """Only costs for the storefront's country count, and unknown is not free."""
    offer = {"price": "40", "priceCurrency": "GBP", "shippingDetails": shipping_details}
    assert _wickes({"offers": offer}).delivery_cost == expected


@pytest.mark.parametrize(
    ("address", "expected"),
    [
        ("http://shop.example/a.jpg", "https://shop.example/a.jpg"),
        ("/medias/a.jpg", "https://www.wickes.co.uk/medias/a.jpg"),
        ("data:image/gif;base64,R0lG", None),
        ("", None),
    ],
)
def test_image_falls_back_to_open_graph(address, expected):
    """The page's sharing image is used, as a full https address."""
    information = _wickes({"offers": {"price": "40"}}, f'<meta property="og:image" content="{address}">')
    assert information.image_url == expected


def test_country_codes():
    """Locale codes give the country delivered to."""
    assert LocaleCode.UNITED_KINGDOM.country_code == "GB"
    assert LocaleCode.GERMANY.country_code == "DE"
    assert LocaleCode.GLOBAL.country_code is None


@pytest.mark.parametrize(
    ("delivery", "expected"),
    [
        ('data-csa-c-delivery-price="GRATIS"', 0.0),
        ('data-csa-c-delivery-price="3,99 €"', 3.99),
        ('data-csa-c-delivery-price="GRATIS" data-csa-c-delivery-condition="erste Bestellung"', None),
        ('data-csa-c-delivery-price=""', None),
    ],
)
def test_amazon_offer_details(delivery, expected):
    """Free delivery that depends on a condition is not reported as free."""
    page = AMAZON_PAGE + (
        '<img id="landingImage" src="https://m.example/small.jpg" data-old-hires="https://m.example/large.jpg">'
        f'<a id="sellerProfileTriggerId">Kettle World</a><span {delivery}></span>'
    )
    information = get_retailer("amazon").parse_product_page(page, LocaleCode.GERMANY)
    assert information.image_url == "https://m.example/large.jpg"
    assert information.seller == "Kettle World"
    assert information.delivery_cost == expected
