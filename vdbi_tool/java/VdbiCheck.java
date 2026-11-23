import java.io.ByteArrayInputStream;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

/**
 * 用产品自己的反序列化器（product.jar 里的 g5.Info/BInfo）读取页面/metaInfo 字节流，
 * 验证生成物是否被永洪 BI 真实接受——不依赖我们的 Python 实现。
 *
 * 用法:
 *   java -cp ... VdbiCheck page.bin [hints]      # 校验单个字节流
 *   java -cp ... VdbiCheck page.jar              # 校验 jar 里的 metaInfo + 所有 Dashboard-* 条目
 */
public class VdbiCheck {

    public static void main(String[] args) throws Exception {
        g5.util.InfoRegister.register();
        String path = args[0];
        if (path.endsWith(".jar") || path.endsWith(".zip")) {
            int bad = 0;
            try (ZipFile zf = new ZipFile(path)) {
                java.util.Enumeration<? extends ZipEntry> en = zf.entries();
                while (en.hasMoreElements()) {
                    ZipEntry entry = en.nextElement();
                    String name = entry.getName();
                    if (!name.equals("metaInfo") && !name.startsWith("Dashboard-")
                            && !name.startsWith("Query-16897-")) {
                        continue;
                    }
                    byte[] bytes = zf.getInputStream(entry).readAllBytes();
                    bad += check(name, bytes, name.startsWith("Query-") ? 130 : 2);
                }
            }
            if (bad != 0) {
                System.exit(3);
            }
            System.out.println("JAR OK " + path);
            return;
        }
        byte[] bytes = Files.readAllBytes(Paths.get(path));
        int hints = args.length > 1 ? Integer.parseInt(args[1]) : 2;
        int left = check(path, bytes, hints);
        if (left != 0) {
            System.exit(3);
        }
    }

    private static int check(String label, byte[] bytes, int hints) throws Exception {
        g5.io.DataInputStream2 in =
                new g5.io.DataInputStream2(new ByteArrayInputStream(bytes));
        short idx = in.readShort();
        g5.Info info = g5.BInfo.create(idx);
        info.parseData(in, g5.BInfo.createInfoMap(), 0, hints);
        int left = in.available();
        System.out.println("OK " + label + " class=" + info.getClass().getName()
                + " index=" + idx + " bytes=" + bytes.length + " unread=" + left);
        return left;
    }
}
