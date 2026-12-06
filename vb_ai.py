"""vb_ai.py - Thu vien AI cho robot Vision Bot (ORC Hub, MicroPython 1.22+, ESP32-S3).

Ban thu dot B (task B2). Chay trong RAM hoac nap vao flash. Goi may chu AI Vision Bot (HTTP/1.1 giu ket noi,
asyncio streams, khong chan vong asyncio). Moi loi tra gia tri an toan va dat ai.loi, khong nem ngoai le
(tru khi cai_dat(..., raise_error=True)).

Dung:
    from vb_ai import VBAI
    ai = VBAI()
    await ai.ket_noi_wifi("ten", "matkhau")
    ai.cai_dat("http://192.168.1.30:8620", "TOKEN", cam_ip="192.168.1.107")
    chon = await ai.quyet_dinh("sieu am 8 cm", "co vat can thi dung", {"dung": "dung lai", "di": "di thang"})
    if ai.tu_lam: ...

Ket qua lan goi gan nhat nam o thuoc tinh: loi (None neu tot), ok, ms, da_chon, tin_cay, tu_lam, tra_loi, dat,
thay, goc_do, khoang_cm, ke_hoach, ... (xem README). Che do che_do="truc_tiep": goi thang Gemini bang
vb_ai_truc_tiep.py (nap luoi, khoa nap luc chay, khong ghi flash).
"""
import json, gc, time, binascii
try:
    import asyncio
except ImportError:
    import uasyncio as asyncio

VERSION = "b2-0.1"
TIMEOUT = 8          # giay, mac dinh moi lan goi may chu
BO_TOI_DA = 65536    # byte, tra loi may chu lon hon thi bo
BUOC_TOI_DA = 20     # so buoc toi da cua mot ke hoach

try:
    _tk = time.ticks_ms
    _td = time.ticks_diff
except AttributeError:  # CPython (kiem tren PC)
    def _tk():
        return int(time.monotonic() * 1000)

    def _td(a, b):
        return a - b


async def _ngu(ms):
    if hasattr(asyncio, "sleep_ms"):
        await asyncio.sleep_ms(ms)
    else:
        await asyncio.sleep(ms / 1000)


class VBAIError(Exception):
    pass


class _Lon(Exception):
    pass


# ---------------------------------------------------------------- bang ki nang (khop H5, gioi han cung)
# (ten, min, max) = so nguyen trong khoang; (ten, (a, b)) = liet ke; (ten,) = chuoi khong rong
_KN = {
    "di_thang": (("cm", 1, 100),),
    "xoay": (("huong", ("trai", "phai")), ("do", 1, 179)),
    "do_line_toi_nga_tu": (("k", 1, 4),),
    "re_o_nga_tu": (("huong", ("trai", "phai")),),
    "mo_cang": (), "dong_cang": (), "doc_qr": (), "doc_mau": (), "cho_den_xanh": (), "dung": (),
    "tim_vat": (("ten",),),
    "hoi_nguoi": (("cau_hoi",),),
    "tu_choi": (("ly_do",),),
}


def _kiem_tham_so(ten, ts):
    """None neu hop le, nguoc lai chuoi loi ngan. Ki nang ngoai bang: khong kiem tham so."""
    spec = _KN.get(ten)
    if spec is None:
        return None
    if not isinstance(ts, dict):
        return "tham_so_sai"
    for k in ts:
        ok = False
        for p in spec:
            if p[0] == k:
                ok = True
        if not ok:
            return "tham_so_la:%s" % k
    for p in spec:
        k = p[0]
        if k not in ts:
            return "thieu:%s" % k
        v = ts[k]
        if len(p) == 3:
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                return "kieu:%s" % k
            if int(v) != v:
                return "khong_nguyen:%s" % k
            if not (p[1] <= v <= p[2]):
                return "ngoai_khoang:%s=%s" % (k, v)
        elif len(p) == 2:
            if v not in p[1]:
                return "gia_tri:%s" % k
        else:
            if not isinstance(v, str) or not v.strip():
                return "kieu:%s" % k
    return None


def _kiem_ke_hoach(kh, kn):
    """None neu hop le (moi ten co trong kn hoac la tu_choi, tham so trong khoang), nguoc lai chuoi loi."""
    if not isinstance(kh, (list, tuple)) or len(kh) == 0:
        return "ke_hoach_rong"
    if len(kh) > BUOC_TOI_DA:
        return "ke_hoach_dai"
    i = 0
    for b in kh:
        if not isinstance(b, dict):
            return "buoc%d_sai" % i
        ten = b.get("ki_nang")
        if not isinstance(ten, str):
            return "buoc%d_thieu_ten" % i
        if ten not in kn and ten != "tu_choi":
            return "ki_nang_la:%s" % ten
        e = _kiem_tham_so(ten, b.get("tham_so") or {})
        if e:
            return "buoc%d_%s" % (i, e)
        i += 1
    return None


# ---------------------------------------------------------------- tang HTTP
def _dong(w):
    """Dong StreamWriter that su (MicroPython: close() khong lam gi, socket nam o w.s)."""
    try:
        w.close()
    except Exception:
        pass
    try:
        w.s.close()
    except Exception:
        pass


def _b64(b):
    return binascii.b2a_base64(b)[:-1]


def _than(o, imgs):
    """Dung than JSON thanh danh sach bytes. imgs: {ten: JPEG bytes}; trong o dat san chuoi '@@ten@@' o cho can chen
    (khong tao ban sao base64 trong chuoi JSON lon)."""
    s = json.dumps(o)
    if not imgs:
        return [s.encode()]
    pos = []
    for k in imgs:
        ph = '"@@' + k + '@@"'
        i = s.find(ph)
        if i >= 0:
            pos.append((i, len(ph), k))
    pos.sort()
    out = []
    j = 0
    for i, n, k in pos:
        out.append(s[j:i].encode())
        out.append(b'"')
        out.append(_b64(imgs[k]))
        out.append(b'"')
        j = i + n
    out.append(s[j:].encode())
    return out


async def _doc(r, toi_da=BO_TOI_DA):
    """Doc 1 phan hoi HTTP bang StreamReader.read. Ho tro Content-Length, chunked, doc den khi dong.
    Tra (status, body bytearray, dong_ket_noi)."""
    buf = b""
    while True:
        i = buf.find(b"\r\n\r\n")
        if i >= 0:
            break
        c = await r.read(1024)
        if not c:
            raise OSError(104)
        buf += c
        if len(buf) > 8192:
            raise ValueError("head_lon")
    head, rest = buf[:i], buf[i + 4:]
    lines = head.split(b"\r\n")
    st = int(lines[0].split(None, 2)[1])
    clen, dong, chunked = -1, False, False
    for l in lines[1:]:
        l = l.lower()
        if l.startswith(b"content-length:"):
            clen = int(l.split(b":")[1])
        elif l.startswith(b"transfer-encoding:") and b"chunked" in l:
            chunked = True
        elif l.startswith(b"connection:") and b"close" in l:
            dong = True
    body = bytearray()
    if chunked:
        while True:
            while b"\r\n" not in rest:
                c = await r.read(1024)
                if not c:
                    raise OSError(104)
                rest += c
            line, rest = rest.split(b"\r\n", 1)
            sz = int(line.split(b";")[0], 16)
            if sz == 0:
                while b"\r\n" not in rest:   # dong trong ket thuc (trailer): doc het de ket noi giu san sach
                    c = await r.read(1024)
                    if not c:
                        break
                    rest += c
                break
            if len(body) + sz > toi_da:
                raise _Lon()
            while len(rest) < sz + 2:
                c = await r.read(1024)
                if not c:
                    raise OSError(104)
                rest += c
            body += rest[:sz]
            rest = rest[sz + 2:]
        # bo qua trailer (neu co): doc not den het dong trong cuoi neu da co san
        return st, body, dong
    if clen < 0:
        dong = True
        body += rest
        while True:
            c = await r.read(1024)
            if not c:
                break
            body += c
            if len(body) > toi_da:
                raise _Lon()
        return st, body, dong
    if clen > toi_da:
        raise _Lon()
    body += rest
    while len(body) < clen:
        c = await r.read(min(1024, clen - len(body)))
        if not c:
            raise OSError(104)
        body += c
    return st, body, dong


class _K:
    """Mot ket noi giu san toi mot may."""

    def __init__(self, host=None, port=80, tls=False):
        self.host = host
        self.port = port
        self.tls = tls
        self.r = None
        self.w = None
        self.mo = 0        # so lan mo ket noi moi
        self.dung_lai = False

    def dong(self):
        w = self.w
        self.r = self.w = None
        if w is not None:
            _dong(w)


async def _gui_nhan(k, head, parts):
    w = k.w
    w.write(head)
    for p in parts:
        w.write(p)
    await w.drain()
    return await _doc(k.r)


async def _trao_doi(k, head, parts, tmo):
    """Gui mot yeu cau, doc tra loi. Ket noi giu san bi dong thi mo lai ngay (khong tinh la mot lan thu).
    Tra (status, body). Nem OSError / TimeoutError / ValueError / MemoryError."""
    lan = 0
    while True:
        dl = k.w is not None
        k.dung_lai = dl
        try:
            if k.w is None:
                if k.tls:
                    k.r, k.w = await asyncio.wait_for(asyncio.open_connection(k.host, k.port, ssl=True), tmo)
                else:
                    k.r, k.w = await asyncio.wait_for(asyncio.open_connection(k.host, k.port), tmo)
                k.mo += 1
            st, body, dong = await asyncio.wait_for(_gui_nhan(k, head, parts), tmo)
            if dong:
                k.dong()
            return st, body
        except asyncio.CancelledError:
            k.dong()
            raise
        except asyncio.TimeoutError:
            k.dong()
            raise
        except OSError:
            k.dong()
            if dl and lan == 0:
                lan = 1
                continue
            raise
        except Exception:
            k.dong()
            raise


def _ts(x):
    """trang_thai cho cac endpoint chi nhan chuoi: dict cam bien -> 'k=v, k=v' (may chu /tom-tat tot hon nhung ton them mot lan goi)."""
    if isinstance(x, dict):
        return ", ".join("%s=%s" % (k, x[k]) for k in x)
    return x


def _so(x, md=0.0):
    try:
        if isinstance(x, bool):
            return md
        return float(x)
    except Exception:
        return md


def _chuoi(x, md=""):
    return x if isinstance(x, str) else md


# ---------------------------------------------------------------- lop chinh
class VBAI:
    def __init__(self):
        self.k = _K()
        self.kt = None           # ket noi toi Gemini (che do truc_tiep), tao luoi
        self.token = ""
        self.cam_ip = None
        self.duong_chup = "/capture"
        self.che_do = "may_chu"
        self.timeout = TIMEOUT
        self.lat_ngang = True
        self.raise_error = False
        self._wifi = None
        self._khoa = None
        self._khung_truoc = None
        self._tt = None
        self.dung = False        # co dung khan
        # ket qua lan goi gan nhat
        self.ok = False
        self.loi = None
        self.ms = 0              # tong thoi gian lan goi gan nhat do tren robot (ms)
        self.ms_may_chu = 0.0    # thoi gian may chu bao
        self.usd = 0.0           # chi phi lan goi gan nhat
        self.usd_tong = 0.0      # cong don tu luc cai_dat
        self.so_lan = 0
        self.dung_lai = False    # lan goi gan nhat co dung lai ket noi khong
        self.da_chon = None
        self.tin_cay = 0.0
        self.tu_lam = False
        self.xac_suat = {}
        self.tra_loi = {}
        self.chi_tiet = {}
        self.dat = False
        self.thay = False
        self.goc_do = 0.0
        self.khoang_cm = 0.0
        self.khung = None
        self.vat = []
        self.lenh_drive = ""
        self.ke_hoach = []
        self.hoi_lai = None
        self.tu_choi = None
        self.hoi_nguoi = False
        self.cau = ""
        self.chu = ""
        self.xay_ra = False
        self.buoc = -1           # chi so buoc dang chay cua chay_ke_hoach
        self.so_loi_kh = 0       # so ki nang loi trong lan chay_ke_hoach gan nhat
        self.trang_thai_kh = None

    # ------------------------------------------------------------ WiFi, cai dat
    async def ket_noi_wifi(self, ssid, mat_khau, txpower=8.5, timeout_ms=15000):
        """Noi WiFi (STA). KHONG dat pm=PM_NONE (lam mach khoi dong lai). Tra True/False, loi -> ai.loi='wifi'."""
        try:
            import network
            w = network.WLAN(network.STA_IF)
            w.active(True)
            try:
                w.config(txpower=txpower)
            except Exception:
                pass
            self._wifi = (ssid, mat_khau)
            if not w.isconnected():
                w.connect(ssid, mat_khau)
                t = _tk()
                while not w.isconnected() and _td(_tk(), t) < timeout_ms:
                    await _ngu(200)
            ok = w.isconnected()
        except Exception as e:
            self.loi = "wifi_%s" % type(e).__name__
            return False
        self.loi = None if ok else "wifi"
        return ok

    def wifi_ok(self):
        try:
            import network
            return network.WLAN(network.STA_IF).isconnected()
        except Exception:
            return True  # khong phai MicroPython: coi nhu co mang

    def tat_wifi(self):
        try:
            import network
            w = network.WLAN(network.STA_IF)
            w.disconnect()
            w.active(False)
        except Exception:
            pass

    def cai_dat(self, url, token, cam_ip=None, che_do="may_chu", timeout=TIMEOUT, lat_ngang=True, raise_error=False):
        """url: 'http://host:cong' (co hay khong '/v1'). che_do 'truc_tiep': token la khoa Gemini, url bo qua."""
        self.dong_ket_noi()
        self.token = (token or "").replace("\r", "").replace("\n", "")
        self.cam_ip = cam_ip
        self.che_do = che_do if che_do in ("may_chu", "truc_tiep") else "may_chu"
        self.timeout = timeout
        self.lat_ngang = lat_ngang
        self.raise_error = raise_error
        self.usd_tong = 0.0
        k = self.k
        k.host = None
        if url:
            tls = False
            u = url.strip()
            if u.startswith("https://"):
                tls = True
                u = u[8:]
            elif u.startswith("http://"):
                u = u[7:]
            u = u.split("/")[0]
            h, _, p = u.partition(":")
            k.host = h
            k.port = int(p) if p else (443 if tls else 80)
            k.tls = tls

    def dong_ket_noi(self):
        self.k.dong()
        if self.kt is not None:
            self.kt.dong()

    def dung_khan(self):
        """Dat co dung khan: chay_ke_hoach dung truoc buoc ke tiep."""
        self.dung = True

    def xoa_dung(self):
        self.dung = False

    # ------------------------------------------------------------ loi, goi chung
    def _hong(self, loi):
        self.ok = False
        self.loi = loi
        if self.raise_error:
            raise VBAIError(loi)
        return None

    async def _goi(self, duong, obj, imgs=None):
        """Goi mot endpoint. Tra dict JSON (da kiem co 'ok') hoac None. Dat ok, loi, ms, usd... Khong nem ngoai le
        (tru khi raise_error)."""
        t0 = _tk()
        self.ok = False
        self.loi = None
        self.ms_may_chu = 0.0
        self.usd = 0.0
        self.so_lan += 1
        j = None
        try:
            if self.che_do == "truc_tiep":
                if self._tt is None:
                    import vb_ai_truc_tiep as tt
                    self._tt = tt
                j = await self._tt.goi(self, duong, obj, imgs)
            elif not self.k.host:
                self.loi = "chua_cai_dat"
            else:
                if self._khoa is None:
                    self._khoa = asyncio.Lock()
                async with self._khoa:
                    j = await self._http(duong, obj, imgs)
        except asyncio.CancelledError:
            raise
        except asyncio.TimeoutError:
            self.loi = self._kiem_wifi("het_gio")
        except MemoryError:
            self.loi = "het_bo_nho"
        except _Lon:
            self.loi = "tra_loi_lon"
        except OSError as e:
            n = e.args[0] if e.args else 0
            self.loi = self._kiem_wifi("may_chu_tat" if n == 111 else "mang_%s" % n)
        except ValueError:
            self.loi = "json_hong"
        except Exception as e:
            self.loi = "loi_%s" % type(e).__name__
        if self.loi is not None:
            j = None
        if j is not None:
            try:
                self.ok = j.get("ok") is True
                self.ms_may_chu = _so(j.get("ms"))
                self.usd = _so(j.get("usd"))
                self.usd_tong += self.usd
                if not self.ok:
                    self.loi = _chuoi(j.get("loi"), "loi_may_chu")[:40]
            except Exception:
                self.ok = False
                self.loi = "json_hong"
                j = None
        self.ms = _td(_tk(), t0)
        if self.loi is not None and not self.ok:
            gc.collect()
        if self.loi is not None and self.raise_error:
            raise VBAIError(self.loi)
        return j

    def _kiem_wifi(self, loi):
        """Loi mang/het gio ma WiFi dang mat -> 'mat_wifi' va thu noi lai o nen (khong cho): lan goi sau co the dung duoc."""
        if self.wifi_ok():
            return loi
        if self._wifi:
            try:
                import network
                w = network.WLAN(network.STA_IF)
                if not w.active():
                    w.active(True)
                w.connect(self._wifi[0], self._wifi[1])
            except Exception:
                pass
        return "mat_wifi"

    async def _http(self, duong, obj, imgs):
        parts = _than(obj, imgs)
        n = 0
        for p in parts:
            n += len(p)
        k = self.k
        head = ("POST /v1%s HTTP/1.1\r\nHost: %s\r\nX-VB-Token: %s\r\nContent-Type: application/json\r\n"
                "Content-Length: %d\r\nConnection: keep-alive\r\n\r\n" % (duong, k.host, self.token, n)).encode()
        st, body = await _trao_doi(k, head, parts, self.timeout)
        self.dung_lai = k.dung_lai
        if st != 200:
            self.loi = "http_%d" % st
            return None
        j = json.loads(bytes(body))
        if not isinstance(j, dict):
            raise ValueError("json")
        return j

    def _gan_anh(self, o, imgs, anh, ten="anh"):
        """Dat anh vao yeu cau. anh: bytes JPEG | chuoi anh_url | None (dung cam_ip). Tra False neu khong co anh."""
        if anh is not None:
            if isinstance(anh, str):
                o["anh_url"] = anh
            else:
                o[ten] = "@@" + ten + "@@"
                imgs[ten] = anh
        elif self.cam_ip:
            o["cam_ip"] = self.cam_ip
        else:
            self._hong("khong_co_anh")
            return False
        if not self.lat_ngang:
            o["lat_ngang"] = False
        return True

    # ------------------------------------------------------------ chup anh (robot tu lay /capture)
    async def chup(self, timeout=10):
        """Lay 1 anh JPEG tu Camera AI (http://cam_ip/capture). Tra bytearray, hoac None (ai.loi='cam_loi'). ~55 KB RAM."""
        self.loi = None
        if not self.cam_ip:
            self._hong("chua_co_cam_ip")
            return None
        r = w = None
        try:
            h, _, p = self.cam_ip.partition(":")    # cam_ip co the la 'host:cong' (thu bang camera gia)
            r, w = await asyncio.wait_for(asyncio.open_connection(h, int(p) if p else 80), timeout)
            w.write(("GET %s HTTP/1.0\r\nHost: %s\r\n\r\n" % (self.duong_chup, h)).encode())
            await w.drain()
            st, body, _ = await asyncio.wait_for(_doc(r, 200000), timeout)
            _dong(w)
            w = None
            if st != 200 or len(body) < 4 or body[0] != 0xFF or body[1] != 0xD8:
                self.loi = "cam_loi"
                return None
            return body
        except asyncio.CancelledError:
            raise
        except Exception:
            self.loi = "cam_loi"
            return None
        finally:
            if w is not None:
                _dong(w)
            gc.collect()

    # ------------------------------------------------------------ cac ham theo endpoint
    async def tom_tat(self, cam_bien):
        """POST /tom-tat. Tra cau tom tat (chuoi), '' khi loi."""
        self.cau = ""
        j = await self._goi("/tom-tat", {"cam_bien": cam_bien})
        if j is not None and self.ok:
            self.cau = _chuoi(j.get("cau"))
        return self.cau

    async def quyet_dinh(self, trang_thai, luat, lua_chon, nguong=0.7):
        """POST /quyet-dinh. trang_thai: chuoi, hoac dict cam_bien. lua_chon: dict {id: mo ta} hoac list id.
        Tra id da chon, 'hoi_nguoi' khi loi hoac khong chac. Dat da_chon, tin_cay, tu_lam, xac_suat."""
        self.da_chon = "hoi_nguoi"
        self.tin_cay = 0.0
        self.tu_lam = False
        self.xac_suat = {}
        if not isinstance(lua_chon, dict):
            lua_chon = {x: x for x in lua_chon}
        o = {"luat": luat, "lua_chon": lua_chon, "nguong": nguong}
        o["cam_bien" if isinstance(trang_thai, dict) else "trang_thai"] = trang_thai
        j = await self._goi("/quyet-dinh", o)
        self._lay_chon(j, lua_chon, nguong)
        return self.da_chon

    def _lay_chon(self, j, lua_chon, nguong):
        if j is None or not self.ok:
            return
        try:
            c = j.get("chon")
            tc = _so(j.get("tin_cay"))
            if not isinstance(c, str) or (c not in lua_chon and c != "hoi_nguoi"):
                self._hong("chon_la")
                return
            self.da_chon = c
            self.tin_cay = tc
            xs = j.get("xac_suat")
            self.xac_suat = xs if isinstance(xs, dict) else {}
            self.tu_lam = bool(j.get("tu_lam")) and c != "hoi_nguoi" and tc >= nguong
        except Exception:
            self._hong("xu_ly")

    async def buoc_ke(self, trang_thai, lua_chon):
        """POST /buoc-ke. lua_chon: list ki nang. Tra ki nang ke tiep hoac 'hoi_nguoi'."""
        self.da_chon = "hoi_nguoi"
        self.tin_cay = 0.0
        self.tu_lam = False
        if not isinstance(lua_chon, (list, tuple, dict)):
            lua_chon = []
        j = await self._goi("/buoc-ke", {"trang_thai": _ts(trang_thai), "lua_chon": list(lua_chon)})
        if j is not None and self.ok:
            try:
                c = j.get("chon")
                if isinstance(c, str) and (c in lua_chon or c == "hoi_nguoi"):
                    self.da_chon = c
                    self.tin_cay = _so(j.get("tin_cay"))
                else:
                    self._hong("chon_la")
            except Exception:
                self._hong("xu_ly")
        return self.da_chon

    def _an_toan_cau(self, cau):
        """Tra loi an toan cho tung cau hoi khi loi."""
        out = {}
        try:
            for ten in cau:
                loai = cau[ten].get("loai") if isinstance(cau[ten], dict) else None
                gt = 0.0 if loai == "noul" else (0 if loai == "score" else "hoi_nguoi")
                out[ten] = {"loai": loai, "gia_tri": gt, "tin_cay": 0.0}
        except Exception:
            pass
        return out

    def _lay_tra_loi(self, j, an_toan):
        self.tra_loi = an_toan
        self.da_chon = None
        self.tin_cay = 0.0
        if j is None or not self.ok:
            return
        try:
            tl = j.get("tra_loi")
            if not isinstance(tl, dict):
                self._hong("tra_loi_hong")
                return
            kq = {}
            for ten in tl:
                a = tl[ten]
                if isinstance(a, dict):
                    a["tin_cay"] = _so(a.get("tin_cay"))
                    kq[ten] = a
            for ten in an_toan:     # cau hoi thieu trong tra loi: giu gia tri an toan
                if ten not in kq:
                    kq[ten] = an_toan[ten]
            self.tra_loi = kq
            # MicroPython: dict khong giu thu tu chen, nen "cau dau tien" khong co nghia.
            # da_chon chi dat khi co dung 1 cau; tin_cay = nho nhat trong cac cau (bao thu).
            tc = None
            for ten in kq:
                t = kq[ten]["tin_cay"]
                tc = t if tc is None or t < tc else tc
            self.tin_cay = tc if tc is not None else 0.0
            if len(kq) == 1:
                for ten in kq:
                    self.da_chon = kq[ten].get("gia_tri")
        except Exception:
            self.tra_loi = an_toan
            self._hong("xu_ly")

    async def hoi(self, trang_thai, cau, anh=None, cam=False):
        """POST /hoi. cau: {ten: {loai: noul|choice|score, cau_hoi, lua_chon?, muc?}}. Tra ai.tra_loi
        ({ten: {loai, gia_tri, tin_cay, xac_suat?}}). anh: bytes JPEG | None; cam=True: dung cam_ip."""
        an_toan = self._an_toan_cau(cau)
        self.tra_loi = an_toan
        o = {"trang_thai": _ts(trang_thai), "cau": cau}
        imgs = {}
        if anh is not None or cam:
            if not self._gan_anh(o, imgs, anh):
                return self.tra_loi
        j = await self._goi("/hoi", o, imgs)
        self._lay_tra_loi(j, an_toan)
        return self.tra_loi

    async def nhin(self, hoi=None, cau=None, anh=None):
        """POST /nhin. hoi: ten mau co san hoac list ten (thung_rac, den, mau_the, ten_vat, mat_nguoi, dung_hay_di,
        vat_can_gan, trong); cau: nhu /hoi. Tra ai.tra_loi {mau: {gia_tri, tin_cay}}."""
        if isinstance(hoi, str):
            hoi = [hoi]
        an_toan = {}
        for t in (hoi or []):
            gt = {"thung_rac": "khong_co", "den": "khong_co", "dung_hay_di": "dung"}.get(t)
            an_toan[t] = {"gia_tri": gt, "tin_cay": 0.0}
        an_toan.update(self._an_toan_cau(cau or {}))
        self.tra_loi = an_toan
        o = {}
        if hoi:
            o["hoi"] = list(hoi)
        if cau:
            o["cau"] = cau
        imgs = {}
        if not self._gan_anh(o, imgs, anh):
            return self.tra_loi
        j = await self._goi("/nhin", o, imgs)
        self._lay_tra_loi(j, an_toan)
        return self.tra_loi

    def gia_tri(self, ten, md=None):
        """Gia tri cua cau tra loi `ten` trong ai.tra_loi (lan hoi/nhin gan nhat)."""
        try:
            return self.tra_loi[ten]["gia_tri"]
        except Exception:
            return md

    async def kiem(self, viec, ten_vat=None, loai_rac=None, anh=None, anh_truoc=None):
        """POST /kiem. viec: toi_vat | giua_cang | vao_thung | dung_truoc_den. Tra True/False (False khi loi)."""
        self.dat = False
        self.tin_cay = 0.0
        self.chi_tiet = {}
        o = {"viec": viec}
        if ten_vat:
            o["ten_vat"] = ten_vat
        if loai_rac:
            o["loai_rac"] = loai_rac
        imgs = {}
        if not self._gan_anh(o, imgs, anh):
            return False
        if anh_truoc is not None:
            o["anh_truoc"] = "@@anh_truoc@@"
            imgs["anh_truoc"] = anh_truoc
        j = await self._goi("/kiem", o, imgs)
        if j is not None and self.ok:
            try:
                self.dat = j.get("dat") is True
                self.tin_cay = _so(j.get("tin_cay"))
                cd = j.get("chi_tiet")
                self.chi_tiet = cd if isinstance(cd, dict) else {}
            except Exception:
                self.dat = False
                self._hong("xu_ly")
        return self.dat

    async def tim_vat(self, ten, camera=None, anh=None):
        """POST /tim-vat (ER 2). Tra thay (bool). Dat goc_do (do, duong = trai), khoang_cm, khung, tin_cay."""
        self.thay = False
        self.goc_do = 0.0
        self.khoang_cm = 0.0
        self.khung = None
        self.tin_cay = 0.0
        o = {"ten": ten}
        if camera:
            o["camera"] = camera
        imgs = {}
        if not self._gan_anh(o, imgs, anh):
            return False
        j = await self._goi("/tim-vat", o, imgs)
        if j is not None and self.ok:
            try:
                self.thay = j.get("thay") is True
                if self.thay:
                    self.goc_do = _so(j.get("goc_do"))
                    self.khoang_cm = _so(j.get("khoang_cm"))
                    kh = j.get("khung")
                    self.khung = kh if isinstance(kh, list) else None
                self.tin_cay = _so(j.get("tin_cay"))
            except Exception:
                self.thay = False
                self._hong("xu_ly")
        return self.thay

    async def tim_vat_sa_ban(self, ten=None, loai_rac=None, phang=False, anh_url=None):
        """POST /tim-vat-sa-ban (webcam tren cao do may chu lay). Tra ai.vat = [{ten, x_cm, y_cm, tin_cay}]."""
        self.vat = []
        self.lenh_drive = ""
        o = {"phang": phang}
        if ten:
            o["ten"] = ten
        if loai_rac:
            o["loai_rac"] = loai_rac
        if anh_url:
            o["anh_url"] = anh_url
        j = await self._goi("/tim-vat-sa-ban", o)
        if j is not None and self.ok:
            try:
                v = j.get("vat")
                self.vat = v if isinstance(v, list) else []
                self.lenh_drive = _chuoi(j.get("lenh_drive"))
            except Exception:
                self.vat = []
                self._hong("xu_ly")
        return self.vat

    async def lenh(self, cau, ban_do=None, trang_thai=None):
        """POST /lenh. Tra ke hoach [{ki_nang, tham_so}] (list rong khi loi, hoi lai hoac tu choi).
        Dat ai.ke_hoach, hoi_lai, tu_choi."""
        self.ke_hoach = []
        self.hoi_lai = None
        self.tu_choi = None
        o = {"cau": cau}
        if ban_do:
            o["ban_do"] = ban_do
        if trang_thai:
            o["trang_thai"] = _ts(trang_thai)
        j = await self._goi("/lenh", o)
        if j is not None and self.ok:
            try:
                kh = j.get("ke_hoach")
                self.ke_hoach = kh if isinstance(kh, list) else []
                h = j.get("hoi_lai")
                self.hoi_lai = h if isinstance(h, str) and h else None
                t = j.get("tu_choi")
                self.tu_choi = t if isinstance(t, str) and t else None
                if self.hoi_lai or self.tu_choi:
                    self.ke_hoach = []
            except Exception:
                self.ke_hoach = []
                self._hong("xu_ly")
        return self.ke_hoach

    async def bao_loi(self, ke_hoach, buoc, loi, trang_thai=None, so_lan_loi=1):
        """POST /lenh/bao-loi. Tra ke hoach moi ([] khi may chu bao hoi nguoi hoac loi). Dat ai.hoi_nguoi."""
        self.ke_hoach = []
        self.hoi_nguoi = True
        o = {"ke_hoach": ke_hoach, "buoc": buoc, "loi": str(loi)[:120], "so_lan_loi": so_lan_loi}
        if trang_thai:
            o["trang_thai"] = _ts(trang_thai)
        j = await self._goi("/lenh/bao-loi", o)
        if j is not None and self.ok:
            try:
                kh = j.get("ke_hoach")
                hn = j.get("hoi_nguoi") is True
                if isinstance(kh, list) and kh and not hn:
                    self.ke_hoach = kh
                    self.hoi_nguoi = False
            except Exception:
                self.ke_hoach = []
                self.hoi_nguoi = True
                self._hong("xu_ly")
        return self.ke_hoach

    async def su_kien(self, su_kien, anh_truoc=None, anh_nay=None):
        """POST /su-kien. Khung dau tien chi duoc nho (tra False, khong loi). Khong co anh_nay: tu chup() tu cam_ip,
        anh_truoc la khung nho tu lan truoc. Tra xay_ra (bool)."""
        self.xay_ra = False
        self.tin_cay = 0.0
        if anh_nay is None:
            anh_nay = await self.chup()
            if anh_nay is None:
                return False
        if anh_truoc is None:
            anh_truoc = self._khung_truoc
        self._khung_truoc = anh_nay
        if anh_truoc is None:
            self.loi = None
            self.ok = True
            return False
        o = {"su_kien": su_kien, "anh_truoc": "@@anh_truoc@@", "anh_nay": "@@anh_nay@@"}
        if not self.lat_ngang:
            o["lat_ngang"] = False
        j = await self._goi("/su-kien", o, {"anh_truoc": anh_truoc, "anh_nay": anh_nay})
        if j is not None and self.ok:
            try:
                self.xay_ra = j.get("xay_ra") is True
                self.tin_cay = _so(j.get("tin_cay"))
            except Exception:
                self.xay_ra = False
                self._hong("xu_ly")
        return self.xay_ra

    async def hoi_chu(self, cau_hoi, trang_thai=None, toi_da_chu=20):
        """POST /hoi-chu. Tra chuoi tra loi ngan, '' khi loi."""
        self.chu = ""
        o = {"cau_hoi": cau_hoi, "toi_da_chu": toi_da_chu}
        if trang_thai:
            o["trang_thai"] = _ts(trang_thai)
        j = await self._goi("/hoi-chu", o)
        if j is not None and self.ok:
            self.chu = _chuoi(j.get("tra_loi"))
        return self.chu

    # ------------------------------------------------------------ chay ke hoach
    async def chay_ke_hoach(self, ke_hoach, ki_nang, dung=None, trang_thai=None):
        """Chay ke hoach [{ki_nang, tham_so}] bang cac ham async trong ki_nang {ten: ham}.
        Truoc khi chay moi buoc: kiem toan bo ke hoach (ten co trong ki_nang, tham so trong khoang cung);
        sai thi KHONG chay buoc nao. Giua cac buoc kiem co dung khan (ai.dung, hoac ham dung() tra True).
        Ki nang loi (nem ngoai le hoac tra False): lan 1 goi /lenh/bao-loi lay ke hoach moi, lan 2 dung.
        Tra: 'xong' | 'dung_khan' | 'hoi_nguoi' | 'tu_choi' | 'ke_hoach_sai'. Khong bao gio nem ngoai le."""
        self.buoc = -1
        self.so_loi_kh = 0
        self.loi = None
        try:
            kh = list(ke_hoach) if isinstance(ke_hoach, (list, tuple)) else ke_hoach
            e = _kiem_ke_hoach(kh, ki_nang)
            if e:
                self.loi = e
                return "ke_hoach_sai"
            so_loi = 0
            i = 0
            while i < len(kh):
                if self.dung or (dung is not None and dung()):
                    self.loi = "dung_khan"
                    return "dung_khan"
                b = kh[i]
                ten = b["ki_nang"]
                ts = b.get("tham_so") or {}
                self.buoc = i
                if ten not in ki_nang:      # chi con tu_choi (da kiem)
                    self.tu_choi = ts.get("ly_do")
                    return "tu_choi"
                loi = None
                try:
                    kq = ki_nang[ten](**ts)
                    if hasattr(kq, "send"):
                        kq = await kq
                    if kq is False:
                        loi = "tra_ve_false"
                except asyncio.CancelledError:
                    raise
                except Exception as ex:
                    loi = ("%s:%s" % (type(ex).__name__, ex))[:80]
                if loi is None:
                    if ten == "tu_choi":
                        self.tu_choi = ts.get("ly_do")
                        return "tu_choi"
                    if ten == "hoi_nguoi":
                        return "hoi_nguoi"
                    i += 1
                    continue
                so_loi += 1
                self.so_loi_kh = so_loi
                self.loi = "ki_nang_loi:%s:%s" % (ten, loi)
                if so_loi >= 2:
                    return "hoi_nguoi"
                moi = await self.bao_loi(kh, i, loi, trang_thai, so_loi)
                if not moi:
                    self.loi = self.loi or "bao_loi_hong"
                    return "hoi_nguoi"
                e = _kiem_ke_hoach(moi, ki_nang)
                if e:
                    self.loi = "ke_hoach_moi_sai:" + e
                    return "hoi_nguoi"
                kh = list(moi)
                i = 0
            self.loi = None
            return "xong"
        except asyncio.CancelledError:
            raise
        except Exception as ex:
            self.loi = "loi_%s" % type(ex).__name__
            return "hoi_nguoi"
