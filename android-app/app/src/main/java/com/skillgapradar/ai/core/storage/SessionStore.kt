package com.skillgapradar.ai.core.storage

import android.content.Context
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.core.stringSetPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import javax.inject.Inject
import javax.inject.Singleton

private val Context.sessionDataStore by preferencesDataStore(name = "skillgap_session")

data class SavedOnboardingPrefs(
    val done: Boolean = false,
    val roleIds: Set<String> = emptySet(),
    val roleTitles: Set<String> = emptySet(),
    val workMode: String = "any",
    val location: String = "",
    val skillIds: Set<String> = emptySet()
)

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
        val PREF_ROLE_IDS = stringSetPreferencesKey("pref_role_ids")
        val PREF_ROLE_TITLES = stringSetPreferencesKey("pref_role_titles")
        val PREF_WORK_MODE = stringPreferencesKey("pref_work_mode")
        val PREF_LOCATION = stringPreferencesKey("pref_location")
        val PREF_SKILL_IDS = stringSetPreferencesKey("pref_skill_ids")
    }

    val accessTokenFlow: Flow<String?> = context.sessionDataStore.data.map { it[Keys.ACCESS_TOKEN] }
    val darkModeFlow: Flow<Boolean> = context.sessionDataStore.data.map { it[Keys.DARK_MODE] ?: false }

    val onboardingPrefsFlow: Flow<SavedOnboardingPrefs> = context.sessionDataStore.data.map { prefs ->
        SavedOnboardingPrefs(
            done = prefs[Keys.ONBOARDING_DONE] ?: false,
            roleIds = prefs[Keys.PREF_ROLE_IDS] ?: emptySet(),
            roleTitles = prefs[Keys.PREF_ROLE_TITLES] ?: emptySet(),
            workMode = prefs[Keys.PREF_WORK_MODE] ?: "any",
            location = prefs[Keys.PREF_LOCATION] ?: "",
            skillIds = prefs[Keys.PREF_SKILL_IDS] ?: emptySet()
        )
    }

    suspend fun getAccessToken(): String? = context.sessionDataStore.data.first()[Keys.ACCESS_TOKEN]
    suspend fun getRefreshToken(): String? = context.sessionDataStore.data.first()[Keys.REFRESH_TOKEN]
    suspend fun getOnboardingPrefs(): SavedOnboardingPrefs = onboardingPrefsFlow.first()

    suspend fun saveTokens(access: String, refresh: String, email: String) {
        context.sessionDataStore.edit {
            it[Keys.ACCESS_TOKEN] = access
            it[Keys.REFRESH_TOKEN] = refresh
            it[Keys.USER_EMAIL] = email
        }
    }

    suspend fun saveOnboardingPrefs(prefs: SavedOnboardingPrefs) {
        context.sessionDataStore.edit {
            it[Keys.ONBOARDING_DONE] = prefs.done
            it[Keys.PREF_ROLE_IDS] = prefs.roleIds
            it[Keys.PREF_ROLE_TITLES] = prefs.roleTitles
            it[Keys.PREF_WORK_MODE] = prefs.workMode
            it[Keys.PREF_LOCATION] = prefs.location
            it[Keys.PREF_SKILL_IDS] = prefs.skillIds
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
