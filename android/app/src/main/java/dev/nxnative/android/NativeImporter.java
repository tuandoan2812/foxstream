package dev.nxnative.android;

public class NativeImporter {
    static {
        // Load thư viện C++ (libnximport.so) vừa build từ dm/import
        System.loadLibrary("nximport"); 
    }
    
    // Khai báo hàm native (khớp với nximport_jni.c)
    public static native int importNsp(String nspPath, String keysPath, String outDir);
}
