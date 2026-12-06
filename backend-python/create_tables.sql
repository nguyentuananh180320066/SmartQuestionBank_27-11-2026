-- ============================================================
-- create_tables.sql  -  CƠ SỞ DỮ LIỆU (ĐỢT A, đã tách bảng)
-- Chạy trong pgAdmin: Query Tool của database ngan_hang_cau_hoi
--
-- CẢNH BÁO: file này XÓA các bảng cũ rồi tạo lại.
-- Dữ liệu cũ mất, nhưng nạp lại được từ file Excel bằng load_db.py.
-- ============================================================

CREATE EXTENSION IF NOT EXISTS vector;

-- ---------- Xóa bảng cũ (bảng con xóa trước, bảng cha xóa sau) ----------
DROP TABLE IF EXISTS LichSuKiemTraTrung CASCADE;
DROP TABLE IF EXISTS ChiTietDeThi CASCADE;
DROP TABLE IF EXISTS PhanDeThi CASCADE;
DROP TABLE IF EXISTS DeThi CASCADE;
DROP TABLE IF EXISTS ChuongLienQuan CASCADE;
DROP TABLE IF EXISTS CauHoi CASCADE;
DROP TABLE IF EXISTS CLO CASCADE;
DROP TABLE IF EXISTS Chuong CASCADE;
DROP TABLE IF EXISTS MonHoc CASCADE;
DROP TABLE IF EXISTS Khoa CASCADE;
DROP TABLE IF EXISTS MucDoBloom CASCADE;

-- ============================================================
-- NHÓM 1: DANH MỤC (ít thay đổi)
-- ============================================================

-- 1. Khoa
CREATE TABLE Khoa (
    MaKhoa   VARCHAR(20)  PRIMARY KEY,
    TenKhoa  VARCHAR(150) NOT NULL UNIQUE
);

-- 2. Môn học (mỗi môn thuộc một khoa)
CREATE TABLE MonHoc (
    MaMonHoc   VARCHAR(20)  PRIMARY KEY,
    TenMonHoc  VARCHAR(150) NOT NULL,
    MaKhoa     VARCHAR(20)  NOT NULL REFERENCES Khoa(MaKhoa),
    MoTa       TEXT
);

-- 3. Chương (mỗi chương thuộc một môn)
CREATE TABLE Chuong (
    MaChuong   INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    MaMonHoc   VARCHAR(20)  NOT NULL REFERENCES MonHoc(MaMonHoc),
    TenChuong  VARCHAR(250) NOT NULL,
    ThuTu      INTEGER NOT NULL DEFAULT 1,
    UNIQUE (MaMonHoc, TenChuong),
    UNIQUE (MaChuong, MaMonHoc)        -- để các bảng khác kiểm tra chương đúng môn
);

-- 4. Chuẩn đầu ra CLO (mỗi CLO thuộc một môn)
CREATE TABLE CLO (
    MaCLO      INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    MaMonHoc   VARCHAR(20) NOT NULL REFERENCES MonHoc(MaMonHoc),
    TenCLO     VARCHAR(20) NOT NULL,   -- ví dụ CLO1
    MoTa       TEXT,
    UNIQUE (MaMonHoc, TenCLO),
    UNIQUE (MaCLO, MaMonHoc)           -- để bảng CauHoi kiểm tra CLO đúng môn
);

-- 5. Mức độ nhận thức Bloom (danh mục cố định, 4 dòng)
CREATE TABLE MucDoBloom (
    MaMucDo   SMALLINT    PRIMARY KEY,
    TenMucDo  VARCHAR(50) NOT NULL UNIQUE,
    MoTa      TEXT
);

INSERT INTO MucDoBloom (MaMucDo, TenMucDo, MoTa) VALUES
    (1, 'Nhận biết',    'Nhớ lại khái niệm, định nghĩa, sự kiện'),
    (2, 'Thông hiểu',   'Giải thích, so sánh, diễn đạt lại bằng lời của mình'),
    (3, 'Vận dụng',     'Áp dụng kiến thức vào tình huống cụ thể'),
    (4, 'Vận dụng cao', 'Phân tích, đánh giá, thiết kế trong tình huống mới');

-- ============================================================
-- NHÓM 2: NGÂN HÀNG CÂU HỎI (bảng trung tâm)
-- ============================================================

-- Mỗi dòng là MỘT câu hỏi. Có ba loại dòng:
--   (a) câu đơn: MaCauCha và ThuTuY để trống
--   (b) câu cha: câu tự luận nhiều ý, chứa phần đề chung
--   (c) ý con:   có MaCauCha trỏ tới câu cha, ThuTuY là thứ tự ý (1 = a, 2 = b ...)
CREATE TABLE CauHoi (
    MaCauHoi    VARCHAR(20) PRIMARY KEY,
    MaMonHoc    VARCHAR(20) NOT NULL REFERENCES MonHoc(MaMonHoc),
    MaChuong    INTEGER     NOT NULL,              -- chương CHÍNH
    MaMucDo     SMALLINT    NOT NULL REFERENCES MucDoBloom(MaMucDo),
    MaCLO       INTEGER,                           -- có thể để trống
    LoaiCauHoi  VARCHAR(30) NOT NULL CHECK (LoaiCauHoi IN ('Trắc nghiệm', 'Tự luận')),
    MaCauCha    VARCHAR(20) REFERENCES CauHoi(MaCauHoi),
    ThuTuY      SMALLINT,
    NoiDung     TEXT NOT NULL,
    PhuongAnA   TEXT,
    PhuongAnB   TEXT,
    PhuongAnC   TEXT,
    PhuongAnD   TEXT,
    DapAn       TEXT,                              -- trắc nghiệm: A/B/C/D; tự luận: nội dung
    TuKhoa      TEXT[],                            -- mảng từ khóa, ví dụ {osi,định tuyến}
    EmbedText   TEXT NOT NULL,                     -- văn bản đã làm sạch dùng để sinh vector
    Embedding   vector(1024),                      -- vector BGE-M3
    TrangThai   BOOLEAN   NOT NULL DEFAULT TRUE,   -- FALSE = đã ẩn
    NgayTao     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    -- Có MaCauCha thì phải có ThuTuY và ngược lại
    CHECK ((MaCauCha IS NULL) = (ThuTuY IS NULL)),

    -- Bắt buộc chương và CLO phải thuộc ĐÚNG môn của câu hỏi
    FOREIGN KEY (MaChuong, MaMonHoc) REFERENCES Chuong(MaChuong, MaMonHoc),
    FOREIGN KEY (MaCLO,    MaMonHoc) REFERENCES CLO(MaCLO, MaMonHoc),

    UNIQUE (MaCauHoi, MaMonHoc)                    -- để bảng ChuongLienQuan kiểm tra
);

-- Các chương LIÊN QUAN của một câu hỏi (kiến thức nền, ngoài chương chính)
CREATE TABLE ChuongLienQuan (
    MaCauHoi  VARCHAR(20) NOT NULL,
    MaMonHoc  VARCHAR(20) NOT NULL,
    MaChuong  INTEGER     NOT NULL,
    PRIMARY KEY (MaCauHoi, MaChuong),
    FOREIGN KEY (MaCauHoi, MaMonHoc) REFERENCES CauHoi(MaCauHoi, MaMonHoc) ON DELETE CASCADE,
    FOREIGN KEY (MaChuong, MaMonHoc) REFERENCES Chuong(MaChuong, MaMonHoc)
);

-- ============================================================
-- NHÓM 3: ĐỀ THI VÀ NHẬT KÝ
-- ============================================================

-- Đề thi đã sinh (thông tin tiêu đề đề thi)
CREATE TABLE DeThi (
    MaDeThi           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    MaMonHoc          VARCHAR(20)  NOT NULL REFERENCES MonHoc(MaMonHoc),
    TieuDe            VARCHAR(200) NOT NULL,       -- ví dụ: Đề thi kết thúc học phần
    He                VARCHAR(20),                 -- ví dụ: ĐH, CĐ
    HocKy             SMALLINT,
    NamHoc            VARCHAR(20),                 -- ví dụ: 2023-2024
    SoDe              VARCHAR(10),                 -- ví dụ: 1, 2, A, B
    ThoiGianLamBai    INTEGER,                     -- phút
    DuocDungTaiLieu   BOOLEAN NOT NULL DEFAULT FALSE,
    TongDiem          NUMERIC(4,1) NOT NULL DEFAULT 10,
    NguongTrung       NUMERIC(3,2) NOT NULL DEFAULT 0.70,
    NgayTao           TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Các phần của đề: đề toàn tự luận hoặc toàn trắc nghiệm có 1 phần,
-- đề kết hợp có 2 phần (I trắc nghiệm, II tự luận)
CREATE TABLE PhanDeThi (
    MaPhan       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    MaDeThi      BIGINT NOT NULL REFERENCES DeThi(MaDeThi) ON DELETE CASCADE,
    SoPhan       SMALLINT NOT NULL,
    TenPhan      VARCHAR(100),                     -- ví dụ: Phần I. Trắc nghiệm
    LoaiCauHoi   VARCHAR(30) NOT NULL CHECK (LoaiCauHoi IN ('Trắc nghiệm', 'Tự luận')),
    TongDiem     NUMERIC(4,1),
    UNIQUE (MaDeThi, SoPhan)
);

-- Các câu hỏi (hoặc ý con) nằm trong từng phần của đề
CREATE TABLE ChiTietDeThi (
    MaPhan    BIGINT      NOT NULL REFERENCES PhanDeThi(MaPhan) ON DELETE CASCADE,
    MaCauHoi  VARCHAR(20) NOT NULL REFERENCES CauHoi(MaCauHoi),
    ThuTu     INTEGER     NOT NULL,
    Diem      NUMERIC(4,2),
    PRIMARY KEY (MaPhan, MaCauHoi)
);

-- Nhật ký kiểm tra trùng (dùng lấy số liệu cho báo cáo)
CREATE TABLE LichSuKiemTraTrung (
    MaLichSu        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    NoiDungKiemTra  TEXT NOT NULL,                -- câu mới đem đi kiểm tra
    MaCauHoiTrung   VARCHAR(20) REFERENCES CauHoi(MaCauHoi),
    DiemCauHoi      NUMERIC(4,3),                 -- độ giống của câu hỏi
    DiemDapAn       NUMERIC(4,3),                 -- độ giống của đáp án (có thể trống)
    KetLuan         VARCHAR(30) CHECK (KetLuan IN
                    ('Không trùng', 'Trùng ít', 'Trùng cao', 'Trùng hoàn toàn')),
    NgayKiemTra     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================
-- CHỈ MỤC (giúp truy vấn nhanh khi kho lớn)
-- ============================================================

-- Tìm Top-k theo vector (cosine)
CREATE INDEX idx_cauhoi_embedding ON CauHoi USING hnsw (Embedding vector_cosine_ops);

-- Lọc theo từ khóa
CREATE INDEX idx_cauhoi_tukhoa ON CauHoi USING gin (TuKhoa);

-- Lọc theo môn, chương, Bloom, CLO, loại câu hỏi, câu cha
CREATE INDEX idx_cauhoi_mon     ON CauHoi (MaMonHoc);
CREATE INDEX idx_cauhoi_chuong  ON CauHoi (MaChuong);
CREATE INDEX idx_cauhoi_mucdo   ON CauHoi (MaMucDo);
CREATE INDEX idx_cauhoi_clo     ON CauHoi (MaCLO);
CREATE INDEX idx_cauhoi_loai    ON CauHoi (LoaiCauHoi);
CREATE INDEX idx_cauhoi_cacha   ON CauHoi (MaCauCha);
