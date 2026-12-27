package dev.nxnative.android;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Properties;

public final class CompatEngineJvmTest {
    private static int checks;
    private static void check(boolean pass, String why) { checks++; if (!pass) throw new AssertionError(why); }
    private static Map<String, String> facts(String title) {
        Map<String, String> f = new HashMap<>();
        for (String k : Arrays.asList("version", "program", "cpu", "android", "host", "settings", "gpu.vendor", "gpu.device", "driver.id", "driver.version")) f.put(k, "1");
        f.put("title", title); f.put("builds", "main=" + "a".repeat(32)); return f;
    }
    private static CompatEngine.State state(CompatEngine.Identity i) { return new CompatEngine.State(new Properties(), i); }
    private static void stable(CompatEngine.State s) { for (int j = 0; j < 25; j++) CompatEngine.progress(s, 1000, true, true); }
    private static void refuses(String text) { boolean bad = false; try { CompatEngine.rules(text); } catch (IllegalArgumentException e) { bad = true; } check(bad, "invalid rule accepted"); }
    public static void main(String[] args) throws Exception {
        String text = Files.readString(Path.of(args[0]), StandardCharsets.UTF_8);
        List<CompatEngine.Rule> rules = CompatEngine.rules(text);
        check(rules.size() == 3, "bundled rules");
        String tid = "01004AB00A260000";
        CompatEngine.Identity i = new CompatEngine.Identity(facts(tid));
        check(i.complete && i.branch.equals("sw1"), "SW1 identity");
        check(new CompatEngine.Identity(facts("04000470212CE000")).branch.equals("sw2"), "SW2 identity");
        Map<String, String> reordered = new java.util.TreeMap<>(facts(tid));
        check(i.key.equals(new CompatEngine.Identity(reordered).key), "canonical identity");
        for (String key : Arrays.asList("version", "program", "builds", "cpu", "android", "host", "settings", "gpu.vendor", "gpu.device", "driver.id", "driver.version")) {
            Map<String, String> changed = facts(tid); changed.put(key, "different");
            check(!i.key.equals(new CompatEngine.Identity(changed).key), "isolation " + key);
        }
        CompatEngine.Evidence oom = CompatEngine.diagnose("[RED] compute pipeline 0123456789abcdef: -1; its dispatches are skipped");
        check(oom.signals.contains("pipeline_host_memory") && oom.shaders.size() == 1, "OOM evidence");
        CompatEngine.Evidence unknown = CompatEngine.diagnose("black screen, 60 fps, game not supported");
        check(unknown.signals.isEmpty(), "no invented black screen patch");
        CompatEngine.Evidence lost = CompatEngine.diagnose("compute dispatches that waited for their pipeline 8, 3 of them not made in time");
        check(lost.signals.contains("async_compute_lost"), "lost compute evidence");
        check(CompatEngine.diagnose("compute dispatches that waited for their pipeline 8, 0 of them not made in time").signals.isEmpty(), "zero missed is not error");
        CompatEngine.Evidence fatal = CompatEngine.diagnose("CRASH sig=11\nNVN unimplemented function called: nvnSomething\n");
        check(fatal.fatal && fatal.calls.contains("nvnSomething"), "crash and missing call");
        Map<String, String> baseline = Collections.singletonMap("DM_VK_PSO_ASYNC", "2");
        CompatEngine.State s = state(i);
        CompatEngine.Plan p = CompatEngine.begin(s, i, rules, oom, baseline, Collections.emptySet(), true);
        check(p.env.equals(Collections.singletonList("DM_VK_PSO_ASYNC=0")), "one OOM trial");
        check(!CompatEngine.confirm(s, true), "cannot confirm running run");
        stable(s); CompatEngine.finish(s, unknown, true);
        check(s.get("phase").equals("awaiting_confirmation") && s.get("confirmed").isEmpty(), "FPS not auto-confirmation");
        check(CompatEngine.confirm(s, true), "user verdict");
        p = CompatEngine.begin(s, i, rules, unknown, baseline, Collections.emptySet(), true);
        check(p.confirmed && p.env.size() == 1, "reuse confirmed exact context");
        CompatEngine.finish(s, unknown, true);
        check(s.get("phase").equals("confirmed"), "short clean run retains earlier confirmation");
        CompatEngine.begin(s, i, rules, unknown, baseline, Collections.emptySet(), true);
        CompatEngine.finish(s, fatal, false);
        check(s.get("confirmed").isEmpty() && s.get("phase").equals("rolled_back"), "crash revokes confirmed setting");
        p = CompatEngine.begin(s, i, rules, oom, baseline, Collections.emptySet(), true);
        check(p.env.isEmpty(), "failed rule not retried");
        s = state(i); CompatEngine.begin(s, i, rules, oom, baseline, Collections.emptySet(), true);
        p = CompatEngine.begin(s, i, rules, oom, baseline, Collections.emptySet(), true);
        check(p.env.isEmpty() && s.number("attempts") == 1, "process death rollback");
        s = state(i); CompatEngine.begin(s, i, rules, oom, baseline, Collections.emptySet(), true);
        stable(s); CompatEngine.finish(s, unknown, true); CompatEngine.confirm(s, false);
        check(CompatEngine.begin(s, i, rules, oom, baseline, Collections.emptySet(), true).env.isEmpty(), "wrong image rollback");
        s = state(i); CompatEngine.begin(s, i, rules, oom, baseline, Collections.emptySet(), true);
        for (int j = 0; j < 25; j++) CompatEngine.progress(s, 1000, true, false);
        CompatEngine.finish(s, unknown, true);
        check(s.get("phase").equals("unvalidated") && !CompatEngine.confirm(s, true), "background time not validation");
        s = state(i); CompatEngine.begin(s, i, rules, oom, baseline, Collections.emptySet(), true);
        CompatEngine.progress(s, 500000, true, true); CompatEngine.finish(s, unknown, true);
        check(s.get("phase").equals("unvalidated"), "long scheduling gap not validation");
        CompatEngine.begin(s, i, rules, oom, baseline, Collections.emptySet(), true);
        check(s.number("attempts") == 1, "inconclusive replay does not exhaust distinct candidates");
        stable(s); CompatEngine.finish(s, oom, true);
        check(s.get("phase").equals("rolled_back") && s.get("reason").equals("symptom_persists"), "same error is not fixed");
        s = state(i);
        check(CompatEngine.begin(s, i, rules, oom, baseline, Collections.singleton("DM_VK_PSO_ASYNC"), true).env.isEmpty(), "manual wins");
        s = state(i); check(CompatEngine.begin(s, i, rules, oom, baseline, Collections.emptySet(), false).env.isEmpty(), "disabled");
        s = state(i); check(CompatEngine.begin(s, i, rules, unknown, baseline, Collections.emptySet(), true).env.isEmpty(), "unknown evidence observe only");
        s = state(i); check(CompatEngine.begin(s, i, rules, CompatEngine.diagnose("SIGILL"), baseline, Collections.emptySet(), true).env.isEmpty(), "no invented opcode patch");
        s = state(i); s.set("attempts", "3"); check(CompatEngine.begin(s, i, rules, oom, baseline, Collections.emptySet(), true).env.isEmpty(), "retry bound");
        Map<String, String> incomplete = facts(tid); incomplete.remove("gpu.device");
        CompatEngine.Identity missing = new CompatEngine.Identity(incomplete);
        check(CompatEngine.begin(state(missing), missing, rules, oom, baseline, Collections.emptySet(), true).env.isEmpty(), "unknown GPU no trial");
        s = state(i); s.set("confirmed", "old");
        check(new CompatEngine.State(s.data, new CompatEngine.Identity(facts("04000470212CE000"))).get("confirmed").isEmpty(), "state context mismatch resets");
        String header = text.substring(0, text.indexOf('\n') + 1);
        String rule = "only_sw2\t1\tsw2\t" + "b".repeat(32) + "\tpipeline_host_memory\tDM_VK_PSO_ASYNC\t0\tdocs/test\n";
        check(CompatEngine.begin(state(i), i, CompatEngine.rules(header + rule), oom, baseline, Collections.emptySet(), true).env.isEmpty(), "build and branch gate");
        refuses(text.replace("compat-1", "compat-2"));
        refuses(text.replace("DM_VK_CS_ASYNC", "DM_SAVE"));
        refuses(text.replace("DM_VK_CS_ASYNC\t0", "DM_VK_CS_ASYNC\t1"));
        refuses(text + text.substring(text.lastIndexOf("serialize_pipeline_allocations")));
        refuses(header + rule.replace("pipeline_host_memory", "black_screen"));
        check(CompatEngine.environment(Arrays.asList("A=1", "A=2", "invalid")).get("A").equals("2"), "env last wins");
        CompatEngine.Identity sw2 = new CompatEngine.Identity(facts("04000470212CE000"));
        check(CompatEngine.begin(state(sw2), sw2, rules, oom, baseline, Collections.emptySet(), true).env.size() == 1, "SW2 same general trial path");
        s = state(i); CompatEngine.begin(s, i, rules, oom, baseline, Collections.emptySet(), true);
        CompatEngine.finish(s, unknown, true);
        check(CompatEngine.confirm(s, false), "negative visual verdict needs no minimum duration");
        s = state(i); CompatEngine.begin(s, i, rules, oom, baseline, Collections.emptySet(), true);
        stable(s); CompatEngine.finish(s, unknown, true); CompatEngine.confirm(s, true);
        java.io.ByteArrayOutputStream bytes = new java.io.ByteArrayOutputStream(); s.data.store(bytes, "test");
        Properties loaded = new Properties(); loaded.load(new java.io.ByteArrayInputStream(bytes.toByteArray()));
        check(new CompatEngine.State(loaded).get("confirmed").equals(s.get("confirmed")), "persistent confirmed state");
        List<CompatEngine.Rule> revised = CompatEngine.rules(text.replace("serialize_pipeline_allocations\t1", "serialize_pipeline_allocations\t2"));
        check(CompatEngine.begin(s, i, revised, unknown, baseline, Collections.emptySet(), true).env.isEmpty(), "changed rule cannot inherit confirmation");
        s = state(i);
        check(CompatEngine.begin(s, i, rules, oom, baseline, Collections.emptySet(), false).env.isEmpty()
                && s.number("attempts") == 0, "matching error does not authorize a default trial");
        CompatEngine.finish(s, oom, true);
        CompatEngine.requestTrial(s);
        boolean requested = CompatEngine.takeRequest(s);
        check(requested && !CompatEngine.takeRequest(s), "request consumed exactly once");
        check(CompatEngine.begin(s, i, rules, oom, baseline, Collections.emptySet(), requested).env.size() == 1, "explicit one-play request");
        CompatEngine.finish(s, unknown, true);
        check(CompatEngine.begin(s, i, rules, oom, baseline, Collections.emptySet(), CompatEngine.takeRequest(s)).env.isEmpty(), "short trial is not retried automatically");
        CompatEngine.finish(s, unknown, true);
        CompatEngine.requestTrial(s);
        CompatEngine.begin(s, i, rules, oom, baseline, Collections.emptySet(), CompatEngine.takeRequest(s));
        stable(s); CompatEngine.finish(s, unknown, true); CompatEngine.confirm(s, true);
        check(CompatEngine.begin(s, i, rules, unknown, baseline, Collections.emptySet(), false).confirmed, "confirmed setting alone can be reused without a request");
        CompatEngine.finish(s, unknown, true);
        CompatEngine.requestTrial(s); CompatEngine.observeOnly(s);
        check(s.get("confirmed").isEmpty() && !CompatEngine.takeRequest(s)
                && CompatEngine.begin(s, i, rules, oom, baseline, Collections.emptySet(), false).env.isEmpty(), "original-settings action cancels saved fix and request");
        s = state(i); CompatEngine.requestTrial(s);
        check(CompatEngine.begin(s, i, rules, unknown, baseline, Collections.emptySet(), CompatEngine.takeRequest(s)).env.isEmpty(), "no rule no change even with request");
        CompatEngine.finish(s, unknown, true);
        check(!CompatEngine.takeRequest(s), "unmatched request cannot arm a later run");
        s = state(i); CompatEngine.requestTrial(s);
        check(!CompatEngine.takeRequest(new CompatEngine.State(s.data, sw2)), "request never crosses context");
        s = state(i); CompatEngine.requestTrial(s);
        CompatEngine.begin(s, i, rules, oom, baseline, Collections.emptySet(), CompatEngine.takeRequest(s));
        check(CompatEngine.begin(s, i, rules, oom, baseline, Collections.emptySet(), CompatEngine.takeRequest(s)).env.isEmpty(), "process death cannot arm next candidate");
        System.out.println(checks + " compatibility checks passed");
    }
}
