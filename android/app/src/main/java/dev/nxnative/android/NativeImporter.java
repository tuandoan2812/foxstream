package dev.nxnative.android;

public class NativeImporter {
    static {
        // Load thư viện C++
        System.loadLibrary("nximport"); 
    }
    
    // Khai báo các hàm native khớp 100% với bên C++
    public static native int keys(String path);
    public static native String probe(String file);
    public static native int importNsp(String nspPath, String keysPath, String outDir);
    
    // (Nếu bên C++ có hàm writeNup hay hàm nào khác thì mày thêm vào đây nhé)
}
