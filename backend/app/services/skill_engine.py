from __future__ import annotations

import re
import uuid
from typing import Optional

import networkx as nx
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.skill import Skill, SkillAlias, SkillDependency


def normalize_term(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9+#./ -]+", " ", text.lower()).split())


def build_prerequisite_graph(db: Session) -> nx.DiGraph:
    """Build directed graph where edge (prerequisite -> skill) means prerequisite must precede skill."""
    graph = nx.DiGraph()
    skills = db.scalars(select(Skill).where(Skill.is_active.is_(True))).all()
    for skill in skills:
        graph.add_node(
            str(skill.id),
            slug=skill.slug,
            name=skill.name,
            category=skill.category,
            difficulty=skill.difficulty,
            estimated_hours=skill.estimated_hours,
        )
    deps = db.scalars(select(SkillDependency)).all()
    for dep in deps:
        src = str(dep.prerequisite_id)
        dst = str(dep.skill_id)
        if src in graph and dst in graph:
            graph.add_edge(src, dst)
    return graph


def validate_no_cycle(graph: nx.DiGraph, prerequisite_id: uuid.UUID, skill_id: uuid.UUID) -> bool:
    """Return True if adding (prerequisite_id -> skill_id) preserves acyclicity."""
    if prerequisite_id == skill_id:
        return False
    test_graph = graph.copy()
    test_graph.add_edge(str(prerequisite_id), str(skill_id))
    return nx.is_directed_acyclic_graph(test_graph)


def get_topological_order(graph: nx.DiGraph) -> list[str]:
    if nx.is_directed_acyclic_graph(graph):
        return list(nx.topological_sort(graph))
    return list(graph.nodes())


def get_prerequisite_map(db: Session) -> dict[uuid.UUID, list[Skill]]:
    skills_by_id = {s.id: s for s in db.scalars(select(Skill)).all()}
    prereq_map: dict[uuid.UUID, list[Skill]] = {sid: [] for sid in skills_by_id}
    for dep in db.scalars(select(SkillDependency)).all():
        prereq = skills_by_id.get(dep.prerequisite_id)
        if prereq and dep.skill_id in prereq_map:
            prereq_map[dep.skill_id].append(prereq)
    return prereq_map


def extract_skills_from_text(
    db: Session,
    text: str,
    use_semantic_fallback: bool = True,
) -> list[dict]:
    """Extract and normalise skills using alias matching + optional TF-IDF semantic similarity."""
    if not text or not text.strip():
        return []

    raw_lower = text.lower()
    norm_text = normalize_term(text)
    padded_norm = f" {norm_text} "

    skills = {s.id: s for s in db.scalars(select(Skill).where(Skill.is_active.is_(True))).all()}
    aliases = db.scalars(select(SkillAlias)).all()

    matched: dict[uuid.UUID, dict] = {}

    # Sort aliases longest-first so "apache spark" matches before "spark"
    for alias in sorted(aliases, key=lambda a: len(a.alias_normalized), reverse=True):
        skill = skills.get(alias.skill_id)
        if not skill:
            continue
        term = alias.alias_normalized.strip()
        if not term:
            continue

        # Strict boundary matching for short terms to avoid false positives (e.g., "py", "pg")
        if len(term) <= 3:
            pattern = r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])"
            hit = re.search(pattern, raw_lower) is not None
        else:
            pattern = r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])"
            hit = (re.search(pattern, norm_text) is not None) or (f" {term} " in padded_norm)

        if hit and skill.id not in matched:
            matched[skill.id] = {
                "skill_id": skill.id,
                "slug": skill.slug,
                "name": skill.name,
                "category": skill.category,
                "matched_term": alias.alias,
                "suggested_proficiency": 45,  # conservative default; user must confirm
                "confidence": 0.90 if len(term) > 3 else 0.72,
            }

    # Lightweight semantic matching via TF-IDF cosine similarity for near-miss phrasing
    if use_semantic_fallback and len(skills) > 0:
        unmatched_skills = [s for sid, s in skills.items() if sid not in matched]
        if unmatched_skills:
            corpus = [text[:8000]] + [f"{s.name} {s.category} {s.description}" for s in unmatched_skills]
            try:
                vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=3000)
                matrix = vec.fit_transform(corpus)
                sims = cosine_similarity(matrix[0:1], matrix[1:])[0]
                for skill, sim in zip(unmatched_skills, sims):
                    if sim >= 0.28:
                        matched[skill.id] = {
                            "skill_id": skill.id,
                            "slug": skill.slug,
                            "name": skill.name,
                            "category": skill.category,
                            "matched_term": f"semantic:{skill.name}",
                            "suggested_proficiency": 35,
                            "confidence": round(min(0.75, float(sim) + 0.25), 2),
                        }
            except ValueError:
                pass

    return sorted(matched.values(), key=lambda x: (-x["confidence"], x["name"]))


def compute_semantic_similarity(text_a: str, text_b: str) -> float:
    """Compute TF-IDF cosine similarity in [0, 1] without heavy neural models."""
    if not text_a.strip() or not text_b.strip():
        return 0.0
    try:
        vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=2000)
        mat = vec.fit_transform([text_a[:5000], text_b[:5000]])
        return float(max(0.0, min(1.0, cosine_similarity(mat[0:1], mat[1:2])[0][0])))
    except ValueError:
        return 0.0


def resolve_skill_by_name(db: Session, term: str) -> Optional[Skill]:
    norm = normalize_term(term)
    if not norm:
        return None
    alias = db.scalar(select(SkillAlias).where(SkillAlias.alias_normalized == norm))
    if alias:
        return db.get(Skill, alias.skill_id)
    return db.scalar(select(Skill).where(Skill.slug == norm.replace(" ", "-")))
