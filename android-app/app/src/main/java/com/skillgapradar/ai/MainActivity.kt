package com.skillgapradar.ai

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import com.skillgapradar.ai.core.theme.SkillGapRadarTheme
import com.skillgapradar.ai.feature.SkillGapViewModel
import com.skillgapradar.ai.feature.auth.*
import com.skillgapradar.ai.feature.jobs.JobsScreen
import com.skillgapradar.ai.feature.learning.LearningHubScreen
import com.skillgapradar.ai.feature.skills.HomeDashboardScreen
import com.skillgapradar.ai.feature.skills.SkillsHubScreen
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

private data class BottomTab(val route: String, val label: String, val icon: androidx.compose.ui.graphics.vector.ImageVector)

@Composable
private fun SkillGapNavRoot(vm: SkillGapViewModel, state: com.skillgapradar.ai.feature.AppUiState) {
    val navController = rememberNavController()
    val backStack by navController.currentBackStackEntryAsState()
    val currentRoute = backStack?.destination?.route
    val snackbarHostState = remember { SnackbarHostState() }

    LaunchedEffect(state.infoMessage, state.error) {
        val msg = state.infoMessage ?: state.error
        if (!msg.isNullOrBlank()) {
            snackbarHostState.showSnackbar(msg)
            vm.clearMessages()
        }
    }

    val bottomTabs = listOf(
        BottomTab("home", "Home", Icons.Default.Home),
        BottomTab("skills", "Skills", Icons.Default.Analytics),
        BottomTab("jobs", "Jobs", Icons.Default.Work),
        BottomTab("learning", "Learning", Icons.Default.School),
        BottomTab("profile", "Profile", Icons.Default.Person)
    )
    val showBottomBar = currentRoute in bottomTabs.map { it.route }

    Scaffold(
        snackbarHost = { SnackbarHost(snackbarHostState) },
        bottomBar = {
            if (showBottomBar) {
                NavigationBar {
                    bottomTabs.forEach { tab ->
                        NavigationBarItem(
                            selected = currentRoute == tab.route,
                            onClick = {
                                navController.navigate(tab.route) {
                                    popUpTo("home") { saveState = true }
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
                SplashScreen {
                    val dest = when {
                        state.isAuthenticated -> "home"
                        state.onboardingDone -> "login"
                        else -> "onboarding"
                    }
                    navController.navigate(dest) { popUpTo("splash") { inclusive = true } }
                }
            }
            composable("onboarding") {
                OnboardingScreen {
                    vm.completeOnboarding()
                    navController.navigate("login") { popUpTo("onboarding") { inclusive = true } }
                }
            }
            composable("login") {
                LoginScreen(
                    isLoading = state.isLoading,
                    error = state.error,
                    onLogin = { e, p -> vm.login(e, p) { navController.navigate("home") { popUpTo("login") { inclusive = true } } } },
                    onNavigateRegister = { navController.navigate("register") },
                    onNavigateForgot = { navController.navigate("forgot") }
                )
            }
            composable("register") {
                RegisterScreen(
                    isLoading = state.isLoading,
                    error = state.error,
                    onRegister = { n, e, p, c ->
                        vm.register(n, e, p, c) { _ ->
                            navController.navigate("skills") { popUpTo("login") { inclusive = true } }
                        }
                    },
                    onNavigateLogin = { navController.popBackStack() }
                )
            }
            composable("forgot") {
                ForgotPasswordScreen(
                    message = state.infoMessage,
                    onSend = { vm.forgotPassword(it) },
                    onBack = { navController.popBackStack() }
                )
            }
            composable("home") {
                HomeDashboardScreen(
                    state = state,
                    onRefresh = { vm.loadDashboard() },
                    onOpenSkills = { navController.navigate("skills") },
                    onOpenJobs = { navController.navigate("jobs") },
                    onOpenResume = { navController.navigate("skills") },
                    onOpenUpgrade = { navController.navigate("plans") }
                )
            }
            composable("skills") {
                SkillsHubScreen(
                    state = state,
                    onSelectRole = { vm.selectCareerRole(it) },
                    onSaveSkills = { vm.saveManualSkills(it) },
                    onUploadResume = { b, n, m, c -> vm.uploadResume(b, n, m, c) },
                    onConfirmResume = { id, list -> vm.confirmExtractedSkills(id, list) }
                )
            }
            composable("jobs") {
                JobsScreen(
                    state = state,
                    onSearch = { q, t, r -> vm.searchJobs(q, t, r) },
                    onInspectMatch = { vm.loadJobMatch(it) },
                    onOpenUpgrade = { navController.navigate("plans") }
                )
            }
            composable("learning") {
                LearningHubScreen(
                    state = state,
                    onLoadPremium = { vm.loadPremiumLearning(it) },
                    onLoadYouTube = { vm.loadYouTube(it) },
                    onGenerateRoadmap = { vm.generateRoadmap() },
                    onUpdateTask = { id, st -> vm.updateTaskStatus(id, st) },
                    onOpenAssessment = { vm.openAssessment(it) },
                    onSubmitAssessment = { id, ans -> vm.submitAssessment(id, ans) },
                    onSimulate = { vm.runSimulator(it) },
                    onOpenUpgrade = { navController.navigate("plans") }
                )
            }
            composable("profile") {
                ProfileAndSettingsScreen(
                    state = state,
                    onOpenPlans = { navController.navigate("plans") },
                    onToggleDarkMode = { vm.toggleDarkMode() },
                    onUpdatePrefs = { vm.updateNotificationPrefs(it) },
                    onLogout = { vm.logout { navController.navigate("login") { popUpTo(0) } } },
                    onDeleteAccount = { vm.deleteAccount { navController.navigate("login") { popUpTo(0) } } }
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
