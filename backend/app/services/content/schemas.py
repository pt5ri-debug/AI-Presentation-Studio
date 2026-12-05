"""JSON Schemas the content engine requires from the model.

They cover the subset the Phase 3 validator understands (objects, arrays,
required, properties, items, enum). A provider that cannot honour structured
output fails the job instead of writing prose into a content table.
"""

from __future__ import annotations

from typing import Any

STRING = {"type": "string"}
STRING_LIST = {"type": "array", "items": STRING}
BLOOM = {
    "type": "string",
    "enum": ["remember", "understand", "apply", "analyze", "evaluate", "create"],
}
PRIORITY = {"type": "string", "enum": ["low", "normal", "high", "critical"]}
DIFFICULTY = {
    "type": "string",
    "enum": ["beginner", "intermediate", "advanced", "expert"],
}

TOPIC_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["topics"],
    "properties": {
        "topics": {
            "type": "array",
            "items": {
                "type": "object",
                "required": [
                    "topic_id",
                    "title",
                    "introduction",
                    "detailed_explanation",
                    "summary",
                ],
                "properties": {
                    "topic_id": STRING,
                    "title": STRING,
                    "introduction": STRING,
                    "prerequisites": STRING,
                    "key_concepts": STRING_LIST,
                    "detailed_explanation": STRING,
                    "procedures": STRING_LIST,
                    "common_mistakes": STRING_LIST,
                    "best_practices": STRING_LIST,
                    "discussion_questions": STRING_LIST,
                    "key_takeaways": STRING_LIST,
                    "summary": STRING,
                },
            },
        }
    },
}

OBJECTIVE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["objectives"],
    "properties": {
        "objectives": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["topic_id", "description", "measurable_action", "bloom_level"],
                "properties": {
                    "topic_id": STRING,
                    "description": STRING,
                    "measurable_action": STRING,
                    "bloom_level": BLOOM,
                    "assessment_method": STRING,
                    "priority": PRIORITY,
                },
            },
        }
    },
}

GUIDE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["preparation", "opening", "sequence", "closing"],
    "properties": {
        "preparation": STRING,
        "materials": STRING_LIST,
        "opening": STRING,
        "sequence": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["minutes", "activity"],
                "properties": {
                    "minutes": {"type": "integer"},
                    "activity": STRING,
                    "notes": STRING,
                },
            },
        },
        "key_points": STRING_LIST,
        "suggested_explanations": STRING_LIST,
        "questions": STRING_LIST,
        "expected_responses": STRING_LIST,
        "misconceptions": STRING_LIST,
        "demonstration": STRING,
        "facilitation": STRING,
        "time_management": STRING,
        "transitions": STRING_LIST,
        "knowledge_checks": STRING_LIST,
        "closing": STRING,
    },
}

MATERIAL_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["notes"],
    "properties": {
        "notes": STRING,
        "summaries": STRING_LIST,
        "definitions": STRING_LIST,
        "examples": STRING_LIST,
        "exercises": STRING_LIST,
        "reference_list": STRING_LIST,
        "practice_questions": STRING_LIST,
        "note_areas": STRING,
    },
}

ASSESSMENT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["questions"],
    "properties": {
        "questions": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["kind", "text"],
                "properties": {
                    "kind": {
                        "type": "string",
                        "enum": [
                            "multiple_choice",
                            "true_false",
                            "short_answer",
                            "technical",
                            "practical",
                            "case_study",
                            "scenario",
                            "knowledge_check",
                            "final_assessment",
                        ],
                    },
                    "text": STRING,
                    "options": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["text", "is_correct"],
                            "properties": {"text": STRING, "is_correct": {"type": "boolean"}},
                        },
                    },
                    "correct_answer": STRING,
                    "explanation": STRING,
                    "difficulty": DIFFICULTY,
                    "points": {"type": "number"},
                    "rubric": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["criterion"],
                            "properties": {
                                "criterion": STRING,
                                "description": STRING,
                                "points": {"type": "number"},
                            },
                        },
                    },
                    "learner_visible": {"type": "boolean"},
                },
            },
        }
    },
}

SCOPE_SCHEMAS = {
    "program": TOPIC_SCHEMA,
    "day": TOPIC_SCHEMA,
    "session": TOPIC_SCHEMA,
    "topic": TOPIC_SCHEMA,
    "section": TOPIC_SCHEMA,
    "objectives": OBJECTIVE_SCHEMA,
    "guide": GUIDE_SCHEMA,
    "learner_materials": MATERIAL_SCHEMA,
    "assessment": ASSESSMENT_SCHEMA,
}

SCOPE_TEMPLATES = {
    "program": "content_topic",
    "day": "content_topic",
    "session": "content_topic",
    "topic": "content_topic",
    "section": "content_topic",
    "objectives": "content_objectives",
    "guide": "trainer_guide",
    "learner_materials": "learner_material",
    "assessment": "assessment_items",
}
