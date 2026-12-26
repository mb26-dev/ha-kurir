"""Constants for the Kurir integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "kurir"
NAME: Final = "Kurir"
VERSION: Final = "1.0.0b16"

CONF_COUNTRY: Final = "country"
CONF_ETRACKINGS_KEY: Final = "etrackings_api_key"
CONF_ETRACKINGS_SECRET: Final = "etrackings_key_secret"
CONF_SCAN_INTERVAL: Final = "scan_interval"
CONF_KEEP_DELIVERED_DAYS: Final = "keep_delivered_days"
CONF_ETRACKINGS_MONTHLY_LIMIT: Final = "etrackings_monthly_limit"
CONF_ETRACKINGS_RESET_DAY: Final = "etrackings_reset_day"

DEFAULT_SCAN_INTERVAL_MIN: Final = 60
MIN_SCAN_INTERVAL_MIN: Final = 30
DEFAULT_KEEP_DELIVERED_DAYS: Final = 3
DEFAULT_ETRACKINGS_MONTHLY_LIMIT: Final = 45
DEFAULT_ETRACKINGS_RESET_DAY: Final = 1

# Country code -> public SPX (Shopee Express) tracking host.
# All of them run the same tracking platform; Thailand, Malaysia, Vietnam,
# the Philippines and Singapore are verified, Indonesia is unverified.
SPX_HOSTS: Final = {
    "th": "spx.co.th",
    "my": "spx.com.my",
    "id": "spx.co.id",
    "vn": "spx.vn",
    "ph": "spx.ph",
    "sg": "spx.sg",
}

COUNTRIES: Final = {
    "th": "Thailand",
    "my": "Malaysia",
    "id": "Indonesia",
    "vn": "Vietnam",
    "ph": "Philippines",
    "sg": "Singapore",
}

# Flash Express public tracking endpoint (Thailand only for now).
FLASH_HOSTS: Final = {
    "th": "www.flashexpress.com",
}
FLASH_MAX_BATCH: Final = 20

ETRACKINGS_URL: Final = "https://api.etrackings.com/api/v3/tracks/find"

# Cainiao global tracking (AliExpress parcels), public endpoint of global.cainiao.com.
CAINIAO_URL: Final = "https://global.cainiao.com/global/detail.json"
CAINIAO_MAX_BATCH: Final = 10

CARRIER_FLASH: Final = "flash"
CARRIER_SPX: Final = "spx"
CARRIER_CAINIAO: Final = "cainiao"
CARRIER_ETRACKINGS: Final = "etrackings"

CARRIER_NAMES: Final = {
    CARRIER_FLASH: "Flash Express",
    CARRIER_SPX: "Shopee Express",
    CARRIER_CAINIAO: "Cainiao (AliExpress)",
    CARRIER_ETRACKINGS: "eTrackings",
}

# eTrackings courier keys for carriers Kurir can only reach through eTrackings.
ETRACKINGS_COURIERS: Final = {
    CARRIER_FLASH: "flash-express",
    "jt": "jt-express",
    "kerry": "kerry-express",
    "thaipost": "thailand-post",
    "dhl": "dhl-ecommerce",
    "ninjavan": "ninja-van",
    "best": "best-express",
}

# Parcel status values (also used as sensor enum options).
STATUS_PENDING: Final = "pending"
STATUS_PACKED: Final = "packed"
STATUS_IN_TRANSIT: Final = "in_transit"
STATUS_OUT_FOR_DELIVERY: Final = "out_for_delivery"
STATUS_FAILED_ATTEMPT: Final = "failed_attempt"
STATUS_DELIVERED: Final = "delivered"
STATUS_RETURNED: Final = "returned"
STATUS_UNKNOWN: Final = "unknown"

STATUSES: Final = [
    STATUS_PENDING,
    STATUS_PACKED,
    STATUS_IN_TRANSIT,
    STATUS_OUT_FOR_DELIVERY,
    STATUS_FAILED_ATTEMPT,
    STATUS_DELIVERED,
    STATUS_RETURNED,
    STATUS_UNKNOWN,
]

# Progress step for the card: 1 ordered/pending, 2 packed, 3 shipped, 4 delivered.
STATUS_STEP: Final = {
    STATUS_PENDING: 1,
    STATUS_PACKED: 2,
    STATUS_IN_TRANSIT: 3,
    STATUS_OUT_FOR_DELIVERY: 3,
    STATUS_FAILED_ATTEMPT: 3,
    STATUS_DELIVERED: 4,
    STATUS_RETURNED: 3,
    STATUS_UNKNOWN: 1,
}

EVENT_PARCEL_UPDATE: Final = "kurir_parcel_update"

SERVICE_ADD_PARCEL: Final = "add_parcel"
SERVICE_ADD_FROM_TEXT: Final = "add_from_text"
SERVICE_REMOVE_PARCEL: Final = "remove_parcel"
SERVICE_REFRESH: Final = "refresh"
SERVICE_SET_ETRACKINGS_USAGE: Final = "set_etrackings_usage"
SERVICE_IMPORT_EVENTS: Final = "import_events"

ATTR_TRACKING_NUMBER: Final = "tracking_number"
ATTR_NAME: Final = "name"
ATTR_CARRIER: Final = "carrier"
ATTR_TEXT: Final = "text"
ATTR_USED: Final = "used"
ATTR_EVENTS: Final = "events"
ATTR_STATUS: Final = "status"
ATTR_SOURCE: Final = "source"
ATTR_SHOP: Final = "shop"

# Shops a parcel can come from; the card shows a badge for each.
SHOPS: Final = ["lazada", "shopee", "aliexpress", "amazon", "other"]
SHOP_NAMES: Final = {"lazada": "Lazada", "shopee": "Shopee", "aliexpress": "AliExpress", "amazon": "Amazon", "other": ""}

STORAGE_VERSION: Final = 1
MAX_EVENTS_STORED: Final = 20

CARD_URL: Final = "/kurir/kurir-card.js"
ICONS_URL: Final = "/kurir/icons"

# Orders (Kurir 1.0): one state per order, forward only
ORDER_ORDERED: Final = "ordered"
ORDER_PACKED: Final = "packed"
ORDER_SHIPPED: Final = "shipped"
ORDER_IN_TRANSIT: Final = "in_transit"
ORDER_OUT_FOR_DELIVERY: Final = "out_for_delivery"
ORDER_FAILED_ATTEMPT: Final = "failed_attempt"
ORDER_DELIVERED: Final = "delivered"
ORDER_CANCELLED: Final = "cancelled"
ORDER_RETURNED: Final = "returned"
ORDER_STATES: Final = (
    ORDER_ORDERED,
    ORDER_PACKED,
    ORDER_SHIPPED,
    ORDER_IN_TRANSIT,
    ORDER_OUT_FOR_DELIVERY,
    ORDER_FAILED_ATTEMPT,
    ORDER_DELIVERED,
    ORDER_CANCELLED,
    ORDER_RETURNED,
)
ORDER_RANK: Final = {
    ORDER_ORDERED: 1,
    ORDER_PACKED: 2,
    ORDER_SHIPPED: 3,
    ORDER_IN_TRANSIT: 4,
    ORDER_OUT_FOR_DELIVERY: 5,
    ORDER_FAILED_ATTEMPT: 5,
    ORDER_DELIVERED: 6,
}
ORDER_FINAL: Final = frozenset({ORDER_DELIVERED, ORDER_CANCELLED, ORDER_RETURNED})
ORDER_SHOPS: Final = ("lazada", "shopee", "aliexpress")
STUCK_DAYS: Final = {"lazada": 4, "shopee": 4, "aliexpress": 10}
EVENT_ORDER_UPDATE: Final = "kurir_order_update"

CONF_MAILBOXES: Final = "mailboxes"
MAIL_POLL_SECONDS: Final = 60
MAIL_RUN_TIMEOUT: Final = 180
MAIL_MAX_PER_FOLDER: Final = 25
MAIL_SEARCH_DAYS: Final = 30
CONF_AI_TASK: Final = "ai_task_entity"
CONF_NOTIFY_TARGETS: Final = "notify_targets"
CONF_NOTIFY_EVENTS: Final = "notify_events"
CONF_STUCK_DAYS: Final = "stuck_days"
NOTIFY_EVENTS: Final = ("out_for_delivery", "failed_attempt", "delivered", "cancelled", "stuck", "source_failed")
DEFAULT_NOTIFY_EVENTS: Final = ("out_for_delivery", "failed_attempt", "cancelled", "stuck", "source_failed")
