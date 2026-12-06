package controller;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import service.ApiClient;
import service.TienIch;

/**
 * Trang thêm câu hỏi, địa chỉ: /them
 *  - Nút "Kiểm tra trùng" (hanhdong = kiemtra): gọi API /kiem-tra-trung, chưa lưu.
 *  - Nút "Lưu câu hỏi"    (hanhdong = luu)    : gọi API /them-cau-hoi để lưu vào kho.
 * Câu tự luận có thể có tối đa 5 ý con (a, b, c, d, e).
 */
@WebServlet(name = "ThemCauHoi", urlPatterns = {"/them"})
public class ThemCauHoi extends HttpServlet {

    // Số ý con tối đa trên form (phải bằng số khối ý trong them.jsp)
    private static final int SO_Y_TOI_DA = 5;

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        request.setCharacterEncoding("UTF-8");
        request.setAttribute("form", new HashMap<String, String>());
        TienIch.napDanhMuc(request);
        request.getRequestDispatcher("/them.jsp").forward(request, response);
    }

    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        request.setCharacterEncoding("UTF-8");
        Map<String, String> form = TienIch.docForm(request);
        request.setAttribute("form", form);
        TienIch.napDanhMuc(request);

        String hanhDong = form.get("hanhdong");

        if ("kiemtra".equals(hanhDong)) {
            // ----- Kiểm tra trùng -----
            try {
                Map<String, Object> yeuCau = taoYeuCau(request, form);
                String phamVi = TienIch.rongThanhNull(form.get("pham_vi"));
                yeuCau.put("pham_vi", phamVi == null ? "mon" : phamVi);
                yeuCau.put("so_ket_qua", 5);

                Map<String, Object> ketQua = ApiClient.guiDuLieu("/kiem-tra-trung", yeuCau);
                request.setAttribute("daKiemTra", Boolean.TRUE);
                request.setAttribute("mucDoTong", ketQua.get("muc_do_tong"));
                request.setAttribute("ketQua", ketQua.get("ket_qua"));
                request.setAttribute("theoY", ketQua.get("theo_y"));
            } catch (Exception e) {
                request.setAttribute("loi", "Không kiểm tra được: " + e.getMessage());
            }

        } else if ("luu".equals(hanhDong)) {
            // ----- Lưu câu hỏi -----
            try {
                Map<String, Object> yeuCau = taoYeuCau(request, form);
                Map<String, Object> ketQua = ApiClient.guiDuLieu("/them-cau-hoi", yeuCau);
                request.setAttribute("thongBao", "Đã lưu câu hỏi với mã " + ketQua.get("ma_cau_hoi"));
                request.setAttribute("form", new HashMap<String, String>());   // xoá form sau khi lưu
            } catch (Exception e) {
                request.setAttribute("loi", "Không lưu được: " + e.getMessage());
            }
        }

        request.getRequestDispatcher("/them.jsp").forward(request, response);
    }

    // Gom các ô của form thành một Map để gửi sang API (dùng chung cho kiểm tra và lưu)
    private Map<String, Object> taoYeuCau(HttpServletRequest request, Map<String, String> form) {
        Map<String, Object> yeuCau = new HashMap<String, Object>();
        yeuCau.put("ma_mon_hoc", form.get("ma_mon_hoc"));
        yeuCau.put("loai_cau_hoi", form.get("loai_cau_hoi"));
        yeuCau.put("ten_chuong", TienIch.rongThanhNull(form.get("ten_chuong")));
        yeuCau.put("chuong_lien_quan", TienIch.docDanhSachThamSo(request, "chuong_lien_quan"));
        yeuCau.put("bloom", TienIch.rongThanhNull(form.get("bloom")));
        yeuCau.put("clo", TienIch.rongThanhNull(form.get("clo")));
        yeuCau.put("noi_dung", form.get("noi_dung"));
        yeuCau.put("phuong_an_a", TienIch.rongThanhNull(form.get("phuong_an_a")));
        yeuCau.put("phuong_an_b", TienIch.rongThanhNull(form.get("phuong_an_b")));
        yeuCau.put("phuong_an_c", TienIch.rongThanhNull(form.get("phuong_an_c")));
        yeuCau.put("phuong_an_d", TienIch.rongThanhNull(form.get("phuong_an_d")));
        yeuCau.put("dap_an", TienIch.rongThanhNull(form.get("dap_an")));
        yeuCau.put("tu_khoa", TienIch.tachDanhSach(form.get("tu_khoa")));

        // Các ý con: chỉ lấy khi là câu tự luận và ý đó có nội dung
        List<Map<String, Object>> cacY = new ArrayList<Map<String, Object>>();
        if ("Tự luận".equals(form.get("loai_cau_hoi"))) {
            for (int i = 1; i <= SO_Y_TOI_DA; i++) {
                String noiDungY = TienIch.rongThanhNull(form.get("y" + i + "_noi_dung"));
                if (noiDungY == null) {
                    continue;
                }
                Map<String, Object> y = new HashMap<String, Object>();
                y.put("noi_dung", noiDungY);
                y.put("ten_chuong", TienIch.rongThanhNull(form.get("y" + i + "_ten_chuong")));
                y.put("bloom", TienIch.rongThanhNull(form.get("y" + i + "_bloom")));
                y.put("clo", TienIch.rongThanhNull(form.get("y" + i + "_clo")));
                y.put("dap_an", TienIch.rongThanhNull(form.get("y" + i + "_dap_an")));
                y.put("chuong_lien_quan",
                        TienIch.docDanhSachThamSo(request, "y" + i + "_chuong_lien_quan"));
                cacY.add(y);
            }
        }
        yeuCau.put("cac_y", cacY);
        return yeuCau;
    }
}
