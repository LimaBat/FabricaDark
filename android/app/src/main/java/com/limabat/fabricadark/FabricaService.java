package com.limabat.fabricadark;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.IBinder;
import android.os.PowerManager;
import android.util.Log;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

/**
 * Fábrica Dark 3.4 (item 12) — o motor da Fábrica no celular. Liga o Python (o mesmo código do PC), que abre a
 * página da tela em 127.0.0.1 e faz a fila, a produção e a sincronização com a conta do Google. Fica em primeiro
 * plano (com a notificação) para o Android não fechar no meio de um vídeo.
 */
public class FabricaService extends Service {
    public static volatile String endereco = null;
    public static volatile String erro = null;
    static volatile FabricaService atual = null;

    private static final String CANAL = "fabrica";
    private static final int NOTIFICACAO = 1;
    private boolean iniciando = false;
    private volatile boolean autoteste = false;
    private PowerManager.WakeLock trava = null;

    @Override
    public void onCreate() {
        super.onCreate();
        atual = this;
        Ponte.contexto = getApplicationContext();
        if (Build.VERSION.SDK_INT >= 26) {
            NotificationChannel c = new NotificationChannel(CANAL, "Fábrica Dark", NotificationManager.IMPORTANCE_LOW);
            c.setDescription("Mostra quando a Fábrica está gerando vídeos");
            ((NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE)).createNotificationChannel(c);
        }
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int id) {
        if (intent != null && "fechar".equals(intent.getAction())) {
            ocupado(false);
            stopForeground(true);
            stopSelf();
            android.os.Process.killProcess(android.os.Process.myPid());
            return START_NOT_STICKY;
        }
        Notification n = notificacao("Fábrica Dark ligada", "Toque para abrir", -1);
        if (Build.VERSION.SDK_INT >= 34) {
            startForeground(NOTIFICACAO, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
        } else {
            startForeground(NOTIFICACAO, n);
        }
        if (intent != null && intent.getBooleanExtra("autoteste", false)) {
            autoteste = true;
        }
        if (endereco == null && !iniciando) {
            iniciando = true;
            new Thread(this::iniciarPython, "fabrica-python").start();
        }
        return START_STICKY;
    }

    private void iniciarPython() {
        try {
            if (!Python.isStarted()) {
                Python.start(new AndroidPlatform(this));
            }
            String libs = getApplicationInfo().nativeLibraryDir;
            PyObject r = Python.getInstance().getModule("fabrica_android").callAttr("iniciar",
                    Ponte.pastaDados().getAbsolutePath(), libs + "/libffmpeg.so", libs + "/libffprobe.so",
                    getCacheDir().getAbsolutePath());
            endereco = r.toString();
            if (autoteste) {          // só o teste automático no emulador (GitHub) liga isto
                Python.getInstance().getModule("fabrica_android").callAttr("autoteste");
            }
        } catch (Throwable t) {
            erro = Log.getStackTraceString(t);
            Log.e("FabricaDark", erro);
        }
    }

    Notification notificacao(String titulo, String texto, int pct) {
        Intent abrir = new Intent(this, MainActivity.class);
        abrir.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        int imutavel = Build.VERSION.SDK_INT >= 23 ? PendingIntent.FLAG_IMMUTABLE : 0;
        PendingIntent pAbrir = PendingIntent.getActivity(this, 0, abrir, imutavel | PendingIntent.FLAG_UPDATE_CURRENT);
        Intent fechar = new Intent(this, FabricaService.class).setAction("fechar");
        PendingIntent pFechar = PendingIntent.getService(this, 1, fechar, imutavel | PendingIntent.FLAG_UPDATE_CURRENT);
        Notification.Builder b = Build.VERSION.SDK_INT >= 26 ? new Notification.Builder(this, CANAL)
                : new Notification.Builder(this);
        b.setSmallIcon(R.drawable.notificacao)
                .setContentTitle(titulo)
                .setContentText(texto)
                .setContentIntent(pAbrir)
                .setOngoing(true)
                .setOnlyAlertOnce(true)
                .addAction(new Notification.Action.Builder(null, "Fechar a Fábrica", pFechar).build());
        if (pct >= 0) {
            b.setProgress(100, Math.min(100, pct), false);
        }
        return b.build();
    }

    void atualizar(String titulo, String texto, int pct) {
        NotificationManager nm = (NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
        nm.notify(NOTIFICACAO, notificacao(titulo, texto, pct));
    }

    /** Enquanto gera um vídeo, o processador não dorme (a tela pode apagar). */
    synchronized void ocupado(boolean sim) {
        if (sim) {
            if (trava == null) {
                PowerManager pm = (PowerManager) getSystemService(Context.POWER_SERVICE);
                trava = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "FabricaDark:producao");
                trava.setReferenceCounted(false);
            }
            if (!trava.isHeld()) {
                trava.acquire(6 * 60 * 60 * 1000L);
            }
        } else if (trava != null && trava.isHeld()) {
            trava.release();
        }
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }
}
