# ============================================================
# load_db.py  -  NẠP DỮ LIỆU TỪ EXCEL VÀO POSTGRESQL (ĐỢT A)
#
# Việc script này làm, theo thứ tự:
#   1. Đọc file Excel (các sheet Khoa, MonHoc, Chuong, CLO, CauHoi)
#   2. Chuẩn hóa và KIỂM TRA dữ liệu (mã lạ, chương không tồn tại...)
#   3. Làm sạch văn bản và tạo EmbedText cho từng câu
#   4. Sinh vector 1024 chiều bằng BGE-M3
#   5. Ghi tất cả vào PostgreSQL
#
# Cách chạy (trong thư mục backend-python, đã bật .venv):
#   python load_db.py data\NganHangCauHoi_v2.xlsx --chi-kiem-tra
#       -> chỉ kiểm tra file Excel, không sinh vector, không ghi CSDL
#   python load_db.py data\NganHangCauHoi_v2.xlsx
#       -> nạp thật (CSDL phải đang trống, vừa chạy create_tables.sql)
#   python load_db.py data\NganHangCauHoi_v2.xlsx --lam-moi
#       -> XÓA dữ liệu cũ trong các bảng rồi nạp lại
# ============================================================

import sys
import unicodedata

import pandas as pd

from preprocess import clean_text   # hàm làm sạch văn bản (7 bước)

# ---------- Thông số kết nối PostgreSQL trong Docker ----------
KET_NOI_DB = {
    "host": "localhost",
    "port": 5433,
    "dbname": "ngan_hang_cau_hoi",
    "user": "postgres",
    "password": "123456",
}

# ---------- Danh mục cố định ----------
# Tên mức Bloom -> mã (phải khớp bảng MucDoBloom trong create_tables.sql)
MA_BLOOM = {"Nhận biết": 1, "Thông hiểu": 2, "Vận dụng": 3, "Vận dụng cao": 4}
CAC_LOAI_CAU_HOI = ["Trắc nghiệm", "Tự luận"]

# Độ dài tối đa khi sinh vector (câu cha gộp nhiều ý nên để dài hơn)
DO_DAI_TOI_DA = 512


# ============================================================
# CÁC HÀM PHỤ
# ============================================================
def chuan_ten(giatri):
    """Chuẩn hóa một tên ngắn (tên chương, mã...): NFC, gộp khoảng trắng.
    Ô trống thì trả về None."""
    if pd.isna(giatri):
        return None
    chuoi = unicodedata.normalize("NFC", str(giatri))
    chuoi = " ".join(chuoi.split())
    if chuoi == "":
        return None
    return chuoi


def chuan_van_ban(giatri):
    """Chuẩn hóa một đoạn văn dài (nội dung, phương án, đáp án).
    Giữ nguyên xuống dòng, chỉ chuẩn hóa NFC và cắt khoảng trắng hai đầu."""
    if pd.isna(giatri):
        return None
    chuoi = unicodedata.normalize("NFC", str(giatri)).strip()
    if chuoi == "":
        return None
    return chuoi


def chuan_ma(giatri):
    """Mã (MaMonHoc, MaCauHoi, MaKhoa, CLO...): bỏ khoảng trắng, đổi chữ HOA."""
    ket_qua = chuan_ten(giatri)
    if ket_qua is None:
        return None
    return ket_qua.upper()


def doc_so_nguyen(giatri):
    """Đọc một số nguyên từ ô Excel. Ô trống hoặc không phải số thì trả về None."""
    if pd.isna(giatri):
        return None
    try:
        return int(float(str(giatri).strip()))
    except ValueError:
        return None


def tach_danh_sach(giatri, dau_ngan, doi_chu_thuong):
    """Tách một ô chứa nhiều giá trị, ví dụ 'a; b; c' -> ['a', 'b', 'c']."""
    if pd.isna(giatri):
        return []
    ket_qua = []
    for phan in str(giatri).split(dau_ngan):
        phan = chuan_ten(phan)
        if phan is None:
            continue
        if doi_chu_thuong:
            phan = phan.lower()
        if phan not in ket_qua:
            ket_qua.append(phan)
    return ket_qua


# ============================================================
# BƯỚC 1 + 2: ĐỌC EXCEL VÀ KIỂM TRA
# ============================================================
def doc_va_kiem_tra(duong_dan, loai_trung_tuyet_doi=True):
    """Đọc file Excel (đường dẫn hoặc dữ liệu trong bộ nhớ) và kiểm tra.

    loai_trung_tuyet_doi=True : bỏ các câu đơn trùng khớp tuyệt đối trong cùng môn (dùng cho load_db.py)
    loai_trung_tuyet_doi=False: giữ lại tất cả để người dùng tự quyết (dùng cho nhập từ giao diện)

    Trả về một dict gồm:
       khoa, mon, chuong, clo, cau : các danh sách dữ liệu đã chuẩn hóa
       loi      : danh sách lỗi (nếu có lỗi thì KHÔNG nên nạp)
       canh_bao : danh sách cảnh báo (không chặn việc nạp)
    """
    loi = []
    canh_bao = []

    # ----- Đọc toàn bộ sheet, mọi ô đọc dưới dạng chữ -----
    cac_sheet = pd.read_excel(duong_dan, sheet_name=None, dtype=str)

    # Kiểm tra đủ sheet và đủ cột
    can_co = {
        "Khoa": ["MaKhoa", "TenKhoa"],
        "MonHoc": ["MaMonHoc", "TenMonHoc", "MaKhoa", "MoTa"],
        "Chuong": ["MaMonHoc", "TenChuong", "ThuTu"],
        "CLO": ["MaMonHoc", "TenCLO", "MoTa"],
        "CauHoi": ["MaCauHoi", "MaMonHoc", "TenChuong", "ChuongLienQuan", "Bloom", "CLO",
                   "LoaiCauHoi", "MaCauCha", "ThuTuY", "NoiDung",
                   "PhuongAnA", "PhuongAnB", "PhuongAnC", "PhuongAnD", "DapAn", "TuKhoa"],
    }
    for ten_sheet, cac_cot in can_co.items():
        if ten_sheet not in cac_sheet:
            loi.append("Thiếu sheet " + ten_sheet)
            continue
        for cot in cac_cot:
            if cot not in cac_sheet[ten_sheet].columns:
                loi.append("Sheet " + ten_sheet + " thiếu cột " + cot)
    if len(loi) > 0:
        return {"khoa": [], "mon": [], "chuong": [], "clo": [], "cau": [],
                "loi": loi, "canh_bao": canh_bao}

    # ----- Sheet Khoa -----
    danh_sach_khoa = []
    ma_khoa_co = set()
    for so_dong, dong in enumerate(cac_sheet["Khoa"].to_dict("records"), start=2):
        ma_khoa = chuan_ma(dong["MaKhoa"])
        ten_khoa = chuan_ten(dong["TenKhoa"])
        if ma_khoa is None and ten_khoa is None:
            continue
        if ma_khoa is None or ten_khoa is None:
            loi.append("Sheet Khoa, dòng " + str(so_dong) + ": thiếu mã khoa hoặc tên khoa")
            continue
        if ma_khoa in ma_khoa_co:
            loi.append("Sheet Khoa, dòng " + str(so_dong) + ": trùng mã khoa " + ma_khoa)
            continue
        ma_khoa_co.add(ma_khoa)
        danh_sach_khoa.append({"ma_khoa": ma_khoa, "ten_khoa": ten_khoa})

    # ----- Sheet MonHoc -----
    danh_sach_mon = []
    ma_mon_co = set()
    for so_dong, dong in enumerate(cac_sheet["MonHoc"].to_dict("records"), start=2):
        ma_mon = chuan_ma(dong["MaMonHoc"])
        ten_mon = chuan_ten(dong["TenMonHoc"])
        ma_khoa = chuan_ma(dong["MaKhoa"])
        if ma_mon is None and ten_mon is None:
            continue
        if ma_mon is None or ten_mon is None:
            loi.append("Sheet MonHoc, dòng " + str(so_dong) + ": thiếu mã môn hoặc tên môn")
            continue
        if ma_mon in ma_mon_co:
            loi.append("Sheet MonHoc, dòng " + str(so_dong) + ": trùng mã môn " + ma_mon)
            continue
        if ma_khoa not in ma_khoa_co:
            loi.append("Sheet MonHoc, dòng " + str(so_dong) + ": mã khoa '" + str(ma_khoa)
                       + "' không có trong sheet Khoa")
            continue
        ma_mon_co.add(ma_mon)
        danh_sach_mon.append({"ma_mon_hoc": ma_mon, "ten_mon_hoc": ten_mon,
                              "ma_khoa": ma_khoa, "mo_ta": chuan_van_ban(dong["MoTa"])})

    # ----- Sheet Chuong -----
    danh_sach_chuong = []
    chuong_co = set()      # tập các cặp (mã môn, tên chương)
    for so_dong, dong in enumerate(cac_sheet["Chuong"].to_dict("records"), start=2):
        ma_mon = chuan_ma(dong["MaMonHoc"])
        ten_chuong = chuan_ten(dong["TenChuong"])
        if ma_mon is None and ten_chuong is None:
            continue
        if ma_mon not in ma_mon_co:
            loi.append("Sheet Chuong, dòng " + str(so_dong) + ": mã môn '" + str(ma_mon)
                       + "' không có trong sheet MonHoc")
            continue
        if ten_chuong is None:
            loi.append("Sheet Chuong, dòng " + str(so_dong) + ": thiếu tên chương")
            continue
        if (ma_mon, ten_chuong) in chuong_co:
            loi.append("Sheet Chuong, dòng " + str(so_dong) + ": chương bị lặp: " + ten_chuong)
            continue
        thu_tu = doc_so_nguyen(dong["ThuTu"])
        if thu_tu is None:
            thu_tu = len(danh_sach_chuong) + 1
        chuong_co.add((ma_mon, ten_chuong))
        danh_sach_chuong.append({"ma_mon_hoc": ma_mon, "ten_chuong": ten_chuong, "thu_tu": thu_tu})

    # ----- Sheet CLO -----
    danh_sach_clo = []
    clo_co = set()         # tập các cặp (mã môn, tên CLO)
    for so_dong, dong in enumerate(cac_sheet["CLO"].to_dict("records"), start=2):
        ma_mon = chuan_ma(dong["MaMonHoc"])
        ten_clo = chuan_ma(dong["TenCLO"])
        if ma_mon is None and ten_clo is None:
            continue
        if ma_mon not in ma_mon_co:
            loi.append("Sheet CLO, dòng " + str(so_dong) + ": mã môn '" + str(ma_mon)
                       + "' không có trong sheet MonHoc")
            continue
        if ten_clo is None:
            loi.append("Sheet CLO, dòng " + str(so_dong) + ": thiếu tên CLO")
            continue
        if (ma_mon, ten_clo) in clo_co:
            loi.append("Sheet CLO, dòng " + str(so_dong) + ": CLO bị lặp: " + ten_clo)
            continue
        clo_co.add((ma_mon, ten_clo))
        danh_sach_clo.append({"ma_mon_hoc": ma_mon, "ten_clo": ten_clo,
                              "mo_ta": chuan_van_ban(dong["MoTa"])})

    # ----- Sheet CauHoi: đọc từng dòng vào một dict -----
    cac_cau = []
    for so_dong, dong in enumerate(cac_sheet["CauHoi"].to_dict("records"), start=2):
        ma_cau = chuan_ma(dong["MaCauHoi"])
        if ma_cau is None and chuan_van_ban(dong["NoiDung"]) is None:
            continue    # dòng trống hoàn toàn
        cac_cau.append({
            "dong": so_dong,
            "ma_cau_hoi": ma_cau,
            "ma_mon_hoc": chuan_ma(dong["MaMonHoc"]),
            "ten_chuong": chuan_ten(dong["TenChuong"]),
            "chuong_lien_quan": tach_danh_sach(dong["ChuongLienQuan"], ";", False),
            "bloom": chuan_ten(dong["Bloom"]),
            "clo": chuan_ma(dong["CLO"]),
            "loai_cau_hoi": chuan_ten(dong["LoaiCauHoi"]),
            "ma_cau_cha": chuan_ma(dong["MaCauCha"]),
            "thu_tu_y": doc_so_nguyen(dong["ThuTuY"]),
            "thu_tu_y_goc": dong["ThuTuY"],
            "noi_dung": chuan_van_ban(dong["NoiDung"]),
            "phuong_an_a": chuan_van_ban(dong["PhuongAnA"]),
            "phuong_an_b": chuan_van_ban(dong["PhuongAnB"]),
            "phuong_an_c": chuan_van_ban(dong["PhuongAnC"]),
            "phuong_an_d": chuan_van_ban(dong["PhuongAnD"]),
            "dap_an": chuan_van_ban(dong["DapAn"]),
            "tu_khoa": tach_danh_sach(dong["TuKhoa"], ",", True),
        })

    # Tra cứu nhanh một câu theo mã; phát hiện trùng mã câu hỏi
    tra_cau = {}
    for cau in cac_cau:
        if cau["ma_cau_hoi"] is None:
            loi.append("Sheet CauHoi, dòng " + str(cau["dong"]) + ": thiếu mã câu hỏi")
        elif cau["ma_cau_hoi"] in tra_cau:
            loi.append("Sheet CauHoi, dòng " + str(cau["dong"]) + ": trùng mã câu hỏi "
                       + cau["ma_cau_hoi"])
        else:
            tra_cau[cau["ma_cau_hoi"]] = cau

    # ----- Gom các ý con theo câu cha -----
    con_theo_cha = {}
    for cau in cac_cau:
        if cau["ma_cau_cha"] is not None:
            if cau["ma_cau_cha"] not in con_theo_cha:
                con_theo_cha[cau["ma_cau_cha"]] = []
            con_theo_cha[cau["ma_cau_cha"]].append(cau)

    # ----- Câu cha để trống chương, Bloom, CLO thì lấy từ các ý con -----
    for ma_cha, cac_con in con_theo_cha.items():
        if ma_cha not in tra_cau:
            continue    # lỗi này sẽ báo ở bước kiểm tra bên dưới
        cha = tra_cau[ma_cha]
        cac_con.sort(key=lambda x: x["thu_tu_y"] if x["thu_tu_y"] is not None else 999)

        if cha["ten_chuong"] is None:
            for con in cac_con:
                if con["ten_chuong"] is not None:
                    cha["ten_chuong"] = con["ten_chuong"]
                    break

        if cha["bloom"] is None:
            bloom_cao_nhat = None
            for con in cac_con:
                if con["bloom"] in MA_BLOOM:
                    if bloom_cao_nhat is None or MA_BLOOM[con["bloom"]] > MA_BLOOM[bloom_cao_nhat]:
                        bloom_cao_nhat = con["bloom"]
            cha["bloom"] = bloom_cao_nhat

        if cha["clo"] is None:
            for con in cac_con:
                if con["clo"] is not None:
                    cha["clo"] = con["clo"]
                    break

        if cha["ma_mon_hoc"] is None:
            cha["ma_mon_hoc"] = cac_con[0]["ma_mon_hoc"]

    # ----- Kiểm tra từng câu hỏi -----
    for cau in cac_cau:
        tien_to = "Sheet CauHoi, dòng " + str(cau["dong"]) + " (" + str(cau["ma_cau_hoi"]) + "): "

        if cau["ma_mon_hoc"] not in ma_mon_co:
            loi.append(tien_to + "mã môn '" + str(cau["ma_mon_hoc"]) + "' không có trong sheet MonHoc")
            continue    # không kiểm tra tiếp vì thiếu môn

        if cau["noi_dung"] is None:
            loi.append(tien_to + "thiếu nội dung")
        if cau["loai_cau_hoi"] not in CAC_LOAI_CAU_HOI:
            loi.append(tien_to + "loại câu hỏi phải là Trắc nghiệm hoặc Tự luận")
        if cau["bloom"] not in MA_BLOOM:
            loi.append(tien_to + "mức Bloom '" + str(cau["bloom"]) + "' không hợp lệ")
        if (cau["ma_mon_hoc"], cau["ten_chuong"]) not in chuong_co:
            loi.append(tien_to + "chương '" + str(cau["ten_chuong"])
                       + "' không có trong sheet Chuong của môn này")
        if cau["clo"] is not None and (cau["ma_mon_hoc"], cau["clo"]) not in clo_co:
            loi.append(tien_to + "CLO '" + cau["clo"] + "' không có trong sheet CLO của môn này")
        for ten in cau["chuong_lien_quan"]:
            if (cau["ma_mon_hoc"], ten) not in chuong_co:
                loi.append(tien_to + "chương liên quan '" + ten
                           + "' không có trong sheet Chuong của môn này")

        # Kiểm tra quan hệ câu cha, ý con
        if cau["ma_cau_cha"] is not None:
            if cau["ma_cau_cha"] not in tra_cau:
                loi.append(tien_to + "mã câu cha '" + cau["ma_cau_cha"] + "' không tồn tại")
            else:
                cha = tra_cau[cau["ma_cau_cha"]]
                if cha["ma_cau_cha"] is not None:
                    loi.append(tien_to + "câu cha không được là ý con của câu khác")
                if cha["ma_mon_hoc"] != cau["ma_mon_hoc"]:
                    loi.append(tien_to + "ý con và câu cha phải cùng môn")
                if cha["loai_cau_hoi"] != "Tự luận":
                    loi.append(tien_to + "câu cha phải là loại Tự luận")
            if cau["thu_tu_y"] is None:
                loi.append(tien_to + "ý con phải có ThuTuY là số nguyên")
        elif cau["thu_tu_y_goc"] is not None and not pd.isna(cau["thu_tu_y_goc"]):
            loi.append(tien_to + "có ThuTuY nhưng thiếu MaCauCha")

    # Mỗi câu cha không có hai ý trùng thứ tự
    for ma_cha, cac_con in con_theo_cha.items():
        da_thay = set()
        for con in cac_con:
            if con["thu_tu_y"] in da_thay:
                loi.append("Câu cha " + ma_cha + ": có hai ý trùng ThuTuY = " + str(con["thu_tu_y"]))
            da_thay.add(con["thu_tu_y"])

    # ----- Làm sạch văn bản và tạo EmbedText -----
    for cau in cac_cau:
        if cau["noi_dung"] is None:
            cau["embed_text"] = ""
            continue
        van_ban = clean_text(cau["noi_dung"])
        # Câu cha: gộp thêm nội dung các ý con để so sánh cả câu
        if cau["ma_cau_hoi"] in con_theo_cha:
            for con in con_theo_cha[cau["ma_cau_hoi"]]:
                if con["noi_dung"] is not None:
                    van_ban = van_ban + " " + clean_text(con["noi_dung"])
        cau["embed_text"] = van_ban
        if van_ban == "":
            loi.append("Sheet CauHoi, dòng " + str(cau["dong"]) + " (" + str(cau["ma_cau_hoi"])
                       + "): nội dung rỗng sau khi làm sạch")

    # ----- Loại câu đơn trùng khớp tuyệt đối trong cùng môn (giữ câu đầu tiên) -----
    cau_giu_lai = []
    da_thay_noi_dung = {}
    for cau in cac_cau:
        la_cau_don = cau["ma_cau_cha"] is None and cau["ma_cau_hoi"] not in con_theo_cha
        if loai_trung_tuyet_doi and la_cau_don and cau["embed_text"] != "":
            khoa_so_sanh = (cau["ma_mon_hoc"], cau["embed_text"])
            if khoa_so_sanh in da_thay_noi_dung:
                canh_bao.append("Sheet CauHoi, dòng " + str(cau["dong"]) + " (" + str(cau["ma_cau_hoi"])
                                + ") trùng khớp tuyệt đối với " + da_thay_noi_dung[khoa_so_sanh]
                                + ", đã bỏ qua câu này")
                continue
            da_thay_noi_dung[khoa_so_sanh] = str(cau["ma_cau_hoi"])
        cau_giu_lai.append(cau)

    return {"khoa": danh_sach_khoa, "mon": danh_sach_mon, "chuong": danh_sach_chuong,
            "clo": danh_sach_clo, "cau": cau_giu_lai, "loi": loi, "canh_bao": canh_bao}


def in_bao_cao(du_lieu):
    """In kết quả kiểm tra ra màn hình."""
    cac_cau = du_lieu["cau"]
    ma_cha = set()
    for cau in cac_cau:
        if cau["ma_cau_cha"] is not None:
            ma_cha.add(cau["ma_cau_cha"])
    so_y_con = 0
    so_cau_cha = 0
    for cau in cac_cau:
        if cau["ma_cau_cha"] is not None:
            so_y_con = so_y_con + 1
        if cau["ma_cau_hoi"] in ma_cha:
            so_cau_cha = so_cau_cha + 1
    so_cau_don = len(cac_cau) - so_y_con - so_cau_cha

    print("Khoa:", len(du_lieu["khoa"]), "| Môn:", len(du_lieu["mon"]),
          "| Chương:", len(du_lieu["chuong"]), "| CLO:", len(du_lieu["clo"]))
    print("Câu hỏi:", len(cac_cau), "(câu đơn:", so_cau_don, ", câu cha:", so_cau_cha,
          ", ý con:", so_y_con, ")")
    for canh_bao in du_lieu["canh_bao"]:
        print("CẢNH BÁO:", canh_bao)
    for loi in du_lieu["loi"]:
        print("LỖI:", loi)
    if len(du_lieu["loi"]) == 0:
        print("Kiểm tra xong: KHÔNG có lỗi.")
    else:
        print("Có", len(du_lieu["loi"]), "lỗi. Hãy sửa file Excel rồi chạy lại.")


# ============================================================
# BƯỚC 3 + 4: SINH VECTOR
# ============================================================
def sinh_vector(cac_cau):
    """Sinh vector 1024 chiều cho từng câu bằng BGE-M3. Trả về mảng numpy."""
    from FlagEmbedding import BGEM3FlagModel      # nạp muộn để bước kiểm tra chạy nhanh

    print("Đang nạp mô hình BGE-M3, vui lòng đợi...")
    model = BGEM3FlagModel("BAAI/bge-m3", use_fp16=False)

    cac_van_ban = []
    for cau in cac_cau:
        cac_van_ban.append(cau["embed_text"])

    print("Đang sinh vector cho", len(cac_van_ban), "câu...")
    ket_qua = model.encode(cac_van_ban, batch_size=12, max_length=DO_DAI_TOI_DA)
    cac_vector = ket_qua["dense_vecs"]
    if cac_vector.shape[1] != 1024:
        raise ValueError("Vector phải có 1024 chiều, nhận được " + str(cac_vector.shape[1]))
    return cac_vector


# ============================================================
# BƯỚC 5: GHI VÀO POSTGRESQL
# ============================================================
def ghi_vao_csdl(du_lieu, cac_vector, lam_moi):
    import psycopg2
    from pgvector.psycopg2 import register_vector

    ket_noi = psycopg2.connect(**KET_NOI_DB)
    register_vector(ket_noi)
    con_tro = ket_noi.cursor()

    try:
        # ----- Kiểm tra CSDL đã có dữ liệu chưa -----
        con_tro.execute("SELECT COUNT(*) FROM CauHoi")
        so_cau_hien_co = con_tro.fetchone()[0]
        if so_cau_hien_co > 0 and not lam_moi:
            print("CSDL đang có", so_cau_hien_co, "câu hỏi.")
            print("Chạy lại với --lam-moi để xóa dữ liệu cũ rồi nạp lại (đề thi đã lưu cũng bị xóa).")
            ket_noi.rollback()
            return
        if lam_moi:
            con_tro.execute(
                "TRUNCATE ChiTietDeThi, PhanDeThi, DeThi, LichSuKiemTraTrung, "
                "ChuongLienQuan, CauHoi, CLO, Chuong, MonHoc, Khoa RESTART IDENTITY CASCADE"
            )

        # ----- Khoa -----
        for khoa in du_lieu["khoa"]:
            con_tro.execute("INSERT INTO Khoa (MaKhoa, TenKhoa) VALUES (%s, %s)",
                            (khoa["ma_khoa"], khoa["ten_khoa"]))

        # ----- Môn học -----
        for mon in du_lieu["mon"]:
            con_tro.execute(
                "INSERT INTO MonHoc (MaMonHoc, TenMonHoc, MaKhoa, MoTa) VALUES (%s, %s, %s, %s)",
                (mon["ma_mon_hoc"], mon["ten_mon_hoc"], mon["ma_khoa"], mon["mo_ta"]))

        # ----- Chương: lưu lại mã chương CSDL vừa tạo -----
        ma_chuong_csdl = {}     # (mã môn, tên chương) -> MaChuong
        for chuong in du_lieu["chuong"]:
            con_tro.execute(
                "INSERT INTO Chuong (MaMonHoc, TenChuong, ThuTu) VALUES (%s, %s, %s) RETURNING MaChuong",
                (chuong["ma_mon_hoc"], chuong["ten_chuong"], chuong["thu_tu"]))
            ma_chuong_csdl[(chuong["ma_mon_hoc"], chuong["ten_chuong"])] = con_tro.fetchone()[0]

        # ----- CLO: lưu lại mã CLO CSDL vừa tạo -----
        ma_clo_csdl = {}        # (mã môn, tên CLO) -> MaCLO
        for clo in du_lieu["clo"]:
            con_tro.execute(
                "INSERT INTO CLO (MaMonHoc, TenCLO, MoTa) VALUES (%s, %s, %s) RETURNING MaCLO",
                (clo["ma_mon_hoc"], clo["ten_clo"], clo["mo_ta"]))
            ma_clo_csdl[(clo["ma_mon_hoc"], clo["ten_clo"])] = con_tro.fetchone()[0]

        # ----- Câu hỏi: nạp câu cha và câu đơn trước, ý con sau -----
        # (vì ý con tham chiếu tới câu cha nên câu cha phải có trước)
        cau_va_vector = []
        for vi_tri, cau in enumerate(du_lieu["cau"]):
            cau_va_vector.append((cau, cac_vector[vi_tri]))
        thu_tu_nap = [x for x in cau_va_vector if x[0]["ma_cau_cha"] is None] \
                   + [x for x in cau_va_vector if x[0]["ma_cau_cha"] is not None]

        for cau, vector in thu_tu_nap:
            ma_chuong = ma_chuong_csdl[(cau["ma_mon_hoc"], cau["ten_chuong"])]
            ma_muc_do = MA_BLOOM[cau["bloom"]]
            ma_clo = None
            if cau["clo"] is not None:
                ma_clo = ma_clo_csdl[(cau["ma_mon_hoc"], cau["clo"])]
            tu_khoa = cau["tu_khoa"]
            if len(tu_khoa) == 0:
                tu_khoa = None

            con_tro.execute(
                """INSERT INTO CauHoi (MaCauHoi, MaMonHoc, MaChuong, MaMucDo, MaCLO, LoaiCauHoi,
                                       MaCauCha, ThuTuY, NoiDung,
                                       PhuongAnA, PhuongAnB, PhuongAnC, PhuongAnD, DapAn,
                                       TuKhoa, EmbedText, Embedding)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (cau["ma_cau_hoi"], cau["ma_mon_hoc"], ma_chuong, ma_muc_do, ma_clo,
                 cau["loai_cau_hoi"], cau["ma_cau_cha"], cau["thu_tu_y"], cau["noi_dung"],
                 cau["phuong_an_a"], cau["phuong_an_b"], cau["phuong_an_c"], cau["phuong_an_d"],
                 cau["dap_an"], tu_khoa, cau["embed_text"], vector))

            # Chương liên quan (bỏ qua nếu trùng chương chính)
            for ten in cau["chuong_lien_quan"]:
                if ten == cau["ten_chuong"]:
                    continue
                con_tro.execute(
                    "INSERT INTO ChuongLienQuan (MaCauHoi, MaMonHoc, MaChuong) VALUES (%s, %s, %s)",
                    (cau["ma_cau_hoi"], cau["ma_mon_hoc"], ma_chuong_csdl[(cau["ma_mon_hoc"], ten)]))

        ket_noi.commit()

        con_tro.execute("SELECT COUNT(*) FROM CauHoi")
        print("Đã nạp xong. Số câu hỏi trong CSDL:", con_tro.fetchone()[0])
    except Exception as loi:
        ket_noi.rollback()
        print("LỖI khi ghi vào CSDL, đã hủy toàn bộ thay đổi:", loi)
        raise
    finally:
        con_tro.close()
        ket_noi.close()


# ============================================================
# CHƯƠNG TRÌNH CHÍNH
# ============================================================
def main():
    cac_tham_so = []
    for tham_so in sys.argv[1:]:
        if not tham_so.startswith("--"):
            cac_tham_so.append(tham_so)
    duong_dan = cac_tham_so[0] if len(cac_tham_so) > 0 else "data/NganHangCauHoi_v2.xlsx"
    chi_kiem_tra = "--chi-kiem-tra" in sys.argv
    lam_moi = "--lam-moi" in sys.argv

    print("Đọc file:", duong_dan)
    du_lieu = doc_va_kiem_tra(duong_dan)
    in_bao_cao(du_lieu)

    if len(du_lieu["loi"]) > 0:
        sys.exit(1)
    if chi_kiem_tra:
        return

    cac_vector = sinh_vector(du_lieu["cau"])
    ghi_vao_csdl(du_lieu, cac_vector, lam_moi)


if __name__ == "__main__":
    main()
