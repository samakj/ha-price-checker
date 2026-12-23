"""Survey online retailers: can their product pages be scraped with plain requests?

For each retailer in ``RETAILERS`` this does what the integration would do:

1. Load the home page with the same browser headers the integration uses.
2. Find a product link on it, wait a few seconds, and load that product page
   with the home page as the referrer.

It records the status of each page, whether it was a bot check or block
page, whether the product page carries machine readable price data
(schema.org JSON linked data, microdata or Open Graph product tags), and
which bot protection or content delivery network shows up in the response
headers, cookies and page.

Each site gets at most two requests. A few sites are surveyed at once, but
requests to the same site are always one after the other.

Results reflect one attempt, from one network, at one time. Run it from the
repository root with the development environment active:

    python scripts/survey_retailers.py                     # every retailer
    python scripts/survey_retailers.py --only argos currys # some of them
    python scripts/survey_retailers.py --json results.json # keep raw results

The Markdown table it prints is the one in ``docs/retailer_survey.md``.
"""

from __future__ import annotations

import argparse
import asyncio
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
import random
import re
import sys
from urllib.parse import urljoin, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import aiohttp
    from bs4 import BeautifulSoup

    from custom_components.price_checker.browser_profiles import BROWSER_PROFILES
    from custom_components.price_checker.retailers.base import (
        find_json_linked_data_products,
        read_json_linked_data_offer,
    )
except ModuleNotFoundError as missing_module_error:
    sys.exit(f"error: {missing_module_error}. Set up the development environment first; see docs/development.md.")


@dataclass(frozen=True)
class SurveyedRetailer:
    """A retailer to survey.

    ``product_link_pattern`` matches the path of the retailer's product
    pages, and is used to find one on the home page. ``product_page_url``
    is a known product page, used instead when set (many shops build their
    product links in the browser, so none can be found in the home page).
    """

    name: str
    country: str
    home_page_url: str
    product_link_pattern: str
    accept_language: str = "en-GB,en;q=0.9"
    product_page_url: str | None = None


_GERMAN = "de-DE,de;q=0.9,en;q=0.8"
_AMERICAN = "en-US,en;q=0.9"
_FRENCH = "fr-FR,fr;q=0.9,en;q=0.8"
_DUTCH = "nl-NL,nl;q=0.9,en;q=0.8"
_SPANISH = "es-ES,es;q=0.9,en;q=0.8"
_ITALIAN = "it-IT,it;q=0.9,en;q=0.8"
_SWEDISH = "sv-SE,sv;q=0.9,en;q=0.8"
_NORWEGIAN = "nb-NO,nb;q=0.9,no;q=0.8,en;q=0.7"
_POLISH = "pl-PL,pl;q=0.9,en;q=0.8"
_SWISS_GERMAN = "de-CH,de;q=0.9,en;q=0.8"

RETAILERS: tuple[SurveyedRetailer, ...] = (
    # United Kingdom: general and marketplaces
    SurveyedRetailer("Amazon UK", "UK", "https://www.amazon.co.uk/", r"/dp/[A-Z0-9]{10}"),
    SurveyedRetailer("eBay UK", "UK", "https://www.ebay.co.uk/", r"/itm/\d{9,15}"),
    SurveyedRetailer("Argos", "UK", "https://www.argos.co.uk/", r"/product/\d+"),
    SurveyedRetailer("John Lewis", "UK", "https://www.johnlewis.com/", r"/p\d{5,}"),
    SurveyedRetailer("Very", "UK", "https://www.very.co.uk/", r"/\d+\.prd"),
    SurveyedRetailer("Costco UK", "UK", "https://www.costco.co.uk/", r"/p/\d+"),
    SurveyedRetailer(
        "The Range", "UK", "https://www.therange.co.uk/", r"/[a-z0-9-]+/[a-z0-9-]+/#?\d*$|/[a-z0-9-]+-\d{5,}"
    ),
    # United Kingdom: groceries
    SurveyedRetailer("Tesco", "UK", "https://www.tesco.com/", r"/(?:shop|groceries)/en-GB/products/\d+"),
    SurveyedRetailer(
        "Sainsbury's",
        "UK",
        "https://www.sainsburys.co.uk/",
        r"/gol-ui/product/[^\"?#]+",
        product_page_url="https://www.sainsburys.co.uk/groceries/product/sainsburys-standard-large-turkey-6-7-99kg",
    ),
    SurveyedRetailer("Asda", "UK", "https://www.asda.com/groceries", r"/groceries/product/[^\"?#]+/\d+"),
    SurveyedRetailer(
        "Morrisons",
        "UK",
        "https://groceries.morrisons.com/",
        r"/products/[^\"?#]+/\d+",
        product_page_url="https://groceries.morrisons.com/products/morrisons-carrots-1kg/108305527",
    ),
    SurveyedRetailer(
        "Waitrose",
        "UK",
        "https://www.waitrose.com/",
        r"/ecom/products/[^\"?#]+",
        product_page_url="https://www.waitrose.com/ecom/products/no1-8-mini-british-beef-burgers/938203-836517-836518",
    ),
    SurveyedRetailer(
        "Ocado",
        "UK",
        "https://www.ocado.com/",
        r"/products/[^\"?#]+",
        product_page_url="https://www.ocado.com/products/m-s-8-mini-lamb-shish-kebabs/699483011",
    ),
    SurveyedRetailer(
        "Iceland",
        "UK",
        "https://www.iceland.co.uk/",
        r"/p/[^\"?#]+/\d+\.html",
        product_page_url="https://www.iceland.co.uk/p/birds-eye-2-crispy-tempura-battered-chicken-breast-steaks-170g/6556.html",
    ),
    SurveyedRetailer("Aldi UK", "UK", "https://www.aldi.co.uk/", r"/product/[^\"?#]+-\d+"),
    SurveyedRetailer("Lidl UK", "UK", "https://www.lidl.co.uk/", r"/p/[^\"?#]+/p\d+"),
    # United Kingdom: electronics
    SurveyedRetailer("Currys", "UK", "https://www.currys.co.uk/", r"/products/[^\"?#]+-\d+\.html"),
    SurveyedRetailer("AO.com", "UK", "https://ao.com/", r"/product/[^\"?#]+"),
    SurveyedRetailer(
        "Scan",
        "UK",
        "https://www.scan.co.uk/",
        r"/products/[^\"?#]+",
        product_page_url="https://www.scan.co.uk/products/asus-rog-astral-nvidia-geforce-rtx-5090-gaming-oc-32gb-gddr7-ray-tracing-graphics-card-21760-core-26",
    ),
    SurveyedRetailer(
        "Ebuyer",
        "UK",
        "https://www.ebuyer.com/",
        r"/\d{5,}-[^\"?#]+",
        product_page_url="https://www.ebuyer.com/pcspecialist-wraith-185-gaming-pc-ryzen-7-7800x3d-rtx-5070-12gb-16gb-ram-1tb-ssd-4k-gaming-705541",
    ),
    SurveyedRetailer(
        "CeX",
        "UK",
        "https://uk.webuy.com/",
        r"/product-detail\?id=[^\"&#]+",
        product_page_url="https://uk.webuy.com/product-detail?id=SPS5D825GBW003",
    ),
    # United Kingdom: home, garden and tools
    SurveyedRetailer("B&Q", "UK", "https://www.diy.com/", r"/departments/[^\"?#]+/\d+_BQ\.prd"),
    SurveyedRetailer(
        "Screwfix",
        "UK",
        "https://www.screwfix.com/",
        r"/p/[^\"?#]+/\d+[a-z]?",
        product_page_url="https://www.screwfix.com/p/screwfix-christmas-fleece-navy-large-40-chest/290lc",
    ),
    SurveyedRetailer(
        "Toolstation",
        "UK",
        "https://www.toolstation.com/",
        r"/[^\"?#]+/p\d+",
        product_page_url="https://www.toolstation.com/dewalt-dck344m2t-gb-18v-xr-brushless-cordless-3-piece-kit/pAC915",
    ),
    SurveyedRetailer("Wickes", "UK", "https://www.wickes.co.uk/", r"/[^\"?#]+/p/\d+"),
    SurveyedRetailer(
        "Dunelm",
        "UK",
        "https://www.dunelm.com/",
        r"/product/[^\"?#]+-\d+",
        product_page_url="https://www.dunelm.com/product/pack-of-6-bows-stripes-luxury-christmas-crackers-1000295925",
    ),
    SurveyedRetailer("IKEA UK", "UK", "https://www.ikea.com/gb/en/", r"/gb/en/p/[^\"?#]+-\d+/?"),
    SurveyedRetailer("Halfords", "UK", "https://www.halfords.com/", r"/[^\"?#]+-\d{6}\.html"),
    SurveyedRetailer(
        "Lakeland",
        "UK",
        "https://www.lakeland.co.uk/",
        r"/\d{5}/[^\"?#]+",
        product_page_url="https://www.lakeland.co.uk/products/lakeland-large-roasting-tin-with-pouring-lip",
    ),
    # United Kingdom: fashion, health and beauty, toys
    SurveyedRetailer(
        "Next",
        "UK",
        "https://www.next.co.uk/",
        r"/style/[a-z0-9]+/[a-z0-9-]+",
        product_page_url="https://www.next.co.uk/style/sv191604/c38422",
    ),
    SurveyedRetailer("Marks & Spencer", "UK", "https://www.marksandspencer.com/", r"/[^\"?#]+/p/[a-z0-9]+"),
    SurveyedRetailer(
        "ASOS",
        "UK",
        "https://www.asos.com/",
        r"/prd/\d+",
        product_page_url="https://www.asos.com/asos-design/asos-design-long-sleeve-denim-shirt-in-raw-indigo-herringbone/prd/211187620",
    ),
    SurveyedRetailer("JD Sports", "UK", "https://www.jdsports.co.uk/", r"/product/[^\"?#]+/\d+/?"),
    SurveyedRetailer("Selfridges", "UK", "https://www.selfridges.com/GB/en/", r"/GB/en/cat/[^\"?#]+_R\d+/?"),
    SurveyedRetailer("Boots", "UK", "https://www.boots.com/", r"/[a-z0-9-]+-\d{7,8}$"),
    SurveyedRetailer("Superdrug", "UK", "https://www.superdrug.com/", r"/p/\d+"),
    SurveyedRetailer("Smyths Toys", "UK", "https://www.smythstoys.com/uk/en-gb/", r"/uk/en-gb/[^\"?#]+/p/\d+"),
    # Germany
    SurveyedRetailer("Amazon Germany", "DE", "https://www.amazon.de/", r"/dp/[A-Z0-9]{10}", _GERMAN),
    SurveyedRetailer("MediaMarkt", "DE", "https://www.mediamarkt.de/", r"/de/product/_[^\"?#]+-\d+\.html", _GERMAN),
    SurveyedRetailer(
        "Otto",
        "DE",
        "https://www.otto.de/",
        r"/p/[^\"?#]+",
        _GERMAN,
        product_page_url="https://www.otto.de/p/kaffeevollautomat-5kes8557epl-C1877199403/",
    ),
    SurveyedRetailer(
        "Zalando",
        "DE",
        "https://www.zalando.de/",
        r"/[a-z0-9-]+-[a-z0-9]{9}-[a-z0-9]{3}\.html",
        _GERMAN,
        product_page_url="https://www.zalando.de/nike-performance-everyday-cush-crew-3-pack-sportsocken-whiteblack-n1244d06l-a11.html",
    ),
    SurveyedRetailer("Saturn", "DE", "https://www.saturn.de/", r"/de/product/_[^\"?#]+-\d+\.html", _GERMAN),
    SurveyedRetailer("Lidl Germany", "DE", "https://www.lidl.de/", r"/p/[^\"?#]+/p\d+", _GERMAN),
    SurveyedRetailer(
        "dm",
        "DE",
        "https://www.dm.de/",
        r"/[^\"?#]+-p\d{8,14}\.html",
        _GERMAN,
        product_page_url="https://www.dm.de/p/d/3167893/dmbio-trockenfruechte-apfelcrunchies",
    ),
    SurveyedRetailer(
        "Rossmann",
        "DE",
        "https://www.rossmann.de/de/",
        r"/de/[^\"?#]+/p/\d+",
        _GERMAN,
        product_page_url="https://www.rossmann.de/de/pflege-und-duft-weleda-inspire-shower-cream-granatapfel/p/7611916125720",
    ),
    SurveyedRetailer("Thomann", "DE", "https://www.thomann.de/de/", r"/de/[a-z0-9_]+\.htm$", _GERMAN),
    SurveyedRetailer("Alternate", "DE", "https://www.alternate.de/", r"/html/product/\d+|/product/\d+", _GERMAN),
    SurveyedRetailer("Cyberport", "DE", "https://www.cyberport.de/", r"/pdp/[^\"?#]+", _GERMAN),
    SurveyedRetailer(
        "notebooksbilliger.de", "DE", "https://www.notebooksbilliger.de/", r"/[a-z0-9_+-]+[-+]\d{5,}$", _GERMAN
    ),
    SurveyedRetailer("Conrad", "DE", "https://www.conrad.de/", r"/de/p/[^\"?#]+-\d+\.html", _GERMAN),
    SurveyedRetailer("Galaxus Germany", "DE", "https://www.galaxus.de/de", r"/de/s\d+/product/[^\"?#]+-\d+", _GERMAN),
    SurveyedRetailer(
        "Tchibo",
        "DE",
        "https://www.tchibo.de/",
        r"/[^\"?#]+-p\d+\.html",
        _GERMAN,
        product_page_url="https://www.tchibo.de/products/129457247355/grobstrickpullover?article_id=166944378192",
    ),
    SurveyedRetailer("IKEA Germany", "DE", "https://www.ikea.com/de/de/", r"/de/de/p/[^\"?#]+-\d{8}/?", _GERMAN),
    SurveyedRetailer("Bauhaus", "DE", "https://www.bauhaus.info/", r"/[^\"?#]+/p/\d+", _GERMAN),
    SurveyedRetailer("OBI", "DE", "https://www.obi.de/", r"/p/\d+", _GERMAN),
    SurveyedRetailer(
        "Hornbach",
        "DE",
        "https://www.hornbach.de/",
        r"/p/[^\"?#]+/\d+/?",
        _GERMAN,
        product_page_url="https://www.hornbach.de/conf/jungborn-ventitre-badmoebel-konfigurator/12052692/",
    ),
    SurveyedRetailer("Douglas", "DE", "https://www.douglas.de/de", r"/de/p/\d+", _GERMAN),
    SurveyedRetailer("Kaufland", "DE", "https://www.kaufland.de/", r"/product/\d+/?", _GERMAN),
    SurveyedRetailer("Decathlon Germany", "DE", "https://www.decathlon.de/", r"/p/[^\"?#]+/_/R-p-[^\"?#]+", _GERMAN),
    SurveyedRetailer("LEGO Germany", "DE", "https://www.lego.com/de-de", r"/de-de/product/[^\"?#]+", _GERMAN),
    # France
    SurveyedRetailer("Amazon France", "FR", "https://www.amazon.fr/", r"/dp/[A-Z0-9]{10}", _FRENCH),
    SurveyedRetailer("Fnac", "FR", "https://www.fnac.com/", r"/a\d+/[^\"?#]+", _FRENCH),
    SurveyedRetailer("Darty", "FR", "https://www.darty.com/", r"/nav/achat/[^\"?#]+\.html", _FRENCH),
    SurveyedRetailer("Boulanger", "FR", "https://www.boulanger.com/", r"/ref/\d+", _FRENCH),
    SurveyedRetailer("Cdiscount", "FR", "https://www.cdiscount.com/", r"/f-\d+-[^\"?#]+\.html", _FRENCH),
    SurveyedRetailer("Leroy Merlin", "FR", "https://www.leroymerlin.fr/", r"/produits/[^\"?#]+-\d+\.html", _FRENCH),
    SurveyedRetailer("Decathlon France", "FR", "https://www.decathlon.fr/", r"/p/[^\"?#]+/_/R-p-[^\"?#]+", _FRENCH),
    SurveyedRetailer("Carrefour", "FR", "https://www.carrefour.fr/", r"/p/[^\"?#]+-\d{8,13}", _FRENCH),
    SurveyedRetailer("Castorama", "FR", "https://www.castorama.fr/", r"/[^\"?#]+_CAFR\.prd", _FRENCH),
    SurveyedRetailer("IKEA France", "FR", "https://www.ikea.com/fr/fr/", r"/fr/fr/p/[^\"?#]+-\d{8}/?", _FRENCH),
    SurveyedRetailer("LDLC", "FR", "https://www.ldlc.com/", r"/fiche/PB\d+\.html", _FRENCH),
    SurveyedRetailer("Sephora France", "FR", "https://www.sephora.fr/", r"/p/[^\"?#]+\.html", _FRENCH),
    # Netherlands
    SurveyedRetailer("bol", "NL", "https://www.bol.com/nl/nl/", r"/nl/nl/p/[^\"?#]+/\d+/?", _DUTCH),
    SurveyedRetailer("Coolblue", "NL", "https://www.coolblue.nl/", r"/product/\d+/[^\"?#]+", _DUTCH),
    SurveyedRetailer("Albert Heijn", "NL", "https://www.ah.nl/", r"/producten/product/wi\d+", _DUTCH),
    SurveyedRetailer(
        "MediaMarkt Netherlands", "NL", "https://www.mediamarkt.nl/", r"/nl/product/_[^\"?#]+-\d+\.html", _DUTCH
    ),
    SurveyedRetailer("Gamma", "NL", "https://www.gamma.nl/", r"/assortiment/[^\"?#]+/p/[A-Z]?\d+", _DUTCH),
    SurveyedRetailer(
        "Praxis",
        "NL",
        "https://www.praxis.nl/",
        r"/[^\"?#]+/\d{7,}$",
        _DUTCH,
        product_page_url="https://www.praxis.nl/tegels-vloeren/laminaat/laminaat-planken/decomode-laminaat-aqua-kingsize-elba-4-zijdige-v-groef-waterbestendig-8mm-2-535m2/10066476",
    ),
    SurveyedRetailer("Wehkamp", "NL", "https://www.wehkamp.nl/", r"/[^\"?#]+-\d{6,}/?$", _DUTCH),
    SurveyedRetailer("IKEA Netherlands", "NL", "https://www.ikea.com/nl/nl/", r"/nl/nl/p/[^\"?#]+-\d{8}/?", _DUTCH),
    # Spain
    SurveyedRetailer("Amazon Spain", "ES", "https://www.amazon.es/", r"/dp/[A-Z0-9]{10}", _SPANISH),
    SurveyedRetailer(
        "El Corte Ingl\u00e9s",
        "ES",
        "https://www.elcorteingles.es/",
        r"/\d{3}A\d+-[^\"?#]+",
        _SPANISH,
        product_page_url="https://www.elcorteingles.es/electronica/A48667360-4548736146624-pr-sony-alpha-a6700-camara-evil-aps-c-cuerpo-con-sensor-cmos-exmor-r-bionz-xr-de-26-mp-ilce6700bcec-negro/",
    ),
    SurveyedRetailer(
        "PcComponentes", "ES", "https://www.pccomponentes.com/", r"^/[a-z0-9]+(?:-[a-z0-9]+){3,}$", _SPANISH
    ),
    SurveyedRetailer("Decathlon Spain", "ES", "https://www.decathlon.es/es/", r"/p/[^\"?#]+/_/R-p-[^\"?#]+", _SPANISH),
    SurveyedRetailer(
        "MediaMarkt Spain", "ES", "https://www.mediamarkt.es/", r"/es/product/_[^\"?#]+-\d+\.html", _SPANISH
    ),
    SurveyedRetailer("IKEA Spain", "ES", "https://www.ikea.com/es/es/", r"/es/es/p/[^\"?#]+-\d{8}/?", _SPANISH),
    # Italy
    SurveyedRetailer("Amazon Italy", "IT", "https://www.amazon.it/", r"/dp/[A-Z0-9]{10}", _ITALIAN),
    SurveyedRetailer(
        "Unieuro",
        "IT",
        "https://www.unieuro.it/",
        r"/online/[^\"?#]+-pid\d+",
        _ITALIAN,
        product_page_url="https://www.unieuro.it/online/MacBook/MacBook-Neo-13A18-Pro-chip-6core-CPU-5core-GPU-8GB-256GB-SSD---Argento-pidAPLMHFA4TA",
    ),
    SurveyedRetailer("MediaWorld", "IT", "https://www.mediaworld.it/", r"/it/product/_[^\"?#]+-\d+\.html", _ITALIAN),
    SurveyedRetailer("Euronics Italy", "IT", "https://www.euronics.it/", r"/[^\"?#]+/\d{6,}\.html", _ITALIAN),
    SurveyedRetailer("IKEA Italy", "IT", "https://www.ikea.com/it/it/", r"/it/it/p/[^\"?#]+-\d{8}/?", _ITALIAN),
    # Nordic countries
    SurveyedRetailer("Elgiganten", "SE", "https://www.elgiganten.se/", r"/product/[^\"?#]+/\d+", _SWEDISH),
    SurveyedRetailer(
        "Clas Ohlson",
        "SE",
        "https://www.clasohlson.com/se/",
        r"/se/[^\"?#]+/p/[\d-]+",
        _SWEDISH,
        product_page_url="https://www.clasohlson.com/se/Oral-B-iO-2-eltandborste,-3-borstlagen/p/44-9856",
    ),
    SurveyedRetailer("Jula", "SE", "https://www.jula.se/", r"/catalog/[^\"?#]+-\d{6}/?", _SWEDISH),
    SurveyedRetailer("IKEA Sweden", "SE", "https://www.ikea.com/se/sv/", r"/se/sv/p/[^\"?#]+-\d{8}/?", _SWEDISH),
    SurveyedRetailer(
        "Power",
        "NO",
        "https://www.power.no/",
        r"/[^\"?#]+/p-\d+/?",
        _NORWEGIAN,
        product_page_url="https://www.power.no/mobil-og-foto/smartklokker-og-wearables/smartklokke/apple-watch-series-12-gps-46-mm-svart-aluminium-svart-sport-band-ml/p-4532349/",
    ),
    SurveyedRetailer(
        "Komplett",
        "NO",
        "https://www.komplett.no/",
        r"/product/\d+/[^\"?#]+",
        _NORWEGIAN,
        product_page_url="https://www.komplett.no/product/1328175/gaming/gaming-utstyr/gamingheadset/steelseries-arctis-nova-7-gen-2-traadloest-gamingheadset-sort",
    ),
    # Poland
    SurveyedRetailer("Allegro", "PL", "https://allegro.pl/", r"/oferta/[^\"?#]+-\d+", _POLISH),
    SurveyedRetailer("x-kom", "PL", "https://www.x-kom.pl/", r"/p/\d+-[^\"?#]+", _POLISH),
    SurveyedRetailer(
        "Morele",
        "PL",
        "https://www.morele.net/",
        r"/[^\"?#]+-\d{6,}/$",
        _POLISH,
        product_page_url="https://www.morele.net/kawa-ziarnista-lavazza-qualita-oro-1-kg-italiano-classico-1-kg-kubki-600891627/",
    ),
    # Switzerland
    SurveyedRetailer("Digitec", "CH", "https://www.digitec.ch/de", r"/de/s\d+/product/[^\"?#]+-\d+", _SWISS_GERMAN),
    SurveyedRetailer(
        "Galaxus Switzerland", "CH", "https://www.galaxus.ch/de", r"/de/s\d+/product/[^\"?#]+-\d+", _SWISS_GERMAN
    ),
    # United States
    SurveyedRetailer(
        "Walmart",
        "US",
        "https://www.walmart.com/",
        r"/ip/[^\"?#]+/\d+",
        _AMERICAN,
        product_page_url="https://www.walmart.com/ip/Olay-Face-Moisturizer-Regenerist-Micro-Sculpting-Anti-Aging-Cream-Niacinamide-1-7-oz/10322186",
    ),
    SurveyedRetailer(
        "Target",
        "US",
        "https://www.target.com/",
        r"/p/[^\"?#]+/-/A-\d+",
        _AMERICAN,
        product_page_url="https://www.target.com/p/colourpop-hunny-pot-lip-mask-and-scrub-duo-0-51oz/-/A-92296407",
    ),
    SurveyedRetailer(
        "Best Buy",
        "US",
        "https://www.bestbuy.com/",
        r"/site/[^\"?#]+/\d+\.p",
        _AMERICAN,
        product_page_url="https://www.bestbuy.com/product/insignia-65-inch-class-f50-series-led-4k-uhd-smart-fire-tv/J2FPJK9Z2J/sku/6672634",
    ),
    SurveyedRetailer(
        "Home Depot",
        "US",
        "https://www.homedepot.com/",
        r"/p/[^\"?#]+/\d+",
        _AMERICAN,
        product_page_url="https://www.homedepot.com/p/RYOBI-40V-120-MPH-550-CFM-Cordless-Battery-Leaf-Blower-With-4-0-Ah-Battery-and-Charger-RY40LB01K/327354338",
    ),
    SurveyedRetailer("Newegg", "US", "https://www.newegg.com/", r"/p/[A-Z0-9-]+", _AMERICAN),
    SurveyedRetailer("Amazon US", "US", "https://www.amazon.com/", r"/dp/[A-Z0-9]{10}", _AMERICAN),
    SurveyedRetailer(
        "Lowe's",
        "US",
        "https://www.lowes.com/",
        r"/pd/[^\"?#]+/\d+",
        _AMERICAN,
        product_page_url="https://www.lowes.com/pd/CRAFTSMAN-V20-20-Volt-Max-Variable-Speed-Cordless-Reciprocating-Saw-Battery-Not-Included/1003094438",
    ),
    SurveyedRetailer(
        "Costco US", "US", "https://www.costco.com/", r"\.product\.\d+\.html|/p/-/[^\"?#]+/\d+", _AMERICAN
    ),
    SurveyedRetailer("Kohl's", "US", "https://www.kohls.com/", r"/product/prd-\d+", _AMERICAN),
    SurveyedRetailer("Macy's", "US", "https://www.macys.com/", r"/shop/product/[^\"#]+ID=\d+", _AMERICAN),
    SurveyedRetailer("B&H Photo", "US", "https://www.bhphotovideo.com/", r"/c/product/\d+-REG/", _AMERICAN),
    SurveyedRetailer("Wayfair", "US", "https://www.wayfair.com/", r"/pdp/[^\"?#]+", _AMERICAN),
    SurveyedRetailer("Chewy", "US", "https://www.chewy.com/", r"/[^\"?#]+/dp/\d+", _AMERICAN),
    SurveyedRetailer("CVS", "US", "https://www.cvs.com/", r"/shop/[^\"?#]+-prodid-\d+", _AMERICAN),
    SurveyedRetailer(
        "Walgreens",
        "US",
        "https://www.walgreens.com/",
        r"/store/c/[^\"?#]+/ID=[^\"?#]+-product",
        _AMERICAN,
        product_page_url="https://www.walgreens.com/store/c/walgreens-rainbow-dreams-unicorn-styling-set/ID=300428074-product",
    ),
    SurveyedRetailer("Staples", "US", "https://www.staples.com/", r"/product_[A-Za-z0-9]+", _AMERICAN),
    SurveyedRetailer("Office Depot", "US", "https://www.officedepot.com/", r"/a/products/\d+/", _AMERICAN),
    SurveyedRetailer("Dick's Sporting Goods", "US", "https://www.dickssportinggoods.com/", r"/p/[^\"?#]+", _AMERICAN),
    SurveyedRetailer("REI", "US", "https://www.rei.com/", r"/product/\d+/", _AMERICAN),
    SurveyedRetailer("Sephora US", "US", "https://www.sephora.com/", r"/product/[^\"?#]+-P\d+", _AMERICAN),
    SurveyedRetailer("Ulta", "US", "https://www.ulta.com/", r"/p/[^\"?#]+-(?:pimprod|xlsImpprod)\d+", _AMERICAN),
    SurveyedRetailer("Nordstrom", "US", "https://www.nordstrom.com/", r"/s/[^\"?#]+/\d+", _AMERICAN),
    SurveyedRetailer("GameStop", "US", "https://www.gamestop.com/", r"/products/[^\"?#]+/\d+\.html", _AMERICAN),
    SurveyedRetailer("Micro Center", "US", "https://www.microcenter.com/", r"/product/\d+/", _AMERICAN),
    SurveyedRetailer("Kroger", "US", "https://www.kroger.com/", r"/p/[^\"?#]+/\d{13}", _AMERICAN),
    SurveyedRetailer("Petco", "US", "https://www.petco.com/", r"/product/[^\"?#]+", _AMERICAN),
    SurveyedRetailer("Williams Sonoma", "US", "https://www.williams-sonoma.com/", r"/products/[^\"?#]+", _AMERICAN),
    SurveyedRetailer("Crate & Barrel", "US", "https://www.crateandbarrel.com/", r"/[^\"?#]+/s\d{5,}", _AMERICAN),
    SurveyedRetailer("Zappos", "US", "https://www.zappos.com/", r"/p/[^\"?#]+/product/\d+", _AMERICAN),
    SurveyedRetailer("Barnes & Noble", "US", "https://www.barnesandnoble.com/", r"/w/[^\"?#]+/\d+", _AMERICAN),
    SurveyedRetailer("Etsy", "US", "https://www.etsy.com/", r"/listing/\d+", _AMERICAN),
    SurveyedRetailer("IKEA US", "US", "https://www.ikea.com/us/en/", r"/us/en/p/[^\"?#]+-\d{8}/?", _AMERICAN),
    SurveyedRetailer("LEGO US", "US", "https://www.lego.com/en-us", r"/en-us/product/[^\"?#]+", _AMERICAN),
)

# Evidence of bot protection or content delivery networks. Each entry:
# (label, header names, words in header values, cookie names, page text).
# Header and cookie names are lower case. A cookie name ending in ``*``
# matches any cookie starting with it. Page text is matched in lower case.
_PROTECTION_SIGNS: tuple[tuple[str, tuple[str, ...], tuple[str, ...], tuple[str, ...], tuple[str, ...]], ...] = (
    (
        "Akamai Bot Manager",
        (),
        (),
        ("_abck", "bm_sz", "ak_bmsc", "bm_sv", "bm_mi"),
        ("sec-if-cpt-container", "/akam/13/"),
    ),
    (
        "Akamai",
        ("akamai-grn", "x-akamai-transformed", "akamai-cache-status"),
        ("akamaighost", "akamainetstorage"),
        (),
        ("errors.edgesuite.net",),
    ),
    (
        "Cloudflare",
        ("cf-ray", "cf-cache-status"),
        ("cloudflare",),
        ("__cf_bm", "cf_clearance", "_cfuvid"),
        ("/cdn-cgi/challenge-platform/", "<title>just a moment"),
    ),
    (
        "Imperva (Incapsula)",
        ("x-iinfo",),
        ("imperva", "incapsula"),
        ("visid_incap_*", "incap_ses_*", "nlbi_*", "reese84"),
        ("_incapsula_resource",),
    ),
    ("DataDome", ("x-datadome", "x-dd-b"), (), ("datadome",), ("captcha-delivery.com",)),
    ("HUMAN (PerimeterX)", (), (), ("_px", "_px2", "_px3", "_pxhd", "_pxvid"), ("px-captcha",)),
    ("Kasada", ("x-kpsdk-ct", "x-kpsdk-r"), (), (), ("kpsdk",)),
    ("AWS WAF", (), (), ("aws-waf-token",), ("awswafintegration",)),
    ("Amazon CloudFront", ("x-amz-cf-id",), ("cloudfront",), (), ()),
    ("Fastly", (), ("fastly",), (), ()),
    ("F5 BIG-IP", (), ("bigip",), ("ts01*", "bigipserver*"), ()),
)

_BLOCK_PAGE_TEXT = (
    "sec-if-cpt-container",
    "errors.edgesuite.net",
    "<title>access denied</title>",
    "captcha-delivery.com",
    "px-captcha",
    "<title>just a moment",
    "_incapsula_resource",
    "pardon our interruption",
    "/errors/validatecaptcha",
    "<title>robot check</title>",
    "awswafintegration",
    # A JavaScript challenge served with status 200 (Rossmann, Hornbach,
    # Clas Ohlson); its vendor does not name itself.
    "<title>client challenge</title>",
)
_BLOCK_STATUS_CODES = frozenset({401, 403, 405, 429, 503})

# Short evidence notes for the table, keyed by label; filled in per result.
type ProtectionFinding = tuple[str, str]


@dataclass
class PageResult:
    """What came back for one page."""

    url: str
    status: int | None = None
    final_url: str | None = None
    size: int = 0
    blocked: bool = False
    error: str | None = None


@dataclass
class SurveyResult:
    """Everything learned about one retailer."""

    name: str
    country: str
    home_page: PageResult
    product_page: PageResult | None = None
    product_link_found: bool = False
    price_data: list[str] = field(default_factory=list)
    #: (label, the evidence that showed it), for example
    #: ("Akamai Bot Manager", "_abck cookie").
    protection: list[ProtectionFinding] = field(default_factory=list)

    @property
    def verdict(self) -> str:
        """One word summary used in the table."""
        if self.home_page.error or self.home_page.status is None:
            return "Error"
        if self.home_page.blocked:
            return "Blocked"
        if self.home_page.status >= 400:
            # An error status that is not a known block (400, 404, 451 for
            # visitors from a country the shop does not serve) still means
            # the home page was refused.
            return "Home page refused"
        if self.product_page is None:
            return "Home page loads, product page not tested"
        if self.product_page.blocked or self.product_page.error:
            return "Product page blocked" if self.product_page.blocked else "Error"
        if self.price_data:
            return "Works"
        return "No price data"


# ----------------------------------------------------------------------
# Surveying
# ----------------------------------------------------------------------


def _build_headers(accept_language: str, url: str, referrer: str | None) -> dict[str, str]:
    """The headers the integration sends, using its Chrome on Windows profile."""
    profile = BROWSER_PROFILES[0]
    headers = {
        "User-Agent": profile.user_agent,
        "Accept": profile.accept,
        "Accept-Language": accept_language,
        "Accept-Encoding": "gzip, deflate",
        **profile.extra_headers,
    }
    if referrer:
        headers["Referer"] = referrer
        headers["Sec-Fetch-Site"] = (
            "same-origin" if urlparse(referrer).hostname == urlparse(url).hostname else "cross-site"
        )
    else:
        headers["Sec-Fetch-Site"] = "none"
    return headers


async def _async_load(
    client_session: aiohttp.ClientSession,
    retailer: SurveyedRetailer,
    url: str,
    referrer: str | None,
    evidence: set[str],
) -> tuple[PageResult, str]:
    """Load one page, noting signs of protection in ``evidence``."""
    result = PageResult(url=url)
    try:
        async with client_session.get(
            url, headers=_build_headers(retailer.accept_language, url, referrer), allow_redirects=True
        ) as response:
            html = await response.text(errors="replace")
            result.status = response.status
            result.final_url = str(response.url)
            result.size = len(html)
            for history_response in (*response.history, response):
                for name, value in history_response.headers.items():
                    evidence.add(f"header:{name.lower()}={value.lower()}")
                for cookie_header in history_response.headers.getall("Set-Cookie", []):
                    evidence.add(f"cookie:{cookie_header.split('=', 1)[0].strip().lower()}")
    except (aiohttp.ClientError, TimeoutError, UnicodeDecodeError) as error:
        result.error = f"{type(error).__name__}: {error}"[:160]
        return result, ""
    lower_case_html = html.lower()
    evidence.add(f"page:{lower_case_html[:200_000]}")
    result.blocked = (
        result.status in _BLOCK_STATUS_CODES
        or any(text in lower_case_html for text in _BLOCK_PAGE_TEXT)
        # Galaxus and Digitec redirect to their own captcha page.
        or "/captcha" in urlparse(result.final_url).path.lower()
    )
    return result, html


# Links in ``href`` attributes, then any quoted address in the page, which
# finds links that the page's own JavaScript data holds (many shops build
# their product tiles in the browser).
_LINK_PATTERNS = (
    re.compile(r"""href=["']([^"'#]+)"""),
    re.compile(r"""["'](https?://[^"'\s<>]+|/[^"'\s<>]{3,})["']"""),
)


def _find_product_link(retailer: SurveyedRetailer, html: str, base_url: str) -> str | None:
    """Return the first same site link whose path matches the product pattern."""
    pattern = re.compile(retailer.product_link_pattern)
    base_host = (urlparse(base_url).hostname or "").removeprefix("www.")
    unescaped_html = html.replace("\\u002F", "/").replace("\\/", "/")
    for link_pattern in _LINK_PATTERNS:
        link = _first_matching_link(link_pattern, pattern, unescaped_html, base_url, base_host)
        if link:
            return link
    return None


def _first_matching_link(
    link_pattern: re.Pattern[str], product_pattern: re.Pattern[str], html: str, base_url: str, base_host: str
) -> str | None:
    """Return the first link found by ``link_pattern`` that is a product page on the same site."""
    for match in link_pattern.finditer(html):
        link = urljoin(base_url, match.group(1).replace("&amp;", "&"))
        parsed_link = urlparse(link)
        if (parsed_link.hostname or "").removeprefix("www.") != base_host:
            continue
        path_and_query = parsed_link.path + (f"?{parsed_link.query}" if parsed_link.query else "")
        if product_pattern.search(path_and_query):
            return link
    return None


def _find_price_data(html: str) -> list[str]:
    """Name the kinds of machine readable price data on a product page."""
    soup = BeautifulSoup(html, "html.parser")
    kinds: list[str] = []
    for product in find_json_linked_data_products(soup):
        information = read_json_linked_data_offer(product)
        if information is not None and information.price is not None:
            kinds.append("JSON-LD")
            break
    if soup.select_one("[itemprop='price']"):
        kinds.append("microdata")
    if soup.select_one("meta[property='product:price:amount'], meta[property='og:price:amount']"):
        kinds.append("Open Graph")
    return kinds


def _cookie_matches(cookie: str, name: str) -> bool:
    """Exact match, or prefix match for names ending in ``*``."""
    return cookie.startswith(name[:-1]) if name.endswith("*") else cookie == name


def _identify_protection(evidence: set[str]) -> list[ProtectionFinding]:
    """Turn collected headers, cookies and page text into protection names, with the evidence."""
    headers = sorted(item.removeprefix("header:").split("=", 1) for item in evidence if item.startswith("header:"))
    cookies = sorted(item.removeprefix("cookie:") for item in evidence if item.startswith("cookie:"))
    pages = " ".join(item.removeprefix("page:") for item in evidence if item.startswith("page:"))
    found: list[ProtectionFinding] = []
    for label, header_names, header_words, cookie_names, page_texts in _PROTECTION_SIGNS:
        reasons: list[str] = []
        reasons += [f"{name} header" for name, _ in headers if name in header_names]
        reasons += [
            f"{name}: {value[:30]} header"
            for name, value in headers
            for word in header_words
            # A content security policy lists services the page may load, not
            # services in front of the shop, so a match there proves nothing.
            if word in value and not name.startswith("content-security-policy")
        ]
        reasons += [f"{cookie} cookie" for cookie in cookies for name in cookie_names if _cookie_matches(cookie, name)]
        reasons += [f'"{text}" in page' for text in page_texts if text in pages]
        if reasons:
            unique_reasons = list(dict.fromkeys(reasons))
            shown = ", ".join(unique_reasons[:2]) + (", ..." if len(unique_reasons) > 2 else "")
            found.append((label, shown))
    labels = [label for label, _ in found]
    if "Akamai Bot Manager" in labels and "Akamai" in labels:
        found = [finding for finding in found if finding[0] != "Akamai"]
    return found


async def async_survey_retailer(
    client_session_factory: Callable[[], aiohttp.ClientSession],
    retailer: SurveyedRetailer,
    random_generator: random.Random,
) -> SurveyResult:
    """Survey one retailer with its own session (its own cookies)."""
    evidence: set[str] = set()
    async with client_session_factory() as client_session:
        home_page, home_html = await _async_load(client_session, retailer, retailer.home_page_url, None, evidence)
        result = SurveyResult(name=retailer.name, country=retailer.country, home_page=home_page)
        if home_page.status is not None and not home_page.blocked and not home_page.error:
            product_url = retailer.product_page_url or _find_product_link(
                retailer, home_html, home_page.final_url or retailer.home_page_url
            )
            result.product_link_found = product_url is not None
            if product_url is not None:
                await asyncio.sleep(random_generator.uniform(5, 10))
                product_page, product_html = await _async_load(
                    client_session, retailer, product_url, home_page.final_url, evidence
                )
                result.product_page = product_page
                if product_html and not product_page.blocked:
                    result.price_data = await asyncio.get_running_loop().run_in_executor(
                        None, _find_price_data, product_html
                    )
    result.protection = _identify_protection(evidence)
    print(f"  surveyed {retailer.name}: {result.verdict}", file=sys.stderr, flush=True)
    return result


async def async_survey(retailers: list[SurveyedRetailer], parallel_sites: int) -> list[SurveyResult]:
    """Survey every retailer, a few sites at a time."""
    random_generator = random.Random()
    limit = asyncio.Semaphore(parallel_sites)

    def client_session_factory() -> aiohttp.ClientSession:
        return aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(), timeout=aiohttp.ClientTimeout(total=30))

    async def async_survey_with_limit(retailer: SurveyedRetailer) -> SurveyResult:
        async with limit:
            return await async_survey_retailer(client_session_factory, retailer, random_generator)

    return await asyncio.gather(*(async_survey_with_limit(retailer) for retailer in retailers))


# ----------------------------------------------------------------------
# Output
# ----------------------------------------------------------------------


def _describe_page(page: PageResult | None, link_found: bool) -> str:
    if page is None:
        return "no product link found" if not link_found else "not tried"
    if page.error:
        return f"error ({page.error.split(':', 1)[0]})"
    description = str(page.status)
    if page.blocked:
        description += ", block page"
    return description


def markdown_table(results: list[SurveyResult]) -> str:
    """Format the results as the table used in the docs."""
    lines = [
        "| Retailer | Country | Result | Home page | Product page | Price data on product page | Protection seen |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for result in results:
        lines.append(
            "| "
            + " | ".join(
                (
                    result.name,
                    result.country,
                    f"**{result.verdict}**",
                    _describe_page(result.home_page, True),
                    _describe_page(result.product_page, result.product_link_found),
                    ", ".join(result.price_data)
                    or ("none found" if result.product_page and not result.product_page.blocked else "-"),
                    "; ".join(f"{label} ({reasons})" for label, reasons in result.protection) or "none seen",
                )
            )
            + " |"
        )
    return "\n".join(lines)


def main() -> int:
    """Run the survey and print the table."""
    parser = argparse.ArgumentParser(description="Survey retailers for scraping with plain requests.")
    parser.add_argument(
        "--only", nargs="+", metavar="NAME", help="survey only retailers whose name contains one of these"
    )
    parser.add_argument(
        "--country", nargs="+", metavar="CODE", help="survey only retailers in these countries, for example US DE"
    )
    parser.add_argument("--parallel-sites", type=int, default=6, help="how many sites to survey at once (default 6)")
    parser.add_argument("--json", type=Path, metavar="FILE", help="also save the raw results as JSON")
    arguments = parser.parse_args()

    retailers = list(RETAILERS)
    if arguments.only:
        wanted = [word.lower() for word in arguments.only]
        retailers = [retailer for retailer in retailers if any(word in retailer.name.lower() for word in wanted)]
    if arguments.country:
        wanted_countries = {code.upper() for code in arguments.country}
        retailers = [retailer for retailer in retailers if retailer.country in wanted_countries]
    if not retailers:
        print("error: no retailer matches --only or --country", file=sys.stderr)
        return 2

    results = asyncio.run(async_survey(retailers, arguments.parallel_sites))
    if arguments.json:
        arguments.json.write_text(
            json.dumps([{**asdict(result), "verdict": result.verdict} for result in results], indent=2),
            encoding="utf-8",
        )
    print(markdown_table(results))
    return 0


if __name__ == "__main__":
    sys.exit(main())
