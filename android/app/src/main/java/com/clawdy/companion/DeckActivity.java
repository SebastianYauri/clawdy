package com.clawdy.companion;

import android.app.Activity;
import android.content.res.Configuration;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.Toast;

import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

/**
 * Deck mode: a phone or an old tablet standing on the desk, always on, full screen. Clawdy live
 * on one side, big buttons on the other that act on the PC (bring Claude Code to the front,
 * send Clawdy for a walk).
 */
public class DeckActivity extends Activity {
    private static final int BG = 0xFF141210, ORANGE = 0xFFD97757, CARD = 0xFF2B2724;

    private LiveView live;
    private volatile boolean polling;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final Runnable anim = new Runnable() {
        @Override
        public void run() {
            live.step();
            ui.postDelayed(this, 320);
        }
    };

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        build();
    }

    @Override
    public void onConfigurationChanged(Configuration c) {
        super.onConfigurationChanged(c);
        build();
    }

    private LinearLayout grid;
    private String gridKey = "";
    private JSONObject lastSnap;

    private void build() {
        boolean wide = getResources().getConfiguration().orientation == Configuration.ORIENTATION_LANDSCAPE;
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(wide ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
        root.setBackgroundColor(BG);
        int pad = dp(10);
        root.setPadding(pad, pad, pad, pad);
        if (live == null) live = new LiveView(this);
        if (live.getParent() != null) ((LinearLayout) live.getParent()).removeView(live);
        // Clawdy big on the left (on top when the phone stands upright), the buttons on the right
        root.addView(live, wide ? new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, 1.15f)
                : new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1.1f));
        android.widget.ScrollView scroll = new android.widget.ScrollView(this);
        grid = new LinearLayout(this);
        grid.setOrientation(LinearLayout.VERTICAL);
        scroll.addView(grid);
        root.addView(scroll, wide ? new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, 1f)
                : new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f));
        setContentView(root);
        gridKey = "";
        fillGrid(lastSnap);
        fullScreen();
    }

    /** One tile of the grid: [label, action, id (or null), color]. */
    private static String[] t(String label, String action, String id, String color) {
        return new String[]{label, action, id, color};
    }

    /** The buttons, three per row: your open chats, Claude, music, volume, Clawdy, your own. */
    private void fillGrid(JSONObject snap) {
        java.util.List<String[]> tiles = new java.util.ArrayList<>();
        org.json.JSONArray chats = snap != null ? snap.optJSONArray("chats") : null;
        for (int i = 0; chats != null && i < chats.length(); i++) {
            JSONObject c = chats.optJSONObject(i);
            if (c != null) tiles.add(t("💬 " + c.optString("project"), "focus", c.optString("id"), "chat"));
        }
        tiles.add(t(getString(R.string.deck_focus), "focus", null, "accent"));
        tiles.add(t(getString(R.string.deck_newchat), "newchat", null, "card"));
        tiles.add(t(getString(R.string.deck_costume), "costume", null, "card"));
        tiles.add(t("⏮", "prev", null, "music"));
        tiles.add(t("⏯", "play", null, "music"));
        tiles.add(t("⏭", "next", null, "music"));
        tiles.add(t("🔉", "voldown", null, "music"));
        tiles.add(t("🔇", "mute", null, "music"));
        tiles.add(t("🔊", "volup", null, "music"));
        org.json.JSONArray mine = snap != null ? snap.optJSONArray("buttons") : null;
        for (int i = 0; mine != null && i < mine.length(); i++) {
            tiles.add(t(mine.optString(i), "custom", String.valueOf(i), "mine"));
        }
        tiles.add(t(getString(R.string.deck_walk), "walk", null, "card"));
        tiles.add(t(getString(buzzOn() ? R.string.deck_buzz_on : R.string.deck_buzz_off), "buzz", null, "card"));
        tiles.add(t(getString(R.string.deck_exit), "exit", null, "card"));

        StringBuilder key = new StringBuilder();
        for (String[] x : tiles) key.append(x[0]).append('|').append(x[2]).append(';');
        if (key.toString().equals(gridKey) || grid == null) return;
        gridKey = key.toString();
        grid.removeAllViews();
        LinearLayout row = null;
        for (int i = 0; i < tiles.size(); i++) {
            if (i % 3 == 0) {
                row = new LinearLayout(this);
                row.setOrientation(LinearLayout.HORIZONTAL);
                grid.addView(row, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(72)));
            }
            tile(row, tiles.get(i));
        }
        for (int i = tiles.size() % 3; i != 0 && i < 3; i++) {     // keep the last row's tiles the same width
            View gap = new View(this);
            row.addView(gap, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, 1f));
        }
    }

    private void tile(LinearLayout row, String[] x) {
        int color = "accent".equals(x[3]) ? ORANGE : "chat".equals(x[3]) ? 0xFF3A3A55
                : "music".equals(x[3]) ? 0xFF22343A : "mine".equals(x[3]) ? 0xFF3A2F22 : CARD;
        Button b = new Button(this);
        b.setText(x[0]);
        b.setAllCaps(false);
        b.setTextSize(x[0].length() <= 2 ? 26 : 15);
        b.setTextColor(Color.WHITE);
        b.setSingleLine(true);
        b.setEllipsize(android.text.TextUtils.TruncateAt.END);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(color);
        bg.setCornerRadius(dp(16));
        b.setBackground(bg);
        b.setOnClickListener(v -> {
            v.performHapticFeedback(android.view.HapticFeedbackConstants.VIRTUAL_KEY);
            switch (x[1]) {
                case "exit":
                    finish();
                    break;
                case "buzz":
                    getSharedPreferences("deck", MODE_PRIVATE).edit().putBoolean("buzz", !buzzOn()).apply();
                    if (buzzOn()) buzz(new long[]{0, 60});
                    gridKey = "";
                    fillGrid(lastSnap);
                    break;
                default:
                    act(x[1], x[2]);
            }
        });
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, 1f);
        int m = dp(4);
        lp.setMargins(m, m, m, m);
        row.addView(b, lp);
    }

    private void fullScreen() {
        if (android.os.Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController c = getWindow().getInsetsController();
            if (c != null) {
                c.hide(WindowInsets.Type.statusBars() | WindowInsets.Type.navigationBars());
                c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
            }
        } else {
            getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_FULLSCREEN
                    | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
        }
    }

    // ------------------------------------------------------------ vibration

    private long lastDone = -1, lastAsk = -1;
    private int lastLevel = -1;

    private boolean buzzOn() {
        return getSharedPreferences("deck", MODE_PRIVATE).getBoolean("buzz", true);
    }

    private void buzz(long[] pattern) {
        if (!buzzOn()) return;
        Vibrator v = getSystemService(Vibrator.class);
        if (v != null && v.hasVibrator()) v.vibrate(VibrationEffect.createWaveform(pattern, -1));
    }

    /** Different buzzes: a quick double tap when Claude finishes, a long insistent one when it
     *  asks for permission, three taps when a bar turns yellow or red. Never on the first sample. */
    private void react(JSONObject snap) {
        long done = snap.optLong("done"), ask = snap.optLong("ask");
        int level = 0;
        org.json.JSONArray rings = snap.optJSONArray("rings");
        for (int i = 0; rings != null && i < rings.length(); i++) {
            double pct = rings.optJSONObject(i) != null ? rings.optJSONObject(i).optDouble("pct", 0) : 0;
            level = Math.max(level, pct >= 90 ? 2 : pct >= 70 ? 1 : 0);
        }
        if (lastDone >= 0) {
            if (ask > lastAsk) buzz(new long[]{0, 400, 150, 400, 150, 400});
            else if (level > lastLevel) buzz(new long[]{0, 90, 90, 90, 90, 90});
            else if (done > lastDone) buzz(new long[]{0, 70, 80, 140});
        }
        lastDone = done;
        lastAsk = ask;
        lastLevel = level;
    }

    /** A deck button: ask the PC to do it (same address and key as the live view). */
    private void act(String name, String id) {
        Link link = Link.load(this);
        if (link == null || link.pc == null) {
            Toast.makeText(this, R.string.live_rescan, Toast.LENGTH_LONG).show();
            return;
        }
        String url = link.pc.replace("/clawdy?", "/clawdy/do?") + "&a=" + name
                + (id != null ? "&id=" + android.net.Uri.encode(id) : "");
        new Thread(() -> {
            boolean ok = false;
            try {
                ok = new JSONObject(get(url)).optBoolean("ok");
            } catch (Exception ignored) {
            }
            if (!ok) ui.post(() -> Toast.makeText(this, R.string.live_offline, Toast.LENGTH_SHORT).show());
        }).start();
    }

    static String get(String url) throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setConnectTimeout(2500);
        c.setReadTimeout(2500);
        StringBuilder b = new StringBuilder();
        try (BufferedReader r = new BufferedReader(new InputStreamReader(c.getInputStream(), StandardCharsets.UTF_8))) {
            String line;
            while ((line = r.readLine()) != null) b.append(line);
        } finally {
            c.disconnect();
        }
        return b.toString();
    }

    @Override
    protected void onResume() {
        super.onResume();
        fullScreen();
        ui.post(anim);
        live.startFrames();
        polling = true;
        new Thread(() -> {
            while (polling) {
                Link link = Link.load(this);
                if (link == null || link.pc == null) {
                    ui.post(() -> live.offline(getString(R.string.live_rescan)));
                } else {
                    try {
                        final JSONObject snap = new JSONObject(get(link.pc));
                        ui.post(() -> {
                            live.update(snap);
                            react(snap);
                            lastSnap = snap;
                            fillGrid(snap);
                        });
                    } catch (Exception e) {
                        ui.post(() -> live.offline(getString(R.string.live_offline)));
                    }
                }
                try {
                    Thread.sleep(2000);
                } catch (InterruptedException e) {
                    break;
                }
            }
        }, "clawdy-deck").start();
    }

    @Override
    protected void onPause() {
        polling = false;
        live.stopFrames();
        ui.removeCallbacks(anim);
        super.onPause();
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }
}
