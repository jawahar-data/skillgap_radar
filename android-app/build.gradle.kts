plugins {
    alias(libs.plugins.android.application) apply false
    alias(libs.plugins.kotlin.android) apply false
    alias(libs.plugins.kotlin.compose) apply false
    alias(libs.plugins.ksp) apply false
    alias(libs.plugins.hilt) apply false
}

// Keep Gradle build intermediates outside OneDrive on Windows to prevent sync file locks.
allprojects {
    if (System.getProperty("os.name").lowercase().contains("win") &&
        projectDir.absolutePath.contains("OneDrive", ignoreCase = true)
    ) {
        layout.buildDirectory.set(file("C:/AndroidBuilds/SkillGapRadarAI/${project.name}"))
    }
}
