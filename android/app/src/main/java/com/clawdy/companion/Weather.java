package com.clawdy.companion;

import android.content.Context;
import android.content.Intent;

import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Clawdy's live state for watches that only take watch faces (Redmi Watch 5 Lite…), sent as
 * WEATHER through Gadgetbridge, which forwards it to the watch:
 * temperature = 5-hour usage %, today's max = weekly %, today's min = per-model weekly %,
 * condition = what Claude Code is doing. The "Clawdy Live" watch face turns those back into
 * bars and Clawdy's pose (watch/face/make_clawdy_face.py --live).
 *
 * Gadgetbridge takes weather from any app: https://gadgetbridge.org/internals/development/weather-support/
 */
final class Weather {
    static final String TAG = "clawdy-weather";
    private static final String ACTION = "nodomain.freeyourgadget.gadgetbridge.ACTION_GENERIC_WEATHER";
    private static final String[] GADGETBRIDGE = {
            "nodomain.freeyourgadget.gadgetbridge", "nodomain.freeyourgadget.gadgetbridge.nightly"};
    private static final int KELVIN = 273;      // Gadgetbridge sends K - 273 to Xiaomi watches

    static volatile String last = "";           // shown on the main screen

    private Weather() {
    }

    /**
     * OpenWeatherMap codes Gadgetbridge maps to distinct Xiaomi weather icons (index in brackets);
     * the watch face keys Clawdy's pose on that index.
     */
    static int conditionCode(String state) {
        switch (state == null ? "" : state) {
            case "thinking": return 801;      // [1]
            case "typing": return 804;        // [2]
            case "building": return 200;      // [4]
            case "notification": return 906;  // [5]
            case "error": return 611;         // [6]
            case "reading": return 300;       // [7]
            case "groove": return 501;        // [8]
            case "juggling": return 502;      // [10]
            case "happy": return 600;         // [14]
            case "offline": return 701;       // [18]
            case "sweeping": return 751;      // [20]
            default: return 800;              // [0] idle
        }
    }

    private static int pct(JSONObject d, String key) {
        return Math.max(0, Math.min(100, (int) Math.round(d.optDouble(key, 0))));
    }

    /** d: {"s": 5-hour %, "w": weekly %, "m": per-model %, "state": "thinking"…}. */
    static void send(Context c, JSONObject d) {
        try {
            int code = conditionCode(d.optString("state"));
            int s = pct(d, "s"), w = pct(d, "w"), m = pct(d, "m");
            JSONObject day = new JSONObject();
            day.put("conditionCode", code);
            day.put("maxTemp", KELVIN + w);
            day.put("minTemp", KELVIN + m);
            day.put("humidity", s);
            JSONArray forecasts = new JSONArray();
            forecasts.put(day);
            JSONObject spec = new JSONObject();
            spec.put("timestamp", System.currentTimeMillis() / 1000);
            spec.put("location", "Clawdy");
            spec.put("currentTemp", KELVIN + s);
            spec.put("todayMaxTemp", KELVIN + w);
            spec.put("todayMinTemp", KELVIN + m);
            spec.put("currentConditionCode", code);
            spec.put("currentCondition", d.optString("state", "idle"));
            spec.put("currentHumidity", s);
            spec.put("forecasts", forecasts);
            for (String pkg : GADGETBRIDGE) {
                Intent i = new Intent(ACTION);
                i.setPackage(pkg);
                i.putExtra("WeatherJson", spec.toString());
                c.sendBroadcast(i);
            }
            last = d.optString("state", "idle") + " · " + s + "% · " + w + "% · " + m + "%";
        } catch (Exception ignored) {
        }
    }
}
