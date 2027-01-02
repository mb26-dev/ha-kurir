"""Courier clients and parsers for Kurir.

The parsers are plain functions without Home Assistant imports, so they can be
tested on their own. The fetch functions take an aiohttp ClientSession.
"""

from __future__ import annotations

import logging
import re
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta, timezone
from typing import Any

from .const import (
    CAINIAO_URL,
    CARRIER_CAINIAO,
    CARRIER_ETRACKINGS,
    CARRIER_FLASH,
    CARRIER_SPX,
    ETRACKINGS_URL,
    MAX_EVENTS_STORED,
    SPX_HOSTS,
    STATUS_DELIVERED,
    STATUS_FAILED_ATTEMPT,
    STATUS_IN_TRANSIT,
    STATUS_OUT_FOR_DELIVERY,
    STATUS_PACKED,
    STATUS_PENDING,
    STATUS_RETURNED,
    STATUS_STEP,
)

_LOGGER = logging.getLogger(__name__)

USER_AGENT = "Mozilla/5.0 (Home Assistant; Kurir parcel tracking)"

try:
    from aiohttp import ClientTimeout

    REQUEST_TIMEOUT: Any = ClientTimeout(total=20)
except ImportError:  # the parsers stay importable without aiohttp (tests)
    REQUEST_TIMEOUT = 20

# Thai province names -> English, used for Flash Express and Thai SPX hubs.
THAI_PROVINCES: dict[str, str] = {
    "กรุงเทพมหานคร": "Bangkok",
    "กรุงเทพฯ": "Bangkok",
    "กรุงเทพ": "Bangkok",
    "กระบี่": "Krabi",
    "กาญจนบุรี": "Kanchanaburi",
    "กาฬสินธุ์": "Kalasin",
    "กำแพงเพชร": "Kamphaeng Phet",
    "ขอนแก่น": "Khon Kaen",
    "จันทบุรี": "Chanthaburi",
    "ฉะเชิงเทรา": "Chachoengsao",
    "ชลบุรี": "Chonburi",
    "ชัยนาท": "Chai Nat",
    "ชัยภูมิ": "Chaiyaphum",
    "ชุมพร": "Chumphon",
    "เชียงราย": "Chiang Rai",
    "เชียงใหม่": "Chiang Mai",
    "ตรัง": "Trang",
    "ตราด": "Trat",
    "ตาก": "Tak",
    "นครนายก": "Nakhon Nayok",
    "นครปฐม": "Nakhon Pathom",
    "นครพนม": "Nakhon Phanom",
    "นครราชสีมา": "Nakhon Ratchasima",
    "นครศรีธรรมราช": "Nakhon Si Thammarat",
    "นครสวรรค์": "Nakhon Sawan",
    "นนทบุรี": "Nonthaburi",
    "นราธิวาส": "Narathiwat",
    "น่าน": "Nan",
    "บึงกาฬ": "Bueng Kan",
    "บุรีรัมย์": "Buriram",
    "ปทุมธานี": "Pathum Thani",
    "ประจวบคีรีขันธ์": "Prachuap Khiri Khan",
    "ปราจีนบุรี": "Prachinburi",
    "ปัตตานี": "Pattani",
    "พระนครศรีอยุธยา": "Ayutthaya",
    "พะเยา": "Phayao",
    "พังงา": "Phang Nga",
    "พัทลุง": "Phatthalung",
    "พิจิตร": "Phichit",
    "พิษณุโลก": "Phitsanulok",
    "เพชรบุรี": "Phetchaburi",
    "เพชรบูรณ์": "Phetchabun",
    "แพร่": "Phrae",
    "ภูเก็ต": "Phuket",
    "มหาสารคาม": "Maha Sarakham",
    "มุกดาหาร": "Mukdahan",
    "แม่ฮ่องสอน": "Mae Hong Son",
    "ยโสธร": "Yasothon",
    "ยะลา": "Yala",
    "ร้อยเอ็ด": "Roi Et",
    "ระนอง": "Ranong",
    "ระยอง": "Rayong",
    "ราชบุรี": "Ratchaburi",
    "ลพบุรี": "Lopburi",
    "ลำปาง": "Lampang",
    "ลำพูน": "Lamphun",
    "เลย": "Loei",
    "ศรีสะเกษ": "Sisaket",
    "สกลนคร": "Sakon Nakhon",
    "สงขลา": "Songkhla",
    "สตูล": "Satun",
    "สมุทรปราการ": "Samut Prakan",
    "สมุทรสงคราม": "Samut Songkhram",
    "สมุทรสาคร": "Samut Sakhon",
    "สระแก้ว": "Sa Kaeo",
    "สระบุรี": "Saraburi",
    "สิงห์บุรี": "Sing Buri",
    "สุโขทัย": "Sukhothai",
    "สุพรรณบุรี": "Suphan Buri",
    "สุราษฎร์ธานี": "Surat Thani",
    "สุรินทร์": "Surin",
    "หนองคาย": "Nong Khai",
    "หนองบัวลำภู": "Nong Bua Lamphu",
    "อ่างทอง": "Ang Thong",
    "อำนาจเจริญ": "Amnat Charoen",
    "อุดรธานี": "Udon Thani",
    "อุตรดิตถ์": "Uttaradit",
    "อุทัยธานี": "Uthai Thani",
    "อุบลราชธานี": "Ubon Ratchathani",
}

_THAI_CHARS = re.compile(r"[฀-๿]")
_PROVINCE_IN_ADDRESS = re.compile(r"จังหวัด\s*(\S+)")
# Courier texts sometimes carry the driver's phone number; never keep it.
_PERSONAL = re.compile(r"phone|tel\b|โทร|\d{6,}", re.IGNORECASE)
_CLOCK_ONLY = re.compile(r"^\d{1,2}:\d{2}(:\d{2})?$")

# Cross-border parcels from China carry Chinese place names (SPX: "浙江,嘉兴市").
_CJK_CHARS = re.compile(r"[㐀-䶿一-鿿豈-﫿　-〿＀-￯]")

# Chinese provinces, municipalities and SARs -> English.
CHINESE_PROVINCES: dict[str, str] = {
    "北京": "Beijing",
    "天津": "Tianjin",
    "上海": "Shanghai",
    "重庆": "Chongqing",
    "河北": "Hebei",
    "山西": "Shanxi",
    "内蒙古": "Inner Mongolia",
    "辽宁": "Liaoning",
    "吉林": "Jilin",
    "黑龙江": "Heilongjiang",
    "江苏": "Jiangsu",
    "浙江": "Zhejiang",
    "安徽": "Anhui",
    "福建": "Fujian",
    "江西": "Jiangxi",
    "山东": "Shandong",
    "河南": "Henan",
    "湖北": "Hubei",
    "湖南": "Hunan",
    "广东": "Guangdong",
    "广西": "Guangxi",
    "海南": "Hainan",
    "四川": "Sichuan",
    "贵州": "Guizhou",
    "云南": "Yunnan",
    "西藏": "Tibet",
    "陕西": "Shaanxi",
    "甘肃": "Gansu",
    "青海": "Qinghai",
    "宁夏": "Ningxia",
    "新疆": "Xinjiang",
    "香港": "Hong Kong",
    "澳门": "Macau",
    "台湾": "Taiwan",
}

# Cities that commonly appear as origin or hub of cross-border parcels -> English.
CHINESE_CITIES: dict[str, str] = {
    # Guangdong
    "深圳": "Shenzhen",
    "广州": "Guangzhou",
    "东莞": "Dongguan",
    "佛山": "Foshan",
    "中山": "Zhongshan",
    "珠海": "Zhuhai",
    "惠州": "Huizhou",
    "汕头": "Shantou",
    "揭阳": "Jieyang",
    "潮州": "Chaozhou",
    "江门": "Jiangmen",
    "肇庆": "Zhaoqing",
    "清远": "Qingyuan",
    # Zhejiang
    "杭州": "Hangzhou",
    "宁波": "Ningbo",
    "嘉兴": "Jiaxing",
    "金华": "Jinhua",
    "义乌": "Yiwu",
    "温州": "Wenzhou",
    "台州": "Taizhou",
    "绍兴": "Shaoxing",
    "湖州": "Huzhou",
    "丽水": "Lishui",
    "衢州": "Quzhou",
    # Jiangsu
    "苏州": "Suzhou",
    "南京": "Nanjing",
    "无锡": "Wuxi",
    "常州": "Changzhou",
    "南通": "Nantong",
    "昆山": "Kunshan",
    "扬州": "Yangzhou",
    "徐州": "Xuzhou",
    # Fujian
    "厦门": "Xiamen",
    "福州": "Fuzhou",
    "泉州": "Quanzhou",
    "莆田": "Putian",
    "漳州": "Zhangzhou",
    # Shandong
    "青岛": "Qingdao",
    "济南": "Jinan",
    "临沂": "Linyi",
    "烟台": "Yantai",
    "潍坊": "Weifang",
    # Other hubs
    "保定": "Baoding",
    "石家庄": "Shijiazhuang",
    "郑州": "Zhengzhou",
    "武汉": "Wuhan",
    "长沙": "Changsha",
    "成都": "Chengdu",
    "西安": "Xi'an",
    "合肥": "Hefei",
    "南昌": "Nanchang",
    "南宁": "Nanning",
    "凭祥": "Pingxiang",
    "昆明": "Kunming",
    "沈阳": "Shenyang",
    "大连": "Dalian",
}

# Patterns used to recognise tracking numbers in free text.
_TN_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (CARRIER_SPX, re.compile(r"(?<![A-Z0-9])(SPX(?:TH|MY|ID|VN|PH|SG)[0-9A-Z]{8,16})(?![A-Z0-9])")),
    (CARRIER_FLASH, re.compile(r"(?<![A-Z0-9])(TH[0-9]{2}[0-9A-Z]{9,13})(?![A-Z0-9])")),
    ("thaipost", re.compile(r"(?<![A-Z0-9])([A-Z]{2}[0-9]{9}TH)(?![A-Z0-9])")),
    ("kerry", re.compile(r"(?<![A-Z0-9])(KER[A-Z0-9]{8,14})(?![A-Z0-9])")),
    # AliExpress / Cainiao package numbers: AP00100290840062, LP00654321987654.
    (CARRIER_CAINIAO, re.compile(r"(?<![A-Z0-9])((?:AP|LP)[0-9]{12,18})(?![A-Z0-9])")),
]

FLASH_ACTIONS: dict[str, str] = {
    "RECEIVED": "Picked up by courier",
    "RECEIVE_WAREHOUSE_SCAN": "Arrived at hub",
    "ARRIVAL_WAREHOUSE_SCAN": "Arrived at hub",
    "SHIPMENT_WAREHOUSE_SCAN": "Departed hub",
    "DELIVERY_TICKET_CREATION_SCAN": "Out for delivery",
    "DELIVERY_MARKER": "Delivery attempt failed",
    "DELIVERY_CONFIRM": "Delivered",
    "DETAIN_WAREHOUSE": "Held at hub",
    "DIFFICULTY_HANDOVER": "Delivery problem reported",
    "CONTINUE_TRANSPORT": "Back in transit",
}

def _spx_fallback_name(raw: str) -> str:
    """Readable name for SPX codes not in SPX_EVENTS."""
    low = raw.lower()
    if low.startswith("dropoff done") or "sender has shipped" in low:
        return "Handed to courier by seller"
    if low.startswith("pickup") or "picked up" in low:
        return "Picked up by courier"
    if low.startswith("arrived") or "inbound" in low:
        return "Arrived at hub"
    if low.startswith("depart") or "outbound" in low:
        return "Departed hub"
    return raw or "In transit"


SPX_EVENTS: dict[str, str] = {
    "F000": "Label created, waiting for pickup",
    "F096": "Handed to courier by seller",
    "F098": "Handed to courier by seller",
    "F100": "Handed to courier by seller",
    "F200": "Arrived at origin warehouse",
    "F299": "Departed origin warehouse",
    "F300": "Handed to air forwarder",
    "F339": "Cleared export customs",
    "F341": "Departed origin port",
    "F360": "Arrived in destination country",
    "F399": "Cleared import customs",
    "F419": "Handed to domestic courier",
    "F430": "Arrived at hub",
    "F510": "Arrived at hub",
    "F540": "Departed hub",
    "F598": "Driver assigned",
    "F599": "Arrived at local hub",
    "F600": "Out for delivery",
}

# Cainiao action codes -> Kurir event names (the same names as the other couriers,
# so the card translates them). Unknown codes are matched by prefix below.
CAINIAO_EVENTS: dict[str, str] = {
    "WMS_CONFIRMED": "Label created, waiting for pickup",
    "GTMS_ORDER_INFO_UPDATE": "Delivery details updated",
    "PU_PICKUP_SUCCESS": "Picked up by courier",
    "CW_SIGN_IN_SUCCESS": "Arrived at origin warehouse",
    "CW_INBOUND": "Arrived at origin warehouse",
    "CW_OUTBOUND": "Departed origin warehouse",
    "CW_OUTBOUND_SUCCESS": "Departed origin warehouse",
    "SC_INBOUND_SUCCESS": "Arrived at hub",
    "SC_OUTBOUND_SUCCESS": "Departed hub",
    "LH_HO_IN_SUCCESS": "Arrived at origin port",
    "CC_EX_START": "Export customs clearance started",
    "CC_EX_SUCCESS": "Cleared export customs",
    "LH_HO_AIRLINE": "Handed to air forwarder",
    "LH_DEPART": "Departed origin port",
    "LH_ARRIVE": "Arrived in destination country",
    "CC_IM_START": "Import customs clearance started",
    "CC_IM_SUCCESS": "Cleared import customs",
    "CC_HO_OUT_SUCCESS": "Cleared import customs",
    "LH_HO_OUT_SUCCESS": "Handed to domestic courier",
    "TD_TRANS_ARRIVE_C": "Arrived in transit country",
    "TD_TRANSWH_OUTBOUND": "Departed transit country",
    "TD_TRANS_DEPART_C": "Departed transit country",
    "TD_TRANS_ARRIVE_DCP": "Arrived at hub",
    "GTMS_ACCEPT": "Handed to domestic courier",
    "GTMS_DO_DEPART": "Out for delivery",
    "GTMS_DELIVERING": "Out for delivery",
    "GTMS_SIGNED": "Delivered",
}

ETRACKINGS_STATUS: dict[str, str] = {
    "ON_PENDING": STATUS_PACKED,
    "ON_PRE_TRANSIT": STATUS_PACKED,
    "ON_PICKED_UP": STATUS_IN_TRANSIT,
    "ON_SHIPPING": STATUS_OUT_FOR_DELIVERY,
    "ON_DELIVERED": STATUS_DELIVERED,
    "ON_RETURNED": STATUS_RETURNED,
    "ON_RETURN": STATUS_RETURNED,
    "ON_PROBLEM": STATUS_FAILED_ATTEMPT,
}

# "Delivered" counts only when the text says it has happened. The word alone is not enough:
# "in the process of being delivered", "will be delivered", "not yet delivered".
_LATER = r"(?! (?:by|soon|to you soon|within|tomorrow|today by)\b)"
DELIVERED_PHRASES = (
    r"(?:^|\n)\W*(?:successfully )?delivered\b" + _LATER,
    r"\b(?:has|have) (?:already |now )?been (?:fully |successfully )?delivered\b",
    r"\b(?:was|were) (?:fully |successfully )?delivered\b",
    r"\b(?:package|parcel|order|shipment|items?)(?: #?[0-9A-Z]{8,24}| #\d+)? (?:is |fully |successfully )?delivered\b" + _LATER,
)
_DELIVERED = re.compile("|".join(DELIVERED_PHRASES), re.I)
_BEING_DELIVERED = re.compile(r"\bbeing delivered\b", re.I)


def says_delivered(text: str) -> bool:
    """True when a scan or status text says that the parcel has been delivered."""
    return bool(_DELIVERED.search(text or ""))


_FAIL_WORDS = ("fail", "unsuccessful", "not delivered", "problematic", "unable to deliver")


class CourierBlocked(Exception):
    """The courier answered with a bot check instead of data."""


class CourierError(Exception):
    """The courier request failed."""


class CourierUnreachable(CourierError):
    """There was no connection at all: the request was never sent."""


class CourierNotFound(CourierError):
    """The courier (or eTrackings) does not know this tracking number (yet)."""


@dataclass
class TrackEvent:
    """One scan event of a parcel."""

    time: str
    event: str
    location: str = ""

    def __post_init__(self) -> None:
        self.location = scrub_location(self.location)


@dataclass
class TrackResult:
    """Normalised tracking state of one parcel."""

    tracking_number: str
    carrier: str
    status: str = STATUS_PENDING
    event: str = ""
    location: str = ""
    time: str = ""
    delivered_at: str = ""
    source: str = ""
    events: list[TrackEvent] = field(default_factory=list)
    # The same parcel's number at the local courier, as far as the source names it.
    alias: str = ""

    @property
    def step(self) -> int:
        """Progress step 1-4 for the card."""
        return STATUS_STEP.get(self.status, 1)

    def as_dict(self) -> dict[str, Any]:
        """Serialisable form (storage and attributes)."""
        data = asdict(self)
        data["step"] = self.step
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TrackResult:
        """Rebuild from storage."""
        events = [
            TrackEvent(time=e.get("time", ""), event=scrub_event(e.get("event", "")), location=scrub_location(e.get("location", "")))
            for e in data.get("events", [])
        ]
        return cls(
            tracking_number=data["tracking_number"],
            carrier=data.get("carrier", ""),
            status=data.get("status", STATUS_PENDING),
            event=scrub_event(data.get("event", "")),
            location=scrub_location(data.get("location", "")),
            time=data.get("time", ""),
            delivered_at=data.get("delivered_at", ""),
            source=data.get("source", ""),
            events=events,
            alias=data.get("alias", ""),
        )


# --------------------------------------------------------------------------
# Tracking number helpers
# --------------------------------------------------------------------------


def chinese_place(text: str) -> str:
    """Readable English place for text with Chinese characters.

    "浙江,嘉兴市,秀洲区" -> "Zhejiang, Jiaxing". Unknown places become "China";
    Latin parts of mixed text are kept ("Shenzhen 深圳" -> "Shenzhen").
    """
    province = next((en for zh, en in CHINESE_PROVINCES.items() if zh in text), "")
    city = next((en for zh, en in CHINESE_CITIES.items() if zh in text), "")
    parts = [p for p in (province, city) if p]
    if len(parts) == 2 and parts[0] == parts[1]:
        parts = parts[:1]
    if parts:
        return ", ".join(parts)
    latin = re.sub(r"\s*[,;/]\s*", ", ", _CJK_CHARS.sub(" ", text))
    latin = re.sub(r"\s+", " ", latin).strip(" ,-")
    return latin if re.search(r"[A-Za-z]{2,}", latin) else "China"


def scrub_location(text: str) -> str:
    """Drop places that carry personal data (a driver's phone number); translate Chinese places."""
    if not text or _PERSONAL.search(text):
        return ""
    if _THAI_CHARS.search(text):
        # Thai place names (e.g. from imported timelines or older stored data) are shown in English.
        return THAI_PROVINCES.get(text.strip()) or _thai_place(text) or ""
    if _CJK_CHARS.search(text):
        body = text.strip()
        prefix = ""
        if body.startswith("→"):
            prefix, body = "→ ", body[1:].strip()
        return f"{prefix}{chinese_place(body)}"
    return text


def scrub_event(text: str) -> str:
    """An event that is only a clock time (older eTrackings parsing) becomes 'In transit'."""
    return "In transit" if text and _CLOCK_ONLY.match(text.strip()) else (text or "")


def normalize_tracking_number(value: str) -> str:
    """Upper-case and strip spaces and dashes."""
    return re.sub(r"[\s\-]", "", str(value or "")).upper()


def detect_carrier(tracking_number: str) -> str | None:
    """Guess the carrier from the shape of a tracking number."""
    tn = normalize_tracking_number(tracking_number)
    for carrier, pattern in _TN_PATTERNS:
        match = pattern.search(tn)
        if match and match.group(1) == tn:
            return carrier
    return None


# Lazada's own reference of a package (LXBTH...), shown next to the number of the courier. Nobody scans it.
_REFERENCE = re.compile(r"^LXB[A-Z]{2}\d+$")


def is_reference(tracking_number: str) -> bool:
    """True for a shop's package reference, which never gets a status of its own."""
    return bool(_REFERENCE.match(normalize_tracking_number(tracking_number)))


def carrier_for(tracking_number: str, shop: str) -> str | None:
    """Carrier of a parcel that a shop has named for an order; None when the number is no parcel."""
    tn = normalize_tracking_number(tracking_number)
    if shop == "aliexpress":
        # Cainiao knows every number of AliExpress' mails, also the one of the local courier.
        return CARRIER_CAINIAO if len(re.findall(r"\d", tn)) >= 6 else None
    known = detect_carrier(tn)
    if known:
        return known
    return "other" if len(re.findall(r"\d", tn)) >= 6 and not is_reference(tn) else None


def resolve_alias(parcels: dict[str, dict[str, Any]], tracking_number: str) -> str:
    """The tracked parcel that has this number as its second one (the local courier's), else the number itself."""
    tn = normalize_tracking_number(tracking_number)
    if tn in parcels:
        return tn
    return next((key for key, p in parcels.items() if (p.get("track") or {}).get("alias") == tn), tn)


def never_sent(err: BaseException) -> bool:
    """True when no connection was made, so that a request cannot have been counted by the service."""
    return any(cls.__name__ == "ClientConnectorError" for cls in type(err).__mro__)


def find_tracking_numbers(text: str) -> list[tuple[str, str]]:
    """Return (tracking_number, carrier) pairs found in free text, in order, without duplicates."""
    found: list[tuple[int, str, str]] = []
    upper = str(text or "").upper()
    for carrier, pattern in _TN_PATTERNS:
        for match in pattern.finditer(upper):
            found.append((match.start(1), match.group(1), carrier))
    found.sort()
    seen: set[str] = set()
    result: list[tuple[str, str]] = []
    for _, tn, carrier in found:
        if tn not in seen:
            seen.add(tn)
            result.append((tn, carrier))
    return result


def spx_country(tracking_number: str, default_country: str) -> str:
    """Country of an SPX number (SPXTH..., SPXMY..., TH... inside Thailand), falling back to the configured one."""
    tn = normalize_tracking_number(tracking_number)
    if tn.startswith("TH"):
        return "th"
    code = tn[3:5].lower() if tn.startswith("SPX") else ""
    return code if code in SPX_HOSTS else default_country


def _thai_place(text: str) -> str:
    """Translate a Thai province name contained in text, else return ''."""
    for thai, english in THAI_PROVINCES.items():
        if thai in text:
            return english
    return ""


# The courier collects from the seller. A "pickup point" is where the customer collects.
PICKUP = re.compile(
    r"pick(?:ed|ing)?[ -]?up(?![ -]?(?:point|location|station|shop|store|locker|cent(?:er|re)|counter|branch|kiosk|box))"
)
_BY_CUSTOMER = re.compile(r"\b(?:customer|recipient|buyer|consignee|receiver)\b|self[ -]?pick")
_TH_PICKUP_FAILED = re.compile(r"เข้ารับ.*(?:ไม่สำเร็จ|ล้มเหลว)")
_DELIVERY_FAILED = re.compile(
    r"deliver\w*\s+(?:attempt\s+)?(?:was\s+|is\s+|has\s+)?(?:fail|unsuccessful)"
    r"|(?:fail\w*|unsuccessful|unable to|not)\s+(?:to\s+)?deliver"
)
# Problems on the way, long before the door of the customer.
_ON_THE_WAY = re.compile(r"customs|clearance|inspection|warehouse|sorting|packing|drop[ -]?off|hand over")


def pickup_failed(text: str) -> bool:
    """The courier could not collect the parcel from the seller."""
    low = text.lower()
    if _TH_PICKUP_FAILED.search(low):
        return True
    return (
        any(word in low for word in _FAIL_WORDS)
        and bool(PICKUP.search(low))
        and not _DELIVERY_FAILED.search(low)
        and not _BY_CUSTOMER.search(low)
    )


def _is_failure(text: str) -> bool:
    """A failed delivery. Problems with the seller, at customs or in a warehouse are none."""
    low = text.lower()
    if _DELIVERY_FAILED.search(low):
        return True
    return any(word in low for word in _FAIL_WORDS) and not pickup_failed(text) and not _ON_THE_WAY.search(low)


# --------------------------------------------------------------------------
# Shopee Express (SPX)
# --------------------------------------------------------------------------


def _spx_location(record: dict[str, Any]) -> str:
    """Readable place for an SPX record: current location, else '→ next location'."""
    for key, prefix in (("current_location", ""), ("next_location", "→ ")):
        loc = record.get(key) or {}
        address = loc.get("full_address") or ""
        name = (loc.get("location_name") or "").strip()
        place = ""
        province = _PROVINCE_IN_ADDRESS.search(address)
        if province:
            place = THAI_PROVINCES.get(province.group(1), "") or _thai_place(province.group(1))
        if not place and name:
            if _THAI_CHARS.search(name):
                place = _thai_place(name)
            else:
                place = name.title() if name.isupper() else name
        if place:
            return f"{prefix}{place}"
    return ""


def parse_spx(tracking_number: str, payload: dict[str, Any]) -> TrackResult | None:
    """Parse the JSON of /shipment/order/open/order/get_order_info."""
    if not isinstance(payload, dict) or payload.get("retcode") != 0:
        return None
    info = (payload.get("data") or {}).get("sls_tracking_info") or {}
    records = info.get("records")
    if not isinstance(records, list):
        return None
    visible = [r for r in records if r.get("display_flag") == 1]
    result = TrackResult(tracking_number=tracking_number, carrier=CARRIER_SPX, source="SPX")
    if not visible:
        result.status = STATUS_PENDING
        return result

    max_milestone = max(int(r.get("milestone_code") or 0) for r in visible)
    events: list[TrackEvent] = []
    for record in visible[:MAX_EVENTS_STORED]:
        text = f"{record.get('tracking_name') or ''} {record.get('buyer_description') or ''}"
        code = record.get("tracking_code") or ""
        milestone = (record.get("milestone_name") or "").lower()
        low = text.lower()
        # Milestone 1 is "Preparing to ship": the parcel is still with the seller. 6 is "Out for delivery".
        step = int(record.get("milestone_code") or 0)
        failed = any(word in low for word in _FAIL_WORDS)
        if failed and step < 6 and (step == 1 or pickup_failed(text)):
            name = "Pickup attempt failed"
        elif failed and (step == 6 or _is_failure(text)):
            name = "Delivery attempt failed"
        elif milestone == "delivered" or says_delivered(record.get("tracking_name") or "") or says_delivered(record.get("buyer_description") or ""):
            name = "Delivered"
        elif "returned to" in low or "return to sender" in low or "returning to seller" in low:
            name = "Returned to sender"
        else:
            name = SPX_EVENTS.get(code) or _spx_fallback_name(record.get("tracking_name") or "")
        stamp = int(record.get("actual_time") or 0)
        when = datetime.fromtimestamp(stamp, tz=UTC).isoformat() if stamp else ""
        events.append(TrackEvent(time=when, event=name, location=_spx_location(record)))

    latest = events[0]
    latest_record = visible[0]
    if latest.event == "Delivery attempt failed":
        status = STATUS_FAILED_ATTEMPT
    elif latest.event == "Delivered":
        status = STATUS_DELIVERED
    elif latest.event == "Returned to sender":
        status = STATUS_RETURNED
    elif latest_record.get("tracking_code") == "F600" or int(latest_record.get("milestone_code") or 0) == 6:
        status = STATUS_OUT_FOR_DELIVERY
    elif max_milestone >= 2:
        status = STATUS_IN_TRANSIT
    else:
        status = STATUS_PACKED

    result.status = status
    result.events = events
    result.event = latest.event
    result.location = latest.location
    result.time = latest.time
    if status == STATUS_DELIVERED:
        result.delivered_at = latest.time
    return result


async def fetch_spx(session: Any, host: str, tracking_number: str) -> TrackResult | None:
    """Query one SPX parcel."""
    url = f"https://{host}/shipment/order/open/order/get_order_info"
    params = {"spx_tn": tracking_number, "language_code": "en"}
    headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
    try:
        async with session.get(url, params=params, headers=headers, timeout=REQUEST_TIMEOUT) as resp:
            if resp.status != 200:
                raise CourierError(f"SPX HTTP {resp.status}")
            if "json" not in resp.headers.get("Content-Type", ""):
                raise CourierBlocked("SPX answered without JSON")
            payload = await resp.json(content_type=None)
    except (CourierBlocked, CourierError):
        raise
    except Exception as err:  # noqa: BLE001 - network errors of any kind
        raise CourierError(f"SPX request failed: {err}") from err
    return parse_spx(tracking_number, payload)


# --------------------------------------------------------------------------
# Flash Express
# --------------------------------------------------------------------------

_BRACKET = re.compile(r"【([^】]*)】")
_FLASH_TZ = timezone(timedelta(hours=7))


def _flash_time(value: str) -> str:
    """Flash reports local Thai time as 'YYYY-MM-DD HH:MM:SS'."""
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S").replace(tzinfo=_FLASH_TZ).isoformat()
    except (TypeError, ValueError):
        return ""


def _flash_place(message: str) -> str:
    names = _BRACKET.findall(message or "")
    if not names:
        return ""
    last = names[-1].strip()
    return THAI_PROVINCES.get(last) or _thai_place(last) or ("" if _THAI_CHARS.search(last) else last)


def parse_flash(payload: dict[str, Any]) -> dict[str, TrackResult]:
    """Parse the JSON of Flash Express /webApi/tools/tracking."""
    results: dict[str, TrackResult] = {}
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, dict):
        return results
    for item in data.get("list") or []:
        tn = normalize_tracking_number(item.get("pno_display") or item.get("pno") or "")
        if not tn:
            continue
        routes = item.get("routes") or []
        events = [
            TrackEvent(
                time=_flash_time(r.get("routed_at") or ""),
                event=FLASH_ACTIONS.get(r.get("route_action") or "")
                or (r.get("route_action") or "In transit").replace("_", " ").capitalize(),
                location=_flash_place(r.get("message") or ""),
            )
            for r in routes[:MAX_EVENTS_STORED]
        ]
        action = (routes[0].get("route_action") if routes else "") or ""
        state = int(item.get("state") or 0)
        if state == 5 or action == "DELIVERY_CONFIRM":
            status = STATUS_DELIVERED
        elif action == "DELIVERY_MARKER":
            status = STATUS_FAILED_ATTEMPT
        elif action == "DELIVERY_TICKET_CREATION_SCAN":
            status = STATUS_OUT_FOR_DELIVERY
        elif routes:
            status = STATUS_IN_TRANSIT
        else:
            status = STATUS_PACKED
        result = TrackResult(tracking_number=tn, carrier=CARRIER_FLASH, status=status, source="Flash", events=events)
        if events:
            result.event, result.location, result.time = events[0].event, events[0].location, events[0].time
        else:
            result.event = "Label created, waiting for pickup"
        if status == STATUS_DELIVERED:
            result.delivered_at = result.time
        results[tn] = result
    return results


async def fetch_flash(session: Any, host: str, tracking_numbers: list[str]) -> dict[str, TrackResult]:
    """Query up to 20 Flash parcels in one request.

    Flash sometimes answers with a browser check page instead of JSON. Kurir does
    not try to get around it; CourierBlocked is raised and the caller decides.
    """
    url = f"https://{host}/webApi/tools/tracking"
    headers = {"Accept": "application/json", "Content-Type": "application/json", "User-Agent": USER_AGENT}
    body = {"search": ",".join(tracking_numbers)}
    try:
        async with session.post(url, json=body, headers=headers, timeout=REQUEST_TIMEOUT) as resp:
            ctype = resp.headers.get("Content-Type", "")
            if "json" not in ctype:
                raise CourierBlocked("Flash Express answered with a browser check page")
            if resp.status != 200:
                raise CourierError(f"Flash HTTP {resp.status}")
            payload = await resp.json(content_type=None)
    except (CourierBlocked, CourierError):
        raise
    except Exception as err:  # noqa: BLE001
        raise CourierError(f"Flash request failed: {err}") from err
    return parse_flash(payload)


# --------------------------------------------------------------------------
# Cainiao (AliExpress)
# --------------------------------------------------------------------------

_CAINIAO_PLACE = re.compile(r"^\s*\[([^\]]{1,60})\]")


def _cainiao_event(code: str, text: str) -> str:
    """Kurir event name for a Cainiao action code (prefix rules for unknown codes)."""
    if code in CAINIAO_EVENTS:
        return CAINIAO_EVENTS[code]
    low = text.lower()
    if (code.startswith("PU_") and "FAIL" in code) or (not code.startswith("GTMS_") and pickup_failed(text)):
        return "Pickup attempt failed"
    # Failures at customs or on the way are no failed delivery.
    if not code.startswith(("WMS_", "PU_", "CC_", "CW_", "SC_", "LH_", "TD_")) and ("FAIL" in code or _is_failure(text)):
        return "Delivery attempt failed"
    if "RETURN" in code or "returned to" in low or "return to sender" in low:
        return "Returned to sender"
    if code.startswith("GTMS_") and "SIGN" in code:
        return "Delivered"
    if "out for delivery" in low:
        return "Out for delivery"
    if code.startswith("CC_EX"):
        return "Cleared export customs" if "SUCCESS" in code else "Export customs clearance started"
    if code.startswith("CC_"):
        return "Cleared import customs" if "SUCCESS" in code else "Import customs clearance started"
    if code.startswith("SC_") or code.startswith("TD_"):
        return "Departed hub" if "OUT" in code or "DEPART" in code else "Arrived at hub"
    if code.startswith("CW_"):
        return "Departed origin warehouse" if "OUT" in code else "Arrived at origin warehouse"
    if code.startswith("LH_"):
        return "Departed origin port" if "DEPART" in code or "AIRLINE" in code else "In transit"
    if code.startswith("PU_"):
        return "Picked up by courier"
    if code.startswith("GTMS_"):
        return "Handed to domestic courier"
    return "In transit"


def _cainiao_place(record: dict[str, Any]) -> str:
    """Place in square brackets at the start of a Cainiao text: '[Fenggang Town] Departed ...'."""
    for key in ("desc", "standerdDesc"):
        match = _CAINIAO_PLACE.match(str(record.get(key) or ""))
        if match:
            return match.group(1).strip()
    return ""


def _cainiao_time(record: dict[str, Any]) -> str:
    stamp = record.get("time")
    try:
        return datetime.fromtimestamp(int(stamp) / 1000, tz=UTC).isoformat() if stamp else ""
    except (TypeError, ValueError, OverflowError):
        return ""


def parse_cainiao(payload: dict[str, Any]) -> dict[str, TrackResult]:
    """Parse the JSON of global.cainiao.com /global/detail.json (one entry per number)."""
    results: dict[str, TrackResult] = {}
    if not isinstance(payload, dict) or not payload.get("success"):
        return results
    for item in payload.get("module") or []:
        if not isinstance(item, dict):
            continue
        tn = normalize_tracking_number(item.get("mailNo") or "")
        if not tn:
            continue
        details = [d for d in item.get("detailList") or [] if isinstance(d, dict)]
        events: list[TrackEvent] = []
        for record in details[:MAX_EVENTS_STORED]:
            code = str(record.get("actionCode") or "").upper()
            text = f"{record.get('standerdDesc') or ''} {record.get('desc') or ''}"
            events.append(
                TrackEvent(time=_cainiao_time(record), event=_cainiao_event(code, text), location=_cainiao_place(record))
            )
        top = str(item.get("status") or "").upper()
        latest = events[0].event if events else ""
        if top == "DELIVERED" or latest == "Delivered":
            status = STATUS_DELIVERED
        elif latest == "Delivery attempt failed":
            status = STATUS_FAILED_ATTEMPT
        elif latest == "Pickup attempt failed":
            status = STATUS_PACKED
        elif latest == "Returned to sender" or "RETURN" in top:
            status = STATUS_RETURNED
        elif latest == "Out for delivery":
            status = STATUS_OUT_FOR_DELIVERY
        elif any(e.event not in ("Label created, waiting for pickup", "Delivery details updated") for e in events):
            status = STATUS_IN_TRANSIT
        else:
            status = STATUS_PACKED
        result = TrackResult(tracking_number=tn, carrier=CARRIER_CAINIAO, status=status, source="Cainiao", events=events)
        alias = normalize_tracking_number(item.get("copyRealMailNo") or "")
        result.alias = alias if alias != tn else ""
        if events:
            result.event, result.location, result.time = events[0].event, events[0].location, events[0].time
        else:
            result.event = "Label created, waiting for pickup"
        if status == STATUS_DELIVERED:
            result.delivered_at = result.time
        results[tn] = result
    return results


async def fetch_cainiao(session: Any, tracking_numbers: list[str]) -> dict[str, TrackResult]:
    """Query up to CAINIAO_MAX_BATCH AliExpress/Cainiao parcels in one request."""
    params = {"mailNos": ",".join(tracking_numbers), "lang": "en-US"}
    headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
    try:
        async with session.get(CAINIAO_URL, params=params, headers=headers, timeout=REQUEST_TIMEOUT) as resp:
            if resp.status != 200:
                raise CourierError(f"Cainiao HTTP {resp.status}")
            if "json" not in resp.headers.get("Content-Type", ""):
                raise CourierBlocked("Cainiao answered without JSON")
            payload = await resp.json(content_type=None)
    except (CourierBlocked, CourierError):
        raise
    except Exception as err:  # noqa: BLE001
        raise CourierError(f"Cainiao request failed: {err}") from err
    return parse_cainiao(payload)


# --------------------------------------------------------------------------
# eTrackings (optional, needs a free API key)
# --------------------------------------------------------------------------


def parse_etrackings(tracking_number: str, carrier: str, payload: dict[str, Any]) -> TrackResult | None:
    """Parse the JSON of eTrackings /api/v3/tracks/find."""
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, dict):
        return None
    details: list[dict[str, Any]] = []
    for day in data.get("timelines") or []:
        details.extend(day.get("details") or [])
    events: list[TrackEvent] = []
    for d in details[:MAX_EVENTS_STORED]:
        desc = d.get("description") or ""
        st = d.get("status") or ""
        if pickup_failed(desc):
            name = "Pickup attempt failed"
        elif _is_failure(desc):
            name = "Delivery attempt failed"
        elif st == "ON_DELIVERED":
            name = "Delivered"
        elif st == "ON_SHIPPING":
            name = "Out for delivery"
        elif st == "ON_PICKED_UP":
            name = "Picked up by courier"
        else:
            low = desc.lower()
            first = desc.split(" - ")[0].split(",")[0].strip()
            if "in transit from" in low or "departed" in low or "left the" in low:
                name = "Departed hub"
            elif "arriv" in low:
                name = "Arrived at hub"
            elif first and not _CLOCK_ONLY.match(first) and not _PERSONAL.search(first) and not _THAI_CHARS.search(first):
                name = first
            else:
                name = "In transit"
        segs = [s.strip() for s in desc.split(" - Shipping by")[0].split(",")]
        segs = [s for s in segs if s and not _PERSONAL.search(s)]
        place = _thai_place(segs[-1]) if len(segs) > 1 else ""
        if not place and len(segs) > 1 and not _THAI_CHARS.search(segs[-1]):
            place = segs[-1]
        events.append(TrackEvent(time=d.get("dateTime") or "", event=name, location=place))
    latest_text = (details[0].get("description") or "") if details else ""
    status = ETRACKINGS_STATUS.get(data.get("status") or "", STATUS_IN_TRANSIT if details else STATUS_PACKED)
    if pickup_failed(latest_text):
        status = STATUS_PACKED
    elif _is_failure(latest_text):
        status = STATUS_FAILED_ATTEMPT
    elif status == STATUS_FAILED_ATTEMPT and not any(d.get("status") == "ON_SHIPPING" for d in details):
        # A problem before the parcel was ever out for delivery.
        status = STATUS_IN_TRANSIT
    result = TrackResult(tracking_number=tracking_number, carrier=carrier, status=status, source="eTrackings", events=events)
    if events:
        result.event, result.location, result.time = events[0].event, events[0].location, events[0].time
    if status == STATUS_DELIVERED:
        result.delivered_at = result.time
    return result


async def fetch_etrackings(
    session: Any, api_key: str, key_secret: str, courier_key: str, tracking_number: str, carrier: str
) -> TrackResult | None:
    """Query one parcel at eTrackings (counts against the monthly quota)."""
    headers = {
        "Accept": "application/json",
        "Accept-Language": "en",
        "Content-Type": "application/json",
        "Etrackings-Api-Key": api_key,
        "Etrackings-Key-Secret": key_secret,
    }
    body = {"courier": courier_key, "trackingNo": tracking_number}
    try:
        async with session.post(ETRACKINGS_URL, json=body, headers=headers, timeout=REQUEST_TIMEOUT) as resp:
            if resp.status in (401, 403):
                raise CourierError("eTrackings rejected the API key")
            if resp.status == 404:
                raise CourierNotFound(f"eTrackings does not know {tracking_number} yet")
            if resp.status == 429:
                raise CourierError("eTrackings quota exhausted")
            if resp.status != 200:
                raise CourierError(f"eTrackings HTTP {resp.status}")
            payload = await resp.json(content_type=None)
    except CourierError:
        raise
    except Exception as err:  # noqa: BLE001
        if never_sent(err):
            raise CourierUnreachable(f"eTrackings not reachable: {err}") from err
        raise CourierError(f"eTrackings request failed: {err}") from err
    return parse_etrackings(tracking_number, carrier or CARRIER_ETRACKINGS, payload)


# --------------------------------------------------------------------------
# Imported timelines and merging of sources
# --------------------------------------------------------------------------

_STATUS_RANK = {
    STATUS_PENDING: 0,
    STATUS_PACKED: 1,
    STATUS_IN_TRANSIT: 2,
    STATUS_RETURNED: 2,
    STATUS_OUT_FOR_DELIVERY: 3,
    STATUS_FAILED_ATTEMPT: 3,
    STATUS_DELIVERED: 4,
}


def status_from_text(text: str) -> str:
    """Parcel status for a free-text scan event (an imported timeline line)."""
    low = (text or "").lower()
    if pickup_failed(low):
        return STATUS_PACKED
    if _is_failure(low):
        return STATUS_FAILED_ATTEMPT
    if "out for delivery" in low or "will attempt to deliver" in low or "on the way to you" in low or _BEING_DELIVERED.search(low):
        return STATUS_OUT_FOR_DELIVERY
    if "returned to" in low or "return to sender" in low or "returning to seller" in low:
        return STATUS_RETURNED
    if says_delivered(low):
        return STATUS_DELIVERED
    if any(w in low for w in ("handed over", "picked up", "pick up", "sorting", "hub", "arrived", "departed", "in transit", "transit", "customs", "shipped")):
        return STATUS_IN_TRANSIT
    if any(w in low for w in ("packed", "label", "ready to ship", "seller is preparing")):
        return STATUS_PACKED
    return STATUS_IN_TRANSIT


def normalize_time(value: str, tz: Any = None) -> str:
    """ISO time; a time without zone is taken in tz (default UTC+7, the courier countries' local time)."""
    if not value:
        return ""
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return ""
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=tz or _FLASH_TZ)
    return parsed.isoformat()


def _when(value: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat((value or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=_FLASH_TZ)


def _import_place(text: str) -> str:
    """English place for an imported location; Thai names are translated like Flash places."""
    if not text or not _THAI_CHARS.search(text):
        return text
    return THAI_PROVINCES.get(text) or _thai_place(text) or ""


def imported_track(
    tracking_number: str,
    carrier: str,
    events: list[dict[str, Any]],
    status: str = "",
    source: str = "Kurir Companion",
    tz: Any = None,
) -> TrackResult:
    """TrackResult from a timeline another source read (e.g. the Kurir Companion app)."""
    rows = [
        TrackEvent(
            time=normalize_time(str(e.get("time") or ""), tz),
            event=scrub_event(str(e.get("event") or "").strip()),
            location=_import_place(str(e.get("location") or "").strip()),
        )
        for e in events
        if str(e.get("event") or "").strip()
    ]
    rows.sort(key=lambda e: (_when(e.time) or datetime.min.replace(tzinfo=UTC)), reverse=True)
    rows = rows[:MAX_EVENTS_STORED]
    result = TrackResult(tracking_number=tracking_number, carrier=carrier, source=source, events=rows)
    if rows:
        result.event, result.location, result.time = rows[0].event, rows[0].location, rows[0].time
    result.status = status if status in _STATUS_RANK else (status_from_text(rows[0].event) if rows else STATUS_PENDING)
    if result.status == STATUS_DELIVERED:
        result.delivered_at = result.time
    return result


def merge_tracks(old: TrackResult | None, new: TrackResult) -> TrackResult:
    """Combine two views of the same parcel (courier API, eTrackings, an imported timeline).

    Events of both are kept (same minute and same text only once, newest first). The status
    comes from the source with the newest event; delivered always wins. A source without
    events never replaces one with events.
    """
    if old is None or (not old.events and old.status == STATUS_PENDING):
        return new
    if not new.events and _STATUS_RANK.get(new.status, 0) <= _STATUS_RANK.get(old.status, 0):
        return old
    seen: set[tuple[str, str]] = set()
    events: list[TrackEvent] = []
    for ev in [*new.events, *old.events]:
        when = _when(ev.time)
        # Same minute = same scan, even when two sources word it differently.
        key = (when.astimezone(UTC).strftime("%Y%m%d%H%M"), "") if when else (ev.time, ev.event.strip().lower())
        if key in seen:
            continue
        seen.add(key)
        events.append(ev)
    events.sort(key=lambda e: (_when(e.time) or datetime.min.replace(tzinfo=UTC)), reverse=True)
    events = events[:MAX_EVENTS_STORED]

    # To the minute, as above: the shop apps show no seconds.
    newest_old = _when(old.time) or _when(old.events[0].time if old.events else "")
    newest_new = _when(new.time) or _when(new.events[0].time if new.events else "")
    newest_old = newest_old and newest_old.replace(second=0, microsecond=0)
    newest_new = newest_new and newest_new.replace(second=0, microsecond=0)
    if STATUS_DELIVERED in (old.status, new.status):
        status = STATUS_DELIVERED
    elif newest_new and (not newest_old or newest_new > newest_old):
        status = new.status
    elif newest_old and (not newest_new or newest_old > newest_new):
        status = old.status
    else:
        status = new.status if _STATUS_RANK.get(new.status, 0) >= _STATUS_RANK.get(old.status, 0) else old.status

    sources = [s for s in dict.fromkeys(f"{old.source} + {new.source}".split(" + ")) if s]
    result = TrackResult(
        tracking_number=new.tracking_number,
        carrier=new.carrier or old.carrier,
        status=status,
        source=" + ".join(sources),
        events=events,
        alias=new.alias or old.alias,
    )
    if events:
        result.event, result.location, result.time = events[0].event, events[0].location, events[0].time
    else:
        result.event, result.location, result.time = new.event or old.event, new.location or old.location, new.time or old.time
    if status == STATUS_DELIVERED:
        result.delivered_at = old.delivered_at or new.delivered_at or result.time
    return result


def default_shop(carrier: str) -> str:
    """Shop a parcel most likely comes from when nobody said: Cainiao is AliExpress, SPX is Shopee."""
    return {CARRIER_CAINIAO: "aliexpress", CARRIER_SPX: "shopee"}.get(carrier or "", "")
