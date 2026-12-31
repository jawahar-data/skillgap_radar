package com.skillgapradar.ai.core.storage

import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.RoomDatabase

@Entity(tableName = "cached_jobs")
data class CachedJobEntity(
    @PrimaryKey val id: String,
    val title: String,
    val company: String,
    val location: String,
    val sourcePlatform: String,
    val isSimulated: Boolean,
    val applicationUrl: String,
    val isRemote: Boolean,
    val employmentType: String,
    val updatedAt: Long
)

@Dao
interface CachedJobDao {
    @Query("SELECT * FROM cached_jobs ORDER BY updatedAt DESC")
    suspend fun getAll(): List<CachedJobEntity>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertAll(jobs: List<CachedJobEntity>)

    @Query("DELETE FROM cached_jobs")
    suspend fun clear()
}

@Database(entities = [CachedJobEntity::class], version = 1, exportSchema = false)
abstract class SkillGapDatabase : RoomDatabase() {
    abstract fun cachedJobDao(): CachedJobDao
}
