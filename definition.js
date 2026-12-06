// VISION BOT AI: khối OhStem App gọi máy chủ AI Vision Bot qua thư viện vb_ai.py (async).
// Hợp đồng API: BRIEF-DOT-B.md. Khối gọi AI là khối lệnh (sinh "await ai.xxx(...)"),
// khối đọc kết quả là khối giá trị đọc thuộc tính ai.* (da_chon, tin_cay, loi, ms, tra_loi, dat, thay, goc_do, khoang_cm, ke_hoach).
// Tên khối không nhân hoá: chỉ dùng tiền tố "AI" hoặc "hỏi AI".

const VBAI_COL_KET_NOI = "#1f7a8c";
const VBAI_COL_QUYET_DINH = "#5b4fcf";
const VBAI_COL_NHIN = "#0d9488";
const VBAI_COL_KIEM = "#b45309";
const VBAI_COL_TIM_VAT = "#c2410c";
const VBAI_COL_SA_BAN = "#7c3aed";
const VBAI_COL_LENH = "#be185d";
const VBAI_COL_SU_KIEN = "#4d7c0f";
const VBAI_COL_HOI_CHU = "#475569";

// ---------------------------------------------------------------------------------------------
// Hàm dùng chung
// ---------------------------------------------------------------------------------------------

function vbaiMsg(key) {
  return Blockly.Msg[key] || key;
}

// Tạo khối: opt = {msg, args, colour, out (có thì là khối giá trị, giá trị là kiểu hoặc null), inline, more}
function vbaiDefine(type, opt, generator) {
  Blockly.Blocks[type] = {
    init: function () {
      var j = {
        type: type,
        message0: vbaiMsg(opt.msg),
        args0: opt.args || [],
        colour: opt.colour,
        tooltip: vbaiMsg(opt.msg + "_TIP"),
        helpUrl: "",
        inputsInline: opt.inline !== false
      };
      // các dòng tiếp theo của khối: opt.more = [{msg, args}, ...] (message1, args1, ...)
      var more = opt.more || [];
      for (var m = 0; m < more.length; m++) {
        j["message" + (m + 1)] = vbaiMsg(more[m].msg);
        j["args" + (m + 1)] = more[m].args || [];
      }
      if (Object.prototype.hasOwnProperty.call(opt, "out")) {
        j.output = opt.out;
      } else {
        j.previousStatement = null;
        j.nextStatement = null;
      }
      this.jsonInit(j);
    }
  };
  Blockly.Python[type] = generator;
}

function vbaiVal(name, check) {
  return { type: "input_value", name: name, check: check === undefined ? null : check };
}
function vbaiDrop(name, options) {
  return { type: "field_dropdown", name: name, options: options };
}
function vbaiText(name, text) {
  return { type: "field_input", name: name, text: text };
}

// import + khởi tạo ai (đặt vào definitions_ đúng kiểu app: khoá import_* và init_*)
function vbaiUse() {
  var d = Blockly.Python.definitions_;
  d["import_vb_ai"] = "from vb_ai import VBAI";
  d["init_vb_ai"] = "ai = VBAI()";
}

// ô nhập -> mã Python; trống thì trả giá trị mặc định (undefined: bỏ qua ô)
function vbaiIn(block, name, dflt) {
  var v = Blockly.Python.valueToCode(block, name, Blockly.Python.ORDER_NONE);
  if (!v) {
    return dflt;
  }
  return v;
}

// danh sách [khoá, mã] -> "khoá=mã, ..." bỏ mục có mã undefined
function vbaiKw(pairs) {
  var out = [];
  for (var i = 0; i < pairs.length; i++) {
    if (pairs[i][1] !== undefined) {
      out.push(pairs[i][0] + "=" + pairs[i][1]);
    }
  }
  return out.join(", ");
}

// danh sách [khoá, mã] -> "{'khoá': mã, ...}" bỏ mục có mã undefined
function vbaiDict(pairs) {
  var out = [];
  for (var i = 0; i < pairs.length; i++) {
    if (pairs[i][1] !== undefined) {
      out.push(Blockly.Python.quote_(pairs[i][0]) + ": " + pairs[i][1]);
    }
  }
  return "{" + out.join(", ") + "}";
}

function vbaiCall(method, pairs) {
  vbaiUse();
  return "await ai." + method + "(" + vbaiKw(pairs) + ")\n";
}

function vbaiExpr(code) {
  return [code, Blockly.Python.ORDER_ATOMIC];
}

// hàm phụ chèn vào đầu file (khoá không bắt đầu bằng init_ để app đặt cùng nhóm hàm)
function vbaiHelper(key, code) {
  vbaiUse();
  Blockly.Python.definitions_[key] = code;
}

// Hàm phụ viết bằng lambda: app tự đổi mọi "def" ở mức module thành "async def", làm hàm thường trả về coroutine.
function vbaiHelperCo() {
  vbaiHelper("vbai_fn_co",
    "vbai_co = lambda v, ng=0.5: (v.lower() in ('co', 'có', 'true', 'yes')) if isinstance(v, str) else (isinstance(v, (int, float)) and v >= ng)");
}

var vbaiMauNhin = [
  ["thùng rác", "thung_rac"],
  ["đèn giao thông", "den"],
  ["màu thẻ", "mau_the"],
  ["tên vật", "ten_vat"],
  ["có mặt người", "mat_nguoi"],
  ["nên dừng hay đi", "dung_hay_di"],
  ["vật cản gần", "vat_can_gan"],
  ["khung trống", "trong"]
];

var vbaiKiNangTen = [
  ["đi thẳng (di_thang)", "di_thang"],
  ["xoay (xoay)", "xoay"],
  ["dò line tới ngã tư (do_line_toi_nga_tu)", "do_line_toi_nga_tu"],
  ["rẽ ở ngã tư (re_o_nga_tu)", "re_o_nga_tu"],
  ["mở càng (mo_cang)", "mo_cang"],
  ["đóng càng (dong_cang)", "dong_cang"],
  ["tìm vật (tim_vat)", "tim_vat"],
  ["đọc QR (doc_qr)", "doc_qr"],
  ["đọc màu (doc_mau)", "doc_mau"],
  ["chờ đèn xanh (cho_den_xanh)", "cho_den_xanh"],
  ["hỏi người (hoi_nguoi)", "hoi_nguoi"],
  ["dừng (dung)", "dung"],
  ["từ chối (tu_choi)", "tu_choi"]
];

var vbaiThamSo = [
  ["cm", "cm"],
  ["huong", "huong"],
  ["do", "do"],
  ["k", "k"],
  ["ten", "ten"],
  ["cau_hoi", "cau_hoi"],
  ["ly_do", "ly_do"]
];

// ---------------------------------------------------------------------------------------------
// 1. KẾT NỐI
// ---------------------------------------------------------------------------------------------

vbaiDefine("vbai_wifi", {
  msg: "VBAI_WIFI", colour: VBAI_COL_KET_NOI,
  args: [vbaiVal("SSID", "String"), vbaiVal("MATKHAU", "String")]
}, function (block) {
  vbaiUse();
  return "await ai.ket_noi_wifi(" + vbaiIn(block, "SSID", "''") + ", " + vbaiIn(block, "MATKHAU", "''") + ")\n";
});

vbaiDefine("vbai_cai_dat", {
  msg: "VBAI_CAI_DAT", colour: VBAI_COL_KET_NOI,
  args: [vbaiVal("URL", "String"), vbaiVal("TOKEN", "String"), vbaiVal("CAM_IP", "String"),
    vbaiDrop("CHE_DO", [["máy chủ", "may_chu"], ["trực tiếp (chỉ ở nhà)", "truc_tiep"]])]
}, function (block) {
  vbaiUse();
  var url = vbaiIn(block, "URL", "''");
  var token = vbaiIn(block, "TOKEN", "''");
  var cam = vbaiIn(block, "CAM_IP", undefined);
  var mode = Blockly.Python.quote_(block.getFieldValue("CHE_DO"));
  var extra = vbaiKw([["cam_ip", cam], ["che_do", mode]]);
  return "ai.cai_dat(" + url + ", " + token + ", " + extra + ")\n";
});

vbaiDefine("vbai_chup_truoc", {
  msg: "VBAI_CHUP_TRUOC", colour: VBAI_COL_KET_NOI
}, function (block) {
  vbaiUse();
  return "ai.anh_truoc = await ai.chup()\n";
});

// ---------------------------------------------------------------------------------------------
// 2. QUYẾT ĐỊNH
// ---------------------------------------------------------------------------------------------

vbaiDefine("vbai_tom_tat", {
  msg: "VBAI_TOM_TAT", inline: false, colour: VBAI_COL_QUYET_DINH, out: "String",
  args: [vbaiVal("SIEU_AM", "Number"), vbaiVal("LINE5"), vbaiVal("MAU", "String"), vbaiVal("LOP", "String"),
    vbaiVal("LOP_TIN_CAY", "Number"), vbaiVal("QR", "String"), vbaiVal("NGA_TU", "Number"), vbaiVal("MUC_TIEU", "String")]
}, function (block) {
  vbaiUse();
  var d = vbaiDict([
    ["sieu_am_cm", vbaiIn(block, "SIEU_AM")],
    ["line5", vbaiIn(block, "LINE5")],
    ["mau", vbaiIn(block, "MAU")],
    ["lop", vbaiIn(block, "LOP")],
    ["lop_tin_cay", vbaiIn(block, "LOP_TIN_CAY")],
    ["qr", vbaiIn(block, "QR")],
    ["nga_tu_da_qua", vbaiIn(block, "NGA_TU")],
    ["muc_tieu", vbaiIn(block, "MUC_TIEU")]
  ]);
  return vbaiExpr("(await ai.tom_tat(cam_bien=" + d + "))");
});

vbaiDefine("vbai_lua_chon", {
  msg: "VBAI_LUA_CHON", colour: VBAI_COL_QUYET_DINH, out: null, inline: false,
  args: [vbaiText("ID1", "di_thang"), vbaiText("MT1", "đi thẳng")],
  more: [
    { msg: "VBAI_LUA_CHON_N", args: [vbaiText("ID2", "dung"), vbaiText("MT2", "dừng lại")] },
    { msg: "VBAI_LUA_CHON_N", args: [vbaiText("ID3", "hoi_nguoi"), vbaiText("MT3", "hỏi người")] },
    { msg: "VBAI_LUA_CHON_N", args: [vbaiText("ID4", ""), vbaiText("MT4", "")] }
  ]
}, function (block) {
  var out = [];
  for (var i = 1; i <= 4; i++) {
    var id = (block.getFieldValue("ID" + i) || "").trim();
    var mt = (block.getFieldValue("MT" + i) || "").trim();
    if (id) {
      out.push(Blockly.Python.quote_(id) + ": " + Blockly.Python.quote_(mt));
    }
  }
  return vbaiExpr("{" + out.join(", ") + "}");
});

vbaiDefine("vbai_chon_hanh_dong", {
  msg: "VBAI_CHON_HANH_DONG", inline: false, colour: VBAI_COL_QUYET_DINH,
  args: [vbaiVal("TRANG_THAI", "String"), vbaiVal("LUAT", "String"), vbaiVal("LUA_CHON"), vbaiVal("NGUONG", "Number")]
}, function (block) {
  return vbaiCall("quyet_dinh", [
    ["trang_thai", vbaiIn(block, "TRANG_THAI", "''")],
    ["luat", vbaiIn(block, "LUAT", "''")],
    ["lua_chon", vbaiIn(block, "LUA_CHON", "{}")],
    ["nguong", vbaiIn(block, "NGUONG", "0.7")]
  ]);
});

vbaiDefine("vbai_hoi_co_khong", {
  msg: "VBAI_HOI_CO_KHONG", colour: VBAI_COL_QUYET_DINH,
  args: [vbaiText("TEN", "c1"), vbaiVal("CAU_HOI", "String"), vbaiVal("TRANG_THAI", "String")]
}, function (block) {
  var ten = Blockly.Python.quote_(block.getFieldValue("TEN") || "c1");
  var cau = vbaiDict([["loai", "'noul'"], ["cau_hoi", vbaiIn(block, "CAU_HOI", "''")]]);
  return vbaiCall("hoi", [
    ["trang_thai", vbaiIn(block, "TRANG_THAI", "''")],
    ["cau", "{" + ten + ": " + cau + "}"]
  ]);
});

vbaiDefine("vbai_hoi_chon", {
  msg: "VBAI_HOI_CHON", inline: false, colour: VBAI_COL_QUYET_DINH,
  args: [vbaiText("TEN", "c1"), vbaiVal("CAU_HOI", "String"), vbaiVal("LUA_CHON"), vbaiVal("TRANG_THAI", "String")]
}, function (block) {
  var ten = Blockly.Python.quote_(block.getFieldValue("TEN") || "c1");
  var cau = vbaiDict([["loai", "'choice'"], ["cau_hoi", vbaiIn(block, "CAU_HOI", "''")],
    ["lua_chon", vbaiIn(block, "LUA_CHON", "{}")]]);
  return vbaiCall("hoi", [
    ["trang_thai", vbaiIn(block, "TRANG_THAI", "''")],
    ["cau", "{" + ten + ": " + cau + "}"]
  ]);
});

vbaiDefine("vbai_cham_diem", {
  msg: "VBAI_CHAM_DIEM", inline: false, colour: VBAI_COL_QUYET_DINH,
  args: [vbaiText("TEN", "c1"), vbaiVal("CAU_HOI", "String"), vbaiVal("MUC", "String"), vbaiVal("TRANG_THAI", "String")]
}, function (block) {
  var ten = Blockly.Python.quote_(block.getFieldValue("TEN") || "c1");
  // máy chủ: muc là danh sách mô tả các mức (2 đến 10 mức), mức đầu tương ứng điểm 0
  var muc = vbaiIn(block, "MUC", "'không,có'");
  var cau = vbaiDict([["loai", "'score'"], ["cau_hoi", vbaiIn(block, "CAU_HOI", "''")],
    ["muc", "[s.strip() for s in " + muc + ".split(',')]"]]);
  return vbaiCall("hoi", [
    ["trang_thai", vbaiIn(block, "TRANG_THAI", "''")],
    ["cau", "{" + ten + ": " + cau + "}"]
  ]);
});

// đọc câu trả lời theo tên câu: ai.tra_loi[tên]['gia_tri' | 'tin_cay']
vbaiDefine("vbai_tra_loi_cau", {
  msg: "VBAI_TRA_LOI_CAU", colour: VBAI_COL_QUYET_DINH, out: null,
  args: [vbaiText("TEN", "c1")]
}, function (block) {
  vbaiUse();
  var ten = Blockly.Python.quote_(block.getFieldValue("TEN") || "c1");
  return vbaiExpr("ai.tra_loi.get(" + ten + ", {}).get('gia_tri')");
});

vbaiDefine("vbai_tin_cay_cau", {
  msg: "VBAI_TIN_CAY_CAU", colour: VBAI_COL_QUYET_DINH, out: "Number",
  args: [vbaiText("TEN", "c1")]
}, function (block) {
  vbaiUse();
  var ten = Blockly.Python.quote_(block.getFieldValue("TEN") || "c1");
  return vbaiExpr("ai.tra_loi.get(" + ten + ", {}).get('tin_cay', 0)");
});

vbaiDefine("vbai_cau_la_co", {
  msg: "VBAI_CAU_LA_CO", colour: VBAI_COL_QUYET_DINH, out: "Boolean",
  args: [vbaiText("TEN", "c1"), vbaiVal("NGUONG", "Number")]
}, function (block) {
  vbaiHelperCo();
  var ten = Blockly.Python.quote_(block.getFieldValue("TEN") || "c1");
  var ng = vbaiIn(block, "NGUONG", "0.5");
  return vbaiExpr("vbai_co(ai.tra_loi.get(" + ten + ", {}).get('gia_tri'), " + ng + ")");
});

vbaiDefine("vbai_da_chon", {
  msg: "VBAI_DA_CHON", colour: VBAI_COL_QUYET_DINH, out: "String"
}, function (block) {
  vbaiUse();
  return vbaiExpr("ai.da_chon");
});

vbaiDefine("vbai_tin_cay", {
  msg: "VBAI_TIN_CAY", colour: VBAI_COL_QUYET_DINH, out: "Number"
}, function (block) {
  vbaiUse();
  return vbaiExpr("ai.tin_cay");
});

vbaiDefine("vbai_tu_lam", {
  msg: "VBAI_TU_LAM", colour: VBAI_COL_QUYET_DINH, out: "Boolean",
  args: [vbaiVal("NGUONG", "Number")]
}, function (block) {
  vbaiUse();
  var ng = vbaiIn(block, "NGUONG", "0.7");
  return vbaiExpr("(not ai.loi and ai.da_chon != 'hoi_nguoi' and ai.tin_cay >= " + ng + ")");
});

vbaiDefine("vbai_loi", {
  msg: "VBAI_LOI", colour: VBAI_COL_QUYET_DINH, out: "Boolean"
}, function (block) {
  vbaiUse();
  return vbaiExpr("bool(ai.loi)");
});

vbaiDefine("vbai_loi_noi_dung", {
  msg: "VBAI_LOI_NOI_DUNG", colour: VBAI_COL_QUYET_DINH, out: "String"
}, function (block) {
  vbaiUse();
  return vbaiExpr("str(ai.loi or '')");
});

vbaiDefine("vbai_thoi_gian", {
  msg: "VBAI_THOI_GIAN", colour: VBAI_COL_QUYET_DINH, out: "Number"
}, function (block) {
  vbaiUse();
  return vbaiExpr("ai.ms");
});

// ---------------------------------------------------------------------------------------------
// 3. NHÌN
// ---------------------------------------------------------------------------------------------

vbaiDefine("vbai_nhin_mau", {
  msg: "VBAI_NHIN_MAU", colour: VBAI_COL_NHIN,
  args: [vbaiDrop("MAU", vbaiMauNhin)]
}, function (block) {
  var mau = Blockly.Python.quote_(block.getFieldValue("MAU"));
  return vbaiCall("nhin", [["hoi", "[" + mau + "]"]]);
});

vbaiDefine("vbai_nhin_cau", {
  msg: "VBAI_NHIN_CAU", colour: VBAI_COL_NHIN,
  args: [vbaiText("TEN", "c1"), vbaiVal("CAU_HOI", "String")]
}, function (block) {
  var ten = Blockly.Python.quote_(block.getFieldValue("TEN") || "c1");
  var cau = vbaiDict([["loai", "'noul'"], ["cau_hoi", vbaiIn(block, "CAU_HOI", "''")]]);
  return vbaiCall("nhin", [["cau", "{" + ten + ": " + cau + "}"]]);
});

vbaiDefine("vbai_ket_qua_nhin", {
  msg: "VBAI_KET_QUA_NHIN", colour: VBAI_COL_NHIN, out: null,
  args: [vbaiDrop("MAU", vbaiMauNhin)]
}, function (block) {
  vbaiUse();
  var mau = Blockly.Python.quote_(block.getFieldValue("MAU"));
  return vbaiExpr("ai.tra_loi.get(" + mau + ", {}).get('gia_tri', '')");
});

vbaiDefine("vbai_tin_cay_nhin", {
  msg: "VBAI_TIN_CAY_NHIN", colour: VBAI_COL_NHIN, out: "Number",
  args: [vbaiDrop("MAU", vbaiMauNhin)]
}, function (block) {
  vbaiUse();
  var mau = Blockly.Python.quote_(block.getFieldValue("MAU"));
  return vbaiExpr("ai.tra_loi.get(" + mau + ", {}).get('tin_cay', 0)");
});

vbaiDefine("vbai_nhin_la", {
  msg: "VBAI_NHIN_LA", colour: VBAI_COL_NHIN, out: "Boolean",
  args: [vbaiDrop("MAU", vbaiMauNhin), vbaiVal("GIA_TRI", "String")]
}, function (block) {
  vbaiUse();
  var mau = Blockly.Python.quote_(block.getFieldValue("MAU"));
  var gt = vbaiIn(block, "GIA_TRI", "''");
  return vbaiExpr("(str(ai.tra_loi.get(" + mau + ", {}).get('gia_tri', '')) == " + gt + ")");
});

vbaiDefine("vbai_co_mat_nguoi", {
  msg: "VBAI_CO_MAT_NGUOI", colour: VBAI_COL_NHIN, out: "Boolean"
}, function (block) {
  vbaiHelperCo();
  return vbaiExpr("vbai_co(ai.tra_loi.get('mat_nguoi', {}).get('gia_tri'))");
});

// ---------------------------------------------------------------------------------------------
// 4. KIỂM VIỆC
// ---------------------------------------------------------------------------------------------

vbaiDefine("vbai_kiem", {
  msg: "VBAI_KIEM", colour: VBAI_COL_KIEM,
  args: [vbaiDrop("VIEC", [["đã tới vật", "toi_vat"], ["vật nằm giữa hai càng", "giua_cang"],
    ["đã dừng đúng trước đèn đỏ", "dung_truoc_den"]]), vbaiVal("TEN_VAT", "String")]
}, function (block) {
  var viec = Blockly.Python.quote_(block.getFieldValue("VIEC"));
  return vbaiCall("kiem", [["viec", viec], ["ten_vat", vbaiIn(block, "TEN_VAT", undefined)]]);
});

vbaiDefine("vbai_kiem_vao_thung", {
  msg: "VBAI_KIEM_VAO_THUNG", colour: VBAI_COL_KIEM,
  args: [vbaiVal("TEN_VAT", "String"), vbaiDrop("LOAI_RAC", [["hữu cơ", "huu_co"], ["tái chế", "tai_che"], ["khác", "khac"]])]
}, function (block) {
  var loai = Blockly.Python.quote_(block.getFieldValue("LOAI_RAC"));
  return vbaiCall("kiem", [
    ["viec", "'vao_thung'"],
    ["ten_vat", vbaiIn(block, "TEN_VAT", undefined)],
    ["loai_rac", loai],
    ["anh_truoc", "getattr(ai, 'anh_truoc', None)"]
  ]);
});

vbaiDefine("vbai_viec_dat", {
  msg: "VBAI_VIEC_DAT", colour: VBAI_COL_KIEM, out: "Boolean"
}, function (block) {
  vbaiUse();
  return vbaiExpr("bool(ai.dat)");
});

// ---------------------------------------------------------------------------------------------
// 5. TÌM VÀ TỚI VẬT
// ---------------------------------------------------------------------------------------------

vbaiDefine("vbai_tim_vat", {
  msg: "VBAI_TIM_VAT", colour: VBAI_COL_TIM_VAT,
  args: [vbaiVal("TEN", "String")]
}, function (block) {
  return vbaiCall("tim_vat", [["ten", vbaiIn(block, "TEN", "''")]]);
});

vbaiDefine("vbai_thay_vat", {
  msg: "VBAI_THAY_VAT", colour: VBAI_COL_TIM_VAT, out: "Boolean"
}, function (block) {
  vbaiUse();
  return vbaiExpr("bool(ai.thay)");
});

vbaiDefine("vbai_goc_vat", {
  msg: "VBAI_GOC_VAT", colour: VBAI_COL_TIM_VAT, out: "Number"
}, function (block) {
  vbaiUse();
  return vbaiExpr("ai.goc_do");
});

vbaiDefine("vbai_khoang_cach_vat", {
  msg: "VBAI_KHOANG_CACH_VAT", colour: VBAI_COL_TIM_VAT, out: "Number"
}, function (block) {
  vbaiUse();
  return vbaiExpr("ai.khoang_cm");
});

vbaiDefine("vbai_gan_vat", {
  msg: "VBAI_GAN_VAT", colour: VBAI_COL_TIM_VAT, out: "Boolean",
  args: [vbaiVal("CM", "Number")]
}, function (block) {
  vbaiUse();
  var cm = vbaiIn(block, "CM", "12");
  return vbaiExpr("(bool(ai.thay) and (ai.khoang_cm or 0) <= " + cm + ")");
});

// Lái tới vật: dùng khối xoay và tiến của VISION BOT (visionbot.turn_left_degree, turn_right_degree, forward_for).
// Tối đa 5 bước. Dừng khi ai.loi, khi mất vật, hoặc khi đã tới khoảng cách dừng. Cần khối khởi tạo động cơ encoder
// và khối khởi tạo cảm biến góc của VISION BOT trong chương trình.
vbaiDefine("vbai_lai_toi_vat", {
  msg: "VBAI_LAI_TOI_VAT", colour: VBAI_COL_TIM_VAT,
  args: [vbaiVal("TEN", "String"), vbaiVal("DUNG_CACH", "Number"), vbaiVal("TOC_DO", "Number")]
}, function (block) {
  vbaiUse();
  var ten = vbaiIn(block, "TEN", "''");
  var dung = vbaiIn(block, "DUNG_CACH", "12");
  var toc = vbaiIn(block, "TOC_DO", "40");
  var I = Blockly.Python.INDENT;
  var L = [];
  L.push("for vbai_buoc in range(5):");
  L.push(I + "await ai.tim_vat(ten=" + ten + ")");
  L.push(I + "if ai.loi or not ai.thay:");
  L.push(I + I + "break");
  L.push(I + "vbai_goc = ai.goc_do or 0");
  L.push(I + "vbai_cach = ai.khoang_cm or 0");
  L.push(I + "if abs(vbai_goc) >= 4:");
  L.push(I + I + "if vbai_goc > 0:");
  L.push(I + I + I + "await visionbot.turn_left_degree(" + toc + ", min(abs(vbai_goc), 90))");
  L.push(I + I + "else:");
  L.push(I + I + I + "await visionbot.turn_right_degree(" + toc + ", min(abs(vbai_goc), 90))");
  L.push(I + "if vbai_cach <= " + dung + ":");
  L.push(I + I + "break");
  L.push(I + "await visionbot.forward_for(" + toc + ", min(vbai_cach - " + dung + ", 20), unit=CM, then=STOP)");
  return L.join("\n") + "\n";
});

// ---------------------------------------------------------------------------------------------
// 6. SA BÀN
// ---------------------------------------------------------------------------------------------

vbaiDefine("vbai_tim_sa_ban", {
  msg: "VBAI_TIM_SA_BAN", colour: VBAI_COL_SA_BAN,
  args: [vbaiVal("TEN", "String"), { type: "field_checkbox", name: "PHANG", checked: false }]
}, function (block) {
  var phang = block.getFieldValue("PHANG") === "TRUE" ? "True" : "False";
  return vbaiCall("tim_vat_sa_ban", [["ten", vbaiIn(block, "TEN", "''")], ["phang", phang]]);
});

vbaiDefine("vbai_tim_sa_ban_rac", {
  msg: "VBAI_TIM_SA_BAN_RAC", colour: VBAI_COL_SA_BAN,
  args: [vbaiDrop("LOAI_RAC", [["hữu cơ", "huu_co"], ["tái chế", "tai_che"], ["khác", "khac"]])]
}, function (block) {
  var loai = Blockly.Python.quote_(block.getFieldValue("LOAI_RAC"));
  return vbaiCall("tim_vat_sa_ban", [["loai_rac", loai]]);
});

vbaiDefine("vbai_sa_ban_so_vat", {
  msg: "VBAI_SA_BAN_SO_VAT", colour: VBAI_COL_SA_BAN, out: "Number"
}, function (block) {
  vbaiUse();
  return vbaiExpr("len(ai.vat)");
});

vbaiDefine("vbai_sa_ban_vat", {
  msg: "VBAI_SA_BAN_VAT", colour: VBAI_COL_SA_BAN, out: null,
  args: [vbaiDrop("KHOA", [["x (cm)", "x_cm"], ["y (cm)", "y_cm"], ["độ tin cậy", "tin_cay"], ["tên", "ten"]]),
    vbaiVal("THU_TU", "Number")]
}, function (block) {
  vbaiHelper("vbai_fn_vat",
    "vbai_vat = lambda i, khoa: (ai.vat[int(i) - 1].get(khoa, 0) if 0 < int(i) <= len(ai.vat) else 0)");
  var khoa = Blockly.Python.quote_(block.getFieldValue("KHOA"));
  return vbaiExpr("vbai_vat(" + vbaiIn(block, "THU_TU", "1") + ", " + khoa + ")");
});

vbaiDefine("vbai_lenh_drive", {
  msg: "VBAI_LENH_DRIVE", colour: VBAI_COL_SA_BAN, out: "String"
}, function (block) {
  vbaiUse();
  return vbaiExpr("str(ai.lenh_drive or '')");
});

// ---------------------------------------------------------------------------------------------
// 7. LỆNH BẰNG LỜI
// ---------------------------------------------------------------------------------------------

vbaiDefine("vbai_lenh", {
  msg: "VBAI_LENH", colour: VBAI_COL_LENH,
  args: [vbaiVal("CAU", "String"), vbaiVal("BAN_DO", "String")]
}, function (block) {
  return "ai.kq_ke_hoach = ''\n" +
    vbaiCall("lenh", [["cau", vbaiIn(block, "CAU", "''")], ["ban_do", vbaiIn(block, "BAN_DO", undefined)]]);
});

// chay_ke_hoach tra 'xong' | 'dung_khan' | 'hoi_nguoi' | 'tu_choi' | 'ke_hoach_sai'; khối giữ lại ở ai.kq_ke_hoach
vbaiDefine("vbai_chay_ke_hoach", {
  msg: "VBAI_CHAY_KE_HOACH", colour: VBAI_COL_LENH
}, function (block) {
  vbaiUse();
  Blockly.Python.definitions_["init_vbai_ki_nang"] = "vbai_ki_nang = {}";
  return "ai.kq_ke_hoach = await ai.chay_ke_hoach(ai.ke_hoach, vbai_ki_nang)\n";
});

vbaiDefine("vbai_ket_qua_ke_hoach", {
  msg: "VBAI_KET_QUA_KE_HOACH", colour: VBAI_COL_LENH, out: "String"
}, function (block) {
  vbaiUse();
  return vbaiExpr("str(getattr(ai, 'kq_ke_hoach', ''))");
});

vbaiDefine("vbai_thuc_hien_lenh", {
  msg: "VBAI_THUC_HIEN_LENH", colour: VBAI_COL_LENH,
  args: [vbaiVal("CAU", "String"), vbaiVal("BAN_DO", "String")]
}, function (block) {
  vbaiUse();
  Blockly.Python.definitions_["init_vbai_ki_nang"] = "vbai_ki_nang = {}";
  var I = Blockly.Python.INDENT;
  var code = "ai.kq_ke_hoach = ''\n";
  code += vbaiCall("lenh", [["cau", vbaiIn(block, "CAU", "''")], ["ban_do", vbaiIn(block, "BAN_DO", undefined)]]);
  code += "if ai.ke_hoach and not ai.loi:\n";
  code += I + "ai.kq_ke_hoach = await ai.chay_ke_hoach(ai.ke_hoach, vbai_ki_nang)\n";
  return code;
});

// Đăng kí kĩ năng: thân khối thành một hàm async đặt vào vbai_ki_nang[tên].
// Bộ chạy kế hoạch gọi hàm với tham số của bước (đưa dạng từ điển hoặc đối số tên, nhận cả hai).
vbaiDefine("vbai_dang_ki_ki_nang", {
  msg: "VBAI_DANG_KI_KI_NANG", colour: VBAI_COL_LENH, inline: true,
  args: [vbaiDrop("TEN", vbaiKiNangTen)],
  more: [{ msg: "VBAI_DANG_KI_KI_NANG_1", args: [{ type: "input_statement", name: "DO" }] }]
}, function (block) {
  vbaiUse();
  Blockly.Python.definitions_["init_vbai_ki_nang"] = "vbai_ki_nang = {}";
  var ten = block.getFieldValue("TEN");
  var I = Blockly.Python.INDENT;
  var names = [];
  var used = Blockly.Variables.allUsedVarModels(block.workspace) || [];
  for (var i = 0; i < used.length; i++) {
    names.push(Blockly.Python.nameDB_.getName(used[i].name, Blockly.Names.NameType.VARIABLE));
  }
  var body = Blockly.Python.statementToCode(block, "DO") || Blockly.Python.PASS;
  var code = "async def vbai_kn_" + ten + "(vbai_ts=None, **vbai_kw):\n";
  if (names.length) {
    code += I + "global " + names.join(", ") + "\n";
  }
  code += I + "vbai_ts = dict(vbai_ts or {})\n";
  code += I + "vbai_ts.update(vbai_kw)\n";
  code += body;
  Blockly.Python.definitions_["vbai_kn_" + ten] = code;
  // app đặt nhóm init_* sau các hàm: dòng gán phải nằm ở đây thì vbai_ki_nang đã tồn tại
  Blockly.Python.definitions_["init_vbai_kn_" + ten] = "vbai_ki_nang[" + Blockly.Python.quote_(ten) + "] = vbai_kn_" + ten;
  return "";
});

vbaiDefine("vbai_tham_so", {
  msg: "VBAI_THAM_SO", colour: VBAI_COL_LENH, out: null,
  args: [vbaiDrop("TEN", vbaiThamSo)]
}, function (block) {
  var ten = Blockly.Python.quote_(block.getFieldValue("TEN"));
  return vbaiExpr("vbai_ts.get(" + ten + ")");
});

vbaiDefine("vbai_ki_nang_loi", {
  msg: "VBAI_KI_NANG_LOI", colour: VBAI_COL_LENH,
  args: [vbaiVal("LOI", "String")]
}, function (block) {
  return "raise Exception(" + vbaiIn(block, "LOI", "'loi'") + ")\n";
});

vbaiDefine("vbai_so_buoc", {
  msg: "VBAI_SO_BUOC", colour: VBAI_COL_LENH, out: "Number"
}, function (block) {
  vbaiUse();
  return vbaiExpr("len(ai.ke_hoach or [])");
});

vbaiDefine("vbai_hoi_lai", {
  msg: "VBAI_HOI_LAI", colour: VBAI_COL_LENH, out: "String",
  args: [vbaiDrop("LOAI", [["câu AI hỏi lại", "hoi_lai"], ["lí do AI từ chối", "tu_choi"]])]
}, function (block) {
  vbaiUse();
  var loai = Blockly.Python.quote_(block.getFieldValue("LOAI"));
  return vbaiExpr("str(ai." + block.getFieldValue("LOAI") + " or '')");
});

vbaiDefine("vbai_can_hoi_nguoi", {
  msg: "VBAI_CAN_HOI_NGUOI", colour: VBAI_COL_LENH, out: "Boolean"
}, function (block) {
  vbaiUse();
  return vbaiExpr("(ai.da_chon == 'hoi_nguoi' or bool(ai.loi) or bool(ai.hoi_lai) or bool(ai.tu_choi) or " +
    "getattr(ai, 'kq_ke_hoach', '') in ('hoi_nguoi', 'tu_choi', 'ke_hoach_sai'))");
});

vbaiDefine("vbai_buoc_ke", {
  msg: "VBAI_BUOC_KE", colour: VBAI_COL_LENH,
  args: [vbaiVal("TRANG_THAI", "String"), vbaiVal("KI_NANG", "String")]
}, function (block) {
  var ds = vbaiIn(block, "KI_NANG", "''");
  return vbaiCall("buoc_ke", [
    ["trang_thai", vbaiIn(block, "TRANG_THAI", "''")],
    ["lua_chon", "[s.strip() for s in " + ds + ".split(',')]"]
  ]);
});

vbaiDefine("vbai_bao_loi", {
  msg: "VBAI_BAO_LOI", inline: false, colour: VBAI_COL_LENH,
  args: [vbaiVal("BUOC", "Number"), vbaiVal("LOI", "String"), vbaiVal("SO_LAN", "Number"), vbaiVal("TRANG_THAI", "String")]
}, function (block) {
  return vbaiCall("bao_loi", [
    ["ke_hoach", "ai.ke_hoach"],
    ["buoc", vbaiIn(block, "BUOC", "0")],
    ["loi", vbaiIn(block, "LOI", "''")],
    ["trang_thai", vbaiIn(block, "TRANG_THAI", "''")],
    ["so_lan_loi", vbaiIn(block, "SO_LAN", "1")]
  ]);
});

// ---------------------------------------------------------------------------------------------
// 8. SỰ KIỆN
// ---------------------------------------------------------------------------------------------

var vbaiSuKien = [
  ["đèn đỏ", "den_do"],
  ["đèn xanh", "den_xanh"],
  ["vật mới", "vat_moi"],
  ["vật lại gần", "vat_gan"],
  ["vật ở giữa", "vat_giua"],
  ["hết vạch", "het_vach"],
  ["ngã rẽ", "nga_re"]
];

vbaiDefine("vbai_su_kien", {
  msg: "VBAI_SU_KIEN", colour: VBAI_COL_SU_KIEN,
  args: [vbaiDrop("SU_KIEN", vbaiSuKien)]
}, function (block) {
  var sk = Blockly.Python.quote_(block.getFieldValue("SU_KIEN"));
  return vbaiCall("su_kien", [["su_kien", sk]]);
});

vbaiDefine("vbai_su_kien_tu_do", {
  msg: "VBAI_SU_KIEN_TU_DO", colour: VBAI_COL_SU_KIEN,
  args: [vbaiVal("MO_TA", "String")]
}, function (block) {
  return vbaiCall("su_kien", [["su_kien", vbaiIn(block, "MO_TA", "''")]]);
});

vbaiDefine("vbai_su_kien_xay_ra", {
  msg: "VBAI_SU_KIEN_XAY_RA", colour: VBAI_COL_SU_KIEN, out: "Boolean"
}, function (block) {
  vbaiUse();
  return vbaiExpr("bool(ai.xay_ra)");
});

// chờ sự kiện: hỏi mỗi giây, tối đa N giây, dừng khi sự kiện xảy ra hoặc khi ai.loi
vbaiDefine("vbai_cho_su_kien", {
  msg: "VBAI_CHO_SU_KIEN", colour: VBAI_COL_SU_KIEN,
  args: [vbaiDrop("SU_KIEN", vbaiSuKien), vbaiVal("GIAY", "Number")]
}, function (block) {
  vbaiUse();
  var sk = Blockly.Python.quote_(block.getFieldValue("SU_KIEN"));
  var giay = vbaiIn(block, "GIAY", "10");
  var I = Blockly.Python.INDENT;
  var L = [];
  L.push("for vbai_lan in range(int(" + giay + ")):");
  L.push(I + "await ai.su_kien(su_kien=" + sk + ")");
  L.push(I + "if ai.loi or ai.xay_ra:");
  L.push(I + I + "break");
  L.push(I + "await asleep_ms(1000)");
  return L.join("\n") + "\n";
});

// ---------------------------------------------------------------------------------------------
// 9. HỎI CHỮ
// ---------------------------------------------------------------------------------------------

vbaiDefine("vbai_hoi_chu", {
  msg: "VBAI_HOI_CHU", colour: VBAI_COL_HOI_CHU,
  args: [vbaiVal("CAU_HOI", "String"), vbaiVal("TOI_DA", "Number"), vbaiVal("TRANG_THAI", "String")]
}, function (block) {
  return vbaiCall("hoi_chu", [
    ["cau_hoi", vbaiIn(block, "CAU_HOI", "''")],
    ["trang_thai", vbaiIn(block, "TRANG_THAI", undefined)],
    ["toi_da_chu", vbaiIn(block, "TOI_DA", "30")]
  ]);
});

vbaiDefine("vbai_cau_tra_loi_chu", {
  msg: "VBAI_CAU_TRA_LOI_CHU", colour: VBAI_COL_HOI_CHU, out: "String"
}, function (block) {
  vbaiHelper("vbai_fn_chu",
    "vbai_chu = lambda: str(ai.chu or '')");
  return vbaiExpr("vbai_chu()");
});
