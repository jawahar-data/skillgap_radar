package com.skillgapradar.ai.core.network

import com.skillgapradar.ai.data.model.*
import okhttp3.MultipartBody
import okhttp3.RequestBody
import retrofit2.http.*

interface SkillGapApi {
    // Auth
    @POST("auth/register")
    suspend fun register(@Body body: RegisterRequest): TokenResponse

    @POST("auth/login")
    suspend fun login(@Body body: LoginRequest): TokenResponse

    @POST("auth/refresh")
    suspend fun refresh(@Body body: RefreshRequest): TokenResponse

    @POST("auth/logout")
    suspend fun logout(): MessageResponse

    @POST("auth/verify-email")
    suspend fun verifyEmail(@Body body: VerifyEmailRequest): MessageResponse

    @POST("auth/forgot-password")
    suspend fun forgotPassword(@Body body: ForgotPasswordRequest): MessageResponse

    // User Profile
    @GET("users/me")
    suspend fun getMe(): UserMeResponse

    @PATCH("users/me")
    suspend fun updateMe(@Body body: UserUpdateRequest): UserMeResponse

    @DELETE("users/me")
    suspend fun deleteMe(): MessageResponse

    // Careers & Skills
    @GET("careers")
    suspend fun getCareers(): List<CareerRoleDto>

    @GET("skills")
    suspend fun getSkills(@Query("q") query: String? = null): List<SkillDto>

    @GET("skills/my")
    suspend fun getMySkills(): List<UserSkillDto>

    @POST("skills/my")
    suspend fun upsertMySkills(@Body body: BulkUserSkillsRequest): List<UserSkillDto>

    @POST("skills/analyse")
    suspend fun analyseSkills(@Query("role_id") roleId: String? = null): SkillGapAnalysisDto

    @GET("skills/gaps")
    suspend fun getSkillGaps(): SkillGapAnalysisDto

    // Resumes
    @Multipart
    @POST("resumes/upload")
    suspend fun uploadResume(
        @Part file: MultipartBody.Part,
        @Part("consent") consent: RequestBody
    ): ResumeDto

    @POST("resumes/{id}/confirm")
    suspend fun confirmResumeSkills(
        @Path("id") resumeId: String,
        @Body body: ResumeConfirmRequest
    ): MessageResponse

    // Jobs
    @GET("jobs")
    suspend fun getJobs(
        @Query("q") query: String? = null,
        @Query("employment_type") employmentType: String? = null,
        @Query("is_remote") isRemote: Boolean? = null,
        @Query("include_simulated") includeSimulated: Boolean = true
    ): List<JobListingDto>

    @GET("jobs/recommended")
    suspend fun getRecommendedJobs(): List<JobListingDto>

    @GET("jobs/{id}/match")
    suspend fun getJobMatch(@Path("id") jobId: String): JobMatchDetailDto

    // Learning Resources (Premium)
    @GET("resources/courses")
    suspend fun getCourses(
        @Query("free_only") freeOnly: Boolean? = null,
        @Query("difficulty") difficulty: String? = null,
        @Query("certificate_only") certificateOnly: Boolean = false
    ): List<LearningResourceDto>

    @GET("resources/youtube")
    suspend fun getYouTubeVideos(
        @Query("skill") skill: String,
        @Query("level") level: String = "beginner",
        @Query("language") language: String = "English"
    ): YouTubeResponseDto

    // Roadmap (Premium)
    @POST("roadmap/generate")
    suspend fun generateRoadmap(@Body body: RoadmapGenerateRequest): RoadmapDto

    @GET("roadmap")
    suspend fun getRoadmap(): RoadmapDto

    @PATCH("roadmap/tasks/{id}")
    suspend fun updateTask(
        @Path("id") taskId: String,
        @Body body: TaskUpdateRequest
    ): Map<String, Any>

    // Assessments (Premium)
    @GET("assessments")
    suspend fun getAssessments(): List<AssessmentSummaryDto>

    @GET("assessments/{id}")
    suspend fun getAssessmentDetail(@Path("id") id: String): AssessmentDetailDto

    @POST("assessments/{id}/submit")
    suspend fun submitAssessment(
        @Path("id") id: String,
        @Body body: AssessmentSubmitRequest
    ): AssessmentResultDto

    // Simulator (Premium)
    @POST("simulator/skills")
    suspend fun simulateSkills(@Body body: SimulatorRequest): SimulatorResponseDto

    // Subscriptions
    @GET("subscriptions/plans")
    suspend fun getSubscriptionPlans(): List<SubscriptionPlanDto>

    @GET("subscriptions/status")
    suspend fun getSubscriptionStatus(): SubscriptionStatusDto

    @POST("subscriptions/verify")
    suspend fun verifySubscription(@Body body: SubscriptionVerifyRequest): SubscriptionStatusDto

    @POST("subscriptions/restore")
    suspend fun restorePurchases(): SubscriptionStatusDto

    // Notifications
    @GET("notifications/preferences")
    suspend fun getNotificationPrefs(): NotificationPrefsDto

    @PATCH("notifications/preferences")
    suspend fun updateNotificationPrefs(@Body body: NotificationPrefsDto): NotificationPrefsDto
}
