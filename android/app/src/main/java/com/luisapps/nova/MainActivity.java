package com.luisapps.nova;

import android.app.Activity;
import android.os.Bundle;
import android.graphics.Color;
import android.view.View;
import android.view.inputmethod.InputMethodManager;
import android.content.Context;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.widget.Toast;
import android.content.SharedPreferences;
import android.view.Gravity;
import android.view.WindowManager;
import android.net.Uri;

public class MainActivity extends Activity {
    private WebView webView;
    private LinearLayout root;
    private EditText urlInput;
    private ProgressBar progress;
    private TextView status;
    private SharedPreferences prefs;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(Color.rgb(9, 14, 25));
        getWindow().setNavigationBarColor(Color.rgb(9, 14, 25));
        getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        prefs = getSharedPreferences("nova", MODE_PRIVATE);
        String saved = prefs.getString("server_url", BuildConfig.DEFAULT_SERVER_URL);
        if (saved == null || saved.trim().isEmpty()) showConnectScreen();
        else openServer(saved);
    }

    private void showConnectScreen() {
        root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setGravity(Gravity.CENTER);
        root.setPadding(28, 36, 28, 36);
        root.setBackgroundColor(Color.rgb(9, 14, 25));

        TextView title = new TextView(this);
        title.setText("✳  NOVA AI");
        title.setTextColor(Color.WHITE);
        title.setTextSize(30);
        title.setGravity(Gravity.CENTER);
        root.addView(title, new LinearLayout.LayoutParams(-1, -2));

        TextView hint = new TextView(this);
        hint.setText("Connect to your NOVA server");
        hint.setTextColor(Color.rgb(160, 177, 204));
        hint.setTextSize(15);
        hint.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams hp = new LinearLayout.LayoutParams(-1, -2);
        hp.topMargin = 14;
        root.addView(hint, hp);

        urlInput = new EditText(this);
        urlInput.setSingleLine(true);
        urlInput.setTextColor(Color.WHITE);
        urlInput.setHintTextColor(Color.GRAY);
        urlInput.setHint("https://your-nova-server.example");
        urlInput.setText(prefs.getString("server_url", BuildConfig.DEFAULT_SERVER_URL));
        urlInput.setInputType( android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_VARIATION_URI);
        LinearLayout.LayoutParams up = new LinearLayout.LayoutParams(-1, -2);
        up.topMargin = 26;
        root.addView(urlInput, up);

        Button connect = new Button(this);
        connect.setText("Connect to NOVA");
        LinearLayout.LayoutParams bp = new LinearLayout.LayoutParams(-1, -2);
        bp.topMargin = 12;
        root.addView(connect, bp);
        status = new TextView(this);
        status.setTextColor(Color.rgb(160, 177, 204));
        status.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams sp = new LinearLayout.LayoutParams(-1, -2);
        sp.topMargin = 16;
        root.addView(status, sp);
        connect.setOnClickListener(v -> {
            String url = urlInput.getText().toString().trim();
            if (!url.startsWith("https://") && !url.startsWith("http://")) {
                status.setText("Enter a complete https:// server URL.");
                return;
            }
            prefs.edit().putString("server_url", url).apply();
            ((InputMethodManager)getSystemService(Context.INPUT_METHOD_SERVICE)).hideSoftInputFromWindow(urlInput.getWindowToken(), 0);
            openServer(url);
        });
        setContentView(root);
    }

    private void openServer(String url) {
        Uri uri = Uri.parse(url);
        if (!"https".equals(uri.getScheme()) && !"http".equals(uri.getScheme())) {
            prefs.edit().remove("server_url").apply();
            showConnectScreen();
            return;
        }
        webView = new WebView(this);
        webView.setBackgroundColor(Color.rgb(9, 14, 25));
        webView.getSettings().setJavaScriptEnabled(true);
        webView.getSettings().setDomStorageEnabled(true);
        webView.getSettings().setDatabaseEnabled(true);
        webView.getSettings().setLoadsImagesAutomatically(true);
        webView.setWebChromeClient(new WebChromeClient() {
            @Override public void onProgressChanged(WebView view, int value) {
                if (progress != null) progress.setProgress(value);
            }
        });
        webView.setWebViewClient(new WebViewClient() {
            @Override public void onPageFinished(WebView view, String loadedUrl) {
                getActionBar();
            }
            @Override public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                if (request.isForMainFrame()) Toast.makeText(MainActivity.this, "NOVA connection failed. Check your server URL and connection.", Toast.LENGTH_LONG).show();
            }
        });
        setContentView(webView);
        webView.loadUrl(url);
    }

    @Override public void onBackPressed() {
        if (webView != null && webView.canGoBack()) webView.goBack();
        else if (webView != null) {
            webView.destroy();
            webView = null;
            showConnectScreen();
        } else super.onBackPressed();
    }

    @Override protected void onDestroy() {
        if (webView != null) webView.destroy();
        super.onDestroy();
    }
}
