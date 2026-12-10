<%@page contentType="text/html" pageEncoding="UTF-8"%>
<%@page import="java.util.*, service.TienIch"%>
<%
    // Lấy dữ liệu do Servlet NhapExcel chuẩn bị sẵn
    Map<String, Object> baoCao = (Map<String, Object>) request.getAttribute("baoCao");
    Map<String, Object> ketQuaNap = (Map<String, Object>) request.getAttribute("ketQuaNap");
    String loi = (String) request.getAttribute("loi");

    // Tên các mức độ trùng theo thứ tự 0 đến 3
    String[] cacMuc = {"Không trùng", "Trùng ít", "Trùng cao", "Trùng hoàn toàn"};
%>
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Nhập từ Excel</title>
    <link rel="stylesheet" href="<%= request.getContextPath() %>/css/style.css">
</head>
<body>
<%@include file="menu.jsp" %>

<main>
    <h1>Nhập câu hỏi từ file Excel</h1>
    <p class="nho">Tải lên file Excel đầy đủ các sheet (Khoa, MonHoc, Chuong, CLO, CauHoi). Hệ thống kiểm tra lỗi,
        so từng câu với kho và với các câu khác trong file, rồi bạn tự quyết định nạp câu nào.
        Mã câu hỏi trong file chỉ là mã tạm, hệ thống sẽ cấp mã mới khi nạp.</p>

    <% if (loi != null) { %>
        <div class="loi"><%= TienIch.esc(loi) %></div>
    <% } %>

    <form method="post" action="<%= request.getContextPath() %>/nhap" enctype="multipart/form-data">
        <input type="hidden" name="hanhdong" value="kiemtra">
        <label>Chọn file Excel (.xlsx)</label>
        <input type="file" name="tep" accept=".xlsx" required>
        <button type="submit">Kiểm tra file</button>
        <a class="nut" href="<%= request.getContextPath() %>/mau/mau_nhap_cau_hoi.xlsx">Tải file mẫu</a>
    </form>

    <%-- ============ KẾT QUẢ SAU KHI NẠP ============ --%>
    <% if (ketQuaNap != null) {
           List<Map<String, Object>> cacDong = (List<Map<String, Object>>) ketQuaNap.get("ket_qua");
    %>
        <div class="ok">
            Đã nạp <b><%= TienIch.soNguyen(ketQuaNap.get("so_cau_nap")) %></b> câu
            và <b><%= TienIch.soNguyen(ketQuaNap.get("so_y_con")) %></b> ý con vào kho.
        </div>
        <h3>Đối chiếu mã câu hỏi</h3>
        <table>
            <tr><th>Mã tạm trong file</th><th>Mã trong kho</th><th>Loại</th><th>Nội dung</th></tr>
            <% for (Map<String, Object> dong : cacDong) { %>
                <tr>
                    <td><%= TienIch.esc(dong.get("ma_tam")) %></td>
                    <td><b><%= TienIch.esc(dong.get("ma_thuc")) %></b></td>
                    <td><%= Boolean.TRUE.equals(dong.get("la_y_con")) ? "Ý con" : "Câu hỏi" %></td>
                    <td><%= TienIch.esc(dong.get("noi_dung")) %></td>
                </tr>
            <% } %>
        </table>
        <p><a href="<%= request.getContextPath() %>/timkiem">Sang trang tìm kiếm để xem các câu vừa nạp</a></p>
    <% } %>

    <%-- ============ BÁO CÁO KIỂM TRA FILE ============ --%>
    <% if (baoCao != null) {
           List<String> dsLoi = (List<String>) baoCao.get("loi");
           List<String> dsCanhBao = (List<String>) baoCao.get("canh_bao");
           String maPhien = (String) baoCao.get("ma_phien");
           Map<String, Object> tomTat = (Map<String, Object>) baoCao.get("tom_tat");
           List<Map<String, Object>> cacCau = (List<Map<String, Object>>) baoCao.get("cac_cau");
    %>

        <% if (dsLoi != null && !dsLoi.isEmpty()) { %>
            <div class="loi">
                <b>File có <%= dsLoi.size() %> lỗi, hãy sửa file rồi tải lên lại:</b>
                <ul>
                    <% for (String dong : dsLoi) { %>
                        <li><%= TienIch.esc(dong) %></li>
                    <% } %>
                </ul>
            </div>
        <% } %>

        <% if (dsCanhBao != null && !dsCanhBao.isEmpty()) { %>
            <div class="canh-bao-hop">
                <ul>
                    <% for (String dong : dsCanhBao) { %>
                        <li><%= TienIch.esc(dong) %></li>
                    <% } %>
                </ul>
            </div>
        <% } %>

        <% if (maPhien != null && tomTat != null) {
               Map<String, Object> theoMuc = (Map<String, Object>) tomTat.get("theo_muc");
               Map<String, Object> danhMucMoi = (Map<String, Object>) tomTat.get("danh_muc_moi");
        %>
            <div class="ok tom-tat">
                File hợp lệ: <b><%= TienIch.soNguyen(tomTat.get("so_cau")) %></b> câu
                (<%= TienIch.soNguyen(tomTat.get("so_y_con")) %> ý con).
                Danh mục sẽ thêm mới: <%= TienIch.soNguyen(danhMucMoi.get("khoa")) %> khoa,
                <%= TienIch.soNguyen(danhMucMoi.get("mon_hoc")) %> môn,
                <%= TienIch.soNguyen(danhMucMoi.get("chuong")) %> chương,
                <%= TienIch.soNguyen(danhMucMoi.get("clo")) %> CLO.
                <div>
                    <% for (int m = 0; m < cacMuc.length; m++) { %>
                        <span class="muc <%= TienIch.lopMucDo(cacMuc[m]) %>"><%= cacMuc[m] %>: <%= TienIch.soNguyen(theoMuc.get(cacMuc[m])) %></span>
                    <% } %>
                </div>
            </div>

            <form method="post" action="<%= request.getContextPath() %>/nhap">
                <input type="hidden" name="hanhdong" value="nap">
                <input type="hidden" name="ma_phien" value="<%= TienIch.esc(maPhien) %>">

                <div class="chon-nhanh">
                    <button type="button" class="phu" onclick="chonTheoMuc(3)">Chọn tất cả</button>
                    <button type="button" class="phu" onclick="boChonTatCa()">Bỏ chọn tất cả</button>
                    <button type="button" class="phu" onclick="chonTheoMuc(0)">Chỉ chọn câu không trùng</button>
                    <button type="button" class="phu" onclick="chonTheoMuc(1)">Chọn không trùng và trùng ít</button>
                    Lọc bảng:
                    <select id="loc-muc" onchange="locTheoMuc()">
                        <option value="">Tất cả mức</option>
                        <% for (int m = 0; m < cacMuc.length; m++) { %>
                            <option value="<%= m %>"><%= cacMuc[m] %></option>
                        <% } %>
                    </select>
                    <span class="nho" id="dem-chon"></span>
                </div>

                <table>
                    <tr>
                        <th>Chọn</th><th>Dòng</th><th>Mã tạm</th><th>Môn / Chương</th><th>Bloom</th>
                        <th>Nội dung</th><th>Mức độ trùng</th><th>Câu giống nhất</th>
                    </tr>
                    <% for (Map<String, Object> cau : cacCau) {
                           int muc = ((Number) cau.get("muc")).intValue();
                           List<Map<String, Object>> cacY = (List<Map<String, Object>>) cau.get("cac_y");
                           Map<String, Object> gn = (Map<String, Object>) cau.get("giong_nhat");
                    %>
                        <tr data-muc="<%= muc %>">
                            <td><input type="checkbox" class="chon-cau" name="chon" data-muc="<%= muc %>"
                                       value="<%= TienIch.esc(cau.get("ma_tam")) %>"<%= muc <= 1 ? " checked" : "" %> onchange="capNhatDem()"></td>
                            <td><%= TienIch.soNguyen(cau.get("dong")) %></td>
                            <td><%= TienIch.esc(cau.get("ma_tam")) %></td>
                            <td><%= TienIch.esc(cau.get("ma_mon_hoc")) %><div class="nho"><%= TienIch.esc(cau.get("ten_chuong")) %></div></td>
                            <td><%= TienIch.esc(cau.get("bloom")) %><div class="nho"><%= TienIch.esc(cau.get("loai_cau_hoi")) %></div></td>
                            <td>
                                <%= TienIch.esc(cau.get("noi_dung")) %>
                                <% if (cacY != null && !cacY.isEmpty()) { %>
                                    <ul class="cac-y">
                                        <% for (Map<String, Object> y : cacY) { %>
                                            <li>Ý <%= TienIch.soNguyen(y.get("thu_tu_y")) %>:
                                                <%= TienIch.esc(y.get("noi_dung")) %>
                                                <span class="muc <%= TienIch.lopMucDo(y.get("muc_do")) %>"><%= TienIch.esc(y.get("muc_do")) %></span></li>
                                        <% } %>
                                    </ul>
                                <% } %>
                            </td>
                            <td><span class="muc <%= TienIch.lopMucDo(cau.get("muc_do")) %>"><%= TienIch.esc(cau.get("muc_do")) %></span></td>
                            <td>
                                <% if (gn != null) { %>
                                    <% if ("kho".equals(gn.get("nguon"))) { %>
                                        <b>Trong kho:</b> <%= TienIch.esc(gn.get("ma")) %>
                                    <% } else { %>
                                        <b>Trong file:</b> dòng <%= TienIch.soNguyen(gn.get("dong")) %> (<%= TienIch.esc(gn.get("ma")) %>)
                                    <% } %>
                                    <div class="nho">Điểm câu hỏi: <%= TienIch.esc(gn.get("diem_cau_hoi")) %>,
                                        điểm đáp án: <%= TienIch.hienGach(gn.get("diem_dap_an")) %></div>
                                    <div><%= TienIch.esc(gn.get("noi_dung")) %></div>
                                <% } else { %>
                                    —
                                <% } %>
                            </td>
                        </tr>
                    <% } %>
                </table>

                <button type="submit">Nạp các câu đã chọn</button>
            </form>
        <% } %>
    <% } %>
</main>

<script>
// Chọn các câu có mức độ trùng từ 0 đến mucToiDa
function chonTheoMuc(mucToiDa) {
    var cacO = document.querySelectorAll('.chon-cau');
    for (var i = 0; i < cacO.length; i++) {
        cacO[i].checked = (parseInt(cacO[i].getAttribute('data-muc')) <= mucToiDa);
    }
    capNhatDem();
}

function boChonTatCa() {
    var cacO = document.querySelectorAll('.chon-cau');
    for (var i = 0; i < cacO.length; i++) {
        cacO[i].checked = false;
    }
    capNhatDem();
}

// Chỉ hiện các dòng thuộc mức độ trùng đã chọn
function locTheoMuc() {
    var muc = document.getElementById('loc-muc').value;
    var cacDong = document.querySelectorAll('tr[data-muc]');
    for (var i = 0; i < cacDong.length; i++) {
        var hien = (muc === '' || cacDong[i].getAttribute('data-muc') === muc);
        cacDong[i].style.display = hien ? '' : 'none';
    }
}

// Hiện số câu đang được chọn
function capNhatDem() {
    var dem = document.querySelectorAll('.chon-cau:checked').length;
    var tong = document.querySelectorAll('.chon-cau').length;
    var phanTu = document.getElementById('dem-chon');
    if (phanTu) {
        phanTu.textContent = 'Đã chọn ' + dem + ' trên ' + tong + ' câu';
    }
}

window.onload = function () { capNhatDem(); };
</script>
</body>
</html>
