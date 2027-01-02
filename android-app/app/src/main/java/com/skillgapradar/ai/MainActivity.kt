package com.skillgapradar.ai

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Description
import androidx.compose.material.icons.filled.Layers
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Work
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import com.skillgapradar.ai.core.theme.SkillGapRadarTheme
import com.skillgapradar.ai.feature.AppUiState
import com.skillgapradar.ai.feature.SkillGapViewModel
import com.skillgapradar.ai.feature.auth.*
import com.skillgapradar.ai.feature.jobs.JobsScreen
import com.skillgapradar.ai.feature.learning.LearningHubScreen
import com.skillgapradar.ai.feature.skills.AnalyzeDescriptionScreen
import com.skillgapradar.ai.feature.skills.ResumeAndSkillsScreen
import com.skillgapradar.ai.feature.subscription.ProfileAndSettingsScreen
import com.skillgapradar.ai.feature.subscription.SubscriptionPlansScreen
import dagger.hilt.android.AndroidEntryPoint

@AndroidEntryPoint
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            val vm: SkillGapViewModel = hiltViewModel()
            val state by vm.state.collectAsStateWithLifecycle()
            SkillGapRadarTheme(darkTheme = state.darkMode) {
                SkillGapNavRoot(vm = vm, state = state)
            }
        }
    }
}

private data class BottomTab(val route: String, val label: String, val icon: ImageVector)

@Composable
private fun SkillGapNavRoot(vm: SkillGapViewModel, state: AppUiState) {
    val navController = rememberNavController()
    val backStack by navController.currentBackStackEntryAsState()
    val currentRoute = backStack?.destination?.route
    val snackbarHostState = remember { SnackbarHostState() }
    var learningInitialTab by remember { mutableIntStateOf(0) }

    LaunchedEffect(state.infoMessage, state.error) {
        val msg = state.infoMessage ?: state.error
        if (!msg.isNullOrBlank()) {
            snackbarHostState.showSnackbar(msg)
            vm.clearMessages()
        }
    }

    val bottomTabs = listOf(
        BottomTab("jobs", "Jobs", Icons.Default.Work),
        BottomTab("analyze", "Analyze", Icons.Default.Search),
        BottomTab("resume", "Resume", Icons.Default.Description),
        BottomTab("roadmap", "Roadmap", Icons.Default.Layers),
        BottomTab("profile", "Profile", Icons.Default.Person)
    )
    val showBottomBar = state.isAuthenticated && currentRoute in bottomTabs.map { it.route }

    // Hard auth guard: never allow accessing Jobs/Analyze/Resume/Roadmap/Profile/Plans before login
    LaunchedEffect(state.isAuthenticated, currentRoute, state.isCheckingSession) {
        val protected = currentRoute in listOf("jobs", "analyze", "resume", "roadmap", "profile", "plans")
        if (!state.isCheckingSession && !state.isAuthenticated && protected) {
            navController.navigate("login") { popUpTo(0) { inclusive = true } }
        }
    }

    Scaffold(
        snackbarHost = { SnackbarHost(snackbarHostState) },
        bottomBar = {
            if (showBottomBar) {
                NavigationBar(
                    containerColor = MaterialTheme.colorScheme.surface,
                    tonalElevation = 0.dp
                ) {
                    bottomTabs.forEach { tab ->
                        NavigationBarItem(
                            selected = currentRoute == tab.route,
                            onClick = {
                                if (tab.route == "roadmap") learningInitialTab = 0
                                navController.navigate(tab.route) {
                                    popUpTo("jobs") { saveState = true }
                                    launchSingleTop = true
                                    restoreState = true
                                }
                            },
                            icon = { Icon(tab.icon, contentDescription = tab.label) },
                            label = { Text(tab.label) }
                        )
                    }
                }
            }
        }
    ) { padding ->
        NavHost(
            navController = navController,
            startDestination = "splash",
            modifier = Modifier.padding(padding)
        ) {
            composable("splash") {
                val latestState by rememberUpdatedState(state)
                SplashScreen(isReady = !latestState.isCheckingSession) {
                    val dest = when {
                        latestState.isAuthenticated -> "jobs"
                        latestState.onboardingPrefs.done -> "login"
                        else -> "onboarding"
                    }
                    navController.navigate(dest) { popUpTo("splash") { inclusive = true } }
                }
            }
            composable("onboarding") {
                OnboardingPreferencesScreen(
                    careers = state.careers,
                    skills = state.allSkills,
                    initialPrefs = state.onboardingPrefs,
                    onSkip = {
                        vm.skipOnboarding {
                            val target = if (state.isAuthenticated) "jobs" else "login"
                            navController.navigate(target) { popUpTo("onboarding") { inclusive = true } }
                        }
                    },
                    onFinish = { prefs ->
                        vm.saveOnboardingAndProceed(prefs) {
                            val target = if (state.isAuthenticated) "jobs" else "otp_auth"
                            navController.navigate(target) { popUpTo("onboarding") { inclusive = true } }
                        }
                    }
                )
            }
            composable("login") {
                DirectLoginScreen(
                    isLoading = state.isLoading,
                    authError = state.authError,
                    onLogin = { id, pw ->
                        vm.loginDirect(id, pw) {
                            navController.navigate("jobs") { popUpTo(0) { inclusive = true } }
                        }
                    },
                    onOpenPreferencesOtp = {
                        vm.clearAuthError()
                        navController.navigate("onboarding")
                    },
                    onSwitchToOtp = {
                        vm.resetOtpFlow()
                        navController.navigate("otp_auth")
                    },
                    onForgotPassword = {
                        vm.clearAuthError()
                        navController.navigate("forgot")
                    }
                )
            }
            composable("otp_auth") {
                LaunchedEffect(Unit) { vm.ensureFirebaseConfigLoaded() }
                OtpAuthScreen(
                    state = state,
                    onFirebaseSignup = { name, email, pw ->
                        vm.firebaseStartSignup(name, email, pw) {
                            navController.navigate("jobs") { popUpTo(0) { inclusive = true } }
                        }
                    },
                    onFirebaseConfirm = {
                        vm.firebaseConfirmVerified {
                            navController.navigate("jobs") { popUpTo(0) { inclusive = true } }
                        }
                    },
                    onRequestOtp = { vm.requestOtp(it) },
                    onVerifyOtp = { vm.verifyOtp(it) },
                    onCompleteExistingLogin = { pw ->
                        vm.completeOtpLogin(pw) {
                            navController.navigate("jobs") { popUpTo(0) { inclusive = true } }
                        }
                    },
                    onCompleteNewRegister = { name, pw, confirm ->
                        vm.completeOtpRegister(name, pw, confirm) {
                            navController.navigate("jobs") { popUpTo(0) { inclusive = true } }
                        }
                    },
                    onResetEmail = { vm.resetOtpFlow() },
                    onSwitchToDirectLogin = {
                        vm.clearAuthError()
                        navController.navigate("login") { popUpTo("otp_auth") { inclusive = true } }
                    },
                    onEditPreferences = {
                        vm.clearAuthError()
                        navController.navigate("onboarding")
                    }
                )
            }
            composable("forgot") {
                ForgotPasswordScreen(
                    message = state.infoMessage,
                    error = state.authError,
                    onSend = { vm.forgotPassword(it) },
                    onBack = { navController.popBackStack() }
                )
            }
            composable("jobs") {
                JobsScreen(
                    state = state,
                    onSearch = { q, t, r, v, refresh -> vm.searchPublicJobs(q, t, r, v, refresh) },
                    onOpenJobDetail = { vm.openJobDetail(it) },
                    onDismissJobModal = { vm.clearJobModal() },
                    onAnalyzeFromJob = { title, desc ->
                        vm.analyseDescription(title, desc) {
                            navController.navigate("analyze") { launchSingleTop = true }
                        }
                    },
                    onOpenAnalyze = { navController.navigate("analyze") { launchSingleTop = true } },
                    onOpenResume = { navController.navigate("resume") { launchSingleTop = true } },
                    onOpenProfile = { navController.navigate("profile") { launchSingleTop = true } },
                    onOpenUpgrade = { navController.navigate("plans") }
                )
            }
            composable("analyze") {
                AnalyzeDescriptionScreen(
                    state = state,
                    onAnalyze = { t, d -> vm.analyseDescription(t, d) },
                    onOpenRoadmap = {
                        learningInitialTab = 0
                        navController.navigate("roadmap") { launchSingleTop = true }
                    },
                    onOpenAssessments = {
                        learningInitialTab = 1
                        navController.navigate("roadmap") { launchSingleTop = true }
                    },
                    onOpenSimulator = {
                        learningInitialTab = 2
                        navController.navigate("roadmap") { launchSingleTop = true }
                    }
                )
            }
            composable("resume") {
                ResumeAndSkillsScreen(
                    state = state,
                    onUploadResume = { b, n, m, c -> vm.uploadResume(b, n, m, c) },
                    onConfirmResume = { id, list -> vm.confirmExtractedSkills(id, list) },
                    onAddSkill = { id, p -> vm.addManualSkill(id, p) },
                    onClearAllSkills = { vm.clearAllSkills() }
                )
            }
            composable("roadmap") {
                LearningHubScreen(
                    state = state,
                    initialTab = learningInitialTab,
                    onLoadData = { vm.loadLearningData() },
                    onGenerateRoadmap = { vm.generateRoadmap() },
                    onClearRoadmap = { vm.clearRoadmap() },
                    onCompleteTask = { vm.completeTask(it) },
                    onOpenAssessment = { vm.openAssessment(it) },
                    onSubmitAssessment = { id, ans -> vm.submitAssessment(id, ans) },
                    onDismissAssessmentModal = { vm.closeAssessmentModal() },
                    onSimulate = { vm.runSimulator(it) },
                    onOpenAnalyze = { navController.navigate("analyze") { launchSingleTop = true } },
                    onOpenUpgrade = { navController.navigate("plans") }
                )
            }
            composable("profile") {
                ProfileAndSettingsScreen(
                    state = state,
                    onEditPreferences = { navController.navigate("onboarding") },
                    onOpenPlans = { navController.navigate("plans") },
                    onExportData = { vm.exportMyData() },
                    onToggleDarkMode = { vm.toggleDarkMode() },
                    onUpdatePrefs = { vm.updateNotificationPrefs(it) },
                    onLogout = { vm.logout { navController.navigate("login") { popUpTo(0) { inclusive = true } } } },
                    onDeleteAccount = { vm.deleteAccount { navController.navigate("onboarding") { popUpTo(0) { inclusive = true } } } }
                )
            }
            composable("plans") {
                SubscriptionPlansScreen(
                    state = state,
                    onUpgradeSandbox = { vm.upgradeSandbox(it) },
                    onBack = { navController.popBackStack() }
                )
            }
        }
    }
}
