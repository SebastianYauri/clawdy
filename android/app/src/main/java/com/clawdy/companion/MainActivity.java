package com.clawdy.companion;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.PowerManager;
import android.provider.Settings;
import android.text.InputType;
import android.widget.EditText;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

/** One screen: "scan the code on your PC" until linked, then the status and a test button. */
public class MainActivity extends Activity {
    private static final int BG = 0xFF1C1A17, TXT = 0xFFF5EDE0, DIM = 0xFF9E968C, ORANGE = 0xFFD97757, CARD = 0xFF2B2724;
    // Apps that pass phone notifications to a watch, most likely first.
    private static final String[] WATCH_APPS = {"com.xiaomi.wearable", "com.mi.health", "com.huami.watch.hmwatchmanager",
            "nodomain.freeyourgadget.gadgetbridge", "com.huawei.health", "com.samsung.android.app.watchmanager"};

    private LinearLayout box;
    private TextView status;
    private LiveView live;
    private volatile boolean polling;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final Runnable anim = new Runnable() {
        @Override
        public void run() {
            if (live != null) live.step();
            ui.postDelayed(this, 320);
        }
    };
    private final Runnable refresh = new Runnable() {
        @Override
        public void run() {
            if (status != null && Link.load(MainActivity.this) != null) {
                String s = ListenService.status;
                String line = s == null || s.isEmpty() ? getString(R.string.status_listening) : s;
                if (!Weather.last.isEmpty()) line += "\n⌚ " + Weather.last;
                status.setText(line);
            }
            ui.postDelayed(this, 2000);
        }
    };

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        ListenService.channels(this);
        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(BG);
        box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        int pad = dp(24);
        box.setPadding(pad, dp(40), pad, pad);
        scroll.addView(box);
        setContentView(scroll);
        if (Build.VERSION.SDK_INT >= 33
                && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 1);
        }
        handle(getIntent());
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        handle(intent);
    }

    @Override
    protected void onResume() {
        super.onResume();
        ui.post(refresh);
        ui.post(anim);
        startPolling();
        if (live != null) live.startFrames();
    }

    @Override
    protected void onPause() {
        ui.removeCallbacks(refresh);
        ui.removeCallbacks(anim);
        polling = false;
        if (live != null) live.stopFrames();
        super.onPause();
    }

    /** While the screen is open, ask the PC what Claude Code is doing every 3 seconds. */
    private void startPolling() {
        if (polling) return;
        polling = true;
        new Thread(() -> {
            while (polling) {
                Link link = Link.load(this);
                final LiveView view = live;
                if (link == null || view == null) {
                    sleep(1000);
                    continue;
                }
                if (link.pc == null) {
                    ui.post(() -> view.offline(getString(R.string.live_rescan)));
                    sleep(3000);
                    continue;
                }
                try {
                    HttpURLConnection c = (HttpURLConnection) new URL(link.pc).openConnection();
                    c.setConnectTimeout(2500);
                    c.setReadTimeout(2500);
                    StringBuilder b = new StringBuilder();
                    try (BufferedReader r = new BufferedReader(
                            new InputStreamReader(c.getInputStream(), StandardCharsets.UTF_8))) {
                        String line;
                        while ((line = r.readLine()) != null) b.append(line);
                    }
                    c.disconnect();
                    final JSONObject snap = new JSONObject(b.toString());
                    ui.post(() -> view.update(snap));
                } catch (Exception e) {
                    ui.post(() -> view.offline(getString(R.string.live_offline)));
                }
                sleep(3000);
            }
        }, "clawdy-live").start();
    }

    private static void sleep(long ms) {
        try {
            Thread.sleep(ms);
        } catch (InterruptedException ignored) {
        }
    }

    private void handle(Intent intent) {
        Link link = intent != null ? Link.fromUri(intent.getData()) : null;
        if (link != null) {
            link.save(this);
            ListenService.stop(this);
            ListenService.start(this);
            link.announce(Build.MANUFACTURER + " " + Build.MODEL);
            ListenService.notify(this, getString(R.string.linked_title), getString(R.string.linked_text), 2);
            intent.setData(null);
        }
        render();
        if (Link.load(this) != null) ListenService.start(this);
    }

    private void render() {
        box.removeAllViews();
        live = null;
        Link link = Link.load(this);
        if (link != null) {                    // Clawdy, live, as on the PC
            live = new LiveView(this);
            box.addView(live, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT,
                    LinearLayout.LayoutParams.WRAP_CONTENT));
        } else {
            ImageView logo = new ImageView(this);
            logo.setImageResource(R.drawable.ic_launcher);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(dp(96), dp(96));
            lp.gravity = Gravity.CENTER_HORIZONTAL;
            box.addView(logo, lp);
            text(getString(R.string.app_name), 28, ORANGE, true, Gravity.CENTER, 8);
        }

        if (link == null) {
            text(getString(R.string.scan_title), 20, TXT, true, Gravity.CENTER, 24);
            text(getString(R.string.scan_steps), 15, DIM, false, Gravity.START, 16);
            text(getString(R.string.manual_title), 14, DIM, false, Gravity.START, 28);
            EditText code = new EditText(this);
            code.setHint("clawdy-…");
            code.setSingleLine(true);
            code.setTextColor(TXT);
            code.setHintTextColor(DIM);
            code.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
            box.addView(code, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT,
                    LinearLayout.LayoutParams.WRAP_CONTENT));
            button(getString(R.string.manual_button), CARD, v -> {
                String t = code.getText().toString().trim();
                Link l = Link.fromUri(Uri.parse("clawdy://link?server=" + Uri.encode(Link.DEFAULT_SERVER)
                        + "&topic=" + Uri.encode(t)));
                if (l == null) {
                    Toast.makeText(this, R.string.manual_bad, Toast.LENGTH_LONG).show();
                    return;
                }
                handle(new Intent(Intent.ACTION_VIEW, Uri.parse("clawdy://link?server="
                        + Uri.encode(l.server) + "&topic=" + Uri.encode(l.topic))));
            });
            faceWizard();
            return;
        }
        status = text(getString(R.string.status_listening), 13, DIM, false, Gravity.CENTER, 12);
        button(getString(R.string.deck_open), ORANGE, v -> startActivity(new Intent(this, DeckActivity.class)));
        button(getString(R.string.test_button), ORANGE, v ->
                ListenService.notify(this, getString(R.string.test_title), getString(R.string.test_text), 3));
        text(getString(R.string.watch_hint), 14, DIM, false, Gravity.START, 20);
        button(getString(R.string.open_watch_app), CARD, v -> openWatchApp());
        PowerManager pm = getSystemService(PowerManager.class);
        if (pm != null && !pm.isIgnoringBatteryOptimizations(getPackageName())) {
            text(getString(R.string.battery_hint), 14, DIM, false, Gravity.START, 20);
            button(getString(R.string.battery_button), CARD, v -> askBattery());
        }
        TextView unlink = text(getString(R.string.unlink), 13, DIM, false, Gravity.CENTER, 32);
        unlink.setOnClickListener(v -> {
            Link.forget(this);
            ListenService.stop(this);
            render();
        });
        faceWizard();
    }

    // ------------------------------------------------------------ Clawdy on the watch face

    private static final String[] GB = {"nodomain.freeyourgadget.gadgetbridge",
            "nodomain.freeyourgadget.gadgetbridge.nightly"};

    private String gadgetbridge() {
        for (String p : GB) {
            if (getPackageManager().getLaunchIntentForPackage(p) != null) return p;
        }
        return null;
    }

    /**
     * For watches that only take watch faces (Redmi Watch 5 Lite…): one button after another to
     * get Clawdy moving on the watch with the usage bars, through Gadgetbridge.
     */
    private void faceWizard() {
        if (!FaceProvider.has(this, FaceProvider.FACE)) return;
        text(getString(R.string.face_title), 18, ORANGE, true, Gravity.START, 36);
        text(getString(R.string.face_intro), 14, DIM, false, Gravity.START, 6);
        final String gb = gadgetbridge();
        if (gb == null) {
            button(getString(R.string.face_step1), ORANGE, v -> startActivity(new Intent(Intent.ACTION_VIEW,
                    Uri.parse("https://f-droid.org/packages/nodomain.freeyourgadget.gadgetbridge/"))));
            text(getString(R.string.face_step1_hint), 13, DIM, false, Gravity.START, 6);
            return;
        }
        text(getString(R.string.face_step1_done), 14, 0xFF73C773, false, Gravity.START, 12);
        button(getString(R.string.face_step2), CARD, v -> {
            Intent i = getPackageManager().getLaunchIntentForPackage(gb);
            if (i != null) startActivity(i);
        });
        text(getString(R.string.face_step2_hint), 13, DIM, false, Gravity.START, 6);
        button(getString(R.string.face_step3), ORANGE, v -> installFace(gb, FaceProvider.FACE));
        text(getString(R.string.face_step3_hint), 13, DIM, false, Gravity.START, 6);
        if (FaceProvider.has(this, FaceProvider.FACE_SAFE)) {
            TextView safe = text(getString(R.string.face_safe), 13, DIM, false, Gravity.START, 10);
            safe.setOnClickListener(v -> installFace(gb, FaceProvider.FACE_SAFE));
        }
        button(getString(R.string.face_test), CARD, v -> {
            try {
                JSONObject d = new JSONObject();
                d.put("state", "happy");
                d.put("s", 72);
                d.put("w", 41);
                d.put("m", 93);
                Weather.send(this, d);
                Toast.makeText(this, R.string.face_test_sent, Toast.LENGTH_LONG).show();
            } catch (Exception ignored) {
            }
        });
    }

    private void installFace(String gb, String name) {
        Uri uri = FaceProvider.uri(name);
        Intent i = new Intent(Intent.ACTION_VIEW);
        i.setDataAndType(uri, "application/octet-stream");
        i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        i.setPackage(gb);
        try {
            startActivity(i);
            return;
        } catch (Exception ignored) {
        }
        try {                                          // let the user pick Gadgetbridge
            Intent any = new Intent(Intent.ACTION_VIEW);
            any.setDataAndType(uri, "*/*");
            any.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            startActivity(Intent.createChooser(any, getString(R.string.face_step3)));
        } catch (Exception e) {
            Toast.makeText(this, R.string.face_no_installer, Toast.LENGTH_LONG).show();
        }
    }

    private void openWatchApp() {
        for (String pkg : WATCH_APPS) {
            Intent i = getPackageManager().getLaunchIntentForPackage(pkg);
            if (i != null) {
                startActivity(i);
                Toast.makeText(this, R.string.open_watch_toast, Toast.LENGTH_LONG).show();
                return;
            }
        }
        Toast.makeText(this, R.string.no_watch_app, Toast.LENGTH_LONG).show();
    }

    private void askBattery() {
        try {
            Intent i = new Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS,
                    Uri.parse("package:" + getPackageName()));
            startActivity(i);
        } catch (Exception e) {
            startActivity(new Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS));
        }
    }

    private TextView text(String s, int sp, int color, boolean bold, int gravity, int topDp) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextSize(sp);
        t.setTextColor(color);
        t.setGravity(gravity);
        t.setLineSpacing(0, 1.15f);
        if (bold) t.setTypeface(Typeface.DEFAULT_BOLD);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.topMargin = dp(topDp);
        box.addView(t, lp);
        return t;
    }

    private void button(String s, int color, View.OnClickListener click) {
        Button b = new Button(this);
        b.setText(s);
        b.setAllCaps(false);
        b.setTextSize(16);
        b.setTextColor(Color.WHITE);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(color);
        bg.setCornerRadius(dp(12));
        b.setBackground(bg);
        b.setOnClickListener(click);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, dp(52));
        lp.topMargin = dp(12);
        box.addView(b, lp);
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }
}
