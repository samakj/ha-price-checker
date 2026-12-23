![Price Checker](/docs/logo.png)

Watch the price of items in online shops. Each item becomes a sensor whose
state is the current price, so you can graph it, build automations on it
("tell me when the kettle drops below £40") and see the lowest price seen.

Supported retailers are listed [below](#supported-retailers). Most are read
from their product pages and work straight away. Four (**eBay**, **Etsy**,
**Best Buy** and **Kroger**) are read through the shop's official API and
need free API keys from the shop; see
[Retailers that need API keys](#retailers-that-need-api-keys).

I was inspired to create this integration by, and would like to give credit to:

- [nuggetz](http://github.com/nuggetz) and their integration:
  [ha-amazon-price-tracker](https://github.com/nuggetz/ha-amazon-price-tracker)
- [Andrew Ryder](https://github.com/andrewtryder) and their integration:
  [ha-ebay](https://github.com/andrewtryder/ha-ebay)

This integration was written with the help of AI. However, I have tried to make
it readable and simple to extend so other people can easily add any retailers
they find that can be scraped in this way.

I have tried to test and add lots of retailers, but please feel free to submit more.
My requests were being blocked for many US-based sites (I'm UK-based), so I
imagine there are plenty of those to be added, along with more that I am
simply unaware of.

Please request other retailers via issues, but check that the retailer hasn't
already been surveyed in the [retailer survey](docs/retailer_survey.md).

Pull requests are welcome.

<p align="center">
    <a href="https://github.com/samakj/ha-price-checker"><picture><source media="(prefers-color-scheme: dark)" srcset="https://shieldcn.dev/group/github/samakj/ha-price-checker/stars+github/samakj/ha-price-checker/license+github/samakj/ha-price-checker/contributors+github/samakj/ha-price-checker/last-commit.svg?variant=branded" /><img alt="shieldcn stats" src="https://shieldcn.dev/group/github/samakj/ha-price-checker/stars+github/samakj/ha-price-checker/license+github/samakj/ha-price-checker/contributors+github/samakj/ha-price-checker/last-commit.svg?variant=branded&amp;mode=light" /></picture></a>
</p>

If it saved you some money, then why not:

<p align="center">
    <a href="https://www.buymeacoffee.com/samakj"><picture><source media="(prefers-color-scheme: dark)" srcset="https://shieldcn.dev/badge/Buy%20me%20a-Coffee.svg?variant=branded&amp;logo=buymeacoffee" /><img alt="Buy me a Coffee" src="https://shieldcn.dev/badge/Buy%20me%20a-Coffee.svg?variant=branded&amp;mode=light&amp;logo=buymeacoffee" /></picture></a>
    <a href="https://www.paypal.com/donate/?hosted_button_id=BKLQH7UML2LFW"><picture><source media="(prefers-color-scheme: dark)" srcset="https://shieldcn.dev/badge/-PayPal.svg?variant=branded&amp;logo=paypal&amp;logoColor=fff" /><img alt="Powered by PayPal" src="https://shieldcn.dev/badge/-PayPal.svg?variant=branded&amp;mode=light&amp;logo=paypal&amp;logoColor=fff" /></picture></a>
</p>

## Installation

**With HACS:**

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=samakj&repository=ha-price-checker&category=integration)

1. Click the **Open your Home Assistant instance** button above (opens **HACS** or the built-in **Home Assistant Marketplace**), or manually add `https://github.com/samakj/ha-price-checker` as a custom repository with category **Integration**.
2. Find and install (or update) **Price Checker**.

**By hand:** copy `custom_components/price_checker` into your Home Assistant
`config/custom_components` folder, then restart Home Assistant.

Requires Home Assistant 2025.1 or newer.

## Supported Retailers

Page retailers are the shops that served their product pages to the
integration in the [retailer survey](docs/retailer_survey.md). The item
identifier is the part of the product address shown; pasting the address is
easiest. Retailers marked **🔑 API keys** only work once you have entered
their keys (see [Retailers that need API keys](#retailers-that-need-api-keys)).

**International**

| Retailer                                      | Locales                                                                                                                                                                                                                                                                                                                                                                                                      | Item identifier (example, and where it is in the address)   | Tested CLI | Tested HA | Notes                                                    |
| --------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------- | ---------- | --------- | -------------------------------------------------------- |
| [Amazon](https://www.amazon.com/)             | [`uk`](https://www.amazon.co.uk/), [`ie`](https://www.amazon.ie/), [`de`](https://www.amazon.de/), [`fr`](https://www.amazon.fr/), [`it`](https://www.amazon.it/), [`es`](https://www.amazon.es/), [`nl`](https://www.amazon.nl/), [`se`](https://www.amazon.se/), [`pl`](https://www.amazon.pl/), [`us`](https://www.amazon.com/), [`ca`](https://www.amazon.ca/)                                           | ASIN `B0ABCDEFGH`, after `/dp/` (see the limitations below) | ✅         | ✅        | Often refuses requests (see [Limitations](#limitations)) |
| [eBay](https://www.ebay.com/) **🔑 API keys** | [`uk`](https://www.ebay.co.uk/), [`us`](https://www.ebay.com/), [`de`](https://www.ebay.de/), [`fr`](https://www.ebay.fr/), [`it`](https://www.ebay.it/), [`es`](https://www.ebay.es/), [`nl`](https://www.ebay.nl/), [`at`](https://www.ebay.at/), [`ch`](https://www.ebay.ch/), [`ie`](https://www.ebay.ie/), [`pl`](https://www.ebay.pl/), [`au`](https://www.ebay.com.au/), [`ca`](https://www.ebay.ca/) | `123456789012`, after `/itm/` (see below for options)       | ❌         | ❌        | Not tested yet: needs API keys and a current listing     |
| [Etsy](https://www.etsy.com/) **🔑 API keys** | `global` (every Etsy country site)                                                                                                                                                                                                                                                                                                                                                                           | `1234567890`, after `/listing/`                             | ❌         | ❌        | Not tested yet: needs API keys and a current listing     |
| [IKEA](https://www.ikea.com/)                 | [`uk`](https://www.ikea.com/gb/en/), [`de`](https://www.ikea.com/de/de/), [`fr`](https://www.ikea.com/fr/fr/), [`nl`](https://www.ikea.com/nl/nl/), [`es`](https://www.ikea.com/es/es/), [`it`](https://www.ikea.com/it/it/), [`se`](https://www.ikea.com/se/sv/), [`us`](https://www.ikea.com/us/en/)                                                                                                       | `50636664`, the number at the end                           | ✅         | ✅        | Only `uk` tested                                         |

**United Kingdom** (`uk`)

| Retailer                                            | Item identifier                                                  | Tested CLI | Tested HA | Notes                                                     |
| --------------------------------------------------- | ---------------------------------------------------------------- | ---------- | --------- | --------------------------------------------------------- |
| [Aldi](https://www.aldi.co.uk/)                     | `000000000000227567`, the long number at the end                 | ✅         | ✅        |                                                           |
| [ASOS](https://www.asos.com/)                       | `211187620`, after `/prd/`                                       | ✅         | ✅        | Reads the shop's own page format, so more likely to break |
| [B&Q](https://www.diy.com/)                         | `5055999261715`, before `_BQ.prd`                                | ✅         | ✅        |                                                           |
| [Costco](https://www.costco.co.uk/)                 | `486872`, after `/p/`                                            | ✅         | ✅        |                                                           |
| [Dunelm](https://www.dunelm.com/)                   | `1000295925`, the number at the end                              | ✅         | ✅        | May show the lowest price across sizes or colours         |
| [Ebuyer](https://www.ebuyer.com/)                   | `705541`, the number at the end                                  | ✅         | ✅        |                                                           |
| [Halfords](https://www.halfords.com/)               | `vectorallseason4` or `190230`, before `.html`                   | ✅         | ✅        | Tyre prices are for the range, not a size                 |
| [Iceland](https://www.iceland.co.uk/)               | `6556`, the number before `.html`                                | ✅         | ✅        |                                                           |
| [John Lewis](https://www.johnlewis.com/)            | `113381222`, after `/p` at the end                               | ✅         | ✅        |                                                           |
| [Marks & Spencer](https://www.marksandspencer.com/) | `fdp60760721`, after `/p/`                                       | ✅         | ✅        |                                                           |
| [Morrisons](https://groceries.morrisons.com/)       | `108305527`, the number at the end                               | ✅         | ✅        |                                                           |
| [Ocado](https://www.ocado.com/)                     | `699483011`, the number at the end                               | ✅         | ✅        |                                                           |
| [Sainsbury's](https://www.sainsburys.co.uk/)        | `sainsburys-standard-large-turkey-6-7-99kg`, the name at the end | ✅         | ✅        |                                                           |
| [Scan](https://www.scan.co.uk/)                     | `asus-rog-astral-...-21760-core-26`, the name after `/products/` | ✅         | ✅        |                                                           |
| [Superdrug](https://www.superdrug.com/)             | `869924`, after `/p/`                                            | ✅         | ❌        | Sometimes refuses requests                                |
| [Toolstation](https://www.toolstation.com/)         | `AC915`, after `/p` at the end                                   | ✅         | ✅        |                                                           |
| [Waitrose](https://www.waitrose.com/)               | `938203-836517-836518`, the numbers at the end                   | ✅         | ✅        |                                                           |
| [Wickes](https://www.wickes.co.uk/)                 | `489502`, after `/p/`                                            | ✅         | ✅        |                                                           |

**United States** (`us`)

| Retailer                                             | Item identifier                           | Tested CLI | Tested HA | Notes                                                            |
| ---------------------------------------------------- | ----------------------------------------- | ---------- | --------- | ---------------------------------------------------------------- |
| [Barnes & Noble](https://www.barnesandnoble.com/)    | EAN `9798217118748`, after `?ean=`        | ✅         | ✅        |                                                                  |
| [Best Buy](https://www.bestbuy.com/) **🔑 API keys** | SKU `6447384`, after `skuId=` or `/sku/`  | ❌         | ❌        | Not tested yet: needs API keys                                   |
| [GameStop](https://www.gamestop.com/)                | `454308`, the number before `.html`       | ✅         | ✅        |                                                                  |
| [Kroger](https://www.kroger.com/) **🔑 API keys**    | `0001111041700`, the 13 digits at the end | ❌         | ❌        | Not tested yet: needs API keys. Prices are for your chosen store |
| [Staples](https://www.staples.com/)                  | `24610579`, after `product_`              | ✅         | ✅        |                                                                  |
| [Ulta Beauty](https://www.ulta.com/)                 | `pimprod2060498`, at the end              | ✅         | ✅        | May show the lowest price across sizes or colours                |
| [Zappos](https://www.zappos.com/)                    | `7839419`, after `/product/`              | ✅         | ✅        | May show the lowest price across sizes or colours                |

**Europe**

| Retailer                                         | Locale | Item identifier                                                        | Tested CLI | Tested HA | Notes                                                                         |
| ------------------------------------------------ | ------ | ---------------------------------------------------------------------- | ---------- | --------- | ----------------------------------------------------------------------------- |
| [Alternate](https://www.alternate.de/)           | `de`   | `100081554`, after `/html/product/`                                    | ✅         | ✅        |                                                                               |
| [OBI](https://www.obi.de/)                       | `de`   | `8200735`, after `/p/`                                                 | ✅         | ✅        |                                                                               |
| [Tchibo](https://www.tchibo.de/)                 | `de`   | `129457247355`, after `/products/`                                     | ✅         | ✅        | May show the lowest price across sizes or colours                             |
| [Thomann](https://www.thomann.de/)               | `de`   | `alesis_nitro_max_kit`, the name before `.htm`                         | ✅         | ✅        |                                                                               |
| [Zalando](https://www.zalando.de/)               | `de`   | `nike-...-n1244d06l-a11`, everything before `.html`                    | ❌         | ✅        | May show the lowest price across sizes or colours. Sometimes refuses requests |
| [Castorama](https://www.castorama.fr/)           | `fr`   | `seche-serviettes-.../3410532200781`, everything before `_CAFR.prd`    | ✅         | ✅        |                                                                               |
| [LDLC](https://www.ldlc.com/)                    | `fr`   | `PB00770905`, after `/fiche/`                                          | ✅         | ✅        |                                                                               |
| [Coolblue](https://www.coolblue.nl/)             | `nl`   | `952749`, after `/product/`                                            | ✅         | ✅        |                                                                               |
| [Praxis](https://www.praxis.nl/)                 | `nl`   | `10066476`, the number at the end                                      | ✅         | ✅        |                                                                               |
| [El Corte Inglés](https://www.elcorteingles.es/) | `es`   | `electronica/A48667360`, the department and the code starting with `A` | ✅         | ✅        |                                                                               |
| [Euronics](https://www.euronics.it/)             | `it`   | `262009363`, the number before `.html`                                 | ✅         | ✅        |                                                                               |
| [Unieuro](https://www.unieuro.it/)               | `it`   | `APLMHFA4TA`, after `pid` at the end                                   | ✅         | ✅        | Reads the shop's own page format, so more likely to break                     |
| [Komplett](https://www.komplett.no/)             | `no`   | `1328175`, after `/product/`                                           | ✅         | ✅        |                                                                               |
| [Power](https://www.power.no/)                   | `no`   | `4532349`, after `p-` at the end                                       | ✅         | ✅        |                                                                               |
| [Morele](https://www.morele.net/)                | `pl`   | `600891627`, the number at the end                                     | ✅         | ✅        |                                                                               |

Adding another retailer only needs one new file in its country's folder. See
[docs/adding_a_retailer.md](docs/adding_a_retailer.md).

## Retailers that need API keys

These shops block ordinary page requests but offer an official API. The
integration uses the API instead, which needs keys you get for free from the
shop. You enter each shop's keys once; every item from that shop then uses
them.

| Retailer | What to enter                               | Where to get it                                                                                                                                                                                                                                                                                  |
| -------- | ------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| eBay     | Client ID, client secret                    | [developer.ebay.com](https://developer.ebay.com): create a **Production** keyset; the App ID is the client ID and the Cert ID the client secret. When asked about marketplace account deletion notifications, apply for the exemption (no user data is kept).                                    |
| Etsy     | API key (keystring), shared secret          | [etsy.com/developers](https://www.etsy.com/developers): create an app under **Your Apps**. Etsy may review a new app before its keys work.                                                                                                                                                       |
| Best Buy | API key                                     | [developer.bestbuy.com](https://developer.bestbuy.com): sign up; the key is on your account page.                                                                                                                                                                                                |
| Kroger   | Client ID, client secret, store location ID | [developer.kroger.com](https://developer.kroger.com): register a **Production** application with the **Products** permission. Prices differ by store, so also enter your store's 8-character location ID: the last two parts of its store page address joined, so `.../014/00330` is `01400330`. |

**Entering keys.** Either:

- add an item from one of these shops; the first time, you are asked for the
  keys before the item is created; or
- go to **Settings → Devices & services → Add integration → Price Checker →
  Save or change a retailer's API keys** and choose the shop.

The keys are checked with the shop before they are saved, and stored as their
own entry (for example **eBay API keys**) in the Price Checker integration.

**Changing keys.** Open the shop's API keys entry and choose **Configure**.
Secret fields start empty: leave them empty to keep the saved secret. Items
use the new keys from their next check. Deleting the keys entry stops that
shop's items working until keys are entered again; their `last_error` says
so.

Notes:

- API retailers do not use the page scraping or its pauses, and are not
  blocked like page retailers. Each API has its own daily request limit, far
  above what price checks need.
- An eBay listing with several options (sizes, colours) reports the cheapest
  option that is in stock. To follow one option, paste the address with its
  `var=` number, which is kept as `123456789012-987654321098`.
- Etsy and eBay report prices in the listing's own currency. Etsy listings
  with options report their starting price.

## Adding an item

Go to **Settings → Devices & services → Add integration → Price Checker**,
then choose one of:

- **Paste the product page address.** Copy the address from your browser
  while looking at the product. The retailer, locale and item identifier are
  worked out from it.
- **Choose the retailer and enter the item identifier.** Pick the retailer,
  then the locale (for example `de` for amazon.de), then type the item
  identifier.

Items from retailers that need API keys ask for the keys first if none are
saved (see [Retailers that need API keys](#retailers-that-need-api-keys)).

You can give the item a name; it is used for the device and entity names.
Each item appears as its own entry, so you add, remove and configure items
one at a time. The same item cannot be added twice.

A new item is first checked within about 30 seconds.

## What you get for each item

A device named after the item, with four entities.

### Price sensor (for example `sensor.kettle`)

The state is the current price, with the currency as its unit. It keeps long-term
statistics, so the history graph covers more than the usual 10 days.

| Attribute            | Meaning                                                                            |
| -------------------- | ---------------------------------------------------------------------------------- |
| `minimum_price`      | Lowest price seen since the item was added                                         |
| `minimum_price_date` | When that lowest price was first seen                                              |
| `last_updated`       | When the price was last read successfully                                          |
| `next_update`        | When the next check is planned                                                     |
| `available`          | `true` when the item can be bought, `false` when it is out of stock or unavailable |
| `retailer`           | Retailer name, for example `Amazon`                                                |
| `retailer_locale`    | Regional shop, for example `de` for amazon.de                                      |
| `item_identifier`    | The retailer's identifier for the item                                             |
| `product_name`       | Name of the product as shown by the shop                                           |
| `url`                | Product page address                                                               |
| `seller`             | Who sells the item at this price, when the shop says                               |
| `condition`          | `new`, `open_box`, `refurbished`, `used` or `damaged`, when the shop says          |
| `delivery_cost`      | Lowest delivery cost, in the price's currency. `0` is free; empty means unknown    |
| `target_price`       | The item's target price, or empty when none is set                                 |
| `last_error`         | Why the last check failed, or empty when it worked                                 |

When a check fails, for example because the shop is temporarily blocking
requests, the sensor keeps its last price and the reason appears in
`last_error`. When an item is out of stock and the page shows no price, the
last known price is kept and `available` becomes `false`.

The sensor's picture is the product's picture. Only its address is saved, so
your browser or phone loads it from the shop.

Shops differ in what they say about an offer, and what they leave out stays
empty:

- Most shops give a picture. The seller and condition are common, but the
  delivery cost is rare.
- Amazon gives the seller, and the delivery cost unless free delivery depends
  on a condition such as a first order. It gives no condition.
- eBay gives everything, except delivery costs it works out from your address.
- Etsy gives the picture and the shop's name. Best Buy gives everything but
  the seller. Kroger, ASOS, Unieuro and Costco give only the picture.

### Target price (for example `number.kettle_target_price`)

The price you are waiting for. It is empty until you set it, and setting it
to `0` removes it.

### Below target sensor (for example `binary_sensor.kettle_below_target`)

`on` when the item is in stock and its price is at or below the target
price, not counting delivery. It is unknown while there is no target or no
price yet.

### Refresh price button (for example `button.kettle_refresh_price`)

Checks the price now instead of waiting for the next scheduled check. The
regular schedule then restarts from this check.

## Forcing a refresh

Press the item's **Refresh price** button, or use the
`price_checker.refresh_item` action. The action accepts entities, devices or
areas as its target:

```yaml
action: price_checker.refresh_item
target:
  entity_id:
    - sensor.kettle
    - sensor.coffee_beans
```

The action returns at once and the checks happen in the background. Each
check waits for its turn on the shop's site (see
[Avoiding detection](docs/avoiding_detection.md)), so the new price can take
a minute or two to appear.

## How often prices are checked

Open the item and choose **Configure**:

- **Update interval** (default 360 minutes, minimum 30): roughly how long to
  wait between checks.
- **Random variation** (default 25%, maximum 50%): how far each wait may
  differ from the interval. With 360 minutes and 25%, each wait is a random
  time between 270 and 450 minutes, chosen again after every check.

Checks are not made more often than the interval because shops may block
frequent visitors. See [docs/avoiding_detection.md](docs/avoiding_detection.md)
for everything the integration does to look like an ordinary shopper.

## Example automation

```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.kettle_below_target
    from: "off"
    to: "on"
actions:
  - action: notify.mobile_app_phone
    data:
      message: "The kettle is now {{ states('sensor.kettle') }} EUR"
      data:
        image: "{{ state_attr('sensor.kettle', 'entity_picture') }}"
```

## Limitations

- Shops change their pages. When a retailer's layout changes, its price may
  stop being found until the retailer file is updated; `last_error` will
  explain.
- Some shops use bot protection that needs a real browser running
  JavaScript, which this integration does not have. Amazon works at a
  normal pace but answers with an AWS WAF challenge when checked too often
  (keep its items on the default interval or longer), and many other shops
  cannot be supported at all (see
  [docs/retailer_survey.md](docs/retailer_survey.md)). The integration
  recognises these pages, shows the block in `last_error` and stops
  requesting that site for a while, but it cannot get past them.
- Tesco was removed because its bot protection (Akamai) blocks the
  integration. Items added for it before stop with the error "The retailer
  tesco is no longer supported"; delete them. eBay, removed for the same
  reason, is back through its API: older eBay items start working again once
  eBay API keys are saved.
- eBay, Etsy, Best Buy and Kroger need API keys (see above). Without them
  their items show "No ... API keys are saved" in `last_error`.
- Shops that sell a product in several colours or sizes under one item
  (Zappos, Ulta Beauty, Zalando, Dunelm, Tchibo) may report the lowest
  price across them rather than the size or colour in the link.
- ASOS and Unieuro have no standard product data, so their retailers read
  each shop's own page format, which is more likely to change.
- Scraping may be against a shop's terms of use. Check them, and use this
  for personal price watching only.

## Documentation

- [docs/architecture.md](docs/architecture.md): how the code is organised
  and what happens during a price check.
- [docs/adding_a_retailer.md](docs/adding_a_retailer.md): how to support a
  new shop.
- [docs/avoiding_detection.md](docs/avoiding_detection.md): every technique
  used to avoid being blocked, and how to tune it.
- [docs/development.md](docs/development.md): the command line tool for
  trying retailers, and running the tests.
- [docs/retailer_survey.md](docs/retailer_survey.md): which shops can be
  read with plain requests, which block them, and the bot protection each
  uses.
