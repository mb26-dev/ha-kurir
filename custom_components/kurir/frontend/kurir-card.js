/*
 * Kurir card - parcel tracking card for the Kurir integration.
 * type: custom:kurir-card
 */
const KURIR_CARD_VERSION = "1.0.0b22";
const KURIR_RETURN = "kurir-card-return";

// UI texts and courier event names per language. English is the source; the
// events are the English names produced by the integration (carriers.py).
const KURIR_I18N = {
  en: {
    steps: ["Ordered", "Packed", "Shipped", "Delivered"],
    state: { pending: "Pending", packed: "Packed", in_transit: "In transit", out_for_delivery: "Out for delivery", failed_attempt: "Attempt failed", delivered: "Delivered", returned: "Returned", unknown: "Unknown" },
    tiles: ["Waiting", "On the way", "Out for delivery", "Delivered"],
    title: "Parcels",
    first_scan: "Waiting for the first scan",
    history: "Tracking history",
    not_found: "Kurir sensor not found. Set <code>entity</code> in the card config.",
    empty: "No parcels tracked. Use the kurir.add_parcel action to add one.",
    flash_blocked: "Flash Express is blocking automated requests right now; Flash parcels keep their last status",
    fallback: " (eTrackings fallback active)",
    stalled: "No new scan for {d} days",
    ev: {},
  },
  de: {
    steps: ["Bestellt", "Verpackt", "Versendet", "Zugestellt"],
    state: { pending: "Ausstehend", packed: "Verpackt", in_transit: "Unterwegs", out_for_delivery: "In Zustellung", failed_attempt: "Zustellung fehlgeschl.", delivered: "Zugestellt", returned: "Zurück", unknown: "Unbekannt" },
    tiles: ["Wartend", "Unterwegs", "In Zustellung", "Zugestellt"],
    title: "Pakete",
    first_scan: "Warte auf den ersten Scan",
    history: "Sendungsverlauf",
    not_found: "Kurir-Sensor nicht gefunden. Setze <code>entity</code> in der Kartenkonfiguration.",
    empty: "Keine Pakete. Füge eins mit der Aktion kurir.add_parcel hinzu.",
    flash_blocked: "Flash Express blockiert gerade automatische Abfragen; Flash-Pakete behalten ihren letzten Status",
    fallback: " (eTrackings-Ausweichweg aktiv)",
    stalled: "Seit {d} Tagen kein neuer Scan",
    ev: {
      "Delivery details updated": "Zustelldaten aktualisiert",
      "Arrived at origin port": "Im Abgangshafen angekommen",
      "Export customs clearance started": "Ausfuhrverzollung begonnen",
      "Import customs clearance started": "Einfuhrverzollung begonnen",
      "Arrived in transit country": "Im Transitland angekommen",
      "Departed transit country": "Transitland verlassen",
      "Arrived at hub": "Im Verteilzentrum angekommen",
      "Arrived at local hub": "Im Zustellstützpunkt angekommen",
      "Arrived at origin warehouse": "Im Absenderlager angekommen",
      "Arrived in destination country": "Im Zielland angekommen",
      "Back in transit": "Wieder unterwegs",
      "Cleared export customs": "Ausfuhrzoll erledigt",
      "Cleared import customs": "Einfuhrzoll erledigt",
      "Delivered": "Zugestellt",
      "Delivery attempt failed": "Zustellversuch fehlgeschlagen",
      "Pickup attempt failed": "Abholung beim Verkäufer fehlgeschlagen",
      "Delivery problem reported": "Zustellproblem gemeldet",
      "Departed hub": "Verteilzentrum verlassen",
      "Departed origin port": "Abgangshafen verlassen",
      "Departed origin warehouse": "Absenderlager verlassen",
      "Driver assigned": "Fahrer zugewiesen",
      "Handed to air forwarder": "An Luftfracht übergeben",
      "Handed to courier by seller": "Vom Verkäufer an den Kurier übergeben",
      "Handed to domestic courier": "An Inlandskurier übergeben",
      "Held at hub": "Im Verteilzentrum zurückgehalten",
      "In transit": "Unterwegs",
      "Label created, waiting for pickup": "Label erstellt, wartet auf Abholung",
      "Out for delivery": "In Zustellung",
      "Picked up by courier": "Vom Kurier abgeholt",
      "Returned to sender": "An Absender zurück",
    },
  },
  th: {
    steps: ["สั่งซื้อ", "แพ็ก", "จัดส่ง", "ได้รับ"],
    state: { pending: "รอดำเนินการ", packed: "แพ็กแล้ว", in_transit: "ระหว่างขนส่ง", out_for_delivery: "กำลังนำส่ง", failed_attempt: "นำส่งไม่สำเร็จ", delivered: "จัดส่งสำเร็จ", returned: "ตีกลับ", unknown: "ไม่ทราบ" },
    tiles: ["รอ", "ระหว่างทาง", "กำลังนำส่ง", "จัดส่งสำเร็จ"],
    title: "พัสดุ",
    first_scan: "รอการสแกนครั้งแรก",
    history: "ประวัติการขนส่ง",
    not_found: "ไม่พบเซนเซอร์ Kurir กำหนด <code>entity</code> ในการตั้งค่าการ์ด",
    empty: "ยังไม่มีพัสดุ ใช้ action kurir.add_parcel เพื่อเพิ่ม",
    flash_blocked: "ขณะนี้ Flash Express บล็อกคำขออัตโนมัติ พัสดุ Flash จะแสดงสถานะล่าสุด",
    fallback: " (ใช้ eTrackings สำรองอยู่)",
    stalled: "ไม่มีการสแกนใหม่ {d} วัน",
    ev: {
      "Delivery details updated": "อัปเดตข้อมูลการจัดส่งแล้ว",
      "Arrived at origin port": "ถึงท่าต้นทางแล้ว",
      "Export customs clearance started": "เริ่มพิธีการศุลกากรขาออก",
      "Import customs clearance started": "เริ่มพิธีการศุลกากรขาเข้า",
      "Arrived in transit country": "ถึงประเทศทางผ่านแล้ว",
      "Departed transit country": "ออกจากประเทศทางผ่านแล้ว",
      "Arrived at hub": "ถึงศูนย์คัดแยก",
      "Arrived at local hub": "ถึงสาขาปลายทาง",
      "Arrived at origin warehouse": "ถึงคลังต้นทาง",
      "Arrived in destination country": "ถึงประเทศปลายทาง",
      "Back in transit": "กลับมาขนส่งอีกครั้ง",
      "Cleared export customs": "ผ่านพิธีการศุลกากรขาออก",
      "Cleared import customs": "ผ่านพิธีการศุลกากรขาเข้า",
      "Delivered": "จัดส่งสำเร็จ",
      "Delivery attempt failed": "นำส่งไม่สำเร็จ",
      "Pickup attempt failed": "เข้ารับพัสดุไม่สำเร็จ",
      "Delivery problem reported": "แจ้งปัญหาการจัดส่ง",
      "Departed hub": "ออกจากศูนย์คัดแยก",
      "Departed origin port": "ออกจากท่าต้นทาง",
      "Departed origin warehouse": "ออกจากคลังต้นทาง",
      "Driver assigned": "มอบหมายพนักงานส่งแล้ว",
      "Handed to air forwarder": "ส่งมอบให้สายการบินขนส่ง",
      "Handed to courier by seller": "ผู้ขายส่งมอบให้ขนส่งแล้ว",
      "Handed to domestic courier": "ส่งมอบให้ขนส่งในประเทศ",
      "Held at hub": "พักไว้ที่ศูนย์คัดแยก",
      "In transit": "ระหว่างขนส่ง",
      "Label created, waiting for pickup": "สร้างใบปะหน้าแล้ว รอเข้ารับ",
      "Out for delivery": "กำลังนำส่ง",
      "Picked up by courier": "ขนส่งเข้ารับพัสดุแล้ว",
      "Returned to sender": "ตีกลับถึงผู้ส่ง",
    },
  },
  vi: {
    steps: ["Đã đặt", "Đóng gói", "Đã gửi", "Đã giao"],
    state: { pending: "Đang chờ", packed: "Đã đóng gói", in_transit: "Đang vận chuyển", out_for_delivery: "Đang giao", failed_attempt: "Giao thất bại", delivered: "Đã giao", returned: "Hoàn trả", unknown: "Không rõ" },
    tiles: ["Đang chờ", "Trên đường", "Đang giao", "Đã giao"],
    title: "Bưu kiện",
    first_scan: "Đang chờ lần quét đầu tiên",
    history: "Lịch sử vận chuyển",
    not_found: "Không tìm thấy cảm biến Kurir. Đặt <code>entity</code> trong cấu hình thẻ.",
    empty: "Chưa có bưu kiện. Dùng hành động kurir.add_parcel để thêm.",
    flash_blocked: "Flash Express đang chặn truy vấn tự động; bưu kiện Flash giữ trạng thái gần nhất",
    fallback: " (đang dùng eTrackings dự phòng)",
    stalled: "Không có lần quét mới trong {d} ngày",
    ev: {
      "Delivery details updated": "Đã cập nhật thông tin giao hàng",
      "Arrived at origin port": "Đã đến cảng xuất phát",
      "Export customs clearance started": "Bắt đầu thông quan xuất khẩu",
      "Import customs clearance started": "Bắt đầu thông quan nhập khẩu",
      "Arrived in transit country": "Đã đến nước quá cảnh",
      "Departed transit country": "Đã rời nước quá cảnh",
      "Arrived at hub": "Đã đến kho phân loại",
      "Arrived at local hub": "Đã đến bưu cục giao hàng",
      "Arrived at origin warehouse": "Đã đến kho gửi",
      "Arrived in destination country": "Đã đến nước nhận",
      "Back in transit": "Tiếp tục vận chuyển",
      "Cleared export customs": "Đã thông quan xuất khẩu",
      "Cleared import customs": "Đã thông quan nhập khẩu",
      "Delivered": "Đã giao",
      "Delivery attempt failed": "Giao hàng thất bại",
      "Pickup attempt failed": "Lấy hàng thất bại",
      "Delivery problem reported": "Báo sự cố giao hàng",
      "Departed hub": "Đã rời kho phân loại",
      "Departed origin port": "Đã rời cảng đi",
      "Departed origin warehouse": "Đã rời kho gửi",
      "Driver assigned": "Đã phân công tài xế",
      "Handed to air forwarder": "Đã giao cho hãng hàng không",
      "Handed to courier by seller": "Người bán đã giao cho đơn vị vận chuyển",
      "Handed to domestic courier": "Đã giao cho đơn vị vận chuyển nội địa",
      "Held at hub": "Tạm giữ tại kho",
      "In transit": "Đang vận chuyển",
      "Label created, waiting for pickup": "Đã tạo vận đơn, chờ lấy hàng",
      "Out for delivery": "Đang giao hàng",
      "Picked up by courier": "Đã lấy hàng",
      "Returned to sender": "Đã hoàn trả người gửi",
    },
  },
  id: {
    steps: ["Dipesan", "Dikemas", "Dikirim", "Diterima"],
    state: { pending: "Menunggu", packed: "Dikemas", in_transit: "Dalam perjalanan", out_for_delivery: "Sedang diantar", failed_attempt: "Gagal antar", delivered: "Terkirim", returned: "Dikembalikan", unknown: "Tidak diketahui" },
    tiles: ["Menunggu", "Di jalan", "Sedang diantar", "Terkirim"],
    title: "Paket",
    first_scan: "Menunggu pemindaian pertama",
    history: "Riwayat pengiriman",
    not_found: "Sensor Kurir tidak ditemukan. Atur <code>entity</code> di konfigurasi kartu.",
    empty: "Belum ada paket. Gunakan aksi kurir.add_parcel untuk menambah.",
    flash_blocked: "Flash Express sedang memblokir permintaan otomatis; paket Flash tetap pada status terakhir",
    fallback: " (cadangan eTrackings aktif)",
    stalled: "Tidak ada pemindaian baru selama {d} hari",
    ev: {
      "Delivery details updated": "Detail pengiriman diperbarui",
      "Arrived at origin port": "Tiba di pelabuhan asal",
      "Export customs clearance started": "Proses bea cukai ekspor dimulai",
      "Import customs clearance started": "Proses bea cukai impor dimulai",
      "Arrived in transit country": "Tiba di negara transit",
      "Departed transit country": "Berangkat dari negara transit",
      "Arrived at hub": "Tiba di hub",
      "Arrived at local hub": "Tiba di hub tujuan",
      "Arrived at origin warehouse": "Tiba di gudang asal",
      "Arrived in destination country": "Tiba di negara tujuan",
      "Back in transit": "Kembali dalam perjalanan",
      "Cleared export customs": "Lolos bea cukai ekspor",
      "Cleared import customs": "Lolos bea cukai impor",
      "Delivered": "Terkirim",
      "Delivery attempt failed": "Pengantaran gagal",
      "Pickup attempt failed": "Penjemputan gagal",
      "Delivery problem reported": "Masalah pengiriman dilaporkan",
      "Departed hub": "Berangkat dari hub",
      "Departed origin port": "Berangkat dari pelabuhan asal",
      "Departed origin warehouse": "Berangkat dari gudang asal",
      "Driver assigned": "Kurir ditugaskan",
      "Handed to air forwarder": "Diserahkan ke kargo udara",
      "Handed to courier by seller": "Diserahkan penjual ke kurir",
      "Handed to domestic courier": "Diserahkan ke kurir domestik",
      "Held at hub": "Ditahan di hub",
      "In transit": "Dalam perjalanan",
      "Label created, waiting for pickup": "Label dibuat, menunggu penjemputan",
      "Out for delivery": "Sedang diantar",
      "Picked up by courier": "Dijemput kurir",
      "Returned to sender": "Dikembalikan ke pengirim",
    },
  },
  ms: {
    steps: ["Dipesan", "Dibungkus", "Dihantar", "Diterima"],
    state: { pending: "Belum selesai", packed: "Dibungkus", in_transit: "Dalam transit", out_for_delivery: "Sedang dihantar", failed_attempt: "Gagal hantar", delivered: "Dihantar", returned: "Dikembalikan", unknown: "Tidak diketahui" },
    tiles: ["Menunggu", "Dalam perjalanan", "Sedang dihantar", "Dihantar"],
    title: "Bungkusan",
    first_scan: "Menunggu imbasan pertama",
    history: "Sejarah penjejakan",
    not_found: "Sensor Kurir tidak ditemui. Tetapkan <code>entity</code> dalam konfigurasi kad.",
    empty: "Tiada bungkusan. Gunakan tindakan kurir.add_parcel untuk menambah.",
    flash_blocked: "Flash Express sedang menyekat permintaan automatik; bungkusan Flash kekal pada status terakhir",
    fallback: " (sandaran eTrackings aktif)",
    stalled: "Tiada imbasan baharu selama {d} hari",
    ev: {
      "Delivery details updated": "Butiran penghantaran dikemas kini",
      "Arrived at origin port": "Tiba di pelabuhan asal",
      "Export customs clearance started": "Pelepasan kastam eksport bermula",
      "Import customs clearance started": "Pelepasan kastam import bermula",
      "Arrived in transit country": "Tiba di negara transit",
      "Departed transit country": "Berlepas dari negara transit",
      "Arrived at hub": "Tiba di hab",
      "Arrived at local hub": "Tiba di hab tempatan",
      "Arrived at origin warehouse": "Tiba di gudang asal",
      "Arrived in destination country": "Tiba di negara destinasi",
      "Back in transit": "Kembali dalam transit",
      "Cleared export customs": "Lepas kastam eksport",
      "Cleared import customs": "Lepas kastam import",
      "Delivered": "Dihantar",
      "Delivery attempt failed": "Penghantaran gagal",
      "Pickup attempt failed": "Kutipan gagal",
      "Delivery problem reported": "Masalah penghantaran dilaporkan",
      "Departed hub": "Berlepas dari hab",
      "Departed origin port": "Berlepas dari pelabuhan asal",
      "Departed origin warehouse": "Berlepas dari gudang asal",
      "Driver assigned": "Pemandu ditugaskan",
      "Handed to air forwarder": "Diserahkan kepada kargo udara",
      "Handed to courier by seller": "Diserahkan penjual kepada kurier",
      "Handed to domestic courier": "Diserahkan kepada kurier domestik",
      "Held at hub": "Ditahan di hab",
      "In transit": "Dalam transit",
      "Label created, waiting for pickup": "Label dicipta, menunggu pengambilan",
      "Out for delivery": "Sedang dihantar",
      "Picked up by courier": "Diambil oleh kurier",
      "Returned to sender": "Dikembalikan kepada pengirim",
    },
  },
  zh: {
    steps: ["已下单", "已打包", "已发货", "已签收"],
    state: { pending: "待处理", packed: "已打包", in_transit: "运输中", out_for_delivery: "派送中", failed_attempt: "派送失败", delivered: "已签收", returned: "已退回", unknown: "未知" },
    tiles: ["等待中", "运输中", "派送中", "已签收"],
    title: "包裹",
    first_scan: "等待首次扫描",
    history: "物流记录",
    not_found: "未找到 Kurir 传感器。请在卡片配置中设置 <code>entity</code>。",
    empty: "暂无包裹。使用 kurir.add_parcel 动作添加。",
    flash_blocked: "Flash Express 目前拦截自动查询；Flash 包裹保持最后状态",
    fallback: "（eTrackings 备用已启用）",
    stalled: "已 {d} 天没有新的扫描",
    ev: {
      "Delivery details updated": "配送信息已更新",
      "Arrived at origin port": "已到达始发港",
      "Export customs clearance started": "出口清关开始",
      "Import customs clearance started": "进口清关开始",
      "Arrived in transit country": "已到达中转国家",
      "Departed transit country": "已离开中转国家",
      "Arrived at hub": "到达转运中心",
      "Arrived at local hub": "到达派送网点",
      "Arrived at origin warehouse": "到达始发仓",
      "Arrived in destination country": "到达目的国",
      "Back in transit": "恢复运输",
      "Cleared export customs": "出口清关完成",
      "Cleared import customs": "进口清关完成",
      "Delivered": "已签收",
      "Delivery attempt failed": "派送失败",
      "Pickup attempt failed": "揽收失败",
      "Delivery problem reported": "派送异常",
      "Departed hub": "离开转运中心",
      "Departed origin port": "离开始发港",
      "Departed origin warehouse": "离开始发仓",
      "Driver assigned": "已分配派送员",
      "Handed to air forwarder": "交航空货运",
      "Handed to courier by seller": "卖家已交快递",
      "Handed to domestic courier": "交本地快递",
      "Held at hub": "滞留转运中心",
      "In transit": "运输中",
      "Label created, waiting for pickup": "已创建运单，等待揽收",
      "Out for delivery": "派送中",
      "Picked up by courier": "快递已揽收",
      "Returned to sender": "已退回寄件人",
    },
  },
};

// Texts of the orders view (view: orders), same language keys as KURIR_I18N.
const KURIR_ORDER_I18N = {
  en: { title: "Orders", steps: ["Processing", "Packed", "Shipped", "Delivered"], tiles: ["Processing", "On the way", "Out for delivery", "Delivered"],
        state: { ordered: "Ordered", packed: "Packed", shipped: "Shipped", in_transit: "In transit", out_for_delivery: "Out for delivery", failed_attempt: "Attempt failed", delivered: "Delivered", cancelled: "Cancelled", returned: "Returned" },
        empty: "No open orders.", order: "Order", since: "since", parcels: "Parcels", open: "open", more: "more", stuck: "stuck", attention: "Needs attention", calm: "Nothing urgent – everything is on its way", today: "Delivered today", pipe: ["Ordered", "On the way", "Delivery", "Delivered"] },
  de: { title: "Bestellungen", steps: ["In Bearbeitung", "Verpackt", "Versendet", "Zugestellt"], tiles: ["In Bearbeitung", "Unterwegs", "In Zustellung", "Zugestellt"],
        state: { ordered: "Bestellt", packed: "Verpackt", shipped: "Versendet", in_transit: "Unterwegs", out_for_delivery: "In Zustellung", failed_attempt: "Zustellung fehlgeschl.", delivered: "Zugestellt", cancelled: "Storniert", returned: "Zurück" },
        empty: "Keine offenen Bestellungen.", order: "Bestellung", since: "seit", parcels: "Pakete", open: "offen", more: "weitere", stuck: "hängen", attention: "Wichtig", calm: "Nichts Dringendes – alles unterwegs", today: "Heute zugestellt", pipe: ["Bestellt", "Unterwegs", "Zustellung", "Zugestellt"] },
  th: { title: "คำสั่งซื้อ", steps: ["กำลังดำเนินการ", "แพ็กแล้ว", "จัดส่งแล้ว", "ได้รับแล้ว"], tiles: ["กำลังดำเนินการ", "ระหว่างทาง", "กำลังนำส่ง", "ได้รับแล้ว"],
        state: { ordered: "สั่งซื้อแล้ว", packed: "แพ็กแล้ว", shipped: "จัดส่งแล้ว", in_transit: "ระหว่างขนส่ง", out_for_delivery: "กำลังนำส่ง", failed_attempt: "นำส่งไม่สำเร็จ", delivered: "จัดส่งสำเร็จ", cancelled: "ยกเลิกแล้ว", returned: "ตีกลับ" },
        empty: "ไม่มีคำสั่งซื้อที่ค้างอยู่", order: "คำสั่งซื้อ", since: "ตั้งแต่", parcels: "พัสดุ", open: "ค้างอยู่", more: "เพิ่มเติม", stuck: "ค้าง", attention: "ต้องดู", calm: "ไม่มีเรื่องด่วน – ทุกอย่างกำลังมา", today: "ส่งถึงวันนี้", pipe: ["สั่งแล้ว", "ระหว่างทาง", "กำลังนำส่ง", "ส่งถึงแล้ว"] },
  vi: { title: "Đơn hàng", steps: ["Đang xử lý", "Đóng gói", "Đã gửi", "Đã giao"], tiles: ["Đang xử lý", "Trên đường", "Đang giao", "Đã giao"],
        state: { ordered: "Đã đặt", packed: "Đã đóng gói", shipped: "Đã gửi", in_transit: "Đang vận chuyển", out_for_delivery: "Đang giao", failed_attempt: "Giao thất bại", delivered: "Đã giao", cancelled: "Đã hủy", returned: "Hoàn trả" },
        empty: "Không có đơn hàng đang mở.", order: "Đơn", since: "từ", parcels: "Bưu kiện", open: "đang mở", more: "khác", stuck: "bị kẹt", attention: "Cần chú ý", calm: "Không có gì gấp – mọi thứ đang trên đường", today: "Đã giao hôm nay", pipe: ["Đã đặt", "Trên đường", "Đang giao", "Đã giao"] },
  id: { title: "Pesanan", steps: ["Diproses", "Dikemas", "Dikirim", "Diterima"], tiles: ["Diproses", "Di jalan", "Sedang diantar", "Terkirim"],
        state: { ordered: "Dipesan", packed: "Dikemas", shipped: "Dikirim", in_transit: "Dalam perjalanan", out_for_delivery: "Sedang diantar", failed_attempt: "Gagal antar", delivered: "Terkirim", cancelled: "Dibatalkan", returned: "Dikembalikan" },
        empty: "Tidak ada pesanan terbuka.", order: "Pesanan", since: "sejak", parcels: "Paket", open: "terbuka", more: "lainnya", stuck: "tertahan", attention: "Perlu perhatian", calm: "Tidak ada yang mendesak – semua dalam perjalanan", today: "Terkirim hari ini", pipe: ["Dipesan", "Di jalan", "Pengantaran", "Terkirim"] },
  ms: { title: "Pesanan", steps: ["Diproses", "Dibungkus", "Dihantar", "Diterima"], tiles: ["Diproses", "Dalam perjalanan", "Sedang dihantar", "Diterima"],
        state: { ordered: "Dipesan", packed: "Dibungkus", shipped: "Dihantar", in_transit: "Dalam transit", out_for_delivery: "Sedang dihantar", failed_attempt: "Gagal hantar", delivered: "Diterima", cancelled: "Dibatalkan", returned: "Dikembalikan" },
        empty: "Tiada pesanan terbuka.", order: "Pesanan", since: "sejak", parcels: "Bungkusan", open: "terbuka", more: "lagi", stuck: "tersekat", attention: "Perlu perhatian", calm: "Tiada yang mendesak – semua dalam perjalanan", today: "Dihantar hari ini", pipe: ["Dipesan", "Dalam perjalanan", "Penghantaran", "Diterima"] },
  zh: { title: "订单", steps: ["处理中", "已打包", "已发货", "已签收"], tiles: ["处理中", "运输中", "派送中", "已签收"],
        state: { ordered: "已下单", packed: "已打包", shipped: "已发货", in_transit: "运输中", out_for_delivery: "派送中", failed_attempt: "派送失败", delivered: "已签收", cancelled: "已取消", returned: "已退回" },
        empty: "没有未完成的订单。", order: "订单", since: "自", parcels: "包裹", open: "未完成", more: "更多", stuck: "停滞", attention: "需要关注", calm: "没有紧急事项 – 一切都在路上", today: "今天已签收", pipe: ["已下单", "运输中", "派送", "已签收"] },
};

// Order state -> look of the parcel view (same palette and icons) and step of the 4-step bar.
const KURIR_ORDER_LOOK = {
  ordered: ["pending", 1], packed: ["packed", 2], shipped: ["in_transit", 3], in_transit: ["in_transit", 3],
  out_for_delivery: ["out_for_delivery", 3], failed_attempt: ["failed_attempt", 3], delivered: ["delivered", 4],
  cancelled: ["cancelled", 1], returned: ["returned", 1],
};

const kurirLang = (hass) => {
  const raw = ((hass && hass.locale && hass.locale.language) || (hass && hass.language) || "en").toLowerCase();
  if (KURIR_I18N[raw]) return raw;
  const base = raw.split(/[-_]/)[0];
  return KURIR_I18N[base] ? base : "en";
};

// c = colour, i = Material icon (used with icons: false), f = file of the Kurir icon set
const KURIR_LOOK = {
  pending: { c: "#CBD5E1", i: "mdi:cart-outline", f: "04_status_processing", t: "Pending" },
  packed: { c: "#A78BFA", i: "mdi:package-variant-closed", f: "05_status_packed", t: "Packed" },
  in_transit: { c: "#22D3EE", i: "mdi:truck-delivery", f: "06_status_shipped", t: "In transit" },
  out_for_delivery: { c: "#FACC15", i: "mdi:truck-fast", f: "08_status_out_for_delivery", t: "Out for delivery" },
  failed_attempt: { c: "#F87171", i: "mdi:alert-circle-outline", f: "10_status_delayed", t: "Attempt failed" },
  delivered: { c: "#4ADE80", i: "mdi:package-variant-closed-check", f: "09_status_delivered", t: "Delivered" },
  returned: { c: "#FB923C", i: "mdi:keyboard-return", f: "11_status_returned", t: "Returned" },
  unknown: { c: "#CBD5E1", i: "mdi:package-variant", f: "02_all_parcels", t: "Unknown" },
  cancelled: { c: "#94A3B8", i: "mdi:cancel", f: "17_status_cancelled", t: "Cancelled" },
};

// Scans at a sorting centre get the hub icon instead of the truck.
const KURIR_HUB = /hub|sorting|warehouse|distribution|centre|center|\bDC\b|depot|customs|port/i;

// Shop badges; only these keys are ever put into an image path.
const KURIR_SHOPS = {
  lazada: { f: "12_shop_lazada", n: "Lazada", c: "#22D3EE" },
  shopee: { f: "13_shop_shopee", n: "Shopee", c: "#FB923C" },
  aliexpress: { f: "14_shop_aliexpress", n: "AliExpress", c: "#F87171" },
  amazon: { f: "15_shop_amazon", n: "Amazon", c: "#FACC15" },
};

const KURIR_ICON_BASE = "/kurir/icons/";

const KURIR_CSS = `
        ha-card { padding: 14px 16px; }
        .head { display:flex; align-items:center; gap:10px; margin-bottom:12px; }
        .head ha-icon { --mdc-icon-size: 26px; color: var(--primary-color); }
        .head img.hi { width: 34px; height: 34px; margin: -4px 0; }
        .title { font-size: 17px; font-weight: 700; color: var(--primary-text-color); }
        .tiles { display:grid; grid-template-columns: repeat(4, minmax(0,1fr)); gap:8px; }
        .tile { display:flex; flex-direction:column; align-items:center; gap:2px; padding:10px 2px 8px; border-radius:14px; border:1px solid; min-width:0; }
        .tile ha-icon { --mdc-icon-size: 20px; }
        .tile img.ti { width: 30px; height: 30px; margin-bottom: -2px; }
        .num { font-size: 22px; font-weight: 900; line-height: 1.1; }
        .lbl { font-size: 9px; font-weight: 700; text-align:center; line-height:1.15; text-transform: uppercase; }
        .item { display:flex; align-items:flex-start; gap:10px; padding:10px 0; border-bottom:1px solid var(--divider-color, rgba(127,127,127,.2)); }
        .item:last-child { border-bottom: none; }
        .dot { flex:0 0 34px; width:34px; height:34px; border-radius:50%; display:flex; align-items:center; justify-content:center; border:1px solid transparent; box-sizing:border-box; }
        .dot ha-icon { --mdc-icon-size: 17px; }
        .dot img.di { width: 28px; height: 28px; }
        .side { flex:0 0 auto; display:flex; flex-direction:column; align-items:flex-end; gap:5px; }
        .shop { display:inline-flex; align-items:center; gap:3px; font-size:9px; font-weight:800; text-transform:uppercase; letter-spacing:.02em; border:1px solid; border-radius:8px; padding:1px 6px 1px 3px; line-height:14px; white-space:nowrap; }
        .shop img { width:14px; height:14px; }
        .stall { font-size:11px; font-weight:700; color:#F87171; margin-top:3px; }
        .body { flex:1 1 auto; min-width:0; }
        .name { font-size:13px; font-weight:700; color: var(--primary-text-color); line-height:1.3; overflow-wrap:anywhere; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }
        .meta { font-size:10px; color: var(--secondary-text-color); margin-top:2px; overflow-wrap:anywhere; }
        .mono { font-family: monospace; }
        .ev { font-size:12px; font-weight:700; margin-top:5px; line-height:1.3; overflow-wrap:anywhere; }
        .ev ha-icon { --mdc-icon-size: 12px; vertical-align:-1px; margin-right:3px; }
        .muted { color: var(--secondary-text-color); font-weight: 400; }
        .bar { display:flex; gap:4px; margin-top:7px; }
        .seg { flex:1 1 0; height:5px; border-radius:3px; }
        .labels { display:flex; gap:4px; margin-top:3px; container-type:inline-size; }
        .labels span { flex:1 1 0; min-width:0; font-size:clamp(7px,3.9cqw,9px); font-weight:700; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
        .chip { flex:0 0 auto; font-size:9px; font-weight:700; border:1px solid; border-radius:8px; padding:2px 7px; white-space:nowrap; text-transform:uppercase; }
        .histtoggle { font-size:10px; color: var(--secondary-text-color); margin-top:6px; cursor:pointer; user-select:none; }
        .hist { margin-top:3px; padding-left:6px; border-left:2px solid var(--divider-color, rgba(127,127,127,.25)); }
        .hrow { display:flex; gap:8px; font-size:10px; line-height:1.35; padding:2px 0; color: var(--secondary-text-color); }
        .hrow.first { color: var(--primary-text-color); }
        .ht { flex:0 0 74px; white-space:nowrap; }
        .warn { font-size:11px; color:#f9a825; margin-top:10px; }
        .empty { font-size:12px; color: var(--secondary-text-color); padding: 14px 0 2px; }
        .list { margin-top: 8px; }
        .item.closed { opacity:.55; }
        .item.closed .name { text-decoration: line-through; text-decoration-color: var(--secondary-text-color); }
        .more { font-size:10px; color: var(--secondary-text-color); margin-top:2px; }
        .ptitle { font-size:10px; font-weight:700; color: var(--secondary-text-color); margin-top:4px; font-family: monospace; }
`;

const kurirEsc = (s) =>
  String(s === undefined || s === null ? "" : s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

class KurirCard extends HTMLElement {
  setConfig(config) {
    this._config = {
      show_delivered: true,
      show_history: true,
      max_items: 20,
      icons: true,
      stall_days: 4,
      view: "parcels",
      hide_when_empty: false,
      shops: ["lazada", "shopee", "aliexpress"],
      ...config,
    };
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    this._open = this._open || new Set();
  }

  _isOrders() {
    return this._config.view === "orders";
  }

  static getStubConfig(hass) {
    const ent = Object.keys(hass.states).find((e) => e.startsWith("sensor.") && Array.isArray(hass.states[e].attributes.parcels) && hass.states[e].attributes.counts);
    return { entity: ent || "sensor.kurir_parcels_on_the_way" };
  }

  getCardSize() {
    return 4;
  }

  _entity() {
    if (this._config.entity) return this._config.entity;
    if (this._isOrders()) return Object.keys(this._hass.states).find((e) => e.startsWith("sensor.") && Array.isArray(this._hass.states[e].attributes.orders));
    return Object.keys(this._hass.states).find((e) => e.startsWith("sensor.") && Array.isArray(this._hass.states[e].attributes.parcels) && this._hass.states[e].attributes.counts);
  }

  set hass(hass) {
    this._hass = hass;
    const ent = this._entity();
    const st = ent ? hass.states[ent] : undefined;
    const key = kurirLang(hass) + (st ? st.last_updated + JSON.stringify(st.attributes.parcels || st.attributes.orders || []).length : "none");
    if (key === this._lastKey) return;
    this._lastKey = key;
    if (this._isOrders()) this._renderOrders(st);
    else this._render(st);
  }

  get _t() {
    return KURIR_I18N[kurirLang(this._hass)];
  }

  // Kurir icon (or the Material icon when icons: false). file and mdi are constants, never user data.
  _ico(file, mdi, color, cls) {
    if (this._config.icons === false) return `<ha-icon class="${cls}" icon="${mdi}" style="color:${color}"></ha-icon>`;
    return `<img class="${cls}" src="${KURIR_ICON_BASE}${file}.svg?v=${KURIR_CARD_VERSION}" alt="" loading="lazy">`;
  }

  _ev(name) {
    const t = this._t;
    return (t.ev && t.ev[name]) || name;
  }

  _time(iso) {
    if (!iso) return "";
    const d = new Date(iso);
    if (isNaN(d)) return kurirEsc(iso);
    const loc = (this._hass && this._hass.locale) || {};
    // 24-hour clock unless the user chose 12 hours in the HA profile (an English UI alone does not switch to AM/PM).
    const h12 = loc.time_format === "12";
    return d.toLocaleString(loc.language || undefined, { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: h12 ? "h12" : "h23" });
  }

  _bar(step, L, steps) {
    const warn = L.c === KURIR_LOOK.failed_attempt.c || L.c === KURIR_LOOK.out_for_delivery.c;
    const seg = [1, 2, 3, 4]
      .map((i) => {
        const bg = i > step ? "var(--divider-color, rgba(127,127,127,.25))" : i < step && warn ? KURIR_LOOK.in_transit.c : L.c;
        const glow = i === step && L.c === KURIR_LOOK.failed_attempt.c ? `box-shadow:0 0 6px ${L.c};` : "";
        return `<div class="seg" style="background:${bg};${glow}"></div>`;
      })
      .join("");
    const lab = (steps || this._t.steps).map((s, i) => {
      const col = i + 1 === step ? L.c : i + 1 < step ? "var(--secondary-text-color)" : "var(--disabled-text-color, #888)";
      return `<span style="color:${col};text-align:${i === 0 ? "left" : i === 3 ? "right" : "center"}">${s}</span>`;
    }).join("");
    return `<div class="bar">${seg}</div><div class="labels">${lab}</div>`;
  }

  _renderOrders(st) {
    const root = this.shadowRoot;
    if (!root) return;
    const cfg = this._config;
    const lang = kurirLang(this._hass);
    const O = KURIR_ORDER_I18N[lang] || KURIR_ORDER_I18N.en;
    const T = this._t;
    const title = cfg.title !== undefined && cfg.title !== null ? cfg.title : O.title;
    if (!st) {
      this.style.display = "";
      root.innerHTML = `<ha-card header="${kurirEsc(title)}"><div class="empty" style="padding:16px">${T.not_found.replace("Kurir", "Kurir orders")}</div></ha-card>`;
      return;
    }
    const shops = Array.isArray(cfg.shops) && cfg.shops.length ? cfg.shops : ["lazada", "shopee", "aliexpress"];
    const final = (o) => o.state === "delivered" || o.state === "cancelled" || o.state === "returned";
    let orders = (st.attributes.orders || []).filter((o) => shops.includes(o.shop));
    const openCount = orders.filter((o) => !final(o)).length;
    if (cfg.hide_when_empty && openCount === 0) {
      this.style.display = "none";
      root.innerHTML = "";
      return;
    }
    this.style.display = "";
    if (!cfg.show_delivered) orders = orders.filter((o) => !final(o));
    const total = orders.length;
    orders = orders.slice(0, cfg.max_items);

    const count = (states) => (st.attributes.orders || []).filter((o) => shops.includes(o.shop) && states.includes(o.state)).length;
    const tiles = [
      [KURIR_LOOK.packed, count(["ordered", "packed"]), O.tiles[0]],
      [KURIR_LOOK.in_transit, count(["shipped", "in_transit"]), O.tiles[1]],
      [KURIR_LOOK.out_for_delivery, count(["out_for_delivery"]), O.tiles[2]],
      ...(count(["failed_attempt"]) ? [[KURIR_LOOK.failed_attempt, count(["failed_attempt"]), O.state.failed_attempt]] : []),
      [KURIR_LOOK.delivered, count(["delivered"]), O.tiles[3]],
    ]
      .map(([look, n, label]) => {
        const c = look.c;
        return `<div class="tile" style="background:${c}1f;border-color:${c}66;${n === 0 ? "opacity:.45;" : ""}">${this._ico(look.f, look.i, c, "ti")}<span class="num" style="color:${c}">${n}</span><span class="lbl" style="color:${c}">${label}</span></div>`;
      })
      .join("");

    if (cfg.cockpit) {
      this._renderCockpit(root, cfg, O, title, st);
      return;
    }
    if (cfg.compact) {
      this._renderCompact(root, cfg, O, T, title, orders, total, st);
      return;
    }

    // A subview with the full list gets a big back button in the card itself.
    const back = this._path(cfg.back_path);
    const items = orders
      .map((o) => {
        const [lookKey, step] = KURIR_ORDER_LOOK[o.state] || ["unknown", 1];
        const L = KURIR_LOOK[lookKey] || KURIR_LOOK.unknown;
        const key = `${o.shop}:${o.order_number}`;
        const open = this._open.has(key);
        const shop = KURIR_SHOPS[o.shop];
        const names = Array.isArray(o.items) ? o.items : [];
        const name = names.length ? names[0] : `${O.order} ${o.order_number}`;
        const parcels = Array.isArray(o.parcels) ? o.parcels : [];
        const latest = parcels.map((p) => p).filter((p) => p.event).sort((a, b) => String(b.time).localeCompare(String(a.time)))[0];
        const hub = o.state === "in_transit" && latest && KURIR_HUB.test(latest.event || "");
        const dotFile = o.stuck ? "10_status_delayed" : hub ? "07_status_hub_transit" : L.f;
        const dotColor = o.stuck ? KURIR_LOOK.failed_attempt.c : L.c;
        const dotMdi = o.stuck ? KURIR_LOOK.failed_attempt.i : L.i;
        const evLine = latest
          ? `<div class="ev" style="color:${L.c}">${kurirEsc(this._ev(latest.event))}<span class="muted"> · ${this._time(latest.time)}</span></div>`
          : `<div class="ev muted">${kurirEsc(O.state[o.state] || o.state)} ${kurirEsc(O.since)} ${this._time(o.state_since)}</div>`;
        const days = o.state_since ? Math.floor((Date.now() - new Date(o.state_since).getTime()) / 86400000) : NaN;
        const stuckLine = o.stuck
          ? `<div class="stall">${kurirEsc((T.stalled || KURIR_I18N.en.stalled).replace("{d}", String(Number.isFinite(days) ? days : "")))}</div>`
          : "";
        const withEvents = parcels.filter((p) => Array.isArray(p.events) && p.events.length);
        const histCount = withEvents.reduce((n, p) => n + p.events.length, 0);
        const hist =
          cfg.show_history && histCount > 1
            ? `<div class="histtoggle" data-key="${kurirEsc(key)}">${open ? "▾" : "▸"} ${kurirEsc(T.history)} (${histCount})</div>` +
              (open
                ? withEvents
                    .map(
                      (p) =>
                        (withEvents.length > 1 ? `<div class="ptitle">${kurirEsc(p.tracking_number)}</div>` : "") +
                        `<div class="hist">${p.events
                          .map(
                            (e, i) =>
                              `<div class="hrow${i ? "" : " first"}"><span class="ht">${this._time(e.time)}</span><span>${kurirEsc(this._ev(e.event))}${e.location ? " · " + kurirEsc(e.location) : ""}</span></div>`
                          )
                          .join("")}</div>`
                    )
                    .join("")
                : "")
            : "";
        const tns = parcels.map((p) => p.tracking_number).filter(Boolean);
        const meta = `${shop ? shop.n + " · " : ""}<span class="mono">${kurirEsc(o.order_number)}</span>${tns.length ? ` · <span class="mono">${kurirEsc(tns.join(", "))}</span>` : ""}`;
        const closed = o.state === "cancelled" || o.state === "returned";
        return `
        <div class="item${closed ? " closed" : ""}">
          <div class="dot" style="background:${dotColor}1a;border-color:${dotColor}55">${this._ico(dotFile, dotMdi, dotColor, "di")}</div>
          <div class="body">
            <div class="name">${kurirEsc(name)}</div>
            ${names.length > 1 ? `<div class="more">+${names.length - 1}: ${kurirEsc(names.slice(1).join(" · "))}</div>` : ""}
            <div class="meta">${meta}</div>
            ${closed ? "" : evLine}
            ${stuckLine}
            ${closed ? "" : this._bar(step, L, O.steps)}
            ${closed ? "" : hist}
          </div>
          <div class="side">
            <div class="chip" style="color:${L.c};background:${L.c}22;border-color:${L.c}66">${kurirEsc(O.state[o.state] || o.state)}</div>
            ${shop ? `<div class="shop" style="color:${shop.c};border-color:${shop.c}55;background:${shop.c}14">${cfg.icons === false ? "" : `<img src="${KURIR_ICON_BASE}${shop.f}.svg?v=${KURIR_CARD_VERSION}" alt="">`}${shop.n}</div>` : ""}
          </div>
        </div>`;
      })
      .join("");

    root.innerHTML = `
      <style>${KURIR_CSS}
        .kback { display:flex; align-items:center; justify-content:center; width:40px; height:40px; margin-right:4px; flex:none; border-radius:12px; cursor:pointer; color: var(--primary-color); background: color-mix(in srgb, var(--primary-color) 14%, transparent); border:1px solid color-mix(in srgb, var(--primary-color) 45%, transparent); }
        .kback ha-icon { --mdc-icon-size:24px; }
      </style>
      <ha-card>
        <div class="head">${back ? `<div class="kback" data-back="${kurirEsc(back)}" role="button" aria-label="back"><ha-icon icon="mdi:arrow-left"></ha-icon></div>` : ""}${this._ico("01_orders_box", "mdi:shopping-outline", "var(--primary-color)", "hi")}<div class="title">${kurirEsc(title)}</div></div>
        <div class="tiles"${count(["failed_attempt"]) ? ` style="grid-template-columns:repeat(5,minmax(0,1fr))"` : ""}>${tiles}</div>
        <div class="list">${items || `<div class="empty">${kurirEsc(O.empty)}</div>`}</div>
      </ha-card>`;

    const backEl = root.querySelector(".kback");
    if (backEl) backEl.addEventListener("click", () => this._back(back));
    root.querySelectorAll(".histtoggle").forEach((el) =>
      el.addEventListener("click", (ev) => {
        ev.stopPropagation();
        const k = el.getAttribute("data-key");
        if (this._open.has(k)) this._open.delete(k);
        else this._open.add(k);
        this._lastKey = undefined;
        this._renderOrders(st);
      })
    );
  }

  // Only plain dashboard paths from the card config are used for navigation.
  _path(p) {
    return typeof p === "string" && /^\/[A-Za-z0-9_\-\/]+$/.test(p) ? p : "";
  }

  _go(path) {
    if (!path) return;
    history.pushState(null, "", path);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  }

  // Open a shop view from a summary card and remember where to come back to.
  _openShop(path) {
    try {
      sessionStorage.setItem(KURIR_RETURN, JSON.stringify({ path: location.pathname, t: Date.now() }));
    } catch (e) {
      /* storage blocked: navigation still works, only the scroll position is not restored */
    }
    this._go(path);
  }

  // Back from a shop view: return to the page that opened it (browser history keeps its place).
  _back(path) {
    let ret = null;
    try {
      ret = JSON.parse(sessionStorage.getItem(KURIR_RETURN) || "null");
    } catch (e) {
      ret = null;
    }
    if (ret && ret.path === path && history.length > 1) history.back();
    else this._go(path);
  }

  // After coming back, put the summary card that opened the shop view in sight again.
  _restoreScroll() {
    let ret = null;
    try {
      ret = JSON.parse(sessionStorage.getItem(KURIR_RETURN) || "null");
    } catch (e) {
      return;
    }
    if (!ret || ret.path !== location.pathname) return;
    if (Date.now() - ret.t > 30 * 60 * 1000) {
      try { sessionStorage.removeItem(KURIR_RETURN); } catch (e) { /* ignore */ }
      return;
    }
    try { sessionStorage.removeItem(KURIR_RETURN); } catch (e) { /* ignore */ }
    const show = () => { if (this.isConnected) this.scrollIntoView({ block: "center" }); };
    [150, 500, 1200].forEach((ms) => setTimeout(show, ms));
  }

  // Cockpit: pipeline of all open orders, only the orders that need attention, shop chips.
  _renderCockpit(root, cfg, O, title, st) {
    const shops = Array.isArray(cfg.shops) && cfg.shops.length ? cfg.shops : ["lazada", "shopee", "aliexpress"];
    const paths = cfg.shop_paths || {};
    const all = (st.attributes.orders || []).filter((o) => shops.includes(o.shop));
    const open = all.filter((o) => !["delivered", "cancelled", "returned"].includes(o.state));
    const day = new Date(); day.setHours(0, 0, 0, 0);
    // Closed by hand (kurir.import_orders) does not mean it arrived today.
    const today = all.filter((o) => o.state === "delivered" && o.source !== "import" && o.closed_at && new Date(o.closed_at) >= day);
    const n = (states) => open.filter((o) => states.includes(o.state)).length;
    const pipe = [
      [n(["ordered", "packed"]), KURIR_LOOK.packed.c, O.pipe[0]],
      [n(["shipped", "in_transit"]), KURIR_LOOK.in_transit.c, O.pipe[1]],
      [n(["out_for_delivery"]), KURIR_LOOK.out_for_delivery.c, O.pipe[2]],
      [today.length, KURIR_LOOK.delivered.c, O.pipe[3]],
    ];
    // Pipeline: one segmented track (one segment per stage), number and label under each segment.
    const kinds = ["ordered", "transit", "delivery", "done"];
    const labels = [O.pipe[0], O.pipe[1], O.pipe[2], O.today];
    // A failed attempt is no delivery on its way: it gets a red stage of its own, only when there is one.
    const failed = n(["failed_attempt"]);
    if (failed) {
      pipe.splice(3, 0, [failed, KURIR_LOOK.failed_attempt.c, O.state.failed_attempt]);
      kinds.splice(3, 0, "failed");
      labels.splice(3, 0, O.state.failed_attempt);
    }
    const zero = (p) => (p[0] ? "" : " kp-seg--zero");
    const track = pipe.map((p, i) => `<div class="kp-seg kp-seg--${kinds[i]}${zero(p)}"></div>`).join("");
    const meta = pipe
      .map(
        (p, i) =>
          `<div class="kp-stage kp-stage--${kinds[i]}${p[0] ? "" : " kp-stage--zero"}"><div class="kp-count-row"><span class="kp-dot"></span><span class="kp-value">${p[0]}</span></div><span class="kp-label">${kurirEsc(labels[i])}</span></div>`
      )
      .join("");
    const bar = `<div class="kp-track">${track}</div><div class="kp-meta">${meta}</div>`;
    const rank = (o) => (o.state === "failed_attempt" ? 0 : o.state === "out_for_delivery" ? 1 : o.stuck ? 2 : 3);
    const focus = open
      .filter((o) => o.state === "failed_attempt" || o.state === "out_for_delivery" || o.stuck)
      .sort((a, b) => rank(a) - rank(b))
      .concat(today);
    const maxFocus = Number.isFinite(parseInt(cfg.max_items, 10)) ? Math.min(parseInt(cfg.max_items, 10), 3) : 3;
    const row = (o) => {
      const done = o.state === "delivered";
      const [lookKey] = KURIR_ORDER_LOOK[o.state] || ["unknown", 1];
      const L = KURIR_LOOK[lookKey] || KURIR_LOOK.unknown;
      const color = o.stuck && !done ? KURIR_LOOK.failed_attempt.c : L.c;
      const label = done ? O.today : o.stuck && o.state !== "failed_attempt" && o.state !== "out_for_delivery" ? O.stuck : O.state[o.state] || o.state;
      const names = Array.isArray(o.items) ? o.items : [];
      const shop = KURIR_SHOPS[o.shop];
      const path = this._path(paths[o.shop]);
      return `<div class="frow${path ? " link" : ""}" data-path="${kurirEsc(path)}" style="--fc:${color}">
        ${this._ico(o.stuck && !done ? "10_status_delayed" : L.f, L.i, color, "fdi")}
        <div class="fname">${kurirEsc(names[0] || `${O.order} ${o.order_number}`)}${names.length > 1 ? ` <span>+${names.length - 1}</span>` : ""}</div>
        <div class="fstate">${shop ? kurirEsc(shop.n) + " · " : ""}<b>${kurirEsc(label)}</b></div>
      </div>`;
    };
    const focusHtml = focus.length
      ? focus.slice(0, maxFocus).map(row).join("") + (focus.length > maxFocus ? `<div class="fmore">+${focus.length - maxFocus}</div>` : "")
      : `<div class="calm">${kurirEsc(O.calm)}</div>`;
    const chips = shops
      .map((sh) => {
        const k = KURIR_SHOPS[sh];
        if (!k) return "";
        const c = open.filter((o) => o.shop === sh).length;
        const path = this._path(paths[sh]);
        return `<div class="schip${path ? " link" : ""}${c ? "" : " zero"}" data-path="${kurirEsc(path)}" style="--sc:${k.c}">${cfg.icons === false ? "" : `<img src="${KURIR_ICON_BASE}${k.f}.svg?v=${KURIR_CARD_VERSION}" alt="">`}${kurirEsc(k.n)} <b>${c}</b></div>`;
      })
      .join("");
    root.innerHTML = `
      <style>${KURIR_CSS}
        .head.k { margin-bottom: 10px; }
        .kopen { margin-left:auto; font-size:13px; font-weight:800; color: var(--primary-text-color); white-space:nowrap; }
        .kopen span { font-weight:600; color: var(--secondary-text-color); font-size:11px; }
        .kp-pipeline { width:100%; padding: clamp(8px, 1.8cqw, 11px) clamp(8px, 1.8cqw, 12px) clamp(7px, 1.5cqw, 9px); background: rgba(255,255,255,0.03); border:1px solid rgba(255,255,255,0.08); border-radius:14px; font-family: inherit; box-sizing:border-box; container-type: inline-size; }
        .kp-track { display:grid; grid-template-columns: repeat(${pipe.length}, minmax(0, 1fr)); gap: clamp(4px, 0.9cqw, 7px); width:100%; padding: clamp(3px, 0.5cqw, 4px); background: rgba(0,0,0,0.45); border:1px solid rgba(255,255,255,0.07); border-radius:999px; margin-bottom: clamp(6px, 1.4cqw, 9px); box-sizing:border-box; }
        .kp-seg { height: clamp(12px, 2.4cqw, 18px); border-radius:999px; box-sizing:border-box; background: linear-gradient(180deg, rgba(255,255,255,0.24) 0%, rgba(255,255,255,0) 55%), var(--kp-c); box-shadow: 0 0 10px color-mix(in srgb, var(--kp-c) 38%, transparent); }
        .kp-seg--ordered, .kp-stage--ordered { --kp-c: var(--kc-ordered); }
        .kp-seg--transit, .kp-stage--transit { --kp-c: var(--kc-transit); }
        .kp-seg--delivery, .kp-stage--delivery { --kp-c: var(--kc-delivery); }
        .kp-seg--failed, .kp-stage--failed { --kp-c: ${KURIR_LOOK.failed_attempt.c}; }
        .kp-seg--done, .kp-stage--done { --kp-c: var(--kc-done); }
        .kp-seg--zero { background: rgba(255,255,255,0.055); border:1px dashed rgba(255,255,255,0.16); box-shadow:none; }
        .kp-meta { display:grid; grid-template-columns: repeat(${pipe.length}, minmax(0, 1fr)); gap: clamp(4px, 0.9cqw, 7px); width:100%; }
        .kp-stage { display:flex; flex-direction:column; align-items:center; text-align:center; min-width:0; }
        .kp-count-row { display:inline-flex; align-items:center; justify-content:center; gap:5px; margin-bottom:2px; }
        .kp-dot { display:inline-block; width: clamp(7px, 1.3cqw, 9px); height: clamp(7px, 1.3cqw, 9px); border-radius:50%; background: var(--kp-c); flex-shrink:0; box-sizing:border-box; }
        .kp-stage--zero .kp-dot { background: transparent; border:1.5px solid color-mix(in srgb, var(--kp-c) 45%, transparent); }
        .kp-value { font-size: clamp(16px, 3.2cqw, 22px); font-weight:700; line-height:1.1; letter-spacing:-0.02em; font-variant-numeric: tabular-nums; color: color-mix(in srgb, var(--kp-c) 24%, #ffffff); }
        .kp-stage--zero .kp-value { color: rgba(255,255,255,0.28); }
        .kp-label { font-size: clamp(9.5px, 1.8cqw, 12px); font-weight:500; line-height:1.2; color: rgba(255,255,255,0.72); white-space:normal; overflow-wrap:break-word; word-break:break-word; max-width:100%; }
        .kp-stage--zero .kp-label { color: rgba(255,255,255,0.30); }
        @container (max-width: 380px) { .kp-pipeline { padding: 8px 7px 7px; } .kp-label { font-size:9.5px; line-height:1.15; } }
        .ktitle { font-size:10px; font-weight:800; text-transform:uppercase; letter-spacing:.04em; color: var(--secondary-text-color); margin:12px 0 4px; }
        .frow { display:grid; grid-template-columns: 22px minmax(0,1fr) auto; align-items:center; gap:8px; padding:5px 8px; margin-top:4px; border-radius:10px; background: color-mix(in srgb, var(--fc) 10%, transparent); border:1px solid color-mix(in srgb, var(--fc) 35%, transparent); }
        .frow img.fdi { width:22px; height:22px; } .frow ha-icon { --mdc-icon-size:16px; color: var(--fc); }
        .fname { font-size:12px; font-weight:700; color: var(--primary-text-color); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
        .fname span { color: var(--secondary-text-color); font-weight:600; }
        .fstate { font-size:10px; color: var(--secondary-text-color); white-space:nowrap; } .fstate b { color: var(--fc); text-transform:uppercase; }
        .fmore { font-size:10px; font-weight:700; color: var(--secondary-text-color); text-align:right; margin-top:2px; }
        .calm { font-size:12px; color: var(--secondary-text-color); padding:4px 0; }
        .schips { display:flex; gap:6px; margin-top:12px; flex-wrap:wrap; }
        .schip { display:inline-flex; align-items:center; gap:4px; font-size:11px; font-weight:700; padding:3px 9px 3px 5px; border-radius:999px; color: var(--sc); border:1px solid color-mix(in srgb, var(--sc) 45%, transparent); background: color-mix(in srgb, var(--sc) 10%, transparent); }
        .schip img { width:16px; height:16px; } .schip b { color: var(--primary-text-color); }
        .schip.zero { opacity:.45; }
        .link { cursor:pointer; }
      </style>
      <ha-card>
        <div class="head k">${this._ico("01_orders_box", "mdi:shopping-outline", "var(--primary-color)", "hi")}<div class="title">${kurirEsc(title)}</div><div class="kopen">${open.length} <span>${kurirEsc(O.open)}</span></div></div>
        <div class="kp-pipeline" role="group" aria-label="${kurirEsc(title)}" style="--kc-ordered:${pipe[0][1]};--kc-transit:${pipe[1][1]};--kc-delivery:${pipe[2][1]};--kc-done:${KURIR_LOOK.delivered.c}">${bar}</div>
        <div class="ktitle">${kurirEsc(O.attention)}</div>
        ${focusHtml}
        <div class="schips">${chips}</div>
      </ha-card>`;
    root.querySelectorAll("[data-path]").forEach((el) => {
      const path = el.getAttribute("data-path");
      if (path) el.addEventListener("click", () => this._openShop(path));
    });
    this._restoreScroll();
  }

  // One line per order: for dashboards where the card shares a column with other cards.
  _renderCompact(root, cfg, O, T, title, orders, total, st) {
    const paths = cfg.shop_paths || {};
    const all = (st.attributes.orders || []).filter((o) => (cfg.shops || []).includes(o.shop));
    const open = all.filter((o) => !["delivered", "cancelled", "returned"].includes(o.state));
    const ofd = open.filter((o) => o.state === "out_for_delivery").length;
    const failed = open.filter((o) => o.state === "failed_attempt").length;
    const stuck = open.filter((o) => o.stuck).length;
    const sum = [`${open.length} ${O.open}`];
    if (ofd) sum.push(`<b style="color:${KURIR_LOOK.out_for_delivery.c}">${ofd} ${kurirEsc(O.state.out_for_delivery)}</b>`);
    if (failed) sum.push(`<b style="color:${KURIR_LOOK.failed_attempt.c}">${failed} ${kurirEsc(O.state.failed_attempt)}</b>`);
    if (stuck) sum.push(`<b style="color:${KURIR_LOOK.failed_attempt.c}">${stuck} ${kurirEsc(O.stuck)}</b>`);
    const rows = orders
      .map((o) => {
        const [lookKey] = KURIR_ORDER_LOOK[o.state] || ["unknown", 1];
        const L = KURIR_LOOK[lookKey] || KURIR_LOOK.unknown;
        const shop = KURIR_SHOPS[o.shop];
        const names = Array.isArray(o.items) ? o.items : [];
        const name = names.length ? names[0] : `${O.order} ${o.order_number}`;
        const parcels = Array.isArray(o.parcels) ? o.parcels : [];
        const latest = parcels.filter((p) => p.event).sort((a, b) => String(b.time).localeCompare(String(a.time)))[0];
        const color = o.stuck ? KURIR_LOOK.failed_attempt.c : L.c;
        const file = o.stuck ? "10_status_delayed" : L.f;
        const mdi = o.stuck ? KURIR_LOOK.failed_attempt.i : L.i;
        const sub = latest ? `${kurirEsc(this._ev(latest.event))} · ${this._time(latest.time)}` : `${kurirEsc(O.since)} ${this._time(o.state_since)}`;
        const path = this._path(paths[o.shop]);
        const closed = ["cancelled", "returned"].includes(o.state);
        return `<div class="crow${closed ? " closed" : ""}${path ? " link" : ""}" data-path="${kurirEsc(path)}">
          <div class="cdot" style="background:${color}1a;border-color:${color}55">${this._ico(file, mdi, color, "cdi")}</div>
          <div class="cbody"><div class="cname">${kurirEsc(name)}${names.length > 1 ? `<span class="cplus"> +${names.length - 1}</span>` : ""}</div>
          <div class="csub">${shop && cfg.icons !== false ? `<img src="${KURIR_ICON_BASE}${shop.f}.svg?v=${KURIR_CARD_VERSION}" alt="">` : ""}${shop ? kurirEsc(shop.n) + " · " : ""}${sub}</div></div>
          <div class="chip" style="color:${color};background:${color}22;border-color:${color}66">${kurirEsc(O.state[o.state] || o.state)}</div>
        </div>`;
      })
      .join("");
    const morePath = this._path(cfg.more_path);
    const more = total > orders.length ? `<div class="cmore${morePath ? " link" : ""}" data-path="${kurirEsc(morePath)}">+${total - orders.length} ${kurirEsc(O.more)}</div>` : "";
    root.innerHTML = `
      <style>${KURIR_CSS}
        .head.c { margin-bottom: 6px; }
        .csum { margin-left:auto; font-size:11px; color: var(--secondary-text-color); text-align:right; }
        .crow { display:grid; grid-template-columns: 28px minmax(0,1fr) auto; align-items:center; gap:10px; padding:7px 0; border-bottom:1px solid var(--divider-color, rgba(127,127,127,.2)); }
        .crow:last-child { border-bottom:none; }
        .crow.link, .cmore.link { cursor:pointer; }
        .crow.closed { opacity:.55; }
        .cdot { width:28px; height:28px; border-radius:50%; display:flex; align-items:center; justify-content:center; border:1px solid transparent; box-sizing:border-box; }
        .cdot img.cdi { width:24px; height:24px; }
        .cdot ha-icon { --mdc-icon-size: 15px; }
        .cbody { min-width:0; }
        .cname { font-size:13px; font-weight:700; color: var(--primary-text-color); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
        .cplus { font-weight:600; color: var(--secondary-text-color); }
        .csub { font-size:11px; color: var(--secondary-text-color); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; margin-top:1px; }
        .csub img { width:12px; height:12px; vertical-align:-2px; margin-right:3px; }
        .cmore { font-size:11px; font-weight:700; color: var(--secondary-text-color); text-align:center; padding-top:8px; }
      </style>
      <ha-card>
        <div class="head c">${this._ico("01_orders_box", "mdi:shopping-outline", "var(--primary-color)", "hi")}<div class="title">${kurirEsc(title)}</div><div class="csum">${sum.join(" · ")}</div></div>
        <div class="clist">${rows || `<div class="empty">${kurirEsc(O.empty)}</div>`}</div>
        ${more}
      </ha-card>`;
    root.querySelectorAll("[data-path]").forEach((el) => {
      const path = el.getAttribute("data-path");
      if (path) el.addEventListener("click", () => this._openShop(path));
    });
    this._restoreScroll();
  }

  _render(st) {
    const root = this.shadowRoot;
    if (!root) return;
    const cfg = this._config;
    const T = this._t;
    const title = cfg.title !== undefined && cfg.title !== null ? cfg.title : T.title;
    if (!st) {
      root.innerHTML = `<ha-card header="${kurirEsc(title)}"><div class="empty" style="padding:16px">${T.not_found}</div></ha-card>`;
      return;
    }
    let rows = (st.attributes.parcels || []).slice();
    if (!cfg.show_delivered) rows = rows.filter((r) => r.status !== "delivered");
    rows = rows.slice(0, cfg.max_items);
    // counts are forced to whole numbers (they go into the markup)
    const rawCounts = st.attributes.counts || {};
    const counts = {};
    for (const k of Object.keys(rawCounts)) { const n = parseInt(rawCounts[k], 10); counts[k] = Number.isFinite(n) && n > 0 ? n : 0; }
    const onWay = (counts.in_transit || 0) + (counts.failed_attempt || 0);
    const tiles = [
      [KURIR_LOOK.packed, (counts.pending || 0) + (counts.packed || 0), T.tiles[0]],
      [KURIR_LOOK.in_transit, onWay, T.tiles[1]],
      [KURIR_LOOK.out_for_delivery, counts.out_for_delivery || 0, T.tiles[2]],
      [KURIR_LOOK.delivered, counts.delivered || 0, T.tiles[3]],
    ]
      .map(
        ([look, n, label]) => {
          const c = look.c;
          return `
        <div class="tile" style="background:${c}1f;border-color:${c}66;${n === 0 ? "opacity:.45;" : ""}">
          ${this._ico(look.f, look.i, c, "ti")}
          <span class="num" style="color:${c}">${n}</span>
          <span class="lbl" style="color:${c}">${label}</span>
        </div>`;
        }
      )
      .join("");

    const items = rows
      .map((r) => {
        const L = KURIR_LOOK[r.status] || KURIR_LOOK.unknown;
        const open = this._open.has(r.tracking_number);
        const idle = parseInt(r.idle_days, 10);
        const stallAt = parseInt(cfg.stall_days, 10);
        const stalled = stallAt > 0 && Number.isFinite(idle) && idle >= stallAt && r.status !== "delivered" && r.status !== "returned";
        const hub = r.status === "in_transit" && KURIR_HUB.test(r.event || "");
        const dotFile = stalled ? "10_status_delayed" : hub ? "07_status_hub_transit" : L.f;
        const dotColor = stalled ? KURIR_LOOK.failed_attempt.c : L.c;
        const shop = KURIR_SHOPS[r.shop];
        const evLine = r.event
          ? `<div class="ev" style="color:${L.c}">${kurirEsc(this._ev(r.event))}${r.location ? " · " + kurirEsc(r.location) : ""}<span class="muted"> · ${this._time(r.time)}</span></div>`
          : `<div class="ev muted">${kurirEsc(T.first_scan)}</div>`;
        const stallLine = stalled
          ? `<div class="stall">${kurirEsc((T.stalled || KURIR_I18N.en.stalled).replace("{d}", String(idle)))}</div>`
          : "";
        const hist =
          cfg.show_history && Array.isArray(r.events) && r.events.length > 1
            ? `<div class="histtoggle" data-tn="${kurirEsc(r.tracking_number)}">${open ? "▾" : "▸"} ${kurirEsc(T.history)} (${r.events.length})</div>` +
              (open
                ? `<div class="hist">${r.events
                    .map(
                      (e, i) =>
                        `<div class="hrow${i ? "" : " first"}"><span class="ht">${this._time(e.time)}</span><span>${kurirEsc(this._ev(e.event))}${e.location ? " · " + kurirEsc(e.location) : ""}</span></div>`
                    )
                    .join("")}</div>`
                : "")
            : "";
        return `
        <div class="item">
          <div class="dot" style="background:${dotColor}1a;border-color:${dotColor}55">${this._ico(dotFile, stalled ? KURIR_LOOK.failed_attempt.i : L.i, dotColor, "di")}</div>
          <div class="body">
            <div class="name">${kurirEsc(r.name)}</div>
            <div class="meta">${kurirEsc(r.carrier_name || r.carrier)} · <span class="mono">${kurirEsc(r.tracking_number)}</span></div>
            ${evLine}
            ${stallLine}
            ${this._bar(r.step || 1, L)}
            ${hist}
          </div>
          <div class="side">
            <div class="chip" style="color:${L.c};background:${L.c}22;border-color:${L.c}66">${kurirEsc(T.state[r.status] || T.state.unknown)}</div>
            ${shop ? `<div class="shop" style="color:${shop.c};border-color:${shop.c}55;background:${shop.c}14">${cfg.icons === false ? "" : `<img src="${KURIR_ICON_BASE}${shop.f}.svg?v=${KURIR_CARD_VERSION}" alt="">`}${shop.n}</div>` : ""}
          </div>
        </div>`;
      })
      .join("");

    const warn = st.attributes.flash_blocked
      ? `<div class="warn">${kurirEsc(T.flash_blocked)}${st.attributes.etrackings_used_this_month !== null && st.attributes.etrackings_used_this_month !== undefined ? kurirEsc(T.fallback) : ""}.</div>`
      : "";

    root.innerHTML = `
      <style>${KURIR_CSS}</style>
      <ha-card>
        <div class="head">${this._ico("01_orders_box", "mdi:truck-fast", "var(--primary-color)", "hi")}<div class="title">${kurirEsc(title)}</div></div>
        <div class="tiles">${tiles}</div>
        <div class="list">${items || `<div class="empty">${kurirEsc(T.empty)}</div>`}</div>
        ${warn}
      </ha-card>`;

    root.querySelectorAll(".histtoggle").forEach((el) =>
      el.addEventListener("click", (ev) => {
        ev.stopPropagation();
        const tn = el.getAttribute("data-tn");
        if (this._open.has(tn)) this._open.delete(tn);
        else this._open.add(tn);
        this._lastKey = undefined;
        this._render(st);
      })
    );
  }
}

if (!customElements.get("kurir-card")) {
  customElements.define("kurir-card", KurirCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "kurir-card",
    name: "Kurir card",
    description: "Live parcel and order tracking from the Kurir integration (Lazada, Shopee, AliExpress; Flash Express, Shopee Express, Cainiao). Use view: orders for orders.",
    preview: false,
    documentationURL: "https://github.com/mb26-dev/ha-kurir",
  });
  console.info(`%c KURIR-CARD %c ${KURIR_CARD_VERSION} `, "color:#fff;background:#00bcd4;font-weight:700", "color:#00bcd4");
}
