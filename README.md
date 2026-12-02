# Cube Timer: front end for the Milestone 2 database

A small Flask app that sits on top of your MySQL database. Every page maps to
SQL from your milestone, so the app doubles as a demo of the schema, the
queries, the trigger, and the stored procedures.

## Setup

1. Make sure MySQL is running and you have a database called `ll_pukrainetz`
   (or pick another name, see below).
2. Install the dependencies:

   ```
   pip install -r requirements.txt
   ```

3. Tell the app how to connect (all optional, defaults shown):

   ```
   export DB_HOST=localhost
   export DB_PORT=3306
   export DB_USER=root
   export DB_PASSWORD=your_password
   export DB_NAME=ll_pukrainetz
   ```

   On Windows PowerShell use `$env:DB_PASSWORD = "your_password"` instead of `export`.

4. Start the app:

   ```
   python app.py
   ```

5. Open http://127.0.0.1:5000 and click **Reset demo data** at the bottom of
   the page once. That runs `schema.sql` (tables and sample data) and
   `routines.sql` (the trigger and stored procedures), so you do not need to
   load the SQL by hand.

## Pages

| Page | Database feature |
|---|---|
| Solves | Your `displaysolves` query (USER + SOLVE + CUBE_TYPE join), with filters |
| Fastest | Your `fastestsolves` query (MIN per cube type in a subquery) |
| Leaderboard | `DISPLAY_LEADERBOARD` stored procedure |
| Log a solve | INSERT into SOLVE and ALG_USAGE in one transaction |
| Friends | `ACCEPT_REQUEST` procedure and `NO_SELF_FRIENDS` trigger |
| Algorithms | ALGORITHM joined to CUBE_TYPE and USER, plus an add form |
| Reports | Best per cube, best per user, sub-10 on 3x3, friend counts, latest cube |
| Profile (click a friend) | Solves, saved algorithms, friend count |

Your `solveusers` query is used for the "users with at least one solve" line
on the Solves page.

There is no login. The **Viewing as** dropdown at the top right acts as the
current user, which is enough for a database demo.

## Demo script (about 4 minutes)

1. **Home**: point at the four counts, then the table of pages and database features.
2. **Leaderboard**: pick 3x3, show the top 5. Say it is the `DISPLAY_LEADERBOARD` procedure.
3. **Fastest**: show the record per cube type and mention DNFs are excluded.
4. **Log a solve**: viewing as `speedy_sam`, log a 3x3 of `7.250` and pick an algorithm.
   Open the Leaderboard again to see the new time. Say it wrote to SOLVE and ALG_USAGE.
5. **Friends**: viewing as `speedy_sam`, send a request to `lucy_lube`. Switch to
   `lucy_lube` and click **Accept**. That runs `ACCEPT_REQUEST`.
6. **Trigger**: still on Friends, send a request to yourself. The database's own
   error message appears. Then, as `zzperm_zack`, try accepting something that
   is no longer pending (use a second browser tab, accept twice).
7. **Reports**: scroll through the aggregate queries.
8. **Reset demo data** to get back to the starting state for the next run.

## Files

```
app.py         routes and form handling
db.py          connection, query helpers, reset
queries.py     every SQL statement the app runs
schema.sql     tables and sample data
routines.sql   trigger and stored procedures
templates/     one HTML file per page
static/        stylesheet
```

## Changes from your milestone queries

- Fastest and every "best time" report skip DNF solves.
- "Best per cube" and "best per user" now match on cube or user as well as time,
  so a tie between two people cannot attach the wrong row.
- Friend count uses `UNION ALL` (plain `UNION` drops a duplicate count) and
  shows users with zero friends.
- Times are stored in milliseconds and shown as `14.532` or `1:02.345`.
