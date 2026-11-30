"""Shell School — Personalized terminal education.

Curriculum tracks, lessons, quizzes, practice mode, progress tracking,
achievements, and graduation. Integrates with ShellSpeak for explanations.
"""
from __future__ import annotations

from .curriculum import SCHOOL_TRACKS, get_track, get_lesson, Track, Lesson
from .progress import SchoolProgress, load_progress, save_progress
from .achievements import ACHIEVEMENTS, Achievement, check_achievements
from .practice import PracticeSession, run_practice
from .recommend import recommend_lessons

__all__ = [
    "SCHOOL_TRACKS",
    "get_track",
    "get_lesson",
    "Track",
    "Lesson",
    "SchoolProgress",
    "load_progress",
    "save_progress",
    "ACHIEVEMENTS",
    "Achievement",
    "check_achievements",
    "PracticeSession",
    "run_practice",
    "recommend_lessons",
]