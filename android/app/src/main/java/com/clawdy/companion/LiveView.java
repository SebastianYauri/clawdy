package com.clawdy.companion;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.view.View;

import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Clawdy as on the PC: the pixel crab acting out what Claude Code is doing, and up to three
 * usage bars (green, yellow from 70 %, red from 90 %). Fed with the PC's /clawdy snapshot.
 */
public class LiveView extends View {
    private static final String[] SPRITE = {
            "..XXXXXXXXXX..",
            "..XXXXXXXXXX..",
            "..XXEXXXXEXX..",
            "AAXXEXXXXEXXAA",
            "AAXXXXXXXXXXAA",
            "..XXXXXXXXXX..",
            "..XXXXXXXXXX..",
            "...L.L..L.L...",
            "...L.L..L.L...",
    };
    private static final int ORANGE = 0xFFD97757, EYE = 0xFF1A1412, TXT = 0xFFF5EDE0, DIM = 0xFF9E968C,
            TRACK = 0xFF34302B, GREEN = 0xFF73C773, YELLOW = 0xFFF2C440, RED = 0xFFE85A4F, GREY = 0xFF6E6862;

    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF rect = new RectF();
    private String state = "offline";
    private String caption = "";
    private String detail = "";
    private final String[] names = new String[3];
    private final int[] pcts = new int[3];
    private int bars = 0;
    private int tick = 0;
    private boolean es;

    public LiveView(Context c) {
        super(c);
        es = c.getResources().getConfiguration().getLocales().get(0).getLanguage().equals("es");
        caption = c.getString(R.string.live_waiting);
    }

    /** Called about 3 times a second: the next animation frame. */
    void step() {
        tick++;
        invalidate();
    }

    void offline(String why) {
        state = "offline";
        caption = why;
        detail = "";
        invalidate();
    }

    void update(JSONObject snap) {
        state = snap.optString("state", "idle");
        if ("es".equals(snap.optString("lang"))) es = true;
        if ("en".equals(snap.optString("lang"))) es = false;
        caption = label(state);
        String ask = snap.optString("ask_text", "");
        String where = snap.optString("where", "");
        detail = "notification".equals(state) && !ask.isEmpty() && !"null".equals(ask) ? ask
                : (!where.isEmpty() && !"null".equals(where) ? where : "");
        JSONArray rings = snap.optJSONArray("rings");
        bars = 0;
        for (int i = 0; rings != null && i < rings.length() && i < 3; i++) {
            JSONObject r = rings.optJSONObject(i);
            if (r == null) continue;
            names[bars] = r.optString("k", "");
            pcts[bars] = (int) Math.max(0, Math.min(100, Math.round(r.optDouble("pct", 0))));
            bars++;
        }
        invalidate();
    }

    private String label(String s) {
        switch (s) {
            case "thinking": return es ? "🤔 Pensando" : "🤔 Thinking";
            case "typing": return es ? "⌨️ Escribiendo" : "⌨️ Writing";
            case "building": return es ? "🔨 Ejecutando" : "🔨 Running";
            case "reading": return es ? "📖 Leyendo" : "📖 Reading";
            case "groove": return es ? "🎧 Con un subagente" : "🎧 With a subagent";
            case "juggling": return es ? "🤹 Subagentes" : "🤹 Subagents";
            case "sweeping": return es ? "🧹 Compactando" : "🧹 Compacting";
            case "notification": return es ? "✋ Te necesita" : "✋ Needs you";
            case "error": return es ? "💥 Algo falló" : "💥 Something failed";
            case "happy": return es ? "🎉 ¡Terminó!" : "🎉 Done!";
            default: return es ? "💤 Esperando" : "💤 Waiting";
        }
    }

    // ------------------------------------------------------------ the PC's own drawing

    private JSONArray frameOps;
    private double frameCx, frameCy, frameR;
    private long frameAt;
    private volatile boolean framesOn;
    private final Path path = new Path();
    private final RectF box = new RectF();

    /** Fetch the PC's recorded Clawdy (costume, skin, every animation) about 7 times a second. */
    void startFrames() {
        if (framesOn) return;
        framesOn = true;
        new Thread(() -> {
            while (framesOn) {
                Link link = Link.load(getContext());
                if (link != null && link.pc != null) {
                    try {
                        final JSONObject f = new JSONObject(DeckActivity.get(link.pc.replace("/clawdy?", "/clawdy/frame?")));
                        post(() -> setFrame(f));
                    } catch (Exception ignored) {
                    }
                }
                try {
                    Thread.sleep(140);
                } catch (InterruptedException e) {
                    break;
                }
            }
        }, "clawdy-frames").start();
    }

    void stopFrames() {
        framesOn = false;
    }

    void setFrame(JSONObject f) {
        JSONArray ops = f.optJSONArray("ops");
        if (ops == null || ops.length() == 0) return;
        frameOps = ops;
        frameCx = f.optDouble("cx", 52);
        frameCy = f.optDouble("cy", 54);
        frameR = f.optDouble("r", 48) * 0.62;          // Clawdy and its props, not the whole porthole
        frameAt = System.currentTimeMillis();
        invalidate();
    }

    private static int argb(int rgb) {
        return 0xFF000000 | rgb;
    }

    /** Draw the PC's frame in Clawdy's spot; false when there's no fresh one (then the built-in crab). */
    private boolean drawMirror(Canvas c, float w, float cell) {
        if (frameOps == null || "offline".equals(state) || System.currentTimeMillis() - frameAt > 4000) return false;
        float side = Math.min(w, 12.5f * cell);
        float k = (float) (side / (2 * frameR));
        float ox = w / 2 - (float) (frameCx * k), oy = cell * 6.8f - (float) (frameCy * k);
        Paint p = new Paint();                       // crisp pixel blocks, no seams between them
        for (int i = 0; i < frameOps.length(); i++) {
            JSONArray op = frameOps.optJSONArray(i);
            if (op == null) continue;
            String kind = op.optString(0);
            JSONArray pts = op.optJSONArray(1);
            if (pts == null) continue;
            p.setStyle(Paint.Style.FILL);
            p.setColor(argb(op.optInt(2)));
            switch (kind) {
                case "r":
                    c.drawRect(ox + (float) pts.optDouble(0) * k, oy + (float) pts.optDouble(1) * k,
                            ox + (float) pts.optDouble(2) * k, oy + (float) pts.optDouble(3) * k, p);
                    break;
                case "o":
                    if (op.length() > 3) p.setAlpha((int) Math.round(255 * op.optDouble(3, 1)));
                    box.set(ox + (float) pts.optDouble(0) * k, oy + (float) pts.optDouble(1) * k,
                            ox + (float) pts.optDouble(2) * k, oy + (float) pts.optDouble(3) * k);
                    c.drawOval(box, p);
                    break;
                case "p":
                    path.reset();
                    for (int j = 0; j + 1 < pts.length(); j += 2) {
                        float x = ox + (float) pts.optDouble(j) * k, y = oy + (float) pts.optDouble(j + 1) * k;
                        if (j == 0) path.moveTo(x, y);
                        else path.lineTo(x, y);
                    }
                    path.close();
                    c.drawPath(path, p);
                    break;
                case "l":
                    p.setStyle(Paint.Style.STROKE);
                    p.setStrokeWidth((float) op.optDouble(3, 1) * k);
                    for (int j = 0; j + 3 < pts.length(); j += 2) {
                        c.drawLine(ox + (float) pts.optDouble(j) * k, oy + (float) pts.optDouble(j + 1) * k,
                                ox + (float) pts.optDouble(j + 2) * k, oy + (float) pts.optDouble(j + 3) * k, p);
                    }
                    break;
                case "a":                                  // Tk: counter-clockwise from 3 o'clock
                    p.setStyle(Paint.Style.STROKE);
                    p.setStrokeWidth((float) op.optDouble(5, 1) * k);
                    box.set(ox + (float) pts.optDouble(0) * k, oy + (float) pts.optDouble(1) * k,
                            ox + (float) pts.optDouble(2) * k, oy + (float) pts.optDouble(3) * k);
                    c.drawArc(box, (float) -op.optDouble(3), (float) -op.optDouble(4), false, p);
                    break;
                case "t":
                    p.setTextSize((float) op.optDouble(4, 8) * k);
                    p.setTypeface(op.optInt(5) == 1 ? Typeface.DEFAULT_BOLD : Typeface.DEFAULT);
                    String anchor = op.optString(6, "center");
                    p.setTextAlign(anchor.contains("w") ? Paint.Align.LEFT : anchor.contains("e") ? Paint.Align.RIGHT
                            : Paint.Align.CENTER);
                    c.drawText(op.optString(3), ox + (float) pts.optDouble(0) * k,
                            oy + (float) pts.optDouble(1) * k + p.getTextSize() * 0.35f, p);
                    break;
                default:
                    break;
            }
        }
        return true;
    }

    private static int color(int p) {
        return p >= 90 ? RED : p >= 70 ? YELLOW : GREEN;
    }

    @Override
    protected void onMeasure(int w, int h) {
        int width = MeasureSpec.getSize(w);
        int want = Math.round(width * 1.05f), hs = MeasureSpec.getSize(h), mode = MeasureSpec.getMode(h);
        // in a scrolling screen there's no limit: keep it within about two thirds of the display
        want = Math.min(want, Math.round(getResources().getDisplayMetrics().heightPixels * 0.66f));
        int height = mode == MeasureSpec.EXACTLY ? hs : mode == MeasureSpec.AT_MOST ? Math.min(want, hs) : want;
        setMeasuredDimension(width, height);
    }

    @Override
    protected void onDraw(Canvas canvas) {
        // everything is laid out on a 22 x 23 grid of cells, as large as the view allows
        float cell = Math.min(getWidth() / 22f, getHeight() / 23f);
        canvas.save();
        canvas.translate((getWidth() - 22 * cell) / 2, (getHeight() - 23 * cell) / 2);
        draw(canvas, 22 * cell, cell);
        canvas.restore();
    }

    private void draw(Canvas c, float w, float cell) {
        boolean off = "offline".equals(state);
        // how Clawdy moves in each state
        float dy = 0, dx = 0;
        boolean armsUp = false, blink = tick % 12 == 11, legs = false;
        switch (state) {
            case "happy": dy = (tick % 4 < 2) ? -1.2f : 0; armsUp = true; break;
            case "notification": dx = (tick % 2 == 0) ? -0.3f : 0.3f; armsUp = tick % 4 < 2; break;
            case "typing": case "building": case "sweeping": legs = true; dy = tick % 2 == 0 ? 0 : 0.2f; break;
            case "groove": case "juggling": dy = tick % 2 == 0 ? -0.4f : 0; legs = true; break;
            case "thinking": case "reading": dy = tick % 6 < 3 ? 0 : -0.2f; break;
            case "idle": case "offline": blink = true; dy = tick % 8 < 4 ? 0 : 0.2f; break;
            default: break;
        }
        float x0 = (w - 14 * cell) / 2 + dx * cell, y0 = cell * 3 + dy * cell;
        boolean mirrored = drawMirror(c, w, cell);   // the PC's own Clawdy, when it sends frames
        if (mirrored) y0 = cell * 3;
        if (!mirrored) {
            for (int r = 0; r < SPRITE.length; r++) {
                for (int col = 0; col < SPRITE[r].length(); col++) {
                    char ch = SPRITE[r].charAt(col);
                    if (ch == '.') continue;
                    float y = r;
                    if (ch == 'A' && armsUp) y -= 2;
                    if (ch == 'L' && legs && ((col == 3 || col == 8) == (tick % 2 == 0)) && r == 8) continue;
                    int color = off ? GREY : ORANGE;
                    if (ch == 'E') color = blink && r == 2 ? color : EYE;
                    paint.setColor(color);
                    c.drawRect(x0 + col * cell, y0 + y * cell, x0 + (col + 1) * cell, y0 + (y + 1) * cell, paint);
                }
            }
            if (armsUp) {                                    // shoulders under raised claws
                paint.setColor(off ? GREY : ORANGE);
                c.drawRect(x0, y0 + 2 * cell, x0 + 2 * cell, y0 + 3 * cell, paint);
                c.drawRect(x0 + 12 * cell, y0 + 2 * cell, x0 + 14 * cell, y0 + 3 * cell, paint);
            }
            if ("thinking".equals(state)) {                  // a thought bubble with growing dots
                paint.setColor(TXT);
                rect.set(x0 + 11 * cell, y0 - 3 * cell, x0 + 17 * cell, y0 - 0.6f * cell);
                c.drawRoundRect(rect, cell, cell, paint);
                paint.setColor(EYE);
                for (int k = 0; k <= tick % 3; k++) c.drawCircle(x0 + (12.5f + 1.5f * k) * cell, y0 - 1.8f * cell, cell * 0.4f, paint);
            }
        }
        // caption and detail
        float y = y0 + 11.5f * cell;
        paint.setTypeface(Typeface.DEFAULT_BOLD);
        paint.setTextAlign(Paint.Align.CENTER);
        paint.setTextSize(cell * 1.5f);
        paint.setColor("notification".equals(state) || "error".equals(state) ? YELLOW
                : "happy".equals(state) ? GREEN : off ? DIM : TXT);
        c.drawText(caption, w / 2, y, paint);
        paint.setTypeface(Typeface.DEFAULT);
        if (!detail.isEmpty()) {
            paint.setTextSize(cell * 0.85f);
            paint.setColor(DIM);
            String d = detail.length() > 40 ? detail.substring(0, 39) + "…" : detail;
            c.drawText(d, w / 2, y + 1.4f * cell, paint);
        }
        // the bars
        float by = y + 3f * cell, left = cell * 1.5f, right = w - cell * 1.5f, labelW = cell * 4f, pctW = cell * 3.5f;
        for (int i = 0; i < bars; i++) {
            float top = by + i * 2.2f * cell, mid = top + 0.6f * cell;
            paint.setTextSize(cell * 0.95f);
            paint.setColor(DIM);
            paint.setTextAlign(Paint.Align.LEFT);
            c.drawText(names[i], left, mid + 0.35f * cell, paint);
            float bl = left + labelW, br = right - pctW;
            paint.setColor(TRACK);
            rect.set(bl, top, br, top + 1.2f * cell);
            c.drawRoundRect(rect, cell * 0.6f, cell * 0.6f, paint);
            paint.setColor(color(pcts[i]));
            rect.set(bl, top, bl + Math.max(1.2f * cell, (br - bl) * pcts[i] / 100f), top + 1.2f * cell);
            if (pcts[i] > 0) c.drawRoundRect(rect, cell * 0.6f, cell * 0.6f, paint);
            paint.setTextAlign(Paint.Align.RIGHT);
            paint.setTypeface(Typeface.DEFAULT_BOLD);
            paint.setColor(color(pcts[i]));
            c.drawText(pcts[i] + "%", right, mid + 0.35f * cell, paint);
            paint.setTypeface(Typeface.DEFAULT);
        }
    }
}
