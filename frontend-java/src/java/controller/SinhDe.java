package controller;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import service.ApiClient;
import service.TienIch;

/**
 * Trang sinh đề thi, địa chỉ: /sinhde
 *  - Mở trang (GET): hiện form với giá trị mặc định.
 *  - Bấm nút Sinh đề (POST): gọi API /sinh-de rồi hiện đề thi.
 *
 * Ba dạng đề (ô dang_de):
 *   1 = toàn tự luận, 2 = toàn trắc nghiệm, 3 = phần I trắc nghiệm và phần II tự luận
 */
@WebServlet(name = "SinhDe", urlPatterns = {"/sinhde"})
public class SinhDe extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        request.setCharacterEncoding("UTF-8");

        // Giá trị mặc định hiện sẵn trong form
        Map<String, String> macDinh = new HashMap<String, String>();
        macDinh.put("dang_de", "3");
        macDinh.put("tieu_de", "ĐỀ THI KẾT THÚC HỌC PHẦN");
        macDinh.put("he", "ĐH");
        macDinh.put("hoc_ky", "1");
        macDinh.put("nam_hoc", "2023-2024");
        macDinh.put("so_de", "");
        macDinh.put("thoi_gian_lam_bai", "90");
        macDinh.put("tong_diem", "10");
        macDinh.put("nguong_trung", "0.70");
        macDinh.put("so_de_truoc", "3");
        macDinh.put("tranh_trung_de_truoc", "on");
        macDinh.put("cho_phep_lap", "on");
        macDinh.put("luu_de", "on");
        macDinh.put("tn_so_cau", "6");
        macDinh.put("tn_diem", "4");
        macDinh.put("tn_nb", "40");
        macDinh.put("tn_th", "30");
        macDinh.put("tn_vd", "20");
        macDinh.put("tn_vdc", "10");
        macDinh.put("tl_so_cau", "4");
        macDinh.put("tl_nb", "40");
        macDinh.put("tl_th", "30");
        macDinh.put("tl_vd", "20");
        macDinh.put("tl_vdc", "10");
        request.setAttribute("form", macDinh);

        TienIch.napDanhMuc(request);
        request.getRequestDispatcher("/sinhde.jsp").forward(request, response);
    }

    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        request.setCharacterEncoding("UTF-8");
        Map<String, String> form = TienIch.docForm(request);
        request.setAttribute("form", form);
        TienIch.napDanhMuc(request);

        try {
            int dangDe = Integer.parseInt(form.get("dang_de"));
            double tongDiem = Double.parseDouble(form.get("tong_diem"));

            // Các phần của đề, theo thứ tự: trắc nghiệm trước, tự luận sau
            List<Map<String, Object>> cacPhan = new ArrayList<Map<String, Object>>();
            if (dangDe == 2 || dangDe == 3) {
                double diemTn = tongDiem;
                if (dangDe == 3) {
                    diemTn = Double.parseDouble(form.get("tn_diem"));
                }
                cacPhan.add(taoPhan("Trắc nghiệm", form, "tn", diemTn));
            }
            if (dangDe == 1 || dangDe == 3) {
                double diemTl = tongDiem;
                if (dangDe == 3) {
                    diemTl = tongDiem - Double.parseDouble(form.get("tn_diem"));
                }
                if (diemTl <= 0) {
                    throw new IllegalArgumentException("Điểm phần trắc nghiệm phải nhỏ hơn tổng điểm");
                }
                cacPhan.add(taoPhan("Tự luận", form, "tl", diemTl));
            }

            Map<String, Object> yeuCau = new HashMap<String, Object>();
            yeuCau.put("ma_mon_hoc", form.get("ma_mon_hoc"));
            yeuCau.put("cac_phan", cacPhan);
            yeuCau.put("tieu_de", form.get("tieu_de"));
            yeuCau.put("he", TienIch.rongThanhNull(form.get("he")));
            String hocKy = TienIch.rongThanhNull(form.get("hoc_ky"));
            if (hocKy != null) {
                yeuCau.put("hoc_ky", Integer.parseInt(hocKy));
            }
            yeuCau.put("nam_hoc", TienIch.rongThanhNull(form.get("nam_hoc")));
            yeuCau.put("so_de", TienIch.rongThanhNull(form.get("so_de")));
            String thoiGian = TienIch.rongThanhNull(form.get("thoi_gian_lam_bai"));
            if (thoiGian != null) {
                yeuCau.put("thoi_gian_lam_bai", Integer.parseInt(thoiGian));
            }
            yeuCau.put("duoc_dung_tai_lieu", form.get("duoc_dung_tai_lieu") != null);
            yeuCau.put("nguong_trung", Double.parseDouble(form.get("nguong_trung")));
            yeuCau.put("tranh_trung_de_truoc", form.get("tranh_trung_de_truoc") != null);
            yeuCau.put("so_de_truoc", Integer.parseInt(form.get("so_de_truoc")));
            yeuCau.put("cho_phep_lap_neu_thieu", form.get("cho_phep_lap") != null);
            yeuCau.put("luu_de", form.get("luu_de") != null);

            Map<String, Object> ketQua = ApiClient.guiDuLieu("/sinh-de", yeuCau);
            request.setAttribute("de", ketQua);
        } catch (Exception e) {
            request.setAttribute("loi", "Không sinh được đề: " + e.getMessage());
        }

        request.getRequestDispatcher("/sinhde.jsp").forward(request, response);
    }

    // Tạo một phần của đề. tienTo là "tn" (trắc nghiệm) hoặc "tl" (tự luận)
    private Map<String, Object> taoPhan(String loaiCauHoi, Map<String, String> form,
                                        String tienTo, double tongDiem) {
        Map<String, Object> tyLeBloom = new LinkedHashMap<String, Object>();
        tyLeBloom.put("Nhận biết", Double.parseDouble(form.get(tienTo + "_nb")));
        tyLeBloom.put("Thông hiểu", Double.parseDouble(form.get(tienTo + "_th")));
        tyLeBloom.put("Vận dụng", Double.parseDouble(form.get(tienTo + "_vd")));
        tyLeBloom.put("Vận dụng cao", Double.parseDouble(form.get(tienTo + "_vdc")));

        Map<String, Object> phan = new HashMap<String, Object>();
        phan.put("loai_cau_hoi", loaiCauHoi);
        phan.put("tong_so_cau", Integer.parseInt(form.get(tienTo + "_so_cau")));
        phan.put("tong_diem", tongDiem);
        phan.put("ty_le_bloom", tyLeBloom);
        return phan;
    }
}
