# SkillGap Radar AI — Database Schema

All tables use **UUID primary keys** (portable SQLAlchemy `Uuid`), **foreign key constraints**, **indexes**, **unique constraints**, and **created_at / updated_at** UTC timestamps. Migrations are managed with **Alembic** (`backend/migrations/`).

## Core Tables

| Table | Purpose | Key Columns & Constraints |
|---|---|---|
| `users` | Account credentials & roles | `id` PK, `email` UNIQUE indexed, `password_hash`, `full_name`, `role` (`user`/`admin`), `is_verified`, `is_active`, `country`, `preferred_language`, `token_version` |
| `user_profiles` | Career preferences & learning goals | `id` PK, `user_id` FK->`users` UNIQUE CASCADE, `education`, `experience_level`, `target_role_id` FK->`career_roles`, `preferred_location`, `work_mode`, `employment_type`, `weekly_hours`, `learning_budget`, `learning_language`, `target_date`, `resume_consent` |
| `skills` | Canonical skill taxonomy | `id` PK, `slug` UNIQUE indexed, `name` UNIQUE, `category`, `description`, `difficulty`, `estimated_hours`, `is_active` |
| `skill_aliases` | Synonym/normalisation lookup | `id` PK, `skill_id` FK->`skills` CASCADE, `alias` indexed, `alias_normalized` UNIQUE |
| `skill_dependencies` | Directed prerequisite graph (DAG) | `id` PK, `skill_id` FK->`skills` CASCADE, `prerequisite_id` FK->`skills` CASCADE, UNIQUE(`skill_id`, `prerequisite_id`) |
| `career_roles` | Target job roles (admin-extensible) | `id` PK, `slug` UNIQUE indexed, `title`, `description`, `category`, `is_active` |
| `role_skills` | Role-to-skill importance weights | `id` PK, `role_id` FK->`career_roles` CASCADE, `skill_id` FK->`skills` CASCADE, `importance_weight` (0-1), `is_required`, `target_proficiency`, UNIQUE(`role_id`, `skill_id`) |
| `user_skills` | User's skills (self vs. resume vs. verified) | `id` PK, `user_id` FK->`users` CASCADE, `skill_id` FK->`skills` CASCADE, `proficiency_level` (0-100), `confidence_score`, `source` (`manual`/`resume`/`assessment`), `is_verified`, UNIQUE(`user_id`, `skill_id`) |
| `resumes` | Uploaded resume metadata & parsed JSON | `id` PK, `user_id` FK->`users` CASCADE, `filename`, `file_path`, `mime_type`, `size_bytes`, `extracted_text`, `parsed_data` JSON, `consent_given`, `status` |
| `job_listings` | Normalised real & demo job listings | `id` PK, `external_id`, `source_platform` indexed, `is_simulated`, `dedupe_hash` UNIQUE, `title`, `company`, `description`, `location`, `country`, `is_remote`, `employment_type`, `experience_level`, `classified_role_id` FK, `salary_min/max/currency`, `application_url`, `posted_at`, `expires_at`, `fetched_at`, `is_active` |
| `job_skills` | Extracted skills per job | `id` PK, `job_id` FK->`job_listings` CASCADE, `skill_id` FK->`skills` CASCADE, `is_required`, UNIQUE(`job_id`, `skill_id`) |
| `job_matches` | Cached match scores per user/job | `id` PK, `user_id` FK->`users` CASCADE, `job_id` FK->`job_listings` CASCADE, `match_score`, `required_coverage`, `preferred_coverage`, `experience_score`, `semantic_score`, `explanation`, `matched_skills` JSON, `missing_required` JSON, `missing_preferred` JSON, UNIQUE(`user_id`, `job_id`) |
| `learning_resources` | Curated courses, docs & YouTube videos | `id` PK, `external_id`, `title`, `provider`, `resource_type`, `instructor`, `description`, `difficulty`, `duration_hours`, `language`, `is_free`, `price`, `currency`, `rating`, `rating_count`, `has_certificate`, `url`, `thumbnail_url`, `is_simulated`, `is_active`, `published_at`, `last_checked_at` |
| `resource_skills` | Skill links for learning resources | `id` PK, `resource_id` FK->`learning_resources` CASCADE, `skill_id` FK->`skills` CASCADE, UNIQUE(`resource_id`, `skill_id`) |
| `learning_paths` | User's generated roadmap | `id` PK, `user_id` FK->`users` CASCADE, `target_role_id` FK->`career_roles`, `title`, `total_estimated_hours`, `weekly_hours`, `estimated_weeks`, `target_date`, `is_active` |
| `learning_phases` | Phases inside a learning path | `id` PK, `learning_path_id` FK->`learning_paths` CASCADE, `phase_number`, `title`, `description` |
| `learning_tasks` | Actionable tasks mapped to skills | `id` PK, `phase_id` FK->`learning_phases` CASCADE, `skill_id` FK->`skills`, `week_number`, `order_index`, `title`, `description`, `estimated_hours`, `practical_exercise`, `recommended_resource_ids` JSON, `prerequisite_skill_ids` JSON, `requires_assessment`, `status` |
| `user_progress` | Progress & hours log per task/skill | `id` PK, `user_id` FK->`users` CASCADE, `task_id` FK->`learning_tasks` CASCADE, `status`, `hours_spent`, `notes`, `completed_at`, UNIQUE(`user_id`, `task_id`) |
| `assessments` | Skill assessment definitions | `id` PK, `skill_id` FK->`skills` CASCADE, `title`, `description`, `difficulty`, `passing_score`, `version`, `is_active` |
| `questions` | Validated assessment question bank | `id` PK, `assessment_id` FK->`assessments` CASCADE, `skill_id` FK->`skills`, `question_type`, `prompt`, `options` JSON, `correct_answer`, `explanation`, `difficulty`, `source`, `version`, `is_active` |
| `assessment_attempts` | User submissions & adaptive feedback | `id` PK, `user_id` FK->`users` CASCADE, `assessment_id` FK->`assessments` CASCADE, `score`, `passed`, `answers` JSON, `strengths` JSON, `weak_areas` JSON, `recommended_revision` JSON, `submitted_at` |
| `subscription_plans` | Configurable tier definitions | `id` PK, `code` UNIQUE (`free`/`premium_monthly`/`premium_annual`), `name`, `price_inr`, `currency`, `billing_period`, `features` JSON, `google_play_product_id`, `is_active` |
| `subscriptions` | User entitlements & billing lifecycle | `id` PK, `user_id` FK->`users` CASCADE, `plan_id` FK->`subscription_plans`, `status` (`active`/`grace_period`/`cancelled`/`expired`/`refunded`), `provider` (`sandbox`/`google_play`/`system`), `purchase_token`, `starts_at`, `expires_at`, `grace_until`, `auto_renew` |
| `notifications` | User notification feed & prefs | `id` PK, `user_id` FK->`users` CASCADE, `category`, `title`, `body`, `is_read`, `payload` JSON, `created_at` |
| `notification_preferences` | Per-category opt-in toggles | `id` PK, `user_id` FK->`users` CASCADE UNIQUE, `job_alerts`, `learning_reminders`, `assessment_reminders`, `roadmap_deadlines`, `weekly_summary`, `subscription_updates` |
| `api_sync_logs` | Job/YouTube sync telemetry & errors | `id` PK, `provider`, `status`, `records_fetched`, `records_inserted`, `records_deduped`, `error_message`, `started_at`, `finished_at` |
| `audit_logs` | Security & admin audit trail | `id` PK, `actor_user_id` FK->`users` SET NULL, `action`, `resource_type`, `resource_id`, `details` JSON, `ip_address`, `created_at` |

## Deletion Policies

- Deleting a user (`DELETE /api/v1/users/me`) cascades to profile, skills, resumes (and deletes uploaded files on disk), job matches, learning paths, progress, assessment attempts, subscriptions, and notifications.
- `audit_logs.actor_user_id` uses `SET NULL` to retain security audit integrity without personal identifiers.
