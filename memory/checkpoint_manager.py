"""
Checkpoint Manager for State Persistence
Handles saving and loading agent state.
"""

from langgraph.checkpoint.sqlite import SqliteSaver
from pathlib import Path
import sqlite3
from typing import Optional
import logging

logger = logging.getLogger(__name__)


class CheckpointManager:
    """Manages state checkpointing and recovery"""
    
    def __init__(self, db_path: str = "memory/checkpoints.db"):
        """Initialize checkpoint manager"""
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(exist_ok=True)
        
        # Create SQLite saver
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.saver = SqliteSaver(self.conn)
        logger.info(f"Checkpoint manager initialized at {self.db_path}")
    
    def get_saver(self) -> SqliteSaver:
        """Get the checkpoint saver instance"""
        return self.saver
    
    def list_projects(self) -> list:
        """List all saved project checkpoints"""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT DISTINCT thread_id 
            FROM checkpoints 
            ORDER BY checkpoint_id DESC
        """)
        return [row[0] for row in cursor.fetchall()]
    
    def get_latest_checkpoint(self, project_id: str) -> Optional[dict]:
        """Get latest checkpoint for a project"""
        try:
            cursor = self.conn.cursor()
            cursor.execute("""
                SELECT checkpoint 
                FROM checkpoints 
                WHERE thread_id = ? 
                ORDER BY checkpoint_id DESC 
                LIMIT 1
            """, (project_id,))
            
            result = cursor.fetchone()
            return result[0] if result else None
        except Exception as e:
            logger.error(f"Error retrieving checkpoint: {e}")
            return None
    
    def cleanup_old_checkpoints(self, keep_last: int = 10):
        """Remove old checkpoints, keeping only the most recent ones"""
        try:
            cursor = self.conn.cursor()
            cursor.execute("""
                DELETE FROM checkpoints 
                WHERE checkpoint_id NOT IN (
                    SELECT checkpoint_id 
                    FROM checkpoints 
                    ORDER BY checkpoint_id DESC 
                    LIMIT ?
                )
            """, (keep_last,))
            self.conn.commit()
            logger.info(f"Cleaned up old checkpoints, kept last {keep_last}")
        except Exception as e:
            logger.error(f"Error cleaning checkpoints: {e}")
    
    def close(self):
        """Close database connection"""
        if self.conn:
            self.conn.close()
            logger.info("Checkpoint manager closed")


# Global checkpoint manager instance
checkpoint_manager = CheckpointManager()
