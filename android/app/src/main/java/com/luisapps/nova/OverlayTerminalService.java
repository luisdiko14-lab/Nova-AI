package com.luisapps.nova;

import android.app.Service;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.PixelFormat;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.IBinder;
import android.provider.Settings;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Button;
import android.widget.ScrollView;

public class OverlayTerminalService extends Service {
    private WindowManager wm;
    private View panel;
    private WindowManager.LayoutParams params;
    private TextView output;
    private float downX, downY;
    private int startX, startY;

    @Override public IBinder onBind(Intent intent) { return null; }

    @Override public void onCreate() {
        super.onCreate();
        if (!Settings.canDrawOverlays(this)) { stopSelf(); return; }
        wm=(WindowManager)getSystemService(WINDOW_SERVICE);
        buildPanel();
    }

    private GradientDrawable bg(int color, int stroke) {
        GradientDrawable d=new GradientDrawable(); d.setColor(color); d.setCornerRadius(22); d.setStroke(2,stroke); return d;
    }
    private TextView label(String s,int size,int color) {
        TextView t=new TextView(this); t.setText(s); t.setTextSize(size); t.setTextColor(color); return t;
    }

    private void buildPanel() {
        LinearLayout shell=new LinearLayout(this); shell.setOrientation(LinearLayout.VERTICAL); shell.setPadding(13,10,13,12);
        shell.setBackground(bg(Color.rgb(10,16,29),Color.rgb(38,184,222)));
        LinearLayout bar=new LinearLayout(this); bar.setGravity(Gravity.CENTER_VERTICAL);
        TextView title=label("✳ NOVA TERMINAL",13,Color.rgb(91,220,245)); title.setTypeface(Typeface.MONOSPACE,Typeface.BOLD);
        bar.addView(title,new LinearLayout.LayoutParams(0,-2,1));
        Button close=new Button(this); close.setText("×"); close.setTextColor(Color.WHITE); close.setAllCaps(false); close.setBackgroundColor(Color.TRANSPARENT);
        close.setOnClickListener(v -> stopSelf()); bar.addView(close);
        shell.addView(bar);
        TextView subtitle=label("LOCAL SESSION  ·  READY",9,Color.rgb(109,218,171)); shell.addView(subtitle);
        output=label("NOVA interactive shell\nType 'help' for commands.\n> ",12,Color.rgb(188,214,232)); output.setTypeface(Typeface.MONOSPACE);
        ScrollView scroll=new ScrollView(this); scroll.setFillViewport(true); scroll.addView(output);
        LinearLayout.LayoutParams op=new LinearLayout.LayoutParams(-1,0,1); op.topMargin=10; op.bottomMargin=8; shell.addView(scroll,op);
        LinearLayout inputRow=new LinearLayout(this); inputRow.setGravity(Gravity.CENTER_VERTICAL);
        EditText input=new EditText(this); input.setSingleLine(true); input.setTextColor(Color.WHITE); input.setHintTextColor(Color.GRAY); input.setHint("Enter command…"); input.setTextSize(13); input.setTypeface(Typeface.MONOSPACE);
        inputRow.addView(input,new LinearLayout.LayoutParams(0,48,1));
        Button run=new Button(this); run.setText("RUN"); run.setAllCaps(false); run.setTextColor(Color.WHITE); run.setBackground(bg(Color.rgb(21,91,126),Color.rgb(42,195,225)));
        inputRow.addView(run); shell.addView(inputRow);
        run.setOnClickListener(v -> {
            String cmd=input.getText().toString().trim(); if(cmd.isEmpty())return;
            String result=execute(cmd);
            if (!cmd.equalsIgnoreCase("clear")) output.append(cmd+"\n"+result+"\n> ");
            input.setText(""); scroll.post(() -> scroll.fullScroll(View.FOCUS_DOWN));
        });
        input.setOnEditorActionListener((v,id,event) -> { run.performClick(); return true; });
        panel=shell;
        params=new WindowManager.LayoutParams((int)(getResources().getDisplayMetrics().widthPixels*0.88), (int)(getResources().getDisplayMetrics().heightPixels*0.48), android.os.Build.VERSION.SDK_INT>=26 ? WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY : WindowManager.LayoutParams.TYPE_PHONE, WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN, PixelFormat.TRANSLUCENT);
        params.gravity=Gravity.TOP|Gravity.CENTER_HORIZONTAL; params.y=90;
        title.setOnTouchListener((v,e)->{
            if(e.getAction()==MotionEvent.ACTION_DOWN){downX=e.getRawX();downY=e.getRawY();startX=params.x;startY=params.y;return true;}
            if(e.getAction()==MotionEvent.ACTION_MOVE){params.x=startX+(int)(e.getRawX()-downX);params.y=startY+(int)(e.getRawY()-downY);wm.updateViewLayout(panel,params);return true;}
            return true;
        });
        try { wm.addView(panel,params); } catch(Exception e){ stopSelf(); }
    }

    private String execute(String cmd) {
        String c=cmd.toLowerCase().trim();
        if(c.equals("help")) return "help     Show commands\nstatus   Show device/network status\nmodels   List imported model packages\nclear    Clear terminal output\nversion  Show NOVA build version\nexit     Close terminal";
        if(c.equals("status")) return "NOVA Android native shell: online\nModel manager: ready\nLocal GGUF inference engine: not yet packaged";
        if(c.equals("models")) return "Open NOVA dashboard → Import model ZIP to inspect model packages.";
        if(c.equals("version")) return "NOVA Android 1.1 · native UI";
        if(c.equals("clear")) { output.setText(""); return ""; }
        if(c.equals("exit")) { stopSelf(); return "Closing."; }
        return "Unknown command. Type 'help'.\nThe terminal is a NOVA command console, not an unrestricted Android/Linux shell.";
    }

    @Override public void onDestroy() {
        if(wm!=null && panel!=null) try { wm.removeView(panel); } catch(Exception ignored) {}
        super.onDestroy();
    }
}