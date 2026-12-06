"""vb_ai_truc_tiep.py - Che do DU PHONG 'truc_tiep' cua vb_ai.py: robot goi thang Gemini Decisions API
(gemini-decision-1) bang TLS giu ket noi (ma H10), khong qua may chu. Chi cac ham D1: quyet_dinh, hoi, nhin, kiem.
Ham khac tra loi='khong_ho_tro_truc_tiep'. Khoa Gemini = token cua ai.cai_dat(None, KHOA, che_do='truc_tiep'),
nap luc chay, KHONG ghi flash. Chi thu o nha (khoa nam tren robot; TLS cua MicroPython 1.22 khong kiem chung chung chi).

Nap luoi: vb_ai.py chi import module nay khi che_do == 'truc_tiep'.
"""
import json, gc
import vb_ai
from vb_ai import _K, _trao_doi, _than, _so, _chuoi, _tk, _td

HOST = "generativelanguage.googleapis.com"
MODEL = "gemini-decision-1"
GIA_VAO = 0.10   # USD moi trieu token vao (ra = 0)

_CO_KHONG = {"co": "co", "khong": "khong"}
_NHIN = {
    "thung_rac": ("Vat nam tren san la loai rac nao?",
                  {"huu_co": "rac huu co: thuc an, vo trai cay", "tai_che": "rac tai che: chai nhua, lon kim loai, giay",
                   "khac": "rac khac: tui snack, coc giay, xop", "khong_co": "khong co vat rac nao tren san"}),
    "den": ("Den giao thong dang sang mau nao?",
            {"do": "den do", "vang": "den vang", "xanh": "den xanh", "khong_co": "khong thay den giao thong"}),
    "mau_the": ("The mau tren san co mau gi?",
                {"do": "do", "xanh_la": "xanh la", "xanh_duong": "xanh duong", "vang": "vang", "khong_co": "khong co the mau"}),
    "dung_hay_di": ("Phia truoc co an toan de robot di tiep khong?",
                    {"dung": "co vat can hoac nguy hiem, phai dung", "di": "duong thong, di tiep duoc"}),
    "mat_nguoi": ("Trong anh co mat nguoi khong?", {"co": "co mat nguoi", "khong": "khong co mat nguoi"}),
    "vat_can_gan": ("Co vat can rat gan ngay truoc robot khong?", {"co": "co vat can gan", "khong": "khong co vat can gan"}),
    "trong": ("San phia truoc co trong (khong co vat nao) khong?", {"co": "san trong", "khong": "co vat tren san"}),
}
_KIEM = {
    "toi_vat": "Robot da toi sat vat can gap chua (vat nam ngay truoc cang, rat gan)?",
    "giua_cang": "Vat nam chinh giua hai ngon cang kep?",
    "vao_thung": "Vat da nam trong thung?",
    "dung_truoc_den": "Robot dang dung truoc den, nhin ro den?",
}


def _tom(cb):
    try:
        return ", ".join("%s=%s" % (k, cb[k]) for k in cb)
    except Exception:
        return ""


def _cau_hoi(c):
    """Doi mot cau {loai, cau_hoi, lua_chon?, muc?} sang cau hoi Decisions API."""
    loai = c.get("loai")
    q = {"type": loai if loai in ("noul", "choice", "score") else "noul", "instructions": c.get("cau_hoi", "")}
    if loai == "choice":
        lc = c.get("lua_chon") or {}
        q["criteria"] = lc if isinstance(lc, dict) else {x: x for x in lc}
    elif loai == "score":
        q["criteria"] = c.get("muc") or []
    return q


def _gia_tri(a, loai):
    if loai == "choice":
        return a.get("choice")
    if loai == "score":
        return a.get("score")
    return a.get("noul")


async def _anh(ai, o, imgs):
    """Dam bao imgs['anh']: neu chi co cam_ip thi robot tu chup. Tra False neu khong lay duoc."""
    if "cam_ip" in o and "anh" not in imgs:
        a = await ai.chup()
        if a is None:
            return False
        imgs["anh"] = a
    return True


def _khoi(text, imgs, ten_anh=None):
    b = [{"type": "text", "text": text}]
    for k in ("anh_truoc", "anh"):
        if k in imgs and (ten_anh is None or k in ten_anh):
            b.append({"type": "image", "data": "@@%s@@" % k, "mime_type": "image/jpeg", "resolution": "medium"})
    return b


def _d_quyet_dinh(ai, o, imgs):
    lc = o.get("lua_chon") or {}
    ts = o.get("trang_thai")
    if ts is None:
        ts = _tom(o.get("cam_bien") or {})
    qs = {"q": {"type": "choice", "instructions": "Chon dung MOT hanh dong tiep theo cho robot theo luat.", "criteria": lc}}
    inp = "TRANG THAI: %s\nLUAT: %s" % (ts, o.get("luat", ""))
    nguong = _so(o.get("nguong"), 0.7)

    def xl(ans):
        a = ans["q"]
        c = a["choice"]
        tc = _so(a.get("confidence"))
        return {"chon": c, "tin_cay": tc, "xac_suat": a.get("probabilities") or {}, "tu_lam": tc >= nguong and c != "hoi_nguoi"}
    return [{"type": "text", "text": inp}], qs, xl


def _d_hoi(ai, o, imgs):
    cau = o.get("cau") or {}
    qs = {}
    for ten in cau:
        qs[ten] = _cau_hoi(cau[ten])
    blk = _khoi("TRANG THAI: %s" % o.get("trang_thai", ""), imgs, ("anh",))

    def xl(ans):
        tl = {}
        for ten in cau:
            a = ans[ten]
            loai = cau[ten].get("loai")
            tl[ten] = {"loai": loai, "gia_tri": _gia_tri(a, loai), "tin_cay": _so(a.get("confidence"))}
            if a.get("probabilities"):
                tl[ten]["xac_suat"] = a["probabilities"]
        return {"tra_loi": tl}
    return blk, qs, xl


def _d_nhin(ai, o, imgs):
    qs = {}
    mau = o.get("hoi") or []
    for t in mau:
        if t in _NHIN:
            qs[t] = {"type": "choice", "instructions": _NHIN[t][0], "criteria": _NHIN[t][1]}
    cau = o.get("cau") or {}
    for ten in cau:
        qs[ten] = _cau_hoi(cau[ten])
    blk = _khoi("Anh tu camera tren robot.", imgs, ("anh",))

    def xl(ans):
        tl = {}
        for t in mau:
            if t in ans:
                tl[t] = {"gia_tri": ans[t].get("choice"), "tin_cay": _so(ans[t].get("confidence"))}
        for ten in cau:
            loai = cau[ten].get("loai")
            tl[ten] = {"loai": loai, "gia_tri": _gia_tri(ans[ten], loai), "tin_cay": _so(ans[ten].get("confidence"))}
        return {"tra_loi": tl}
    return blk, qs, xl


def _d_kiem(ai, o, imgs):
    viec = o.get("viec")
    cau = _KIEM.get(viec)
    if cau is None:
        raise ValueError("viec_la")
    ten = o.get("ten_vat") or o.get("loai_rac")
    if ten:
        cau = cau + " (vat: %s)" % ten
    qs = {"q": {"type": "noul", "instructions": cau}}
    blk = _khoi("Kiem viec: %s" % viec, imgs)

    def xl(ans):
        p = _so(ans["q"].get("noul"))
        return {"dat": p >= 0.75, "tin_cay": p, "chi_tiet": {"q": p}}
    return blk, qs, xl


_XL = {"/quyet-dinh": _d_quyet_dinh, "/hoi": _d_hoi, "/nhin": _d_nhin, "/kiem": _d_kiem}


async def goi(ai, duong, o, imgs):
    """Giong VBAI._http: tra dict dang may chu {ok, ms, usd, loi?, ...}. Nem OSError/TimeoutError... nhu _http."""
    t0 = _tk()
    f = _XL.get(duong)
    if f is None:
        return {"ok": False, "ms": 0, "usd": 0, "loi": "khong_ho_tro_truc_tiep"}
    if not ai.token:
        return {"ok": False, "ms": 0, "usd": 0, "loi": "thieu_khoa"}
    imgs = imgs if imgs is not None else {}
    if not await _anh(ai, o, imgs):
        return {"ok": False, "ms": 0, "usd": 0, "loi": "cam_loi"}
    try:
        blocks, qs, xl = f(ai, o, imgs)
    except ValueError as e:
        return {"ok": False, "ms": 0, "usd": 0, "loi": str(e)}
    if ai.kt is None:
        ai.kt = _K(HOST, 443, True)
    parts = _than({"model": MODEL, "input": blocks, "questions": qs}, imgs)
    n = 0
    for p in parts:
        n += len(p)
    head = ("POST /v1beta/decisions HTTP/1.1\r\nHost: %s\r\nx-goog-api-key: %s\r\nContent-Type: application/json\r\n"
            "Accept-Encoding: identity\r\nContent-Length: %d\r\nConnection: keep-alive\r\n\r\n" % (HOST, ai.token, n)).encode()
    st, body = await _trao_doi(ai.kt, head, parts, ai.timeout)
    ai.dung_lai = ai.kt.dung_lai
    parts = head = None
    if st != 200:
        return {"ok": False, "ms": 0, "usd": 0, "loi": "gemini_http_%d" % st}
    d = json.loads(bytes(body))
    body = None
    ans = d["answers"]
    kq = xl(ans)
    tok = d.get("usage", {}).get("total_input_tokens", 0)
    kq["ok"] = True
    kq["usd"] = tok * GIA_VAO / 1e6
    kq["ms"] = _td(_tk(), t0)
    return kq
