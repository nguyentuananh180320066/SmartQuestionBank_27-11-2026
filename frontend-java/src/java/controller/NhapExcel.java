package controller;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.Part;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import service.ApiClient;

/**
 * Trang nhập câu hỏi từ file Excel, địa chỉ: /nhap
 *  - Mở trang (GET): hiện ô chọn file.
 *  - Bước 1 (POST, hanhdong = kiemtra): đọc file, gửi sang API để kiểm tra và so trùng, hiện bảng xem trước.
 *  - Bước 2 (POST, hanhdong = nap)    : nạp các câu giảng viên đã tích chọn.
 */
@WebServlet(name = "NhapExcel", urlPatterns = {"/nhap"})
@MultipartConfig(maxFileSize = 10 * 1024 * 1024, maxRequestSize = 12 * 1024 * 1024)
public class NhapExcel extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        request.getRequestDispatcher("/nhap.jsp").forward(request, response);
    }

    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        request.setCharacterEncoding("UTF-8");
        String hanhDong = request.getParameter("hanhdong");

        try {
            if ("kiemtra".equals(hanhDong)) {
                // ----- Bước 1: kiểm tra file -----
                Part tep = request.getPart("tep");
                if (tep == null || tep.getSize() == 0) {
                    throw new IllegalArgumentException("Chưa chọn file");
                }
                String tenTep = tep.getSubmittedFileName();
                if (tenTep == null || !tenTep.toLowerCase().endsWith(".xlsx")) {
                    throw new IllegalArgumentException("Chỉ nhận file Excel có đuôi .xlsx");
                }

                byte[] noiDung;
                try (InputStream luong = tep.getInputStream()) {
                    noiDung = luong.readAllBytes();
                }

                Map<String, Object> yeuCau = new HashMap<String, Object>();
                yeuCau.put("ten_tep", tenTep);
                yeuCau.put("noi_dung_base64", Base64.getEncoder().encodeToString(noiDung));

                Map<String, Object> baoCao = ApiClient.guiDuLieu("/nhap-excel/kiem-tra", yeuCau);
                request.setAttribute("baoCao", baoCao);

            } else if ("nap".equals(hanhDong)) {
                // ----- Bước 2: nạp các câu đã chọn -----
                String[] cacChon = request.getParameterValues("chon");
                if (cacChon == null || cacChon.length == 0) {
                    throw new IllegalArgumentException("Chưa chọn câu nào để nạp");
                }
                List<String> danhSachChon = new ArrayList<String>(Arrays.asList(cacChon));

                Map<String, Object> yeuCau = new HashMap<String, Object>();
                yeuCau.put("ma_phien", request.getParameter("ma_phien"));
                yeuCau.put("cac_ma_tam_chon", danhSachChon);

                Map<String, Object> ketQua = ApiClient.guiDuLieu("/nhap-excel/nap", yeuCau);
                request.setAttribute("ketQuaNap", ketQua);
            }
        } catch (Exception e) {
            request.setAttribute("loi", "Không xử lý được: " + e.getMessage());
        }

        request.getRequestDispatcher("/nhap.jsp").forward(request, response);
    }
}
