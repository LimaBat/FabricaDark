// Fábrica Dark 3.4 (item 12): o app é uma janela (WebView) com a mesma tela do PC; o motor é o mesmo código Python
// (via Chaquopy) e o FFmpeg vai junto (compilado por android/ffmpeg/compilar.sh).
plugins {
    id("com.android.application")
    id("com.chaquo.python")
}

android {
    namespace = "com.limabat.fabricadark"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.limabat.fabricadark"
        minSdk = 24
        targetSdk = 34
        versionCode = (System.getenv("VERSAO_CODIGO") ?: "30402").toInt()
        versionName = System.getenv("VERSAO_NOME") ?: "3.4.2"
    }

    // celular = arm64 (o que vai no Release); x86_64 = o emulador do teste automático no GitHub
    flavorDimensions += "abi"
    productFlavors {
        create("celular") {
            dimension = "abi"
            ndk { abiFilters += listOf("arm64-v8a") }
        }
        create("emulador") {
            dimension = "abi"
            ndk { abiFilters += listOf("x86_64") }
        }
    }

    signingConfigs {
        create("fabrica") {
            // a mesma chave em toda versão: assim o celular instala por cima e nada se perde. A chave fica cifrada no
            // repositório (android/assinatura/fabrica.jks.cifrado) e a senha é o segredo ASSINATURA_SENHA do GitHub
            storeFile = file(System.getenv("ASSINATURA_ARQUIVO") ?: "../assinatura/fabrica.jks")
            storePassword = System.getenv("ASSINATURA_SENHA") ?: ""
            keyAlias = "fabrica"
            keyPassword = System.getenv("ASSINATURA_SENHA") ?: ""
        }
    }

    buildTypes {
        getByName("release") {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName("fabrica")
        }
        getByName("debug") {
            signingConfig = signingConfigs.getByName("fabrica")
        }
    }

    packaging {
        jniLibs {
            useLegacyPackaging = true      // o FFmpeg (libffmpeg.so) precisa ficar como arquivo para poder rodar
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

chaquopy {
    defaultConfig {
        version = "3.13"
        pip {
            install("pillow==11.0.0")
            install("numpy==1.26.2")
            install("aiohttp==3.10.10")
            install("edge-tts")
            install("certifi")
        }
    }
}
