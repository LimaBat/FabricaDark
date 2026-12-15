package com.limabat.fabricadark;

import android.Manifest;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.media.MediaScannerConnection;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.provider.MediaStore;

import java.io.File;
import java.io.FileInputStream;
import java.io.InputStream;
import java.io.OutputStream;

/**
 * Fábrica Dark 3.4 (item 12) — o que o motor Python pede ao Android: abrir um site no navegador (o login da conta
 * do Google, por exemplo), pôr o vídeo pronto na galeria, mostrar o andamento na notificação e não deixar o
 * processador dormir no meio de um vídeo. O Python chama estes métodos pelo Chaquopy (fabrica_android.py).
 */
public final class Ponte {
    public static volatile Context contexto;

    private Ponte() {
    }

    /** A pasta dos dados: FabricaDark no armazenamento do celular (com permissão) ou a pasta do próprio app. */
    public static File pastaDados() {
        if (pastaPublicaLiberada()) {
            File f = new File(Environment.getExternalStorageDirectory(), "FabricaDark");
            if (f.isDirectory() || f.mkdirs()) {
                return f;
            }
        }
        File f = contexto.getExternalFilesDir(null);
        if (f == null) {
            f = contexto.getFilesDir();
        }
        return f;
    }

    public static boolean pastaPublicaLiberada() {
        if (Build.VERSION.SDK_INT >= 30) {
            return Environment.isExternalStorageManager();
        }
        return Build.VERSION.SDK_INT < 23 || contexto.checkSelfPermission(Manifest.permission.WRITE_EXTERNAL_STORAGE)
                == PackageManager.PERMISSION_GRANTED;
    }

    public static void abrirUrl(String url) {
        Intent i = new Intent(Intent.ACTION_VIEW, Uri.parse(url));
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        contexto.startActivity(i);
    }

    /** Põe o vídeo pronto na galeria (Filmes/FabricaDark). Devolve onde ele ficou. */
    public static String salvarNaGaleria(String caminho, String nome) throws Exception {
        File f = new File(caminho);
        String publico = Environment.getExternalStorageDirectory().getAbsolutePath();
        if (pastaPublicaLiberada() && f.getAbsolutePath().startsWith(publico)) {
            // já está na pasta FabricaDark: só avisa a galeria que ele existe
            MediaScannerConnection.scanFile(contexto, new String[]{f.getAbsolutePath()}, new String[]{"video/mp4"}, null);
            return f.getAbsolutePath();
        }
        if (Build.VERSION.SDK_INT < 29) {
            File destino = new File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_MOVIES),
                    "FabricaDark/" + nome);
            destino.getParentFile().mkdirs();
            try (OutputStream saida = new java.io.FileOutputStream(destino)) {
                copiar(new FileInputStream(f), saida);
            }
            MediaScannerConnection.scanFile(contexto, new String[]{destino.getAbsolutePath()}, null, null);
            return destino.getAbsolutePath();
        }
        ContentResolver cr = contexto.getContentResolver();
        ContentValues v = new ContentValues();
        v.put(MediaStore.Video.Media.DISPLAY_NAME, nome);
        v.put(MediaStore.Video.Media.MIME_TYPE, "video/mp4");
        v.put(MediaStore.Video.Media.RELATIVE_PATH, Environment.DIRECTORY_MOVIES + "/FabricaDark");
        Uri u = cr.insert(MediaStore.Video.Media.EXTERNAL_CONTENT_URI, v);
        if (u == null) {
            throw new Exception("a galeria recusou o vídeo");
        }
        try (OutputStream saida = cr.openOutputStream(u)) {
            copiar(new FileInputStream(f), saida);
        }
        return u.toString();
    }

    private static void copiar(InputStream entrada, OutputStream saida) throws Exception {
        try (InputStream e = entrada) {
            byte[] b = new byte[1 << 16];
            int n;
            while ((n = e.read(b)) > 0) {
                saida.write(b, 0, n);
            }
        }
        saida.flush();
    }

    public static void notificar(String titulo, String texto, int pct) {
        FabricaService s = FabricaService.atual;
        if (s != null) {
            s.atualizar(titulo, texto, pct);
        }
    }

    /** 3.4.1: a notificação "versão nova": tocar nela abre o download do FabricaDark.apk novo. */
    public static void avisarAtualizacao(String titulo, String texto, String url) {
        android.app.NotificationManager nm =
                (android.app.NotificationManager) contexto.getSystemService(Context.NOTIFICATION_SERVICE);
        if (Build.VERSION.SDK_INT >= 26) {
            nm.createNotificationChannel(new android.app.NotificationChannel("atualizacoes", "Versões novas",
                    android.app.NotificationManager.IMPORTANCE_DEFAULT));
        }
        Intent abrir = new Intent(Intent.ACTION_VIEW, Uri.parse(url));
        abrir.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        int flags = android.app.PendingIntent.FLAG_UPDATE_CURRENT
                | (Build.VERSION.SDK_INT >= 23 ? android.app.PendingIntent.FLAG_IMMUTABLE : 0);
        android.app.PendingIntent pi = android.app.PendingIntent.getActivity(contexto, 2, abrir, flags);
        android.app.Notification.Builder b = Build.VERSION.SDK_INT >= 26
                ? new android.app.Notification.Builder(contexto, "atualizacoes")
                : new android.app.Notification.Builder(contexto);
        b.setSmallIcon(R.drawable.notificacao).setContentTitle(titulo).setContentText(texto)
                .setContentIntent(pi).setAutoCancel(true);
        nm.notify(2, b.build());
    }

    public static void ocupado(boolean sim) {
        FabricaService s = FabricaService.atual;
        if (s != null) {
            s.ocupado(sim);
        }
    }
}
