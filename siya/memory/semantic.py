"""SIYA Semantic Memory - SQLite + FTS5 + optional vector embeddings for hybrid search."""

import os
import json
import sqlite3
import threading
import time
import hashlib
import re
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path
from dataclasses import dataclass

from siya.config import DIR, STOP_WORDS


@dataclass
class MemoryEntry:
    """A memory entry for semantic search."""
    id: str
    content: str
    source: str  # 'profile', 'rule', 'workflow', 'chat', 'agent'
    metadata: Dict[str, Any]
    created: float
    embedding: Optional[List[float]] = None


class SemanticMemory:
    """Hybrid semantic memory with FTS5 + optional vector embeddings."""

    def __init__(self, db_path: str = None):
        self.db_path = db_path or os.path.join(DIR, 'semantic.db')
        self._lock = threading.RLock()
        self._embedding_model = None
        self._model_loaded = False
        self._init_db()

    def _init_db(self):
        """Initialize SQLite database with FTS5."""
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            conn.execute('PRAGMA journal_mode=WAL')
            conn.execute('PRAGMA synchronous=NORMAL')
            conn.execute('PRAGMA busy_timeout=5000')

            # Main memory table
            conn.execute('''
                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    content TEXT NOT NULL,
                    source TEXT NOT NULL,
                    metadata TEXT NOT NULL,
                    created REAL NOT NULL,
                    embedding BLOB
                )
            ''')

            # FTS5 virtual table for full-text search
            conn.execute('''
                CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(
                    content, source, metadata,
                    content='memories', content_rowid='rowid'
                )
            ''')

            # Triggers to keep FTS in sync
            conn.execute('''
                CREATE TRIGGER IF NOT EXISTS memories_ai AFTER INSERT ON memories BEGIN
                    INSERT INTO memories_fts(rowid, content, source, metadata)
                    VALUES (new.rowid, new.content, new.source, new.metadata);
                END
            ''')
            conn.execute('''
                CREATE TRIGGER IF NOT EXISTS memories_ad AFTER DELETE ON memories BEGIN
                    INSERT INTO memories_fts(memories_fts, rowid, content, source, metadata)
                    VALUES ('delete', old.rowid, old.content, old.source, old.metadata);
                END
            ''')
            conn.execute('''
                CREATE TRIGGER IF NOT EXISTS memories_au AFTER UPDATE ON memories BEGIN
                    INSERT INTO memories_fts(memories_fts, rowid, content, source, metadata)
                    VALUES ('delete', old.rowid, old.content, old.source, old.metadata);
                    INSERT INTO memories_fts(rowid, content, source, metadata)
                    VALUES (new.rowid, new.content, new.source, new.metadata);
                END
            ''')

            # Indexes
            conn.execute('CREATE INDEX IF NOT EXISTS idx_memories_source ON memories(source)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_memories_created ON memories(created)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_memories_hash ON memories(id)')

            conn.commit()
            conn.close()

    def _get_embedding_model(self):
        """Lazy-load embedding model (sentence-transformers)."""
        if self._model_loaded:
            return self._embedding_model

        try:
            from sentence_transformers import SentenceTransformer
            # Use a small, fast model suitable for 8GB M1
            self._embedding_model = SentenceTransformer(
                'sentence-transformers/all-MiniLM-L6-v2',
                device='cpu'
            )
            self._model_loaded = True
        except ImportError:
            self._embedding_model = None
            self._model_loaded = True
        except Exception:
            self._embedding_model = None
            self._model_loaded = True

        return self._embedding_model

    def _generate_embedding(self, text: str) -> Optional[List[float]]:
        """Generate embedding for text."""
        model = self._get_embedding_model()
        if model is None:
            return None
        try:
            embedding = model.encode(text, normalize_embeddings=True)
            return embedding.tolist()
        except Exception:
            return None

    def _serialize_embedding(self, embedding: List[float]) -> bytes:
        """Serialize embedding to bytes."""
        import struct
        return struct.pack(f'{len(embedding)}f', *embedding)

    def _deserialize_embedding(self, data: bytes) -> List[float]:
        """Deserialize embedding from bytes."""
        import struct
        count = len(data) // 4
        return list(struct.unpack(f'{count}f', data))

    def add(self, content: str, source: str, metadata: Dict = None, embedding: List[float] = None) -> str:
        """Add a memory entry."""
        entry_id = hashlib.sha256(f'{source}:{content}:{time.time()}'.encode()).hexdigest()[:16]
        metadata = metadata or {}
        created = time.time()

        # Generate embedding if not provided
        if embedding is None:
            embedding = self._generate_embedding(content)

        with self._lock:
            conn = sqlite3.connect(self.db_path)
            conn.execute('PRAGMA journal_mode=WAL')
            try:
                conn.execute(
                    'INSERT OR REPLACE INTO memories (id, content, source, metadata, created, embedding) VALUES (?, ?, ?, ?, ?, ?)',
                    (entry_id, content, source, json.dumps(metadata), created, self._serialize_embedding(embedding) if embedding else None)
                )
                conn.commit()
            finally:
                conn.close()

        return entry_id

    def search_fts(self, query: str, limit: int = 10, source: str = None) -> List[MemoryEntry]:
        """Full-text search using FTS5."""
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            try:
                sql = '''
                    SELECT m.id, m.content, m.source, m.metadata, m.created, m.embedding,
                           bm25(memories_fts) as rank
                    FROM memories_fts
                    JOIN memories m ON m.rowid = memories_fts.rowid
                    WHERE memories_fts MATCH ?
                '''
                params = [query]
                if source:
                    sql += ' AND m.source = ?'
                    params.append(source)
                sql += ' ORDER BY rank LIMIT ?'
                params.append(limit)

                rows = conn.execute(sql, params).fetchall()
                return [self._row_to_entry(row) for row in rows]
            finally:
                conn.close()

    def search_vector(self, query: str, limit: int = 10, source: str = None, threshold: float = 0.7) -> List[Tuple[MemoryEntry, float]]:
        """Vector similarity search."""
        model = self._get_embedding_model()
        if model is None:
            return []

        query_embedding = model.encode(query, normalize_embeddings=True)

        with self._lock:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            try:
                sql = 'SELECT id, content, source, metadata, created, embedding FROM memories'
                params = []
                if source:
                    sql += ' WHERE source = ?'
                    params.append(source)

                rows = conn.execute(sql, params).fetchall()
                results = []
                for row in rows:
                    if row['embedding']:
                        emb = self._deserialize_embedding(row['embedding'])
                        # Cosine similarity (embeddings are normalized)
                        similarity = sum(a * b for a, b in zip(query_embedding, emb))
                        if similarity >= threshold:
                            results.append((self._row_to_entry(row), similarity))

                results.sort(key=lambda x: x[1], reverse=True)
                return results[:limit]
            finally:
                conn.close()

    def search_hybrid(self, query: str, limit: int = 10, source: str = None, alpha: float = 0.5) -> List[MemoryEntry]:
        """Hybrid search combining FTS5 (BM25) and vector similarity."""
        # Get FTS results
        fts_results = self.search_fts(query, limit * 2, source)
        fts_scores = {e.id: (1.0 / (1.0 + i)) for i, e in enumerate(fts_results)}

        # Get vector results
        vec_results = self.search_vector(query, limit * 2, source)
        vec_scores = {e.id: score for e, score in vec_results}

        # Combine with reciprocal rank fusion
        all_ids = set(fts_scores.keys()) | set(vec_scores.keys())
        combined = []
        for mid in all_ids:
            fts_rank = fts_scores.get(mid, 0)
            vec_score = vec_scores.get(mid, 0)
            # RRF: 1/(k + rank) + alpha * similarity
            score = (1.0 / (60 + (list(fts_scores.keys()).index(mid) if mid in fts_scores else len(fts_scores)))) + alpha * vec_score
            combined.append((mid, score))

        combined.sort(key=lambda x: x[1], reverse=True)

        # Fetch full entries
        top_ids = [mid for mid, _ in combined[:limit]]
        if not top_ids:
            return []

        with self._lock:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            try:
                placeholders = ','.join('?' * len(top_ids))
                rows = conn.execute(f'SELECT * FROM memories WHERE id IN ({placeholders})', top_ids).fetchall()
                entries = {row['id']: self._row_to_entry(row) for row in rows}
                return [entries[mid] for mid in top_ids if mid in entries]
            finally:
                conn.close()

    def search(self, query: str, limit: int = 10, source: str = None, mode: str = 'hybrid') -> List[MemoryEntry]:
        """Unified search interface."""
        if mode == 'fts' or self._get_embedding_model() is None:
            return self.search_fts(query, limit, source)
        elif mode == 'vector':
            return [e for e, _ in self.search_vector(query, limit, source)]
        else:
            return self.search_hybrid(query, limit, source)

    def _row_to_entry(self, row) -> MemoryEntry:
        embedding = None
        if row['embedding']:
            embedding = self._deserialize_embedding(row['embedding'])
        return MemoryEntry(
            id=row['id'],
            content=row['content'],
            source=row['source'],
            metadata=json.loads(row['metadata']) if row['metadata'] else {},
            created=row['created'],
            embedding=embedding
        )

    def delete(self, entry_id: str) -> bool:
        """Delete a memory entry."""
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            try:
                cursor = conn.execute('DELETE FROM memories WHERE id = ?', (entry_id,))
                conn.commit()
                return cursor.rowcount > 0
            finally:
                conn.close()

    def clear_source(self, source: str) -> int:
        """Clear all memories from a source."""
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            try:
                cursor = conn.execute('DELETE FROM memories WHERE source = ?', (source,))
                conn.commit()
                return cursor.rowcount
            finally:
                conn.close()

    def get_stats(self) -> Dict[str, Any]:
        """Get memory statistics."""
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            try:
                total = conn.execute('SELECT COUNT(*) FROM memories').fetchone()[0]
                by_source = dict(conn.execute('SELECT source, COUNT(*) FROM memories GROUP BY source').fetchall())
                with_embedding = conn.execute('SELECT COUNT(*) FROM memories WHERE embedding IS NOT NULL').fetchone()[0]
                return {
                    'total': total,
                    'by_source': by_source,
                    'with_embeddings': with_embedding,
                    'embedding_model': 'all-MiniLM-L6-v2' if self._model_loaded and self._embedding_model else 'unavailable'
                }
            finally:
                conn.close()

    def rebuild_fts(self):
        """Rebuild FTS index from main table."""
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            try:
                conn.execute('INSERT INTO memories_fts(memories_fts) VALUES("rebuild")')
                conn.commit()
            finally:
                conn.close()


# Memory indexer for automatic indexing
class MemoryIndexer:
    """Automatically indexes content from other memory systems."""

    def __init__(self, semantic: SemanticMemory):
        self.semantic = semantic
        self._last_indexed: Dict[str, float] = {}

    def index_profile(self, profile: Dict):
        """Index profile facts."""
        for fact in profile.get('facts', []):
            if fact.get('sensitive'):
                continue
            content = f"{fact['category']}: {fact['kind']} = {fact['value']}"
            self.semantic.add(content, 'profile', {'fact_id': fact['id'], **fact})

    def index_rules(self, rules: List[str]):
        """Index rules."""
        for rule in rules:
            content = f"Rule: {rule}"
            self.semantic.add(content, 'rule', {'rule': rule})

    def index_workflows(self, workflows: Dict[str, List[str]]):
        """Index workflows."""
        for pattern, commands in workflows.items():
            content = f"Workflow: {pattern}\nCommands: {'; '.join(commands)}"
            self.semantic.add(content, 'workflow', {'pattern': pattern, 'commands': commands})

    def index_chat(self, turn: Dict):
        """Index a chat turn."""
        content = f"Q: {turn.get('q', '')}\nA: {turn.get('a', '')}"
        self.semantic.add(content, 'chat', {'timestamp': turn.get('t')})

    def index_agent_result(self, agent_id: str, result: Dict):
        """Index agent task result."""
        content = f"Agent: {agent_id}\nResult: {result.get('summary', '')}"
        self.semantic.add(content, 'agent', {'agent_id': agent_id, **result})


import time  # noqa: E402