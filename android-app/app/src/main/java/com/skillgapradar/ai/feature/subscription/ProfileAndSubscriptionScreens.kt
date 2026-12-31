package com.skillgapradar.ai.feature.subscription

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.skillgapradar.ai.core.theme.*
import com.skillgapradar.ai.core.ui.StatusBadge
import com.skillgapradar.ai.data.model.NotificationPrefsDto
import com.skillgapradar.ai.feature.AppUiState

@Composable
fun ProfileAndSettingsScreen(
    state: AppUiState,
    onOpenPlans: () -> Unit,
    onToggleDarkMode: () -> Unit,
    onUpdatePrefs: (NotificationPrefsDto) -> Unit,
    onLogout: () -> Unit,
    onDeleteAccount: () -> Unit
) {
    var confirmDelete by remember { mutableStateOf(false) }
    val user = state.me?.user
    val prefs = state.notificationPrefs

    LazyColumn(
        Modifier.fillMaxSize().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        item {
            Card(shape = RoundedCornerShape(16.dp), colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant)) {
                Column(Modifier.padding(16.dp)) {
                    Text(user?.fullName ?: "Learner", style = MaterialTheme.typography.headlineMedium)
                    Text(user?.email ?: "", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Spacer(Modifier.height(8.dp))
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        StatusBadge(
                            if (user?.isPremium == true) "Premium (${state.subscriptionStatus?.planName ?: "Active"})" else "Free Plan",
                            if (user?.isPremium == true) StatusVerifiedGreen else AccentBlue
                        )
                        StatusBadge(
                            if (user?.isVerified == true) "Verified Email" else "Unverified",
                            if (user?.isVerified == true) StatusVerifiedGreen else StatusImproveAmber
                        )
                    }
                    Spacer(Modifier.height(10.dp))
                    Button(onClick = onOpenPlans, modifier = Modifier.fillMaxWidth()) {
                        Icon(Icons.Default.WorkspacePremium, null)
                        Spacer(Modifier.width(6.dp))
                        Text(if (user?.isPremium == true) "Manage Subscription" else "Upgrade to Premium")
                    }
                }
            }
        }

        item {
            Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant)) {
                Row(Modifier.fillMaxWidth().padding(16.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    Text("Dark Mode", style = MaterialTheme.typography.titleMedium)
                    Switch(checked = state.darkMode, onCheckedChange = { onToggleDarkMode() })
                }
            }
        }

        item {
            Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant)) {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text("Notification Categories", style = MaterialTheme.typography.titleMedium)
                    PrefRow("Job Alerts", prefs.jobAlerts) { onUpdatePrefs(prefs.copy(jobAlerts = it)) }
                    PrefRow("Learning Reminders", prefs.learningReminders) { onUpdatePrefs(prefs.copy(learningReminders = it)) }
                    PrefRow("Assessments", prefs.assessmentReminders) { onUpdatePrefs(prefs.copy(assessmentReminders = it)) }
                    PrefRow("Weekly Summary", prefs.weeklySummary) { onUpdatePrefs(prefs.copy(weeklySummary = it)) }
                }
            }
        }

        item {
            OutlinedButton(onClick = onLogout, modifier = Modifier.fillMaxWidth()) {
                Icon(Icons.Default.Logout, null)
                Spacer(Modifier.width(6.dp))
                Text("Sign Out")
            }
        }
        item {
            TextButton(onClick = { confirmDelete = true }, modifier = Modifier.fillMaxWidth()) {
                Text("Delete Account & All Data", color = StatusCriticalRed)
            }
        }
    }

    if (confirmDelete) {
        AlertDialog(
            onDismissRequest = { confirmDelete = false },
            title = { Text("Delete Account?") },
            text = { Text("This permanently deletes your profile, skills, uploaded resumes, roadmap progress, and assessment history.") },
            confirmButton = {
                TextButton(onClick = { confirmDelete = false; onDeleteAccount() }) {
                    Text("Delete", color = StatusCriticalRed)
                }
            },
            dismissButton = { TextButton(onClick = { confirmDelete = false }) { Text("Cancel") } }
        )
    }
}

@Composable
private fun PrefRow(label: String, checked: Boolean, onChange: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
        Text(label, style = MaterialTheme.typography.bodyLarge)
        Switch(checked = checked, onCheckedChange = onChange)
    }
}

@Composable
fun SubscriptionPlansScreen(
    state: AppUiState,
    onUpgradeSandbox: (String) -> Unit,
    onBack: () -> Unit
) {
    Column(Modifier.fillMaxSize().padding(16.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            IconButton(onClick = onBack) { Icon(Icons.Default.ArrowBack, contentDescription = "Back") }
            Text("Subscription Plans", style = MaterialTheme.typography.headlineMedium)
        }
        Text(
            "Development Sandbox Mode active — zero real money is charged during testing. Production builds verify purchases via Google Play Billing on the backend.",
            style = MaterialTheme.typography.bodyMedium,
            color = StatusImproveAmber
        )
        Spacer(Modifier.height(12.dp))
        LazyColumn(verticalArrangement = Arrangement.spacedBy(12.dp)) {
            items(state.plans, key = { it.id }) { plan ->
                val isCurrent = state.subscriptionStatus?.planCode == plan.code
                Card(
                    shape = RoundedCornerShape(16.dp),
                    colors = CardDefaults.cardColors(
                        containerColor = if (plan.code == "premium_annual") AccentViolet.copy(alpha = 0.16f) else MaterialTheme.colorScheme.surfaceVariant
                    ),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Column(Modifier.padding(18.dp)) {
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                            Text(plan.name, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                            Text(
                                if (plan.price == 0.0) "Free" else "₹${plan.price.toInt()}/${if (plan.billingPeriod == "annual") "yr" else "mo"}",
                                style = MaterialTheme.typography.titleMedium,
                                color = AccentBlue
                            )
                        }
                        Spacer(Modifier.height(4.dp))
                        Text(plan.description, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Spacer(Modifier.height(8.dp))
                        plan.features.forEach { f ->
                            Text("✓ $f", style = MaterialTheme.typography.bodyMedium)
                        }
                        Spacer(Modifier.height(12.dp))
                        if (plan.code != "free" && !isCurrent) {
                            Button(
                                onClick = { onUpgradeSandbox(plan.code) },
                                enabled = !state.isLoading,
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Text("Activate ${plan.name} (Sandbox)")
                            }
                        } else if (isCurrent) {
                            StatusBadge("Current Active Plan", StatusVerifiedGreen)
                        }
                    }
                }
            }
        }
    }
}
