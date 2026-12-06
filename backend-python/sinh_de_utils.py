# ============================================================
# sinh_de_utils.py
# Các hàm tính toán cho SINH ĐỀ THI (không dùng AI hay cơ sở dữ liệu).
#
# Khái niệm "đơn vị": một đơn vị là một câu đơn, hoặc một câu cha kèm tất cả các ý con.
# Khi chọn câu cho đề, ta chọn theo ĐƠN VỊ, nhưng đếm số câu theo Ý
# (câu đơn tính 1, câu cha có 3 ý tính 3).
# ============================================================

import random

import numpy as np

CAC_BLOOM = ["Nhận biết", "Thông hiểu", "Vận dụng", "Vận dụng cao"]


def chia_so_cau(tong_so_cau, ty_le_bloom):
    """Chia tổng số câu (hoặc ý) theo tỷ lệ các mức Bloom.

    Ví dụ: tong_so_cau = 6, ty_le_bloom = {"Nhận biết": 40, "Thông hiểu": 40, "Vận dụng": 20}
    Kết quả: {"Nhận biết": 2, "Thông hiểu": 3, "Vận dụng": 1}  (cộng lại đúng 6)

    Tỷ lệ không cần cộng lại đúng 100, hàm tự quy về tổng.
    """
    tong_ty_le = sum(ty_le_bloom.values())
    if tong_ty_le <= 0:
        raise ValueError("Tổng tỷ lệ các mức Bloom phải lớn hơn 0")

    so_cau = {}
    phan_du = []
    da_chia = 0

    for ten_bloom, ty_le in ty_le_bloom.items():
        gia_tri = tong_so_cau * ty_le / tong_ty_le      # ví dụ 2.4
        phan_nguyen = int(gia_tri)                      # lấy phần nguyên: 2
        so_cau[ten_bloom] = phan_nguyen
        da_chia = da_chia + phan_nguyen
        phan_du.append((gia_tri - phan_nguyen, ten_bloom))

    # Còn thiếu bao nhiêu thì cộng thêm cho các mức có phần lẻ lớn nhất
    con_thieu = tong_so_cau - da_chia
    phan_du.sort(reverse=True)
    for i in range(con_thieu):
        ten_bloom = phan_du[i][1]
        so_cau[ten_bloom] = so_cau[ten_bloom] + 1

    return so_cau


def tao_don_vi(cac_cau):
    """Gom các dòng câu hỏi thành các đơn vị.

    cac_cau: danh sách dict, mỗi dict có các khóa:
        ma_cau_hoi, ma_cau_cha, thu_tu_y, loai_cau_hoi, bloom, vec ...
    Trả về danh sách đơn vị, mỗi đơn vị có:
        ma_cau_hoi, loai_cau_hoi, cau (dòng câu gốc), cac_y (các ý con theo thứ tự),
        so_y (số ý, câu đơn tính 1), bloom_dem (số ý ở từng mức Bloom), vec
    """
    con_theo_cha = {}
    for cau in cac_cau:
        if cau["ma_cau_cha"] is not None:
            if cau["ma_cau_cha"] not in con_theo_cha:
                con_theo_cha[cau["ma_cau_cha"]] = []
            con_theo_cha[cau["ma_cau_cha"]].append(cau)

    don_vi = []
    for cau in cac_cau:
        if cau["ma_cau_cha"] is not None:
            continue     # ý con đi cùng câu cha, không đứng riêng

        cac_y = con_theo_cha.get(cau["ma_cau_hoi"], [])
        cac_y = sorted(cac_y, key=lambda y: y["thu_tu_y"])

        bloom_dem = {}
        if len(cac_y) == 0:
            bloom_dem[cau["bloom"]] = 1
        else:
            for y in cac_y:
                bloom_dem[y["bloom"]] = bloom_dem.get(y["bloom"], 0) + 1

        so_y = len(cac_y)
        if so_y == 0:
            so_y = 1

        don_vi.append({
            "ma_cau_hoi": cau["ma_cau_hoi"],
            "loai_cau_hoi": cau["loai_cau_hoi"],
            "cau": cau,
            "cac_y": cac_y,
            "so_y": so_y,
            "bloom_dem": bloom_dem,
            "vec": cau["vec"],
        })
    return don_vi


def qua_giong_nhom(vector, cac_vector, nguong):
    """True nếu vector này có cosine >= nguong với một vector bất kỳ trong danh sách."""
    for v in cac_vector:
        if float(np.dot(vector, v)) >= nguong:
            return True
    return False


def chon_mot_lan(ung_vien, muc_tieu, nguong, vec_da_chon, ma_cam, vec_cam):
    """Chọn các đơn vị cho một phần của đề (một lần thử ngẫu nhiên).

    ung_vien     : danh sách đơn vị có thể chọn (đã cùng loại câu hỏi)
    muc_tieu     : {"Nhận biết": 2, ...} số Ý cần ở từng mức Bloom
    nguong       : hai đơn vị có cosine >= nguong thì không cùng vào một đề
    vec_da_chon  : vector các đơn vị đã chọn ở các phần trước của đề
    ma_cam       : tập mã đơn vị KHÔNG được chọn (ví dụ câu đã dùng ở đề trước)
    vec_cam      : vector các câu mà đơn vị chọn không được quá giống (ví dụ câu của đề trước)

    Trả về: (danh_sach_chon, con_thieu) với con_thieu là số Ý còn thiếu ở từng mức.
    """
    con_can = dict(muc_tieu)
    da_chon = []
    cac_vector_da_chon = list(vec_da_chon)

    danh_sach = list(ung_vien)
    random.shuffle(danh_sach)              # xáo trộn để mỗi lần sinh đề ra một đề khác

    for dv in danh_sach:
        if all(so_con == 0 for so_con in con_can.values()):
            break
        if dv["ma_cau_hoi"] in ma_cam:
            continue

        # Đơn vị này không được cần nhiều hơn số Ý còn thiếu ở mỗi mức Bloom
        vua = True
        for ten_bloom, so in dv["bloom_dem"].items():
            if so > con_can.get(ten_bloom, 0):
                vua = False
                break
        if not vua:
            continue

        # Không quá giống câu đã chọn trong đề, và không quá giống câu bị cấm
        if qua_giong_nhom(dv["vec"], cac_vector_da_chon, nguong):
            continue
        if qua_giong_nhom(dv["vec"], vec_cam, nguong):
            continue

        da_chon.append(dv)
        cac_vector_da_chon.append(dv["vec"])
        for ten_bloom, so in dv["bloom_dem"].items():
            con_can[ten_bloom] = con_can[ten_bloom] - so

    return da_chon, con_can


def chon_don_vi(ung_vien, muc_tieu, nguong, vec_da_chon, ma_cam, vec_cam, so_lan_thu=40):
    """Thử chọn nhiều lần ngẫu nhiên, giữ lần thiếu ít Ý nhất.
    (Một lần thử có thể kẹt vì chọn nhầm thứ tự, thử nhiều lần sẽ tránh được.)
    Các tham số và kết quả giống hàm chon_mot_lan."""
    tot_nhat = None
    for _ in range(so_lan_thu):
        da_chon, con_thieu = chon_mot_lan(ung_vien, muc_tieu, nguong, vec_da_chon, ma_cam, vec_cam)
        so_thieu = sum(con_thieu.values())
        if tot_nhat is None or so_thieu < tot_nhat[0]:
            tot_nhat = (so_thieu, da_chon, con_thieu)
        if so_thieu == 0:
            break
    return tot_nhat[1], tot_nhat[2]


def chia_diem(cac_don_vi, tong_diem_phan):
    """Chia điểm của một phần cho các Ý (mỗi Ý điểm bằng nhau).
    Gán vào mỗi đơn vị: dv["diem"] (cả đơn vị) và dv["diem_moi_y"] (một Ý)."""
    tong_y = 0
    for dv in cac_don_vi:
        tong_y = tong_y + dv["so_y"]
    if tong_y == 0:
        return
    diem_moi_y = tong_diem_phan / tong_y
    for dv in cac_don_vi:
        dv["diem_moi_y"] = round(diem_moi_y, 2)
        dv["diem"] = round(diem_moi_y * dv["so_y"], 2)


def do_giong_cao_nhat(cac_vector):
    """Cosine lớn nhất giữa hai vector bất kỳ trong danh sách (để báo cáo)."""
    cao_nhat = 0.0
    for i in range(len(cac_vector)):
        for j in range(i + 1, len(cac_vector)):
            diem = float(np.dot(cac_vector[i], cac_vector[j]))
            if diem > cao_nhat:
                cao_nhat = diem
    return cao_nhat
