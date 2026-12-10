# ============================================================
# api.py  -  Tầng xử lý AI (FastAPI) cho Java web gọi   (ĐỢT B)
#
#   GET  /suc-khoe             : kiểm tra API còn sống không
#   GET  /danh-muc             : khoa, môn, chương, CLO, Bloom (cho các ô chọn)
#   POST /kiem-tra-trung       : STS - kiểm tra câu mới có trùng câu trong kho không
#   POST /tim-kiem-ngu-nghia   : STR - tìm câu hỏi theo NGHĨA, có bộ lọc
#   POST /them-cau-hoi         : lưu câu hỏi mới (câu đơn hoặc câu nhiều ý) kèm vector
#   POST /sinh-de              : sinh đề thi (1 hoặc 2 phần), tránh trùng đề trước, lưu đề
#   POST /nhap-excel/kiem-tra  : đọc file Excel, kiểm tra lỗi, so trùng từng câu (chưa ghi CSDL)
#   POST /nhap-excel/nap       : ghi các câu giảng viên đã chọn vào CSDL
#
# Chạy (trong thư mục backend-python):
#   python -m uvicorn api:app --port 8000
# Thử trên trình duyệt:  http://localhost:8000/docs
# ============================================================

import base64
import io
import time
import uuid
from typing import Optional, List, Dict

import numpy as np
import psycopg2
from pgvector.psycopg2 import register_vector
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from FlagEmbedding import BGEM3FlagModel

from preprocess import clean_text
from load_db import doc_va_kiem_tra
from nhap_excel import kiem_tra_danh_muc, ghi_nhap_vao_csdl
from sinh_de_utils import (CAC_BLOOM, chia_so_cau, tao_don_vi, chon_don_vi, chia_diem,
                           qua_giong_nhom, do_giong_cao_nhat)
from trung_utils import (CAC_MUC_DO, tinh_diem_lien_quan, NGUONG_DAP_AN, xac_dinh_muc_do,
                         lay_noi_dung_dap_an, la_dap_an_ngan, so_sanh_dap_an_ngan)

# ---------- Danh mục cố định ----------
MA_BLOOM = {"Nhận biết": 1, "Thông hiểu": 2, "Vận dụng": 3, "Vận dụng cao": 4}
CAC_LOAI_CAU_HOI = ["Trắc nghiệm", "Tự luận"]

# Số câu lấy ở bước lọc thô của tìm kiếm ngữ nghĩa (rồi xếp hạng lại bằng Total_Score)
SO_KET_QUA_THO = 50

# Độ dài tối đa khi sinh vector (giống load_db.py)
DO_DAI_TOI_DA = 512

# ---------- Khởi động: nạp mô hình MỘT LẦN duy nhất ----------
print("Đang nạp mô hình BGE-M3...")
model = BGEM3FlagModel("BAAI/bge-m3", use_fp16=False)

app = FastAPI(title="API Ngân hàng câu hỏi thông minh")


# ============================================================
# CÁC HÀM DÙNG CHUNG
# ============================================================
def vector_thanh_mang(gia_tri):
    """Đổi cột vector đọc từ PostgreSQL (đối tượng Vector hoặc mảng) thành mảng numpy float32."""
    if hasattr(gia_tri, "to_numpy"):
        gia_tri = gia_tri.to_numpy()
    elif hasattr(gia_tri, "to_list"):
        gia_tri = gia_tri.to_list()
    return np.asarray(gia_tri, dtype=np.float32)

def mo_ket_noi():
    """Mở kết nối tới PostgreSQL trong Docker (cổng 5433)."""
    ket_noi = psycopg2.connect(
        host="localhost", port=5433,
        dbname="ngan_hang_cau_hoi", user="postgres", password="123456",
    )
    register_vector(ket_noi)
    return ket_noi


def tao_vector(van_ban_da_sach):
    """Đổi một đoạn văn bản (đã làm sạch) thành vector 1024 số."""
    ket_qua = model.encode([van_ban_da_sach], max_length=DO_DAI_TOI_DA)
    return ket_qua["dense_vecs"][0]


def gon(van_ban):
    """Bỏ khoảng trắng thừa. Trả về None nếu chuỗi trống."""
    if van_ban is None:
        return None
    ket_qua = " ".join(str(van_ban).split())
    if ket_qua == "":
        return None
    return ket_qua


def so_sanh_dap_an(dap_an_moi, dap_an_kho):
    """Điểm giống nhau của hai đáp án (0 đến 1); None nếu một trong hai bị trống."""
    if dap_an_moi == "" or dap_an_kho == "":
        return None

    # Đáp án ngắn: so sánh bằng chữ
    if la_dap_an_ngan(dap_an_moi) and la_dap_an_ngan(dap_an_kho):
        return so_sanh_dap_an_ngan(dap_an_moi, dap_an_kho)

    # Đáp án dài: so sánh bằng vector
    ket_qua = model.encode([clean_text(dap_an_moi), clean_text(dap_an_kho)],
                           max_length=DO_DAI_TOI_DA)
    cac_vector = ket_qua["dense_vecs"]
    return float(np.dot(cac_vector[0], cac_vector[1]))


def tim_cau_giong(con_tro, vector, cac_dieu_kien, tham_so, so_ket_qua):
    """Tìm các câu trong kho có vector gần nhất với `vector`.

    cac_dieu_kien : danh sách điều kiện SQL (ví dụ "c.MaMonHoc = %(mon)s")
    tham_so       : dict giá trị cho các chỗ trống trong điều kiện
    Trả về danh sách dict, mỗi dict là một câu hỏi, đã sắp xếp từ giống nhất.
    """
    dieu_kien_sql = "WHERE c.TrangThai = TRUE"
    for dieu_kien in cac_dieu_kien:
        dieu_kien_sql = dieu_kien_sql + " AND " + dieu_kien

    cau_sql = f"""
        SELECT c.MaCauHoi AS ma_cau_hoi, c.MaMonHoc AS ma_mon_hoc, m.TenMonHoc AS ten_mon_hoc,
               ch.TenChuong AS ten_chuong, b.TenMucDo AS bloom, cl.TenCLO AS clo,
               c.LoaiCauHoi AS loai_cau_hoi, c.MaCauCha AS ma_cau_cha, c.ThuTuY AS thu_tu_y,
               c.NoiDung AS noi_dung,
               c.PhuongAnA AS phuong_an_a, c.PhuongAnB AS phuong_an_b,
               c.PhuongAnC AS phuong_an_c, c.PhuongAnD AS phuong_an_d,
               c.DapAn AS dap_an, c.TuKhoa AS tu_khoa,
               COALESCE((SELECT array_agg(ch2.TenChuong ORDER BY ch2.ThuTu)
                         FROM ChuongLienQuan l
                         JOIN Chuong ch2 ON ch2.MaChuong = l.MaChuong
                         WHERE l.MaCauHoi = c.MaCauHoi), ARRAY[]::VARCHAR[]) AS chuong_lien_quan,
               EXISTS (SELECT 1 FROM CauHoi y WHERE y.MaCauCha = c.MaCauHoi) AS la_cau_cha,
               1 - (c.Embedding <=> %(vec)s) AS diem
        FROM CauHoi c
        JOIN MonHoc m ON m.MaMonHoc = c.MaMonHoc
        JOIN Chuong ch ON ch.MaChuong = c.MaChuong
        JOIN MucDoBloom b ON b.MaMucDo = c.MaMucDo
        LEFT JOIN CLO cl ON cl.MaCLO = c.MaCLO
        {dieu_kien_sql}
        ORDER BY c.Embedding <=> %(vec)s
        LIMIT %(gioi_han)s
    """
    tat_ca_tham_so = dict(tham_so)
    tat_ca_tham_so["vec"] = vector
    tat_ca_tham_so["gioi_han"] = so_ket_qua

    con_tro.execute(cau_sql, tat_ca_tham_so)
    ten_cot = []
    for cot in con_tro.description:
        ten_cot.append(cot[0])

    danh_sach = []
    for dong in con_tro.fetchall():
        mot_cau = dict(zip(ten_cot, dong))
        mot_cau["diem"] = float(mot_cau["diem"])
        danh_sach.append(mot_cau)
    return danh_sach


def dieu_kien_pham_vi(ma_mon_hoc, loai_cau_hoi):
    """Điều kiện giới hạn phạm vi so sánh: cùng môn và cùng loại câu hỏi."""
    cac_dieu_kien = ["c.LoaiCauHoi = %(loai)s", "c.MaMonHoc = %(mon)s"]
    tham_so = {"loai": loai_cau_hoi, "mon": ma_mon_hoc}
    return cac_dieu_kien, tham_so


def danh_gia_ket_qua(cac_cau_tim_duoc, dap_an_moi):
    """Tính độ giống đáp án và mức độ trùng cho từng câu tìm được."""
    for cau in cac_cau_tim_duoc:
        dap_an_kho = lay_noi_dung_dap_an(cau["loai_cau_hoi"], cau["dap_an"],
                                         cau["phuong_an_a"], cau["phuong_an_b"],
                                         cau["phuong_an_c"], cau["phuong_an_d"])
        diem_dap_an = so_sanh_dap_an(dap_an_moi, dap_an_kho)
        muc = xac_dinh_muc_do(cau["diem"], diem_dap_an)

        cau["dap_an_kho"] = dap_an_kho
        cau["diem_dap_an"] = None if diem_dap_an is None else round(diem_dap_an, 3)
        cau["diem_cau_hoi"] = round(cau["diem"], 3)
        cau["muc"] = muc
        cau["muc_do"] = CAC_MUC_DO[muc]

        # Bỏ các trường không cần gửi về Java
        for khoa in ("diem", "phuong_an_a", "phuong_an_b", "phuong_an_c", "phuong_an_d", "dap_an"):
            del cau[khoa]
    return cac_cau_tim_duoc


def ghi_lich_su(noi_dung, cau_tot_nhat):
    """Ghi một dòng nhật ký kiểm tra trùng (bỏ qua nếu có lỗi, không làm hỏng kết quả)."""
    try:
        ket_noi = mo_ket_noi()
        con_tro = ket_noi.cursor()
        con_tro.execute(
            """INSERT INTO LichSuKiemTraTrung
                   (NoiDungKiemTra, MaCauHoiTrung, DiemCauHoi, DiemDapAn, KetLuan)
               VALUES (%s, %s, %s, %s, %s)""",
            (noi_dung, cau_tot_nhat["ma_cau_hoi"], cau_tot_nhat["diem_cau_hoi"],
             cau_tot_nhat["diem_dap_an"], cau_tot_nhat["muc_do"]))
        ket_noi.commit()
        con_tro.close()
        ket_noi.close()
    except Exception as loi:
        print("Không ghi được nhật ký kiểm tra trùng:", loi)


# ============================================================
# KHUÔN DỮ LIỆU GỬI LÊN (Java gửi JSON theo đúng các tên này)
# ============================================================
class YMoi(BaseModel):
    """Một ý con của câu tự luận nhiều ý."""
    noi_dung: str
    ten_chuong: Optional[str] = None
    chuong_lien_quan: List[str] = []
    bloom: Optional[str] = None
    clo: Optional[str] = None
    dap_an: Optional[str] = None


class YeuCauKiemTraTrung(BaseModel):
    ma_mon_hoc: str
    loai_cau_hoi: str                  # "Trắc nghiệm" hoặc "Tự luận"
    noi_dung: str
    phuong_an_a: Optional[str] = None
    phuong_an_b: Optional[str] = None
    phuong_an_c: Optional[str] = None
    phuong_an_d: Optional[str] = None
    dap_an: Optional[str] = None       # trắc nghiệm: A/B/C/D; tự luận: nội dung
    cac_y: List[YMoi] = []             # các ý con (nếu là câu nhiều ý)
    so_ket_qua: int = 5


class YeuCauTimKiemNguNghia(BaseModel):
    cau_truy_van: str
    ma_khoa: Optional[str] = None
    ma_mon_hoc: Optional[str] = None
    ma_chuong: Optional[int] = None    # lọc theo chương chính hoặc chương liên quan
    bloom: Optional[str] = None
    clo: Optional[str] = None
    loai_cau_hoi: Optional[str] = None
    tu_khoa: List[str] = []            # có ít nhất một từ khóa trong danh sách
    che_do_bloom_clo: str = "uu_tien"  # "uu_tien" = cộng điểm, "cung" = lọc cứng
    so_ket_qua: int = 5


class YeuCauThemCauHoi(BaseModel):
    ma_mon_hoc: str
    loai_cau_hoi: str
    ten_chuong: Optional[str] = None   # chương chính (câu nhiều ý có thể để trống)
    chuong_lien_quan: List[str] = []
    bloom: Optional[str] = None
    clo: Optional[str] = None
    noi_dung: str
    phuong_an_a: Optional[str] = None
    phuong_an_b: Optional[str] = None
    phuong_an_c: Optional[str] = None
    phuong_an_d: Optional[str] = None
    dap_an: Optional[str] = None
    tu_khoa: List[str] = []
    cac_y: List[YMoi] = []


# ============================================================
# ENDPOINT 1: kiểm tra API còn sống
# ============================================================
@app.get("/suc-khoe")
def suc_khoe():
    return {"trang_thai": "ok"}


# ============================================================
# ENDPOINT 2: danh mục cho các ô chọn trên giao diện
# ============================================================
@app.get("/danh-muc")
def danh_muc():
    ket_noi = mo_ket_noi()
    con_tro = ket_noi.cursor()

    con_tro.execute("SELECT MaKhoa, TenKhoa FROM Khoa ORDER BY MaKhoa")
    khoa = []
    for dong in con_tro.fetchall():
        khoa.append({"ma_khoa": dong[0], "ten_khoa": dong[1]})

    con_tro.execute("SELECT MaMonHoc, TenMonHoc, MaKhoa FROM MonHoc ORDER BY MaMonHoc")
    mon_hoc = []
    for dong in con_tro.fetchall():
        mon_hoc.append({"ma_mon_hoc": dong[0], "ten_mon_hoc": dong[1], "ma_khoa": dong[2]})

    con_tro.execute("SELECT MaChuong, MaMonHoc, TenChuong FROM Chuong ORDER BY MaMonHoc, ThuTu")
    chuong = []
    for dong in con_tro.fetchall():
        chuong.append({"ma_chuong": dong[0], "ma_mon_hoc": dong[1], "ten_chuong": dong[2]})

    con_tro.execute("SELECT MaMonHoc, TenCLO FROM CLO ORDER BY MaMonHoc, TenCLO")
    clo = []
    for dong in con_tro.fetchall():
        clo.append({"ma_mon_hoc": dong[0], "ten_clo": dong[1]})

    con_tro.close()
    ket_noi.close()
    return {"khoa": khoa, "mon_hoc": mon_hoc, "chuong": chuong, "clo": clo,
            "bloom": list(MA_BLOOM.keys()), "loai_cau_hoi": CAC_LOAI_CAU_HOI}


# ============================================================
# ENDPOINT 3: STS - kiểm tra trùng khi thêm câu hỏi mới
# ============================================================
@app.post("/kiem-tra-trung")
def kiem_tra_trung(yeu_cau: YeuCauKiemTraTrung):
    if yeu_cau.loai_cau_hoi not in CAC_LOAI_CAU_HOI:
        raise HTTPException(status_code=400, detail="Loại câu hỏi phải là Trắc nghiệm hoặc Tự luận")

    noi_dung_sach = clean_text(yeu_cau.noi_dung)
    if noi_dung_sach == "":
        raise HTTPException(status_code=400, detail="Nội dung câu hỏi đang trống")

    # Gom các ý con có nội dung
    cac_y = []
    for y in yeu_cau.cac_y:
        y_sach = clean_text(y.noi_dung)
        if y_sach != "":
            cac_y.append({"sach": y_sach, "dap_an": (y.dap_an or "").strip()})

    # Đáp án của câu mới (trắc nghiệm: đổi chữ cái thành nội dung phương án)
    dap_an_moi = lay_noi_dung_dap_an(yeu_cau.loai_cau_hoi, yeu_cau.dap_an,
                                     yeu_cau.phuong_an_a, yeu_cau.phuong_an_b,
                                     yeu_cau.phuong_an_c, yeu_cau.phuong_an_d)

    # Phạm vi so sánh: cùng môn và cùng loại câu hỏi
    cac_dieu_kien, tham_so = dieu_kien_pham_vi(yeu_cau.ma_mon_hoc, yeu_cau.loai_cau_hoi)

    ket_noi = mo_ket_noi()
    con_tro = ket_noi.cursor()
    try:
        if len(cac_y) == 0:
            # Câu thường: so với mọi câu trong phạm vi
            vector = tao_vector(noi_dung_sach)
            ket_qua = tim_cau_giong(con_tro, vector, cac_dieu_kien, tham_so, yeu_cau.so_ket_qua)
            ket_qua = danh_gia_ket_qua(ket_qua, dap_an_moi)
            theo_y = []
        else:
            # Câu nhiều ý: so cả câu (nội dung gộp) với các câu gốc
            van_ban_gop = noi_dung_sach
            for y in cac_y:
                van_ban_gop = van_ban_gop + " " + y["sach"]
            vector_ca_cau = tao_vector(van_ban_gop)
            ket_qua = tim_cau_giong(con_tro, vector_ca_cau,
                                    cac_dieu_kien + ["c.MaCauCha IS NULL"],
                                    tham_so, yeu_cau.so_ket_qua)
            ket_qua = danh_gia_ket_qua(ket_qua, "")      # cả câu thì không so đáp án

            # Rồi so riêng từng ý với mọi câu trong phạm vi
            theo_y = []
            for thu_tu, y in enumerate(cac_y, start=1):
                vector_y = tao_vector(y["sach"])
                ket_qua_y = tim_cau_giong(con_tro, vector_y, cac_dieu_kien, tham_so, 3)
                ket_qua_y = danh_gia_ket_qua(ket_qua_y, y["dap_an"])
                theo_y.append({"thu_tu_y": thu_tu, "noi_dung": y["sach"], "ket_qua": ket_qua_y})
    finally:
        con_tro.close()
        ket_noi.close()

    # Mức độ trùng chung = mức cao nhất trong mọi kết quả
    # (nếu bằng mức thì lấy câu có điểm cosine cao hơn)
    tat_ca = list(ket_qua)
    for phan in theo_y:
        tat_ca = tat_ca + phan["ket_qua"]

    cau_tot_nhat = None
    for cau in tat_ca:
        if cau_tot_nhat is None:
            cau_tot_nhat = cau
        elif cau["muc"] > cau_tot_nhat["muc"]:
            cau_tot_nhat = cau
        elif cau["muc"] == cau_tot_nhat["muc"] and cau["diem_cau_hoi"] > cau_tot_nhat["diem_cau_hoi"]:
            cau_tot_nhat = cau

    muc_cao_nhat = 0
    if cau_tot_nhat is not None:
        muc_cao_nhat = cau_tot_nhat["muc"]
        ghi_lich_su(noi_dung_sach, cau_tot_nhat)

    return {"muc_do_tong": CAC_MUC_DO[muc_cao_nhat], "muc_tong": muc_cao_nhat,
            "ket_qua": ket_qua, "theo_y": theo_y}


# ============================================================
# ENDPOINT 4: STR - TÌM KIẾM NGỮ NGHĨA (tìm theo nghĩa, xếp hạng bằng Total_Score)
# ============================================================
@app.post("/tim-kiem-ngu-nghia")
def tim_kiem_ngu_nghia(yeu_cau: YeuCauTimKiemNguNghia):
    noi_dung_sach = clean_text(yeu_cau.cau_truy_van)
    if noi_dung_sach == "":
        raise HTTPException(status_code=400, detail="Nội dung cần tìm đang trống")
    vector = tao_vector(noi_dung_sach)

    # Chỉ tìm trên câu đơn và câu cha (ý con hiện kèm bên dưới câu cha)
    cac_dieu_kien = ["c.MaCauCha IS NULL"]
    tham_so = {}

    if yeu_cau.ma_khoa:
        cac_dieu_kien.append(
            "c.MaMonHoc IN (SELECT MaMonHoc FROM MonHoc WHERE MaKhoa = %(khoa)s)")
        tham_so["khoa"] = yeu_cau.ma_khoa
    if yeu_cau.ma_mon_hoc:
        cac_dieu_kien.append("c.MaMonHoc = %(mon)s")
        tham_so["mon"] = yeu_cau.ma_mon_hoc
    if yeu_cau.ma_chuong is not None:
        # Khớp chương chính, chương liên quan, hoặc chương của một ý con
        cac_dieu_kien.append("""(
            c.MaChuong = %(chuong)s
            OR EXISTS (SELECT 1 FROM ChuongLienQuan l
                       WHERE l.MaCauHoi = c.MaCauHoi AND l.MaChuong = %(chuong)s)
            OR EXISTS (SELECT 1 FROM CauHoi y
                       WHERE y.MaCauCha = c.MaCauHoi
                         AND (y.MaChuong = %(chuong)s
                              OR EXISTS (SELECT 1 FROM ChuongLienQuan l2
                                         WHERE l2.MaCauHoi = y.MaCauHoi
                                           AND l2.MaChuong = %(chuong)s)))
        )""")
        tham_so["chuong"] = yeu_cau.ma_chuong
    if yeu_cau.loai_cau_hoi:
        cac_dieu_kien.append("c.LoaiCauHoi = %(loai)s")
        tham_so["loai"] = yeu_cau.loai_cau_hoi

    cac_tu_khoa = []
    for tu in yeu_cau.tu_khoa:
        tu = gon(tu)
        if tu is not None:
            cac_tu_khoa.append(tu.lower())
    if len(cac_tu_khoa) > 0:
        cac_dieu_kien.append("c.TuKhoa && %(tu_khoa)s::text[]")
        tham_so["tu_khoa"] = cac_tu_khoa

    # Bloom và CLO: chế độ "cung" thì lọc cứng, chế độ "uu_tien" thì chỉ cộng điểm
    bloom_chon = gon(yeu_cau.bloom)
    clo_chon = gon(yeu_cau.clo)
    if clo_chon is not None:
        clo_chon = clo_chon.upper()
    if yeu_cau.che_do_bloom_clo == "cung":
        if bloom_chon is not None:
            cac_dieu_kien.append("b.TenMucDo = %(bloom)s")
            tham_so["bloom"] = bloom_chon
        if clo_chon is not None:
            cac_dieu_kien.append("cl.TenCLO = %(clo)s")
            tham_so["clo"] = clo_chon

    ket_noi = mo_ket_noi()
    con_tro = ket_noi.cursor()
    try:
        # Bước 1: lọc thô, lấy các câu có cosine cao nhất
        so_ket_qua_tho = max(SO_KET_QUA_THO, yeu_cau.so_ket_qua)
        cac_cau = tim_cau_giong(con_tro, vector, cac_dieu_kien, tham_so, so_ket_qua_tho)

        # Bước 2: xếp hạng lại theo Total_Score = 0.7 x SimSTS + 0.15 x MatchBloom + 0.15 x MatchCLO
        for cau in cac_cau:
            khop_bloom = None
            if bloom_chon is not None:
                khop_bloom = (cau["bloom"] == bloom_chon)
            khop_clo = None
            if clo_chon is not None:
                khop_clo = (cau["clo"] == clo_chon)
            cau["khop_bloom"] = khop_bloom
            cau["khop_clo"] = khop_clo
            cau["diem_tong"] = tinh_diem_lien_quan(cau["diem"], khop_bloom, khop_clo)
        cac_cau.sort(key=lambda c: (c["diem_tong"], c["diem"]), reverse=True)
        cac_cau = cac_cau[:yeu_cau.so_ket_qua]

        # Lấy các ý con của những câu cha còn lại
        cac_ma_cha = []
        for cau in cac_cau:
            if cau["la_cau_cha"]:
                cac_ma_cha.append(cau["ma_cau_hoi"])
        y_theo_cha = {}
        if len(cac_ma_cha) > 0:
            con_tro.execute(
                """SELECT y.MaCauCha, y.ThuTuY, y.NoiDung, ch.TenChuong, b.TenMucDo
                   FROM CauHoi y
                   JOIN Chuong ch ON ch.MaChuong = y.MaChuong
                   JOIN MucDoBloom b ON b.MaMucDo = y.MaMucDo
                   WHERE y.MaCauCha = ANY(%s)
                   ORDER BY y.MaCauCha, y.ThuTuY""",
                (cac_ma_cha,))
            for dong in con_tro.fetchall():
                if dong[0] not in y_theo_cha:
                    y_theo_cha[dong[0]] = []
                y_theo_cha[dong[0]].append({"thu_tu_y": dong[1], "noi_dung": dong[2],
                                            "ten_chuong": dong[3], "bloom": dong[4]})
    finally:
        con_tro.close()
        ket_noi.close()

    danh_sach = []
    for cau in cac_cau:
        danh_sach.append({
            "ma_cau_hoi": cau["ma_cau_hoi"],
            "ma_mon_hoc": cau["ma_mon_hoc"],
            "ten_mon_hoc": cau["ten_mon_hoc"],
            "ten_chuong": cau["ten_chuong"],
            "chuong_lien_quan": cau["chuong_lien_quan"],
            "bloom": cau["bloom"],
            "clo": cau["clo"],
            "loai_cau_hoi": cau["loai_cau_hoi"],
            "noi_dung": cau["noi_dung"],
            "tu_khoa": cau["tu_khoa"] or [],
            "la_cau_cha": cau["la_cau_cha"],
            "cac_y": y_theo_cha.get(cau["ma_cau_hoi"], []),
            "diem": round(cau["diem_tong"], 3),            # Total_Score
            "diem_ngu_nghia": round(cau["diem"], 3),       # SimSTS (cosine)
            "khop_bloom": cau["khop_bloom"],
            "khop_clo": cau["khop_clo"],
        })
    return {"ket_qua": danh_sach}


# ============================================================
# ENDPOINT 5: lưu câu hỏi mới (câu đơn hoặc câu nhiều ý) kèm vector
# ============================================================
def tim_ma_chuong(con_tro, ma_mon_hoc, ten_chuong):
    con_tro.execute("SELECT MaChuong FROM Chuong WHERE MaMonHoc = %s AND TenChuong = %s",
                    (ma_mon_hoc, ten_chuong))
    dong = con_tro.fetchone()
    if dong is None:
        raise HTTPException(status_code=400,
                            detail="Chương '" + str(ten_chuong) + "' không thuộc môn " + ma_mon_hoc)
    return dong[0]


def tim_ma_clo(con_tro, ma_mon_hoc, ten_clo):
    if ten_clo is None:
        return None
    con_tro.execute("SELECT MaCLO FROM CLO WHERE MaMonHoc = %s AND TenCLO = %s",
                    (ma_mon_hoc, ten_clo.upper()))
    dong = con_tro.fetchone()
    if dong is None:
        raise HTTPException(status_code=400,
                            detail="CLO '" + ten_clo + "' không thuộc môn " + ma_mon_hoc)
    return dong[0]


def kiem_tra_bloom(ten_bloom):
    if ten_bloom not in MA_BLOOM:
        raise HTTPException(status_code=400, detail="Mức Bloom '" + str(ten_bloom) + "' không hợp lệ")
    return MA_BLOOM[ten_bloom]


def chen_mot_cau(con_tro, thong_tin):
    """Ghi một câu hỏi (kèm các chương liên quan) vào CSDL."""
    tu_khoa = thong_tin["tu_khoa"]
    if len(tu_khoa) == 0:
        tu_khoa = None
    con_tro.execute(
        """INSERT INTO CauHoi (MaCauHoi, MaMonHoc, MaChuong, MaMucDo, MaCLO, LoaiCauHoi,
                               MaCauCha, ThuTuY, NoiDung,
                               PhuongAnA, PhuongAnB, PhuongAnC, PhuongAnD, DapAn,
                               TuKhoa, EmbedText, Embedding)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (thong_tin["ma_cau_hoi"], thong_tin["ma_mon_hoc"], thong_tin["ma_chuong"],
         thong_tin["ma_muc_do"], thong_tin["ma_clo"], thong_tin["loai_cau_hoi"],
         thong_tin["ma_cau_cha"], thong_tin["thu_tu_y"], thong_tin["noi_dung"],
         thong_tin["phuong_an_a"], thong_tin["phuong_an_b"], thong_tin["phuong_an_c"],
         thong_tin["phuong_an_d"], thong_tin["dap_an"], tu_khoa,
         thong_tin["embed_text"], thong_tin["vector"]))
    for ma_chuong_lq in thong_tin["cac_chuong_lien_quan"]:
        if ma_chuong_lq == thong_tin["ma_chuong"]:
            continue
        con_tro.execute(
            "INSERT INTO ChuongLienQuan (MaCauHoi, MaMonHoc, MaChuong) VALUES (%s, %s, %s) "
            "ON CONFLICT DO NOTHING",
            (thong_tin["ma_cau_hoi"], thong_tin["ma_mon_hoc"], ma_chuong_lq))


@app.post("/them-cau-hoi")
def them_cau_hoi(yeu_cau: YeuCauThemCauHoi):
    if yeu_cau.loai_cau_hoi not in CAC_LOAI_CAU_HOI:
        raise HTTPException(status_code=400, detail="Loại câu hỏi phải là Trắc nghiệm hoặc Tự luận")

    noi_dung_sach = clean_text(yeu_cau.noi_dung)
    if noi_dung_sach == "":
        raise HTTPException(status_code=400, detail="Nội dung câu hỏi đang trống")

    # Gom các ý con có nội dung
    cac_y = []
    for y in yeu_cau.cac_y:
        if clean_text(y.noi_dung) != "":
            cac_y.append(y)
    if len(cac_y) > 0 and yeu_cau.loai_cau_hoi != "Tự luận":
        raise HTTPException(status_code=400, detail="Chỉ câu tự luận mới có nhiều ý")

    ma_mon_hoc = yeu_cau.ma_mon_hoc.strip().upper()
    ket_noi = mo_ket_noi()
    con_tro = ket_noi.cursor()
    try:
        # Môn học phải tồn tại
        con_tro.execute("SELECT 1 FROM MonHoc WHERE MaMonHoc = %s", (ma_mon_hoc,))
        if con_tro.fetchone() is None:
            raise HTTPException(status_code=400, detail="Mã môn học không tồn tại")

        # Chương, Bloom, CLO của câu chính (câu nhiều ý để trống thì lấy từ các ý con)
        ten_chuong = gon(yeu_cau.ten_chuong)
        ten_bloom = gon(yeu_cau.bloom)
        ten_clo = gon(yeu_cau.clo)
        if len(cac_y) > 0:
            if ten_chuong is None:
                ten_chuong = gon(cac_y[0].ten_chuong)
            if ten_bloom is None:
                muc_cao_nhat = 0
                for y in cac_y:
                    ten_y = gon(y.bloom)
                    if ten_y in MA_BLOOM and MA_BLOOM[ten_y] > muc_cao_nhat:
                        muc_cao_nhat = MA_BLOOM[ten_y]
                        ten_bloom = ten_y
            if ten_clo is None:
                for y in cac_y:
                    if gon(y.clo) is not None:
                        ten_clo = gon(y.clo)
                        break
        if ten_chuong is None:
            raise HTTPException(status_code=400, detail="Chưa chọn chương")
        if ten_bloom is None:
            raise HTTPException(status_code=400, detail="Chưa chọn mức Bloom")

        ma_chuong = tim_ma_chuong(con_tro, ma_mon_hoc, ten_chuong)
        ma_muc_do = kiem_tra_bloom(ten_bloom)
        ma_clo = tim_ma_clo(con_tro, ma_mon_hoc, ten_clo)
        cac_chuong_lien_quan = []
        for ten in yeu_cau.chuong_lien_quan:
            if gon(ten) is not None:
                cac_chuong_lien_quan.append(tim_ma_chuong(con_tro, ma_mon_hoc, gon(ten)))

        # Tạo mã mới: lấy số lớn nhất hiện có (CH0050 -> 50), cộng 1
        con_tro.execute(
            "SELECT COALESCE(MAX(CAST(SUBSTRING(MaCauHoi FROM 3) AS INTEGER)), 0) FROM CauHoi"
        )
        so_lon_nhat = con_tro.fetchone()[0]
        ma_cau = "CH" + str(so_lon_nhat + 1).zfill(4)

        # Văn bản sinh vector: câu cha gộp thêm nội dung các ý con
        embed_text = noi_dung_sach
        for y in cac_y:
            embed_text = embed_text + " " + clean_text(y.noi_dung)

        chen_mot_cau(con_tro, {
            "ma_cau_hoi": ma_cau, "ma_mon_hoc": ma_mon_hoc, "ma_chuong": ma_chuong,
            "ma_muc_do": ma_muc_do, "ma_clo": ma_clo, "loai_cau_hoi": yeu_cau.loai_cau_hoi,
            "ma_cau_cha": None, "thu_tu_y": None, "noi_dung": yeu_cau.noi_dung.strip(),
            "phuong_an_a": gon(yeu_cau.phuong_an_a), "phuong_an_b": gon(yeu_cau.phuong_an_b),
            "phuong_an_c": gon(yeu_cau.phuong_an_c), "phuong_an_d": gon(yeu_cau.phuong_an_d),
            "dap_an": gon(yeu_cau.dap_an),
            "tu_khoa": [gon(t).lower() for t in yeu_cau.tu_khoa if gon(t) is not None],
            "embed_text": embed_text, "vector": tao_vector(embed_text),
            "cac_chuong_lien_quan": cac_chuong_lien_quan,
        })

        # Các ý con
        cac_ma_y = []
        for thu_tu, y in enumerate(cac_y, start=1):
            ma_y = "CH" + str(so_lon_nhat + 1 + thu_tu).zfill(4)
            cac_ma_y.append(ma_y)

            ten_chuong_y = gon(y.ten_chuong) or ten_chuong
            ten_bloom_y = gon(y.bloom) or ten_bloom
            ten_clo_y = gon(y.clo) or ten_clo
            y_sach = clean_text(y.noi_dung)
            cac_chuong_lq_y = []
            for ten in y.chuong_lien_quan:
                if gon(ten) is not None:
                    cac_chuong_lq_y.append(tim_ma_chuong(con_tro, ma_mon_hoc, gon(ten)))

            chen_mot_cau(con_tro, {
                "ma_cau_hoi": ma_y, "ma_mon_hoc": ma_mon_hoc,
                "ma_chuong": tim_ma_chuong(con_tro, ma_mon_hoc, ten_chuong_y),
                "ma_muc_do": kiem_tra_bloom(ten_bloom_y),
                "ma_clo": tim_ma_clo(con_tro, ma_mon_hoc, ten_clo_y),
                "loai_cau_hoi": "Tự luận", "ma_cau_cha": ma_cau, "thu_tu_y": thu_tu,
                "noi_dung": y.noi_dung.strip(),
                "phuong_an_a": None, "phuong_an_b": None, "phuong_an_c": None, "phuong_an_d": None,
                "dap_an": gon(y.dap_an), "tu_khoa": [],
                "embed_text": y_sach, "vector": tao_vector(y_sach),
                "cac_chuong_lien_quan": cac_chuong_lq_y,
            })

        ket_noi.commit()
    except HTTPException:
        ket_noi.rollback()
        raise
    except Exception as loi:
        ket_noi.rollback()
        raise HTTPException(status_code=500, detail="Lỗi khi lưu câu hỏi: " + str(loi))
    finally:
        con_tro.close()
        ket_noi.close()

    return {"ma_cau_hoi": ma_cau, "cac_ma_y": cac_ma_y, "thong_bao": "Đã lưu câu hỏi"}


# ============================================================
# ENDPOINT 6: SINH ĐỀ THI
# Đề có 1 phần (toàn tự luận hoặc toàn trắc nghiệm) hoặc 2 phần (trắc nghiệm rồi tự luận).
# Mỗi phần có số câu (số Ý), tổng điểm và tỷ lệ Bloom riêng.
# ============================================================
class PhanDeMoi(BaseModel):
    loai_cau_hoi: str                   # "Trắc nghiệm" hoặc "Tự luận"
    tong_so_cau: int                    # số câu (với tự luận nhiều ý thì đếm theo ý)
    tong_diem: float                    # tổng điểm của phần này
    ty_le_bloom: Dict[str, float]       # ví dụ {"Nhận biết": 40, "Thông hiểu": 40, ...}


class YeuCauSinhDe(BaseModel):
    ma_mon_hoc: str
    cac_phan: List[PhanDeMoi]
    tieu_de: str = "ĐỀ THI KẾT THÚC HỌC PHẦN"
    he: Optional[str] = None            # ví dụ ĐH, CĐ
    hoc_ky: Optional[int] = None
    nam_hoc: Optional[str] = None       # ví dụ 2023-2024
    so_de: Optional[str] = None         # để trống thì tự đánh số
    thoi_gian_lam_bai: Optional[int] = None
    duoc_dung_tai_lieu: bool = False
    nguong_trung: float = 0.70          # hai câu có cosine từ mức này không cùng vào một đề
    tranh_trung_de_truoc: bool = True   # tránh các câu của các đề đã sinh trước
    so_de_truoc: int = 3                # số đề trước cần tránh
    cho_phep_lap_neu_thieu: bool = True # thiếu câu thì được dùng lại câu của đề trước
    luu_de: bool = True                 # lưu đề vào cơ sở dữ liệu


def tai_don_vi_cua_mon(con_tro, ma_mon_hoc):
    """Đọc mọi câu hỏi của môn và gom thành các đơn vị (câu đơn hoặc câu cha kèm ý con)."""
    con_tro.execute(
        """SELECT c.MaCauHoi, c.MaCauCha, c.ThuTuY, c.LoaiCauHoi, b.TenMucDo, ch.TenChuong,
                  c.NoiDung, c.PhuongAnA, c.PhuongAnB, c.PhuongAnC, c.PhuongAnD, c.DapAn,
                  c.Embedding
           FROM CauHoi c
           JOIN MucDoBloom b ON b.MaMucDo = c.MaMucDo
           JOIN Chuong ch ON ch.MaChuong = c.MaChuong
           WHERE c.MaMonHoc = %s AND c.TrangThai = TRUE""",
        (ma_mon_hoc,))
    cac_cau = []
    for dong in con_tro.fetchall():
        vector = vector_thanh_mang(dong[12])
        do_dai = float(np.linalg.norm(vector))
        if do_dai > 0:
            vector = vector / do_dai            # chuẩn hóa để tích vô hướng = cosine
        cac_cau.append({
            "ma_cau_hoi": dong[0], "ma_cau_cha": dong[1], "thu_tu_y": dong[2],
            "loai_cau_hoi": dong[3], "bloom": dong[4], "ten_chuong": dong[5],
            "noi_dung": dong[6], "phuong_an": {"A": dong[7], "B": dong[8], "C": dong[9], "D": dong[10]},
            "dap_an": dong[11], "vec": vector,
        })
    return tao_don_vi(cac_cau)


def mo_ta_don_vi(dv, thu_tu, trung_de_truoc):
    """Đổi một đơn vị thành dict để gửi về Java."""
    cau = dv["cau"]
    cac_y = []
    for y in dv["cac_y"]:
        cac_y.append({"thu_tu_y": y["thu_tu_y"], "ma_cau_hoi": y["ma_cau_hoi"],
                      "noi_dung": y["noi_dung"], "dap_an": y["dap_an"],
                      "bloom": y["bloom"], "ten_chuong": y["ten_chuong"],
                      "diem": dv.get("diem_moi_y")})
    return {"thu_tu": thu_tu, "ma_cau_hoi": cau["ma_cau_hoi"], "loai_cau_hoi": cau["loai_cau_hoi"],
            "noi_dung": cau["noi_dung"], "phuong_an": cau["phuong_an"], "dap_an": cau["dap_an"],
            "bloom": cau["bloom"], "ten_chuong": cau["ten_chuong"],
            "so_y": dv["so_y"], "diem": dv.get("diem"), "cac_y": cac_y,
            "trung_de_truoc": trung_de_truoc}


@app.post("/sinh-de")
def sinh_de(yeu_cau: YeuCauSinhDe):
    # ----- Kiểm tra đầu vào -----
    if len(yeu_cau.cac_phan) == 0:
        raise HTTPException(status_code=400, detail="Đề phải có ít nhất một phần")
    cac_loai = []
    cac_muc_tieu = []
    for phan in yeu_cau.cac_phan:
        if phan.loai_cau_hoi not in CAC_LOAI_CAU_HOI:
            raise HTTPException(status_code=400, detail="Loại câu hỏi phải là Trắc nghiệm hoặc Tự luận")
        if phan.loai_cau_hoi in cac_loai:
            raise HTTPException(status_code=400, detail="Mỗi loại câu hỏi chỉ có một phần")
        if phan.tong_so_cau <= 0:
            raise HTTPException(status_code=400, detail="Số câu mỗi phần phải lớn hơn 0")
        for ten_bloom in phan.ty_le_bloom:
            if ten_bloom not in MA_BLOOM:
                raise HTTPException(status_code=400, detail="Mức Bloom không hợp lệ: " + ten_bloom)
        try:
            cac_muc_tieu.append(chia_so_cau(phan.tong_so_cau, phan.ty_le_bloom))
        except ValueError as loi:
            raise HTTPException(status_code=400, detail=str(loi))
        cac_loai.append(phan.loai_cau_hoi)

    ma_mon_hoc = yeu_cau.ma_mon_hoc.strip().upper()
    ket_noi = mo_ket_noi()
    con_tro = ket_noi.cursor()
    try:
        # ----- Thông tin môn và khoa (cho tiêu đề đề thi) -----
        con_tro.execute(
            "SELECT m.TenMonHoc, k.TenKhoa FROM MonHoc m JOIN Khoa k ON k.MaKhoa = m.MaKhoa "
            "WHERE m.MaMonHoc = %s", (ma_mon_hoc,))
        dong_mon = con_tro.fetchone()
        if dong_mon is None:
            raise HTTPException(status_code=400, detail="Mã môn học không tồn tại")
        ten_mon_hoc, ten_khoa = dong_mon[0], dong_mon[1]

        # ----- Câu hỏi của môn và các câu của đề trước -----
        cac_don_vi = tai_don_vi_cua_mon(con_tro, ma_mon_hoc)

        ma_de_truoc = set()
        so_de_truoc_da_xet = 0
        if yeu_cau.tranh_trung_de_truoc and yeu_cau.so_de_truoc > 0:
            con_tro.execute(
                """SELECT DISTINCT ct.MaCauHoi
                   FROM ChiTietDeThi ct JOIN PhanDeThi p ON p.MaPhan = ct.MaPhan
                   WHERE p.MaDeThi IN (SELECT MaDeThi FROM DeThi WHERE MaMonHoc = %s
                                       ORDER BY MaDeThi DESC LIMIT %s)""",
                (ma_mon_hoc, yeu_cau.so_de_truoc))
            for dong in con_tro.fetchall():
                ma_de_truoc.add(dong[0])
            con_tro.execute(
                "SELECT COUNT(*) FROM (SELECT MaDeThi FROM DeThi WHERE MaMonHoc = %s "
                "ORDER BY MaDeThi DESC LIMIT %s) t", (ma_mon_hoc, yeu_cau.so_de_truoc))
            so_de_truoc_da_xet = con_tro.fetchone()[0]
        vec_truoc = []
        for dv in cac_don_vi:
            if dv["ma_cau_hoi"] in ma_de_truoc:
                vec_truoc.append(dv["vec"])

        # ----- Chọn câu cho từng phần -----
        vec_da_chon = []
        cac_phan_ket_qua = []
        so_cau_trung_de_truoc = 0
        for so_phan, phan in enumerate(yeu_cau.cac_phan, start=1):
            muc_tieu = cac_muc_tieu[so_phan - 1]
            ung_vien = []
            for dv in cac_don_vi:
                if dv["loai_cau_hoi"] == phan.loai_cau_hoi:
                    ung_vien.append(dv)

            # Lượt 1: tránh các câu giống câu của đề trước
            da_chon, con_thieu = chon_don_vi(ung_vien, muc_tieu, yeu_cau.nguong_trung,
                                             vec_da_chon, ma_de_truoc, vec_truoc)

            # Lượt 2: còn thiếu thì (nếu được phép) lấp bằng câu của đề trước
            if sum(con_thieu.values()) > 0 and len(ma_de_truoc) > 0 and yeu_cau.cho_phep_lap_neu_thieu:
                ma_da_chon = set()
                for dv in da_chon:
                    ma_da_chon.add(dv["ma_cau_hoi"])
                con_lai = [dv for dv in ung_vien if dv["ma_cau_hoi"] not in ma_da_chon]
                vec_tam = list(vec_da_chon)
                for dv in da_chon:
                    vec_tam.append(dv["vec"])
                them, con_thieu = chon_don_vi(con_lai, con_thieu, yeu_cau.nguong_trung,
                                              vec_tam, set(), [])
                da_chon = da_chon + them

            # Sắp xếp theo mức Bloom từ thấp đến cao
            def khoa_sap_xep(dv):
                thap_nhat = 99
                for ten_bloom in dv["bloom_dem"]:
                    if CAC_BLOOM.index(ten_bloom) < thap_nhat:
                        thap_nhat = CAC_BLOOM.index(ten_bloom)
                return (thap_nhat, dv["ma_cau_hoi"])
            da_chon.sort(key=khoa_sap_xep)

            chia_diem(da_chon, phan.tong_diem)

            cac_cau_hoi = []
            for thu_tu, dv in enumerate(da_chon, start=1):
                trung = dv["ma_cau_hoi"] in ma_de_truoc or qua_giong_nhom(dv["vec"], vec_truoc, yeu_cau.nguong_trung)
                if trung:
                    so_cau_trung_de_truoc = so_cau_trung_de_truoc + 1
                cac_cau_hoi.append(mo_ta_don_vi(dv, thu_tu, trung))
                vec_da_chon.append(dv["vec"])

            # Báo cáo các mức Bloom còn thiếu
            thieu = []
            for ten_bloom, so_thieu in con_thieu.items():
                if so_thieu > 0:
                    co_o_muc_nay = 0
                    for dv in ung_vien:
                        if ten_bloom in dv["bloom_dem"]:
                            co_o_muc_nay = co_o_muc_nay + 1
                    if co_o_muc_nay == 0:
                        ly_do = "kho không có câu nào ở mức này"
                    else:
                        ly_do = "không còn câu phù hợp (đã loại câu quá giống hoặc trùng đề trước)"
                    thieu.append({"bloom": ten_bloom, "can": muc_tieu.get(ten_bloom, 0),
                                  "chon_duoc": muc_tieu.get(ten_bloom, 0) - so_thieu, "ly_do": ly_do})

            ten_phan = phan.loai_cau_hoi
            if len(yeu_cau.cac_phan) > 1:
                ten_phan = "Phần " + ("I" if so_phan == 1 else "II") + ". " + phan.loai_cau_hoi
            so_y_thuc_te = 0
            for dv in da_chon:
                so_y_thuc_te = so_y_thuc_te + dv["so_y"]
            cac_phan_ket_qua.append({"so_phan": so_phan, "ten_phan": ten_phan,
                                     "loai_cau_hoi": phan.loai_cau_hoi, "tong_diem": phan.tong_diem,
                                     "so_cau_yeu_cau": phan.tong_so_cau, "so_cau_thuc_te": so_y_thuc_te,
                                     "cau_hoi": cac_cau_hoi, "thieu": thieu})

        # ----- Số đề: để trống thì tự đánh số -----
        so_de = (yeu_cau.so_de or "").strip()
        if so_de == "":
            con_tro.execute("SELECT COUNT(*) + 1 FROM DeThi WHERE MaMonHoc = %s", (ma_mon_hoc,))
            so_de = str(con_tro.fetchone()[0])

        tong_diem_de = 0.0
        for phan in yeu_cau.cac_phan:
            tong_diem_de = tong_diem_de + phan.tong_diem

        # ----- Lưu đề vào cơ sở dữ liệu -----
        ma_de_thi = None
        if yeu_cau.luu_de:
            con_tro.execute(
                """INSERT INTO DeThi (MaMonHoc, TieuDe, He, HocKy, NamHoc, SoDe, ThoiGianLamBai,
                                      DuocDungTaiLieu, TongDiem, NguongTrung)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING MaDeThi""",
                (ma_mon_hoc, yeu_cau.tieu_de, yeu_cau.he, yeu_cau.hoc_ky, yeu_cau.nam_hoc, so_de,
                 yeu_cau.thoi_gian_lam_bai, yeu_cau.duoc_dung_tai_lieu, tong_diem_de,
                 yeu_cau.nguong_trung))
            ma_de_thi = con_tro.fetchone()[0]
            for phan_kq in cac_phan_ket_qua:
                con_tro.execute(
                    """INSERT INTO PhanDeThi (MaDeThi, SoPhan, TenPhan, LoaiCauHoi, TongDiem)
                       VALUES (%s,%s,%s,%s,%s) RETURNING MaPhan""",
                    (ma_de_thi, phan_kq["so_phan"], phan_kq["ten_phan"], phan_kq["loai_cau_hoi"],
                     phan_kq["tong_diem"]))
                ma_phan = con_tro.fetchone()[0]
                for cau in phan_kq["cau_hoi"]:
                    con_tro.execute(
                        "INSERT INTO ChiTietDeThi (MaPhan, MaCauHoi, ThuTu, Diem) VALUES (%s,%s,%s,%s)",
                        (ma_phan, cau["ma_cau_hoi"], cau["thu_tu"], cau["diem"]))
            ket_noi.commit()
    except HTTPException:
        ket_noi.rollback()
        raise
    except Exception as loi:
        ket_noi.rollback()
        raise HTTPException(status_code=500, detail="Lỗi khi sinh đề: " + str(loi))
    finally:
        con_tro.close()
        ket_noi.close()

    return {
        "ma_de_thi": ma_de_thi,
        "tieu_de_de": {"ten_khoa": ten_khoa, "ten_mon_hoc": ten_mon_hoc, "tieu_de": yeu_cau.tieu_de,
                       "he": yeu_cau.he, "hoc_ky": yeu_cau.hoc_ky, "nam_hoc": yeu_cau.nam_hoc,
                       "so_de": so_de, "thoi_gian_lam_bai": yeu_cau.thoi_gian_lam_bai,
                       "duoc_dung_tai_lieu": yeu_cau.duoc_dung_tai_lieu, "tong_diem": tong_diem_de},
        "cac_phan": cac_phan_ket_qua,
        "diem_giong_nhat_trong_de": round(do_giong_cao_nhat(vec_da_chon), 3),
        "so_cau_trung_de_truoc": so_cau_trung_de_truoc,
        "so_de_truoc_da_xet": so_de_truoc_da_xet,
    }


# ============================================================
# ENDPOINT 7, 8: NHẬP CÂU HỎI TỪ FILE EXCEL
#   Bước 1 /nhap-excel/kiem-tra : đọc file, kiểm tra, so trùng từng câu, giữ kết quả theo mã phiên
#   Bước 2 /nhap-excel/nap      : ghi các câu giảng viên đã chọn vào CSDL
# ============================================================
PHIEN_NHAP = {}              # mã phiên -> dữ liệu đã kiểm tra (giữ trong bộ nhớ)
THOI_GIAN_PHIEN = 3600       # phiên hết hạn sau 1 giờ (giây)


class YeuCauNhapKiemTra(BaseModel):
    ten_tep: str
    noi_dung_base64: str                # nội dung file Excel mã hóa base64


class YeuCauNhapNap(BaseModel):
    ma_phien: str
    cac_ma_tam_chon: List[str]          # mã tạm (trong file) của các câu được chọn


def don_phien_het_han():
    bay_gio = time.time()
    for ma_phien in list(PHIEN_NHAP.keys()):
        if bay_gio - PHIEN_NHAP[ma_phien]["thoi_gian"] > THOI_GIAN_PHIEN:
            del PHIEN_NHAP[ma_phien]


def tao_nhieu_vector(cac_van_ban):
    """Sinh vector cho nhiều văn bản một lượt. Trả về mảng numpy (số câu x 1024)."""
    ket_qua = model.encode(cac_van_ban, batch_size=12, max_length=DO_DAI_TOI_DA)
    return ket_qua["dense_vecs"]


def lay_danh_muc_csdl(con_tro):
    """Đọc danh mục hiện có trong CSDL để đối chiếu với file."""
    con_tro.execute("SELECT MaKhoa, TenKhoa FROM Khoa")
    khoa_csdl = {}
    for dong in con_tro.fetchall():
        khoa_csdl[dong[0]] = dong[1]

    con_tro.execute("SELECT MaMonHoc, TenMonHoc, MaKhoa FROM MonHoc")
    mon_csdl = {}
    for dong in con_tro.fetchall():
        mon_csdl[dong[0]] = (dong[1], dong[2])

    con_tro.execute("SELECT MaMonHoc, TenChuong FROM Chuong")
    chuong_csdl = set()
    for dong in con_tro.fetchall():
        chuong_csdl.add((dong[0], dong[1]))

    con_tro.execute("SELECT MaMonHoc, TenCLO FROM CLO")
    clo_csdl = set()
    for dong in con_tro.fetchall():
        clo_csdl.add((dong[0], dong[1]))
    return khoa_csdl, mon_csdl, chuong_csdl, clo_csdl


def danh_gia_ca_file(con_tro, du_lieu, cac_vector):
    """So từng dòng của file với kho và với các dòng đứng trước nó trong file.
    Trả về danh sách kết quả cùng thứ tự với du_lieu["cau"]; mỗi phần tử gồm
    muc (0 đến 3), muc_do (tên mức) và giong_nhat (câu giống nhất, có thể là None)."""
    cac_cau = du_lieu["cau"]
    ma_cha = set()
    for cau in cac_cau:
        if cau["ma_cau_cha"] is not None:
            ma_cha.add(cau["ma_cau_cha"])

    def loai_dong(cau):
        if cau["ma_cau_cha"] is not None:
            return "y"
        if cau["ma_cau_hoi"] in ma_cha:
            return "cha"
        return "don"

    def ma_gia_dinh(cau):
        # Câu cha, các ý con của nó dùng chung một mã gia đình (không so với nhau)
        if cau["ma_cau_cha"] is not None:
            return cau["ma_cau_cha"]
        return cau["ma_cau_hoi"]

    def dap_an_cua(cau):
        return lay_noi_dung_dap_an(cau["loai_cau_hoi"], cau["dap_an"], cau["phuong_an_a"],
                                   cau["phuong_an_b"], cau["phuong_an_c"], cau["phuong_an_d"])

    ket_qua = []
    for i, cau in enumerate(cac_cau):
        loai = loai_dong(cau)
        dap_an_moi = ""
        if loai != "cha":
            dap_an_moi = dap_an_cua(cau)

        cac_ung_vien = []        # mỗi ứng viên: dict có nguon, ma, dong, noi_dung, diem_cau_hoi, diem_dap_an, muc

        # ----- So với kho (cùng môn, cùng loại câu hỏi) -----
        cac_dieu_kien = ["c.LoaiCauHoi = %(loai)s", "c.MaMonHoc = %(mon)s"]
        if loai == "cha":
            cac_dieu_kien.append("c.MaCauCha IS NULL")
        cac_trong_kho = tim_cau_giong(con_tro, cac_vector[i], cac_dieu_kien,
                                      {"loai": cau["loai_cau_hoi"], "mon": cau["ma_mon_hoc"]}, 3)
        cac_trong_kho = danh_gia_ket_qua(cac_trong_kho, dap_an_moi)
        for kho in cac_trong_kho:
            cac_ung_vien.append({"nguon": "kho", "ma": kho["ma_cau_hoi"], "dong": None,
                                 "noi_dung": kho["noi_dung"], "diem_cau_hoi": kho["diem_cau_hoi"],
                                 "diem_dap_an": kho["diem_dap_an"], "muc": kho["muc"]})

        # ----- So với các dòng đứng trước trong file -----
        tot_nhat_trong_file = None
        for j in range(i):
            khac = cac_cau[j]
            if khac["ma_mon_hoc"] != cau["ma_mon_hoc"] or khac["loai_cau_hoi"] != cau["loai_cau_hoi"]:
                continue
            if ma_gia_dinh(khac) == ma_gia_dinh(cau):
                continue
            if loai == "cha" and loai_dong(khac) == "y":
                continue
            diem = float(np.dot(cac_vector[i], cac_vector[j]))
            if tot_nhat_trong_file is None or diem > tot_nhat_trong_file[0]:
                tot_nhat_trong_file = (diem, j)
        if tot_nhat_trong_file is not None:
            diem, j = tot_nhat_trong_file
            khac = cac_cau[j]
            diem_dap_an = so_sanh_dap_an(dap_an_moi, dap_an_cua(khac)) if loai != "cha" else None
            muc = xac_dinh_muc_do(diem, diem_dap_an)
            cac_ung_vien.append({"nguon": "file", "ma": khac["ma_cau_hoi"], "dong": khac["dong"],
                                 "noi_dung": khac["noi_dung"], "diem_cau_hoi": round(diem, 3),
                                 "diem_dap_an": None if diem_dap_an is None else round(diem_dap_an, 3),
                                 "muc": muc})

        tot_nhat = None
        for ung_vien in cac_ung_vien:
            if tot_nhat is None or (ung_vien["muc"], ung_vien["diem_cau_hoi"]) > (tot_nhat["muc"], tot_nhat["diem_cau_hoi"]):
                tot_nhat = ung_vien

        muc = 0
        giong_nhat = None
        if tot_nhat is not None:
            muc = tot_nhat["muc"]
            giong_nhat = dict(tot_nhat)
            giong_nhat["muc_do"] = CAC_MUC_DO[muc]
            del giong_nhat["muc"]
        ket_qua.append({"muc": muc, "muc_do": CAC_MUC_DO[muc], "giong_nhat": giong_nhat})
    return ket_qua


@app.post("/nhap-excel/kiem-tra")
def nhap_excel_kiem_tra(yeu_cau: YeuCauNhapKiemTra):
    don_phien_het_han()
    try:
        noi_dung_tep = base64.b64decode(yeu_cau.noi_dung_base64)
    except Exception:
        raise HTTPException(status_code=400, detail="Nội dung file không hợp lệ")
    if len(noi_dung_tep) == 0:
        raise HTTPException(status_code=400, detail="File rỗng")

    # ----- Đọc và kiểm tra file -----
    try:
        du_lieu = doc_va_kiem_tra(io.BytesIO(noi_dung_tep), loai_trung_tuyet_doi=False)
    except Exception as loi:
        raise HTTPException(status_code=400, detail="Không đọc được file Excel: " + str(loi))

    bao_loi = {"ma_phien": None, "loi": du_lieu["loi"], "canh_bao": du_lieu["canh_bao"],
               "tom_tat": None, "cac_cau": []}
    if len(du_lieu["loi"]) > 0:
        return bao_loi
    if len(du_lieu["cau"]) == 0:
        bao_loi["loi"] = ["File không có câu hỏi nào"]
        return bao_loi

    ket_noi = mo_ket_noi()
    con_tro = ket_noi.cursor()
    try:
        # ----- Đối chiếu danh mục với CSDL -----
        khoa_csdl, mon_csdl, chuong_csdl, clo_csdl = lay_danh_muc_csdl(con_tro)
        loi_danh_muc = kiem_tra_danh_muc(du_lieu, khoa_csdl, mon_csdl)
        if len(loi_danh_muc) > 0:
            bao_loi["loi"] = loi_danh_muc
            return bao_loi

        # ----- Sinh vector và so trùng từng dòng -----
        cac_cau = du_lieu["cau"]
        cac_vector = tao_nhieu_vector([cau["embed_text"] for cau in cac_cau])
        ket_qua_dong = danh_gia_ca_file(con_tro, du_lieu, cac_vector)
    finally:
        con_tro.close()
        ket_noi.close()

    # ----- Gom thành các câu (câu đơn hoặc câu cha kèm ý con) -----
    ten_mon = {}
    for mon in du_lieu["mon"]:
        ten_mon[mon["ma_mon_hoc"]] = mon["ten_mon_hoc"]

    con_theo_cha = {}
    for i, cau in enumerate(cac_cau):
        if cau["ma_cau_cha"] is not None:
            if cau["ma_cau_cha"] not in con_theo_cha:
                con_theo_cha[cau["ma_cau_cha"]] = []
            con_theo_cha[cau["ma_cau_cha"]].append(i)

    cac_cau_bao_cao = []
    dem_theo_muc = {}
    for ten_muc in CAC_MUC_DO:
        dem_theo_muc[ten_muc] = 0
    so_y_con = 0
    for i, cau in enumerate(cac_cau):
        if cau["ma_cau_cha"] is not None:
            so_y_con = so_y_con + 1
            continue

        muc = ket_qua_dong[i]["muc"]
        giong_nhat = ket_qua_dong[i]["giong_nhat"]
        cac_y = []
        vi_tri_cac_y = sorted(con_theo_cha.get(cau["ma_cau_hoi"], []),
                              key=lambda j: cac_cau[j]["thu_tu_y"])
        for j in vi_tri_cac_y:
            cac_y.append({"thu_tu_y": cac_cau[j]["thu_tu_y"], "noi_dung": cac_cau[j]["noi_dung"],
                          "ten_chuong": cac_cau[j]["ten_chuong"], "bloom": cac_cau[j]["bloom"],
                          "muc": ket_qua_dong[j]["muc"], "muc_do": ket_qua_dong[j]["muc_do"],
                          "giong_nhat": ket_qua_dong[j]["giong_nhat"]})
            # Mức của cả câu là mức cao nhất trong các ý
            if ket_qua_dong[j]["muc"] > muc:
                muc = ket_qua_dong[j]["muc"]
                giong_nhat = ket_qua_dong[j]["giong_nhat"]

        dem_theo_muc[CAC_MUC_DO[muc]] = dem_theo_muc[CAC_MUC_DO[muc]] + 1
        cac_cau_bao_cao.append({
            "ma_tam": cau["ma_cau_hoi"], "dong": cau["dong"],
            "ma_mon_hoc": cau["ma_mon_hoc"], "ten_mon_hoc": ten_mon.get(cau["ma_mon_hoc"]),
            "ten_chuong": cau["ten_chuong"], "bloom": cau["bloom"], "clo": cau["clo"],
            "loai_cau_hoi": cau["loai_cau_hoi"], "noi_dung": cau["noi_dung"],
            "dap_an": lay_noi_dung_dap_an(cau["loai_cau_hoi"], cau["dap_an"], cau["phuong_an_a"],
                                          cau["phuong_an_b"], cau["phuong_an_c"], cau["phuong_an_d"]),
            "la_cau_cha": len(cac_y) > 0, "cac_y": cac_y,
            "muc": muc, "muc_do": CAC_MUC_DO[muc], "giong_nhat": giong_nhat,
        })

    # ----- Danh mục sẽ được thêm mới -----
    khoa_moi = 0
    for khoa in du_lieu["khoa"]:
        if khoa["ma_khoa"] not in khoa_csdl:
            khoa_moi = khoa_moi + 1
    mon_moi = 0
    for mon in du_lieu["mon"]:
        if mon["ma_mon_hoc"] not in mon_csdl:
            mon_moi = mon_moi + 1
    chuong_moi = 0
    for chuong in du_lieu["chuong"]:
        if (chuong["ma_mon_hoc"], chuong["ten_chuong"]) not in chuong_csdl:
            chuong_moi = chuong_moi + 1
    clo_moi = 0
    for clo in du_lieu["clo"]:
        if (clo["ma_mon_hoc"], clo["ten_clo"]) not in clo_csdl:
            clo_moi = clo_moi + 1

    # ----- Giữ lại kết quả theo mã phiên để bước nạp không phải tính lại -----
    ma_phien = uuid.uuid4().hex[:12]
    PHIEN_NHAP[ma_phien] = {"du_lieu": du_lieu, "cac_vector": cac_vector, "thoi_gian": time.time(),
                            "cac_ma_tam": set(c["ma_tam"] for c in cac_cau_bao_cao)}

    return {"ma_phien": ma_phien, "loi": [], "canh_bao": du_lieu["canh_bao"],
            "tom_tat": {"so_cau": len(cac_cau_bao_cao), "so_y_con": so_y_con,
                        "theo_muc": dem_theo_muc,
                        "danh_muc_moi": {"khoa": khoa_moi, "mon_hoc": mon_moi,
                                         "chuong": chuong_moi, "clo": clo_moi}},
            "cac_cau": cac_cau_bao_cao}


@app.post("/nhap-excel/nap")
def nhap_excel_nap(yeu_cau: YeuCauNhapNap):
    don_phien_het_han()
    phien = PHIEN_NHAP.get(yeu_cau.ma_phien)
    if phien is None:
        raise HTTPException(status_code=400,
                            detail="Phiên nhập đã hết hạn hoặc không tồn tại, hãy tải file lên lại")

    cac_ma_chon = set(yeu_cau.cac_ma_tam_chon) & phien["cac_ma_tam"]
    if len(cac_ma_chon) == 0:
        raise HTTPException(status_code=400, detail="Chưa chọn câu nào để nạp")

    ket_noi = mo_ket_noi()
    con_tro = ket_noi.cursor()
    try:
        # Kiểm tra lại danh mục vì CSDL có thể đã thay đổi từ lúc kiểm tra
        khoa_csdl, mon_csdl, chuong_csdl, clo_csdl = lay_danh_muc_csdl(con_tro)
        loi_danh_muc = kiem_tra_danh_muc(phien["du_lieu"], khoa_csdl, mon_csdl)
        if len(loi_danh_muc) > 0:
            raise HTTPException(status_code=400, detail="; ".join(loi_danh_muc))

        ket_qua = ghi_nhap_vao_csdl(con_tro, phien["du_lieu"], phien["cac_vector"], cac_ma_chon)
        ket_noi.commit()
    except HTTPException:
        ket_noi.rollback()
        raise
    except Exception as loi:
        ket_noi.rollback()
        raise HTTPException(status_code=500, detail="Lỗi khi nạp câu hỏi: " + str(loi))
    finally:
        con_tro.close()
        ket_noi.close()

    del PHIEN_NHAP[yeu_cau.ma_phien]
    so_y_con = 0
    for dong in ket_qua:
        if dong["la_y_con"]:
            so_y_con = so_y_con + 1
    return {"so_cau_nap": len(ket_qua) - so_y_con, "so_y_con": so_y_con, "ket_qua": ket_qua}
