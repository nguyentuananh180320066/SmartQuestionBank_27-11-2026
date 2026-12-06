package service;

import jakarta.servlet.http.HttpServletRequest;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Các hàm nhỏ dùng chung cho Servlet và trang JSP.
 */
public class TienIch {

    // ============================================================
    // NHÓM 1: HÀM CƠ BẢN
    // ============================================================

    // Đổi các ký tự đặc biệt của HTML (<, >, &, ") để trang hiển thị an toàn.
    // Giá trị null thì trả về chuỗi rỗng.
    public static String esc(Object giaTri) {
        if (giaTri == null) {
            return "";
        }
        String chuoi = String.valueOf(giaTri);
        chuoi = chuoi.replace("&", "&amp;");
        chuoi = chuoi.replace("<", "&lt;");
        chuoi = chuoi.replace(">", "&gt;");
        chuoi = chuoi.replace("\"", "&quot;");
        return chuoi;
    }

    // Trả về " selected" nếu giá trị của option trùng giá trị đang chọn
    public static String selected(String giaTriOption, String giaTriDangChon) {
        if (giaTriOption != null && giaTriOption.equals(giaTriDangChon)) {
            return " selected";
        }
        return "";
    }

    // Giá trị null thì hiện dấu gạch ngang
    public static String hienGach(Object giaTri) {
        if (giaTri == null) {
            return "—";
        }
        return esc(giaTri);
    }

    // Gson đọc mọi số thành Double (2.0). Hàm này đổi lại thành số nguyên (2) để hiển thị.
    public static String soNguyen(Object giaTri) {
        if (giaTri instanceof Number) {
            return String.valueOf(((Number) giaTri).intValue());
        }
        return esc(giaTri);
    }

    // Hiển thị điểm: 10.0 -> 10, 1.3333 -> 1.33, 2.5 -> 2.5
    public static String diem(Object giaTri) {
        if (giaTri instanceof Number) {
            BigDecimal so = new BigDecimal(((Number) giaTri).doubleValue());
            so = so.setScale(2, RoundingMode.HALF_UP).stripTrailingZeros();
            return so.toPlainString();
        }
        return esc(giaTri);
    }

    // Chuỗi trống hoặc chỉ có dấu cách thì đổi thành null
    public static String rongThanhNull(String giaTri) {
        if (giaTri == null || giaTri.trim().isEmpty()) {
            return null;
        }
        return giaTri.trim();
    }

    // Đọc toàn bộ ô nhập của form vào một Map (tên ô -> giá trị đầu tiên)
    public static Map<String, String> docForm(HttpServletRequest request) {
        Map<String, String> form = new HashMap<String, String>();
        Map<String, String[]> cacThamSo = request.getParameterMap();
        for (Map.Entry<String, String[]> muc : cacThamSo.entrySet()) {
            String[] giaTri = muc.getValue();
            if (giaTri.length > 0) {
                form.put(muc.getKey(), giaTri[0]);
            }
        }
        return form;
    }

    // Đọc TẤT CẢ giá trị của một ô chọn nhiều (bỏ giá trị trống)
    public static List<String> docDanhSachThamSo(HttpServletRequest request, String ten) {
        List<String> ketQua = new ArrayList<String>();
        String[] mang = request.getParameterValues(ten);
        if (mang != null) {
            for (String giaTri : mang) {
                String sach = rongThanhNull(giaTri);
                if (sach != null) {
                    ketQua.add(sach);
                }
            }
        }
        return ketQua;
    }

    // Tập các giá trị người dùng đã chọn ở một ô (để đánh dấu selected khi hiện lại form)
    public static Set<String> tapGiaTri(HttpServletRequest request, String ten) {
        return new HashSet<String>(docDanhSachThamSo(request, ten));
    }

    // Tách một chuỗi cách nhau bằng dấu phẩy thành danh sách, ví dụ "osi, định tuyến"
    public static List<String> tachDanhSach(String chuoi) {
        List<String> ketQua = new ArrayList<String>();
        if (chuoi == null) {
            return ketQua;
        }
        for (String phan : chuoi.split(",")) {
            String sach = rongThanhNull(phan);
            if (sach != null) {
                ketQua.add(sach);
            }
        }
        return ketQua;
    }

    // ============================================================
    // NHÓM 2: DANH MỤC TỪ API
    // ============================================================

    // Lấy khoa, môn học, chương, CLO, Bloom từ API để đổ vào các ô chọn
    public static void napDanhMuc(HttpServletRequest request) {
        try {
            request.setAttribute("danhMuc", ApiClient.layDuLieu("/danh-muc"));
        } catch (Exception e) {
            // API Python chưa chạy: tạo danh mục rỗng để trang vẫn hiện được
            Map<String, Object> rong = new HashMap<String, Object>();
            rong.put("khoa", new ArrayList<Object>());
            rong.put("mon_hoc", new ArrayList<Object>());
            rong.put("chuong", new ArrayList<Object>());
            rong.put("clo", new ArrayList<Object>());
            rong.put("bloom", new ArrayList<Object>());
            rong.put("loai_cau_hoi", new ArrayList<Object>());
            request.setAttribute("danhMuc", rong);
            request.setAttribute("loi", "Không kết nối được API Python (FastAPI). "
                    + "Hãy kiểm tra uvicorn đã chạy chưa.");
        }
    }

    // Lấy một danh sách các Map (ví dụ danh sách môn học) từ kết quả API
    @SuppressWarnings("unchecked")
    public static List<Map<String, Object>> layDanhSachMap(Map<String, Object> goc, String khoa) {
        if (goc == null || goc.get(khoa) == null) {
            return new ArrayList<Map<String, Object>>();
        }
        return (List<Map<String, Object>>) goc.get(khoa);
    }

    // Lấy một danh sách chuỗi (ví dụ danh sách Bloom) từ kết quả API
    @SuppressWarnings("unchecked")
    public static List<String> layDanhSachChuoi(Map<String, Object> goc, String khoa) {
        if (goc == null || goc.get(khoa) == null) {
            return new ArrayList<String>();
        }
        return (List<String>) goc.get(khoa);
    }

    // ============================================================
    // NHÓM 3: TẠO CÁC THẺ <option> CHO Ô CHỌN
    // ============================================================

    // Tạo một thẻ <option>. thuocTinhThem là phần như ' data-mon="MMH0001"'
    private static String tuyChon(String giaTri, String nhan, Set<String> daChon, String thuocTinhThem) {
        StringBuilder sb = new StringBuilder();
        sb.append("<option value=\"").append(esc(giaTri)).append("\"").append(thuocTinhThem);
        if (daChon != null && daChon.contains(giaTri)) {
            sb.append(" selected");
        }
        sb.append(">").append(esc(nhan)).append("</option>\n");
        return sb.toString();
    }

    // Danh sách khoa
    public static String optionsKhoa(List<Map<String, Object>> ds, Set<String> daChon) {
        StringBuilder sb = new StringBuilder();
        for (Map<String, Object> khoa : ds) {
            String ma = String.valueOf(khoa.get("ma_khoa"));
            sb.append(tuyChon(ma, ma + " - " + khoa.get("ten_khoa"), daChon, ""));
        }
        return sb.toString();
    }

    // Danh sách môn học (kèm data-khoa để lọc theo khoa)
    public static String optionsMon(List<Map<String, Object>> ds, Set<String> daChon) {
        StringBuilder sb = new StringBuilder();
        for (Map<String, Object> mon : ds) {
            String ma = String.valueOf(mon.get("ma_mon_hoc"));
            String thuocTinh = " data-khoa=\"" + esc(mon.get("ma_khoa")) + "\"";
            sb.append(tuyChon(ma, ma + " - " + mon.get("ten_mon_hoc"), daChon, thuocTinh));
        }
        return sb.toString();
    }

    // Danh sách chương, giá trị gửi đi là TÊN chương (kèm data-mon để lọc theo môn)
    public static String optionsChuong(List<Map<String, Object>> ds, Set<String> daChon) {
        StringBuilder sb = new StringBuilder();
        for (Map<String, Object> chuong : ds) {
            String ten = String.valueOf(chuong.get("ten_chuong"));
            String thuocTinh = " data-mon=\"" + esc(chuong.get("ma_mon_hoc")) + "\"";
            sb.append(tuyChon(ten, ten, daChon, thuocTinh));
        }
        return sb.toString();
    }

    // Danh sách chương, giá trị gửi đi là MÃ chương (dùng cho bộ lọc tìm kiếm)
    public static String optionsChuongTheoMa(List<Map<String, Object>> ds, Set<String> daChon) {
        StringBuilder sb = new StringBuilder();
        for (Map<String, Object> chuong : ds) {
            String ma = soNguyen(chuong.get("ma_chuong"));
            String thuocTinh = " data-mon=\"" + esc(chuong.get("ma_mon_hoc")) + "\"";
            sb.append(tuyChon(ma, String.valueOf(chuong.get("ten_chuong")), daChon, thuocTinh));
        }
        return sb.toString();
    }

    // Danh sách CLO (kèm data-mon)
    public static String optionsClo(List<Map<String, Object>> ds, Set<String> daChon) {
        StringBuilder sb = new StringBuilder();
        for (Map<String, Object> clo : ds) {
            String ten = String.valueOf(clo.get("ten_clo"));
            String thuocTinh = " data-mon=\"" + esc(clo.get("ma_mon_hoc")) + "\"";
            sb.append(tuyChon(ten, ten, daChon, thuocTinh));
        }
        return sb.toString();
    }

    // Danh sách chuỗi đơn giản (ví dụ Bloom, loại câu hỏi)
    public static String optionsChuoi(List<String> ds, Set<String> daChon) {
        StringBuilder sb = new StringBuilder();
        for (String giaTri : ds) {
            sb.append(tuyChon(giaTri, giaTri, daChon, ""));
        }
        return sb.toString();
    }

    // ============================================================
    // NHÓM 4: HIỂN THỊ KẾT QUẢ KIỂM TRA TRÙNG
    // ============================================================

    // Tên lớp CSS tô màu theo mức độ trùng
    public static String lopMucDo(Object tenMuc) {
        String ten = String.valueOf(tenMuc);
        if ("Trùng hoàn toàn".equals(ten)) {
            return "muc-3";
        }
        if ("Trùng cao".equals(ten)) {
            return "muc-2";
        }
        if ("Trùng ít".equals(ten)) {
            return "muc-1";
        }
        return "muc-0";
    }

    // Bảng kết quả kiểm tra trùng (dùng cho cả câu và cho từng ý)
    public static String bangKetQuaTrung(List<Map<String, Object>> ds) {
        if (ds == null || ds.isEmpty()) {
            return "<p class=\"nho\">Không có câu nào trong phạm vi so sánh.</p>";
        }
        StringBuilder sb = new StringBuilder();
        sb.append("<table><tr><th>Mức độ</th><th>Điểm câu hỏi</th><th>Điểm đáp án</th>")
          .append("<th>Mã</th><th>Môn</th><th>Chương</th><th>Bloom</th>")
          .append("<th>Nội dung câu trong kho</th><th>Đáp án trong kho</th></tr>\n");
        for (Map<String, Object> r : ds) {
            String tienTo = "";
            if (r.get("ma_cau_cha") != null) {
                tienTo = "[Ý " + soNguyen(r.get("thu_tu_y")) + " của " + esc(r.get("ma_cau_cha")) + "] ";
            } else if (Boolean.TRUE.equals(r.get("la_cau_cha"))) {
                tienTo = "[Câu nhiều ý] ";
            }
            sb.append("<tr><td><span class=\"muc ").append(lopMucDo(r.get("muc_do"))).append("\">")
              .append(esc(r.get("muc_do"))).append("</span></td>")
              .append("<td>").append(esc(r.get("diem_cau_hoi"))).append("</td>")
              .append("<td>").append(hienGach(r.get("diem_dap_an"))).append("</td>")
              .append("<td>").append(esc(r.get("ma_cau_hoi"))).append("</td>")
              .append("<td>").append(esc(r.get("ma_mon_hoc"))).append("</td>")
              .append("<td>").append(esc(r.get("ten_chuong"))).append("</td>")
              .append("<td>").append(esc(r.get("bloom"))).append("</td>")
              .append("<td>").append(esc(tienTo)).append(esc(r.get("noi_dung"))).append("</td>")
              .append("<td>").append(esc(r.get("dap_an_kho"))).append("</td></tr>\n");
        }
        sb.append("</table>\n");
        return sb.toString();
    }
}
