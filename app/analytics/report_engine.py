from datetime import datetime, timedelta, timezone
from app.analytics.workout_analyzer import WorkoutAnalyzer
from app.analytics.progression_tracker import ProgressionTracker


def _parse_date(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed
    except (ValueError, AttributeError):
        return None


def _volume_for(workouts):
    return WorkoutAnalyzer(workouts).get_total_volume()


def build_post_workout_report(workouts, workout, settings=None):
    settings = settings or {}
    workout_id = workout.get("id")
    analyzer = WorkoutAnalyzer([workout])
    summary = analyzer.get_workout_summary()[0] if analyzer.get_workout_summary() else {}
    all_exercises = [e.get("title") for e in workout.get("exercises", []) if e.get("title")]
    progression = ProgressionTracker(
        workouts,
        exercise_settings={
            name: {
                "target_reps": settings.get("target_reps", 12),
                "increment_lb": settings.get("increment_lb", 5)
            } for name in all_exercises
        }
    )
    recommendations = []
    progression_results = []
    for name in sorted(set(all_exercises)):
        result = progression.get_recommendation(name)
        progression_results.append(result)
        if result["status"] == "increase_weight":
            recommendations.append({
                "category": "progression",
                "title": f"Consider increasing {name}",
                "explanation": result["message"],
                "action": f"Try {result['recommended_weight_lb']} lb next time, if the movement remains controlled."
            })
        elif result["status"] == "maintain_weight":
            recommendations.append({
                "category": "progression",
                "title": f"Continue progressing {name}",
                "explanation": result["message"],
                "action": "Keep the current load and work toward the target reps on every working set."
            })
    date_label = (workout.get("start_time") or "your latest session")[:10]
    title = f"Workout report — {date_label}"
    volume_lb = summary.get("volume_lb", 0)
    summary_text = (
        f"You completed {summary.get('working_sets', 0)} working sets across "
        f"{summary.get('exercise_count', 0)} exercises, with approximately "
        f"{volume_lb:,.0f} lb of recorded volume. Review the exercise-level "
        "progression notes below before your next session."
    )
    return {
        "report_type": "post_workout",
        "source_workout_id": workout_id,
        "title": title,
        "summary": summary_text,
        "metrics": summary,
        "progression": progression_results,
        "recommendations": recommendations,
        "limitations": [
            "Training volume is an external-load estimate (weight × reps), not a direct measure of muscle stimulus.",
            "Progression recommendations use the configured rep target and the latest recorded working sets.",
            "Exercise names and muscle groups are not inferred unless an explicit mapping is available."
        ]
    }


def build_weekly_report(workouts, settings=None, now=None):
    settings = settings or {}
    now = now or datetime.now(timezone.utc)
    start = now - timedelta(days=7)
    previous_start = now - timedelta(days=14)
    current, previous = [], []
    for workout in workouts:
        date = _parse_date(workout.get("start_time"))
        if date and start <= date <= now:
            current.append(workout)
        elif date and previous_start <= date < start:
            previous.append(workout)

    current_metrics = _volume_for(current)
    previous_metrics = _volume_for(previous)
    previous_volume = previous_metrics["total_volume_kg"]
    current_volume = current_metrics["total_volume_kg"]
    delta_pct = None if previous_volume == 0 else round(
        ((current_volume - previous_volume) / previous_volume) * 100, 1
    )

    recommendations = []
    if not current:
        recommendations.append({
            "category": "consistency",
            "title": "Log a workout to start this week's review",
            "explanation": "No workouts were found in the last seven days.",
            "action": "Complete and sync your next planned session."
        })
    elif len(current) < int(settings.get("training_days", 3)):
        recommendations.append({
            "category": "consistency",
            "title": "Review your weekly training schedule",
            "explanation": f"You logged {len(current)} workouts in the last seven days; your configured target is {settings.get('training_days', 3)}.",
            "action": "If this was an unusually busy week, resume your normal schedule rather than trying to make up every missed session."
        })
    if delta_pct is not None:
        trend = "increased" if delta_pct > 0 else "decreased" if delta_pct < 0 else "stayed the same"
        volume_observation = f"Recorded training volume {trend} by {abs(delta_pct)}% versus the previous seven days."
    else:
        volume_observation = "There is not enough previous-week volume to calculate a week-over-week comparison."

    summary_text = (
        f"You completed {len(current)} workouts in the last seven days, with "
        f"{current_metrics['total_sets']} recorded working sets and "
        f"{current_metrics['total_volume_lb']:,.0f} lb of external-load volume. "
        f"{volume_observation}"
    )
    return {
        "report_type": "weekly",
        "title": "Your weekly fitness report",
        "summary": summary_text,
        "metrics": {
            "workouts": len(current),
            "working_sets": current_metrics["total_sets"],
            "volume_kg": current_volume,
            "volume_lb": current_metrics["total_volume_lb"],
            "previous_week_workouts": len(previous),
            "previous_week_volume_kg": previous_volume,
            "volume_change_percent": delta_pct
        },
        "recommendations": recommendations,
        "limitations": [
            "This report uses a rolling seven-day window.",
            "Volume is calculated from recorded normal sets with positive weight and repetitions.",
            "A change in volume alone does not establish whether training quality or muscle growth improved."
        ]
    }
