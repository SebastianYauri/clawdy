package com.clawdy.companion;

import android.content.Context;
import android.content.SharedPreferences;
import android.net.Uri;

import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.regex.Pattern;

/** Which computer this phone listens to: the server and private topic from the PC's QR code. */
final class Link {
    static final String LINKED_TAG = "clawdy-linked";       // our own "phone linked" message: never shown
    static final String DEFAULT_SERVER = "https://ntfy.sh";
    private static final Pattern TOPIC = Pattern.compile("[A-Za-z0-9_-]{6,64}");
    private static final String PREFS = "link";

    final String server;
    final String topic;
    final String pc;          // this PC on the home network, for the live screen (may be null)

    Link(String server, String topic, String pc) {
        this.server = server;
        this.topic = topic;
        this.pc = pc;
    }

    /** clawdy://link?server=https://ntfy.sh&topic=clawdy-xxxx, or null if it isn't one of ours. */
    static Link fromUri(Uri uri) {
        if (uri == null || !"clawdy".equals(uri.getScheme()) || !"link".equals(uri.getHost())) return null;
        String server = uri.getQueryParameter("server");
        String topic = uri.getQueryParameter("topic");
        if (server == null || topic == null || !TOPIC.matcher(topic).matches()) return null;
        if (!server.startsWith("https://") && !server.startsWith("http://")) return null;
        while (server.endsWith("/")) server = server.substring(0, server.length() - 1);
        String pc = uri.getQueryParameter("pc");
        if (pc != null && !pc.startsWith("http://") && !pc.startsWith("https://")) pc = null;
        return new Link(server, topic, pc);
    }

    static Link load(Context c) {
        SharedPreferences p = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        String server = p.getString("server", null), topic = p.getString("topic", null);
        return server != null && topic != null ? new Link(server, topic, p.getString("pc", null)) : null;
    }

    void save(Context c) {
        c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
                .putString("server", server).putString("topic", topic).putString("pc", pc)
                .remove("last_id").apply();
    }

    static void forget(Context c) {
        c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().clear().apply();
    }

    static String lastId(Context c) {
        return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString("last_id", null);
    }

    static void setLastId(Context c, String id) {
        c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putString("last_id", id).apply();
    }

    String streamUrl(String since) {
        return server + "/" + topic + "/json" + (since != null ? "?since=" + Uri.encode(since) : "");
    }

    /** Tell the PC's "Connect your watch" window that this phone is listening. Background thread. */
    void announce(String model) {
        new Thread(() -> {
            try {
                HttpURLConnection c = (HttpURLConnection) new URL(server + "/" + topic).openConnection();
                c.setRequestMethod("POST");
                c.setDoOutput(true);
                c.setConnectTimeout(10000);
                c.setReadTimeout(10000);
                c.setRequestProperty("Tags", LINKED_TAG);
                c.setRequestProperty("Priority", "min");
                try (OutputStream o = c.getOutputStream()) {
                    o.write(("linked:" + model).getBytes(StandardCharsets.UTF_8));
                }
                c.getResponseCode();
                c.disconnect();
            } catch (Exception ignored) {
            }
        }).start();
    }
}
