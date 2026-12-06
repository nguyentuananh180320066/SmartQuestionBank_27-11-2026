<%@page contentType="text/html" pageEncoding="UTF-8"%>
<%@page import="java.util.*, service.TienIch"%>
<%
    // Lấy dữ liệu do Servlet ThemCauHoi chuẩn bị sẵn
    Map<String, String> form = (Map<String, String>) request.getAttribute("form");
    if (form == null) {
        form = new HashMap<String, String>();
    }
    Map<String, Object> danhMuc = (Map<String, Object>) request.getAttribute("danhMuc");
    List<Map<String, Object>> dsMon = TienIch.layDanhSachMap(danhMuc, "mon_hoc");
    List<Map<String, Object>> dsChuong = TienIch.layDanhSachMap(danhMuc, "chuong");
    List<Map<String, Object>> dsClo = TienIch.layDanhSachMap(danhMuc, "clo");
    List<String> dsBloom = TienIch.layDanhSachChuoi(danhMuc, "bloom");

    List<Map<String, Object>> ketQua = (List<Map<String, Object>>) request.getAttribute("ketQua");
    List<Map<String, Object>> theoY = (List<Map<String, Object>>) request.getAttribute("theoY");
    Boolean daKiemTra = (Boolean) request.getAttribute("daKiemTra");
    String mucDoTong = (String) request.getAttribute("mucDoTong");
    String loi = (String) request.getAttribute("loi");
    String thongBao = (String) request.getAttribute("thongBao");

    int soYToiDa = 5;   // phải bằng SO_Y_TOI_DA trong ThemCauHoi.java
%>
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Thêm câu hỏi</title>
    <link rel="stylesheet" href="<%= request.getContextPath() %>/css/style.css">
</head>
<body>
<%@include file="menu.jsp" %>

<main>
    <h1>Thêm câu hỏi mới</h1>
    <p class="nho">Bấm "Kiểm tra trùng" để xem các câu giống trong kho trước khi lưu.
        Chọn môn trước thì danh sách chương và CLO mới hiện ra.</p>

    <% if (loi != null) { %>
        <div class="loi"><%= TienIch.esc(loi) %></div>
    <% } %>
    <% if (thongBao != null) { %>
        <div class="ok"><%= TienIch.esc(thongBao) %></div>
    <% } %>

    <form method="post" action="<%= request.getContextPath() %>/them">
        <div class="hang">
            <div>
                <label>Môn học</label>
                <select name="ma_mon_hoc" id="ma_mon_hoc" required onchange="locTheoMon()">
                    <option value="">-- Chọn môn --</option>
                    <%= TienIch.optionsMon(dsMon, TienIch.tapGiaTri(request, "ma_mon_hoc")) %>
                </select>
            </div>
            <div>
                <label>Loại câu hỏi</label>
                <select name="loai_cau_hoi" id="loai_cau_hoi" onchange="hienYCon()">
                    <option value="Trắc nghiệm"<%= TienIch.selected("Trắc nghiệm", form.get("loai_cau_hoi")) %>>Trắc nghiệm</option>
                    <option value="Tự luận"<%= TienIch.selected("Tự luận", form.get("loai_cau_hoi")) %>>Tự luận</option>
                </select>
            </div>
            <div>
                <label>Phạm vi so sánh khi kiểm tra trùng</label>
                <select name="pham_vi">
                    <option value="mon"<%= TienIch.selected("mon", form.get("pham_vi")) %>>Cùng môn</option>
                    <option value="khoa"<%= TienIch.selected("khoa", form.get("pham_vi")) %>>Cùng khoa</option>
                </select>
            </div>
        </div>

        <div class="hang">
            <div>
                <label>Chương chính</label>
                <select name="ten_chuong" id="ten_chuong">
                    <option value="">-- Chọn chương --</option>
                    <%= TienIch.optionsChuong(dsChuong, TienIch.tapGiaTri(request, "ten_chuong")) %>
                </select>
            </div>
            <div>
                <label>Chương liên quan (giữ Ctrl để chọn nhiều)</label>
                <select name="chuong_lien_quan" multiple>
                    <%= TienIch.optionsChuong(dsChuong, TienIch.tapGiaTri(request, "chuong_lien_quan")) %>
                </select>
            </div>
            <div>
                <label>Mức Bloom</label>
                <select name="bloom">
                    <option value="">-- Chọn --</option>
                    <%= TienIch.optionsChuoi(dsBloom, TienIch.tapGiaTri(request, "bloom")) %>
                </select>
            </div>
            <div>
                <label>CLO</label>
                <select name="clo">
                    <option value="">-- Chọn --</option>
                    <%= TienIch.optionsClo(dsClo, TienIch.tapGiaTri(request, "clo")) %>
                </select>
            </div>
        </div>

        <label>Nội dung câu hỏi (câu nhiều ý thì ghi phần đề chung)</label>
        <textarea name="noi_dung" required><%= TienIch.esc(form.get("noi_dung")) %></textarea>

        <div class="hang">
            <div>
                <label>Phương án A</label>
                <input type="text" name="phuong_an_a" value="<%= TienIch.esc(form.get("phuong_an_a")) %>">
            </div>
            <div>
                <label>Phương án B</label>
                <input type="text" name="phuong_an_b" value="<%= TienIch.esc(form.get("phuong_an_b")) %>">
            </div>
        </div>
        <div class="hang">
            <div>
                <label>Phương án C</label>
                <input type="text" name="phuong_an_c" value="<%= TienIch.esc(form.get("phuong_an_c")) %>">
            </div>
            <div>
                <label>Phương án D</label>
                <input type="text" name="phuong_an_d" value="<%= TienIch.esc(form.get("phuong_an_d")) %>">
            </div>
        </div>

        <div class="hang">
            <div>
                <label>Đáp án</label>
                <input type="text" name="dap_an" value="<%= TienIch.esc(form.get("dap_an")) %>"
                       placeholder="Trắc nghiệm: gõ A, B, C hoặc D. Tự luận: gõ đáp án / hướng dẫn chấm">
            </div>
            <div>
                <label>Từ khóa (cách nhau bằng dấu phẩy)</label>
                <input type="text" name="tu_khoa" value="<%= TienIch.esc(form.get("tu_khoa")) %>"
                       placeholder="ví dụ: osi, định tuyến">
            </div>
        </div>

        <!-- Phần các ý con, chỉ hiện khi chọn loại Tự luận -->
        <div id="phan-y-con" style="display: none;">
            <h3>Các ý của câu tự luận (bỏ trống nếu câu chỉ có một ý)</h3>
            <% for (int i = 1; i <= soYToiDa; i++) { %>
                <div class="khung-y">
                    <h4>Ý <%= i %></h4>
                    <label>Nội dung ý <%= i %></label>
                    <textarea name="y<%= i %>_noi_dung"><%= TienIch.esc(form.get("y" + i + "_noi_dung")) %></textarea>
                    <div class="hang">
                        <div>
                            <label>Chương chính</label>
                            <select name="y<%= i %>_ten_chuong">
                                <option value="">-- Chọn chương --</option>
                                <%= TienIch.optionsChuong(dsChuong, TienIch.tapGiaTri(request, "y" + i + "_ten_chuong")) %>
                            </select>
                        </div>
                        <div>
                            <label>Chương liên quan</label>
                            <select name="y<%= i %>_chuong_lien_quan" multiple>
                                <%= TienIch.optionsChuong(dsChuong, TienIch.tapGiaTri(request, "y" + i + "_chuong_lien_quan")) %>
                            </select>
                        </div>
                        <div>
                            <label>Mức Bloom</label>
                            <select name="y<%= i %>_bloom">
                                <option value="">-- Chọn --</option>
                                <%= TienIch.optionsChuoi(dsBloom, TienIch.tapGiaTri(request, "y" + i + "_bloom")) %>
                            </select>
                        </div>
                        <div>
                            <label>CLO</label>
                            <select name="y<%= i %>_clo">
                                <option value="">-- Chọn --</option>
                                <%= TienIch.optionsClo(dsClo, TienIch.tapGiaTri(request, "y" + i + "_clo")) %>
                            </select>
                        </div>
                    </div>
                    <label>Đáp án ý <%= i %></label>
                    <input type="text" name="y<%= i %>_dap_an" value="<%= TienIch.esc(form.get("y" + i + "_dap_an")) %>">
                </div>
            <% } %>
        </div>

        <button type="submit" name="hanhdong" value="kiemtra" class="phu">Kiểm tra trùng</button>
        <button type="submit" name="hanhdong" value="luu">Lưu câu hỏi</button>
    </form>

    <% if (daKiemTra != null && ketQua != null) { %>
        <div class="tong-muc">
            Mức độ trùng cao nhất tìm thấy:
            <span class="muc <%= TienIch.lopMucDo(mucDoTong) %>"><%= TienIch.esc(mucDoTong) %></span>
        </div>

        <h3>So với cả câu</h3>
        <%= TienIch.bangKetQuaTrung(ketQua) %>

        <% if (theoY != null) { %>
            <% for (Map<String, Object> phan : theoY) { %>
                <h3>So riêng ý <%= TienIch.soNguyen(phan.get("thu_tu_y")) %></h3>
                <p class="nho"><%= TienIch.esc(phan.get("noi_dung")) %></p>
                <%= TienIch.bangKetQuaTrung((List<Map<String, Object>>) phan.get("ket_qua")) %>
            <% } %>
        <% } %>
    <% } %>
</main>

<script>
// Lọc chương và CLO theo môn đã chọn (chưa chọn môn thì ẩn hết)
function locTheoMon() {
    var mon = document.getElementById('ma_mon_hoc').value;
    var cacOption = document.querySelectorAll('option[data-mon]');
    for (var i = 0; i < cacOption.length; i++) {
        var khop = (mon !== '' && cacOption[i].getAttribute('data-mon') === mon);
        cacOption[i].hidden = !khop;
        cacOption[i].disabled = !khop;
        if (!khop && cacOption[i].selected) {
            cacOption[i].selected = false;
        }
    }
}

// Chỉ hiện phần các ý con khi chọn loại Tự luận
function hienYCon() {
    var loai = document.getElementById('loai_cau_hoi').value;
    var phan = document.getElementById('phan-y-con');
    if (loai === 'Tự luận') {
        phan.style.display = 'block';
    } else {
        phan.style.display = 'none';
    }
}

window.onload = function () {
    locTheoMon();
    hienYCon();
};
</script>
</body>
</html>
