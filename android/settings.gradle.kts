pluginManagement {
    repositories {
        gradlePluginPortal()
        google()
        mavenCentral()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
}
rootProject.name = "OneClickTranslate"
include(":app")
include(":pembungkus")   // pembungkus game HTML5 -> APK (dibawa aplikasi sebagai assets/pembungkus.apk)
