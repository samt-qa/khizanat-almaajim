plugins {
    kotlin("jvm") version "2.5.0"
    application
}

repositories { mavenCentral() }

dependencies { implementation("org.xerial:sqlite-jdbc:3.55.0.0") }

application { mainClass = "khizana.CheckKt" }
