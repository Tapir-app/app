package de.tragfroh.app;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.provider.MediaStore;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient.FileChooserParams;
import android.webkit.WebView;
import androidx.activity.EdgeToEdge;
import androidx.activity.result.ActivityResult;
import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.contract.ActivityResultContracts;
import androidx.core.content.FileProvider;
import com.getcapacitor.BridgeActivity;
import com.getcapacitor.BridgeWebChromeClient;
import java.io.File;
import java.util.Arrays;

public class MainActivity extends BridgeActivity {

    // "Foto aufnehmen oder wählen": Android zeigt bei <input type="file" accept="image/*"> sonst nur die Galerie.
    // Hier kommt die Kamera mit ins Auswahlmenü (wie auf dem iPhone). Mehrfachauswahl bleibt beim normalen Weg.
    private ValueCallback<Uri[]> photoCallback;
    private Uri cameraUri;
    private File cameraFile;
    private final ActivityResultLauncher<Intent> photoLauncher = registerForActivityResult(
        new ActivityResultContracts.StartActivityForResult(),
        this::onPhotoResult
    );

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        EdgeToEdge.enable(this);
        bridge
            .getWebView()
            .setWebChromeClient(
                new BridgeWebChromeClient(bridge) {
                    @Override
                    public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
                        boolean single = params.getMode() == FileChooserParams.MODE_OPEN;
                        boolean image = Arrays.asList(params.getAcceptTypes()).contains("image/*");
                        if (single && image && !params.isCaptureEnabled() && showPhotoChooser(callback, params)) return true;
                        return super.onShowFileChooser(view, callback, params);
                    }
                }
            );
    }

    private boolean showPhotoChooser(ValueCallback<Uri[]> callback, FileChooserParams params) {
        try {
            File dir = new File(getCacheDir(), "kamera");
            dir.mkdirs();
            cameraFile = new File(dir, "foto-" + System.currentTimeMillis() + ".jpg");
            cameraUri = FileProvider.getUriForFile(this, getPackageName() + ".fileprovider", cameraFile);
            Intent camera = new Intent(MediaStore.ACTION_IMAGE_CAPTURE);
            camera.putExtra(MediaStore.EXTRA_OUTPUT, cameraUri);
            camera.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
            Intent gallery = new Intent(Intent.ACTION_GET_CONTENT);
            gallery.addCategory(Intent.CATEGORY_OPENABLE);
            gallery.setType("image/*");
            Intent chooser = Intent.createChooser(gallery, "Foto aufnehmen oder wählen");
            chooser.putExtra(Intent.EXTRA_INITIAL_INTENTS, new Intent[] { camera });
            if (photoCallback != null) photoCallback.onReceiveValue(null);
            photoCallback = callback;
            photoLauncher.launch(chooser);
            return true;
        } catch (Exception e) {
            photoCallback = null;
            return false;
        }
    }

    private void onPhotoResult(ActivityResult result) {
        ValueCallback<Uri[]> callback = photoCallback;
        photoCallback = null;
        if (callback == null) return;
        Uri[] uris = null;
        if (result.getResultCode() == Activity.RESULT_OK) {
            Intent data = result.getData();
            Uri picked = data != null ? data.getData() : null;
            if (picked != null) uris = new Uri[] { picked };
            else if (cameraFile != null && cameraFile.length() > 0) uris = new Uri[] { cameraUri };
        }
        callback.onReceiveValue(uris);
    }
}
