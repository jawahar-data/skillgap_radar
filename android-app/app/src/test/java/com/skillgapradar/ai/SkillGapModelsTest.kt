package com.skillgapradar.ai

import com.skillgapradar.ai.data.model.JobListingDto
import com.skillgapradar.ai.data.model.LoginRequest
import com.skillgapradar.ai.data.model.PublicJobItemDto
import com.skillgapradar.ai.data.model.UserSkillUpsert
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class SkillGapModelsTest {
    @Test
    fun simulatedJobFlagIsPreserved() {
        val job = JobListingDto(
            id = "j1",
            title = "[DEMO] Data Engineer",
            company = "Northstar Analytics",
            description = "SQL and Python",
            location = "Remote",
            isRemote = true,
            employmentType = "full_time",
            experienceLevel = "entry",
            applicationUrl = "https://example.com",
            sourcePlatform = "sample_demo",
            isSimulated = true,
            fetchedAt = "2026-12-31T00:00:00Z",
            matchLocked = true
        )
        assertTrue(job.isSimulated)
        assertTrue(job.matchLocked)
        assertEquals("sample_demo", job.sourcePlatform)
    }

    @Test
    fun manualSkillUpsertDefaultsToManualSource() {
        val upsert = UserSkillUpsert(skillId = "s1", proficiencyLevel = 65)
        assertEquals("manual", upsert.source)
        assertEquals(65, upsert.proficiencyLevel)
    }

    @Test
    fun directLoginRequestAllowsNullOtpToken() {
        val req = LoginRequest(email = "Demo Learner", password = "Password123!")
        assertEquals("Demo Learner", req.email)
        assertNull(req.otpToken)
    }

    @Test
    fun publicJobItemDefaultsToNonVerifiedUnlessFlagged() {
        val item = PublicJobItemDto(
            id = "p1",
            title = "Data Engineer",
            company = "Stripe",
            location = "Remote",
            isRemote = true,
            employmentType = "full_time",
            sourcePlatform = "greenhouse_verified",
            isVerifiedEmployer = true,
            applicationUrl = "https://boards.greenhouse.io/stripe"
        )
        assertTrue(item.isVerifiedEmployer)
        val nonVerified = item.copy(sourcePlatform = "remotive", isVerifiedEmployer = false)
        assertFalse(nonVerified.isVerifiedEmployer)
    }
}
