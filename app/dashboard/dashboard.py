import os
import streamlit as st
import pandas as pd
import plotly.express as px

from app.storage import database as db
from app.security import hash_password, verify_password, encrypt_secret, decrypt_secret
from app.integrations.hevy_client import HevyClient
from app.analytics.report_engine import build_post_workout_report, build_weekly_report
from app.agent.fitness_agent import answer_question

st.set_page_config(page_title="Fitagent", page_icon="💪", layout="wide")


def login_screen():
    st.title("Fitagent")
    st.caption("Your personal fitness intelligence")
    login_tab, signup_tab = st.tabs(["Log in", "Create account"])

    with login_tab:
        with st.form("login_form"):
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Log in", use_container_width=True)
        if submitted:
            user = db.get_user_by_email(email)
            if user and verify_password(password, user["password_hash"]):
                st.session_state.user_id = user["id"]
                st.rerun()
            st.error("Email or password is incorrect.")

    with signup_tab:
        with st.form("signup_form"):
            name = st.text_input("Display name")
            email = st.text_input("Email address", key="signup_email")
            password = st.text_input("Password (at least 10 characters)", type="password", key="signup_password")
            confirm = st.text_input("Confirm password", type="password")
            submitted = st.form_submit_button("Create account", use_container_width=True)
        if submitted:
            if not name.strip() or not email.strip():
                st.error("Enter your name and email.")
            elif password != confirm:
                st.error("Passwords do not match.")
            else:
                try:
                    db.create_user(email, name, hash_password(password))
                    user = db.get_user_by_email(email)
                    st.session_state.user_id = user["id"]
                    st.success("Account created.")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
                except Exception:
                    st.error("Could not create account. The email may already be registered.")


def get_connection_for_user(user_id):
    row = db.get_hevy_connection(user_id)
    if not row:
        return None
    return HevyClient(api_key=decrypt_secret(row["encrypted_api_key"]))


def setup_page(user_id):
    st.subheader("Connect Hevy")
    st.write("Paste your personal Hevy API key. It will be encrypted before being stored.")
    with st.form("hevy_connect"):
        api_key = st.text_input("Hevy API key", type="password")
        submitted = st.form_submit_button("Save Hevy connection")
    if submitted:
        try:
            # Validate the key with a lightweight request before saving it.
            client = HevyClient(api_key=api_key)
            try:
                client.get_workout_count()
            finally:
                client.close()
            db.save_hevy_connection(user_id, encrypt_secret(api_key))
            st.success("Hevy connected successfully.")
            st.rerun()
        except Exception as exc:
            st.error(f"Could not connect to Hevy: {exc}")

    st.divider()
    st.subheader("Fitness preferences")
    settings = db.get_user_settings(user_id)
    with st.form("settings_form"):
        goal_options = {
            "Muscle building": "muscle_building",
            "Fat loss": "fat_loss",
            "Body recomposition": "body_recomposition",
            "Strength": "strength",
            "General fitness": "general_fitness"
        }
        goal_label = next((k for k, v in goal_options.items() if v == settings["fitness_goal"]), "General fitness")
        goal = st.selectbox("Primary goal", list(goal_options), index=list(goal_options).index(goal_label))
        experience = st.selectbox("Training experience", ["beginner", "intermediate", "advanced"],
                                  index=["beginner", "intermediate", "advanced"].index(settings["experience_level"]))
        units = st.selectbox("Preferred units", ["lb", "kg"], index=0 if settings["preferred_units"] == "lb" else 1)
        training_days = st.number_input("Target training days per week", 1, 7, int(settings["training_days"]))
        target_reps = st.number_input("Default progression rep target", 1, 30, int(settings["target_reps"]))
        increment = st.number_input("Default weight increase (lb)", 0.5, 50.0, float(settings["increment_lb"]), step=0.5)
        saved = st.form_submit_button("Save preferences")
    if saved:
        db.update_user_settings(
            user_id, fitness_goal=goal_options[goal], experience_level=experience,
            preferred_units=units, training_days=int(training_days),
            target_reps=int(target_reps), increment_lb=float(increment)
        )
        st.success("Preferences saved.")


def sync_user(user_id):
    client = get_connection_for_user(user_id)
    if not client:
        st.error("Connect your Hevy account in Settings first.")
        return
    try:
        with st.spinner("Synchronizing your Hevy workouts..."):
            before = db.get_workout_ids(user_id)
            count_before = client.get_workout_count()
            workouts = client.get_all_workouts(page_size=10)
            count_after = client.get_workout_count()
            if count_before != count_after or len(workouts) != count_after:
                raise RuntimeError("Hevy workout count changed during sync. Please try again.")
            db.save_workouts(workouts, user_id=user_id)
            db.mark_hevy_synced(user_id)
            new_workouts = [w for w in workouts if str(w.get("id")) not in before]
            all_workouts = db.get_all_workouts(user_id)
            settings = db.get_user_settings(user_id)
            for workout in new_workouts:
                report = build_post_workout_report(all_workouts, workout, settings)
                report_id = db.save_report(
                    user_id, "post_workout", report["title"], report["summary"],
                    report, source_workout_id=workout.get("id")
                )
                db.save_recommendations(user_id, report_id, report["recommendations"])
        st.success(f"Sync complete: {len(workouts)} workouts stored; {len(new_workouts)} new workouts found.")
    except Exception as exc:
        st.error(f"Synchronization failed: {exc}")
    finally:
        client.close()


def main_app(user):
    user_id = user["id"]
    st.sidebar.title("Fitagent")
    st.sidebar.caption(f"Signed in as {user['display_name']}")
    page = st.sidebar.radio("Navigation", ["Overview", "Reports", "Progress", "Settings", "AI Coach"])
    if st.sidebar.button("Log out"):
        st.session_state.pop("user_id", None)
        st.rerun()

    workouts = db.get_all_workouts(user_id)
    reports = db.get_reports(user_id)
    settings = db.get_user_settings(user_id)

    if page == "Settings":
        setup_page(user_id)
        return

    if page == "Overview":
        st.title(f"Welcome back, {user['display_name']}")
        st.caption("Your training, understood.")
        connected = db.get_hevy_connection(user_id) is not None
        col1, col2, col3 = st.columns(3)
        col1.metric("Workouts synced", len(workouts))
        col2.metric("Reports generated", len(reports))
        col3.metric("Hevy connection", "Connected" if connected else "Not connected")
        if connected and st.button("Sync workouts now", type="primary"):
            sync_user(user_id)
            st.rerun()
        elif not connected:
            st.info("Connect your Hevy account in Settings to import your workouts.")
        st.subheader("Latest fitness insights")
        if reports:
            for report in reports[:3]:
                with st.container(border=True):
                    st.markdown(f"**{report['title']}**")
                    st.write(report["summary"])
                    st.caption(report["created_at"])
        else:
            st.info("Your first report will appear after your workouts are synchronized.")
        if workouts:
            st.subheader("Recent training")
            df = pd.DataFrame([
                {"Workout": w.get("title", "Workout"), "Date": (w.get("start_time") or "")[:10]}
                for w in workouts[-8:]
            ])
            st.dataframe(df.iloc[::-1], use_container_width=True, hide_index=True)

    elif page == "Reports":
        st.title("Fitness reports")
        if st.button("Generate weekly report"):
            report = build_weekly_report(workouts, settings)
            report_id = db.save_report(user_id, "weekly", report["title"], report["summary"], report)
            db.save_recommendations(user_id, report_id, report["recommendations"])
            st.success("Weekly report generated.")
            st.rerun()
        if not reports:
            st.info("No reports yet. Sync workouts to generate your first report.")
        for report in reports:
            with st.expander(f"{report['title']} · {report['created_at'][:10]}", expanded=not reports.index(report)):
                st.write(report["summary"])
                data = report["report_data"]
                st.json(data.get("metrics", {}))
                if data.get("recommendations"):
                    st.markdown("**Recommendations**")
                    for rec in data["recommendations"]:
                        st.markdown(f"- **{rec['title']}** — {rec['explanation']} Action: {rec['action']}")
                for limitation in data.get("limitations", []):
                    st.caption(f"Note: {limitation}")

    elif page == "Progress":
        st.title("Training progress")
        if not workouts:
            st.info("Sync your Hevy workouts to see your progress.")
            return
        analyzer = __import__("app.analytics.workout_analyzer", fromlist=["WorkoutAnalyzer"]).WorkoutAnalyzer(workouts)
        summaries = analyzer.get_workout_summary()
        frame = pd.DataFrame(summaries)
        if not frame.empty:
            frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
            st.subheader("Workout volume over time")
            st.plotly_chart(px.line(frame, x="date", y="volume_lb", markers=True,
                                    labels={"date": "Workout date", "volume_lb": "Volume (lb)"}),
                            use_container_width=True)
            st.subheader("Recent workout summaries")
            st.dataframe(frame[["date", "workout", "exercise_count", "working_sets", "volume_lb"]],
                         use_container_width=True, hide_index=True)
        st.caption("Volume is recorded external load (weight × reps), not a direct measure of muscle growth.")

    elif page == "AI Coach":
        st.title("Ask your Fitagent")
        st.caption("Optional AI chat. Your reports and analytics work without an OpenAI key.")
        question = st.text_area("What would you like to understand about your training?")
        if st.button("Ask Fitagent", type="primary", disabled=not question.strip()):
            try:
                context = [{"title": r["title"], "summary": r["summary"], "metrics": r["report_data"].get("metrics", {})} for r in reports[:10]]
                answer = answer_question(question, context, workouts[-10:])
                st.markdown(answer)
            except Exception as exc:
                st.error(str(exc))


def main():
    db.initialize_database()
    user_id = st.session_state.get("user_id")
    user = db.get_user_by_id(user_id) if user_id else None
    if not user:
        st.session_state.pop("user_id", None)
        login_screen()
    else:
        main_app(user)


if __name__ == "__main__":
    main()
