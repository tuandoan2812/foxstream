package dev.nxnative.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.net.Uri;
import android.provider.DocumentsContract;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.List;

/**
 * FoxStream On-Device NSP / XCI / NSZ / XCZ -> .nup Importer (powered by Peanuts libnximport.so).
 * Decrypts the player's own game files with prod.keys on the phone (including compressed NSZ/XCZ
 * and SHA-256/IVFC integrity verification) and hands the resulting .nup straight to MainActivity.
 */
final class FoxImporter {
    private static final int REQ_KEYS = 4101;
    private static final int REQ_BASE = 4102;
    private static final int REQ_EXTRA = 4103;

    private static final List<String> extraPaths = new ArrayList<>();
    private static String basePath;
    private static String baseTitleId;
    private static String baseTitleName;
    private static AlertDialog sheetDialog;
    private static Ui.Setting keysRow, baseRow, extrasRow;
    private static View startBtn;

    private FoxImporter() {}

    static File keysFile(Activity a) {
        return new File(a.getFilesDir(), "fox_prod.keys");
    }

    static void open(MainActivity a) {
        basePath = null;
        baseTitleId = null;
        baseTitleName = null;
        extraPaths.clear();

        LinearLayout box = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);

        keysRow = new Ui.Setting(a, "\uD83D\uDD11", "prod.keys", v -> pickDoc(a, REQ_KEYS));
        baseRow = new Ui.Setting(a, "\uD83D\uDCE6", "File game g\u1ED1c (NSP / XCI / NSZ / XCZ)", v -> pickDoc(a, REQ_BASE));
        extrasRow = new Ui.Setting(a, "\u2795", "Th\u00EAm Update / DLC (tu\u1EF3 ch\u1ECDn)", v -> pickDoc(a, REQ_EXTRA));
        box.addView(keysRow.chevron(a).view);
        box.addView(baseRow.chevron(a).view);
        box.addView(extrasRow.chevron(a).view);

        Ui.Setting go = new Ui.Setting(a, "\u25B6\uFE0F", "B\u1EAFt \u0111\u1EA7u chuy\u1EC3n sang .nup & C\u00E0i game", v -> startImport(a));
        startBtn = go.chevron(a).view;
        box.addView(startBtn);

        refreshRows(a);
        sheetDialog = Ui.sheet(a, "Import NSP / XCI / NSZ / XCZ", box)
                .setNegativeButton(Tx.s(R.string.common_cancel), null)
                .show();
    }

    private static void pickDoc(Activity a, int req) {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT)
                .addCategory(Intent.CATEGORY_OPENABLE)
                .setType("*/*")
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        i.putExtra(DocumentsContract.EXTRA_INITIAL_URI,
                Uri.parse("content://com.android.externalstorage.documents/document/primary%3A"));
        a.startActivityForResult(i, req);
    }

    private static void refreshRows(Activity a) {
        File kf = keysFile(a);
        boolean hasKeys = kf.isFile() && kf.length() > 0;
        if (keysRow != null) {
            keysRow.value(hasKeys ? "\u2705 \u0110\u00E3 l\u01B0u prod.keys (b\u1EA5m \u0111\u1EC3 \u0111\u1ED5i)" : "\u26A0\uFE0F Ch\u01B0a ch\u1ECDn prod.keys");
        }
        if (baseRow != null) {
            if (basePath == null) {
                baseRow.value("Ch\u1ECDn file .nsp / .xci / .nsz / .xcz");
            } else {
                String label = (baseTitleName != null && !baseTitleName.isEmpty())
                        ? baseTitleName + " (" + baseTitleId + ")"
                        : new File(basePath).getName();
                baseRow.value("\u2705 " + label);
            }
        }
        if (extrasRow != null) {
            extrasRow.value(extraPaths.isEmpty()
                    ? "Ch\u01B0a th\u00EAm Update / DLC"
                    : "\u0110\u00E3 ch\u1ECDn " + extraPaths.size() + " file b\u1ED5 sung (b\u1EA5m \u0111\u1EC3 th\u00EAm ti\u1EBFp)");
        }
        if (startBtn != null) {
            boolean ready = hasKeys && basePath != null && baseTitleId != null;
            startBtn.setAlpha(ready ? 1.0f : 0.45f);
        }
    }

    static boolean activityResult(MainActivity a, int req, int result, Intent data) {
        if (req != REQ_KEYS && req != REQ_BASE && req != REQ_EXTRA) return false;
        if (result != Activity.RESULT_OK || data == null || data.getData() == null) return true;
        Uri uri = data.getData();

        if (req == REQ_KEYS) {
            try (InputStream in = a.getContentResolver().openInputStream(uri)) {
                if (in == null) throw new Exception("Kh\u00F4ng m\u1EDF \u0111\u01B0\u1EE3c file");
                File kf = keysFile(a);
                try (FileOutputStream out = new FileOutputStream(kf)) {
                    byte[] buf = new byte[16384];
                    int n;
                    while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
                }
                int rc = dev.peanuts.importer.Native.keys(kf.getAbsolutePath());
                if (rc != 0) {
                    kf.delete();
                    Toast.makeText(a, "prod.keys kh\u00F4ng h\u1EE3p l\u1EC7: " + dev.peanuts.importer.Native.lastError(), Toast.LENGTH_LONG).show();
                } else {
                    Toast.makeText(a, "\u0110\u00E3 n\u1EA1p prod.keys th\u00E0nh c\u00F4ng!", Toast.LENGTH_SHORT).show();
                }
            } catch (Throwable t) {
                Toast.makeText(a, "L\u1ED7i \u0111\u1ECDc prod.keys: " + t.getMessage(), Toast.LENGTH_LONG).show();
            }
            refreshRows(a);
            return true;
        }

        String path = PathUtil.documentToPath(uri);
        if (path == null) {
            Toast.makeText(a, "H\u00E3y ch\u1ECDn file trong b\u1ED9 nh\u1EDB m\u00E1y / th\u1EBB nh\u1EDB (kh\u00F4ng ch\u1ECDn qua m\u1EE5c G\u1EA7n \u0111\u00E2y).", Toast.LENGTH_LONG).show();
            return true;
        }
        File kf = keysFile(a);
        if (!kf.isFile()) {
            Toast.makeText(a, "H\u00E3y ch\u1ECDn prod.keys tr\u01B0\u1EDBc!", Toast.LENGTH_LONG).show();
            return true;
        }

        if (req == REQ_BASE) {
            try {
                if (dev.peanuts.importer.Native.keys(kf.getAbsolutePath()) != 0) {
                    Toast.makeText(a, "L\u1ED7i n\u1EA1p prod.keys: " + dev.peanuts.importer.Native.lastError(), Toast.LENGTH_LONG).show();
                    return true;
                }
                String json = dev.peanuts.importer.Native.probe(path);
                if (json == null || json.isEmpty()) {
                    Toast.makeText(a, "Kh\u00F4ng \u0111\u1ECDc \u0111\u01B0\u1EE3c th\u00F4ng tin game: " + dev.peanuts.importer.Native.lastError(), Toast.LENGTH_LONG).show();
                    return true;
                }
                JSONArray arr = new JSONArray(json);
                String pickedId = null, pickedName = null;
                for (int i = 0; i < arr.length(); i++) {
                    JSONObject o = arr.getJSONObject(i);
                    String appId = o.optString("app_id", o.optString("title_id", ""));
                    if (appId.length() == 16) {
                        pickedId = appId.toUpperCase();
                        pickedName = o.optString("name", "");
                        if (o.optInt("kind", -1) == 0) break;
                    }
                }
                if (pickedId == null) {
                    Toast.makeText(a, "Kh\u00F4ng t\u00ECm th\u1EA5y Title ID trong file \u0111\u00E3 ch\u1ECDn.", Toast.LENGTH_LONG).show();
                    return true;
                }
                basePath = path;
                baseTitleId = pickedId;
                baseTitleName = pickedName;
            } catch (Throwable t) {
                Toast.makeText(a, "L\u1ED7i ki\u1EC3m tra file: " + t.getMessage(), Toast.LENGTH_LONG).show();
            }
            refreshRows(a);
            return true;
        }

        if (req == REQ_EXTRA) {
            if (!extraPaths.contains(path) && !path.equals(basePath)) {
                extraPaths.add(path);
            }
            refreshRows(a);
            return true;
        }
        return true;
    }

    private static void startImport(MainActivity a) {
        File kf = keysFile(a);
        if (!kf.isFile() || basePath == null || baseTitleId == null) {
            Toast.makeText(a, "H\u00E3y ch\u1ECDn \u0111\u1EE7 prod.keys v\u00E0 file game g\u1ED1c tr\u01B0\u1EDBc.", Toast.LENGTH_SHORT).show();
            return;
        }
        if (sheetDialog != null) { sheetDialog.dismiss(); sheetDialog = null; }

        final String srcBase = basePath;
        final String tid = baseTitleId;
        final String tname = baseTitleName;
        final List<String> allIn = new ArrayList<>();
        allIn.add(srcBase);
        allIn.addAll(extraPaths);

        File parent = new File(srcBase).getParentFile();
        File outFile;
        if (parent != null && parent.canWrite()) {
            outFile = new File(parent, tid + ".nup");
        } else {
            File dir = new File(AppStorage.root(a), "imports");
            dir.mkdirs();
            outFile = new File(dir, tid + ".nup");
        }
        final File targetNup = outFile;

        LinearLayout box = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        int pad = Math.round(16 * a.getResources().getDisplayMetrics().density);
        box.setPadding(pad, pad, pad, pad);
        TextView status = new TextView(a);
        status.setText("Dang giai ma & kiem tra toan ven...");
        ProgressBar bar = new ProgressBar(a, null, android.R.attr.progressBarStyleHorizontal);
        bar.setMax(1000);
        box.addView(status);
        box.addView(bar);

        AlertDialog prog = new PadFocus.Builder(a)
                .setTitle("Import: " + (tname != null && !tname.isEmpty() ? tname : tid))
                .setView(box)
                .setCancelable(false)
                .setNegativeButton("H\u1EE7y", (d, w) -> dev.peanuts.importer.Native.cancel(true))
                .show();

        new Thread(() -> {
            int rc = -1;
            String err = null;
            try {
                dev.peanuts.importer.Native.cancel(false);
                dev.peanuts.importer.Native.setThreads(0);
                if (dev.peanuts.importer.Native.keys(kf.getAbsolutePath()) != 0) {
                    err = dev.peanuts.importer.Native.lastError();
                } else {
                    rc = dev.peanuts.importer.Native.writeNup(
                            targetNup.getAbsolutePath(),
                            allIn.toArray(new String[0]),
                            tid,
                            -1L,
                            new String[0],
                            (step, done, total) -> a.runOnUiThread(() -> {
                                int pct = (total > 0) ? (int) Math.min(1000L, (done * 1000L) / total) : 0;
                                bar.setProgress(pct);
                                status.setText(step + (total > 0 ? (" (" + (pct / 10) + "%)") : ""));
                            })
                    );
                    if (rc != 0) err = dev.peanuts.importer.Native.lastError();
                }
            } catch (Throwable t) {
                err = t.getMessage();
            }
            final int frc = rc;
            final String ferr = err;
            a.runOnUiThread(() -> {
                if (prog.isShowing()) prog.dismiss();
                if (frc == 0 && targetNup.isFile()) {
                    Toast.makeText(a, "\u2705 \u0110\u00E3 t\u1EA1o .nup xong: " + targetNup.getName(), Toast.LENGTH_LONG).show();
                    a.gamePicked(targetNup);
                } else {
                    if (targetNup.exists()) targetNup.delete();
                    Toast.makeText(a, "Import th\u1EA5t b\u1EA1i: " + (ferr != null ? ferr : "code " + frc), Toast.LENGTH_LONG).show();
                }
            });
        }, "fox-import").start();
    }
}
