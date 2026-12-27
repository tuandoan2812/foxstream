package dev.nxnative.android;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Bounded, data-only compatibility trials. No code patches, scripts, paths or save changes. */
final class CompatEngine {
    static final int SCHEMA = 1, MAX_TRIALS = 3;
    static final long MIN_ACTIVE_MS = 20000;
    private CompatEngine() {}

    static String hash(String text) {
        try {
            byte[] bytes = MessageDigest.getInstance("SHA-256").digest(text.getBytes(StandardCharsets.UTF_8));
            StringBuilder s = new StringBuilder();
            for (byte b : bytes) s.append(String.format(java.util.Locale.ROOT, "%02x", b & 255));
            return s.toString();
        } catch (NoSuchAlgorithmException e) { throw new AssertionError(e); }
    }

    static final class Identity {
        final Map<String, String> facts;
        final String key, title, branch;
        final boolean complete;
        Identity(Map<String, String> values) {
            facts = Collections.unmodifiableMap(new TreeMap<>(values));
            title = facts.getOrDefault("title", "");
            if (!title.matches("(?:01|04)[0-9A-F]{14}")) throw new IllegalArgumentException("invalid title");
            branch = title.startsWith("04") ? "sw2" : "sw1";
            StringBuilder s = new StringBuilder("compat-context-1\n");
            for (Map.Entry<String, String> e : facts.entrySet()) s.append(e.getKey()).append('=').append(hash(e.getValue())).append('\n');
            key = hash(s.toString());
            boolean ok = true;
            for (String f : Arrays.asList("builds", "version", "program", "cpu", "android", "host", "settings", "gpu.vendor", "gpu.device", "driver.id", "driver.version"))
                ok &= facts.containsKey(f) && !facts.get(f).isEmpty() && !facts.get(f).equals("?");
            complete = ok;
        }
    }

    private static final Set<String> SIGNALS = new HashSet<>(Arrays.asList(
            "async_compute_lost", "async_graphics_lost", "pipeline_host_memory"));
    private static final Set<String> SWITCHES = new HashSet<>(Arrays.asList(
            "DM_VK_CS_ASYNC", "DM_VK_PSO_DROP", "DM_VK_PSO_ASYNC"));
    static final class Rule {
        final String id, revision, branch, build, signal, setting, value, source, token;
        Rule(String[] f) {
            id = f[0]; revision = f[1]; branch = f[2]; build = f[3]; signal = f[4]; setting = f[5]; value = f[6]; source = f[7];
            if (!id.matches("[a-z][a-z0-9_]{0,47}") || !revision.matches("[1-9][0-9]{0,5}")
                    || !Arrays.asList("any", "sw1", "sw2").contains(branch)
                    || !(build.equals("*") || build.matches("(?:[0-9a-f]{32}|[0-9a-f]{64})"))
                    || !SIGNALS.contains(signal) || !SWITCHES.contains(setting) || !value.equals("0")
                    || !source.matches("[a-zA-Z0-9_./# -]{1,180}"))
                throw new IllegalArgumentException("invalid compatibility rule");
            token = hash(String.join("\t", f)).substring(0, 24);
        }
        boolean fits(Identity i, Evidence e) {
            return (branch.equals("any") || branch.equals(i.branch)) && e.signals.contains(signal)
                    && (build.equals("*") || Arrays.asList(i.facts.getOrDefault("builds", "").split(" ")).contains("main=" + build));
        }
    }

    /** Fail the entire table closed, rather than partially accepting a damaged OTA asset. */
    static List<Rule> rules(String text) {
        if (text.length() > 65536) throw new IllegalArgumentException("rule table too large");
        String[] lines = text.replace("\r", "").split("\n");
        List<Rule> out = new ArrayList<>();
        Set<String> ids = new HashSet<>();
        boolean header = false;
        for (String line : lines) {
            if (line.isEmpty() || line.startsWith("#")) continue;
            if (!header) {
                if (!line.equals("foxstream-compat-1\tid\trevision\tbranch\tbuild\tsignal\tsetting\tvalue\tsource"))
                    throw new IllegalArgumentException("unknown compatibility schema");
                header = true; continue;
            }
            String[] f = line.split("\t", -1);
            if (f.length != 8 || out.size() >= 64) throw new IllegalArgumentException("invalid compatibility row");
            Rule r = new Rule(f);
            if (!ids.add(r.id)) throw new IllegalArgumentException("duplicate compatibility rule");
            out.add(r);
        }
        if (!header) throw new IllegalArgumentException("missing compatibility schema");
        return out;
    }

    static final class Evidence {
        final Set<String> signals = new TreeSet<>(), shaders = new TreeSet<>(), calls = new TreeSet<>();
        boolean fatal;
        String summary() { return String.join(", ", signals); }
    }
    private static final Pattern COMPUTE_LOST = Pattern.compile("compute dispatches that waited.*?, ([1-9][0-9]*) of them not made in time");
    private static final Pattern GRAPHICS_LOST = Pattern.compile("graphics draws that waited.*?, ([1-9][0-9]*) of them not made in time");
    private static final Pattern SHADER = Pattern.compile("(?:shader|compute pipeline) ([0-9a-fA-F]{16})(?![0-9a-fA-F])");
    private static final Pattern CALL = Pattern.compile("unimplemented function called: ([A-Za-z_][A-Za-z0-9_]{0,95})");
    static Evidence diagnose(String text) {
        Evidence e = new Evidence();
        if (text.length() > 2 * 1024 * 1024) text = text.substring(text.length() - 2 * 1024 * 1024);
        for (String line : text.split("\n")) {
            if (line.contains("CRASH sig=") || line.contains("FATAL") || line.contains("[RED] crash:")) { e.fatal = true; e.signals.add("crash"); }
            if (line.contains("CRASH sig=4 ") || line.contains("SIGILL")) e.signals.add("illegal_instruction");
            if (line.contains("CRASH sig=11 ") || line.contains("SIGSEGV")) e.signals.add("memory_fault");
            if (COMPUTE_LOST.matcher(line).find()) e.signals.add("async_compute_lost");
            if (GRAPHICS_LOST.matcher(line).find()) e.signals.add("async_graphics_lost");
            if (line.contains("pipeline") && (line.contains("VK_ERROR_OUT_OF_HOST_MEMORY") || line.matches(".*pipeline [0-9a-fA-F]{16}: -1;.*")))
                e.signals.add("pipeline_host_memory");
            if (line.contains("dispatch skipped: no shader library") || line.contains("shader library missing")) e.signals.add("missing_shader");
            if (line.contains("shader") && (line.contains("translation failed") || line.contains("failed to translate"))) e.signals.add("shader_failure");
            if (line.contains("VK_ERROR_DEVICE_LOST")) { e.fatal = true; e.signals.add("device_lost"); }
            Matcher m = SHADER.matcher(line);
            while (m.find() && e.shaders.size() < 16) e.shaders.add(m.group(1).toLowerCase(java.util.Locale.ROOT));
            m = CALL.matcher(line);
            if (m.find()) { e.signals.add("unsupported_call"); if (e.calls.size() < 16) e.calls.add(m.group(1)); }
        }
        return e;
    }

    static Map<String, String> environment(List<String> lines) {
        Map<String, String> out = new LinkedHashMap<>();
        for (String line : lines) { int n = line.indexOf('='); if (n > 0) out.put(line.substring(0, n), line.substring(n + 1)); }
        return out;
    }

    static final class State {
        final Properties data;
        State(Properties p) {
            if (!String.valueOf(SCHEMA).equals(p.getProperty("schema")) || !p.getProperty("context", "").matches("[0-9a-f]{64}"))
                throw new IllegalArgumentException("invalid compatibility state");
            data = p;
        }
        State(Properties p, Identity i) {
            data = p;
            if (!String.valueOf(SCHEMA).equals(p.getProperty("schema")) || !i.key.equals(p.getProperty("context"))) p.clear();
            p.setProperty("schema", String.valueOf(SCHEMA)); p.setProperty("context", i.key);
        }
        String get(String key) { return data.getProperty(key, ""); }
        void set(String key, String value) { data.setProperty(key, value); }
        long number(String key) { try { return Math.max(0, Long.parseLong(get(key))); } catch (NumberFormatException e) { return 0; } }
        void reject(String token, String why) {
            if (!token.isEmpty()) set("rejected." + token, why);
            if (token.equals(get("confirmed"))) set("confirmed", "");
            if (token.equals(get("pending"))) set("pending", "");
            set("phase", "rolled_back"); set("reason", why); set("active", "");
        }
    }

    static final class Plan {
        Rule rule;
        boolean confirmed;
        String reason = "observe_only";
        final List<String> env = new ArrayList<>();
    }

    static void requestTrial(State s) { s.set("try_once", "1"); }
    static boolean takeRequest(State s) {
        boolean requested = s.get("try_once").equals("1");
        s.set("try_once", ""); // Consumed even when no rule matches; never arms a later unrelated run.
        return requested;
    }
    static void observeOnly(State s) {
        s.set("try_once", ""); s.set("confirmed", ""); s.set("pending", ""); s.set("active", "");
        s.set("rule", ""); s.set("phase", "observed"); s.set("reason", "user_observe_only");
    }

    /** Called only for a new host process. New trials require one explicit, context-bound request. */
    static Plan begin(State s, Identity i, List<Rule> rules, Evidence previous, Map<String, String> baseline,
                      Set<String> explicit, boolean tryOnce) {
        if (s.get("phase").equals("running")) s.reject(s.get("active"), "interrupted");
        Plan p = new Plan();
        p.reason = tryOnce ? "no_matching_rule" : "observe_only";
        if (!i.complete) p.reason = "identity_incomplete";
        else {
            for (Rule r : rules) {
                boolean verified = r.token.equals(s.get("confirmed"));
                if (!verified && !tryOnce) continue;
                boolean pending = r.token.equals(s.get("pending"));
                if (!verified && !pending && (!r.fits(i, previous) || s.number("attempts") >= MAX_TRIALS)) continue;
                if (!(r.branch.equals("any") || r.branch.equals(i.branch)) || !(r.build.equals("*")
                        || Arrays.asList(i.facts.getOrDefault("builds", "").split(" ")).contains("main=" + r.build))) continue;
                if (!s.get("rejected." + r.token).isEmpty()) continue;
                if (explicit.contains(r.setting)) { p.reason = "manual_setting_wins"; continue; }
                // A disabled option cannot be responsible for lost asynchronous work.
                if (baseline.getOrDefault(r.setting, r.setting.equals("DM_VK_PSO_ASYNC") ? "2" : "0").equals("0")) continue;
                p.rule = r; p.confirmed = verified; p.reason = verified ? "confirmed" : "trial";
                p.env.add(r.setting + "=" + r.value);
                if (!verified && !pending) s.set("attempts", String.valueOf(s.number("attempts") + 1));
                break; // One independently attributable change per run.
            }
        }
        s.set("active", p.rule == null ? "" : p.rule.token);
        s.set("rule", p.rule == null ? "" : p.rule.id);
        s.set("target_signal", p.rule == null ? "" : p.rule.signal);
        s.set("phase", "running"); s.set("reason", p.reason);
        s.set("active_ms", "0"); s.set("progress_samples", "0");
        return p;
    }

    static void progress(State s, long elapsedMs, boolean presented, boolean foreground) {
        if (s.get("phase").equals("running") && foreground && presented) {
            s.set("active_ms", String.valueOf(s.number("active_ms") + Math.min(3000, Math.max(0, elapsedMs))));
            s.set("progress_samples", String.valueOf(s.number("progress_samples") + 1));
        }
    }

    static void finish(State s, Evidence e, boolean clean) {
        s.set("signals", e.summary()); s.set("shaders", String.join(", ", e.shaders)); s.set("calls", String.join(", ", e.calls));
        String active = s.get("active");
        if (!clean || e.fatal) { s.reject(active, "run_failed"); return; }
        if (active.isEmpty()) { s.set("phase", "observed"); return; }
        if (e.signals.contains(s.get("target_signal"))) { s.reject(active, "symptom_persists"); return; }
        if (active.equals(s.get("confirmed"))) { s.set("phase", "confirmed"); return; }
        if (s.number("active_ms") < MIN_ACTIVE_MS || s.number("progress_samples") < 2) {
            // A short voluntary stop is inconclusive, not proof that a setting failed.
            s.set("phase", "unvalidated"); s.set("pending", active); s.set("reason", "insufficient_observation"); return;
        }
        // Technical stability is never a visual/gameplay verdict, including a run with high FPS.
        s.set("phase", active.equals(s.get("confirmed")) ? "confirmed" : "awaiting_confirmation");
        if (!active.equals(s.get("confirmed"))) { s.set("pending", active); s.set("reason", "needs_picture_and_gameplay_confirmation"); }
    }

    static boolean confirm(State s, boolean correct) {
        if (s.get("active").isEmpty() || !(s.get("phase").equals("awaiting_confirmation")
                || !correct && (s.get("phase").equals("confirmed") || s.get("phase").equals("unvalidated")))) return false;
        if (correct) { s.set("confirmed", s.get("active")); s.set("pending", ""); s.set("phase", "confirmed"); s.set("reason", "user_confirmed"); }
        else s.reject(s.get("active"), "picture_or_gameplay_wrong");
        return true;
    }
}
