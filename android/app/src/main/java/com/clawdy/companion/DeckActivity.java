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

    private void build() {
        boolean wide = getResources().getConfiguration().orientation == Configuration.ORIENTATION_LANDSCAPE;
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(wide ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
        root.setBackgroundColor(BG);
        int pad = dp(16);
        root.setPadding(pad, pad, pad, pad);
        if (live == null) live = new LiveView(this);
        if (live.getParent() != null) ((LinearLayout) live.getParent()).removeView(live);
        root.addView(live, wide ? new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, 3f)
                : new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 3f));

        LinearLayout buttons = new LinearLayout(this);
        buttons.setOrientation(wide ? LinearLayout.VERTICAL : LinearLayout.HORIZONTAL);
        root.addView(buttons, wide ? new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, 1.2f)
                : new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f));
        button(buttons, getString(R.string.deck_focus), ORANGE, v -> act("focus"));
        button(buttons, getString(R.string.deck_walk), CARD, v -> act("walk"));
        button(buttons, getString(buzzOn() ? R.string.deck_buzz_on : R.string.deck_buzz_off), CARD, v -> {
            getSharedPreferences("deck", MODE_PRIVATE).edit().putBoolean("buzz", !buzzOn()).apply();
            if (buzzOn()) buzz(new long[]{0, 60});
            build();
        });
        button(buttons, getString(R.string.deck_exit), CARD, v -> finish());
        setContentView(root);
        fullScreen();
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

    private void button(LinearLayout parent, String text, int color, View.OnClickListener click) {
        Button b = new Button(this);
        b.setText(text);
        b.setAllCaps(false);
        b.setTextSize(20);
        b.setTextColor(Color.WHITE);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(color);
        bg.setCornerRadius(dp(18));
        b.setBackground(bg);
        b.setOnClickListener(click);
        boolean vertical = parent.getOrientation() == LinearLayout.VERTICAL;
        LinearLayout.LayoutParams lp = vertical
                ? new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f)
                : new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, 1f);
        int m = dp(6);
        lp.setMargins(m, m, m, m);
        parent.addView(b, lp);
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
    private void act(String name) {
        Link link = Link.load(this);
        if (link == null || link.pc == null) {
            Toast.makeText(this, R.string.live_rescan, Toast.LENGTH_LONG).show();
            return;
        }
        String url = link.pc.replace("/clawdy?", "/clawdy/do?") + "&a=" + name;
        new Thread(() -> {
            boolean ok = false;
            try {
                ok = new JSONObject(get(url)).optBoolean("ok");
            } catch (Exception ignored) {
            }
            final boolean done = ok;
            ui.post(() -> Toast.makeText(this, done ? R.string.deck_done : R.string.live_offline,
                    Toast.LENGTH_SHORT).show());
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
