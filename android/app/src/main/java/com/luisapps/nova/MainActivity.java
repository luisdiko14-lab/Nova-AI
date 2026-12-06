package com.luisapps.nova;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.NotificationChannel;\nimport android.app.Notification;\nimport android.app.PendingIntent;
import android.app.NotificationManager;
import android.content.Context;
import android.content.Intent;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.Settings;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.view.Gravity;
import android.view.View;
import android.view.WindowManager;
import android.widget.*;
import java.io.*;
import java.util.Locale;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

public class MainActivity extends Activity {
    private static final int PICK_MODEL = 41;
    private LinearLayout root, content;
    private TextView statusText, modelText, logText;
    private String lastImport = "No model package imported yet.";
    private final String[] logs = new String[]{"NOVA native runtime initialized.", "Model manager ready.", "Waiting for a model package."};

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(Color.rgb(7, 11, 22));
        getWindow().setNavigationBarColor(Color.rgb(7, 11, 22));
        createChannels();
        showDashboard();
        requestNotificationPermission();
    }

    private GradientDrawable panel(int color, int stroke) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(color); d.setCornerRadius(26);
        d.setStroke(1, stroke);
        return d;
    }

    private TextView text(String value, int size, int color, boolean bold) {
        TextView t = new TextView(this);
        t.setText(value); t.setTextSize(size); t.setTextColor(color);
        if (bold) t.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        return t;
    }

    private Button button(String label, Runnable action) {
        Button b = new Button(this);
        b.setText(label); b.setAllCaps(false); b.setTextColor(Color.WHITE);
        b.setBackground(panel(Color.rgb(32, 54, 83), Color.rgb(50, 178, 226)));
        b.setOnClickListener(v -> action.run());
        return b;
    }

    private void addGap(LinearLayout box, int height) {
        View v = new View(this); box.addView(v, new LinearLayout.LayoutParams(1, height));
    }

    private void loadBundledModelPackage() {\n        try (InputStream in=getAssets().open("models/model-package.zip")) {\n            File dir=new File(getFilesDir(), "models");\n            if(!dir.exists() && !dir.mkdirs()) throw new IOException("Cannot create model directory");\n            File outFile=new File(dir,"bundled-model.zip");\n            try(OutputStream out=new FileOutputStream(outFile)){ byte[] b=new byte[1024*1024]; int n; while((n=in.read(b))!=-1) out.write(b,0,n); }\n            lastImport="Bundled model ZIP copied to app storage: "+outFile.getAbsolutePath();\n            if(modelText!=null) modelText.setText(lastImport);\n            addLog("Bundled model package detected.");\n            postNotice("nova_done","Model package ready","Bundled model ZIP copied into NOVA storage.",203);\n        } catch (java.io.FileNotFoundException ignored) { /* No optional model bundle was supplied to this APK build. */ }\n        catch(Exception e){ addLog("ERROR loading bundled model: "+e); postNotice("nova_errors","Bundled model failed",e.getMessage(),204); }\n    }\n\n    private void showDashboard() {
        root = new LinearLayout(this); root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(22, 26, 22, 20); root.setBackgroundColor(Color.rgb(7, 11, 22));
        ScrollView scroll = new ScrollView(this);
        LinearLayout page = new LinearLayout(this); page.setOrientation(LinearLayout.VERTICAL);
        TextView brand = text("✳  NOVA", 30, Color.WHITE, true);
        page.addView(brand);
        page.addView(text("ON-DEVICE AI CONTROL CENTER", 11, Color.rgb(71, 199, 235), true));
        addGap(page, 22);
        LinearLayout hero = new LinearLayout(this); hero.setOrientation(LinearLayout.VERTICAL); hero.setPadding(18,18,18,18);
        hero.setBackground(panel(Color.rgb(17, 27, 46), Color.rgb(39, 105, 145)));
        hero.addView(text("Your AI. Your device.", 22, Color.WHITE, true));
        addGap(hero, 7);
        hero.addView(text("Native Android workspace · Local model library · Floating terminal", 13, Color.rgb(170,190,216), false));
        addGap(hero, 16);
        statusText = text("●  APP READY  ·  " + networkStatus(), 12, Color.rgb(94, 225, 177), true);
        hero.addView(statusText);
        page.addView(hero);
        addGap(page, 18);

        page.addView(text("QUICK ACTIONS", 12, Color.rgb(106, 201, 235), true));
        addGap(page, 8);
        page.addView(button("Open floating NOVA Terminal", this::openTerminal));
        addGap(page, 9);
        page.addView(button("Import model ZIP", this::pickModel));
        addGap(page, 9);
        page.addView(button("Notification & permission setup", this::showPermissions));
        addGap(page, 20);

        page.addView(text("MODEL LIBRARY", 12, Color.rgb(106, 201, 235), true));
        addGap(page, 8);
        LinearLayout modelCard = new LinearLayout(this); modelCard.setPadding(16,16,16,16); modelCard.setOrientation(LinearLayout.VERTICAL);
        modelCard.setBackground(panel(Color.rgb(17, 27, 46), Color.rgb(43, 66, 96)));
        modelText = text(lastImport, 14, Color.WHITE, false); modelCard.addView(modelText);
        addGap(modelCard, 7);
        modelCard.addView(text("Recognized formats: GGUF, SafeTensors, PyTorch, ONNX. GGUF local inference engine will be enabled when its native runtime is packaged.", 12, Color.rgb(160,178,204), false));
        page.addView(modelCard);
        addGap(page, 20);

        page.addView(text("LIVE ACTIVITY", 12, Color.rgb(106, 201, 235), true));
        addGap(page, 8);
        logText = text(String.join("\n", logs), 12, Color.rgb(163, 190, 212), false);
        logText.setPadding(15,15,15,15); logText.setBackground(panel(Color.rgb(12,18,31), Color.rgb(40,57,78)));
        page.addView(logText);
        addGap(page, 16);
        page.addView(button("Refresh device status", () -> {
            statusText.setText("●  APP READY  ·  " + networkStatus());
            addLog("Device status refreshed.");
        }));
        scroll.addView(page); root.addView(scroll, new LinearLayout.LayoutParams(-1,0,1));
        setContentView(root);
    }

    private String networkStatus() {
        try {
            ConnectivityManager cm = (ConnectivityManager)getSystemService(CONNECTIVITY_SERVICE);
            Network n = cm.getActiveNetwork();
            NetworkCapabilities c = cm.getNetworkCapabilities(n);
            if (c == null) return "OFFLINE";
            if (c.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)) return "Wi-Fi connected";
            if (c.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR)) return "Mobile data connected";
            return "Network connected";
        } catch (Exception e) { return "Network status unavailable"; }
    }

    private void addLog(String line) {
        String[] next = new String[Math.min(logs.length + 1, 12)];
        int start = Math.max(0, logs.length - (next.length - 1));
        int count = 0;
        for (int i=start; i<logs.length; i++) next[count++] = logs[i];
        next[count] = line;
        System.arraycopy(next,0,logs,0,Math.min(logs.length,next.length)); // preserve backing array
        if (logText != null) logText.setText(String.join("\n", next));
        android.util.Log.i("NOVA", line);
    }

    private void postNotice(String channel, String title, String message, int id) {\n        NotificationManager nm=(NotificationManager)getSystemService(NOTIFICATION_SERVICE);\n        Intent launch=new Intent(this, MainActivity.class);\n        PendingIntent pi=PendingIntent.getActivity(this, id, launch, PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT>=23 ? PendingIntent.FLAG_IMMUTABLE : 0));\n        Notification.Builder b=Build.VERSION.SDK_INT>=26 ? new Notification.Builder(this, channel) : new Notification.Builder(this);\n        b.setSmallIcon(android.R.drawable.ic_dialog_info).setContentTitle(title).setContentText(message==null ? "NOVA event" : message).setStyle(new Notification.BigTextStyle().bigText(message)).setContentIntent(pi).setAutoCancel(true);\n        nm.notify(id,b.build());\n    }\n\n    private void createChannels() {
        if (Build.VERSION.SDK_INT >= 26) {
            NotificationManager nm = getSystemService(NotificationManager.class);
            nm.createNotificationChannel(new NotificationChannel("nova_errors","Errors",NotificationManager.IMPORTANCE_HIGH));
            nm.createNotificationChannel(new NotificationChannel("nova_debug","Debugging",NotificationManager.IMPORTANCE_LOW));
            nm.createNotificationChannel(new NotificationChannel("nova_done","Message Done",NotificationManager.IMPORTANCE_DEFAULT));
        }
    }

    private void requestNotificationPermission() {
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS) != android.content.pm.PackageManager.PERMISSION_GRANTED)
            requestPermissions(new String[]{android.Manifest.permission.POST_NOTIFICATIONS}, 70);
    }

    private void openTerminal() {
        if (!Settings.canDrawOverlays(this)) {
            new AlertDialog.Builder(this).setTitle("Allow floating terminal")
                .setMessage("NOVA needs the Display over other apps permission to show its movable terminal.")
                .setNegativeButton("Cancel", null)
                .setPositiveButton("Open settings", (d,w) -> startActivity(new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:" + getPackageName())))).show();
            return;
        }
        startService(new Intent(this, OverlayTerminalService.class));
        addLog("Floating terminal opened.");
    }

    private void showPermissions() {
        String info = "Notifications: separate Errors, Debugging and Message Done channels.\n\n"
            + "Display over other apps: floating terminal.\n\n"
            + "Network state: connection type/status only; NOVA does not inspect other apps' traffic.\n\n"
            + "Install unknown apps: only needed if you later choose to install a trusted APK model runtime; Android still asks for confirmation.\n\n"
            + "Model ZIPs are imported through Android's file picker. No broad storage permission is required.";
        new AlertDialog.Builder(this).setTitle("NOVA permissions").setMessage(info)
            .setPositiveButton("Overlay settings", (d,w) -> startActivity(new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:" + getPackageName()))))
            .setNeutralButton("App install settings", (d,w) -> {
                if (Build.VERSION.SDK_INT >= 26) startActivity(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + getPackageName())));
            }).setNegativeButton("Close", null).show();
    }

    private void pickModel() {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        i.setType("application/zip"); i.addCategory(Intent.CATEGORY_OPENABLE);
        startActivityForResult(i, PICK_MODEL);
    }

    @Override protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode,resultCode,data);
        if (requestCode == PICK_MODEL && resultCode == RESULT_OK && data != null) {
            Uri uri = data.getData();
            try {
                getContentResolver().takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION);
                inspectZip(uri);
            } catch (Exception e) { Toast.makeText(this, "Could not read model ZIP: " + e.getMessage(), Toast.LENGTH_LONG).show(); addLog("ERROR importing model ZIP: " + e); postNotice("nova_errors", "Model import failed", e.getMessage(), 201); }
        }
    }

    private void inspectZip(Uri uri) throws Exception {
        boolean gguf=false, safe=false, torch=false, onnx=false;
        int entries=0;
        File modelDir = new File(getFilesDir(), "models");\n        if (!modelDir.exists() && !modelDir.mkdirs()) throw new IOException("Cannot create model directory");\n        File savedZip = new File(modelDir, "imported-model.zip");\n        try (InputStream source=getContentResolver().openInputStream(uri); OutputStream dest=new FileOutputStream(savedZip)) {\n            byte[] buffer=new byte[1024*1024]; int n; long total=0;\n            while ((n=source.read(buffer))!=-1) { total+=n; if(total>1500L*1024*1024) throw new IOException("ZIP exceeds 1.5 GB import limit"); dest.write(buffer,0,n); }\n        }\n        try (InputStream raw=new FileInputStream(savedZip); ZipInputStream zip=new ZipInputStream(new BufferedInputStream(raw))) {
            ZipEntry entry;
            while ((entry=zip.getNextEntry()) != null) {
                if (entry.isDirectory()) continue;
                entries++;
                String n=entry.getName().toLowerCase(Locale.ROOT);
                if (n.endsWith(".gguf")) gguf=true;
                if (n.endsWith(".safetensors")) safe=true;
                if (n.endsWith(".pt") || n.endsWith(".pth") || n.endsWith(".bin")) torch=true;
                if (n.endsWith(".onnx")) onnx=true;
            }
        }
        StringBuilder types=new StringBuilder();
        if (gguf) types.append("GGUF ");
        if (safe) types.append("SafeTensors ");
        if (torch) types.append("PyTorch ");
        if (onnx) types.append("ONNX ");
        if (types.length()==0) types.append("Unknown");
        lastImport="Saved locally · "+savedZip.getAbsolutePath()+" · "+entries+" files · "+types.toString().trim();
        modelText.setText(lastImport);
        addLog("Model ZIP inspected: "+types.toString().trim());\n        postNotice("nova_debug", "Model package inspected", lastImport, 202);
        String message=gguf ? "GGUF detected. Package recognized; local inference requires the NOVA native inference engine." :
            "Detected: "+types+". This format is identified, but not yet enabled for local inference.";
        new AlertDialog.Builder(this).setTitle("Model package inspected").setMessage(message).setPositiveButton("OK",null).show();
    }
}
