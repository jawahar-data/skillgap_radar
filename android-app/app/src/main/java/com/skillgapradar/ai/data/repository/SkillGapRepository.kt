package com.skillgapradar.ai.data.repository

import com.skillgapradar.ai.core.network.SkillGapApi
import com.skillgapradar.ai.core.storage.CachedJobEntity
import com.skillgapradar.ai.core.storage.SessionStore
import com.skillgapradar.ai.core.storage.SkillGapDatabase
import com.skillgapradar.ai.data.model.*
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.toRequestBody
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class SkillGapRepository @Inject constructor(
    private val api: SkillGapApi,
    private val sessionStore: SessionStore,
    private val db: SkillGapDatabase
) {
    suspend fun login(email: String, password: String): Result<UserMeResponse> = runCatching {
        val tokens = api.login(LoginRequest(email.trim(), password))
        sessionStore.saveTokens(tokens.accessToken, tokens.refreshToken, tokens.user.email)
        api.getMe()
    }

    suspend fun register(
        fullName: String,
        email: String,
        password: String,
        confirmPassword: String,
        country: String = "India",
        language: String = "English"
    ): Result<TokenResponse> = runCatching {
        val tokens = api.register(RegisterRequest(fullName, email.trim(), password, confirmPassword, country, language))
        sessionStore.saveTokens(tokens.accessToken, tokens.refreshToken, tokens.user.email)
        tokens
    }

    suspend fun logout() {
        runCatching { api.logout() }
        sessionStore.clearSession()
    }

    suspend fun forgotPassword(email: String): Result<MessageResponse> = runCatching {
        api.forgotPassword(ForgotPasswordRequest(email.trim()))
    }

    suspend fun verifyEmail(token: String): Result<MessageResponse> = runCatching {
        api.verifyEmail(VerifyEmailRequest(token.trim()))
    }

    suspend fun getMe(): Result<UserMeResponse> = runCatching { api.getMe() }
    suspend fun updateMe(req: UserUpdateRequest): Result<UserMeResponse> = runCatching { api.updateMe(req) }
    suspend fun deleteMe(): Result<MessageResponse> = runCatching {
        val res = api.deleteMe()
        sessionStore.clearSession()
        res
    }

    suspend fun getCareers(): Result<List<CareerRoleDto>> = runCatching { api.getCareers() }
    suspend fun getSkills(query: String? = null): Result<List<SkillDto>> = runCatching { api.getSkills(query) }
    suspend fun getMySkills(): Result<List<UserSkillDto>> = runCatching { api.getMySkills() }
    suspend fun saveSkills(items: List<UserSkillUpsert>): Result<List<UserSkillDto>> = runCatching {
        api.upsertMySkills(BulkUserSkillsRequest(items))
    }

    suspend fun analyseSkills(roleId: String? = null): Result<SkillGapAnalysisDto> = runCatching {
        api.analyseSkills(roleId)
    }

    suspend fun uploadResume(
        bytes: ByteArray,
        filename: String,
        mimeType: String,
        consent: Boolean
    ): Result<ResumeDto> = runCatching {
        val body = bytes.toRequestBody(mimeType.toMediaTypeOrNull())
        val part = MultipartBody.Part.createFormData("file", filename, body)
        val consentBody = consent.toString().toRequestBody("text/plain".toMediaTypeOrNull())
        api.uploadResume(part, consentBody)
    }

    suspend fun confirmResumeSkills(resumeId: String, skills: List<Map<String, Any>>): Result<MessageResponse> =
        runCatching { api.confirmResumeSkills(resumeId, ResumeConfirmRequest(skills)) }

    suspend fun getJobs(
        query: String? = null,
        employmentType: String? = null,
        isRemote: Boolean? = null
    ): Result<Pair<List<JobListingDto>, Boolean>> {
        return try {
            val remote = api.getJobs(query, employmentType, isRemote)
            db.cachedJobDao().insertAll(
                remote.map {
                    CachedJobEntity(
                        id = it.id,
                        title = it.title,
                        company = it.company,
                        location = it.location,
                        sourcePlatform = it.sourcePlatform,
                        isSimulated = it.isSimulated,
                        applicationUrl = it.applicationUrl,
                        isRemote = it.isRemote,
                        employmentType = it.employmentType,
                        updatedAt = System.currentTimeMillis()
                    )
                }
            )
            Result.success(remote to false)
        } catch (e: Exception) {
            val cached = db.cachedJobDao().getAll()
            if (cached.isNotEmpty()) {
                Result.success(
                    cached.map {
                        JobListingDto(
                            id = it.id,
                            title = it.title,
                            company = it.company,
                            description = "Cached offline listing.",
                            location = it.location,
                            isRemote = it.isRemote,
                            employmentType = it.employmentType,
                            experienceLevel = "entry",
                            applicationUrl = it.applicationUrl,
                            sourcePlatform = it.sourcePlatform,
                            isSimulated = it.isSimulated,
                            fetchedAt = "cached"
                        )
                    } to true
                )
            } else {
                Result.failure(e)
            }
        }
    }

    suspend fun getJobMatch(jobId: String): Result<JobMatchDetailDto> = runCatching { api.getJobMatch(jobId) }
    suspend fun getCourses(freeOnly: Boolean? = null, difficulty: String? = null, certOnly: Boolean = false) =
        runCatching { api.getCourses(freeOnly, difficulty, certOnly) }

    suspend fun getYouTube(skill: String, level: String = "beginner") =
        runCatching { api.getYouTubeVideos(skill, level) }

    suspend fun getRoadmap() = runCatching { api.getRoadmap() }
    suspend fun generateRoadmap(weeklyHours: Int? = null) =
        runCatching { api.generateRoadmap(RoadmapGenerateRequest(weeklyHours)) }

    suspend fun updateTask(taskId: String, status: String, hours: Double? = null) =
        runCatching { api.updateTask(taskId, TaskUpdateRequest(status, hours)) }

    suspend fun getAssessments() = runCatching { api.getAssessments() }
    suspend fun getAssessmentDetail(id: String) = runCatching { api.getAssessmentDetail(id) }
    suspend fun submitAssessment(id: String, answers: Map<String, String>) =
        runCatching { api.submitAssessment(id, AssessmentSubmitRequest(answers)) }

    suspend fun simulate(skillIds: List<String>) = runCatching { api.simulateSkills(SimulatorRequest(skillIds)) }

    suspend fun getPlans() = runCatching { api.getSubscriptionPlans() }
    suspend fun getSubscriptionStatus() = runCatching { api.getSubscriptionStatus() }
    suspend fun verifySandboxSubscription(planCode: String) = runCatching {
        api.verifySubscription(
            SubscriptionVerifyRequest(
                planCode = planCode,
                purchaseToken = "sandbox_android_${System.currentTimeMillis()}",
                provider = "sandbox"
            )
        )
    }

    suspend fun getNotificationPrefs() = runCatching { api.getNotificationPrefs() }
    suspend fun updateNotificationPrefs(prefs: NotificationPrefsDto) = runCatching { api.updateNotificationPrefs(prefs) }
}
