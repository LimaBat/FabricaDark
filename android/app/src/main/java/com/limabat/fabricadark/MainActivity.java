package com.limabat.fabricadark;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.view.Gravity;
import android.view.View;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.TextView;

/**
 * Fábrica Dark 3.4 (item 12) — a janela do app. Mostra a mesma tela do PC (a página que o motor Python serve em
 * 127.0.0.1, dentro do próprio celular). O motor roda no FabricaService, que continua gerando vídeos com a tela
 * apagada ou com o app em segundo plano.
 */
public class MainActivity extends Activity {
    private static final int ESCOLHER_ARQUIVO = 7;
    private static final int PERMISSAO_NOTIFICACAO = 8;
    private static final int PERMISSAO_PASTA = 9;
    private static final int ACESSO_ARQUIVOS = 10;

    private WebView web;
    private TextView aviso;
    private ValueCallback<Uri[]> escolha;
    private final Handler mao = new Handler(Looper.getMainLooper());
    private boolean ligado = false;

    @Override
    protected void onCreate(Bundle salvo) {
        super.onCreate(salvo);
        Ponte.contexto = getApplicationContext();
        FrameLayout raiz = new FrameLayout(this);
        raiz.setBackgroundColor(Color.parseColor("#08080F"));

        web = new WebView(this);
        web.setBackgroundColor(Color.parseColor("#08080F"));
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setTextZoom(100);
        s.setAllowFileAccess(false);
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest pedido) {
                Uri u = pedido.getUrl();
                String host = u.getHost() == null ? "" : u.getHost();
                if (host.equals("127.0.0.1") || host.equals("localhost")) {
                    return false;
                }
                Ponte.abrirUrl(u.toString());          // sites de fora: no navegador do celular
                return true;
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> cb, FileChooserParams p) {
                if (escolha != null) {
                    escolha.onReceiveValue(null);
                }
                escolha = cb;
                try {
                    startActivityForResult(p.createIntent(), ESCOLHER_ARQUIVO);
                } catch (Exception e) {
                    escolha = null;
                    return false;
                }
                return true;
            }
        });
        web.setDownloadListener((url, agente, disposicao, tipo, tamanho) -> Ponte.abrirUrl(url));

        aviso = new TextView(this);
        aviso.setText("Abrindo a Fábrica Dark…");
        aviso.setTextColor(Color.parseColor("#C8C8D8"));
        aviso.setTextSize(17);
        aviso.setGravity(Gravity.CENTER);
        aviso.setPadding(48, 48, 48, 48);

        raiz.addView(web, new FrameLayout.LayoutParams(-1, -1));
        raiz.addView(aviso, new FrameLayout.LayoutParams(-1, -1));
        setContentView(raiz);
        pedirPermissoes();
    }

    private SharedPreferences prefs() {
        return getSharedPreferences("fabrica", MODE_PRIVATE);
    }

    private void pedirPermissoes() {
        if (Build.VERSION.SDK_INT >= 33
                && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
                && !prefs().getBoolean("pediu_notificacao", false)) {
            prefs().edit().putBoolean("pediu_notificacao", true).apply();
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, PERMISSAO_NOTIFICACAO);
            return;
        }
        if (Build.VERSION.SDK_INT >= 30 && !Environment.isExternalStorageManager()
                && !prefs().getBoolean("pediu_arquivos", false)) {
            prefs().edit().putBoolean("pediu_arquivos", true).apply();
            new AlertDialog.Builder(this)
                    .setTitle("Pasta FabricaDark")
                    .setMessage("A Fábrica guarda os roteiros e os vídeos na pasta FabricaDark do celular: você acha "
                            + "tudo pelo gerenciador de arquivos e nada se perde se desinstalar o app. Para isso o "
                            + "Android pede \"Acesso a todos os arquivos\".\n\nSem essa permissão, os arquivos ficam "
                            + "na pasta do próprio app e os vídeos prontos vão para a galeria.")
                    .setPositiveButton("Permitir", (d, w) -> abrirPermissaoDeArquivos())
                    .setNegativeButton("Agora não", (d, w) -> ligar())
                    .setCancelable(false)
                    .show();
            return;
        }
        if (Build.VERSION.SDK_INT >= 23 && Build.VERSION.SDK_INT < 30
                && checkSelfPermission(Manifest.permission.WRITE_EXTERNAL_STORAGE) != PackageManager.PERMISSION_GRANTED
                && !prefs().getBoolean("pediu_pasta", false)) {
            prefs().edit().putBoolean("pediu_pasta", true).apply();
            requestPermissions(new String[]{Manifest.permission.WRITE_EXTERNAL_STORAGE}, PERMISSAO_PASTA);
            return;
        }
        ligar();
    }

    private void abrirPermissaoDeArquivos() {
        try {
            startActivityForResult(new Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION,
                    Uri.parse("package:" + getPackageName())), ACESSO_ARQUIVOS);
        } catch (Exception e) {
            try {
                startActivityForResult(new Intent(Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION), ACESSO_ARQUIVOS);
            } catch (Exception e2) {
                ligar();
            }
        }
    }

    private void ligar() {
        if (ligado) {
            return;
        }
        ligado = true;
        Intent i = new Intent(this, FabricaService.class);
        i.putExtra("autoteste", getIntent() != null && getIntent().getBooleanExtra("autoteste", false));
        if (Build.VERSION.SDK_INT >= 26) {
            startForegroundService(i);
        } else {
            startService(i);
        }
        esperarEndereco();
    }

    private void esperarEndereco() {
        String url = FabricaService.endereco;
        if (url != null) {
            aviso.setVisibility(View.GONE);
            if (web.getUrl() == null) {
                web.loadUrl(url);
            }
            return;
        }
        if (FabricaService.erro != null) {
            aviso.setText("Não consegui abrir a Fábrica:\n\n" + FabricaService.erro);
            aviso.setGravity(Gravity.START);
            aviso.setTextSize(12);
            return;
        }
        mao.postDelayed(this::esperarEndereco, 300);
    }

    @Override
    protected void onActivityResult(int pedido, int resultado, Intent dados) {
        super.onActivityResult(pedido, resultado, dados);
        if (pedido == ESCOLHER_ARQUIVO) {
            if (escolha != null) {
                escolha.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(resultado, dados));
                escolha = null;
            }
        } else if (pedido == ACESSO_ARQUIVOS) {
            pedirPermissoes();
        }
    }

    @Override
    public void onRequestPermissionsResult(int pedido, String[] permissoes, int[] resultados) {
        super.onRequestPermissionsResult(pedido, permissoes, resultados);
        pedirPermissoes();
    }

    @Override
    public void onBackPressed() {
        if (web != null && web.canGoBack()) {
            web.goBack();
        } else {
            moveTaskToBack(true);                    // a Fábrica continua ligada (e gerando) em segundo plano
        }
    }
}
