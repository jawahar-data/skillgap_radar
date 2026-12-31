package com.skillgapradar.ai.core.storage

import android.content.Context
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import javax.inject.Inject
import javax.inject.Singleton

private val Context.sessionDataStore by preferencesDataStore(name = "skillgap_session")

@Singleton
class SessionStore @Inject constructor(
    @ApplicationContext private val context: Context
) {
    private object Keys {
        val ACCESS_TOKEN = stringPreferencesKey("access_token")
        val REFRESH_TOKEN = stringPreferencesKey("refresh_token")
        val USER_EMAIL = stringPreferencesKey("user_email")
        val ONBOARDING_DONE = booleanPreferencesKey("onboarding_done")
        val DARK_MODE = booleanPreferencesKey("dark_mode")
    }

    val accessTokenFlow: Flow<String?> = context.sessionDataStore.data.map { it[Keys.ACCESS_TOKEN] }
    val onboardingDoneFlow: Flow<Boolean> = context.sessionDataStore.data.map { it[Keys.ONBOARDING_DONE] ?: false }
    val darkModeFlow: Flow<Boolean> = context.sessionDataStore.data.map { it[Keys.DARK_MODE] ?: true }

    suspend fun getAccessToken(): String? = context.sessionDataStore.data.first()[Keys.ACCESS_TOKEN]
    suspend fun getRefreshToken(): String? = context.sessionDataStore.data.first()[Keys.REFRESH_TOKEN]

    suspend fun saveTokens(access: String, refresh: String, email: String) {
        context.sessionDataStore.edit {
            it[Keys.ACCESS_TOKEN] = access
            it[Keys.REFRESH_TOKEN] = refresh
            it[Keys.USER_EMAIL] = email
        }
    }

    suspend fun setOnboardingDone() {
        context.sessionDataStore.edit { it[Keys.ONBOARDING_DONE] = true }
    }

    suspend fun setDarkMode(enabled: Boolean) {
        context.sessionDataStore.edit { it[Keys.DARK_MODE] = enabled }
    }

    suspend fun clearSession() {
        context.sessionDataStore.edit {
            it.remove(Keys.ACCESS_TOKEN)
            it.remove(Keys.REFRESH_TOKEN)
            it.remove(Keys.USER_EMAIL)
        }
    }
}
