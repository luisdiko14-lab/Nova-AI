plugins {
    id("com.android.application")
}

val novaServerUrl = (project.findProperty("novaServerUrl") as String?) ?: ""

android {
    namespace = "com.luisapps.nova"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.luisapps.nova"
        minSdk = 23
        targetSdk = 35
        versionCode = 1
        versionName = "1.0.0"
        buildConfigField("String", "DEFAULT_SERVER_URL", "\"$novaServerUrl\"")
    }

    buildFeatures { buildConfig = true }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}
