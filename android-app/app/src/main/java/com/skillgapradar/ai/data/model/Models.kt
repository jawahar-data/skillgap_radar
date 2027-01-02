package com.skillgapradar.ai.data.model

import com.google.gson.annotations.SerializedName

data class TokenResponse(
    @SerializedName("access_token") val accessToken: String,
    @SerializedName("refresh_token") val refreshToken: String,
    @SerializedName("token_type") val tokenType: String,
    @SerializedName("expires_in_minutes") val expiresInMinutes: Int,
    val user: UserSummary,
    @SerializedName("dev_verification_token") val devVerificationToken: String? = null
)

data class UserSummary(
    val id: String,
    val email: String,
    @SerializedName("full_name") val fullName: String,
    val country: String,
    @SerializedName("preferred_language") val preferredLanguage: String,
    val role: String,
    @SerializedName("is_verified") val isVerified: Boolean,
    @SerializedName("is_premium") val isPremium: Boolean
)

data class UserProfileDto(
    val education: String? = null,
    @SerializedName("experience_level") val experienceLevel: String = "student",
    @SerializedName("years_of_experience") val yearsOfExperience: Double = 0.0,
    @SerializedName("target_role_id") val targetRoleId: String? = null,
    @SerializedName("target_role_title") val targetRoleTitle: String? = null,
    @SerializedName("preferred_location") val preferredLocation: String? = null,
    @SerializedName("work_mode") val workMode: String = "any",
    @SerializedName("employment_type") val employmentType: String = "any",
    @SerializedName("weekly_hours") val weeklyHours: Int = 10,
    @SerializedName("learning_budget") val learningBudget: Double = 0.0,
    @SerializedName("learning_language") val learningLanguage: String = "English",
    @SerializedName("resume_consent") val resumeConsent: Boolean = false
)

data class UserMeResponse(
    val user: UserSummary,
    val profile: UserProfileDto,
    @SerializedName("skills_count") val skillsCount: Int,
    @SerializedName("verified_skills_count") val verifiedSkillsCount: Int,
    @SerializedName("subscription_plan_code") val subscriptionPlanCode: String,
    @SerializedName("subscription_status") val subscriptionStatus: String
)

// email accepts either email address OR username (full_name) on direct login
data class LoginRequest(
    val email: String,
    val password: String,
    @SerializedName("otp_token") val otpToken: String? = null
)

data class RegisterRequest(
    @SerializedName("full_name") val fullName: String,
    val email: String,
    val password: String,
    @SerializedName("confirm_password") val confirmPassword: String,
    val country: String = "India",
    @SerializedName("preferred_language") val preferredLanguage: String = "English",
    @SerializedName("otp_token") val otpToken: String? = null
)

data class RequestOtpRequest(val email: String)

data class RequestOtpResponse(
    val message: String,
    @SerializedName("email_exists") val emailExists: Boolean,
    @SerializedName("smtp_sent") val smtpSent: Boolean,
    @SerializedName("expires_in_minutes") val expiresInMinutes: Int = 10
)

data class VerifyOtpRequest(val email: String, val otp: String)

data class FirebaseConfigDto(
    val enabled: Boolean = false,
    val apiKey: String = "",
    val authDomain: String = "",
    val projectId: String = ""
)

data class FirebaseAuthRequest(
    @SerializedName("id_token") val idToken: String,
    @SerializedName("full_name") val fullName: String? = null
)

data class VerifyOtpResponse(
    val message: String,
    val email: String,
    @SerializedName("email_exists") val emailExists: Boolean,
    @SerializedName("otp_verified_token") val otpVerifiedToken: String
)

data class RefreshRequest(@SerializedName("refresh_token") val refreshToken: String)
data class ForgotPasswordRequest(val email: String)
data class VerifyEmailRequest(val token: String)
data class MessageResponse(val message: String, @SerializedName("dev_token") val devToken: String? = null)

data class UserUpdateRequest(
    @SerializedName("full_name") val fullName: String? = null,
    val education: String? = null,
    @SerializedName("experience_level") val experienceLevel: String? = null,
    @SerializedName("target_role_id") val targetRoleId: String? = null,
    @SerializedName("preferred_location") val preferredLocation: String? = null,
    @SerializedName("work_mode") val workMode: String? = null,
    @SerializedName("employment_type") val employmentType: String? = null,
    @SerializedName("weekly_hours") val weeklyHours: Int? = null,
    @SerializedName("learning_budget") val learningBudget: Double? = null,
    @SerializedName("learning_language") val learningLanguage: String? = null,
    @SerializedName("resume_consent") val resumeConsent: Boolean? = null
)

data class CareerRoleDto(
    val id: String,
    val slug: String,
    val title: String,
    val category: String,
    val description: String,
    @SerializedName("skill_count") val skillCount: Int
)

data class SkillDto(
    val id: String,
    val slug: String,
    val name: String,
    val category: String,
    val description: String,
    val difficulty: String,
    @SerializedName("estimated_hours") val estimatedHours: Int,
    val aliases: List<String> = emptyList(),
    val prerequisites: List<String> = emptyList()
)

data class UserSkillDto(
    @SerializedName("skill_id") val skillId: String,
    val slug: String,
    val name: String,
    val category: String,
    @SerializedName("proficiency_level") val proficiencyLevel: Int,
    @SerializedName("confidence_score") val confidenceScore: Double,
    val source: String,
    @SerializedName("is_verified") val isVerified: Boolean
)

data class UserSkillUpsert(
    @SerializedName("skill_id") val skillId: String,
    @SerializedName("proficiency_level") val proficiencyLevel: Int,
    val source: String = "manual"
)

data class BulkUserSkillsRequest(val skills: List<UserSkillUpsert>)

data class SkillGapItemDto(
    @SerializedName("skill_id") val skillId: String,
    val slug: String,
    val name: String,
    val category: String,
    val status: String,
    @SerializedName("current_proficiency") val currentProficiency: Int,
    @SerializedName("target_proficiency") val targetProficiency: Int,
    @SerializedName("is_verified") val isVerified: Boolean,
    @SerializedName("is_required") val isRequired: Boolean,
    @SerializedName("market_demand_pct") val marketDemandPct: Double,
    @SerializedName("priority_score") val priorityScore: Double,
    @SerializedName("estimated_hours") val estimatedHours: Int,
    val difficulty: String,
    val prerequisites: List<String> = emptyList(),
    val explanation: String
)

data class SkillGapAnalysisDto(
    @SerializedName("target_role_id") val targetRoleId: String?,
    @SerializedName("target_role_title") val targetRoleTitle: String?,
    @SerializedName("readiness_score") val readinessScore: Double,
    @SerializedName("total_role_skills") val totalRoleSkills: Int,
    @SerializedName("existing_count") val existingCount: Int,
    @SerializedName("improve_count") val improveCount: Int,
    @SerializedName("missing_count") val missingCount: Int,
    @SerializedName("optional_count") val optionalCount: Int,
    @SerializedName("jobs_analysed") val jobsAnalysed: Int,
    @SerializedName("simulated_jobs_included") val simulatedJobsIncluded: Int,
    @SerializedName("existing_skills") val existingSkills: List<SkillGapItemDto>,
    @SerializedName("skills_to_improve") val skillsToImprove: List<SkillGapItemDto>,
    @SerializedName("missing_skills") val missingSkills: List<SkillGapItemDto>,
    @SerializedName("optional_skills") val optionalSkills: List<SkillGapItemDto>
)

// Real-time pasted Job Description Analysis
data class AnalyseDescriptionRequest(val title: String, val description: String)

data class MatchedDescriptionSkillDto(
    @SerializedName("skill_id") val skillId: String,
    val slug: String,
    val name: String,
    val category: String,
    @SerializedName("matched_term") val matchedTerm: String,
    val confidence: Double,
    @SerializedName("user_proficiency") val userProficiency: Int,
    @SerializedName("is_verified") val isVerified: Boolean
)

data class SimpleResourceDto(
    val id: String,
    val title: String,
    val provider: String,
    @SerializedName("is_free") val isFree: Boolean,
    val url: String,
    val difficulty: String
)

data class AnalyseDescriptionResponse(
    val title: String,
    @SerializedName("extracted_skill_count") val extractedSkillCount: Int,
    @SerializedName("match_percentage") val matchPercentage: Double,
    @SerializedName("matched_skills") val matchedSkills: List<MatchedDescriptionSkillDto>,
    @SerializedName("missing_skills") val missingSkills: List<MatchedDescriptionSkillDto>,
    @SerializedName("recommended_resources") val recommendedResources: List<SimpleResourceDto> = emptyList(),
    @SerializedName("roadmap_updated") val roadmapUpdated: Boolean = false,
    @SerializedName("roadmap_id") val roadmapId: String? = null,
    @SerializedName("roadmap_title") val roadmapTitle: String? = null,
    val disclaimer: String = ""
)

data class ResumeDto(
    val id: String,
    @SerializedName("original_filename") val originalFilename: String,
    val status: String,
    @SerializedName("parsed_data") val parsedData: Map<String, Any>? = null
)

data class ResumeConfirmRequest(val skills: List<Map<String, Any>>)

// Public Live Jobs Overview & Feed
data class NamedCountDto(val name: String? = null, val title: String? = null, val count: Int = 0)

data class PublicOverviewDto(
    @SerializedName("live_jobs_count") val liveJobsCount: Int = 0,
    @SerializedName("verified_jobs_count") val verifiedJobsCount: Int = 0,
    @SerializedName("verified_companies") val verifiedCompanies: List<String> = emptyList(),
    @SerializedName("companies_count") val companiesCount: Int = 0,
    @SerializedName("remote_jobs_count") val remoteJobsCount: Int = 0,
    val sources: List<NamedCountDto> = emptyList(),
    @SerializedName("top_roles") val topRoles: List<NamedCountDto> = emptyList(),
    @SerializedName("last_synced_at") val lastSyncedAt: String? = null
)

data class PublicJobItemDto(
    val id: String,
    val title: String,
    val company: String,
    val location: String,
    @SerializedName("is_remote") val isRemote: Boolean,
    @SerializedName("employment_type") val employmentType: String,
    @SerializedName("experience_level") val experienceLevel: String = "entry",
    @SerializedName("classified_role_title") val classifiedRoleTitle: String? = null,
    @SerializedName("source_platform") val sourcePlatform: String,
    @SerializedName("is_verified_employer") val isVerifiedEmployer: Boolean = false,
    @SerializedName("application_url") val applicationUrl: String,
    @SerializedName("posted_at") val postedAt: String? = null,
    @SerializedName("skills_preview") val skillsPreview: List<String> = emptyList()
)

data class PublicJobsResponseDto(
    val count: Int = 0,
    @SerializedName("total_live_in_db") val totalLiveInDb: Int = 0,
    @SerializedName("last_synced_at") val lastSyncedAt: String? = null,
    val items: List<PublicJobItemDto> = emptyList()
)

data class JobListingDto(
    val id: String,
    val title: String,
    val company: String,
    val description: String,
    val location: String,
    @SerializedName("is_remote") val isRemote: Boolean,
    @SerializedName("employment_type") val employmentType: String,
    @SerializedName("experience_level") val experienceLevel: String,
    @SerializedName("classified_role_title") val classifiedRoleTitle: String? = null,
    @SerializedName("salary_min") val salaryMin: Double? = null,
    @SerializedName("salary_max") val salaryMax: Double? = null,
    @SerializedName("salary_currency") val salaryCurrency: String? = null,
    @SerializedName("application_url") val applicationUrl: String,
    @SerializedName("source_platform") val sourcePlatform: String,
    @SerializedName("is_simulated") val isSimulated: Boolean,
    @SerializedName("fetched_at") val fetchedAt: String,
    @SerializedName("required_skills") val requiredSkills: List<String> = emptyList(),
    @SerializedName("preferred_skills") val preferredSkills: List<String> = emptyList(),
    @SerializedName("match_score") val matchScore: Double? = null,
    @SerializedName("match_locked") val matchLocked: Boolean = false
)

data class JobMatchDetailDto(
    @SerializedName("job_id") val jobId: String,
    @SerializedName("job_title") val jobTitle: String,
    val company: String,
    @SerializedName("match_score") val matchScore: Double,
    @SerializedName("required_coverage") val requiredCoverage: Double,
    @SerializedName("preferred_coverage") val preferredCoverage: Double,
    @SerializedName("experience_score") val experienceScore: Double,
    @SerializedName("semantic_score") val semanticScore: Double,
    @SerializedName("matched_skills") val matchedSkills: List<String>,
    @SerializedName("missing_required") val missingRequired: List<String>,
    @SerializedName("missing_preferred") val missingPreferred: List<String>,
    val explanation: String,
    val disclaimer: String
)

data class LearningResourceDto(
    val id: String,
    val title: String,
    val provider: String,
    @SerializedName("resource_type") val resourceType: String,
    val instructor: String? = null,
    val description: String,
    val difficulty: String,
    @SerializedName("duration_hours") val durationHours: Double? = null,
    val language: String,
    @SerializedName("is_free") val isFree: Boolean,
    val price: Double? = null,
    val currency: String? = null,
    val rating: Double? = null,
    @SerializedName("has_certificate") val hasCertificate: Boolean,
    val url: String,
    @SerializedName("is_simulated") val isSimulated: Boolean,
    val skills: List<String> = emptyList(),
    @SerializedName("recommendation_score") val recommendationScore: Double? = null,
    @SerializedName("availability_note") val availabilityNote: String? = null
)

data class YouTubeResponseDto(
    val configured: Boolean,
    @SerializedName("is_simulated") val isSimulated: Boolean,
    val source: String,
    val query: String,
    val message: String? = null,
    val items: List<YouTubeItemDto>
)

data class YouTubeItemDto(
    val title: String,
    val provider: String,
    val description: String,
    val difficulty: String,
    val url: String,
    @SerializedName("is_simulated") val isSimulated: Boolean,
    @SerializedName("thumbnail_url") val thumbnailUrl: String? = null
)

data class RoadmapGenerateRequest(
    @SerializedName("weekly_hours") val weeklyHours: Int? = null,
    @SerializedName("include_optional") val includeOptional: Boolean = false
)

data class RoadmapTaskDto(
    val id: String,
    @SerializedName("skill_id") val skillId: String? = null,
    @SerializedName("skill_name") val skillName: String? = null,
    @SerializedName("week_number") val weekNumber: Int,
    val title: String,
    val description: String,
    @SerializedName("estimated_hours") val estimatedHours: Double,
    @SerializedName("practical_exercise") val practicalExercise: String,
    @SerializedName("requires_assessment") val requiresAssessment: Boolean,
    val status: String,
    @SerializedName("is_unlocked") val isUnlocked: Boolean,
    @SerializedName("hours_spent") val hoursSpent: Double
)

data class RoadmapPhaseDto(
    val id: String,
    @SerializedName("phase_number") val phaseNumber: Int,
    val title: String,
    val description: String,
    val tasks: List<RoadmapTaskDto>
)

data class RoadmapDto(
    val id: String,
    val title: String,
    @SerializedName("total_estimated_hours") val totalEstimatedHours: Int,
    @SerializedName("weekly_hours") val weeklyHours: Int,
    @SerializedName("estimated_weeks") val estimatedWeeks: Int,
    @SerializedName("completion_pct") val completionPct: Double,
    @SerializedName("hours_logged") val hoursLogged: Double,
    val phases: List<RoadmapPhaseDto>
)

data class TaskUpdateRequest(
    val status: String,
    @SerializedName("hours_spent") val hoursSpent: Double? = null,
    val notes: String? = null
)

data class AssessmentSummaryDto(
    val id: String,
    @SerializedName("skill_id") val skillId: String,
    @SerializedName("skill_name") val skillName: String,
    val title: String,
    val description: String,
    val difficulty: String,
    @SerializedName("passing_score") val passingScore: Int,
    @SerializedName("question_count") val questionCount: Int
)

data class QuestionDto(
    val id: String,
    @SerializedName("question_type") val questionType: String,
    val prompt: String,
    val options: List<String>,
    val difficulty: String
)

data class AssessmentDetailDto(
    val id: String,
    @SerializedName("skill_name") val skillName: String,
    val title: String,
    val description: String,
    @SerializedName("passing_score") val passingScore: Int,
    val questions: List<QuestionDto>
)

data class AssessmentSubmitRequest(val answers: Map<String, String>)

data class AssessmentResultDto(
    @SerializedName("skill_name") val skillName: String,
    val score: Double,
    val passed: Boolean,
    @SerializedName("passing_score") val passingScore: Int,
    val strengths: List<String>,
    @SerializedName("weak_areas") val weakAreas: List<String>,
    @SerializedName("recommended_revision") val recommendedRevision: List<String>,
    @SerializedName("skill_verified") val skillVerified: Boolean
)

data class SimulatorRequest(@SerializedName("hypothetical_skill_ids") val hypotheticalSkillIds: List<String>)

data class SimulatorStepDto(
    @SerializedName("skill_name") val skillName: String,
    @SerializedName("projected_match_score") val projectedMatchScore: Double,
    @SerializedName("incremental_gain") val incrementalGain: Double,
    @SerializedName("estimated_hours") val estimatedHours: Int,
    @SerializedName("estimated_min_cost_inr") val estimatedMinCostInr: Double
)

data class SimulatorResponseDto(
    val disclaimer: String,
    @SerializedName("current_match_score") val currentMatchScore: Double,
    @SerializedName("projected_match_score") val projectedMatchScore: Double,
    @SerializedName("current_matching_jobs") val currentMatchingJobs: Int,
    @SerializedName("projected_matching_jobs") val projectedMatchingJobs: Int,
    @SerializedName("additional_matching_jobs") val additionalMatchingJobs: Int,
    @SerializedName("total_estimated_hours") val totalEstimatedHours: Int,
    @SerializedName("estimated_total_min_cost_inr") val estimatedTotalMinCostInr: Double,
    @SerializedName("remaining_skill_gaps") val remainingSkillGaps: List<String>,
    @SerializedName("step_by_step") val stepByStep: List<SimulatorStepDto>
)

data class SubscriptionPlanDto(
    val id: String,
    val code: String,
    val name: String,
    val description: String,
    val price: Double,
    val currency: String,
    @SerializedName("billing_period") val billingPeriod: String,
    val features: List<String>
)

data class SubscriptionStatusDto(
    @SerializedName("is_premium") val isPremium: Boolean,
    @SerializedName("plan_code") val planCode: String,
    @SerializedName("plan_name") val planName: String,
    val status: String,
    val provider: String,
    @SerializedName("expires_at") val expiresAt: String? = null,
    @SerializedName("billing_env") val billingEnv: String
)

data class SubscriptionVerifyRequest(
    @SerializedName("plan_code") val planCode: String,
    @SerializedName("purchase_token") val purchaseToken: String,
    val provider: String = "sandbox"
)

data class NotificationPrefsDto(
    @SerializedName("job_alerts") val jobAlerts: Boolean = true,
    @SerializedName("learning_reminders") val learningReminders: Boolean = true,
    @SerializedName("assessment_reminders") val assessmentReminders: Boolean = true,
    @SerializedName("roadmap_deadlines") val roadmapDeadlines: Boolean = true,
    @SerializedName("weekly_summary") val weeklySummary: Boolean = true,
    @SerializedName("subscription_updates") val subscriptionUpdates: Boolean = true
)
