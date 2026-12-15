<p align="center">
  <img src="https://raw.githubusercontent.com/mb26-dev/ha-kurir/main/images/banner.jpg" alt="Kurir – Parcel Tracker" width="100%">
</p>

<p align="center"><b>Last-mile parcel tracking for Southeast Asia in Home Assistant</b><br>
Flash Express · Shopee Express (SPX) · AliExpress (Cainiao) · more couriers through eTrackings</p>

<p align="center">
  <a href="https://github.com/hacs/integration"><img src="https://img.shields.io/badge/HACS-Default-41BDF5.svg" alt="HACS Default"></a>
  <img src="https://img.shields.io/badge/Home%20Assistant-2025.4%2B-03a9f4" alt="Home Assistant 2025.4+">
  <a href="https://github.com/mb26-dev/ha-kurir/releases"><img src="https://raw.githubusercontent.com/mb26-dev/ha-kurir/main/.github/badge-release.svg" alt="Release v0.4.0"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="License MIT"></a>
  <a href="https://ko-fi.com/mb26dev"><img src="https://img.shields.io/badge/Ko--fi-Buy%20me%20a%20coffee-FF5E5B?logo=ko-fi&logoColor=white" alt="Buy me a coffee on Ko-fi"></a>
</p>

Shopping on Lazada, Shopee or AliExpress means your parcel travels with Flash Express, Shopee Express, Cainiao or another courier, and the only way to see where it is has been to open the shop app. **Kurir** brings the live courier scans into Home Assistant: every hub, every departure, *out for delivery* and – most important – **a failed delivery attempt**, so you know before the parcel goes back.

## Features

- **Live status per parcel** – last scan with place and time, a 4-step progress bar (Ordered → Packed → Shipped → Delivered) and the full scan history.
- **AliExpress parcels** – Cainiao package numbers (`AP…`, `LP…`) are tracked from the warehouse in China through export and import customs to the local courier, without an account.
- **Readable places** – Thai province names and the Chinese place names of cross-border parcels (e.g. `浙江,嘉兴市`) are shown in English (`Zhejiang, Jiaxing`); unknown Chinese places show as `China`.
- **Failed delivery attempts** are a status of their own (`failed_attempt`) and are shown in red.
- **Own icon set** – every status, sorting hubs, the shops and the card header have their own glowing icons, made for dark dashboards. See [Icons](#icons).
- **Shop badges** – each parcel shows where it was ordered (Lazada, Shopee, AliExpress, Amazon). Set it with `shop` when you add a parcel; Cainiao parcels count as AliExpress and Shopee Express parcels as Shopee on their own.
- **Stuck parcels stand out** – when a parcel has had no new scan for a few days (default 4, card option `stall_days`), the card shows it in red with *No new scan for N days*. The parcel sensors carry `idle_days` for your own automations.
- **Events for automations** – `kurir_parcel_update` fires on every new scan, with status, event, place and time. Build your own phone notifications from it.
- **Two sources, one timeline** – `kurir.import_events` merges a scan history read elsewhere (e.g. by the [Kurir Companion](https://github.com/mb26-dev/kurir-companion) app from the Shopee and Lazada apps) with the courier data. Events of both are combined without duplicates, the newest source decides the status, and while the imported data is fresh the paid eTrackings fallback is skipped for that parcel. Without the app nothing changes: Kurir keeps using the couriers and eTrackings.
- **Add parcels from any text** – `kurir.add_from_text` finds tracking numbers in an e-mail body or a push notification and starts tracking them.
- **No account needed** for Flash Express, Shopee Express and Cainiao (AliExpress). They are queried through their public tracking pages, at most once per update interval (default: hourly).
- **Optional eTrackings key** (free plan: 50 requests/month) adds J&T, Kerry, Thailand Post, DHL eCommerce, Ninja Van, Best Express and is used as a fallback when Flash Express blocks automated requests. Kurir keeps a budget per quota period so the free plan is never exceeded, and spreads it evenly over the days left (parcels that waited longest are asked first), so the quota is not gone after one day of Flash blocking.
- **Lovelace card included** – `custom:kurir-card`, phone friendly, follows your theme.
- **Speaks your language** – setup, options, states, the card and the courier events are translated into English, Thai, Vietnamese, Indonesian, Malay, Simplified Chinese and German, following your Home Assistant language.
- Delivered parcels are removed automatically after a few days (configurable).
- **Android companion app** – [Kurir Companion](https://github.com/mb26-dev/kurir-companion) reads your Shopee and Lazada apps and hands the tracking numbers, couriers and the live courier map to Home Assistant, so Kurir tracks parcels the order mails never mention. See [Companion app for Android](#companion-app-for-android).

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

Kurir comes with its own icon set (16 SVG icons) for the statuses, sorting hubs, shops and the card header. The card uses them automatically; set `icons: false` in the card to go back to the Material Design icons of your theme.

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
- For 12 hours after an import the parcel is not sent to eTrackings, so the free quota lasts longer. Flash Express, SPX and Cainiao are still queried directly.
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

Hand every tracking number the app finds to Kurir (the courier then keeps tracking it). To also use the timeline the app reads, extract its events (e.g. with an AI task) and pass them to [`kurir.import_events`](#import-a-scan-history-from-another-source) – Kurir merges them with the courier data:

```yaml
triggers:
  - trigger: event
    event_type: kurir_companion_sync
actions:
  - repeat:
      for_each: "{{ trigger.event.data.orders | default([]) }}"
      sequence:
        - action: kurir.add_from_text
          data:
            text: "{{ repeat.item.tracking_text | default(repeat.item.detail_text, true) }}"
            name: "{{ trigger.event.data.shop | capitalize }} order"
```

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

## Support

If Kurir told you about a failed delivery attempt before the parcel went back, a coffee keeps the project moving. ☕📦

<a href="https://ko-fi.com/mb26dev"><img src="https://ko-fi.com/img/githubbutton_sm.svg" alt="Support me on Ko-fi"></a>

A star on GitHub or a bug report helps just as much. Thank you!

Issues and feature requests: [GitHub issues](https://github.com/mb26-dev/ha-kurir/issues). Tested a courier in a country marked "not verified"? Please open an issue with the result.

## License

MIT
