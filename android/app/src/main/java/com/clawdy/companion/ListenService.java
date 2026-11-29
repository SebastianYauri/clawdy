package com.clawdy.companion;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.IBinder;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

/**
 * Keeps one streaming connection to the topic and turns each message from the PC into a phone
 * notification; the watch app (Mi Fitness, Zepp, Gadgetbridge…) mirrors it and the watch buzzes.
 */
public class ListenService extends Service {
    static final String CH_NOTICES = "notices";
    static final String CH_RUNNING = "running";
    private static final int ONGOING_ID = 1;

    static volatile String status = "";          // shown on the main screen
    private volatile boolean running;
    private volatile HttpURLConnection conn;
    private Thread thread;
    private int nextId = 100;

    static void start(Context c) {
        if (Link.load(c) == null) return;
        Intent i = new Intent(c, ListenService.class);
        c.startForegroundService(i);
    }

    static void stop(Context c) {
        c.stopService(new Intent(c, ListenService.class));
    }

    static void channels(Context c) {
        NotificationManager nm = c.getSystemService(NotificationManager.class);
        NotificationChannel notices = new NotificationChannel(CH_NOTICES,
                c.getString(R.string.channel_notices), NotificationManager.IMPORTANCE_HIGH);
        notices.enableVibration(true);
        nm.createNotificationChannel(notices);
        NotificationChannel run = new NotificationChannel(CH_RUNNING,
                c.getString(R.string.channel_running), NotificationManager.IMPORTANCE_MIN);
        run.setShowBadge(false);
        nm.createNotificationChannel(run);
    }

    @Override
    public void onCreate() {
        super.onCreate();
        channels(this);
        PendingIntent open = PendingIntent.getActivity(this, 0, new Intent(this, MainActivity.class),
                PendingIntent.FLAG_IMMUTABLE);
        Notification n = new Notification.Builder(this, CH_RUNNING)
                .setSmallIcon(R.drawable.ic_notif)
                .setContentTitle(getString(R.string.running_title))
                .setContentText(getString(R.string.running_text))
                .setContentIntent(open)
                .setOngoing(true)
                .build();
        if (Build.VERSION.SDK_INT >= 34) {
            startForeground(ONGOING_ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
        } else {
            startForeground(ONGOING_ID, n);
        }
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        if (Link.load(this) == null) {
            stopSelf();
            return START_NOT_STICKY;
        }
        if (!running) {
            running = true;
            thread = new Thread(this::loop, "clawdy-listen");
            thread.start();
            new Thread(this::watchFace, "clawdy-face").start();
        }
        return START_STICKY;
    }

    @Override
    public void onDestroy() {
        running = false;
        HttpURLConnection c = conn;
        if (c != null) c.disconnect();
        if (thread != null) thread.interrupt();
        status = getString(R.string.status_stopped);
        super.onDestroy();
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    private void loop() {
        long wait = 3000;
        while (running) {
            Link link = Link.load(this);
            if (link == null) break;
            try {
                String since = Link.lastId(this);
                HttpURLConnection c = (HttpURLConnection) new URL(link.streamUrl(since)).openConnection();
                conn = c;
                c.setConnectTimeout(15000);
                c.setReadTimeout(120000);                 // the server sends a keepalive every ~45 s
                c.setRequestProperty("User-Agent", "clawdy-android/1.0");
                if (c.getResponseCode() != 200) throw new Exception("HTTP " + c.getResponseCode());
                status = getString(R.string.status_listening);
                wait = 3000;
                try (BufferedReader r = new BufferedReader(
                        new InputStreamReader(c.getInputStream(), StandardCharsets.UTF_8))) {
                    String line;
                    while (running && (line = r.readLine()) != null) {
                        handle(line);
                    }
                }
            } catch (Exception e) {
                status = getString(R.string.status_retrying);
            } finally {
                HttpURLConnection c = conn;
                if (c != null) c.disconnect();
                conn = null;
            }
            if (!running) break;
            try {
                Thread.sleep(wait);
            } catch (InterruptedException e) {
                break;
            }
            wait = Math.min(wait * 2, 60000);
        }
        running = false;
    }

    /**
     * For the Clawdy Live watch face: every 10 s ask the PC (same Wi-Fi) what Claude Code is doing
     * and, when it changed, pass it to the watch as weather through Gadgetbridge (Weather.java).
     */
    private void watchFace() {
        String sent = "";
        int fails = 0;
        while (running) {
            Link link = Link.load(this);
            if (link != null && link.pc != null) {
                try {
                    HttpURLConnection c = (HttpURLConnection) new URL(link.pc).openConnection();
                    c.setConnectTimeout(4000);
                    c.setReadTimeout(4000);
                    StringBuilder b = new StringBuilder();
                    try (BufferedReader r = new BufferedReader(
                            new InputStreamReader(c.getInputStream(), StandardCharsets.UTF_8))) {
                        String l;
                        while ((l = r.readLine()) != null) b.append(l);
                    }
                    c.disconnect();
                    JSONObject snap = new JSONObject(b.toString());
                    JSONObject d = new JSONObject();
                    d.put("state", snap.optString("state", "idle"));
                    JSONArray rings = snap.optJSONArray("rings");
                    String[] keys = {"s", "w", "m"};
                    for (int i = 0; i < 3; i++) {
                        JSONObject r = rings != null ? rings.optJSONObject(i) : null;
                        d.put(keys[i], r != null ? r.optDouble("pct", 0) : 0);
                    }
                    String now = d.toString();
                    if (!now.equals(sent)) {
                        Weather.send(this, d);
                        sent = now;
                    }
                    fails = 0;
                } catch (Exception e) {
                    if (++fails == 3 && !sent.isEmpty()) {          // the PC went away: say so on the watch
                        try {
                            JSONObject d = new JSONObject(sent);
                            d.put("state", "offline");
                            Weather.send(this, d);
                            sent = d.toString();
                        } catch (Exception ignored) {
                        }
                    }
                }
            }
            try {
                Thread.sleep(10000);
            } catch (InterruptedException e) {
                break;
            }
        }
    }

    private void handle(String line) {
        try {
            JSONObject m = new JSONObject(line);
            if (!"message".equals(m.optString("event"))) return;
            Link.setLastId(this, m.optString("id"));
            JSONArray tags = m.optJSONArray("tags");
            if (tags != null) {
                for (int i = 0; i < tags.length(); i++) {
                    String tag = tags.optString(i);
                    if (Link.LINKED_TAG.equals(tag)) return;     // our own hello to the PC
                    if (Weather.TAG.equals(tag)) {               // live state for a watch face, not a notice
                        Weather.send(this, new JSONObject(m.optString("message", "{}")));
                        return;
                    }
                }
            }
            notify(this, m.optString("title", "Clawdy"), m.optString("message", ""), nextId++);
        } catch (Exception ignored) {
        }
    }

    static void notify(Context c, String title, String text, int id) {
        PendingIntent open = PendingIntent.getActivity(c, 0, new Intent(c, MainActivity.class),
                PendingIntent.FLAG_IMMUTABLE);
        Notification n = new Notification.Builder(c, CH_NOTICES)
                .setSmallIcon(R.drawable.ic_notif)
                .setContentTitle(title)
                .setContentText(text)
                .setStyle(new Notification.BigTextStyle().bigText(text))
                .setCategory(Notification.CATEGORY_MESSAGE)
                .setContentIntent(open)
                .setAutoCancel(true)
                .build();
        try {
            c.getSystemService(NotificationManager.class).notify(id, n);
        } catch (SecurityException ignored) {        // notifications not allowed yet
        }
    }
}
