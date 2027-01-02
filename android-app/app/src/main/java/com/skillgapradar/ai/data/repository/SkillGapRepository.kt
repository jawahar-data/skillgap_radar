package com.skillgapradar.ai.data.repository

import com.skillgapradar.ai.core.network.FirebaseAuthRestClient
import com.skillgapradar.ai.core.network.SkillGapApi
import com.skillgapradar.ai.core.storage.CachedJobEntity
import com.skillgapradar.ai.core.storage.SavedOnboardingPrefs
import com.skillgapradar.ai.core.storage.SessionStore
import com.skillgapradar.ai.core.storage.SkillGapDatabase
import com.skillgapradar.ai.data.model.*
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import retrofit2.HttpException
import javax.inject.Inject
import javax.inject.Singleton

private fun Throwable.readableApiMessage(): String {
    if (this is HttpException) {
        val raw = runCatching { response()?.errorBody()?.string() }.getOrNull()
        if (!raw.isNullOrBlank()) {
            val detail = runCatching {
                val obj = JSONObject(raw)
                when (val d = obj.opt("detail")) {
                    is String -> d
                    is JSONObject -> d.optString("message", d.toString())
                    else -> obj.optString("message", "")
                }
            }.getOrNull()
            if (!detail.isNullOrBlank()) return detail
        }
        return "Request failed (${code()})"
    }
    return message ?: "Unexpected network error."
}

private suspend fun <T> safeApiCall(block: suspend () -> T): Result<T> =
    try {
        Result.success(block())
    } catch (e: Exception) {
        Result.failure(Exception(e.readableApiMessage(), e))
    }

@Singleton
class SkillGapRepository @Inject constructor(
    private val api: SkillGapApi,
    private val firebaseClient: FirebaseAuthRestClient,
    private val sessionStore: SessionStore,
    private val db: SkillGapDatabase
) {
    // ---- Direct login (username OR email + password) & OTP flow ----
    suspend fun login(identifier: String, password: String, otpToken: String? = null): Result<UserMeResponse> =
        safeApiCall {
            val tokens = api.login(LoginRequest(identifier.trim(), password, otpToken))
            sessionStore.saveTokens(tokens.accessToken, tokens.refreshToken, tokens.user.email)
            syncPrefsToBackend()
            api.getMe()
        }

    suspend fun getFirebaseConfig(): Result<FirebaseConfigDto> = safeApiCall { api.getFirebaseConfig() }

    suspend fun firebaseStartVerification(apiKey: String, email: String, password: String) =
        safeApiCall { firebaseClient.signUpAndSendVerification(apiKey, email.trim(), password) }

    suspend fun firebaseCheckVerified(apiKey: String, idToken: String): Result<Boolean> =
        safeApiCall { firebaseClient.checkEmailVerified(apiKey, idToken) }

    suspend fun exchangeFirebaseToken(idToken: String, fullName: String? = null): Result<UserMeResponse> =
        safeApiCall {
            val tokens = api.loginWithFirebase(FirebaseAuthRequest(idToken, fullName?.ifBlank { null }))
            sessionStore.saveTokens(tokens.accessToken, tokens.refreshToken, tokens.user.email)
            syncPrefsToBackend()
            api.getMe()
        }

    suspend fun requestOtp(email: String): Result<RequestOtpResponse> = safeApiCall {
        api.requestOtp(RequestOtpRequest(email.trim()))
    }

    suspend fun verifyOtp(email: String, otp: String): Result<VerifyOtpResponse> = safeApiCall {
        api.verifyOtp(VerifyOtpRequest(email.trim(), otp.trim()))
    }

    suspend fun register(
        fullName: String,
        email: String,
        password: String,
        confirmPassword: String,
        otpToken: String? = null,
        country: String = "India",
        language: String = "English"
    ): Result<UserMeResponse> = safeApiCall {
        val tokens = api.register(
            RegisterRequest(fullName.trim(), email.trim(), password, confirmPassword, country, language, otpToken)
        )
        sessionStore.saveTokens(tokens.accessToken, tokens.refreshToken, tokens.user.email)
        syncPrefsToBackend()
        api.getMe()
    }

    suspend fun syncPrefsToBackend() {
        val prefs = sessionStore.getOnboardingPrefs()
        val roleId = prefs.roleIds.firstOrNull()
        if (roleId != null || prefs.location.isNotBlank() || prefs.workMode != "any") {
            runCatching {
                api.updateMe(
                    UserUpdateRequest(
                        targetRoleId = roleId,
                        preferredLocation = prefs.location.ifBlank { null },
                        workMode = prefs.workMode
                    )
                )
            }
        }
        if (prefs.skillIds.isNotEmpty()) {
            runCatching {
                api.upsertMySkills(
                    BulkUserSkillsRequest(prefs.skillIds.map { UserSkillUpsert(it, 55, "manual") })
                )
            }
        }
    }

    suspend fun saveOnboardingPrefs(prefs: SavedOnboardingPrefs) = sessionStore.saveOnboardingPrefs(prefs)

    suspend fun logout() {
        runCatching { api.logout() }
        sessionStore.clearSession()
    }

    suspend fun forgotPassword(email: String): Result<MessageResponse> = safeApiCall {
        api.forgotPassword(ForgotPasswordRequest(email.trim()))
    }

    suspend fun getMe(): Result<UserMeResponse> = safeApiCall { api.getMe() }
    suspend fun updateMe(req: UserUpdateRequest): Result<UserMeResponse> = safeApiCall { api.updateMe(req) }
    suspend fun exportMyData(): Result<Map<String, Any>> = safeApiCall { api.exportMyData() }
    suspend fun deleteMe(): Result<MessageResponse> = safeApiCall {
        val res = api.deleteMe()
        sessionStore.clearSession()
        res
    }

    suspend fun getCareers(): Result<List<CareerRoleDto>> = safeApiCall { api.getCareers() }
    suspend fun getSkills(query: String? = null): Result<List<SkillDto>> = safeApiCall { api.getSkills(query) }
    suspend fun getMySkills(): Result<List<UserSkillDto>> = safeApiCall { api.getMySkills() }
    suspend fun saveSkills(items: List<UserSkillUpsert>): Result<List<UserSkillDto>> = safeApiCall {
        api.upsertMySkills(BulkUserSkillsRequest(items))
    }
    suspend fun removeSkill(skillId: String): Result<MessageResponse> = safeApiCall { api.removeMySkill(skillId) }

    suspend fun analyseDescription(title: String, description: String): Result<AnalyseDescriptionResponse> =
        safeApiCall { api.analyseDescription(AnalyseDescriptionRequest(title.trim(), description.trim())) }

    suspend fun uploadResume(
        bytes: ByteArray,
        filename: String,
        mimeType: String,
        consent: Boolean
    ): Result<ResumeDto> = safeApiCall {
        val body = bytes.toRequestBody(mimeType.toMediaTypeOrNull())
        val part = MultipartBody.Part.createFormData("file", filename, body)
        val consentBody = consent.toString().toRequestBody("text/plain".toMediaTypeOrNull())
        api.uploadResume(part, consentBody)
    }

    suspend fun confirmResumeSkills(resumeId: String, skills: List<Map<String, Any>>): Result<MessageResponse> =
        safeApiCall { api.confirmResumeSkills(resumeId, ResumeConfirmRequest(skills)) }

    // ---- Public Live Jobs (verified employers first, no simulated demo jobs) ----
    suspend fun getPublicOverview(refresh: Boolean = false): Result<PublicOverviewDto> =
        safeApiCall { api.getPublicOverview(refresh) }

    suspend fun getPublicJobs(
        query: String? = null,
        employmentType: String? = null,
        isRemote: Boolean? = null,
        verifiedOnly: Boolean = false,
        refresh: Boolean = false
    ): Result<Pair<List<PublicJobItemDto>, Boolean>> {
        return try {
            val res = api.getPublicJobs(query, employmentType, isRemote, verifiedOnly, refresh)
            db.cachedJobDao().insertAll(
                res.items.map {
                    CachedJobEntity(
                        id = it.id,
                        title = it.title,
                        company = it.company,
                        location = it.location,
                        sourcePlatform = it.sourcePlatform,
                        isSimulated = false,
                        applicationUrl = it.applicationUrl,
                        isRemote = it.isRemote,
                        employmentType = it.employmentType,
                        updatedAt = System.currentTimeMillis()
                    )
                }
            )
            Result.success(res.items to false)
        } catch (e: Exception) {
            val cached = db.cachedJobDao().getAll()
            if (cached.isNotEmpty()) {
                Result.success(
                    cached.map {
                        PublicJobItemDto(
                            id = it.id,
                            title = it.title,
                            company = it.company,
                            location = it.location,
                            isRemote = it.isRemote,
                            employmentType = it.employmentType,
                            sourcePlatform = it.sourcePlatform,
                            isVerifiedEmployer = it.sourcePlatform == "greenhouse_verified",
                            applicationUrl = it.applicationUrl
                        )
                    } to true
                )
            } else {
                Result.failure(Exception(e.readableApiMessage(), e))
            }
        }
    }

    suspend fun getJobDetail(jobId: String): Result<JobListingDto> = safeApiCall { api.getJobDetail(jobId) }
    suspend fun getJobMatch(jobId: String): Result<JobMatchDetailDto> = safeApiCall { api.getJobMatch(jobId) }

    // ---- Learning, Roadmap, Assessments & Simulator ----
    suspend fun getCourses(freeOnly: Boolean? = null, difficulty: String? = null, certOnly: Boolean = false) =
        safeApiCall { api.getCourses(freeOnly, difficulty, certOnly) }

    suspend fun getYouTube(skill: String, level: String = "beginner") =
        safeApiCall { api.getYouTubeVideos(skill, level) }

    suspend fun getRoadmap(): Result<RoadmapDto?> = try {
        Result.success(api.getRoadmap())
    } catch (e: HttpException) {
        if (e.code() == 404) Result.success(null)
        else Result.failure(Exception(e.readableApiMessage(), e))
    } catch (e: Exception) {
        Result.failure(Exception(e.readableApiMessage(), e))
    }

    suspend fun generateRoadmap(weeklyHours: Int? = null) =
        safeApiCall { api.generateRoadmap(RoadmapGenerateRequest(weeklyHours)) }

    suspend fun clearRoadmap() = safeApiCall { api.clearRoadmap() }

    suspend fun updateTask(taskId: String, status: String, hours: Double? = null) =
        safeApiCall { api.updateTask(taskId, TaskUpdateRequest(status, hours)) }

    suspend fun getAssessments(activeOnly: Boolean = true) = safeApiCall { api.getAssessments(activeOnly) }
    suspend fun getAssessmentDetail(id: String) = safeApiCall { api.getAssessmentDetail(id) }
    suspend fun submitAssessment(id: String, answers: Map<String, String>) =
        safeApiCall { api.submitAssessment(id, AssessmentSubmitRequest(answers)) }

    suspend fun simulate(skillIds: List<String>) = safeApiCall { api.simulateSkills(SimulatorRequest(skillIds)) }

    // ---- Subscriptions & Notifications ----
    suspend fun getPlans() = safeApiCall { api.getSubscriptionPlans() }
    suspend fun getSubscriptionStatus() = safeApiCall { api.getSubscriptionStatus() }
    suspend fun verifySandboxSubscription(planCode: String) = safeApiCall {
        api.verifySubscription(
            SubscriptionVerifyRequest(
                planCode = planCode,
                purchaseToken = "sandbox_android_${System.currentTimeMillis()}",
                provider = "sandbox"
            )
        )
    }

    suspend fun getNotificationPrefs() = safeApiCall { api.getNotificationPrefs() }
    suspend fun updateNotificationPrefs(prefs: NotificationPrefsDto) = safeApiCall { api.updateNotificationPrefs(prefs) }
}
