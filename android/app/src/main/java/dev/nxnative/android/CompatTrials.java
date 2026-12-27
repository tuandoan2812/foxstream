package dev.nxnative.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.os.Build;
import android.os.SystemClock;
import android.widget.Toast;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.Set;
import java.util.TreeMap;

/** Android storage/UI for CompatEngine. Rules arrive only in the normally signed APK/OTA. */
final class CompatTrials {
    private CompatTrials() {}
    private static volatile Session current;
    private static final Object LOCK = new Object();
    private static File root(Context c) throws IOException {
        File d = new File(c.getFilesDir(), "compatibility");
        if (!d.isDirectory() && !d.mkdirs()) throw new IOException("compatibility storage unavailable");
        return d;
    }
    private interface Operation<T> { T run(File root) throws IOException; }
    private static <T> T locked(Context c, Operation<T> op) throws IOException {
        synchronized (LOCK) {
            File dir = root(c);
            try (FileOutputStream f = new FileOutputStream(new File(dir, "store.lock"), true);
                 FileChannel channel = f.getChannel(); FileLock lock = channel.lock()) {
                if (!lock.isValid()) throw new IOException("compatibility lock unavailable");
                return op.run(dir);
            }
        }
    }
    private static Properties read(File file) throws IOException {
        Properties p = new Properties();
        if (file.isFile()) {
            if (file.length() > 65536) throw new IOException("compatibility state too large");
            try (FileInputStream in = new FileInputStream(file)) { p.load(in); }
        }
        return p;
    }
    private static void write(File file, Properties p) throws IOException {
        File temp = File.createTempFile("compat-", ".tmp", file.getParentFile());
        try {
            try (FileOutputStream out = new FileOutputStream(temp)) { p.store(out, "FoxStream compatibility state 1"); out.getFD().sync(); }
            Files.move(temp.toPath(), file.toPath(), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
        } finally { Files.deleteIfExists(temp.toPath()); }
    }
    private static List<CompatEngine.Rule> rules(Context c) throws IOException {
        try (InputStream in = c.getResources().openRawResource(R.raw.compat_rules)) {
            return CompatEngine.rules(new String(Streams.readAll(in), StandardCharsets.UTF_8));
        }
    }
    private static String buildFingerprint(Pack p) {
        Map<String, String> builds = new TreeMap<>(BuildCheck.builds(p));
        if (!builds.containsKey("main")) return "";
        List<String> parts = new ArrayList<>();
        for (Map.Entry<String, String> b : builds.entrySet()) {
            if (!b.getKey().matches("[a-zA-Z0-9_]{1,32}") || !b.getValue().matches("(?:[0-9a-fA-F]{32}|[0-9a-fA-F]{64})")) return "";
            parts.add(b.getKey() + "=" + b.getValue().toLowerCase(java.util.Locale.ROOT));
        }
        return String.join(" ", parts);
    }

    /** Must precede Native.start; failure leaves the original environment untouched. Manual settings always win. */
    static List<String> begin(Context c, String id, int program, Pack pack, File log,
                              Map<String, String> gpu, List<String> env, List<String> manual) {
        try {
            Map<String, String> facts = new TreeMap<>();
            facts.put("title", id); facts.put("program", String.valueOf(program));
            facts.put("version", pack.version); facts.put("builds", buildFingerprint(pack));
            facts.put("cpu", String.join(",", Build.SUPPORTED_ABIS) + ":" + Build.SOC_MANUFACTURER + ":" + Build.SOC_MODEL);
            facts.put("android", String.valueOf(Build.VERSION.SDK_INT));
            facts.put("host", BuildConfig.VERSION_NAME + ":" + BuildConfig.NX_COMMIT + ":" + BuildConfig.NX_DMSH_VK_CHAIN);
            Map<String, String> baseline = CompatEngine.environment(env);
            // Hash rather than persist paths, account IDs or arbitrary environment text. Include profile defaults and manual overrides.
            Map<String, String> behavior = new TreeMap<>();
            for (Map.Entry<String, String> entry : baseline.entrySet())
                if (entry.getKey().startsWith("DM_")) behavior.put(entry.getKey(), entry.getValue());
            facts.put("settings", CompatEngine.hash(behavior.toString()));
            for (String key : Arrays.asList("gpu.vendor", "gpu.device", "driver.id", "driver.version"))
                facts.put(key, gpu == null ? "" : gpu.getOrDefault(key, ""));
            // The driver's facts include features, extensions and build info; same-version custom builds remain distinct.
            facts.put("driver_facts", CompatEngine.hash(gpu == null ? "" : new TreeMap<>(gpu).toString()));
            // Total available RAM changes while playing and is not part of a driver's identity.
            if (gpu != null) {
                Map<String, String> driver = new TreeMap<>(gpu); driver.remove("ram_gib");
                facts.put("driver_facts", CompatEngine.hash(driver.toString()));
            }
            CompatEngine.Identity identity = new CompatEngine.Identity(facts);
            Set<String> explicit = new HashSet<>(CompatEngine.environment(manual).keySet());
            List<CompatEngine.Rule> catalog = rules(c);
            Session session = locked(c, dir -> {
                File file = new File(dir, identity.key + ".properties");
                CompatEngine.State state = new CompatEngine.State(read(file), identity);
                CompatEngine.Evidence evidence = CompatEngine.diagnose(previousLog(c, state));
                evidence.signals.addAll(Arrays.asList(state.get("signals").split(", ")));
                evidence.signals.remove("");
                // No legacy enable preference is read: only a request saved for this exact context can start a new trial.
                CompatEngine.Plan plan = CompatEngine.begin(state, identity, catalog, evidence, baseline, explicit, CompatEngine.takeRequest(state));
                state.set("title", id); state.set("version", pack.version); state.set("builds", facts.get("builds"));
                state.set("program", facts.get("program")); state.set("cpu", facts.get("cpu"));
                state.set("gpu", facts.get("gpu.vendor") + ":" + facts.get("gpu.device"));
                state.set("driver", facts.get("driver.id") + ":" + facts.get("driver.version"));
                state.set("branch", identity.branch); state.set("pid", String.valueOf(android.os.Process.myPid()));
                state.set("log", log.getName()); state.set("signals", evidence.summary());
                write(file, state.data);
                Properties pointer = new Properties(); pointer.setProperty("context", identity.key);
                write(new File(dir, "last-" + id + ".properties"), pointer);
                return new Session(c.getApplicationContext(), file, state, plan, log);
            });
            current = session;
            return session.plan.env;
        } catch (IOException | RuntimeException e) {
            current = null;
            android.util.Log.w("nxnative", "compatibility trials unavailable; original settings retained", e);
            return java.util.Collections.emptyList();
        }
    }
    private static String previousLog(Context c, CompatEngine.State s) {
        String name = s.get("log");
        return name.matches("[0-9A-F]{16}-[0-9-]+\\.log") ? ExitWatch.tail(new File(LogProvider.dir(c), name), 2 * 1024 * 1024) : "";
    }
    static void started() {
        Session s = current;
        if (s == null) return;
        Native.note("[compat] context " + s.state.get("context") + "; " + s.plan.reason
                + (s.plan.rule == null ? "" : "; " + s.plan.rule.id + " " + String.join(",", s.plan.env)));
    }
    static void tick(boolean foreground) { Session s = current; if (s != null) s.tick(foreground); }
    static void finish(boolean clean) { Session s = current; current = null; if (s != null) s.finish(clean); }

    private static final class Session {
        final Context context; final File file, log;
        final CompatEngine.State state; final CompatEngine.Plan plan;
        final CompatEngine.Evidence evidence = new CompatEngine.Evidence();
        long last = SystemClock.elapsedRealtime(), saved = last;
        boolean closed;
        final float[] fps = new float[6];
        Session(Context c, File f, CompatEngine.State s, CompatEngine.Plan p, File l) { context = c; file = f; state = s; plan = p; log = l; }
        void sample() {
            CompatEngine.Evidence e = CompatEngine.diagnose(ExitWatch.tail(log, 256 * 1024));
            evidence.fatal |= e.fatal; evidence.signals.addAll(e.signals);
            for (String key : e.shaders) if (evidence.shaders.size() < 16) evidence.shaders.add(key);
            for (String call : e.calls) if (evidence.calls.size() < 16) evidence.calls.add(call);
            state.set("signals", evidence.summary()); state.set("shaders", String.join(", ", evidence.shaders)); state.set("calls", String.join(", ", evidence.calls));
        }
        synchronized void tick(boolean foreground) {
            if (closed) return;
            long now = SystemClock.elapsedRealtime();
            CompatEngine.progress(state, now - last, Native.fps(fps) && fps[1] > 0, foreground); last = now;
            if (now - saved < 5000) return;
            sample(); saved = now; persist();
        }
        synchronized void finish(boolean clean) { if (closed) return; closed = true; sample(); CompatEngine.finish(state, evidence, clean); persist(); }
        void persist() {
            try { locked(context, dir -> { write(file, state.data); return null; }); }
            catch (IOException | RuntimeException ignored) { /* A leftover running record rolls back on the next start. */ }
        }
    }

    /** Game settings entry: local only, with an explicit picture/gameplay verdict and a reset. */
    static void show(Activity a, String id) {
        Background.LOOK.execute(() -> {
            try {
                Properties state = locked(a, dir -> {
                    String key = read(new File(dir, "last-" + id + ".properties")).getProperty("context", "");
                    return key.matches("[0-9a-f]{64}") ? read(new File(dir, key + ".properties")) : new Properties();
                });
                a.runOnUiThread(() -> dialog(a, id, state));
            } catch (IOException | RuntimeException e) { a.runOnUiThread(() -> Toast.makeText(a, R.string.compat_storage_error, Toast.LENGTH_LONG).show()); }
        });
    }
    private static void dialog(Activity a, String id, Properties state) {
        if (a.isFinishing() || a.isDestroyed()) return;
        String phase = state.getProperty("phase", "not_run"), rule = state.getProperty("rule", "");
        String report = "FoxStream compatibility 1\n";
        for (String k : Arrays.asList("title", "branch", "version", "program", "builds", "cpu", "gpu", "driver", "context", "phase", "reason", "rule", "try_once", "attempts", "active_ms", "signals", "shaders", "calls"))
            report += k + "=" + state.getProperty(k, "") + "\n";
        final String copied = report;
        String status = phase.equals("awaiting_confirmation") ? a.getString(R.string.compat_awaiting)
                : phase.equals("unvalidated") ? a.getString(R.string.compat_unvalidated)
                : phase.equals("confirmed") ? a.getString(R.string.compat_confirmed)
                : phase.equals("rolled_back") ? a.getString(R.string.compat_rolled_back)
                : phase.equals("running") ? a.getString(R.string.compat_running) : a.getString(R.string.compat_observing);
        String[] choices = {a.getString(R.string.compat_try_next),
                a.getString(R.string.compat_picture_correct), a.getString(R.string.compat_picture_wrong),
                a.getString(R.string.compat_copy), a.getString(R.string.compat_reset), a.getString(R.string.compat_original_settings)};
        int label = rule.equals("wait_compute_pipeline") ? R.string.compat_rule_compute
                : rule.equals("keep_dependency_draws") ? R.string.compat_rule_draws
                : rule.equals("serialize_pipeline_allocations") ? R.string.compat_rule_memory : 0;
        new PadFocus.Builder(a).setTitle(R.string.compat_title)
                .setMessage(status + (state.getProperty("try_once", "").equals("1") ? "\n" + a.getString(R.string.compat_requested) : "")
                        + (label == 0 ? "" : "\n" + a.getString(label)) + "\n\n" + a.getString(R.string.compat_explain))
                .setPositiveButton(R.string.common_close, null)
                .setNeutralButton(R.string.compat_actions, (d, w) -> new PadFocus.Builder(a).setTitle(R.string.compat_actions)
                        .setItems(choices, (dialog, which) -> {
                            if (which == 3) {
                                ClipboardManager cb = a.getSystemService(ClipboardManager.class);
                                if (cb != null) cb.setPrimaryClip(ClipData.newPlainText(a.getString(R.string.compat_title), copied));
                            } else update(a, id, state.getProperty("context", ""), which);
                        }).setNegativeButton(R.string.common_cancel, null).show()).show();
    }
    private static void update(Activity a, String id, String key, int action) {
        Background.LOOK.execute(() -> {
            boolean ok = false;
            try {
                ok = locked(a, dir -> {
                    if (!key.matches("[0-9a-f]{64}")) return false;
                    File file = new File(dir, key + ".properties"); Properties p = read(file);
                    int pid; try { pid = Integer.parseInt(p.getProperty("pid", "0")); } catch (NumberFormatException e) { pid = 0; }
                    if (pid > 0 && ExitWatch.alive(a, pid)) return false;
                    if (action == 4) { Files.deleteIfExists(file.toPath()); return true; }
                    // No new Identity: preserve the exact recorded context when acknowledging a completed trial.
                    if (!key.equals(p.getProperty("context"))) return false;
                    CompatEngine.State s = new CompatEngine.State(p);
                    if (action == 0) CompatEngine.requestTrial(s);
                    else if (action == 5) CompatEngine.observeOnly(s);
                    else if (!CompatEngine.confirm(s, action == 1)) return false;
                    write(file, p); return true;
                });
            } catch (IOException | RuntimeException ignored) { /* UI explains that nothing was acknowledged. */ }
            final boolean changed = ok;
            a.runOnUiThread(() -> { if (!changed) Toast.makeText(a, R.string.compat_stop_or_no_trial, Toast.LENGTH_LONG).show(); show(a, id); });
        });
    }
}
