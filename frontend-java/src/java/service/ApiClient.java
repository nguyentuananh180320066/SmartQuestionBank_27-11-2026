package service;

import com.google.gson.Gson;
import com.google.gson.reflect.TypeToken;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.lang.reflect.Type;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.Map;

/**
 * Lớp này chỉ có một việc: gọi sang API Python (FastAPI) và đọc kết quả JSON.
 * Dữ liệu gửi đi và nhận về đều là Map (cặp tên - giá trị, giống JSON).
 * Cần thư viện Gson (gson-2.10.1.jar) để đổi qua lại giữa Map và JSON.
 */
public class ApiClient {

    // Địa chỉ API Python. Đổi tại đây nếu API chạy ở máy hoặc cổng khác.
    public static final String API_URL = "http://localhost:8000";

    private static final Gson GSON = new Gson();
    private static final Type KIEU_MAP = new TypeToken<Map<String, Object>>() { }.getType();

    // Gọi GET, ví dụ: layDuLieu("/danh-muc")
    public static Map<String, Object> layDuLieu(String duongDan) throws IOException {
        String ketQua = guiYeuCau("GET", duongDan, null);
        return GSON.fromJson(ketQua, KIEU_MAP);
    }

    // Gọi POST: đổi Map thành JSON rồi gửi đi, ví dụ: guiDuLieu("/sinh-de", map)
    public static Map<String, Object> guiDuLieu(String duongDan, Map<String, Object> noiDung) throws IOException {
        String json = GSON.toJson(noiDung);
        String ketQua = guiYeuCau("POST", duongDan, json);
        return GSON.fromJson(ketQua, KIEU_MAP);
    }

    // Hàm dùng chung: mở kết nối, gửi yêu cầu, đọc kết quả
    private static String guiYeuCau(String phuongThuc, String duongDan, String json) throws IOException {
        URL url = new URL(API_URL + duongDan);
        HttpURLConnection ketNoi = (HttpURLConnection) url.openConnection();
        ketNoi.setRequestMethod(phuongThuc);
        ketNoi.setConnectTimeout(5000);       // chờ kết nối tối đa 5 giây
        ketNoi.setReadTimeout(600000);        // chờ kết quả tối đa 10 phút (nhập file Excel lớn cần sinh nhiều vector)
        ketNoi.setRequestProperty("Accept", "application/json");

        // Nếu có dữ liệu gửi đi (POST) thì ghi vào kết nối
        if (json != null) {
            ketNoi.setDoOutput(true);
            ketNoi.setRequestProperty("Content-Type", "application/json; charset=UTF-8");
            OutputStream luongGhi = ketNoi.getOutputStream();
            luongGhi.write(json.getBytes(StandardCharsets.UTF_8));
            luongGhi.close();
        }

        int maTrangThai = ketNoi.getResponseCode();     // 200 là thành công
        InputStream luongDoc;
        if (maTrangThai >= 400) {
            luongDoc = ketNoi.getErrorStream();
        } else {
            luongDoc = ketNoi.getInputStream();
        }
        String noiDungTraVe = docToanBo(luongDoc);

        if (maTrangThai >= 400) {
            throw new IOException("API trả về lỗi " + maTrangThai + ": " + noiDungTraVe);
        }
        return noiDungTraVe;
    }

    // Đọc hết một luồng dữ liệu thành chuỗi UTF-8
    private static String docToanBo(InputStream luong) throws IOException {
        if (luong == null) {
            return "";
        }
        ByteArrayOutputStream boDem = new ByteArrayOutputStream();
        byte[] mang = new byte[4096];
        int soByte;
        while ((soByte = luong.read(mang)) != -1) {
            boDem.write(mang, 0, soByte);
        }
        luong.close();
        return boDem.toString("UTF-8");
    }
}
