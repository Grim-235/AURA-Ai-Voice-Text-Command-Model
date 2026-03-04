"""
Conversation Memory Module

Manages conversation history, context, and long-term memory storage.
Uses SQLite for persistence with optional ChromaDB for semantic search.
"""

import json
import sqlite3
import time
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any

from core.config import MemoryConfig
from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class ConversationEntry:
    """Single conversation entry."""
    id: Optional[int]
    timestamp: float
    role: str  # 'user' or 'assistant'
    content: str
    metadata: Dict[str, Any]
    session_id: str


class ConversationMemory:
    """
    Conversation memory manager.
    
    Features:
    - Persistent SQLite storage
    - Context window management
    - Conversation summarization
    - Semantic search (optional with ChromaDB)
    - Session management
    
    Usage:
        memory = ConversationMemory(config)
        memory.add_exchange("Hello", "Hi there!")
        context = memory.get_recent_context()
    """
    
    def __init__(self, config: MemoryConfig):
        """
        Initialize conversation memory.
        
        Args:
            config: Memory configuration
        """
        self.config = config
        self.db_path = Path(config.sqlite_path).expanduser()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        self._connection: Optional[sqlite3.Connection] = None
        self._current_session = self._generate_session_id()
        self._context_buffer: List[Dict] = []
        
        # ChromaDB for semantic search (optional)
        self._chroma_client = None
        self._chroma_collection = None
        
        logger.info(f"ConversationMemory initialized: {self.db_path}")
    
    def _generate_session_id(self) -> str:
        """Generate unique session ID."""
        return f"session_{int(time.time())}_{hash(str(time.time())) % 10000}"
    
    def initialize(self):
        """Initialize database and tables."""
        self._init_sqlite()
        
        if self.config.database_type == "chromadb":
            self._init_chromadb()
        
        logger.info("Memory system initialized")
    
    def _init_sqlite(self):
        """Initialize SQLite database."""
        self._connection = sqlite3.connect(str(self.db_path), check_same_thread=False)
        
        # Create tables
        self._connection.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp REAL NOT NULL,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                metadata TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Create index for faster queries
        self._connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_session ON conversations(session_id)
        """)
        self._connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_timestamp ON conversations(timestamp)
        """)
        
        # Create user preferences table
        self._connection.execute("""
            CREATE TABLE IF NOT EXISTS user_preferences (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Create task log table
        self._connection.execute("""
            CREATE TABLE IF NOT EXISTS task_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp REAL NOT NULL,
                task_type TEXT NOT NULL,
                description TEXT NOT NULL,
                status TEXT NOT NULL,
                result TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        self._connection.commit()
        logger.info("SQLite database initialized")
    
    def _init_chromadb(self):
        """Initialize ChromaDB for semantic search."""
        try:
            import chromadb
            
            chroma_path = Path(self.config.chromadb_path).expanduser()
            chroma_path.parent.mkdir(parents=True, exist_ok=True)
            
            self._chroma_client = chromadb.PersistentClient(path=str(chroma_path))
            self._chroma_collection = self._chroma_client.get_or_create_collection(
                name="conversations",
                metadata={"hnsw:space": "cosine"}
            )
            
            logger.info("ChromaDB initialized")
            
        except ImportError:
            logger.warning("ChromaDB not installed. Semantic search disabled.")
        except Exception as e:
            logger.error(f"ChromaDB initialization failed: {e}")
    
    def add_exchange(self, user_input: str, assistant_response: str, 
                     metadata: Optional[Dict] = None):
        """
        Add a conversation exchange.
        
        Args:
            user_input: User's message
            assistant_response: Assistant's response
            metadata: Optional metadata about the exchange
        """
        timestamp = time.time()
        
        # Add to SQLite
        self._add_to_sqlite(timestamp, "user", user_input, metadata or {})
        self._add_to_sqlite(timestamp, "assistant", assistant_response, metadata or {})
        
        # Add to context buffer
        self._context_buffer.append({
            "role": "user",
            "content": user_input,
            "timestamp": timestamp
        })
        self._context_buffer.append({
            "role": "assistant",
            "content": assistant_response,
            "timestamp": timestamp
        })
        
        # Trim context buffer
        max_buffer = self.config.context_window_size * 2
        if len(self._context_buffer) > max_buffer:
            self._context_buffer = self._context_buffer[-max_buffer:]
        
        # Add to ChromaDB if available
        if self._chroma_collection:
            self._add_to_chromadb(timestamp, user_input, assistant_response)
        
        logger.debug(f"Added conversation exchange at {timestamp}")
    
    def _add_to_sqlite(self, timestamp: float, role: str, content: str, 
                       metadata: Dict):
        """Add entry to SQLite database."""
        try:
            self._connection.execute(
                """
                INSERT INTO conversations (timestamp, session_id, role, content, metadata)
                VALUES (?, ?, ?, ?, ?)
                """,
                (timestamp, self._current_session, role, content, json.dumps(metadata))
            )
            self._connection.commit()
        except Exception as e:
            logger.error(f"SQLite insert failed: {e}")
    
    def _add_to_chromadb(self, timestamp: float, user_input: str, 
                         assistant_response: str):
        """Add entry to ChromaDB for semantic search."""
        try:
            doc_id = f"{self._current_session}_{int(timestamp)}"
            
            self._chroma_collection.add(
                ids=[doc_id],
                documents=[f"User: {user_input}\nAssistant: {assistant_response}"],
                metadatas=[{
                    "timestamp": timestamp,
                    "session_id": self._current_session
                }]
            )
        except Exception as e:
            logger.error(f"ChromaDB insert failed: {e}")
    
    def get_recent_context(self, limit: Optional[int] = None) -> List[Dict[str, str]]:
        """
        Get recent conversation context for LLM.
        
        Args:
            limit: Maximum number of exchanges (default from config)
            
        Returns:
            List of message dictionaries
        """
        if limit is None:
            limit = self.config.context_window_size
        
        # Use in-memory buffer for speed
        recent = self._context_buffer[-limit * 2:]
        
        return [{"role": m["role"], "content": m["content"]} for m in recent]
    
    def get_conversation_history(self, session_id: Optional[str] = None,
                                  limit: int = 50) -> List[ConversationEntry]:
        """
        Get conversation history from database.
        
        Args:
            session_id: Filter by session (default: current session)
            limit: Maximum entries to return
            
        Returns:
            List of conversation entries
        """
        session = session_id or self._current_session
        
        cursor = self._connection.execute(
            """
            SELECT id, timestamp, role, content, metadata, session_id
            FROM conversations
            WHERE session_id = ?
            ORDER BY timestamp DESC
            LIMIT ?
            """,
            (session, limit)
        )
        
        entries = []
        for row in cursor.fetchall():
            entries.append(ConversationEntry(
                id=row[0],
                timestamp=row[1],
                role=row[2],
                content=row[3],
                metadata=json.loads(row[4]) if row[4] else {},
                session_id=row[5]
            ))
        
        return list(reversed(entries))
    
    def search_conversations(self, query: str, limit: int = 10) -> List[Dict]:
        """
        Search conversation history semantically.
        
        Args:
            query: Search query
            limit: Maximum results
            
        Returns:
            List of matching conversations
        """
        if not self._chroma_collection:
            logger.warning("ChromaDB not available, falling back to text search")
            return self._text_search(query, limit)
        
        try:
            results = self._chroma_collection.query(
                query_texts=[query],
                n_results=limit
            )
            
            matches = []
            for i, doc in enumerate(results['documents'][0]):
                matches.append({
                    "content": doc,
                    "distance": results['distances'][0][i],
                    "metadata": results['metadatas'][0][i]
                })
            
            return matches
            
        except Exception as e:
            logger.error(f"Semantic search failed: {e}")
            return self._text_search(query, limit)
    
    def _text_search(self, query: str, limit: int) -> List[Dict]:
        """Fallback text-based search."""
        cursor = self._connection.execute(
            """
            SELECT content, timestamp, metadata
            FROM conversations
            WHERE content LIKE ?
            ORDER BY timestamp DESC
            LIMIT ?
            """,
            (f"%{query}%", limit)
        )
        
        results = []
        for row in cursor.fetchall():
            results.append({
                "content": row[0],
                "timestamp": row[1],
                "metadata": json.loads(row[2]) if row[2] else {}
            })
        
        return results
    
    def set_preference(self, key: str, value: Any):
        """
        Store a user preference.
        
        Args:
            key: Preference key
            value: Preference value (will be JSON serialized)
        """
        try:
            self._connection.execute(
                """
                INSERT OR REPLACE INTO user_preferences (key, value, updated_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
                """,
                (key, json.dumps(value))
            )
            self._connection.commit()
            logger.info(f"Preference set: {key}")
        except Exception as e:
            logger.error(f"Failed to set preference: {e}")
    
    def get_preference(self, key: str, default: Any = None) -> Any:
        """
        Get a user preference.
        
        Args:
            key: Preference key
            default: Default value if not found
            
        Returns:
            Preference value or default
        """
        try:
            cursor = self._connection.execute(
                "SELECT value FROM user_preferences WHERE key = ?",
                (key,)
            )
            row = cursor.fetchone()
            
            if row:
                return json.loads(row[0])
            return default
            
        except Exception as e:
            logger.error(f"Failed to get preference: {e}")
            return default
    
    def log_task(self, task_type: str, description: str, 
                 status: str = "started", result: Optional[Dict] = None):
        """
        Log a task execution.
        
        Args:
            task_type: Type of task
            description: Task description
            status: Task status
            result: Optional result data
        """
        try:
            self._connection.execute(
                """
                INSERT INTO task_log (timestamp, task_type, description, status, result)
                VALUES (?, ?, ?, ?, ?)
                """,
                (time.time(), task_type, description, status, 
                 json.dumps(result) if result else None)
            )
            self._connection.commit()
        except Exception as e:
            logger.error(f"Failed to log task: {e}")
    
    def get_task_history(self, task_type: Optional[str] = None, 
                         limit: int = 20) -> List[Dict]:
        """
        Get task execution history.
        
        Args:
            task_type: Filter by task type
            limit: Maximum entries
            
        Returns:
            List of task log entries
        """
        if task_type:
            cursor = self._connection.execute(
                """
                SELECT timestamp, task_type, description, status, result
                FROM task_log
                WHERE task_type = ?
                ORDER BY timestamp DESC
                LIMIT ?
                """,
                (task_type, limit)
            )
        else:
            cursor = self._connection.execute(
                """
                SELECT timestamp, task_type, description, status, result
                FROM task_log
                ORDER BY timestamp DESC
                LIMIT ?
                """,
                (limit,)
            )
        
        tasks = []
        for row in cursor.fetchall():
            tasks.append({
                "timestamp": row[0],
                "task_type": row[1],
                "description": row[2],
                "status": row[3],
                "result": json.loads(row[4]) if row[4] else None
            })
        
        return tasks
    
    def clear_old_conversations(self, days: Optional[int] = None):
        """
        Clear conversations older than specified days.
        
        Args:
            days: Number of days (default from config)
        """
        days = days or self.config.conversation_ttl_days
        cutoff = time.time() - (days * 24 * 60 * 60)
        
        try:
            cursor = self._connection.execute(
                "DELETE FROM conversations WHERE timestamp < ?",
                (cutoff,)
            )
            deleted = cursor.rowcount
            self._connection.commit()
            
            logger.info(f"Cleared {deleted} old conversations")
        except Exception as e:
            logger.error(f"Failed to clear old conversations: {e}")
    
    def new_session(self):
        """Start a new conversation session."""
        self._current_session = self._generate_session_id()
        self._context_buffer.clear()
        logger.info(f"New session started: {self._current_session}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get memory statistics."""
        try:
            # Count total conversations
            cursor = self._connection.execute(
                "SELECT COUNT(*) FROM conversations"
            )
            total_conversations = cursor.fetchone()[0]
            
            # Count sessions
            cursor = self._connection.execute(
                "SELECT COUNT(DISTINCT session_id) FROM conversations"
            )
            total_sessions = cursor.fetchone()[0]
            
            # Count tasks
            cursor = self._connection.execute(
                "SELECT COUNT(*) FROM task_log"
            )
            total_tasks = cursor.fetchone()[0]
            
            # Database size
            db_size = self.db_path.stat().st_size if self.db_path.exists() else 0
            
            return {
                "total_conversations": total_conversations,
                "total_sessions": total_sessions,
                "total_tasks": total_tasks,
                "current_session": self._current_session,
                "database_size_bytes": db_size,
                "context_buffer_size": len(self._context_buffer)
            }
            
        except Exception as e:
            logger.error(f"Failed to get stats: {e}")
            return {}
    
    def close(self):
        """Close database connection."""
        if self._connection:
            self._connection.close()
            logger.info("Database connection closed")