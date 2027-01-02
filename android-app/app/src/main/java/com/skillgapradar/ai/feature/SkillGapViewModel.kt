package com.skillgapradar.ai.feature

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.skillgapradar.ai.core.storage.SavedOnboardingPrefs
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

enum class OtpAuthStep { REQUEST_EMAIL, ENTER_OTP, EXISTING_PASSWORD, NEW_REGISTER }

data class AppUiState(
    val isCheckingSession: Boolean = true,
    val isAuthenticated: Boolean = false,
    val onboardingPrefs: SavedOnboardingPrefs = SavedOnboardingPrefs(),
    val isLoading: Boolean = false,
    val darkMode: Boolean = false,
    val error: String? = null,
    val authError: String? = null,
    val infoMessage: String? = null,
    val isOfflineJobs: Boolean = false,
    // Auth OTP state (for post-preferences new users)
    val otpStep: OtpAuthStep = OtpAuthStep.REQUEST_EMAIL,
    val otpEmail: String = "",
    val otpVerifiedToken: String? = null,
    val otpEmailExists: Boolean = false,
    // Firebase Auth (₹0 real-time email verification for ALL users — zero SMTP/domain needed)
    val firebaseConfig: FirebaseConfigDto = FirebaseConfigDto(),
    val fbPendingToken: String? = null,
    val fbPendingName: String = "",
    val fbPendingEmail: String = "",
    val fbEmailSent: Boolean = false,
    // Authenticated User
    val me: UserMeResponse? = null,
    val careers: List<CareerRoleDto> = emptyList(),
    val allSkills: List<SkillDto> = emptyList(),
    val mySkills: List<UserSkillDto> = emptyList(),
    val lastResume: ResumeDto? = null,
    val lastJdAnalysis: AnalyseDescriptionResponse? = null,
    // Live Jobs
    val overview: PublicOverviewDto? = null,
    val publicJobs: List<PublicJobItemDto> = emptyList(),
    val selectedJobDetail: JobListingDto? = null,
    val selectedJobMatch: JobMatchDetailDto? = null,
    // Learning / Roadmap / Assessments / Simulator
    val courses: List<LearningResourceDto> = emptyList(),
    val youtubeResults: YouTubeResponseDto? = null,
    val roadmap: RoadmapDto? = null,
    val assessments: List<AssessmentSummaryDto> = emptyList(),
    val activeAssessment: AssessmentDetailDto? = null,
    val lastAssessmentResult: AssessmentResultDto? = null,
    val simulationResult: SimulatorResponseDto? = null,
    // Subscriptions & Notifications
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
            val prefs = sessionStore.getOnboardingPrefs()
            _state.update {
                it.copy(
                    isCheckingSession = false,
                    isAuthenticated = !token.isNullOrBlank(),
                    onboardingPrefs = prefs
                )
            }
            loadCatalogues()
            if (!token.isNullOrBlank()) {
                refreshSignedInData()
            }
        }
        viewModelScope.launch {
            sessionStore.onboardingPrefsFlow.collect { prefs ->
                _state.update { it.copy(onboardingPrefs = prefs) }
            }
        }
        viewModelScope.launch {
            sessionStore.darkModeFlow.collect { dark ->
                _state.update { it.copy(darkMode = dark) }
            }
        }
    }

    fun clearMessages() = _state.update { it.copy(error = null, infoMessage = null) }
    fun clearAuthError() = _state.update { it.copy(authError = null) }
    fun clearJobModal() = _state.update { it.copy(selectedJobDetail = null, selectedJobMatch = null) }
    fun toggleDarkMode() = viewModelScope.launch { sessionStore.setDarkMode(!_state.value.darkMode) }

    fun loadCatalogues() = viewModelScope.launch {
        repo.getFirebaseConfig().onSuccess { cfg -> _state.update { it.copy(firebaseConfig = cfg) } }
        repo.getCareers().onSuccess { list -> _state.update { it.copy(careers = list) } }
        repo.getSkills().onSuccess { list -> _state.update { it.copy(allSkills = list) } }
        repo.getPlans().onSuccess { list -> _state.update { it.copy(plans = list) } }
    }

    fun ensureFirebaseConfigLoaded() = viewModelScope.launch {
        if (!_state.value.firebaseConfig.enabled) {
            repo.getFirebaseConfig().onSuccess { cfg -> _state.update { it.copy(firebaseConfig = cfg) } }
        }
    }

    fun saveOnboardingAndProceed(prefs: SavedOnboardingPrefs, onDone: () -> Unit) = viewModelScope.launch {
        val updated = prefs.copy(done = true)
        repo.saveOnboardingPrefs(updated)
        _state.update { it.copy(onboardingPrefs = updated) }
        resetOtpFlow()
        if (_state.value.isAuthenticated) {
            repo.syncPrefsToBackend()
            refreshSignedInData()
        }
        onDone()
    }

    fun skipOnboarding(onDone: () -> Unit) = viewModelScope.launch {
        val updated = _state.value.onboardingPrefs.copy(done = true)
        repo.saveOnboardingPrefs(updated)
        _state.update { it.copy(onboardingPrefs = updated) }
        onDone()
    }

    // ---- Direct Login (no OTP required for returning users) ----
    fun loginDirect(identifier: String, password: String, onSuccess: () -> Unit) = viewModelScope.launch {
        _state.update { it.copy(isLoading = true, authError = null) }
        repo.login(identifier, password, otpToken = null)
            .onSuccess { me ->
                val donePrefs = _state.value.onboardingPrefs.copy(done = true)
                repo.saveOnboardingPrefs(donePrefs)
                _state.update { it.copy(isLoading = false, isAuthenticated = true, onboardingPrefs = donePrefs, me = me, authError = null) }
                refreshSignedInData()
                onSuccess()
            }
            .onFailure { e ->
                _state.update { it.copy(isLoading = false, authError = e.message ?: "Sign in failed.") }
            }
    }

    // ---- Firebase Auth (real-time Google-delivered verification link for ANY user!) ----
    fun firebaseStartSignup(fullName: String, email: String, password: String, onVerifiedImmediately: () -> Unit) =
        viewModelScope.launch {
            val apiKey = _state.value.firebaseConfig.apiKey
            if (apiKey.isBlank()) {
                _state.update { it.copy(authError = "Firebase Auth is not configured on the server yet.") }
                return@launch
            }
            _state.update { it.copy(isLoading = true, authError = null, fbPendingName = fullName.trim(), fbPendingEmail = email.trim()) }
            repo.firebaseStartVerification(apiKey, email, password)
                .onSuccess { session ->
                    if (session.emailVerified) {
                        repo.exchangeFirebaseToken(session.idToken, fullName)
                            .onSuccess { me ->
                                val donePrefs = _state.value.onboardingPrefs.copy(done = true)
                                repo.saveOnboardingPrefs(donePrefs)
                                _state.update { it.copy(isLoading = false, isAuthenticated = true, onboardingPrefs = donePrefs, me = me, authError = null) }
                                refreshSignedInData()
                                onVerifiedImmediately()
                            }
                            .onFailure { e -> _state.update { it.copy(isLoading = false, authError = e.message) } }
                    } else {
                        _state.update {
                            it.copy(
                                isLoading = false,
                                fbPendingToken = session.idToken,
                                fbEmailSent = true,
                                infoMessage = "Verification link sent to ${email.trim()}! Check your inbox (and Spam)."
                            )
                        }
                    }
                }
                .onFailure { e ->
                    _state.update { it.copy(isLoading = false, authError = e.message ?: "Could not send verification email.") }
                }
        }

    fun firebaseConfirmVerified(onSuccess: () -> Unit) = viewModelScope.launch {
        val st = _state.value
        val apiKey = st.firebaseConfig.apiKey
        val idToken = st.fbPendingToken
        if (apiKey.isBlank() || idToken.isNullOrBlank()) {
            _state.update { it.copy(authError = "Please enter your email and password above first.") }
            return@launch
        }
        _state.update { it.copy(isLoading = true, authError = null) }
        repo.firebaseCheckVerified(apiKey, idToken)
            .onSuccess { verified ->
                if (!verified) {
                    _state.update {
                        it.copy(
                            isLoading = false,
                            authError = "Email is not verified yet. Open your inbox (check Spam too), click the verification link, then tap again."
                        )
                    }
                } else {
                    repo.exchangeFirebaseToken(idToken, st.fbPendingName)
                        .onSuccess { me ->
                            val donePrefs = _state.value.onboardingPrefs.copy(done = true)
                            repo.saveOnboardingPrefs(donePrefs)
                            _state.update {
                                it.copy(
                                    isLoading = false,
                                    isAuthenticated = true,
                                    onboardingPrefs = donePrefs,
                                    me = me,
                                    fbEmailSent = false,
                                    fbPendingToken = null,
                                    authError = null
                                )
                            }
                            refreshSignedInData()
                            onSuccess()
                        }
                        .onFailure { e -> _state.update { it.copy(isLoading = false, authError = e.message) } }
                }
            }
            .onFailure { e -> _state.update { it.copy(isLoading = false, authError = e.message) } }
    }

    // ---- Post-Preferences OTP Flow ----
    fun resetOtpFlow() = _state.update {
        it.copy(otpStep = OtpAuthStep.REQUEST_EMAIL, otpVerifiedToken = null, fbEmailSent = false, fbPendingToken = null, authError = null)
    }

    fun requestOtp(email: String) = viewModelScope.launch {
        _state.update { it.copy(isLoading = true, authError = null, otpEmail = email.trim()) }
        repo.requestOtp(email)
            .onSuccess { res ->
                _state.update {
                    it.copy(
                        isLoading = false,
                        otpStep = OtpAuthStep.ENTER_OTP,
                        otpEmailExists = res.emailExists,
                        infoMessage = res.message
                    )
                }
            }
            .onFailure { e ->
                _state.update { it.copy(isLoading = false, authError = e.message ?: "Could not send OTP.") }
            }
    }

    fun verifyOtp(otp: String) = viewModelScope.launch {
        val email = _state.value.otpEmail
        _state.update { it.copy(isLoading = true, authError = null) }
        repo.verifyOtp(email, otp)
            .onSuccess { res ->
                _state.update {
                    it.copy(
                        isLoading = false,
                        otpVerifiedToken = res.otpVerifiedToken,
                        otpEmailExists = res.emailExists,
                        otpStep = if (res.emailExists) OtpAuthStep.EXISTING_PASSWORD else OtpAuthStep.NEW_REGISTER
                    )
                }
            }
            .onFailure { e ->
                _state.update { it.copy(isLoading = false, authError = e.message ?: "Invalid OTP code.") }
            }
    }

    fun completeOtpLogin(password: String, onSuccess: () -> Unit) = viewModelScope.launch {
        val st = _state.value
        _state.update { it.copy(isLoading = true, authError = null) }
        repo.login(st.otpEmail, password, st.otpVerifiedToken)
            .onSuccess { me ->
                val donePrefs = _state.value.onboardingPrefs.copy(done = true)
                repo.saveOnboardingPrefs(donePrefs)
                _state.update { it.copy(isLoading = false, isAuthenticated = true, onboardingPrefs = donePrefs, me = me, authError = null) }
                refreshSignedInData()
                onSuccess()
            }
            .onFailure { e ->
                _state.update { it.copy(isLoading = false, authError = e.message ?: "Login failed.") }
            }
    }

    fun completeOtpRegister(fullName: String, password: String, confirm: String, onSuccess: () -> Unit) =
        viewModelScope.launch {
            if (password != confirm) {
                _state.update { it.copy(authError = "Passwords do not match.") }
                return@launch
            }
            val st = _state.value
            _state.update { it.copy(isLoading = true, authError = null) }
            repo.register(fullName, st.otpEmail, password, confirm, st.otpVerifiedToken)
                .onSuccess { me ->
                    val donePrefs = _state.value.onboardingPrefs.copy(done = true)
                    repo.saveOnboardingPrefs(donePrefs)
                    _state.update { it.copy(isLoading = false, isAuthenticated = true, onboardingPrefs = donePrefs, me = me, authError = null) }
                    refreshSignedInData()
                    onSuccess()
                }
                .onFailure { e ->
                    _state.update { it.copy(isLoading = false, authError = e.message ?: "Registration failed.") }
                }
        }

    fun forgotPassword(email: String) = viewModelScope.launch {
        _state.update { it.copy(isLoading = true, authError = null) }
        repo.forgotPassword(email)
            .onSuccess { res -> _state.update { it.copy(isLoading = false, infoMessage = res.message) } }
            .onFailure { e -> _state.update { it.copy(isLoading = false, authError = e.message) } }
    }

    fun logout(onDone: () -> Unit) = viewModelScope.launch {
        repo.logout()
        _state.update {
            AppUiState(
                isCheckingSession = false,
                onboardingPrefs = it.onboardingPrefs,
                darkMode = it.darkMode,
                careers = it.careers,
                allSkills = it.allSkills,
                plans = it.plans
            )
        }
        onDone()
    }

    // ---- Authenticated Data Loading ----
    fun refreshSignedInData() = viewModelScope.launch {
        _state.update { it.copy(isLoading = true, error = null) }
        repo.getMe()
            .onSuccess { me -> _state.update { it.copy(me = me) } }
            .onFailure { e ->
                if (e.message?.contains("401") == true || e.message?.contains("expired", ignoreCase = true) == true) {
                    logout {}
                    return@launch
                }
            }
        repo.getMySkills().onSuccess { s -> _state.update { it.copy(mySkills = s) } }
        repo.getPublicOverview(false).onSuccess { o -> _state.update { it.copy(overview = o) } }
        repo.getPublicJobs().onSuccess { (items, offline) ->
            _state.update { it.copy(publicJobs = items, isOfflineJobs = offline) }
        }
        repo.getSubscriptionStatus().onSuccess { st -> _state.update { it.copy(subscriptionStatus = st) } }
        repo.getNotificationPrefs().onSuccess { p -> _state.update { it.copy(notificationPrefs = p) } }
        if (_state.value.me?.user?.isPremium == true) {
            loadLearningData()
        }
        _state.update { it.copy(isLoading = false) }
    }

    fun searchPublicJobs(
        query: String?,
        employmentType: String?,
        isRemote: Boolean?,
        verifiedOnly: Boolean,
        refresh: Boolean = false
    ) = viewModelScope.launch {
        _state.update { it.copy(isLoading = true, error = null) }
        repo.getPublicJobs(query?.ifBlank { null }, employmentType?.ifBlank { null }, isRemote, verifiedOnly, refresh)
            .onSuccess { (list, offline) ->
                _state.update { it.copy(publicJobs = list, isOfflineJobs = offline, isLoading = false) }
                if (refresh) repo.getPublicOverview(false).onSuccess { o -> _state.update { it.copy(overview = o) } }
            }
            .onFailure { e -> _state.update { it.copy(isLoading = false, error = e.message) } }
    }

    fun openJobDetail(jobId: String) = viewModelScope.launch {
        _state.update { it.copy(selectedJobDetail = null, selectedJobMatch = null) }
        repo.getJobDetail(jobId)
            .onSuccess { detail ->
                _state.update { it.copy(selectedJobDetail = detail) }
                if (_state.value.me?.user?.isPremium == true) {
                    repo.getJobMatch(jobId).onSuccess { m -> _state.update { it.copy(selectedJobMatch = m) } }
                }
            }
            .onFailure { e -> _state.update { it.copy(error = e.message) } }
    }

    // ---- Real-Time Job Description Analyzer ----
    fun analyseDescription(title: String, description: String, onDone: () -> Unit = {}) = viewModelScope.launch {
        if (description.trim().length < 20) {
            _state.update { it.copy(error = "Please paste at least 20 characters of a job description.") }
            return@launch
        }
        _state.update { it.copy(isLoading = true, error = null) }
        repo.analyseDescription(title.ifBlank { "Target Position" }, description)
            .onSuccess { res ->
                _state.update { it.copy(isLoading = false, lastJdAnalysis = res, infoMessage = "Analysis complete! Personalised roadmap & assessments updated.") }
                if (_state.value.me?.user?.isPremium == true) loadLearningData()
                onDone()
            }
            .onFailure { e -> _state.update { it.copy(isLoading = false, error = e.message) } }
    }

    // ---- Resume & Skills ----
    fun uploadResume(bytes: ByteArray, filename: String, mimeType: String, consent: Boolean) = viewModelScope.launch {
        if (!consent) {
            _state.update { it.copy(error = "Please confirm consent before parsing your resume.") }
            return@launch
        }
        _state.update { it.copy(isLoading = true, error = null) }
        repo.uploadResume(bytes, filename, mimeType, consent)
            .onSuccess { res ->
                _state.update { it.copy(isLoading = false, lastResume = res, infoMessage = "Resume parsed! Confirm extracted skills below.") }
            }
            .onFailure { e -> _state.update { it.copy(isLoading = false, error = e.message) } }
    }

    fun confirmExtractedSkills(resumeId: String, skills: List<Map<String, Any>>) = viewModelScope.launch {
        repo.confirmResumeSkills(resumeId, skills)
            .onSuccess { msg ->
                _state.update { it.copy(infoMessage = msg.message, lastResume = null) }
                refreshSignedInData()
            }
            .onFailure { e -> _state.update { it.copy(error = e.message) } }
    }

    fun addManualSkill(skillId: String, proficiency: Int) = viewModelScope.launch {
        repo.saveSkills(listOf(UserSkillUpsert(skillId, proficiency.coerceIn(10, 100), "manual")))
            .onSuccess { list -> _state.update { it.copy(mySkills = list, infoMessage = "Skill saved!") } }
            .onFailure { e -> _state.update { it.copy(error = e.message) } }
    }

    fun clearAllSkills() = viewModelScope.launch {
        val list = _state.value.mySkills
        list.forEach { repo.removeSkill(it.skillId) }
        _state.update { it.copy(mySkills = emptyList(), infoMessage = "Saved skills cleared.") }
    }

    // ---- Learning, Roadmap, Assessments & Simulator ----
    fun loadLearningData() = viewModelScope.launch {
        repo.getRoadmap().onSuccess { rm -> _state.update { it.copy(roadmap = rm) } }
        repo.getAssessments(activeOnly = true).onSuccess { list -> _state.update { it.copy(assessments = list) } }
        repo.getCourses().onSuccess { c -> _state.update { it.copy(courses = c) } }
    }

    fun loadYouTube(skill: String) = viewModelScope.launch {
        repo.getYouTube(skill).onSuccess { yt -> _state.update { it.copy(youtubeResults = yt) } }
            .onFailure { e -> _state.update { it.copy(error = e.message) } }
    }

    fun generateRoadmap() = viewModelScope.launch {
        _state.update { it.copy(isLoading = true) }
        repo.generateRoadmap(_state.value.me?.profile?.weeklyHours)
            .onSuccess { rm ->
                _state.update { it.copy(roadmap = rm, isLoading = false, infoMessage = "Roadmap generated!") }
                loadLearningData()
            }
            .onFailure { e -> _state.update { it.copy(isLoading = false, error = e.message) } }
    }

    fun clearRoadmap() = viewModelScope.launch {
        repo.clearRoadmap()
            .onSuccess {
                _state.update { it.copy(roadmap = null, lastJdAnalysis = null, assessments = emptyList(), simulationResult = null, infoMessage = "Active roadmap cleared.") }
            }
            .onFailure { e -> _state.update { it.copy(error = e.message) } }
    }

    fun completeTask(taskId: String) = viewModelScope.launch {
        repo.updateTask(taskId, "completed", 3.0)
            .onSuccess {
                _state.update { it.copy(infoMessage = "Task marked complete!") }
                loadLearningData()
            }
            .onFailure { e -> _state.update { it.copy(error = e.message) } }
    }

    fun openAssessment(id: String) = viewModelScope.launch {
        repo.getAssessmentDetail(id).onSuccess { a ->
            _state.update { it.copy(activeAssessment = a, lastAssessmentResult = null) }
        }
    }

    fun closeAssessmentModal() = _state.update { it.copy(activeAssessment = null, lastAssessmentResult = null) }

    fun submitAssessment(id: String, answers: Map<String, String>) = viewModelScope.launch {
        repo.submitAssessment(id, answers)
            .onSuccess { res ->
                _state.update { it.copy(lastAssessmentResult = res, activeAssessment = null) }
                refreshSignedInData()
            }
            .onFailure { e -> _state.update { it.copy(error = e.message) } }
    }

    fun runSimulator(skillIds: List<String>) = viewModelScope.launch {
        if (skillIds.isEmpty()) {
            _state.update { it.copy(error = "Select at least one skill to simulate.") }
            return@launch
        }
        repo.simulate(skillIds)
            .onSuccess { res -> _state.update { it.copy(simulationResult = res) } }
            .onFailure { e -> _state.update { it.copy(error = e.message) } }
    }

    // ---- Subscriptions & Profile ----
    fun upgradeSandbox(planCode: String) = viewModelScope.launch {
        _state.update { it.copy(isLoading = true) }
        repo.verifySandboxSubscription(planCode)
            .onSuccess { st ->
                _state.update {
                    it.copy(isLoading = false, subscriptionStatus = st, infoMessage = "${st.planName} unlocked (Sandbox mode — ₹0 charged).")
                }
                refreshSignedInData()
            }
            .onFailure { e -> _state.update { it.copy(isLoading = false, error = e.message) } }
    }

    fun updateNotificationPrefs(prefs: NotificationPrefsDto) = viewModelScope.launch {
        repo.updateNotificationPrefs(prefs).onSuccess { updated ->
            _state.update { it.copy(notificationPrefs = updated, infoMessage = "Notification preferences saved.") }
        }
    }

    fun exportMyData() = viewModelScope.launch {
        repo.exportMyData()
            .onSuccess { _state.update { it.copy(infoMessage = "Your data export was retrieved securely.") } }
            .onFailure { e -> _state.update { it.copy(error = e.message) } }
    }

    fun deleteAccount(onDone: () -> Unit) = viewModelScope.launch {
        repo.deleteMe()
            .onSuccess {
                _state.update { AppUiState(isCheckingSession = false, darkMode = it.darkMode) }
                onDone()
            }
            .onFailure { e -> _state.update { it.copy(error = e.message) } }
    }
}
