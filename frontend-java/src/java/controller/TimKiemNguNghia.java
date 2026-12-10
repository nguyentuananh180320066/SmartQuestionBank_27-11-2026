package controller;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.HashMap;
import java.util.Map;
import service.ApiClient;
import service.TienIch;

/**
 * Trang tìm kiếm ngữ nghĩa, địa chỉ: /timkiem
 *  - Mở trang (GET): hiện form trống.
 *  - Bấm nút Tìm kiếm (POST): gọi API /tim-kiem-ngu-nghia rồi hiện kết quả.
 */
@WebServlet(name = "TimKiemNguNghia", urlPatterns = {"/timkiem"})
public class TimKiemNguNghia extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        xuLy(request, response, false);
    }

    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        xuLy(request, response, true);
    }

    private void xuLy(HttpServletRequest request, HttpServletResponse response, boolean coTimKiem)
            throws ServletException, IOException {
        request.setCharacterEncoding("UTF-8");      // để đọc đúng tiếng Việt
        Map<String, String> form = TienIch.docForm(request);
        request.setAttribute("form", form);         // giữ lại những gì người dùng đã nhập
        TienIch.napDanhMuc(request);

        if (coTimKiem) {
            try {
                Map<String, Object> yeuCau = new HashMap<String, Object>();
                yeuCau.put("cau_truy_van", form.get("cau_truy_van"));
                yeuCau.put("ma_khoa", TienIch.rongThanhNull(form.get("ma_khoa")));
                yeuCau.put("ma_mon_hoc", TienIch.rongThanhNull(form.get("ma_mon_hoc")));

                // Mã chương là số nguyên
                String maChuong = TienIch.rongThanhNull(form.get("ma_chuong"));
                if (maChuong != null) {
                    yeuCau.put("ma_chuong", Integer.parseInt(maChuong));
                }

                yeuCau.put("bloom", TienIch.rongThanhNull(form.get("bloom")));
                yeuCau.put("clo", TienIch.rongThanhNull(form.get("clo")));
                yeuCau.put("loai_cau_hoi", TienIch.rongThanhNull(form.get("loai_cau_hoi")));
                yeuCau.put("tu_khoa", TienIch.tachDanhSach(form.get("tu_khoa")));

                // Bloom và CLO: "uu_tien" = cộng điểm, "cung" = lọc cứng
                String cheDo = TienIch.rongThanhNull(form.get("che_do_bloom_clo"));
                yeuCau.put("che_do_bloom_clo", cheDo == null ? "uu_tien" : cheDo);
                yeuCau.put("so_ket_qua", 5);

                Map<String, Object> ketQua = ApiClient.guiDuLieu("/tim-kiem-ngu-nghia", yeuCau);
                request.setAttribute("ketQua", ketQua.get("ket_qua"));
            } catch (Exception e) {
                request.setAttribute("loi", "Không tìm kiếm được: " + e.getMessage());
            }
        }
        request.getRequestDispatcher("/timkiem.jsp").forward(request, response);
    }
}
