/*
 * UrlChecker.java —— 爬虫成果复核工具（Java 独立实现，零第三方依赖）
 *
 * 用途：用 JDK 内置 HttpClient（与 Python 完全不同的 HTTP 栈）对爬虫产出的 URL
 *       做二次校验：跟随重定向、报告最终落地 URL 与 HTTP 状态，用于交叉验证。
 *
 * 编译 / 运行（在项目根目录 adult-crawler/ 下）：
 *   javac tools/UrlChecker.java
 *   java -cp tools UrlChecker           # 自动扫描 output/*.json 里的所有网址
 *   java -cp tools UrlChecker urls.txt  # 或指定「每行一个 URL」的列表文件
 */

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;

public class UrlChecker {
    static final String MOBILE_UA =
        "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
        + "(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36";

    public static void main(String[] args) throws Exception {
        Set<String> urls = new LinkedHashSet<>();
        if (args.length > 0) {
            for (String a : args) urls.addAll(extract(Paths.get(a)));
        } else {
            Path out = Paths.get("output");
            if (Files.isDirectory(out)) {
                try (var s = Files.list(out)) {
                    s.filter(p -> p.toString().endsWith(".json"))
                     .sorted()
                     .forEach(p -> urls.addAll(extract(p)));
                }
            }
        }
        if (urls.isEmpty()) {
            System.out.println("未找到 URL：请确认在项目根目录运行，且 output/*.json 存在");
            return;
        }
        System.out.println("待检查 URL：" + urls.size() + " 个\n");

        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NORMAL)
            .connectTimeout(Duration.ofSeconds(10))
            .build();

        ExecutorService pool = Executors.newFixedThreadPool(16);
        List<Future<String[]>> futures = new ArrayList<>();
        for (String u : urls) {
            futures.add(pool.submit(() -> check(client, u)));
        }

        int alive = 0, dead = 0;
        System.out.println("状态\t最终URL\t源URL");
        for (Future<String[]> f : futures) {
            String[] r = f.get();
            if (r[0].startsWith("2") || r[0].startsWith("3")) alive++; else dead++;
            System.out.println(String.join("\t", r));
        }
        pool.shutdown();
        System.out.println("\n存活 " + alive + "，失效 " + dead + "，共 " + urls.size());
    }

    static String[] check(HttpClient client, String url) {
        try {
            HttpRequest req = HttpRequest.newBuilder(URI.create(url))
                .header("User-Agent", MOBILE_UA)
                .timeout(Duration.ofSeconds(15))
                .GET()
                .build();
            HttpResponse<String> resp = client.send(req, HttpResponse.BodyHandlers.ofString());
            return new String[]{String.valueOf(resp.statusCode()), resp.uri().toString(), url};
        } catch (Exception e) {
            return new String[]{"ERR(" + e.getClass().getSimpleName() + ")", "-", url};
        }
    }

    static Set<String> extract(Path p) {
        Set<String> out = new LinkedHashSet<>();
        try {
            String text = Files.readString(p);
            Matcher m = Pattern.compile("https?://[^\"\\s]+").matcher(text);
            while (m.find()) out.add(m.group());
        } catch (Exception ignored) {
        }
        return out;
    }
}
