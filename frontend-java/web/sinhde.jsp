<%@page contentType="text/html" pageEncoding="UTF-8"%>
<%@page import="java.util.*, service.TienIch"%>
<%
    // Lấy dữ liệu do Servlet SinhDe chuẩn bị sẵn
    Map<String, String> form = (Map<String, String>) request.getAttribute("form");
    if (form == null) {
        form = new HashMap<String, String>();
    }
    Map<String, Object> danhMuc = (Map<String, Object>) request.getAttribute("danhMuc");
    List<Map<String, Object>> dsMon = TienIch.layDanhSachMap(danhMuc, "mon_hoc");

    Map<String, Object> de = (Map<String, Object>) request.getAttribute("de");
    String loi = (String) request.getAttribute("loi");

    // Tên trường in trên tiêu đề đề thi (đổi tại đây nếu cần)
    String tenTruong = "Trường ĐH Kinh tế - Kỹ thuật Công nghiệp";

    String dangDe = form.get("dang_de");
    if (dangDe == null) {
        dangDe = "3";
    }
%>
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Sinh đề thi</title>
    <link rel="stylesheet" href="<%= request.getContextPath() %>/css/style.css">
</head>
<body>
<%@include file="menu.jsp" %>

<main>
    <div class="khong-in">
        <h1>Sinh đề thi theo ma trận Bloom</h1>
        <p class="nho">Chọn dạng đề, nhập thông tin tiêu đề và ma trận. Hệ thống chọn câu hỏi ngẫu nhiên theo tỷ lệ Bloom,
            bỏ qua câu quá giống câu đã chọn và tránh các câu của đề đã sinh trước.</p>

        <% if (loi != null) { %>
            <div class="loi"><%= TienIch.esc(loi) %></div>
        <% } %>

        <form method="post" action="<%= request.getContextPath() %>/sinhde">
            <div class="hang">
                <div>
                    <label>Môn học</label>
                    <select name="ma_mon_hoc" required>
                        <option value="">-- Chọn môn --</option>
                        <%= TienIch.optionsMon(dsMon, TienIch.tapGiaTri(request, "ma_mon_hoc")) %>
                    </select>
                </div>
                <div>
                    <label>Dạng đề</label>
                    <select name="dang_de" id="dang_de" onchange="hienPhan()">
                        <option value="1"<%= TienIch.selected("1", dangDe) %>>1. Toàn tự luận</option>
                        <option value="2"<%= TienIch.selected("2", dangDe) %>>2. Toàn trắc nghiệm</option>
                        <option value="3"<%= TienIch.selected("3", dangDe) %>>3. Trắc nghiệm và tự luận</option>
                    </select>
                </div>
                <div>
                    <label>Tổng điểm của đề</label>
                    <input type="number" name="tong_diem" min="1" step="any" required value="<%= TienIch.esc(form.get("tong_diem")) %>">
                </div>
            </div>

            <div class="hang">
                <div>
                    <label>Tiêu đề đề thi</label>
                    <input type="text" name="tieu_de" required value="<%= TienIch.esc(form.get("tieu_de")) %>">
                </div>
                <div>
                    <label>Hệ</label>
                    <input type="text" name="he" value="<%= TienIch.esc(form.get("he")) %>">
                </div>
                <div>
                    <label>Học kỳ</label>
                    <input type="number" name="hoc_ky" min="1" value="<%= TienIch.esc(form.get("hoc_ky")) %>">
                </div>
                <div>
                    <label>Năm học</label>
                    <input type="text" name="nam_hoc" value="<%= TienIch.esc(form.get("nam_hoc")) %>">
                </div>
            </div>

            <div class="hang">
                <div>
                    <label>Đề số (để trống thì tự đánh số)</label>
                    <input type="text" name="so_de" value="<%= TienIch.esc(form.get("so_de")) %>">
                </div>
                <div>
                    <label>Thời gian làm bài (phút)</label>
                    <input type="number" name="thoi_gian_lam_bai" min="1" value="<%= TienIch.esc(form.get("thoi_gian_lam_bai")) %>">
                </div>
                <div>
                    <label>Ngưỡng loại câu giống (0 đến 1)</label>
                    <input type="text" name="nguong_trung" required value="<%= TienIch.esc(form.get("nguong_trung")) %>">
                </div>
                <div>
                    <label>Số đề trước cần tránh trùng</label>
                    <input type="number" name="so_de_truoc" min="0" required value="<%= TienIch.esc(form.get("so_de_truoc")) %>">
                </div>
            </div>

            <p>
                <label><input type="checkbox" name="duoc_dung_tai_lieu"<%= form.get("duoc_dung_tai_lieu") != null ? " checked" : "" %>> Cho phép sinh viên dùng tài liệu</label>
                <label><input type="checkbox" name="tranh_trung_de_truoc"<%= form.get("tranh_trung_de_truoc") != null ? " checked" : "" %>> Tránh trùng với các đề trước</label>
                <label><input type="checkbox" name="cho_phep_lap"<%= form.get("cho_phep_lap") != null ? " checked" : "" %>> Thiếu câu thì được dùng lại câu của đề trước</label>
                <label><input type="checkbox" name="luu_de"<%= form.get("luu_de") != null ? " checked" : "" %>> Lưu đề vào hệ thống</label>
            </p>

            <!-- Phần trắc nghiệm -->
            <div id="phan-tn" class="khung-y">
                <h4>Phần trắc nghiệm</h4>
                <div class="hang">
                    <div>
                        <label>Số câu</label>
                        <input type="number" name="tn_so_cau" min="1" value="<%= TienIch.esc(form.get("tn_so_cau")) %>">
                    </div>
                    <div id="o-diem-tn">
                        <label>Điểm của phần trắc nghiệm</label>
                        <input type="number" name="tn_diem" min="0" step="any" value="<%= TienIch.esc(form.get("tn_diem")) %>">
                    </div>
                </div>
                <label>Tỷ lệ các mức Bloom (%)</label>
                <div class="hang">
                    <div><span class="nho">Nhận biết</span>
                        <input type="number" name="tn_nb" min="0" step="any" value="<%= TienIch.esc(form.get("tn_nb")) %>"></div>
                    <div><span class="nho">Thông hiểu</span>
                        <input type="number" name="tn_th" min="0" step="any" value="<%= TienIch.esc(form.get("tn_th")) %>"></div>
                    <div><span class="nho">Vận dụng</span>
                        <input type="number" name="tn_vd" min="0" step="any" value="<%= TienIch.esc(form.get("tn_vd")) %>"></div>
                    <div><span class="nho">Vận dụng cao</span>
                        <input type="number" name="tn_vdc" min="0" step="any" value="<%= TienIch.esc(form.get("tn_vdc")) %>"></div>
                </div>
            </div>

            <!-- Phần tự luận -->
            <div id="phan-tl" class="khung-y">
                <h4>Phần tự luận</h4>
                <div class="hang">
                    <div>
                        <label>Số ý (câu nhiều ý đếm theo từng ý)</label>
                        <input type="number" name="tl_so_cau" min="1" value="<%= TienIch.esc(form.get("tl_so_cau")) %>">
                    </div>
                    <div></div>
                </div>
                <label>Tỷ lệ các mức Bloom (%)</label>
                <div class="hang">
                    <div><span class="nho">Nhận biết</span>
                        <input type="number" name="tl_nb" min="0" step="any" value="<%= TienIch.esc(form.get("tl_nb")) %>"></div>
                    <div><span class="nho">Thông hiểu</span>
                        <input type="number" name="tl_th" min="0" step="any" value="<%= TienIch.esc(form.get("tl_th")) %>"></div>
                    <div><span class="nho">Vận dụng</span>
                        <input type="number" name="tl_vd" min="0" step="any" value="<%= TienIch.esc(form.get("tl_vd")) %>"></div>
                    <div><span class="nho">Vận dụng cao</span>
                        <input type="number" name="tl_vdc" min="0" step="any" value="<%= TienIch.esc(form.get("tl_vdc")) %>"></div>
                </div>
            </div>

            <button type="submit">Sinh đề</button>
        </form>
    </div>

    <% if (de != null) {
           Map<String, Object> td = (Map<String, Object>) de.get("tieu_de_de");
           List<Map<String, Object>> cacPhan = (List<Map<String, Object>>) de.get("cac_phan");
           boolean nhieuPhan = cacPhan.size() > 1;
    %>

        <!-- Thông tin sinh đề (không in) -->
        <div class="khong-in">
            <div class="ok">
                Đã sinh đề số <%= TienIch.esc(td.get("so_de")) %>.
                <% if (de.get("ma_de_thi") != null) { %>
                    Đã lưu vào hệ thống (mã đề <%= TienIch.soNguyen(de.get("ma_de_thi")) %>).
                <% } else { %>
                    Đề chưa được lưu.
                <% } %>
                Điểm giống nhau cao nhất giữa hai câu trong đề: <%= TienIch.esc(de.get("diem_giong_nhat_trong_de")) %>.
                Đã xét <%= TienIch.soNguyen(de.get("so_de_truoc_da_xet")) %> đề trước,
                số câu trùng với đề trước: <%= TienIch.soNguyen(de.get("so_cau_trung_de_truoc")) %>.
            </div>
            <% for (Map<String, Object> phan : cacPhan) {
                   List<Map<String, Object>> thieu = (List<Map<String, Object>>) phan.get("thieu");
                   if (thieu != null) {
                       for (Map<String, Object> t : thieu) { %>
                <div class="canh-bao-hop">
                    <b><%= TienIch.esc(phan.get("ten_phan")) %></b>, mức <b><%= TienIch.esc(t.get("bloom")) %></b>:
                    cần <%= TienIch.soNguyen(t.get("can")) %>,
                    chỉ chọn được <%= TienIch.soNguyen(t.get("chon_duoc")) %>
                    (<%= TienIch.esc(t.get("ly_do")) %>).
                </div>
            <%     }
                   }
               } %>
            <button type="button" onclick="window.print()">In đề / Lưu PDF</button>
        </div>

        <!-- ĐỀ THI (phần này là phần được in) -->
        <div class="de-thi">
            <div class="dau-de">
                <div class="trai">
                    <%= TienIch.esc(tenTruong) %><br>
                    <b>Khoa <%= TienIch.esc(td.get("ten_khoa")) %></b>
                </div>
                <div class="giua">
                    <div class="tieu-de-de"><%= TienIch.esc(td.get("tieu_de")) %></div>
                    <div>Môn: <b><%= TienIch.esc(td.get("ten_mon_hoc")) %></b>
                        <% if (td.get("he") != null) { %> – Hệ: <b><%= TienIch.esc(td.get("he")) %></b><% } %></div>
                    <% if (td.get("thoi_gian_lam_bai") != null) { %>
                        <div><b>Thời gian làm bài: <%= TienIch.soNguyen(td.get("thoi_gian_lam_bai")) %> phút</b></div>
                    <% } %>
                    <% if (td.get("hoc_ky") != null || td.get("nam_hoc") != null) { %>
                        <div><i>(<% if (td.get("hoc_ky") != null) { %>học kỳ <%= TienIch.soNguyen(td.get("hoc_ky")) %><% } %><% if (td.get("hoc_ky") != null && td.get("nam_hoc") != null) { %>, <% } %><% if (td.get("nam_hoc") != null) { %>năm học <%= TienIch.esc(td.get("nam_hoc")) %><% } %>)</i></div>
                    <% } %>
                </div>
            </div>
            <div class="hang-ten">
                <div><b>Đề số: <%= TienIch.esc(td.get("so_de")) %></b></div>
                <div>Họ tên SV:………………………………… Phòng thi: ……………… Số BD……………</div>
            </div>
            <div class="luu-y">
                (Thí sinh <%= Boolean.TRUE.equals(td.get("duoc_dung_tai_lieu")) ? "được" : "không được" %> sử dụng tài liệu,
                cán bộ coi thi không giải thích gì thêm)
            </div>

            <% for (Map<String, Object> phan : cacPhan) {
                   List<Map<String, Object>> cacCau = (List<Map<String, Object>>) phan.get("cau_hoi");
            %>
                <% if (nhieuPhan) { %>
                    <div class="ten-phan"><%= TienIch.esc(phan.get("ten_phan")) %> (<%= TienIch.diem(phan.get("tong_diem")) %> điểm)</div>
                <% } else { %>
                    <div class="ten-phan">(Tổng điểm: <%= TienIch.diem(phan.get("tong_diem")) %> điểm)</div>
                <% } %>

                <% for (Map<String, Object> cau : cacCau) {
                       List<Map<String, Object>> cacY = (List<Map<String, Object>>) cau.get("cac_y");
                       Map<String, Object> phuongAn = (Map<String, Object>) cau.get("phuong_an");
                %>
                    <div class="cau">
                        <b>Câu <%= TienIch.soNguyen(cau.get("thu_tu")) %></b>
                        (<%= TienIch.diem(cau.get("diem")) %> điểm).
                        <%= TienIch.esc(cau.get("noi_dung")) %>

                        <% if (cacY != null && !cacY.isEmpty()) { %>
                            <ul class="cac-y-de">
                                <% for (Map<String, Object> y : cacY) {
                                       int thuTuY = ((Number) y.get("thu_tu_y")).intValue();
                                       char chuY = (char) ('a' + (thuTuY - 1));
                                %>
                                    <li><%= chuY %>) <%= TienIch.esc(y.get("noi_dung")) %>
                                        (<%= TienIch.diem(y.get("diem")) %> điểm)</li>
                                <% } %>
                            </ul>
                        <% } %>

                        <% if ("Trắc nghiệm".equals(cau.get("loai_cau_hoi")) && phuongAn != null) { %>
                            <ul class="pa">
                                <% String[] cacChu = {"A", "B", "C", "D"}; %>
                                <% for (String chu : cacChu) { %>
                                    <% if (phuongAn.get(chu) != null) { %>
                                        <li><%= chu %>. <%= TienIch.esc(phuongAn.get(chu)) %></li>
                                    <% } %>
                                <% } %>
                            </ul>
                        <% } %>
                    </div>
                <% } %>
            <% } %>

            <div class="het">-------------------------- Hết --------------------------</div>
            <div class="cuoi-de">
                <div>Duyệt</div>
                <div>Khoa <%= TienIch.esc(td.get("ten_khoa")) %></div>
            </div>
        </div>

        <!-- ĐÁP ÁN (không in cùng đề) -->
        <div class="khong-in dap-an-khung">
            <h3>Đáp án</h3>
            <% for (Map<String, Object> phan : cacPhan) {
                   List<Map<String, Object>> cacCau = (List<Map<String, Object>>) phan.get("cau_hoi");
            %>
                <p><b><%= TienIch.esc(phan.get("ten_phan")) %></b></p>
                <% for (Map<String, Object> cau : cacCau) {
                       List<Map<String, Object>> cacY = (List<Map<String, Object>>) cau.get("cac_y");
                %>
                    <div class="cau-hoi">
                        <b>Câu <%= TienIch.soNguyen(cau.get("thu_tu")) %></b>
                        <span class="nho">[<%= TienIch.esc(cau.get("ma_cau_hoi")) %> - <%= TienIch.esc(cau.get("bloom")) %>
                            <%= Boolean.TRUE.equals(cau.get("trung_de_truoc")) ? " - trùng đề trước" : "" %>]</span>
                        <% if (cacY != null && !cacY.isEmpty()) { %>
                            <% for (Map<String, Object> y : cacY) {
                                   int thuTuY = ((Number) y.get("thu_tu_y")).intValue();
                                   char chuY = (char) ('a' + (thuTuY - 1));
                            %>
                                <div><%= chuY %>) <%= TienIch.esc(y.get("dap_an")) %></div>
                            <% } %>
                        <% } else { %>
                            <div><%= TienIch.esc(cau.get("dap_an")) %></div>
                        <% } %>
                    </div>
                <% } %>
            <% } %>
        </div>
    <% } %>
</main>

<script>
// Hiện phần trắc nghiệm, tự luận theo dạng đề đã chọn
function hienPhan() {
    var dang = document.getElementById('dang_de').value;
    document.getElementById('phan-tn').style.display = (dang === '2' || dang === '3') ? 'block' : 'none';
    document.getElementById('phan-tl').style.display = (dang === '1' || dang === '3') ? 'block' : 'none';
    document.getElementById('o-diem-tn').style.display = (dang === '3') ? 'block' : 'none';
}
window.onload = function () { hienPhan(); };
</script>
</body>
</html>
