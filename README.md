<p align="center">
  <img src="https://raw.githubusercontent.com/mb26-dev/ha-kurir/main/images/banner.jpg" alt="Kurir – Parcel Tracker" width="100%">
</p>

<p align="center"><b>Order and parcel tracking for Southeast Asia in Home Assistant</b><br>
Lazada · Shopee · AliExpress orders · Flash Express · Shopee Express (SPX) · Cainiao · more couriers through eTrackings</p>

<p align="center">
  <a href="https://github.com/hacs/integration"><img src="https://img.shields.io/badge/HACS-Default-41BDF5.svg" alt="HACS Default"></a>
  <img src="https://img.shields.io/badge/Home%20Assistant-2025.4%2B-03a9f4" alt="Home Assistant 2025.4+">
  <a href="https://github.com/mb26-dev/ha-kurir/releases"><img src="https://raw.githubusercontent.com/mb26-dev/ha-kurir/main/.github/badge-release.svg" alt="Release v1.0.0b20"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="License MIT"></a>
  <a href="https://ko-fi.com/mb26dev"><img src="https://img.shields.io/badge/Ko--fi-Buy%20me%20a%20coffee-FF5E5B?logo=ko-fi&logoColor=white" alt="Buy me a coffee on Ko-fi"></a>
</p>

Shopping on Lazada, Shopee or AliExpress means your parcel travels with Flash Express, Shopee Express, Cainiao or another courier, and the only way to see where it is has been to open the shop app. **Kurir** follows every order from the order mail to your door: it reads the shop mails in your mailbox, links the parcels to their orders, tracks them with the courier and tells you about *out for delivery*, **a failed delivery attempt**, a cancelled order or an order that got stuck. Install it, add your mailbox, done – no automations to build.

## Features

- **Orders end to end** – Kurir reads the order, shipping, delivery, cancellation and return mails of **Lazada, Shopee and AliExpress** straight from your mailbox (IMAP, any provider, Gmail with an app password) and keeps one entry per order: *ordered → packed → shipped → in transit → out for delivery → delivered*, or *cancelled* / *returned*. See [Orders](#orders).
- **Numbers, not guesses** – orders are matched only by their order number and parcels only by their tracking number. A state never moves backwards, and only the shop can cancel or return an order.
- **Any number of mailboxes and folders** – one folder per shop, three mailboxes, Gmail labels: all fine. Every mail is read once and marked (`Kurir/Processed` label in Gmail, `$KurirDone` keyword elsewhere) only after the order is saved, so nothing gets lost when Home Assistant restarts.
- **All of Southeast Asia** – shop mails from `lazada.co.th`, `lazada.com.my`, `lazada.sg`, `shopee.co.id`, `shopee.vn`, … are recognised by the shop domain; English and Thai texts are read in detail.
- **Notifications** – pick your `notify` services and what you want to hear about: out for delivery, failed attempt, delivered, cancelled, stuck orders and a mailbox or the companion app that stopped working.
- **Health you can see** – one diagnostic sensor per mailbox (`ok`, `error`, `auth_failed`), a repair issue after three failed checks and a re-authentication flow when the password changes.
- **Optional AI item names** – with an AI task entity, Thai or Chinese item names become short English ones. The AI never decides a status or a number.
- **Live status per parcel** – last scan with place and time, a 4-step progress bar (Ordered → Packed → Shipped → Delivered) and the full scan history.
- **AliExpress parcels** – Cainiao package numbers (`AP…`, `LP…`) are tracked from the warehouse in China through export and import customs to the local courier, without an account. Kurir links each package to its orders from the shop's mails.
- **Readable places** – Thai province names and the Chinese place names of cross-border parcels (e.g. `浙江,嘉兴市`) are shown in English (`Zhejiang, Jiaxing`); unknown Chinese places show as `China`.
- **Failed delivery attempts** are a status of their own (`failed_attempt`) and are shown in red.
- **Own icon set** – every status, sorting hubs, the shops and the card header have their own glowing icons, made for dark dashboards. See [Icons](#icons).
- **Shop badges** – each parcel shows where it was ordered (Lazada, Shopee, AliExpress, Amazon). Set it with `shop` when you add a parcel; Cainiao parcels count as AliExpress and Shopee Express parcels as Shopee on their own.
- **Stuck parcels stand out** – when a parcel has had no new scan for a few days (default 4, card option `stall_days`), the card shows it in red with *No new scan for N days*. The parcel sensors carry `idle_days` for your own automations.
- **Events for automations** – `kurir_parcel_update` fires on every new scan, with status, event, place and time. Build your own phone notifications from it.
- **Two sources, one timeline** – `kurir.import_events` merges a scan history read elsewhere (e.g. by the [Kurir Companion](https://github.com/mb26-dev/kurir-companion) app from the Shopee and Lazada apps) with the courier data. Events of both are combined without duplicates, the newest source decides the status, and while the imported data is fresh the paid eTrackings fallback is skipped for that parcel. Without the app nothing changes: Kurir keeps using the couriers and eTrackings.
- **Add parcels from any text** – `kurir.add_from_text` finds tracking numbers in an e-mail body or a push notification and starts tracking them.
- **No account needed** for Flash Express, Shopee Express and Cainiao (AliExpress). They are queried through their public tracking pages, once per update interval (default: hourly). AliExpress parcels that are out for delivery and Shopee Express parcels from the local hub on are checked every 10 minutes from 07:00 to 22:00, so that *out for delivery* and the delivery show up sooner. Shopee parcels inside Thailand carry `TH...` numbers like those of Flash Express; Kurir asks Shopee Express which ones are its own.
- **Optional eTrackings key** (free plan: 50 requests/month) adds J&T, Kerry, Thailand Post, DHL eCommerce, Ninja Van, Best Express and is used as a fallback when Flash Express blocks automated requests. Kurir keeps a budget per quota period so the free plan is never exceeded, and spreads it evenly over the days left (parcels that waited longest are asked first), so the quota is not gone after one day of Flash blocking.
- **Lovelace card included** – `custom:kurir-card`, phone friendly, follows your theme; `view: orders` shows the orders, `view: parcels` the parcels.
- **Speaks your language** – setup, options, states, the card and the courier events are translated into English, Thai, Vietnamese, Indonesian, Malay, Simplified Chinese and German, following your Home Assistant language.
- Delivered parcels are removed automatically after a few days (configurable).
- **Android companion app** – [Kurir Companion](https://github.com/mb26-dev/kurir-companion) reads your Shopee and Lazada apps; Kurir asks it for a sync by itself and reads the delivery pages it returns, so even parcels the mails never mention get their scans. See [Companion app for Android](#companion-app-for-android).

## Screenshots

<table>
  <tr>
    <td align="center" valign="top" width="50%">
      <img src="https://raw.githubusercontent.com/mb26-dev/ha-kurir/main/images/card.png" alt="Kurir card with several parcels" width="100%"><br>
      <sub><b>Kurir card</b> – every parcel with its shop, courier, last scan, place and progress. A failed delivery attempt and a parcel without a new scan for days are shown in red; AliExpress parcels come in through Cainiao.</sub>
    </td>
    <td align="center" valign="top" width="50%">
      <img src="https://raw.githubusercontent.com/mb26-dev/ha-kurir/main/images/card-history.png" alt="Scan history of one parcel" width="100%"><br>
      <sub><b>Scan history</b> – tap a parcel to see every step, here an AliExpress parcel from the warehouse in China through customs to Thailand.</sub>
    </td>
  </tr>
  <tr>
    <td align="center" valign="top" width="50%">
      <img src="https://raw.githubusercontent.com/mb26-dev/ha-kurir/main/images/options.png" alt="Kurir options dialog" width="100%"><br>
      <sub><b>Options</b> – update interval, eTrackings key, monthly limit and the day the quota renews.</sub>
    </td>
    <td align="center" valign="top" width="50%">
      <img src="https://raw.githubusercontent.com/mb26-dev/ha-kurir/main/images/integration.png" alt="Kurir on the integrations page" width="100%"><br>
      <sub><b>Integration</b> – one device with a sensor per parcel plus the summary sensors.</sub>
    </td>
  </tr>
</table>

<sub>The screenshots use demo parcels; tracking numbers and places are made up.</sub>

## Icons

Kurir comes with its own icon set (17 SVG icons) for the statuses, sorting hubs, shops and the card header. The card uses them automatically; set `icons: false` in the card to go back to the Material Design icons of your theme.

<p align="center"><img src="https://raw.githubusercontent.com/mb26-dev/ha-kurir/main/images/icons.png" alt="Kurir icon set" width="100%"></p>

The icons are served by the integration under `/kurir/icons/<name>.svg`, so you can use them in your own cards too, e.g. `/kurir/icons/09_status_delivered.svg`.

## Couriers and countries

| Courier | Countries | How | Status |
|---|---|---|---|
| Shopee Express (SPX) | 🇹🇭 Thailand, 🇲🇾 Malaysia, 🇻🇳 Vietnam, 🇵🇭 Philippines, 🇸🇬 Singapore | public tracking API, no key | verified |
| Shopee Express (SPX) | 🇮🇩 Indonesia | public tracking API, no key | not verified yet – feedback welcome |
| Flash Express | 🇹🇭 Thailand | public tracking API, no key; eTrackings fallback | verified |
| Cainiao (AliExpress) | 🌏 all countries AliExpress ships to | public tracking API, no key | verified |
| J&T, Kerry, Thailand Post, DHL eCommerce, Ninja Van, Best | 🇹🇭 Thailand | eTrackings API key | via eTrackings |

The courier is detected from the tracking number (`SPXTH…`, `SPXMY…`, `TH…`, `AP…`/`LP…` for AliExpress, `EF123456789TH` …). For other numbers pass `carrier` when adding the parcel.

> **Note:** Flash Express, SPX and Cainiao have no official API for recipients. Kurir uses the same endpoints as their public tracking pages. If a courier changes them, tracking for that courier stops until Kurir is updated. Flash Express sometimes answers with a browser check instead of data – Kurir does **not** try to get around it; the parcel keeps its last status, or eTrackings is used if you configured a key.

## Installation

### HACS (recommended)

Kurir is available in the HACS default store.

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=mb26-dev&repository=ha-kurir&category=integration)

1. Open **HACS** in Home Assistant, search for **Kurir** and install it.
2. Restart Home Assistant.
3. **Settings → Devices & services → Add integration → Kurir**.

<details>
<summary>Not showing up in HACS yet? Add it as a custom repository</summary>

1. HACS → ⋮ → **Custom repositories** → add `https://github.com/mb26-dev/ha-kurir`, type **Integration**.
2. Install **Kurir** and restart Home Assistant.

</details>

### Manual

Copy `custom_components/kurir` into your `config/custom_components/` folder and restart Home Assistant.

## Configuration

| Field | Description |
|---|---|
| Country | Your country. Used for SPX numbers without a country code and for Flash Express. |
| eTrackings API key / key secret | Optional. Free account at [etrackings.com](https://etrackings.com) → Settings → API Keys. |

Options (⚙️ on the integration):

| Option | Default | Description |
|---|---|---|
| eTrackings API key / key secret | – | Can be added or changed here at any time. |
| Update interval | 60 min | Minimum 30 min. |
| Keep delivered parcels | 3 days | `0` keeps them until you remove them. |
| Maximum eTrackings requests per quota period | 45 | Kurir stops using eTrackings at this number. |
| Day of the month your eTrackings quota renews | 1 | eTrackings renews the quota on the day your account was created, not on the 1st – the date is shown on etrackings.com next to your usage. Set it here so Kurir's count restarts on the same day. |

> **Using the same eTrackings key somewhere else?** Kurir only counts its own requests. Tell Kurir what is already used with `kurir.set_etrackings_usage` (see below) – the number is reset automatically when the quota renews – or give Kurir a key of its own.

## Orders

### Add a mailbox

During setup (or later under **Settings → Devices & services → Kurir → Configure → Shop mailboxes**) add the mailbox that receives your shop mails:

1. **IMAP server** and port – e.g. `imap.gmail.com`, `993`.
2. **User and password.** For Gmail create an **app password** (Google account → Security → 2-Step Verification → App passwords) and use it instead of your normal password.
3. **Folders** – pick every folder or Gmail label that holds shop mails, e.g. `INBOX`, `Shopping/Lazada`, `Shopping/Shopee`. Several folders and several mailboxes work side by side; a mail found in two folders is read once.
4. **First run** – read the shop mails of the last 30 days, or only new ones.

Kurir checks every mailbox once a minute (at most 25 new mails per folder and run). It only reads the mails and marks the ones it has handled: the Gmail label **`Kurir/Processed`** or, on other servers, the IMAP keyword **`$KurirDone`**. On Gmail Kurir only looks at mails from Lazada, Shopee and AliExpress, so `INBOX` can be one of the folders without other mails getting the label. Remove the label to make Kurir read a mail again. Mail bodies are never stored.

### Order states

| State | Meaning |
|---|---|
| `ordered` | Order confirmed or paid |
| `packed` | The seller packed it |
| `shipped` | Handed to the courier |
| `in_transit` | On the way (sorting hubs, customs, last-mile hub) |
| `out_for_delivery` | With the driver today |
| `failed_attempt` | The courier could not deliver it |
| `delivered` | Delivered |
| `cancelled` | Cancelled by you or the shop |
| `returned` | Returned or refunded |

An order with several parcels takes the state of its slowest parcel. An order without news for a while (Lazada and Shopee 4 days, AliExpress 10 days, configurable under **General**) is marked **stuck**.

### Entities and events

- `sensor.kurir_open_orders` – number of open orders; the attribute `orders` lists every open order and those closed in the last days with shop, order number, state, items, parcels and their latest scans.
- `sensor.kurir_mail_<mailbox>` – health of one mailbox (diagnostic).
- Event **`kurir_order_update`** on every state change: `shop`, `order_number`, `state`, `previous_state`, `items`, `tracking_numbers`, `source` (`mail`, `companion`, `push`, `courier`, `import`).
- Events `kurir_order_stuck` and `kurir_source_failed` drive the built-in notifications; you can use them in your own automations too.

### Notifications

**Configure → Notifications**: pick one or more `notify.*` services (e.g. your phone) and the kinds of news. Messages follow your Home Assistant language.

### Moving over from another tracker

The hidden action `kurir.import_orders` takes your open orders once:

```yaml
action: kurir.import_orders
data:
  orders:
    - shop: lazada
      order_number: "1143394774896610"
      state: in_transit
      items: ["Slow fuse 5x20 mm"]
      tracking_numbers: ["TH65019G0QHE2H0"]
```

### Remove a wrong order

If an order shows up that is no real order (for example a checkout number), remove it:

```yaml
action: kurir.remove_order
data:
  shop: aliexpress
  order_number: "3078441496086831"
```

### Item names in your language

With an AI task entity set under **Configure → Item names (AI)**, Kurir gives items with Thai, Chinese or other non-Latin names a short English name – also for orders that came from the companion app or an import. Order numbers, tracking numbers and states never come from the AI.

### Help Kurir learn your country's mails

Kurir knows the mails of Lazada, Shopee and AliExpress in Thailand in detail and recognises the others by their shop domain and common English phrases. If a mail of your country is not understood, open an issue and attach the mail **with your name, address, phone number and links removed** – the order number and the status sentence are what Kurir needs.

## Usage

### Add a parcel

```yaml
action: kurir.add_parcel
data:
  tracking_number: SPXTH06735947878B
  name: Broadlink RM4C mini
  shop: shopee   # optional: lazada, shopee, aliexpress, amazon, other
```

`shop` is shown as a badge on the card. `kurir.add_from_text` and `kurir.import_events` accept it as well.

AliExpress parcel (Cainiao package number from the shipping mail):

```yaml
action: kurir.add_parcel
data:
  tracking_number: AP00100290840062
  name: ESP32-S3 Dev Board
```

### Add parcels from text (e-mail, push notification)

```yaml
action: kurir.add_from_text
data:
  text: "{{ trigger.event.data.text }}"
  name: "{{ trigger.event.data.subject }}"
```

Both actions return a response (`added`, `found`) you can use with `response_variable`.

### Remove / refresh

```yaml
action: kurir.remove_parcel
data:
  tracking_number: SPXTH06735947878B
```

```yaml
action: kurir.refresh
```

### Import a scan history from another source

Merge events that another source has read – for example the [Kurir Companion](#companion-app-for-android) app, which sees the courier timeline inside the Shopee and Lazada apps even when the courier blocks automated requests. The parcel is added if Kurir does not track it yet.

```yaml
action: kurir.import_events
data:
  tracking_number: TH65019EM0NQ3H0
  carrier: flash
  name: Capacitors
  events:
    - time: "2026-12-09T09:40:00+07:00"
      event: Out for delivery
      location: Krabi
    - time: "2026-12-08T21:10:00+07:00"
      event: Arrived at hub
      location: Krabi
```

- `time` is ISO 8601; a time without zone is taken as local courier time (UTC+7).
- `status` is optional (`pending`, `packed`, `in_transit`, `out_for_delivery`, `failed_attempt`, `delivered`, `returned`); without it Kurir derives the status from the newest event.
- Events from the courier and from the import are merged: the same scan (same minute) is kept once, a delivered parcel stays delivered, and an older courier answer never rolls a newer imported status back.
- For 20 hours after an import, or after the Kurir Companion app has read the parcel's order, the parcel is not sent to eTrackings, so the free quota lasts longer. Flash Express, SPX and Cainiao are still queried directly.
- The response contains `added`, `status` and `events` (number of merged events). The parcel's `source` attribute shows where the data came from, e.g. `eTrackings + Kurir Companion`.

### Correct the eTrackings count

Kurir counts only its own eTrackings requests. If the same key was used elsewhere in this quota period, set the number shown on etrackings.com. It goes back to 0 by itself when the quota renews.

```yaml
action: kurir.set_etrackings_usage
data:
  used: 27
```

## Entities

- **`sensor.kurir_parcels_on_the_way`** – number of parcels not yet delivered. Attributes: `parcels` (list used by the card), `counts` per status, `flash_blocked`, `etrackings_used_this_month` (requests in the current quota period), `etrackings_limit`, `etrackings_quota_renews`, `etrackings_today` (requests used / allowed today).
- **One sensor per parcel** – state is one of `pending`, `packed`, `in_transit`, `out_for_delivery`, `failed_attempt`, `delivered`, `returned`, `unknown`. Attributes: `tracking_number`, `carrier`, `shop`, `event`, `location`, `event_time`, `step`, `delivered_at`, `idle_days` (whole days since the last scan, 0 once delivered), `source`, `events`.

## Event `kurir_parcel_update`

```yaml
tracking_number: SPXTH06735947878B
name: Broadlink RM4C mini
carrier: spx
carrier_name: Shopee Express
status: out_for_delivery
previous_status: in_transit
event: Out for delivery
location: ""
time: "2026-11-23T03:15:25+00:00"
```

Example – push to your phone when a parcel is out for delivery or a delivery attempt failed:

```yaml
alias: Parcel alerts
triggers:
  - trigger: event
    event_type: kurir_parcel_update
    event_data:
      status: out_for_delivery
  - trigger: event
    event_type: kurir_parcel_update
    event_data:
      status: failed_attempt
actions:
  - action: notify.mobile_app_my_phone
    data:
      title: "📦 {{ trigger.event.data.event }}"
      message: >-
        {{ trigger.event.data.name }} · {{ trigger.event.data.carrier_name }}
        {{ (' · ' ~ trigger.event.data.location) if trigger.event.data.location }}
mode: queued
```

## Card

The card is loaded automatically by the integration – no resource to add.

Orders:

```yaml
type: custom:kurir-card
view: orders
hide_when_empty: true   # hide the card while no order is open
cockpit: true           # summary for a home page: pipeline, only orders that need attention, shop chips
# compact: true         # alternative: one line per order
max_items: 6
show_delivered: false
shop_paths:             # tap an order to open a view with the details of its shop
  lazada: /lovelace/orders-lazada
  shopee: /lovelace/orders-shopee
shops: [lazada, shopee, aliexpress]
show_history: true
back_path: /lovelace/default_view   # in a subview: big back button in the card header
```

Parcels:

```yaml
type: custom:kurir-card
entity: sensor.kurir_parcels_on_the_way
title: Parcels
show_delivered: true
show_history: true
max_items: 20
icons: true        # false = Material Design icons instead of the Kurir icon set
stall_days: 4      # mark parcels without a new scan for this many days (0 = off)
```

## Companion app for Android

Shopee and Lazada often show the courier and the tracking number **only inside their apps**. [**Kurir Companion**](https://github.com/mb26-dev/kurir-companion) is an Android app for a spare tablet or phone with the shop apps installed. It reads the order and tracking screens on a schedule, forwards the shop push notifications and sends everything to Home Assistant as events – Kurir then keeps tracking the parcels with the courier.

<table>
  <tr>
    <td align="center" valign="top" width="50%">
      <img src="https://raw.githubusercontent.com/mb26-dev/ha-kurir/main/images/companion-status.png" alt="Kurir Companion app" width="100%"><br>
      <sub><b>Kurir Companion</b> – runs permanently on a dedicated Android device, controlled from Home Assistant.</sub>
    </td>
    <td align="center" valign="top" width="50%">
      <img src="https://raw.githubusercontent.com/mb26-dev/ha-kurir/main/images/companion-orders.png" alt="Shopee orders in Home Assistant" width="100%"><br>
      <sub><b>Shopee orders in Home Assistant</b> – courier status, scan history and the live courier map.</sub>
    </td>
  </tr>
</table>

With Kurir 1.0 nothing has to be built around the app. Kurir asks it for a sync every hour from 07:00 to 18:00 while it waits for orders of that shop, and once after a shop push. Five times a day (08:00, 10:00, 13:00, 16:00, 18:00) and after a push about an unknown order the app reads the whole order list (ads and coupons start no sync, and no push starts a sync after 18:59 or before 07:00 – mails and pushes still update the orders then), so new orders show up even when the shop sends no mail – Shopee sends none for most orders. With Kurir Companion 0.6.0 or newer this also covers Shopee's *To Ship* list, where new orders wait until the seller hands them over; the product name comes from the order card. Otherwise it sends its open orders along, reads the delivery pages the app returns and imports the scans of every parcel it already tracks. Three failed syncs in a row are reported like a failing mailbox.

Download, setup and all events: [github.com/mb26-dev/kurir-companion](https://github.com/mb26-dev/kurir-companion).

## Languages

| Language | Setup & options | Card & courier events |
|---|---|---|
| 🇬🇧 English | ✓ | ✓ |
| 🇹🇭 ไทย (Thai) | ✓ | ✓ |
| 🇻🇳 Tiếng Việt (Vietnamese) | ✓ | ✓ |
| 🇮🇩 Bahasa Indonesia | ✓ | ✓ |
| 🇲🇾 Bahasa Melayu (Malay) | ✓ | ✓ |
| 🇨🇳 简体中文 (Simplified Chinese) | ✓ | ✓ |
| 🇩🇪 Deutsch (German) | ✓ | ✓ |

<p align="center"><img src="https://raw.githubusercontent.com/mb26-dev/ha-kurir/main/images/card-th.png" alt="Kurir card in Thai" width="420"></p>

The card follows the language of your Home Assistant profile. Courier events are stored in English (also in the `kurir_parcel_update` event) and only translated for display. Spotted a clumsy translation? Corrections are very welcome as a pull request or issue.

## Privacy

Kurir only sends the tracking numbers you add to the courier that carries them (or to eTrackings if you configured a key). From the answers it keeps the scan event, place and time. Names, phone numbers and addresses that couriers include in their answers are not stored.

Shop mails are read in your own Home Assistant. Kurir keeps only what it needs for the order (shop, order number, state, item names, tracking numbers, times); mail bodies, addresses and prices are never stored. Your mail password stays in the Home Assistant config entry. With an AI task entity configured, only item names (or, when a mail has none, its text without links) are sent to that AI.

## Support

If Kurir told you about a failed delivery attempt before the parcel went back, a coffee keeps the project moving. ☕📦

<a href="https://ko-fi.com/mb26dev"><img src="https://ko-fi.com/img/githubbutton_sm.svg" alt="Support me on Ko-fi"></a>

A star on GitHub or a bug report helps just as much. Thank you!

Issues and feature requests: [GitHub issues](https://github.com/mb26-dev/ha-kurir/issues). Tested a courier in a country marked "not verified"? Please open an issue with the result.

## License

MIT
