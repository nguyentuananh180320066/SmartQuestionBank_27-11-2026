# ============================================================
# trung_utils.py
# Các hàm nhỏ phục vụ KIỂM TRA TRÙNG: so sánh đáp án và xác định mức độ trùng.
# File này không dùng mô hình AI hay cơ sở dữ liệu, chỉ tính toán.
# ============================================================

import re

# ---------- Bốn mức độ trùng ----------
CAC_MUC_DO = ["Không trùng", "Trùng ít", "Trùng cao", "Trùng hoàn toàn"]

# Các mốc cosine (ĐIỂM TẠM, sẽ chỉnh lại bằng bộ cặp câu có nhãn)
NGUONG_TRUNG_IT = 0.70      # từ mức này là "Trùng ít"
NGUONG_TRUNG_CAO = 0.80     # từ mức này là "Trùng cao"
NGUONG_HOAN_TOAN = 0.95     # từ mức này (và đáp án giống) là "Trùng hoàn toàn"
NGUONG_DAP_AN = 0.80        # hai đáp án giống nhau từ mức này

# Đáp án có số từ <= con số này thì coi là "đáp án ngắn" (ví dụ: O(1), 32, TCP)
SO_TU_NGAN = 4


def xac_dinh_muc_do(diem_cau_hoi, diem_dap_an):
    """Trả về mức độ trùng dưới dạng số 0, 1, 2, 3 (xem CAC_MUC_DO).

    diem_cau_hoi : cosine giữa hai câu hỏi (0 đến 1)
    diem_dap_an  : độ giống của hai đáp án (0 đến 1), hoặc None nếu chưa có đáp án để so

    Quy tắc:
      1. Chia mức theo cosine: dưới 0.70 là 0, 0.70 đến dưới 0.80 là 1,
         0.80 đến dưới 0.95 là 2, từ 0.95 trở lên là 3.
      2. Chưa có đáp án để so thì không được xếp "Trùng hoàn toàn" (tối đa mức 2).
      3. Đáp án khác nhau thì hạ một bậc, nhưng không thấp hơn "Trùng ít".
    """
    if diem_cau_hoi < NGUONG_TRUNG_IT:
        return 0

    if diem_cau_hoi < NGUONG_TRUNG_CAO:
        muc = 1
    elif diem_cau_hoi < NGUONG_HOAN_TOAN:
        muc = 2
    else:
        muc = 3

    if diem_dap_an is None:
        if muc == 3:
            muc = 2
    elif diem_dap_an < NGUONG_DAP_AN:
        muc = muc - 1
        if muc < 1:
            muc = 1

    return muc


def lay_noi_dung_dap_an(loai_cau_hoi, dap_an, pa_a, pa_b, pa_c, pa_d):
    """Trả về NỘI DUNG của đáp án đúng.

    Với câu trắc nghiệm, cột DapAn chỉ chứa chữ cái (A, B, C, D),
    nên phải đổi chữ cái đó thành nội dung của phương án tương ứng.
    Với câu tự luận, DapAn đã là nội dung rồi nên giữ nguyên.
    """
    if dap_an is None:
        return ""

    dap_an = str(dap_an).strip()

    if loai_cau_hoi == "Trắc nghiệm":
        chu_cai = dap_an.upper()
        if chu_cai == "A":
            return pa_a or ""
        if chu_cai == "B":
            return pa_b or ""
        if chu_cai == "C":
            return pa_c or ""
        if chu_cai == "D":
            return pa_d or ""

    return dap_an


def chuan_hoa(van_ban):
    """Đổi về chữ thường và bỏ hết dấu cách, dấu câu để so sánh công bằng.
    Ví dụ: 'O(1)' -> 'o1',  'Tầng mạng (Network)' -> 'tầngmạngnetwork'
    """
    van_ban = van_ban.lower()
    van_ban = re.sub(r"[^\w]", "", van_ban)
    return van_ban


def la_dap_an_ngan(van_ban):
    """True nếu đáp án chỉ có vài từ."""
    so_tu = len(van_ban.split())
    return so_tu <= SO_TU_NGAN


def so_sanh_dap_an_ngan(dap_an_1, dap_an_2):
    """So sánh hai đáp án NGẮN bằng chữ, trả về 1.0 (giống) hoặc 0.0 (khác).

    Không dùng embedding cho đáp án ngắn, vì vector của 'O(1)' và 'O(n)'
    rất giống nhau dù đáp án khác hẳn.
    """
    a = chuan_hoa(dap_an_1)
    b = chuan_hoa(dap_an_2)

    if a == "" or b == "":
        return 0.0

    if a == b:
        return 1.0

    # Một đáp án nằm trọn trong đáp án kia (ví dụ 'tầng mạng' và 'tầng mạng network').
    # Chỉ áp dụng khi đáp án ngắn hơn có từ 4 ký tự trở lên, để tránh nhầm '7' trong '17'.
    if len(a) <= len(b):
        ngan, dai = a, b
    else:
        ngan, dai = b, a
    if len(ngan) >= 4 and ngan in dai:
        return 1.0

    return 0.0


# ============================================================
# CÔNG THỨC XẾP HẠNG CỦA TÌM KIẾM NGỮ NGHĨA (STR)
#   Total_Score = 0.7 x SimSTS + 0.15 x MatchBloom + 0.15 x MatchCLO
# ============================================================
TRONG_SO_NGU_NGHIA = 0.70
TRONG_SO_BLOOM = 0.15
TRONG_SO_CLO = 0.15


def tinh_diem_lien_quan(diem_ngu_nghia, khop_bloom, khop_clo):
    """Tính Total_Score của một câu trong tìm kiếm ngữ nghĩa.

    diem_ngu_nghia : cosine giữa câu truy vấn và câu trong kho (SimSTS)
    khop_bloom     : True nếu cùng mức Bloom người dùng chọn, False nếu khác,
                     None nếu người dùng KHÔNG chọn Bloom
    khop_clo       : tương tự cho CLO

    Nếu người dùng không chọn Bloom hoặc CLO thì bỏ thành phần đó và chia lại theo
    tổng trọng số còn dùng, để điểm vẫn trải đều từ 0 đến 1.
    """
    tu_so = TRONG_SO_NGU_NGHIA * diem_ngu_nghia
    mau_so = TRONG_SO_NGU_NGHIA

    if khop_bloom is not None:
        mau_so = mau_so + TRONG_SO_BLOOM
        if khop_bloom:
            tu_so = tu_so + TRONG_SO_BLOOM

    if khop_clo is not None:
        mau_so = mau_so + TRONG_SO_CLO
        if khop_clo:
            tu_so = tu_so + TRONG_SO_CLO

    return tu_so / mau_so
