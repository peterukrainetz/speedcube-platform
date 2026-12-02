"""Cube Timer -- Flask front end for the Milestone 2 database."""
import os
import re

import mysql.connector
from flask import Flask, flash, redirect, render_template, request, session, url_for

import db
import queries

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-secret")


# ---------------------------------------------------------------- helpers
def format_ms(ms):
    """14532 -> '14.532', 83210 -> '1:23.210'."""
    if ms is None:
        return "—"
    ms = int(ms)
    minutes, rest = divmod(ms, 60000)
    seconds, millis = divmod(rest, 1000)
    if minutes:
        return f"{minutes}:{seconds:02d}.{millis:03d}"
    return f"{seconds}.{millis:03d}"


def parse_time(text):
    """'14.532' / '1:02.5' / '14' -> milliseconds. Raises ValueError."""
    text = (text or "").strip()
    m = re.fullmatch(r"(?:(\d+):)?(\d+)(?:\.(\d{1,3}))?", text)
    if not m:
        raise ValueError("Time must look like 14.532 or 1:02.345")
    minutes = int(m.group(1) or 0)
    seconds = int(m.group(2))
    millis = int((m.group(3) or "0").ljust(3, "0"))
    if m.group(1) and seconds >= 60:
        raise ValueError("Seconds must be below 60 when minutes are given")
    total = (minutes * 60 + seconds) * 1000 + millis
    if total <= 0:
        raise ValueError("Time must be greater than zero")
    return total


def to_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def db_error_text(err):
    """The message from a SIGNAL (trigger / procedure) or a constraint."""
    return getattr(err, "msg", None) or str(err)


app.jinja_env.filters["ms"] = format_ms


@app.context_processor
def inject_globals():
    try:
        all_users = queries.users()
    except mysql.connector.Error:
        all_users = []
    me_id = session.get("me")
    me = next((u for u in all_users if u["USER_ID"] == me_id), None)
    if me is None and all_users:
        me = all_users[0]
        session["me"] = me["USER_ID"]
    return {"all_users": all_users, "me": me}


@app.errorhandler(mysql.connector.Error)
def handle_db_error(err):
    return render_template("error.html", message=db_error_text(err)), 500


def back(default="home"):
    return redirect(request.referrer or url_for(default))


# ------------------------------------------------------------------ pages
@app.route("/")
def home():
    return render_template("home.html", stats=queries.counts())


@app.route("/switch-user", methods=["POST"])
def switch_user():
    uid = to_int(request.form.get("user_id"))
    if uid and queries.user_by_id(uid):
        session["me"] = uid
    return back()


@app.route("/solves")
def solves():
    user_id = to_int(request.args.get("user_id"))
    cube_id = to_int(request.args.get("cube_id"))
    return render_template(
        "solves.html",
        rows=queries.all_solves(user_id, cube_id),
        cubes=queries.cube_types(),
        sel_user=user_id,
        sel_cube=cube_id,
        solvers=queries.solve_users(),
    )


@app.route("/fastest")
def fastest():
    return render_template("fastest.html", rows=queries.fastest_solves())


@app.route("/leaderboard")
def leaderboard():
    cubes = queries.cube_types()
    cube_id = to_int(request.args.get("cube_id")) or (cubes[0]["CUBE_ID"] if cubes else None)
    limit = min(max(to_int(request.args.get("limit")) or 5, 1), 100)
    rows = queries.leaderboard(cube_id, limit) if cube_id else []
    return render_template("leaderboard.html", rows=rows, cubes=cubes, sel_cube=cube_id, limit=limit)


@app.route("/users/<int:user_id>")
def profile(user_id):
    user = queries.user_by_id(user_id)
    if not user:
        flash("No such user.", "error")
        return redirect(url_for("home"))
    used = {}
    for r in queries.solve_algorithms(user_id):
        used.setdefault(r["SOLVE_ID"], []).append(r)
    return render_template(
        "profile.html",
        user=user,
        solves=queries.user_solves(user_id),
        algs=queries.user_algorithms(user_id),
        used=used,
        friend_count=queries.friend_count(user_id),
        friends=queries.friends_of(user_id),
    )


@app.route("/friends", methods=["GET", "POST"])
def friends():
    me = inject_globals()["me"]
    if request.method == "POST":
        recipient = to_int(request.form.get("recipient_id"))
        try:
            queries.send_friend_request(me["USER_ID"], recipient)
            flash("Friend request sent.", "ok")
        except mysql.connector.Error as err:
            flash(f"Database says: {db_error_text(err)}", "error")
        return redirect(url_for("friends"))
    return render_template(
        "friends.html",
        friends=queries.friends_of(me["USER_ID"]),
        incoming=queries.incoming_requests(me["USER_ID"]),
        outgoing=queries.outgoing_requests(me["USER_ID"]),
    )


@app.route("/friends/accept", methods=["POST"])
def accept_friend():
    me = inject_globals()["me"]
    requester = to_int(request.form.get("requester_id"))
    try:
        queries.accept_request(requester, me["USER_ID"])
        flash("Friend request accepted.", "ok")
    except mysql.connector.Error as err:
        flash(f"Database says: {db_error_text(err)}", "error")
    return redirect(url_for("friends"))


@app.route("/solves/new", methods=["GET", "POST"])
def new_solve():
    me = inject_globals()["me"]
    if request.method == "POST":
        try:
            time_ms = parse_time(request.form.get("time"))
            cube_id = to_int(request.form.get("cube_id"))
            if not cube_id:
                raise ValueError("Pick a cube type")
            scramble = (request.form.get("scramble") or "").strip() or None
            if scramble and len(scramble) > 100:
                raise ValueError("Scramble is longer than 100 characters")
            penalty = request.form.get("penalty") or None
            if penalty not in (None, "+2", "DNF"):
                raise ValueError("Invalid penalty")
            alg_ids = [a for a in (to_int(x) for x in request.form.getlist("alg_ids")) if a]
            notes = (request.form.get("notes") or "").strip()[:150] or None
            solve_id = queries.add_solve(me["USER_ID"], cube_id, time_ms, scramble, penalty, alg_ids, notes)
            flash(f"Solve #{solve_id} saved: {format_ms(time_ms)}.", "ok")
            return redirect(url_for("profile", user_id=me["USER_ID"]))
        except ValueError as err:
            flash(str(err), "error")
        except mysql.connector.Error as err:
            flash(f"Database says: {db_error_text(err)}", "error")
    return render_template("new_solve.html", cubes=queries.cube_types(), algs=queries.algorithms())


@app.route("/algorithms", methods=["GET", "POST"])
def algorithms():
    me = inject_globals()["me"]
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        notation = (request.form.get("notation") or "").strip()
        description = (request.form.get("description") or "").strip() or None
        cube_id = to_int(request.form.get("cube_id"))
        if not notation:
            flash("Notation is required.", "error")
        elif len(notation) > 100 or len(name) > 20 or (description and len(description) > 150):
            flash("Too long: name max 20, notation max 100, description max 150 characters.", "error")
        else:
            try:
                queries.add_algorithm(me["USER_ID"], name or None, notation, description, cube_id)
                flash("Algorithm saved.", "ok")
            except mysql.connector.Error as err:
                flash(f"Database says: {db_error_text(err)}", "error")
        return redirect(url_for("algorithms"))
    cube_id = to_int(request.args.get("cube_id"))
    return render_template(
        "algorithms.html",
        rows=queries.algorithms(cube_id),
        cubes=queries.cube_types(),
        sel_cube=cube_id,
    )


@app.route("/reports")
def reports():
    return render_template(
        "reports.html",
        best_cube=queries.report_best_per_cube(),
        best_user=queries.report_best_per_user(),
        sub10=queries.report_sub10_3x3(),
        friend_counts=queries.report_friend_counts(),
        latest=queries.report_latest_cube(),
    )


@app.route("/reset", methods=["POST"])
def reset():
    db.reset_database()
    session.clear()
    flash("Demo data reset to the original sample data.", "ok")
    return redirect(url_for("home"))


if __name__ == "__main__":
    app.run(debug=True)
