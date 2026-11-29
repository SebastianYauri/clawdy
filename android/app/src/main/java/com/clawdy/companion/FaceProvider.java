package com.clawdy.companion;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.res.AssetFileDescriptor;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.provider.OpenableColumns;

/**
 * Hands the Clawdy Live watch face that ships inside the app (assets/Clawdy_Live.bin) to
 * Gadgetbridge's installer, read-only, without copying it anywhere.
 */
public class FaceProvider extends ContentProvider {
    static final String AUTHORITY = "com.clawdy.companion.face";
    static final String FACE = "Clawdy_Live.bin";
    static final String FACE_SAFE = "Clawdy_Live_Safe.bin";

    static Uri uri(String name) {
        return Uri.parse("content://" + AUTHORITY + "/" + name);
    }

    static boolean has(android.content.Context c, String name) {
        try (AssetFileDescriptor f = c.getAssets().openFd(name)) {
            return f.getLength() > 0;
        } catch (Exception e) {
            return false;
        }
    }

    private String name(Uri uri) {
        String n = uri.getLastPathSegment();
        return FACE.equals(n) || FACE_SAFE.equals(n) ? n : null;
    }

    @Override
    public boolean onCreate() {
        return true;
    }

    @Override
    public AssetFileDescriptor openAssetFile(Uri uri, String mode) throws java.io.FileNotFoundException {
        String n = name(uri);
        if (n == null || !"r".equals(mode)) throw new java.io.FileNotFoundException(String.valueOf(uri));
        try {
            return getContext().getAssets().openFd(n);
        } catch (java.io.IOException e) {
            throw new java.io.FileNotFoundException(e.getMessage());
        }
    }

    @Override
    public Cursor query(Uri uri, String[] projection, String selection, String[] args, String sort) {
        String n = name(uri);
        if (n == null) return null;
        long size = 0;
        try (AssetFileDescriptor f = getContext().getAssets().openFd(n)) {
            size = f.getLength();
        } catch (Exception ignored) {
        }
        MatrixCursor c = new MatrixCursor(new String[]{OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE});
        c.addRow(new Object[]{n, size});
        return c;
    }

    @Override
    public String getType(Uri uri) {
        return "application/octet-stream";
    }

    @Override
    public Uri insert(Uri uri, ContentValues values) {
        return null;
    }

    @Override
    public int delete(Uri uri, String selection, String[] args) {
        return 0;
    }

    @Override
    public int update(Uri uri, ContentValues values, String selection, String[] args) {
        return 0;
    }
}
