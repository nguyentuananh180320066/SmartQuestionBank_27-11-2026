<%@page contentType="text/html" pageEncoding="UTF-8"%>
<%@page import="java.util.*, service.TienIch"%>
<%
    // Lấy dữ liệu do Servlet TimKiemNguNghia chuẩn bị sẵn
    Map<String, String> form = (Map<String, String>) request.getAttribute("form");
    if (form == null) {
        form = new HashMap<String, String>();
    }
    Map<String, Object> danhMuc = (Map<String, Object>) request.getAttribute("danhMuc");
    List<Map<String, Object>> dsKhoa = TienIch.layDanhSachMap(danhMuc, "khoa");
    List<Map<String, Object>> dsMon = TienIch.layDanhSachMap(danhMuc, "mon_hoc");
    List<Map<String, Object>> dsChuong = TienIch.layDanhSachMap(danhMuc, "chuong");
    List<Map<String, Object>> dsClo = TienIch.layDanhSachMap(danhMuc, "clo");
    List<String> dsBloom = TienIch.layDanhSachChuoi(danhMuc, "bloom");
    List<String> dsLoai = TienIch.layDanhSachChuoi(danhMuc, "loai_cau_hoi");

    List<Map<String, Object>> ketQua = (List<Map<String, Object>>) request.getAttribute("ketQua");
    String loi = (String) request.getAttribute("loi");
%>
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Tìm kiếm ngữ nghĩa</title>
    <link rel="stylesheet" href="<%= request.getContextPath() %>/css/style.css">
</head>
<body>
<%@include file="menu.jsp" %>

<main>
    <h1>Tìm kiếm câu hỏi theo ngữ nghĩa</h1>
    <p class="nho">Gõ điều bạn muốn tìm bằng lời của bạn, không cần khớp đúng từ khóa.
        Các bộ lọc bên dưới là tùy chọn. Muốn lọc theo chương hoặc CLO thì chọn môn trước.</p>

    <% if (loi != null) { %>
        <div class="loi"><%= TienIch.esc(loi) %></div>
    <% } %>

    <form method="post" action="<%= request.getContextPath() %>/timkiem">
        <label>Nội dung cần tìm</label>
        <input type="text" name="cau_truy_van" required
               value="<%= TienIch.esc(form.get("cau_truy_van")) %>"
               placeholder="Ví dụ: các thuật toán sắp xếp có độ phức tạp O(n log n)">

        <div class="hang">
            <div>
                <label>Khoa</label>
                <select name="ma_khoa" id="ma_khoa" onchange="locTheoKhoa()">
                    <option value="">-- Tất cả --</option>
                    <%= TienIch.optionsKhoa(dsKhoa, TienIch.tapGiaTri(request, "ma_khoa")) %>
                </select>
            </div>
            <div>
                <label>Môn học</label>
                <select name="ma_mon_hoc" id="ma_mon_hoc" onchange="locTheoMon()">
                    <option value="">-- Tất cả --</option>
                    <%= TienIch.optionsMon(dsMon, TienIch.tapGiaTri(request, "ma_mon_hoc")) %>
                </select>
            </div>
            <div>
                <label>Chương (chính hoặc liên quan)</label>
                <select name="ma_chuong" id="ma_chuong">
                    <option value="">-- Tất cả --</option>
                    <%= TienIch.optionsChuongTheoMa(dsChuong, TienIch.tapGiaTri(request, "ma_chuong")) %>
                </select>
            </div>
        </div>

        <div class="hang">
            <div>
                <label>Mức Bloom</label>
                <select name="bloom">
                    <option value="">-- Tất cả --</option>
                    <%= TienIch.optionsChuoi(dsBloom, TienIch.tapGiaTri(request, "bloom")) %>
                </select>
            </div>
            <div>
                <label>CLO</label>
                <select name="clo" id="clo">
                    <option value="">-- Tất cả --</option>
                    <%= TienIch.optionsClo(dsClo, TienIch.tapGiaTri(request, "clo")) %>
                </select>
            </div>
            <div>
                <label>Loại câu hỏi</label>
                <select name="loai_cau_hoi">
                    <option value="">-- Tất cả --</option>
                    <%= TienIch.optionsChuoi(dsLoai, TienIch.tapGiaTri(request, "loai_cau_hoi")) %>
                </select>
            </div>
            <div>
                <label>Từ khóa (cách nhau bằng dấu phẩy)</label>
                <input type="text" name="tu_khoa" value="<%= TienIch.esc(form.get("tu_khoa")) %>"
                       placeholder="ví dụ: osi, định tuyến">
            </div>
        </div>

        <div class="hang">
            <div>
                <label>Cách dùng Bloom và CLO</label>
                <select name="che_do_bloom_clo">
                    <option value="uu_tien"<%= TienIch.selected("uu_tien", form.get("che_do_bloom_clo") == null ? "uu_tien" : form.get("che_do_bloom_clo")) %>>Ưu tiên (cộng điểm, câu không khớp vẫn hiện nhưng xếp thấp hơn)</option>
                    <option value="cung"<%= TienIch.selected("cung", form.get("che_do_bloom_clo")) %>>Lọc cứng (chỉ hiện câu khớp)</option>
                </select>
            </div>
            <div>
                <p class="nho">Điểm tổng = 0.7 × điểm ngữ nghĩa + 0.15 × khớp Bloom + 0.15 × khớp CLO.
                    Chỉ tính phần Bloom và CLO mà bạn đã chọn.</p>
            </div>
        </div>

        <button type="submit">Tìm kiếm</button>
    </form>

    <% if (ketQua != null) { %>
        <% if (ketQua.isEmpty()) { %>
            <p>Không có kết quả.</p>
        <% } else { %>
            <table>
                <tr>
                    <th>Điểm tổng</th><th>Ngữ nghĩa</th><th>Mã</th><th>Môn</th><th>Chương</th><th>Bloom</th>
                    <th>CLO</th><th>Loại</th><th>Từ khóa</th><th>Nội dung câu hỏi</th>
                </tr>
                <% for (Map<String, Object> r : ketQua) {
                       List<String> lienQuan = (List<String>) r.get("chuong_lien_quan");
                       List<String> tuKhoa = (List<String>) r.get("tu_khoa");
                       List<Map<String, Object>> cacY = (List<Map<String, Object>>) r.get("cac_y");
                       Object khopBloom = r.get("khop_bloom");
                       Object khopClo = r.get("khop_clo");
                %>
                    <tr>
                        <td><%= TienIch.esc(r.get("diem")) %></td>
                        <td><%= TienIch.esc(r.get("diem_ngu_nghia")) %></td>
                        <td><%= TienIch.esc(r.get("ma_cau_hoi")) %></td>
                        <td><%= TienIch.esc(r.get("ma_mon_hoc")) %></td>
                        <td>
                            <%= TienIch.esc(r.get("ten_chuong")) %>
                            <% if (lienQuan != null && !lienQuan.isEmpty()) { %>
                                <div class="nho">Liên quan: <%= TienIch.esc(String.join("; ", lienQuan)) %></div>
                            <% } %>
                        </td>
                        <td><%= TienIch.esc(r.get("bloom")) %><%= khopBloom == null ? "" : (Boolean.TRUE.equals(khopBloom) ? " ✓" : " ✗") %></td>
                        <td><%= TienIch.esc(r.get("clo")) %><%= khopClo == null ? "" : (Boolean.TRUE.equals(khopClo) ? " ✓" : " ✗") %></td>
                        <td><%= TienIch.esc(r.get("loai_cau_hoi")) %></td>
                        <td><%= TienIch.esc(tuKhoa == null ? "" : String.join(", ", tuKhoa)) %></td>
                        <td>
                            <%= TienIch.esc(r.get("noi_dung")) %>
                            <% if (cacY != null && !cacY.isEmpty()) { %>
                                <ul class="cac-y">
                                    <% for (Map<String, Object> y : cacY) { %>
                                        <li>Ý <%= TienIch.soNguyen(y.get("thu_tu_y")) %>
                                            (<%= TienIch.esc(y.get("ten_chuong")) %>, <%= TienIch.esc(y.get("bloom")) %>):
                                            <%= TienIch.esc(y.get("noi_dung")) %></li>
                                    <% } %>
                                </ul>
                            <% } %>
                        </td>
                    </tr>
                <% } %>
            </table>
        <% } %>
    <% } %>
</main>

<script>
// Lọc danh sách môn theo khoa đã chọn
function locTheoKhoa() {
    var khoa = document.getElementById('ma_khoa').value;
    var cacMon = document.querySelectorAll('#ma_mon_hoc option[data-khoa]');
    for (var i = 0; i < cacMon.length; i++) {
        var khop = (khoa === '' || cacMon[i].getAttribute('data-khoa') === khoa);
        cacMon[i].hidden = !khop;
        cacMon[i].disabled = !khop;
        if (!khop && cacMon[i].selected) {
            cacMon[i].selected = false;
        }
    }
    locTheoMon();
}

// Lọc chương và CLO theo môn đã chọn (chưa chọn môn thì ẩn hết)
function locTheoMon() {
    var mon = document.getElementById('ma_mon_hoc').value;
    var cacOption = document.querySelectorAll('#ma_chuong option[data-mon], #clo option[data-mon]');
    for (var i = 0; i < cacOption.length; i++) {
        var khop = (mon !== '' && cacOption[i].getAttribute('data-mon') === mon);
        cacOption[i].hidden = !khop;
        cacOption[i].disabled = !khop;
        if (!khop && cacOption[i].selected) {
            cacOption[i].selected = false;
        }
    }
}

window.onload = function () { locTheoKhoa(); };
</script>
</body>
</html>
