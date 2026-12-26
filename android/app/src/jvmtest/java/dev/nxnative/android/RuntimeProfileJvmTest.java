package dev.nxnative.android;

import java.io.File;
import java.nio.file.Files;

public final class RuntimeProfileJvmTest {
    private static void check(boolean ok) { if (!ok) throw new AssertionError(); }
    public static void main(String[] args) throws Exception {
        File root = new File(args[0]);
        Profile.runtimeRoot = new File(root, "registry");
        String id = "0100000000AA0000";
        File source = new File(root, "survey");
        Files.createDirectories(source.toPath());
        Files.writeString(new File(source, "launcher.tsv").toPath(), id + "\tSurveyed game\t0\t\t0 main=" + "a".repeat(32) + "\t\tbring-up\n");
        Files.writeString(new File(source, "native.tsv").toPath(), "schema\tfoxstream-profile-1\n");
        Files.writeString(new File(source, "game.tsv").toPath(), "title_id\t" + id + "\n");
        Files.writeString(new File(source, "patches.py").toPath(), "must never be imported\n");
        check(Profile.of(id) == null);
        Profile.installRuntime(source, id);
        Profile p = Profile.of(id);
        check(p != null && p.runtime && p.name.equals("Surveyed game") && p.buildMap().containsKey(0L));
        check(!new File(Profile.runtimeDir(id), "patches.py").exists());
        check(Profile.missing(id, null) == null);
        check(Profile.runtimeDir("../0100000000AA0000") == null);
        check(Profile.runtimeDir("0100000000AA0001") == null);
        check(Profile.of("01006BB00C6F0000") != null && !Profile.of("01006BB00C6F0000").runtime);
        Files.delete(new File(Profile.runtimeDir(id), "native.tsv").toPath());
        check(Profile.of(id) == null);
        Profile.installRuntime(source, id);
        Files.writeString(new File(Profile.runtimeDir(id), "launcher.tsv").toPath(), "0400000000AA0000\tWrong title\t0\t\t\t\tbring-up\n");
        check(Profile.of(id) == null);
        System.out.println("runtime registry: published, persisted, isolated, and catalog priority retained");
    }
}
