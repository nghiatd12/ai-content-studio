from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session, selectinload

from app.models import (
    CreativeInsight,
    CreativeTechnique,
    Keyframe,
    ReferenceVideo,
    StyleCollection,
    StyleCollectionTechnique,
    StyleSource,
    VideoAnalysis,
    VideoAnalysisSegment,
)
from app.schemas.knowledge import (
    AttachStyleSourceRequest,
    AttachTechniqueRequest,
    CompareKnowledgeRequest,
    CreativeTechniqueResponse,
    INSIGHT_CATEGORY_TO_KB_SLUG,
    KNOWLEDGE_CATEGORIES,
    KnowledgeSearchResponse,
    SaveInsightsToKnowledgeRequest,
    StyleCollectionCreate,
    StyleCollectionDetailResponse,
    StyleCollectionListItem,
    StyleCollectionUpdate,
    StyleSourceResponse,
    TechniqueCreate,
    TechniqueMergeRequest,
    TechniqueSplitRequest,
    TechniqueUpdate,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _asset_url(asset_id: str | None) -> str | None:
    return f"/api/v1/assets/{asset_id}" if asset_id else None


def normalize_category(raw: str | None) -> str:
    if not raw:
        return "storytelling"
    slug = raw.strip().lower()
    if slug in KNOWLEDGE_CATEGORIES:
        return slug
    upper = raw.strip().upper()
    if upper in INSIGHT_CATEGORY_TO_KB_SLUG:
        return INSIGHT_CATEGORY_TO_KB_SLUG[upper]
    # Also accept Vietnamese labels directly
    for k, label in KNOWLEDGE_CATEGORIES.items():
        if label.lower() == slug:
            return k
    return "storytelling"


def category_label(slug: str) -> str:
    return KNOWLEDGE_CATEGORIES.get(slug, KNOWLEDGE_CATEGORIES.get(normalize_category(slug), slug))


def clean_tags(tags: list[str] | None) -> list[str]:
    if not tags:
        return []
    seen: set[str] = set()
    out: list[str] = []
    for t in tags:
        cleaned = t.strip()
        if cleaned and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            out.append(cleaned[:64])
    return out


# ---------- SQLite FTS5 Index Management ----------


def ensure_fts5_tables(db: Session) -> None:
    db.execute(
        text(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS creative_techniques_fts USING fts5(
                technique_id UNINDEXED,
                name,
                category,
                explanation,
                when_to_use,
                craft_details,
                prompt_fragment,
                tags,
                user_notes,
                tokenize = 'unicode61 remove_diacritics 2'
            );
            """
        )
    )
    db.execute(
        text(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS style_collections_fts USING fts5(
                collection_id UNINDEXED,
                name,
                category,
                summary,
                tags,
                user_notes,
                tokenize = 'unicode61 remove_diacritics 2'
            );
            """
        )
    )


def fold_vietnamese(value: str) -> str:
    """Fold Vietnamese diacritics including đ/Đ -> d/D for accurate FTS5 search."""
    if not value:
        return ""
    replaced = value.replace("đ", "d").replace("Đ", "D")
    decomposed = unicodedata.normalize("NFKD", replaced)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def index_technique_fts(db: Session, tech: CreativeTechnique) -> None:
    ensure_fts5_tables(db)
    db.execute(
        text("DELETE FROM creative_techniques_fts WHERE technique_id = :tid"),
        {"tid": tech.id},
    )
    craft_details = " ".join(
        p
        for p in (
            tech.do_notes,
            tech.dont_notes,
            tech.camera_technique,
            tech.shot_composition,
            tech.camera_movement,
            tech.lighting,
            tech.color_grading,
            tech.editing_rhythm,
            tech.transition_technique,
            tech.storytelling_pattern,
            tech.audio_pattern,
            tech.subtitle_treatment,
        )
        if p
    )
    cat_text = f"{tech.category} {category_label(tech.category)}"
    tags_text = " ".join(tech.tags_json or [])
    db.execute(
        text(
            """
            INSERT INTO creative_techniques_fts (
                technique_id, name, category, explanation, when_to_use,
                craft_details, prompt_fragment, tags, user_notes
            ) VALUES (
                :tid, :name, :cat, :explanation, :when_to_use,
                :craft, :prompt, :tags, :notes
            )
            """
        ),
        {
            "tid": tech.id,
            "name": fold_vietnamese(tech.name),
            "cat": fold_vietnamese(cat_text),
            "explanation": fold_vietnamese(tech.explanation),
            "when_to_use": fold_vietnamese(tech.when_to_use),
            "craft": fold_vietnamese(craft_details),
            "prompt": fold_vietnamese(tech.prompt_fragment),
            "tags": fold_vietnamese(tags_text),
            "notes": fold_vietnamese(tech.user_notes),
        },
    )


def delete_technique_fts(db: Session, technique_id: str) -> None:
    ensure_fts5_tables(db)
    db.execute(
        text("DELETE FROM creative_techniques_fts WHERE technique_id = :tid"),
        {"tid": technique_id},
    )


def index_style_fts(db: Session, style: StyleCollection) -> None:
    ensure_fts5_tables(db)
    db.execute(
        text("DELETE FROM style_collections_fts WHERE collection_id = :cid"),
        {"cid": style.id},
    )
    cat_text = f"{style.category} {category_label(style.category)}"
    tags_text = " ".join(style.tags_json or [])
    db.execute(
        text(
            """
            INSERT INTO style_collections_fts (
                collection_id, name, category, summary, tags, user_notes
            ) VALUES (
                :cid, :name, :cat, :summary, :tags, :notes
            )
            """
        ),
        {
            "cid": style.id,
            "name": fold_vietnamese(style.name),
            "cat": fold_vietnamese(cat_text),
            "summary": fold_vietnamese(style.summary),
            "tags": fold_vietnamese(tags_text),
            "notes": fold_vietnamese(style.user_notes),
        },
    )


def delete_style_fts(db: Session, collection_id: str) -> None:
    ensure_fts5_tables(db)
    db.execute(
        text("DELETE FROM style_collections_fts WHERE collection_id = :cid"),
        {"cid": collection_id},
    )


def build_fts5_match_query(raw: str) -> str | None:
    folded = fold_vietnamese(raw.strip())
    tokens = re.findall(r"[\w]+", folded, flags=re.UNICODE)
    cleaned = [t.replace('"', "") for t in tokens if len(t) >= 1]
    if not cleaned:
        return None
    return " AND ".join(f'"{t}"*' for t in cleaned[:12])


# ---------- Serializers ----------


def serialize_technique(tech: CreativeTechnique) -> CreativeTechniqueResponse:
    kf_url = None
    if tech.evidence_keyframe and tech.evidence_keyframe.asset_id:
        kf_url = _asset_url(tech.evidence_keyframe.asset_id)
    src_video = tech.source_reference_video
    return CreativeTechniqueResponse(
        id=tech.id,
        name=tech.name,
        category=tech.category,
        category_label=category_label(tech.category),
        explanation=tech.explanation,
        when_to_use=tech.when_to_use,
        do_notes=tech.do_notes,
        dont_notes=tech.dont_notes,
        camera_technique=tech.camera_technique,
        shot_composition=tech.shot_composition,
        camera_movement=tech.camera_movement,
        lighting=tech.lighting,
        color_grading=tech.color_grading,
        editing_rhythm=tech.editing_rhythm,
        transition_technique=tech.transition_technique,
        storytelling_pattern=tech.storytelling_pattern,
        audio_pattern=tech.audio_pattern,
        subtitle_treatment=tech.subtitle_treatment,
        prompt_fragment=tech.prompt_fragment,
        tags=list(tech.tags_json or []),
        user_notes=tech.user_notes,
        user_rating=tech.user_rating,
        is_archived=tech.is_archived,
        source_reference_video_id=tech.source_reference_video_id,
        source_video_title=src_video.title if src_video else None,
        source_video_platform=src_video.platform if src_video else None,
        source_analysis_id=tech.source_analysis_id,
        source_insight_id=tech.source_insight_id,
        evidence_start_ms=tech.evidence_start_ms,
        evidence_end_ms=tech.evidence_end_ms,
        evidence_keyframe_id=tech.evidence_keyframe_id,
        evidence_keyframe_url=kf_url,
        provenance_json=dict(tech.provenance_json or {}),
        collection_ids=[lnk.collection_id for lnk in (tech.collection_links or [])],
        created_at=tech.created_at,
        updated_at=tech.updated_at,
    )


def _resolve_style_cover(style: StyleCollection) -> str | None:
    if style.cover_asset_id:
        return _asset_url(style.cover_asset_id)
    for src in style.sources or []:
        ref = src.reference_video
        if ref:
            if ref.thumbnail_asset_id:
                return _asset_url(ref.thumbnail_asset_id)
            if ref.thumbnail_url:
                return ref.thumbnail_url
    for lnk in style.technique_links or []:
        tech = lnk.technique
        if tech and tech.evidence_keyframe and tech.evidence_keyframe.asset_id:
            return _asset_url(tech.evidence_keyframe.asset_id)
    return None


def serialize_style_item(style: StyleCollection) -> StyleCollectionListItem:
    return StyleCollectionListItem(
        id=style.id,
        name=style.name,
        summary=style.summary,
        category=style.category,
        category_label=category_label(style.category),
        cover_url=_resolve_style_cover(style),
        tags=list(style.tags_json or []),
        user_notes=style.user_notes,
        user_rating=style.user_rating,
        usage_count=style.usage_count,
        is_archived=style.is_archived,
        techniques_count=len(style.technique_links or []),
        sources_count=len(style.sources or []),
        created_at=style.created_at,
        updated_at=style.updated_at,
    )


def serialize_style_detail(style: StyleCollection) -> StyleCollectionDetailResponse:
    techniques = [
        serialize_technique(lnk.technique)
        for lnk in (style.technique_links or [])
        if lnk.technique is not None
    ]
    sources = []
    for s in style.sources or []:
        ref = s.reference_video
        if not ref:
            continue
        sources.append(
            StyleSourceResponse(
                id=s.id,
                reference_video_id=ref.id,
                title=ref.title,
                platform=ref.platform,
                duration_ms=ref.duration_ms,
                thumbnail_url=_asset_url(ref.thumbnail_asset_id) or ref.thumbnail_url,
                source_role=s.source_role,
                notes=s.notes,
                created_at=s.created_at,
            )
        )

    # Synthesize the 6 DNA cards from real linked techniques
    dna: dict[str, list[str]] = {
        "editing": [],
        "camera": [],
        "lighting": [],
        "color_grading": [],
        "audio": [],
        "storytelling": [],
    }
    prompt_templates: list[dict[str, Any]] = []
    example_scenes: list[dict[str, Any]] = []

    def _add_unique(bucket: str, text_val: str) -> None:
        val = text_val.strip()
        if val and val not in dna[bucket]:
            dna[bucket].append(val)

    for t in techniques:
        if t.editing_rhythm:
            _add_unique("editing", t.editing_rhythm)
        if t.transition_technique:
            _add_unique("editing", t.transition_technique)
        if t.category == "fast-paced-editing" and t.explanation:
            _add_unique("editing", t.explanation)

        if t.camera_technique:
            _add_unique("camera", t.camera_technique)
        if t.shot_composition:
            _add_unique("camera", t.shot_composition)
        if t.camera_movement:
            _add_unique("camera", t.camera_movement)
        if t.category == "camera-movement" and t.explanation:
            _add_unique("camera", t.explanation)

        if t.lighting:
            _add_unique("lighting", t.lighting)
        if t.color_grading:
            _add_unique("color_grading", t.color_grading)
        if t.category == "color-grading" and t.explanation:
            _add_unique("color_grading", t.explanation)

        if t.audio_pattern:
            _add_unique("audio", t.audio_pattern)
        if t.category == "sound-design" and t.explanation:
            _add_unique("audio", t.explanation)

        if t.storytelling_pattern:
            _add_unique("storytelling", t.storytelling_pattern)
        if t.category in ("storytelling", "emotional-storytelling", "educational-videos") and t.explanation:
            _add_unique("storytelling", t.explanation)

        if t.prompt_fragment.strip():
            prompt_templates.append(
                {
                    "technique_id": t.id,
                    "title": t.name,
                    "category_label": t.category_label,
                    "prompt_fragment": t.prompt_fragment.strip(),
                }
            )

        if t.evidence_keyframe_url or t.evidence_start_ms is not None:
            example_scenes.append(
                {
                    "technique_id": t.id,
                    "title": t.name,
                    "summary": t.explanation[:160],
                    "keyframe_url": t.evidence_keyframe_url,
                    "start_ms": t.evidence_start_ms,
                    "end_ms": t.evidence_end_ms,
                    "source_reference_video_id": t.source_reference_video_id,
                    "source_video_title": t.source_video_title,
                }
            )

    return StyleCollectionDetailResponse(
        id=style.id,
        name=style.name,
        summary=style.summary,
        category=style.category,
        category_label=category_label(style.category),
        cover_url=_resolve_style_cover(style),
        tags=list(style.tags_json or []),
        user_notes=style.user_notes,
        user_rating=style.user_rating,
        usage_count=style.usage_count,
        is_archived=style.is_archived,
        techniques=techniques,
        sources=sources,
        dna_sections=dna,
        prompt_templates=prompt_templates,
        example_scenes=example_scenes,
        created_at=style.created_at,
        updated_at=style.updated_at,
    )


# ---------- Queries & Loaders ----------


def _technique_query(db: Session):
    return db.query(CreativeTechnique).options(
        selectinload(CreativeTechnique.source_reference_video),
        selectinload(CreativeTechnique.evidence_keyframe),
        selectinload(CreativeTechnique.collection_links),
    )


def _style_query(db: Session):
    return db.query(StyleCollection).options(
        selectinload(StyleCollection.technique_links)
        .selectinload(StyleCollectionTechnique.technique)
        .selectinload(CreativeTechnique.evidence_keyframe),
        selectinload(StyleCollection.technique_links)
        .selectinload(StyleCollectionTechnique.technique)
        .selectinload(CreativeTechnique.source_reference_video),
        selectinload(StyleCollection.technique_links)
        .selectinload(StyleCollectionTechnique.technique)
        .selectinload(CreativeTechnique.collection_links),
        selectinload(StyleCollection.sources).selectinload(StyleSource.reference_video),
    )


def get_technique(db: Session, technique_id: str) -> CreativeTechnique | None:
    return _technique_query(db).filter(CreativeTechnique.id == technique_id).first()


def get_style(db: Session, style_id: str) -> StyleCollection | None:
    return _style_query(db).filter(StyleCollection.id == style_id).first()


# ---------- CreativeTechnique Operations ----------


def list_techniques(
    db: Session,
    *,
    category: str | None = None,
    tag: str | None = None,
    include_archived: bool = False,
    min_rating: int = 0,
    q: str | None = None,
) -> list[CreativeTechniqueResponse]:
    if q and q.strip():
        res = search_knowledge_fts5(
            db,
            q=q,
            category=category,
            tag=tag,
            include_archived=include_archived,
            min_rating=min_rating,
        )
        return res.techniques

    query = _technique_query(db)
    if not include_archived:
        query = query.filter(CreativeTechnique.is_archived.is_(False))
    if category and category != "all":
        query = query.filter(CreativeTechnique.category == normalize_category(category))
    if min_rating > 0:
        query = query.filter(CreativeTechnique.user_rating >= min_rating)

    rows = query.order_by(CreativeTechnique.updated_at.desc()).all()
    if tag and tag.strip():
        needle = tag.strip().lower()
        rows = [r for r in rows if any(t.lower() == needle for t in (r.tags_json or []))]
    return [serialize_technique(r) for r in rows]


def create_technique(db: Session, payload: TechniqueCreate) -> CreativeTechniqueResponse:
    cat = normalize_category(payload.category)
    tech = CreativeTechnique(
        name=payload.name.strip(),
        category=cat,
        explanation=payload.explanation.strip(),
        when_to_use=payload.when_to_use.strip(),
        do_notes=payload.do_notes.strip(),
        dont_notes=payload.dont_notes.strip(),
        camera_technique=payload.camera_technique.strip(),
        shot_composition=payload.shot_composition.strip(),
        camera_movement=payload.camera_movement.strip(),
        lighting=payload.lighting.strip(),
        color_grading=payload.color_grading.strip(),
        editing_rhythm=payload.editing_rhythm.strip(),
        transition_technique=payload.transition_technique.strip(),
        storytelling_pattern=payload.storytelling_pattern.strip(),
        audio_pattern=payload.audio_pattern.strip(),
        subtitle_treatment=payload.subtitle_treatment.strip(),
        prompt_fragment=payload.prompt_fragment.strip(),
        tags_json=clean_tags(payload.tags),
        user_notes=payload.user_notes.strip(),
        user_rating=payload.user_rating,
        source_reference_video_id=payload.source_reference_video_id,
        source_analysis_id=payload.source_analysis_id,
        source_insight_id=payload.source_insight_id,
        evidence_start_ms=payload.evidence_start_ms,
        evidence_end_ms=payload.evidence_end_ms,
        evidence_keyframe_id=payload.evidence_keyframe_id,
        provenance_json={"origin": "MANUAL" if not payload.source_insight_id else "ANALYSIS_INSIGHT"},
    )
    db.add(tech)
    db.flush()

    if payload.collection_id:
        col = db.query(StyleCollection).filter(StyleCollection.id == payload.collection_id).first()
        if col:
            db.add(StyleCollectionTechnique(collection_id=col.id, technique_id=tech.id, priority=1))
            if tech.source_reference_video_id:
                _ensure_style_source(db, col.id, tech.source_reference_video_id)

    index_technique_fts(db, tech)
    db.commit()
    db.expire_all()
    loaded = get_technique(db, tech.id)
    assert loaded is not None
    return serialize_technique(loaded)


def update_technique(
    db: Session, tech: CreativeTechnique, payload: TechniqueUpdate
) -> CreativeTechniqueResponse:
    for field in (
        "name",
        "explanation",
        "when_to_use",
        "do_notes",
        "dont_notes",
        "camera_technique",
        "shot_composition",
        "camera_movement",
        "lighting",
        "color_grading",
        "editing_rhythm",
        "transition_technique",
        "storytelling_pattern",
        "audio_pattern",
        "subtitle_treatment",
        "prompt_fragment",
        "user_notes",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(tech, field, val.strip())

    if payload.category is not None:
        tech.category = normalize_category(payload.category)
    if payload.tags is not None:
        tech.tags_json = clean_tags(payload.tags)
    if payload.user_rating is not None:
        tech.user_rating = payload.user_rating
    if payload.is_archived is not None:
        tech.is_archived = payload.is_archived

    tech.updated_at = _utcnow()
    index_technique_fts(db, tech)
    db.commit()
    db.expire_all()
    loaded = get_technique(db, tech.id)
    assert loaded is not None
    return serialize_technique(loaded)


def delete_technique(db: Session, tech: CreativeTechnique) -> None:
    tid = tech.id
    db.delete(tech)
    delete_technique_fts(db, tid)
    db.commit()


def merge_techniques(db: Session, payload: TechniqueMergeRequest) -> CreativeTechniqueResponse:
    sources = (
        _technique_query(db)
        .filter(CreativeTechnique.id.in_(payload.source_technique_ids))
        .all()
    )
    if len(sources) < 2:
        raise ValueError("Cần ít nhất 2 kỹ thuật hợp lệ để gộp.")

    def _join_field(attr: str) -> str:
        vals = [getattr(s, attr).strip() for s in sources if getattr(s, attr, "").strip()]
        unique: list[str] = []
        for v in vals:
            if v not in unique:
                unique.append(v)
        return "\n".join(unique)

    all_tags = clean_tags([tag for s in sources for tag in (s.tags_json or [])])
    primary = sources[0]
    merged = CreativeTechnique(
        name=payload.merged_name.strip(),
        category=normalize_category(payload.category or primary.category),
        explanation=_join_field("explanation"),
        when_to_use=_join_field("when_to_use"),
        do_notes=_join_field("do_notes"),
        dont_notes=_join_field("dont_notes"),
        camera_technique=_join_field("camera_technique"),
        shot_composition=_join_field("shot_composition"),
        camera_movement=_join_field("camera_movement"),
        lighting=_join_field("lighting"),
        color_grading=_join_field("color_grading"),
        editing_rhythm=_join_field("editing_rhythm"),
        transition_technique=_join_field("transition_technique"),
        storytelling_pattern=_join_field("storytelling_pattern"),
        audio_pattern=_join_field("audio_pattern"),
        subtitle_treatment=_join_field("subtitle_treatment"),
        prompt_fragment=_join_field("prompt_fragment"),
        tags_json=all_tags,
        user_notes=_join_field("user_notes"),
        user_rating=max(s.user_rating for s in sources),
        source_reference_video_id=primary.source_reference_video_id,
        source_analysis_id=primary.source_analysis_id,
        evidence_start_ms=primary.evidence_start_ms,
        evidence_end_ms=primary.evidence_end_ms,
        evidence_keyframe_id=primary.evidence_keyframe_id,
        provenance_json={
            "origin": "MERGED",
            "merged_from_ids": [s.id for s in sources],
            "source_videos": [
                {
                    "reference_video_id": s.source_reference_video_id,
                    "start_ms": s.evidence_start_ms,
                    "end_ms": s.evidence_end_ms,
                }
                for s in sources
                if s.source_reference_video_id
            ],
        },
    )
    db.add(merged)
    db.flush()

    # Carry collection memberships onto merged technique
    linked_cols = {lnk.collection_id for s in sources for lnk in (s.collection_links or [])}
    for cid in linked_cols:
        db.add(StyleCollectionTechnique(collection_id=cid, technique_id=merged.id, priority=1))

    if payload.archive_originals:
        for s in sources:
            s.is_archived = True
            s.updated_at = _utcnow()
            index_technique_fts(db, s)

    index_technique_fts(db, merged)
    db.commit()
    db.expire_all()
    loaded = get_technique(db, merged.id)
    assert loaded is not None
    return serialize_technique(loaded)


def split_technique(
    db: Session, original: CreativeTechnique, payload: TechniqueSplitRequest
) -> list[CreativeTechniqueResponse]:
    created_ids: list[str] = []
    linked_cols = [lnk.collection_id for lnk in (original.collection_links or [])]

    for part in payload.parts:
        child = CreativeTechnique(
            name=part.name.strip(),
            category=normalize_category(part.category or original.category),
            explanation=part.explanation.strip() or original.explanation,
            when_to_use=original.when_to_use,
            do_notes=original.do_notes,
            dont_notes=original.dont_notes,
            camera_technique=original.camera_technique,
            shot_composition=original.shot_composition,
            camera_movement=original.camera_movement,
            lighting=original.lighting,
            color_grading=original.color_grading,
            editing_rhythm=original.editing_rhythm,
            transition_technique=original.transition_technique,
            storytelling_pattern=original.storytelling_pattern,
            audio_pattern=original.audio_pattern,
            subtitle_treatment=original.subtitle_treatment,
            prompt_fragment=part.prompt_fragment.strip() or original.prompt_fragment,
            tags_json=clean_tags(part.tags or list(original.tags_json or [])),
            user_notes=original.user_notes,
            user_rating=original.user_rating,
            source_reference_video_id=original.source_reference_video_id,
            source_analysis_id=original.source_analysis_id,
            source_insight_id=original.source_insight_id,
            evidence_start_ms=original.evidence_start_ms,
            evidence_end_ms=original.evidence_end_ms,
            evidence_keyframe_id=original.evidence_keyframe_id,
            provenance_json={"origin": "SPLIT", "split_from_id": original.id},
        )
        db.add(child)
        db.flush()
        for cid in linked_cols:
            db.add(StyleCollectionTechnique(collection_id=cid, technique_id=child.id, priority=1))
        index_technique_fts(db, child)
        created_ids.append(child.id)

    if payload.archive_original:
        original.is_archived = True
        original.updated_at = _utcnow()
        index_technique_fts(db, original)

    db.commit()
    db.expire_all()
    return [serialize_technique(t) for tid in created_ids if (t := get_technique(db, tid)) is not None]


# ---------- StyleCollection Operations ----------


def _ensure_style_source(
    db: Session,
    collection_id: str,
    reference_video_id: str,
    source_role: str = "Video nguồn minh chứng",
    notes: str = "",
) -> None:
    existing = (
        db.query(StyleSource)
        .filter(
            StyleSource.collection_id == collection_id,
            StyleSource.reference_video_id == reference_video_id,
        )
        .first()
    )
    if existing is None:
        db.add(
            StyleSource(
                collection_id=collection_id,
                reference_video_id=reference_video_id,
                source_role=source_role,
                notes=notes,
            )
        )


def list_styles(
    db: Session,
    *,
    category: str | None = None,
    include_archived: bool = False,
    sort_by: str = "newest",
    q: str | None = None,
) -> list[StyleCollectionListItem]:
    if q and q.strip():
        res = search_knowledge_fts5(
            db, q=q, category=category, include_archived=include_archived
        )
        return res.styles

    query = _style_query(db)
    if not include_archived:
        query = query.filter(StyleCollection.is_archived.is_(False))
    if category and category != "all":
        query = query.filter(StyleCollection.category == normalize_category(category))

    rows = query.order_by(StyleCollection.updated_at.desc()).all()
    items = [serialize_style_item(r) for r in rows]

    if sort_by == "most_sources":
        items.sort(key=lambda x: (x.sources_count, x.techniques_count), reverse=True)
    elif sort_by == "most_used":
        items.sort(key=lambda x: (x.usage_count, x.user_rating), reverse=True)
    elif sort_by == "rating":
        items.sort(key=lambda x: (x.user_rating, x.techniques_count), reverse=True)
    return items


def create_style(db: Session, payload: StyleCollectionCreate) -> StyleCollectionDetailResponse:
    style = StyleCollection(
        name=payload.name.strip(),
        summary=payload.summary.strip(),
        category=normalize_category(payload.category),
        tags_json=clean_tags(payload.tags),
        user_notes=payload.user_notes.strip(),
        user_rating=payload.user_rating,
    )
    db.add(style)
    db.flush()

    for tid in payload.technique_ids:
        tech = db.query(CreativeTechnique).filter(CreativeTechnique.id == tid).first()
        if tech:
            db.add(StyleCollectionTechnique(collection_id=style.id, technique_id=tech.id, priority=1))
            if tech.source_reference_video_id:
                _ensure_style_source(db, style.id, tech.source_reference_video_id)

    for rid in payload.reference_video_ids:
        ref = db.query(ReferenceVideo).filter(ReferenceVideo.id == rid).first()
        if ref:
            _ensure_style_source(db, style.id, ref.id)

    index_style_fts(db, style)
    db.commit()
    db.expire_all()
    loaded = get_style(db, style.id)
    assert loaded is not None
    return serialize_style_detail(loaded)


def update_style(
    db: Session, style: StyleCollection, payload: StyleCollectionUpdate
) -> StyleCollectionDetailResponse:
    if payload.name is not None:
        style.name = payload.name.strip()
    if payload.summary is not None:
        style.summary = payload.summary.strip()
    if payload.category is not None:
        style.category = normalize_category(payload.category)
    if payload.tags is not None:
        style.tags_json = clean_tags(payload.tags)
    if payload.user_notes is not None:
        style.user_notes = payload.user_notes.strip()
    if payload.user_rating is not None:
        style.user_rating = payload.user_rating
    if payload.is_archived is not None:
        style.is_archived = payload.is_archived

    style.updated_at = _utcnow()
    index_style_fts(db, style)
    db.commit()
    db.expire_all()
    loaded = get_style(db, style.id)
    assert loaded is not None
    return serialize_style_detail(loaded)


def delete_style(db: Session, style: StyleCollection) -> None:
    sid = style.id
    db.delete(style)
    delete_style_fts(db, sid)
    db.commit()


def attach_technique_to_style(
    db: Session, style: StyleCollection, payload: AttachTechniqueRequest
) -> StyleCollectionDetailResponse:
    tech = db.query(CreativeTechnique).filter(CreativeTechnique.id == payload.technique_id).first()
    if not tech:
        raise ValueError("Không tìm thấy kỹ thuật sáng tạo yêu cầu.")
    existing = (
        db.query(StyleCollectionTechnique)
        .filter(
            StyleCollectionTechnique.collection_id == style.id,
            StyleCollectionTechnique.technique_id == tech.id,
        )
        .first()
    )
    if existing:
        existing.priority = payload.priority
        existing.usage_notes = payload.usage_notes
    else:
        db.add(
            StyleCollectionTechnique(
                collection_id=style.id,
                technique_id=tech.id,
                priority=payload.priority,
                usage_notes=payload.usage_notes,
            )
        )
    if tech.source_reference_video_id:
        _ensure_style_source(db, style.id, tech.source_reference_video_id)
    style.updated_at = _utcnow()
    db.commit()
    db.expire_all()
    loaded = get_style(db, style.id)
    assert loaded is not None
    return serialize_style_detail(loaded)


def detach_technique_from_style(
    db: Session, style: StyleCollection, technique_id: str
) -> StyleCollectionDetailResponse:
    db.query(StyleCollectionTechnique).filter(
        StyleCollectionTechnique.collection_id == style.id,
        StyleCollectionTechnique.technique_id == technique_id,
    ).delete()
    style.updated_at = _utcnow()
    db.commit()
    db.expire_all()
    loaded = get_style(db, style.id)
    assert loaded is not None
    return serialize_style_detail(loaded)


def attach_source_to_style(
    db: Session, style: StyleCollection, payload: AttachStyleSourceRequest
) -> StyleCollectionDetailResponse:
    ref = db.query(ReferenceVideo).filter(ReferenceVideo.id == payload.reference_video_id).first()
    if not ref:
        raise ValueError("Không tìm thấy video tham khảo yêu cầu.")
    _ensure_style_source(
        db, style.id, ref.id, source_role=payload.source_role, notes=payload.notes
    )
    style.updated_at = _utcnow()
    db.commit()
    db.expire_all()
    loaded = get_style(db, style.id)
    assert loaded is not None
    return serialize_style_detail(loaded)


def detach_source_from_style(
    db: Session, style: StyleCollection, reference_video_id: str
) -> StyleCollectionDetailResponse:
    db.query(StyleSource).filter(
        StyleSource.collection_id == style.id,
        StyleSource.reference_video_id == reference_video_id,
    ).delete()
    style.updated_at = _utcnow()
    db.commit()
    db.expire_all()
    loaded = get_style(db, style.id)
    assert loaded is not None
    return serialize_style_detail(loaded)


# ---------- M2 -> M3 Save Approved Insights to Creative Knowledge Base ----------


def _find_matching_segment(
    segments: list[VideoAnalysisSegment], start_ms: int | None
) -> VideoAnalysisSegment | None:
    if start_ms is None or not segments:
        return None
    for s in segments:
        if s.start_ms <= start_ms <= s.end_ms:
            return s
    return min(segments, key=lambda s: abs(s.start_ms - start_ms))


def save_insights_to_knowledge(
    db: Session, payload: SaveInsightsToKnowledgeRequest
) -> dict[str, Any]:
    ref = (
        db.query(ReferenceVideo)
        .options(
            selectinload(ReferenceVideo.analyses).selectinload(VideoAnalysis.segments),
            selectinload(ReferenceVideo.analyses).selectinload(VideoAnalysis.insights),
        )
        .filter(ReferenceVideo.id == payload.reference_video_id)
        .first()
    )
    if not ref:
        raise ValueError("Không tìm thấy video tham khảo.")
    if not ref.analyses:
        raise ValueError("Video tham khảo chưa có báo cáo phân tích.")

    latest_analysis = ref.analyses[0]
    insights_by_id = {ins.id: ins for ins in latest_analysis.insights}
    chosen: list[CreativeInsight] = []
    for iid in payload.insight_ids:
        ins = insights_by_id.get(iid)
        if ins is not None:
            chosen.append(ins)
    if not chosen:
        raise ValueError("Vui lòng chọn ít nhất một bài học sáng tạo hợp lệ từ báo cáo.")

    # Resolve or create target StyleCollection (only when requested by user)
    target_style: StyleCollection | None = None
    if payload.collection_id:
        target_style = db.query(StyleCollection).filter(StyleCollection.id == payload.collection_id).first()
        if not target_style:
            raise ValueError("Không tìm thấy bộ sưu tập phong cách đã chọn.")
    elif payload.new_collection_name and payload.new_collection_name.strip():
        report = latest_analysis.report_json or {}
        dna = report.get("style_dna") or {}
        default_summary = (
            payload.new_collection_summary
            or report.get("overview")
            or f"Phong cách đúc kết từ video tham khảo '{ref.title}'."
        )
        target_style = StyleCollection(
            name=payload.new_collection_name.strip(),
            summary=str(default_summary).strip(),
            category=normalize_category(payload.new_collection_category),
            cover_asset_id=ref.thumbnail_asset_id,
            tags_json=clean_tags(list(dna.get("key_techniques") or [])[:6]),
        )
        db.add(target_style)
        db.flush()
        index_style_fts(db, target_style)

    now = _utcnow()
    created_or_updated_ids: list[str] = []

    for ins in chosen:
        # Mark explicitly approved by user
        ins.selected_for_kb = True
        ins.approved_at = now

        # Avoid duplicate technique for same insight
        existing_tech = (
            db.query(CreativeTechnique)
            .filter(CreativeTechnique.source_insight_id == ins.id)
            .first()
        )
        if existing_tech is not None:
            tech = existing_tech
        else:
            seg = _find_matching_segment(latest_analysis.segments, ins.start_ms)
            kb_cat = normalize_category(ins.category)
            tech = CreativeTechnique(
                name=ins.title.strip()[:255],
                category=kb_cat,
                explanation=ins.finding.strip(),
                when_to_use=ins.lesson.strip(),
                do_notes=ins.lesson.strip(),
                dont_notes="",
                camera_technique=seg.camera_angle if seg else "",
                camera_movement=seg.camera_movement if seg else "",
                lighting=seg.visual_summary if (seg and ins.category == "VISUAL_LIGHTING") else "",
                color_grading=seg.visual_summary if (seg and ins.category == "COLOR_GRADING") else "",
                editing_rhythm=seg.editing_technique if seg else "",
                storytelling_pattern=ins.lesson if ins.category in ("HOOK", "STORYTELLING") else "",
                audio_pattern=seg.audio_notes if (seg and ins.category == "AUDIO") else "",
                prompt_fragment=(ins.prompt_fragment or "").strip(),
                tags_json=clean_tags([ins.category, category_label(kb_cat)]),
                user_notes=ins.confidence_note or "",
                source_reference_video_id=ref.id,
                source_analysis_id=latest_analysis.id,
                source_insight_id=ins.id,
                evidence_start_ms=ins.start_ms,
                evidence_end_ms=ins.end_ms,
                evidence_keyframe_id=ins.keyframe_id,
                provenance_json={
                    "origin": "ANALYSIS_INSIGHT",
                    "insight_type": ins.insight_type,
                    "confidence_note": ins.confidence_note,
                    "source_video_title": ref.title,
                    "source_video_platform": ref.platform,
                },
            )
            db.add(tech)
            db.flush()
            index_technique_fts(db, tech)

        created_or_updated_ids.append(tech.id)

        if target_style is not None:
            exists_link = (
                db.query(StyleCollectionTechnique)
                .filter(
                    StyleCollectionTechnique.collection_id == target_style.id,
                    StyleCollectionTechnique.technique_id == tech.id,
                )
                .first()
            )
            if not exists_link:
                db.add(
                    StyleCollectionTechnique(
                        collection_id=target_style.id,
                        technique_id=tech.id,
                        priority=1,
                    )
                )

    if target_style is not None:
        _ensure_style_source(db, target_style.id, ref.id, source_role="Video tham khảo phân tích")
        if not target_style.cover_asset_id and ref.thumbnail_asset_id:
            target_style.cover_asset_id = ref.thumbnail_asset_id
        target_style.updated_at = now
        index_style_fts(db, target_style)

    ref.ingest_status = "COMPLETED"
    ref.updated_at = now
    db.commit()
    db.expire_all()

    saved_techniques = [
        serialize_technique(t)
        for tid in created_or_updated_ids
        if (t := get_technique(db, tid)) is not None
    ]
    style_detail = serialize_style_detail(get_style(db, target_style.id)) if target_style else None  # type: ignore[arg-type]

    return {
        "saved_count": len(saved_techniques),
        "techniques": [t.model_dump(mode="json") for t in saved_techniques],
        "style_collection": style_detail.model_dump(mode="json") if style_detail else None,
    }


# ---------- SQLite FTS5 Search & Compare ----------


def search_knowledge_fts5(
    db: Session,
    *,
    q: str,
    category: str | None = None,
    tag: str | None = None,
    include_archived: bool = False,
    min_rating: int = 0,
) -> KnowledgeSearchResponse:
    ensure_fts5_tables(db)
    match_expr = build_fts5_match_query(q)
    if not match_expr:
        return KnowledgeSearchResponse(
            query=q,
            styles=list_styles(db, category=category, include_archived=include_archived),
            techniques=list_techniques(
                db,
                category=category,
                tag=tag,
                include_archived=include_archived,
                min_rating=min_rating,
            ),
        )

    tech_rows = db.execute(
        text(
            """
            SELECT technique_id
            FROM creative_techniques_fts
            WHERE creative_techniques_fts MATCH :expr
            ORDER BY bm25(creative_techniques_fts) ASC
            LIMIT 100
            """
        ),
        {"expr": match_expr},
    ).fetchall()
    tech_ids = [r[0] for r in tech_rows]

    style_rows = db.execute(
        text(
            """
            SELECT collection_id
            FROM style_collections_fts
            WHERE style_collections_fts MATCH :expr
            ORDER BY bm25(style_collections_fts) ASC
            LIMIT 50
            """
        ),
        {"expr": match_expr},
    ).fetchall()
    style_ids = [r[0] for r in style_rows]

    # Fetch hydrated ORM rows preserving BM25 ranking order
    techniques_map = (
        {
            t.id: t
            for t in _technique_query(db).filter(CreativeTechnique.id.in_(tech_ids)).all()
        }
        if tech_ids
        else {}
    )
    matched_techniques: list[CreativeTechniqueResponse] = []
    for tid in tech_ids:
        t = techniques_map.get(tid)
        if not t:
            continue
        if not include_archived and t.is_archived:
            continue
        if category and category != "all" and t.category != normalize_category(category):
            continue
        if min_rating > 0 and t.user_rating < min_rating:
            continue
        if tag and tag.strip() and not any(x.lower() == tag.strip().lower() for x in (t.tags_json or [])):
            continue
        matched_techniques.append(serialize_technique(t))

    # Also include styles that contain matched techniques so searching a technique surfaces its style collection
    extra_style_ids = {
        cid
        for t in matched_techniques
        for cid in t.collection_ids
        if cid not in style_ids
    }
    ordered_style_ids = style_ids + list(extra_style_ids)

    styles_map = (
        {
            s.id: s
            for s in _style_query(db).filter(StyleCollection.id.in_(ordered_style_ids)).all()
        }
        if ordered_style_ids
        else {}
    )
    matched_styles: list[StyleCollectionListItem] = []
    for sid in ordered_style_ids:
        s = styles_map.get(sid)
        if not s:
            continue
        if not include_archived and s.is_archived:
            continue
        if category and category != "all" and s.category != normalize_category(category):
            continue
        if min_rating > 0 and s.user_rating < min_rating:
            continue
        matched_styles.append(serialize_style_item(s))

    return KnowledgeSearchResponse(
        query=q,
        engine="SQLite FTS5",
        styles=matched_styles,
        techniques=matched_techniques,
    )


def compare_knowledge(db: Session, payload: CompareKnowledgeRequest) -> dict[str, Any]:
    styles = []
    for sid in payload.style_ids[:4]:
        s = get_style(db, sid)
        if s:
            styles.append(serialize_style_detail(s).model_dump(mode="json"))
    techniques = []
    for tid in payload.technique_ids[:6]:
        t = get_technique(db, tid)
        if t:
            techniques.append(serialize_technique(t).model_dump(mode="json"))
    return {"styles": styles, "techniques": techniques}
