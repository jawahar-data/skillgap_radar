package com.skillgapradar.ai.core.network

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import javax.inject.Inject
import javax.inject.Singleton

data class FirebaseSession(val idToken: String, val email: String, val emailVerified: Boolean)

/**
 * Lightweight HTTPS client for Google Firebase Authentication REST API.
 * Uses zero extra SDK dependencies and zero hardcoded keys (config comes from Render /auth/firebase-config).
 */
@Singleton
class FirebaseAuthRestClient @Inject constructor(
    private val client: OkHttpClient
) {
    private val jsonType = "application/json; charset=utf-8".toMediaType()

    private suspend fun postJson(url: String, body: JSONObject): JSONObject = withContext(Dispatchers.IO) {
        val req = Request.Builder()
            .url(url)
            .post(body.toString().toRequestBody(jsonType))
            .build()
        client.newCall(req).execute().use { resp ->
            val raw = resp.body?.string().orEmpty()
            val json = runCatching { JSONObject(raw) }.getOrDefault(JSONObject())
            if (!resp.isSuccessful) {
                val errMsg = json.optJSONObject("error")?.optString("message").orEmpty()
                throw Exception(humanizeFirebaseError(errMsg.ifBlank { "Firebase error (${resp.code})" }))
            }
            json
        }
    }

    private fun humanizeFirebaseError(code: String): String = when {
        code.contains("EMAIL_EXISTS") -> "EMAIL_EXISTS"
        code.contains("INVALID_PASSWORD") || code.contains("INVALID_LOGIN_CREDENTIALS") ->
            "This email already exists in Firebase with a different password."
        code.contains("WEAK_PASSWORD") -> "Password must be at least 6 characters (use 8+)."
        code.contains("INVALID_EMAIL") -> "Please enter a valid email address."
        code.contains("TOO_MANY_ATTEMPTS") -> "Too many attempts — please wait a minute and try again."
        else -> code.replace("_", " ").lowercase().replaceFirstChar(Char::uppercase)
    }

    suspend fun signUpAndSendVerification(apiKey: String, email: String, password: String): FirebaseSession {
        val session = try {
            val res = postJson(
                "https://identitytoolkit.googleapis.com/v1/accounts:signUp?key=$apiKey",
                JSONObject().put("email", email).put("password", password).put("returnSecureToken", true)
            )
            FirebaseSession(res.getString("idToken"), email, false)
        } catch (e: Exception) {
            if (e.message == "EMAIL_EXISTS") {
                val res = postJson(
                    "https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=$apiKey",
                    JSONObject().put("email", email).put("password", password).put("returnSecureToken", true)
                )
                val token = res.getString("idToken")
                val verified = checkEmailVerified(apiKey, token)
                FirebaseSession(token, email, verified)
            } else {
                throw e
            }
        }
        if (!session.emailVerified) {
            postJson(
                "https://identitytoolkit.googleapis.com/v1/accounts:sendOobCode?key=$apiKey",
                JSONObject().put("requestType", "VERIFY_EMAIL").put("idToken", session.idToken)
            )
        }
        return session
    }

    suspend fun checkEmailVerified(apiKey: String, idToken: String): Boolean {
        val res = postJson(
            "https://identitytoolkit.googleapis.com/v1/accounts:lookup?key=$apiKey",
            JSONObject().put("idToken", idToken)
        )
        val users = res.optJSONArray("users") ?: return false
        if (users.length() == 0) return false
        return users.getJSONObject(0).optBoolean("emailVerified", false)
    }
}
