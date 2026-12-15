// Fábrica Dark 3.4 (item 12) — o app de Android (a mesma Fábrica do PC, rodando no celular)
pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
}
rootProject.name = "FabricaDark"
include(":app")
