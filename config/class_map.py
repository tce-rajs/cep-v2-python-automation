"""Class, topic, and server feature maps for QA and Ultra."""
from config.test_data import get_env_name

QA_CLASS_MAP = {
    "default": {
        "account": "VALID_PIN",
        "grade": "Class 11",
        "division": "A",
        "subject": "Geography",
        "chapter_index": 0,
        "topic_index": 0,
    },
    "principalReports": {
        "account": "PRINCIPAL_PIN",
        "skip_class_selection": True,
    },
    "secondTeacherAccess": {
        "account": "VALID_PIN_2",
        "skip_class_selection": True,
    },
    "noClassTeacher": {
        "account": "PLAN_PIN",
        "skip_class_selection": True,
    },
    "scratchBoard": {
        "account": "VALID_PIN",
        "grade": "Class 9",
        "division": "A",
        "subject": "Science",
        "chapter_index": 7,
        "topic_index": 1,
        "topic_label": "8.2",
    },
    "ebook": {
        "account": "VALID_PIN",
        "grade": "Class 11",
        "division": "A",
        "subject": "Mathematics",
        "chapter_index": 0,
        "topic_index": 0,
    },
    "playlistGeneral": {
        "account": "VALID_PIN",
        "grade": "Class 12",
        "division": "A",
        "subject": "Physics",
        "chapter_index": 0,
        "topic_index": 0,
        "topic_label": "1.1",
    },
    "webLink": {
        "account": "VALID_PIN",
        "grade": "Class 11",
        "division": "A",
        "subject": "Geography",
        "chapter_index": 0,
        "topic_index": 0,
        "topic_label": "1.1",
    },
    "playlistSecondTopic": {
        "account": "VALID_PIN",
        "grade": "Class 12",
        "division": "A",
        "subject": "Physics",
        "chapter_index": 0,
        "topic_index": 1,
    },
    "library": {
        "account": "VALID_PIN",
        "grade": "Class 12",
        "division": "A",
        "subject": "Physics",
        "chapter_index": 0,
        "topic_index": 4,
    },
    "compassExploreIt": {
        "account": "VALID_PIN",
        "grade": "Class 11",
        "division": "A",
        "subject": "Mathematics",
        "chapter_index": 0,
        "topic_index": 0,
    },
    "compassNoAnalyseIt": {
        "account": "VALID_PIN",
        "grade": "Class 12",
        "division": "A",
        "subject": "Physics",
        "chapter_index": 1,
        "topic_index": 0,
    },
    "compassRevisionTest": {
        "account": "VALID_PIN",
        "grade": "Class 10",
        "division": "A",
        "subject": "Science",
        "chapter_index": 2,
        "topic_index": 3,
    },
    "navigationBoundary": {
        "account": "VALID_PIN",
        "grade": "Class 9",
        "division": "A",
        "subject": "Hindi Language",
        "chapter_index": 0,
        "topic_index": 0,
    },
    "noAttendanceClass": {
        "account": "VALID_PIN",
        "grade": "Class 11",
        "division": "A",
        "subject": "Accountancy",
        "chapter_index": 2,
        "topic_index": 0,
    },
    "attendanceReadOnly": {
        "account": "VALID_PIN_2",
        "grade": "Class 9",
        "division": "A",
        "subject": "Science",
        "chapter_index": 0,
        "topic_index": 0,
    },
    "codeEditor": {
        "account": "VALID_PIN",
        "grade": "Class 12",
        "division": "A",
        "subject": "Computer Science",
        "chapter_index": 0,
        "topic_index": 0,
    },
    "quizTopic": {
        "account": "VALID_PIN",
        "grade": "Class 12",
        "division": "A",
        "subject": "Computer Science",
        "chapter_index": 0,
        "topic_index": 1,
        "topic_label": "1.2",
    },
    "checkpointTopic": {
        "account": "VALID_PIN",
        "grade": "Class 10",
        "division": "A",
        "subject": "Science",
        "chapter_index": 0,
        "topic_index": 0,
    },
    "teachMathSets": {
        "account": "VALID_PIN",
        "grade": "Class 11",
        "division": "A",
        "subject": "Mathematics",
        "chapter_index": 0,
        "topic_index": 0,
        "topic_label": "1.1",
    },
    "editableScience102": {
        "account": "VALID_PIN",
        "grade": "Class 9",
        "division": "A",
        "subject": "Science",
        "chapter_index": 9,
        "topic_index": 1,
        "topic_label": "10.2",
    },
    "emptyEbookResources": {
        "account": "VALID_PIN",
        "grade": "Class 8",
        "division": "A",
        "subject": "Science",
        "chapter_index": 0,
        "topic_index": 0,
        "topic_label": "1.1",
    },
    "planModeScience": {
        "account": "VALID_PIN",
        "grade": "Class 9",
        "division": "",
        "subject": "Science",
        "chapter_label": "Force and Laws of Motion",
        "skip_class_selection": True,
    },
}

ULTRA_CLASS_MAP = {
    **QA_CLASS_MAP,
    "default": {
        "account": "VALID_PIN",
        "grade": "Class 12",
        "division": "A",
        "subject": "Computer Science",
        "chapter_index": 0,
        "topic_index": 0,
        "topic_label": "1.1",
    },
    "scratchBoard": {
        "account": "VALID_PIN",
        "grade": "Class 12",
        "division": "A",
        "subject": "Computer Science",
        "chapter_index": 0,
        "topic_index": 0,
        "topic_label": "1.1",
    },
    "editableScience102": {
        "account": "VALID_PIN",
        "grade": "Class 12",
        "division": "A",
        "subject": "Computer Science",
        "chapter_index": 0,
        "topic_index": 0,
        "topic_label": "1.1",
    },
    "webLink": {
        "account": "VALID_PIN",
        "grade": "Class 12",
        "division": "A",
        "subject": "Computer Science",
        "chapter_index": 0,
        "topic_index": 0,
        "topic_label": "1.1",
    },
    "playlistGeneral": {
        "account": "VALID_PIN",
        "grade": "Class 12",
        "division": "A",
        "subject": "Computer Science",
        "chapter_index": 0,
        "topic_index": 7,
        "topic_title": "Arguments and Parameters",
    },
    "quizTopic": {
        "account": "VALID_PIN",
        "grade": "Class 12",
        "division": "A",
        "subject": "Computer Science",
        "chapter_index": 0,
        "topic_index": 7,
        "topic_title": "Arguments and Parameters",
    },
    "playlistSecondTopic": {
        "account": "VALID_PIN",
        "grade": "Class 12",
        "division": "A",
        "subject": "Physics",
        "chapter_index": 0,
        "topic_index": 1,
    },
    "library": {
        "account": "VALID_PIN",
        "grade": "Class 12",
        "division": "A",
        "subject": "Physics",
        "chapter_index": 0,
        "topic_index": 4,
    },
    "ebook": {
        "account": "VALID_PIN",
        "grade": "Class 11",
        "division": "A",
        "subject": "Mathematics",
        "chapter_index": 0,
        "topic_index": 0,
        "topic_label": "1.1",
    },
    "compassExploreIt": {
        "account": "VALID_PIN",
        "grade": "Class 11",
        "division": "A",
        "subject": "Mathematics",
        "chapter_index": 0,
        "topic_index": 0,
        "topic_label": "1.1",
    },
    "teachMathSets": {
        "account": "VALID_PIN",
        "grade": "Class 11",
        "division": "A",
        "subject": "Mathematics",
        "chapter_index": 0,
        "topic_index": 0,
        "topic_label": "1.1",
    },
    "emptyEbookResources": {
        "account": "VALID_PIN",
        "grade": "Class 8",
        "division": "A",
        "subject": "Science",
        "chapter_index": 1,
        "topic_index": 0,
        "topic_label": "2.1",
    },
    "planModeScience": {
        "account": "VALID_PIN",
        "grade": "Class 12",
        "division": "",
        "subject": "Computer Science",
        "chapter_label": "1. Functions",
        "skip_class_selection": True,
    },
}

QA_ENV_SETTINGS = {
    "env_name": "qa",
    "supports_action_island": True,
    "supports_saved_header_badge": True,
    "supports_plan_mode": True,
    "skip_attendance": False,
    "scratch_topic_a": ("Class 9", "A", "Science", 7, 1),
    "scratch_topic_a_label": "8.2",
    "scratch_topic_b": ("Class 9", "A", "Science", 7, 0),
    "scratch_topic_b_label": "8.1",
    "scratch_other_topic": ("Class 9", "A", "Science", 8, 1),
    "other_class_topic": ("Class 12", "A", "Physics", 0, 0),
    "curriculum_search": {
        "grade": "Class 8",
        "division": "A",
        "subject": "Science",
        "term": "Irrigation",
        "match_pattern": "irrigation",
    },
    "plan": {
        "grade": "Class 9",
        "subject": "Science",
        "chapter_pattern": r"Force And Laws Of Motion",
        "topic_pattern": r"Topic 2\s+Force",
        "qb_chapter_label": "Chapter 8. Force and Laws of Motion",
        "qb_topic_label": "2. Force",
        "qb_question_pattern": r"Force",
        "add_resource_search": "force",
        "add_resource_title": "Types of Forces",
        "max_upload_size_mb": 20,
    },
}

ULTRA_ENV_SETTINGS = {
    "env_name": "ultra",
    "supports_action_island": False,
    "supports_saved_header_badge": False,
    "supports_plan_mode": True,
    "skip_attendance": True,
    "scratch_topic_a": ("Class 12", "A", "Computer Science", 0, 0),
    "scratch_topic_a_label": "1.1",
    "scratch_topic_b": ("Class 12", "A", "Computer Science", 0, 1),
    "scratch_topic_b_label": "1.2",
    "scratch_other_topic": ("Class 12", "A", "Computer Science", 0, 2),
    "other_class_topic": ("Class 12", "A", "Physics", 0, 0),
    "curriculum_search": {
        "grade": "Class 12",
        "division": "A",
        "subject": "Computer Science",
        "term": "Arguments",
        "match_pattern": "arguments",
    },
    "plan": {
        "grade": "Class 12",
        "subject": "Computer Science",
        "chapter_pattern": r"1\.\s*Functions",
        "topic_pattern": r"Topic 1\s+Introduction To Functions",
        "qb_chapter_label": "1. Functions",
        "qb_topic_label": "1. Introduction to Functions",
        "qb_question_pattern": r"Function|Python|return|def",
        "add_resource_search": "function",
        "add_resource_title": "Introduction to Functions",
        "max_upload_size_mb": 10,
    },
}


def get_env_settings() -> dict:
    env = get_env_name()
    if env == "ultra":
        return ULTRA_ENV_SETTINGS
    if env == "localhost":
        return {**QA_ENV_SETTINGS, "env_name": "localhost", "supports_plan_mode": False}
    return QA_ENV_SETTINGS


def get_class_map(key: str = "default") -> dict:
    active_map = ULTRA_CLASS_MAP if get_env_name() == "ultra" else QA_CLASS_MAP
    if key not in active_map:
        raise KeyError(f'Unknown class-map key "{key}"')
    return {"key": key, **active_map[key]}


def data_missing(detail: str) -> AssertionError:
    """Error raised when configured test data is absent on the server."""
    return AssertionError(f"DATA MISSING: {detail}")


QA_PLAYER_TOPICS = {
    "arguments": {
        "grade": "Class 12",
        "division": "A",
        "subject": "Computer Science",
        "topic_label": "1.2 | Arguments and Parameters",
        "topic": True,
        "playlist": True,
    },
    "ebook": {
        "grade": "Class 11",
        "division": "A",
        "subject": "Mathematics",
        "chapter_index": 0,
        "topic_index": 0,
        "topic": True,
        "playlist": True,
    },
    "imageAndWeblink": {
        "grade": "Class 12",
        "division": "A",
        "subject": "Physics",
        "chapter_index": 0,
        "topic_index": 0,
        "topic": True,
        "playlist": True,
    },
    "interactive": {
        "grade": "Class 12",
        "division": "A",
        "subject": "Physics",
        "chapter_index": 0,
        "topic_index": 1,
        "topic": True,
        "playlist": True,
    },
    "checkpoint": {
        "grade": "Class 10",
        "division": "A",
        "subject": "Science",
        "chapter_index": 0,
        "topic_index": 0,
        "topic": True,
        "playlist": True,
    },
    "unsupported": {
        "grade": "Class 9",
        "division": "A",
        "subject": "Science",
        "chapter_index": 0,
        "topic_index": 0,
        "topic": True,
        "playlist": True,
    },
}

ULTRA_PLAYER_TOPICS = {
    **QA_PLAYER_TOPICS,
    "unsupported": {
        "grade": "Class 11",
        "division": "A",
        "subject": "Mathematics",
        "chapter_index": 0,
        "topic_index": 0,
        "topic": True,
        "playlist": True,
    },
}


def get_player_topics() -> dict:
    return ULTRA_PLAYER_TOPICS if get_env_name() == "ultra" else QA_PLAYER_TOPICS
