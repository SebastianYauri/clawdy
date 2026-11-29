package com.clawdy.companion;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/** Listen again after the phone restarts or the app is updated. */
public class BootReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context context, Intent intent) {
        String a = intent.getAction();
        if (Intent.ACTION_BOOT_COMPLETED.equals(a) || Intent.ACTION_MY_PACKAGE_REPLACED.equals(a)) {
            try {
                ListenService.start(context);
            } catch (Exception ignored) {
            }
        }
    }
}
