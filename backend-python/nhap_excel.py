# ============================================================
# nhap_excel.py
# Các hàm phục vụ NHẬP CÂU HỎI TỪ FILE EXCEL qua giao diện web.
#   - kiem_tra_danh_muc : kiểm tra danh mục trong file có mâu thuẫn với CSDL không
#   - ghi_nhap_vao_csdl : ghi danh mục mới và các câu được chọn vào CSDL,
#                         cấp mã câu hỏi thật (CH + số thứ tự)
# ============================================================

from load_db import MA_BLOOM


def so_ten(ten_1, ten_2):
    """So sánh hai tên, không phân biệt hoa thường, bỏ khoảng trắng hai đầu."""
    return (ten_1 or "").strip().casefold() == (ten_2 or "").strip().casefold()


def kiem_tra_danh_muc(du_lieu, khoa_csdl, mon_csdl):
    """Tìm các chỗ danh mục trong file mâu thuẫn với CSDL.

    khoa_csdl : {MaKhoa: TenKhoa} đang có trong CSDL
    mon_csdl  : {MaMonHoc: (TenMonHoc, MaKhoa)} đang có trong CSDL
    Trả về danh sách lỗi (rỗng nếu không mâu thuẫn).
    """
    loi = []

    ten_khoa_da_co = {}
    for ma, ten in khoa_csdl.items():
        ten_khoa_da_co[ten.strip().casefold()] = ma

    for khoa in du_lieu["khoa"]:
        ten_cu = khoa_csdl.get(khoa["ma_khoa"])
        if ten_cu is not None:
            if not so_ten(ten_cu, khoa["ten_khoa"]):
                loi.append("Khoa " + khoa["ma_khoa"] + " đã có tên '" + ten_cu
                           + "' trong hệ thống, nhưng file ghi '" + khoa["ten_khoa"] + "'")
        else:
            ma_khac = ten_khoa_da_co.get(khoa["ten_khoa"].strip().casefold())
            if ma_khac is not None:
                loi.append("Tên khoa '" + khoa["ten_khoa"] + "' đã dùng cho mã khoa " + ma_khac
                           + " trong hệ thống, file lại ghi mã " + khoa["ma_khoa"])

    for mon in du_lieu["mon"]:
        cu = mon_csdl.get(mon["ma_mon_hoc"])
        if cu is not None:
            if not so_ten(cu[0], mon["ten_mon_hoc"]):
                loi.append("Môn " + mon["ma_mon_hoc"] + " đã có tên '" + cu[0]
                           + "' trong hệ thống, nhưng file ghi '" + mon["ten_mon_hoc"] + "'")
            if cu[1] != mon["ma_khoa"]:
                loi.append("Môn " + mon["ma_mon_hoc"] + " đã thuộc khoa " + cu[1]
                           + " trong hệ thống, nhưng file ghi khoa " + mon["ma_khoa"])
    return loi


def ghi_nhap_vao_csdl(con_tro, du_lieu, cac_vector, ma_tam_duoc_chon):
    """Ghi vào CSDL: danh mục mới + các câu được chọn (kèm ý con của câu cha được chọn).

    du_lieu          : kết quả của load_db.doc_va_kiem_tra
    cac_vector       : vector của từng câu, cùng thứ tự với du_lieu["cau"]
    ma_tam_duoc_chon : các mã tạm (MaCauHoi trong file) của câu đơn hoặc câu cha được chọn
    Trả về danh sách {ma_tam, ma_thuc, la_y_con} theo thứ tự nạp.
    """
    # ----- Danh mục đang có trong CSDL -----
    con_tro.execute("SELECT MaKhoa FROM Khoa")
    khoa_co = set()
    for dong in con_tro.fetchall():
        khoa_co.add(dong[0])

    con_tro.execute("SELECT MaMonHoc FROM MonHoc")
    mon_co = set()
    for dong in con_tro.fetchall():
        mon_co.add(dong[0])

    ma_chuong_csdl = {}     # (mã môn, tên chương) -> MaChuong
    con_tro.execute("SELECT MaChuong, MaMonHoc, TenChuong FROM Chuong")
    for dong in con_tro.fetchall():
        ma_chuong_csdl[(dong[1], dong[2])] = dong[0]

    ma_clo_csdl = {}        # (mã môn, tên CLO) -> MaCLO
    con_tro.execute("SELECT MaCLO, MaMonHoc, TenCLO FROM CLO")
    for dong in con_tro.fetchall():
        ma_clo_csdl[(dong[1], dong[2])] = dong[0]

    # ----- Thêm danh mục mới (mục đã có thì dùng lại) -----
    for khoa in du_lieu["khoa"]:
        if khoa["ma_khoa"] not in khoa_co:
            con_tro.execute("INSERT INTO Khoa (MaKhoa, TenKhoa) VALUES (%s, %s)",
                            (khoa["ma_khoa"], khoa["ten_khoa"]))
            khoa_co.add(khoa["ma_khoa"])

    for mon in du_lieu["mon"]:
        if mon["ma_mon_hoc"] not in mon_co:
            con_tro.execute(
                "INSERT INTO MonHoc (MaMonHoc, TenMonHoc, MaKhoa, MoTa) VALUES (%s, %s, %s, %s)",
                (mon["ma_mon_hoc"], mon["ten_mon_hoc"], mon["ma_khoa"], mon["mo_ta"]))
            mon_co.add(mon["ma_mon_hoc"])

    for chuong in du_lieu["chuong"]:
        khoa_chuong = (chuong["ma_mon_hoc"], chuong["ten_chuong"])
        if khoa_chuong not in ma_chuong_csdl:
            con_tro.execute(
                "INSERT INTO Chuong (MaMonHoc, TenChuong, ThuTu) VALUES (%s, %s, %s) RETURNING MaChuong",
                (chuong["ma_mon_hoc"], chuong["ten_chuong"], chuong["thu_tu"]))
            ma_chuong_csdl[khoa_chuong] = con_tro.fetchone()[0]

    for clo in du_lieu["clo"]:
        khoa_clo = (clo["ma_mon_hoc"], clo["ten_clo"])
        if khoa_clo not in ma_clo_csdl:
            con_tro.execute(
                "INSERT INTO CLO (MaMonHoc, TenCLO, MoTa) VALUES (%s, %s, %s) RETURNING MaCLO",
                (clo["ma_mon_hoc"], clo["ten_clo"], clo["mo_ta"]))
            ma_clo_csdl[khoa_clo] = con_tro.fetchone()[0]

    # ----- Chọn các câu cần nạp: câu được chọn kèm các ý con của nó -----
    cac_cau = du_lieu["cau"]
    chi_so_con_theo_cha = {}
    for vi_tri, cau in enumerate(cac_cau):
        if cau["ma_cau_cha"] is not None:
            if cau["ma_cau_cha"] not in chi_so_con_theo_cha:
                chi_so_con_theo_cha[cau["ma_cau_cha"]] = []
            chi_so_con_theo_cha[cau["ma_cau_cha"]].append(vi_tri)

    # ----- Cấp mã thật: CH + số, nối tiếp số lớn nhất đang có -----
    con_tro.execute(
        "SELECT COALESCE(MAX(CAST(SUBSTRING(MaCauHoi FROM 3) AS INTEGER)), 0) FROM CauHoi")
    so_hien_tai = con_tro.fetchone()[0]

    danh_sach_nap = []      # mỗi phần tử: (vị trí trong file, mã thật, mã cha thật hoặc None)
    ma_thuc_cua_cha = {}
    for vi_tri, cau in enumerate(cac_cau):
        if cau["ma_cau_cha"] is not None:
            continue
        if cau["ma_cau_hoi"] not in ma_tam_duoc_chon:
            continue

        so_hien_tai = so_hien_tai + 1
        ma_thuc = "CH" + str(so_hien_tai).zfill(4)
        ma_thuc_cua_cha[cau["ma_cau_hoi"]] = ma_thuc
        danh_sach_nap.append((vi_tri, ma_thuc, None))

        cac_y = chi_so_con_theo_cha.get(cau["ma_cau_hoi"], [])
        cac_y = sorted(cac_y, key=lambda j: cac_cau[j]["thu_tu_y"])
        for vi_tri_y in cac_y:
            so_hien_tai = so_hien_tai + 1
            danh_sach_nap.append((vi_tri_y, "CH" + str(so_hien_tai).zfill(4), ma_thuc))

    # ----- Ghi từng câu -----
    ket_qua = []
    for vi_tri, ma_thuc, ma_cha_thuc in danh_sach_nap:
        cau = cac_cau[vi_tri]
        ma_chuong = ma_chuong_csdl[(cau["ma_mon_hoc"], cau["ten_chuong"])]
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
            (ma_thuc, cau["ma_mon_hoc"], ma_chuong, MA_BLOOM[cau["bloom"]], ma_clo,
             cau["loai_cau_hoi"], ma_cha_thuc, cau["thu_tu_y"], cau["noi_dung"],
             cau["phuong_an_a"], cau["phuong_an_b"], cau["phuong_an_c"], cau["phuong_an_d"],
             cau["dap_an"], tu_khoa, cau["embed_text"], cac_vector[vi_tri]))

        for ten in cau["chuong_lien_quan"]:
            if ten == cau["ten_chuong"]:
                continue
            con_tro.execute(
                "INSERT INTO ChuongLienQuan (MaCauHoi, MaMonHoc, MaChuong) VALUES (%s, %s, %s) "
                "ON CONFLICT DO NOTHING",
                (ma_thuc, cau["ma_mon_hoc"], ma_chuong_csdl[(cau["ma_mon_hoc"], ten)]))

        ket_qua.append({"ma_tam": cau["ma_cau_hoi"], "ma_thuc": ma_thuc,
                        "la_y_con": ma_cha_thuc is not None, "noi_dung": cau["noi_dung"]})
    return ket_qua
