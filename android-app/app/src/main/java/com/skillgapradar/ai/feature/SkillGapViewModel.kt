package com.skillgapradar.ai.feature

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.skillgapradar.ai.core.storage.SessionStore
import com.skillgapradar.ai.data.model.*
import com.skillgapradar.ai.data.repository.SkillGapRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class AppUiState(
    val isCheckingSession: Boolean = true,
    val isAuthenticated: Boolean = false,
    val onboardingDone: Boolean = false,
    val isLoading: Boolean = false,
    val darkMode: Boolean = true,
    val error: String? = null,
    val infoMessage: String? = null,
    val isOfflineJobs: Boolean = false,
    val me: UserMeResponse? = null,
    val careers: List<CareerRoleDto> = emptyList(),
    val allSkills: List<SkillDto> = emptyList(),
    val mySkills: List<UserSkillDto> = emptyList(),
    val gapAnalysis: SkillGapAnalysisDto? = null,
    val lastResume: ResumeDto? = null,
    val jobs: List<JobListingDto> = emptyList(),
    val selectedJobMatch: JobMatchDetailDto? = null,
    val courses: List<LearningResourceDto> = emptyList(),
    val youtubeResults: YouTubeResponseDto? = null,
    val roadmap: RoadmapDto? = null,
    val assessments: List<AssessmentSummaryDto> = emptyList(),
    val activeAssessment: AssessmentDetailDto? = null,
    val lastAssessmentResult: AssessmentResultDto? = null,
    val simulationResult: SimulatorResponseDto? = null,
    val plans: List<SubscriptionPlanDto> = emptyList(),
    val subscriptionStatus: SubscriptionStatusDto? = null,
    val notificationPrefs: NotificationPrefsDto = NotificationPrefsDto()
)

@HiltViewModel
class SkillGapViewModel @Inject constructor(
    private val repo: SkillGapRepository,
    private val sessionStore: SessionStore
) : ViewModel() {

    private val _state = MutableStateFlow(AppUiState())
    val state: StateFlow<AppUiState> = _state.asStateFlow()

    init {
        viewModelScope.launch {
            val token = sessionStore.getAccessToken()
            _state.update { it.copy(isCheckingSession = false, isAuthenticated = !token.isNullOrBlank()) }
            if (!token.isNullOrBlank()) {
                loadDashboard()
            }
            loadPublicCatalogues()
        }
        viewModelScope.launch {
            sessionStore.onboardingDoneFlow.collect { done ->
                _state.update { it.copy(onboardingDone = done) }
            }
        }
        viewModelScope.launch {
            sessionStore.darkModeFlow.collect { dark ->
                _state.update { it.copy(darkMode = dark) }
            }
        }
    }

    fun clearMessages() = _state.update { it.copy(error = null, infoMessage = null) }
    fun completeOnboarding() = viewModelScope.launch { sessionStore.setOnboardingDone() }
    fun toggleDarkMode() = viewModelScope.launch { sessionStore.setDarkMode(!_state.value.darkMode) }

    private fun loadPublicCatalogues() = viewModelScope.launch {
        repo.getCareers().onSuccess { list -> _state.update { it.copy(careers = list) } }
        repo.getSkills().onSuccess { list -> _state.update { it.copy(allSkills = list) } }
        repo.getPlans().onSuccess { list -> _state.update { it.copy(plans = list) } }
    }

    fun login(email: String, password: String, onSuccess: () -> Unit) = viewModelScope.launch {
        _state.update { it.copy(isLoading = true, error = null) }
        repo.login(email, password)
            .onSuccess { me ->
                _state.update { it.copy(isLoading = false, isAuthenticated = true, me = me) }
                loadDashboard()
                onSuccess()
            }
            .onFailure { e ->
                _state.update { it.copy(isLoading = false, error = e.message ?: "Login failed") }
            }
    }

    fun register(fullName: String, email: String, password: String, confirm: String, onSuccess: (String?) -> Unit) =
        viewModelScope.launch {
            _state.update { it.copy(isLoading = true, error = null) }
            repo.register(fullName, email, password, confirm)
                .onSuccess { tokens ->
                    _state.update { it.copy(isLoading = false, isAuthenticated = true) }
                    loadDashboard()
                    onSuccess(tokens.devVerificationToken)
                }
                .onFailure { e ->
                    _state.update { it.copy(isLoading = false, error = e.message ?: "Registration failed") }
                }
        }

    fun forgotPassword(email: String) = viewModelScope.launch {
        _state.update { it.copy(isLoading = true, error = null) }
        repo.forgotPassword(email)
            .onSuccess { res -> _state.update { it.copy(isLoading = false, infoMessage = res.message) } }
            .onFailure { e -> _state.update { it.copy(isLoading = false, error = e.message) } }
    }

    fun verifyEmail(token: String) = viewModelScope.launch {
        repo.verifyEmail(token)
            .onSuccess { res ->
                _state.update { it.copy(infoMessage = res.message) }
                loadDashboard()
            }
            .onFailure { e -> _state.update { it.copy(error = e.message) } }
    }

    fun logout(onDone: () -> Unit) = viewModelScope.launch {
        repo.logout()
        _state.update { AppUiState(isCheckingSession = false, onboardingDone = it.onboardingDone, darkMode = it.darkMode) }
        loadPublicCatalogues()
        onDone()
    }

    fun loadDashboard() = viewModelScope.launch {
        _state.update { it.copy(isLoading = true, error = null) }
        repo.getMe().onSuccess { me -> _state.update { it.copy(me = me) } }
        repo.getCareers().onSuccess { c -> _state.update { it.copy(careers = c) } }
        repo.getMySkills().onSuccess { s -> _state.update { it.copy(mySkills = s) } }
        repo.analyseSkills().onSuccess { g -> _state.update { it.copy(gapAnalysis = g) } }
        repo.getJobs().onSuccess { (list, offline) ->
            _state.update { it.copy(jobs = list, isOfflineJobs = offline) }
        }
        repo.getSubscriptionStatus().onSuccess { st -> _state.update { it.copy(subscriptionStatus = st) } }
        repo.getNotificationPrefs().onSuccess { p -> _state.update { it.copy(notificationPrefs = p) } }
        _state.update { it.copy(isLoading = false) }
    }

    fun selectCareerRole(roleId: String) = viewModelScope.launch {
        _state.update { it.copy(isLoading = true) }
        repo.updateMe(UserUpdateRequest(targetRoleId = roleId))
            .onSuccess { me ->
                _state.update { it.copy(me = me, infoMessage = "Target role updated!") }
                repo.analyseSkills(roleId).onSuccess { g -> _state.update { it.copy(gapAnalysis = g) } }
            }
            .onFailure { e -> _state.update { it.copy(error = e.message) } }
        _state.update { it.copy(isLoading = false) }
    }

    fun updateProfile(education: String, weeklyHours: Int, workMode: String, empType: String, budget: Double) =
        viewModelScope.launch {
            repo.updateMe(
                UserUpdateRequest(
                    education = education,
                    weeklyHours = weeklyHours,
                    workMode = workMode,
                    employmentType = empType,
                    learningBudget = budget
                )
            ).onSuccess { me ->
                _state.update { it.copy(me = me, infoMessage = "Profile saved!") }
            }.onFailure { e -> _state.update { it.copy(error = e.message) } }
        }

    fun saveManualSkills(skillMap: Map<String, Int>) = viewModelScope.launch {
        val items = skillMap.map { (id, prof) -> UserSkillUpsert(id, prof, "manual") }
        repo.saveSkills(items).onSuccess { saved ->
            _state.update { it.copy(mySkills = saved, infoMessage = "Skills updated!") }
            repo.analyseSkills().onSuccess { g -> _state.update { it.copy(gapAnalysis = g) } }
        }.onFailure { e -> _state.update { it.copy(error = e.message) } }
    }

    fun uploadResume(bytes: ByteArray, filename: String, mimeType: String, consent: Boolean) = viewModelScope.launch {
        _state.update { it.copy(isLoading = true, error = null) }
        repo.uploadResume(bytes, filename, mimeType, consent)
            .onSuccess { res ->
                _state.update { it.copy(isLoading = false, lastResume = res, infoMessage = "Resume parsed! Review & confirm skills below.") }
            }
            .onFailure { e -> _state.update { it.copy(isLoading = false, error = e.message ?: "Resume upload failed") } }
    }

    fun confirmExtractedSkills(resumeId: String, skills: List<Map<String, Any>>) = viewModelScope.launch {
        repo.confirmResumeSkills(resumeId, skills)
            .onSuccess { msg ->
                _state.update { it.copy(infoMessage = msg.message, lastResume = null) }
                loadDashboard()
            }
            .onFailure { e -> _state.update { it.copy(error = e.message) } }
    }

    fun searchJobs(query: String?, employmentType: String?, isRemote: Boolean?) = viewModelScope.launch {
        _state.update { it.copy(isLoading = true) }
        repo.getJobs(query, employmentType, isRemote)
            .onSuccess { (list, offline) -> _state.update { it.copy(jobs = list, isOfflineJobs = offline, isLoading = false) } }
            .onFailure { e -> _state.update { it.copy(isLoading = false, error = e.message) } }
    }

    fun loadJobMatch(jobId: String) = viewModelScope.launch {
        _state.update { it.copy(selectedJobMatch = null, error = null) }
        repo.getJobMatch(jobId)
            .onSuccess { m -> _state.update { it.copy(selectedJobMatch = m) } }
            .onFailure { e -> _state.update { it.copy(error = "Premium required for detailed job-match analysis (${e.message}).") } }
    }

    fun loadPremiumLearning(freeOnly: Boolean? = null) = viewModelScope.launch {
        repo.getCourses(freeOnly).onSuccess { c -> _state.update { it.copy(courses = c) } }
        repo.getRoadmap().onSuccess { r -> _state.update { it.copy(roadmap = r) } }
        repo.getAssessments().onSuccess { a -> _state.update { it.copy(assessments = a) } }
    }

    fun loadYouTube(skill: String) = viewModelScope.launch {
        repo.getYouTube(skill).onSuccess { yt -> _state.update { it.copy(youtubeResults = yt) } }
            .onFailure { e -> _state.update { it.copy(error = e.message) } }
    }

    fun generateRoadmap() = viewModelScope.launch {
        _state.update { it.copy(isLoading = true) }
        repo.generateRoadmap(_state.value.me?.profile?.weeklyHours)
            .onSuccess { r -> _state.update { it.copy(roadmap = r, isLoading = false, infoMessage = "Adaptive roadmap generated!") } }
            .onFailure { e -> _state.update { it.copy(isLoading = false, error = e.message) } }
    }

    fun updateTaskStatus(taskId: String, status: String) = viewModelScope.launch {
        repo.updateTask(taskId, status).onSuccess {
            repo.getRoadmap().onSuccess { r -> _state.update { it.copy(roadmap = r) } }
            repo.analyseSkills().onSuccess { g -> _state.update { it.copy(gapAnalysis = g) } }
        }
    }

    fun openAssessment(id: String) = viewModelScope.launch {
        repo.getAssessmentDetail(id).onSuccess { a ->
            _state.update { it.copy(activeAssessment = a, lastAssessmentResult = null) }
        }
    }

    fun submitAssessment(id: String, answers: Map<String, String>) = viewModelScope.launch {
        repo.submitAssessment(id, answers).onSuccess { res ->
            _state.update { it.copy(lastAssessmentResult = res, activeAssessment = null) }
            loadDashboard()
            loadPremiumLearning()
        }
    }

    fun runSimulator(skillIds: List<String>) = viewModelScope.launch {
        if (skillIds.isEmpty()) return@launch
        repo.simulate(skillIds)
            .onSuccess { res -> _state.update { it.copy(simulationResult = res) } }
            .onFailure { e -> _state.update { it.copy(error = e.message) } }
    }

    fun upgradeSandbox(planCode: String) = viewModelScope.launch {
        _state.update { it.copy(isLoading = true) }
        repo.verifySandboxSubscription(planCode)
            .onSuccess { st ->
                _state.update { it.copy(isLoading = false, subscriptionStatus = st, infoMessage = "${st.planName} unlocked (Sandbox test mode — no real payment charged).") }
                loadDashboard()
                loadPremiumLearning()
            }
            .onFailure { e -> _state.update { it.copy(isLoading = false, error = e.message) } }
    }

    fun updateNotificationPrefs(prefs: NotificationPrefsDto) = viewModelScope.launch {
        repo.updateNotificationPrefs(prefs).onSuccess { updated ->
            _state.update { it.copy(notificationPrefs = updated, infoMessage = "Notification preferences saved.") }
        }
    }

    fun deleteAccount(onDone: () -> Unit) = viewModelScope.launch {
        repo.deleteMe().onSuccess {
            _state.update { AppUiState(isCheckingSession = false, onboardingDone = true, darkMode = it.darkMode) }
            onDone()
        }
    }
}
